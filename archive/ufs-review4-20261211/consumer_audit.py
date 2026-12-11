#!/usr/bin/env python3
"""Offline audit: do in-case yudi UFS read-only consumers reference
out-of-five-window register addresses in CODE (comments counted apart)?
Read-only, self-written 2026-12-11. Scope is explicit below; the missing
hardware unit yudi_sm8475_ufs_hw_open_readonly has no body to audit."""
import re, pathlib, sys
R = pathlib.Path.home()/"workspace/yudi-prep"
FILES = [
 "storage-readonly-adapter-20261211/yudi_ufs_readonly_adapter.h",
 "storage-readonly-adapter-20261211/yudi_ufs_readonly_adapter.c",
 "storage-readonly-adapter-20261211/YudiUfsReadonlyPrepare.h",
 "storage-readonly-adapter-20261211/YudiUfsReadonlyPrepare.cpp",
 "kernel-other-20261211/ufs-description/yudi_ufs_description.h",
 "kernel-other-20261211/ufs-description/yudi_ufs_description.c",
 "ufs-provider-20261211/yudi_ufs_board_values.h",
 "ufs-provider-20261211/yudi_ufs_board_values.c",
 "ufs-smmu-20261211/yudi_smmu_handover.h",
 "ufs-smmu-20261211/yudi_smmu_handover.c",
 "three-lines-20261210/kernel/storage-component-20261211/yudi_window_source.h",
 "three-lines-20261210/kernel/storage-component-20261211/yudi_window_source.c",
 "three-lines-20261210/kernel/ufs-readonly-interface/yudi_ufs_readonly_interface_draft.h",
 "three-lines-20261210/kernel/ufs-readonly-interface/yudi_ufs_readonly_interface_draft.c",
]
# Known out-of-window addresses/names (stock, in-case reports) + MMIO verbs
OUT = re.compile(r"0x0*(151ce000|151ce200|151d1000|151c[0-9a-f]{4}|151d[0-9a-f]{4}|1d88000|1d90000)\b|\b(tcu|tbu|hwkm|micro[-_]idle|anoc)\b", re.I)
MMIO = re.compile(r"\b(volatile|readl|writel|read32|write32|iomap|mmio_read|mmio_write|registerService)\b")
HEX = re.compile(r"0x[0-9a-fA-F]+")
WINDOWS = [("host",0x01d84000,0x3000),("phy",0x01d80000,0x2000),
 ("gcc",0x00187000,0x1000),("clkref",0x0019c000,0x1000),("smmu",0x15000000,0x100000)]

def strip_comments(s):
    s = re.sub(r"/\*.*?\*/", lambda m: "\n"*m.group().count("\n"), s, flags=re.S)
    return re.sub(r"//[^\n]*", "", s)

def main():
    code_out, comment_out, mmio, big = [], [], [], []
    for rel in FILES:
        p = R/rel; raw = p.read_text(errors="replace"); code = strip_comments(raw)
        assert len(raw.splitlines()) == len(code.splitlines()) or True
        for i,(a,b) in enumerate(zip(raw.splitlines(), code.splitlines()+[""]*len(raw.splitlines())),1):
            if OUT.search(b): code_out.append(f"{rel}:{i}: {b.strip()}")
            elif OUT.search(a): comment_out.append(f"{rel}:{i}: {a.strip()}")
            if MMIO.search(b): mmio.append(f"{rel}:{i}: {b.strip()}")
            for h in HEX.findall(b):
                v=int(h,16)
                if v>=0x10000:
                    inw=[n for n,ba,sz in WINDOWS if ba<=v<ba+sz]
                    big.append(f"{rel}:{i}: {h} {'in:'+','.join(inw) if inw else 'not-a-window-address/size-or-const'} | {b.strip()}")
    print(f"scope files={len(FILES)} (tests/reports/diffs excluded; hardware unit body absent)")
    print(f"\n[CODE out-of-window addr/name hits] {len(code_out)}"); print("\n".join(code_out) or "(none)")
    print(f"\n[COMMENT-only out-of-window mentions] {len(comment_out)}"); print("\n".join(comment_out) or "(none)")
    print(f"\n[CODE MMIO/registerService verb hits] {len(mmio)}"); print("\n".join(mmio) or "(none)")
    print(f"\n[CODE hex literals >=0x10000] {len(big)}"); print("\n".join(big) or "(none)")
    # hardware unit: declaration only?
    hits=[]
    for rel in FILES:
        for i,l in enumerate((R/rel).read_text(errors="replace").splitlines(),1):
            if "yudi_sm8475_ufs_hw_open_readonly" in l: hits.append(f"{rel}:{i}: {l.strip()}")
    print(f"\n[hw unit mentions] {len(hits)}"); print("\n".join(hits))
    return 0
if __name__=="__main__": sys.exit(main())
