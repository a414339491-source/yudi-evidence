#!/usr/bin/env python3
"""Build a deterministic ESP image from a staging tree (mtools).

Same method as the accepted synthetic-candidate builder: FAT serial pinned,
all staging mtimes pinned to the FAT epoch, fixed copy order.
Usage: build_esp.py <stage_dir> <esp_out> <manifest.json> [esp_sectors]
"""
import hashlib, json, os, subprocess, sys

def build_esp(stage, esp_path, sectors):
    env = dict(os.environ)
    env["SOURCE_DATE_EPOCH"] = "315532800"
    env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
    if os.path.exists(esp_path):
        os.unlink(esp_path)
    with open(esp_path, "wb") as f:
        f.truncate(sectors * 512)
    subprocess.run(
        ["mformat", "-i", esp_path, "-T", str(sectors), "-h", "64",
         "-s", "32", "-c", "4", "-v", "ESP", "-N", "19800101", "::"],
        check=True, env=env)
    dirs, files = [], []
    for root, dnames, fnames in os.walk(stage):
        dnames.sort(); fnames.sort()
        rel = os.path.relpath(root, stage)
        for d in dnames:
            dirs.append(os.path.join(rel, d) if rel != "." else d)
        for fn in fnames:
            files.append(os.path.join(rel, fn) if rel != "." else fn)
    for d in sorted(dirs, key=lambda p: (p.count("/"), p)):
        subprocess.run(["mmd", "-i", esp_path, "::/" + d.replace(os.sep, "/")],
                       check=True, env=env)
    for rel in files:
        src = os.path.join(stage, rel)
        os.utime(src, (315532800, 315532800))
        subprocess.run(["mcopy", "-i", esp_path, "-m", "-o", src,
                        "::/" + rel.replace(os.sep, "/")],
                       check=True, env=env)

def main():
    stage, esp_out, manifest_path = sys.argv[1], sys.argv[2], sys.argv[3]
    sectors = int(sys.argv[4]) if len(sys.argv) > 4 else 139264
    build_esp(stage, esp_out, sectors)
    esp = open(esp_out, "rb").read()
    files = {}
    for root, _dn, fnames in os.walk(stage):
        for fn in fnames:
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, stage).replace(os.sep, "/")
            files[rel] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    man = {"esp_bytes": len(esp), "esp_sectors": sectors,
           "esp_sha256": hashlib.sha256(esp).hexdigest(), "files": files}
    with open(manifest_path, "w") as f:
        json.dump(man, f, indent=2, sort_keys=True)
    print(json.dumps(man, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
