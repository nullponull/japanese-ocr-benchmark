"""Character error rate per engine x condition x run. Standard library only.

    python3 score.py [root=.]

Reads  <root>/data/gt.json and <root>/out/run{1,2}/<engine>/<id>.txt, writes <root>/summary.json.
Both sides: NFKC, then every whitespace character removed (so line breaks never count), then character edit distance.
CER = (substitutions + deletions + insertions) / reference characters, pooled over the 12 images of a condition.
A missing output file counts as an empty output (all deletions). Punctuation and brackets count; no reading conversion.
"""
import glob
import json
import os
import sys
import unicodedata

CONDITIONS = {"h": "horizontal", "v": "vertical", "s": "scan"}


def norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", s) if not c.isspace())


def edit_counts(ref: str, hyp: str):
    """(substitutions, deletions, insertions) of one minimum-cost alignment."""
    n, m = len(ref), len(hyp)
    prev = list(range(m + 1))
    back = [[0] * (m + 1) for _ in range(n + 1)]  # 0 match/sub, 1 delete (ref char missing), 2 insert
    for j in range(1, m + 1):
        back[0][j] = 2
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        back[i][0] = 1
        for j in range(1, m + 1):
            sub = prev[j - 1] + (ref[i - 1] != hyp[j - 1])
            dele = prev[j] + 1
            ins = cur[j - 1] + 1
            best = min(sub, dele, ins)
            cur[j] = best
            back[i][j] = 0 if best == sub else (1 if best == dele else 2)
        prev = cur
    s = d = ins = 0
    i, j = n, m
    while i > 0 or j > 0:
        b = back[i][j]
        if b == 0:
            s += ref[i - 1] != hyp[j - 1]
            i, j = i - 1, j - 1
        elif b == 1:
            d += 1
            i -= 1
        else:
            ins += 1
            j -= 1
    return s, d, ins


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    gt = {k: norm(v) for k, v in json.load(open(f"{root}/data/gt.json", encoding="utf-8")).items()}
    summary = {}
    for run in ("run1", "run2"):
        for edir in sorted(glob.glob(f"{root}/out/{run}/*")):
            engine = os.path.basename(edir)
            for code, cname in CONDITIONS.items():
                ids = [i for i in gt if i.endswith("_" + code)]
                have = [i for i in ids if os.path.exists(f"{edir}/{i}.txt")]
                if not have:
                    continue
                tot = {"S": 0, "D": 0, "I": 0, "ref_chars": 0, "out_chars": 0}
                for i in ids:
                    p = f"{edir}/{i}.txt"
                    hyp = norm(open(p, encoding="utf-8").read()) if os.path.exists(p) else ""
                    s, d, ins = edit_counts(gt[i], hyp)
                    tot["S"] += s
                    tot["D"] += d
                    tot["I"] += ins
                    tot["ref_chars"] += len(gt[i])
                    tot["out_chars"] += len(hyp)
                tot["cer_percent"] = round(100 * (tot["S"] + tot["D"] + tot["I"]) / tot["ref_chars"], 2)
                tot["images"] = len(have)
                summary.setdefault(engine, {}).setdefault(cname, {})[run] = tot
    for engine, conds in summary.items():  # run 2 is a reproducibility check: are the texts byte-identical?
        for cname, runs in conds.items():
            code = [k for k, v in CONDITIONS.items() if v == cname][0]
            same = all(
                os.path.exists(f"{root}/out/run1/{engine}/{i}.txt") and os.path.exists(f"{root}/out/run2/{engine}/{i}.txt")
                and open(f"{root}/out/run1/{engine}/{i}.txt", "rb").read() == open(f"{root}/out/run2/{engine}/{i}.txt", "rb").read()
                for i in gt if i.endswith("_" + code))
            runs["runs_identical"] = same
    json.dump(summary, open(f"{root}/summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{'engine':16}" + "".join(f"{c:>22}" for c in CONDITIONS.values()))
    for engine, conds in summary.items():
        row = f"{engine:16}"
        for cname in CONDITIONS.values():
            r = conds.get(cname)
            row += f"{(str(r['run1']['cer_percent']) + ' / ' + str(r['run2']['cer_percent'])) if r and 'run2' in r else '-':>22}"
        print(row)


if __name__ == "__main__":
    main()
