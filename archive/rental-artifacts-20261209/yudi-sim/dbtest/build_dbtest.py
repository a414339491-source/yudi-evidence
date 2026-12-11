import sys, os, hashlib, struct, shutil
sys.path.insert(0, '[REDACTED_PATH]')
import image_writer as iw

HERE = '[REDACTED_PATH]'
EFI_SRC = '[REDACTED_PATH]'

efi = open(EFI_SRC, 'rb').read()
print('efi bytes', len(efi), 'sha256', hashlib.sha256(efi).hexdigest())

esp = [('EFI/BOOT/BOOTAA64.EFI', efi),
       ('kernel-collection.macho', b'SAMPLE-COLLECTION' * 128),
       ('board.toml', b'# sample board config\n')]
blobs = [('OS', b'SAMPLE-OS-BLOB' * 4096), ('SystemOS', b'SAMPLE-SYS-BLOB' * 2048)]
pos = os.path.join(HERE, 'db-pos.img')
h, n = iw.build_image(esp, blobs, pos)
print('pos image', n, 'sha256', h)

# --- negative: copy pos, delete BOOTAA64.EFI (mark entries 0xE5, free clusters in all FATs) ---
neg = os.path.join(HERE, 'db-neg.img')
shutil.copyfile(pos, neg)
img = bytearray(open(neg, 'rb').read())

ent_off = 2 * 512
first_lba = struct.unpack_from('<Q', img, ent_off + 32)[0]
esp_off = first_lba * 512
bps = struct.unpack_from('<H', img, esp_off + 11)[0]
spc = img[esp_off + 13]
rsvd = struct.unpack_from('<H', img, esp_off + 14)[0]
nfats = img[esp_off + 16]
fatsz = struct.unpack_from('<I', img, esp_off + 36)[0]
rootclus = struct.unpack_from('<I', img, esp_off + 44)[0]
fat_off = esp_off + rsvd * bps
data_off = esp_off + (rsvd + nfats * fatsz) * bps
print('esp first_lba', first_lba, 'bps', bps, 'spc', spc, 'rsvd', rsvd,
      'nfats', nfats, 'fatsz', fatsz, 'rootclus', rootclus)

def fat_get(c):
    return struct.unpack_from('<I', img, fat_off + c * 4)[0] & 0x0FFFFFFF

def fat_set(c, val):
    for i in range(nfats):
        struct.pack_into('<I', img, fat_off + i * fatsz * bps + c * 4, val)

def clus_off(c):
    return data_off + (c - 2) * spc * bps

def chain(c):
    out = []
    while 2 <= c < 0x0FFFFFF8:
        out.append(c)
        c = fat_get(c)
    return out

def dir_entries(dir_first_cluster):
    for c in chain(dir_first_cluster):
        base = clus_off(c)
        for i in range(spc * bps // 32):
            off = base + i * 32
            e = bytes(img[off:off + 32])
            if e[0] == 0x00:
                return
            yield off, e

def first_cluster(e):
    return (struct.unpack_from('<H', e, 20)[0] << 16) | struct.unpack_from('<H', e, 26)[0]

def find_subdir(parent_cluster, sfn):
    for off, e in dir_entries(parent_cluster):
        if e[0] == 0xE5 or e[11] == 0x0F:
            continue
        if e[0:11] == sfn and (e[11] & 0x10):
            return first_cluster(e)
    return None

efi_dir = find_subdir(rootclus, b'EFI' + b' ' * 8)
boot_dir = find_subdir(efi_dir, b'BOOT' + b' ' * 7)
print('efi_dir cluster', efi_dir, 'boot_dir cluster', boot_dir)

target = None
lfn_run = []
for off, e in dir_entries(boot_dir):
    if e[0] == 0x00:
        break
    if e[0] == 0xE5:
        lfn_run = []
        continue
    if e[11] == 0x0F:
        lfn_run.append(off)
        continue
    if e[0:11] == b'BOOTAA64EFI':
        target = (off, first_cluster(e), struct.unpack_from('<I', e, 28)[0], list(lfn_run))
    lfn_run = []

assert target, 'BOOTAA64.EFI entry not found'
off, fc, size, lfns = target
print('found BOOTAA64.EFI entry off', off, 'first cluster', fc, 'size', size, 'lfn entries', len(lfns))
freed = chain(fc)
for c in freed:
    fat_set(c, 0)
for o in lfns + [off]:
    img[o] = 0xE5
open(neg, 'wb').write(bytes(img))
print('neg image', len(img), 'sha256', hashlib.sha256(bytes(img)).hexdigest(), 'freed clusters', len(freed))
print('BUILD_OK')
