import pathlib, re
p = pathlib.Path.home() / "rebuild-rental/01.sh"
lines = p.read_text().split("\n")
fixed = 0
for i, ln in enumerate(lines):
    if "96043ad160c69df7327e7ef16160effdf38da4a3ee2037ac6e2637d456fbe39c" in ln and ln.rstrip().endswith("fbe39c"):
        lines[i] = ln + "'"
        fixed += 1
        print("fixed line", i + 1)
assert fixed == 1, fixed
p.write_text("\n".join(lines))
print("QUOTE FIXED")
