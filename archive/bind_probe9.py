import json, struct
from dissect.apfs import APFS, c_apfs
f = open('/root/work-sys/141-22145-021.dmg', 'rb')
a = APFS(f)
v = a.volumes[0]
data = json.load(open('/root/census-b1.json'))
decmpfs = {int(k): tuple(x) for k, x in data['decmpfs'].items()}
a9 = [o for o, x in decmpfs.items() if x[0] == 9][:3]
for o in a9:
    ino = v.inode(o)
    print(f'--- algo9 oid {o} uncomp {decmpfs[o][1]} name {ino.name!r}')
    print('   xfields:', {str(k): (v_[1].size if hasattr(v_[1], "size") else v_[0]) for k, v_ in ino.xfields.items()} if hasattr(ino, 'xfields') else 'n/a')
    print('   xattrs:', list(ino.xattr.keys()))
    dx = ino.xattr.get('com.apple.decmpfs')
    print('   decmpfs xattr flags:', dx.flags, 'xdata_len:', dx.value.xdata_len)
    try:
        nxt = v.inode(o + 1)
        print(f'   inode({o+1}): name {nxt.name!r} type {nxt.type} sibling_link {nxt.sibling_link}')
    except Exception as e:
        print(f'   inode({o+1}): {type(e).__name__} {e}')
f.close()
