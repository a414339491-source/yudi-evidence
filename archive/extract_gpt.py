import tarfile, re, os, sys

TGZ = "/mnt/d/yudi-flash-prep/stock-recovery/yudi_images_V14.0.3.0.TMHCNXM_20230804.0000.00_13.0_cn_e44fe9dc5b.tgz"
OUT = "/mnt/d/yudi-flash-prep/stock-recovery/partition-layout"
os.makedirs(OUT, exist_ok=True)
pat = re.compile(r"(gpt_main\d*\.bin|gpt_backup\d*\.bin|rawprogram\d*\.xml|patch\d*\.xml|partition\.xml)$", re.I)

found = []
with tarfile.open(TGZ, "r:gz") as tf:
    for m in tf:
        base = os.path.basename(m.name)
        if pat.search(base) and m.isfile():
            data = tf.extractfile(m).read()
            with open(os.path.join(OUT, base), "wb") as f:
                f.write(data)
            found.append((m.name, len(data)))
            print("EXTRACTED", m.name, len(data))
print("total:", len(found))
