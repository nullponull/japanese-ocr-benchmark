"""Count empty outputs per engine x condition x run, and the median seconds per image (standard library only).

An image whose request failed (the vision models' HTTP 500) is written as an empty file
and scored as all deletions; the page states how many there were so a crash is not read as a misreading.

    python3 failures.py [root=.]   -> <root>/failures.json
"""
import glob
import json
import os
import statistics
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
COND = {"h": "horizontal", "v": "vertical", "s": "scan"}
out = {}
for path in glob.glob(f"{ROOT}/out/run*/*/*.txt"):
    run, engine, name = path.split("/")[-3:]
    cond = COND[os.path.splitext(name)[0].rsplit("_", 1)[1]]
    e = out.setdefault(engine, {}).setdefault(cond, {}).setdefault(run, {"empty": 0, "images": 0})
    e["images"] += 1
    if not open(path, encoding="utf-8", errors="replace").read().strip():
        e["empty"] += 1
for meta in glob.glob(f"{ROOT}/out/meta_*.json"):
    m = json.load(open(meta, encoding="utf-8"))
    if "models" in m:   # the vision models' file: one entry per Ollama tag
        for tag, v in m["models"].items():
            engine = "vlm_" + tag.replace(":", "_")
            if v.get("seconds") and engine in out:
                out[engine]["sec_per_image"] = round(statistics.median(v["seconds"]), 1)
    else:
        engine = os.path.basename(meta)[5:-5]
        secs = [s for v in (m.get("seconds") or {}).values() for s in v]
        if secs and engine in out:
            out[engine]["sec_per_image"] = round(statistics.median(secs), 1)
json.dump(out, open(f"{ROOT}/failures.json", "w"), ensure_ascii=False, indent=1)
for engine, v in sorted(out.items()):
    print(engine, {c: {r: x["empty"] for r, x in v[c].items()} for c in COND.values() if c in v}, v.get("sec_per_image"))
