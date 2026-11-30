"""Read a TorchScript policy's layer sizes WITHOUT loading or running it (only reads the zip and the code text).
  python3 -I tools/inspect_policy.py file1.pt [file2.pt ...]"""
import re, sys, zipfile, hashlib
for p in sys.argv[1:]:
    z = zipfile.ZipFile(p)
    print("==", p, hashlib.md5(open(p, "rb").read()).hexdigest())
    layers = []
    for n in z.namelist():
        if n.endswith(".py"):
            t = z.read(n).decode(errors="ignore")
            i = re.search(r"in_features : Final\[int\] = (\d+)", t); o = re.search(r"out_features : Final\[int\] = (\d+)", t)
            if i and o:
                layers.append((n.split("/")[-1], int(i.group(1)), int(o.group(1))))
            acts = set(re.findall(r"activation\.(\w+)", t))
            if acts:
                print("   activations:", ", ".join(sorted(acts)))
            if "PolicyLegacy" in t or "input_ord" in t:
                print("   has a joint reorder / sign wrapper:", n)
    print("   linear layers (file, in, out):", sorted(layers))
    print("   tensor sizes (bytes):", [i.file_size for i in z.infolist() if "/data/" in i.filename])
