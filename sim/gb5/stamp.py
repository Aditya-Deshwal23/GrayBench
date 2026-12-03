"""Write a SHA-256 manifest of the files that define an experiment phase. Usage: python stamp.py OUT.json note file1 file2 ..."""
import hashlib, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
out, note, files = sys.argv[1], sys.argv[2], sys.argv[3:]
m = {"written": time.strftime("%Y-%m-%d %H:%M:%S %z"), "note": note, "sha256": {}}
for f in files:
    p = f if os.path.isabs(f) else os.path.join(HERE, f)
    m["sha256"][os.path.relpath(p, os.path.dirname(HERE))] = hashlib.sha256(open(p, "rb").read()).hexdigest()
json.dump(m, open(os.path.join(HERE, out), "w"), indent=1); print(out, len(files), "files")
