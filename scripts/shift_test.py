"""Move every text column of the 12 vertical pages by 1-2 px, to see whether an OCR tool's output reacts to it.

    python3 scripts/shift_test.py data <out_dir>

Read the pages in <out_dir> with the tool and compare the text with out/run1/<tool>/*_v.txt.
"""
import os
import sys

import numpy as np
from PIL import Image

IDS = [f"{w}_{k}" for w in ("sangetsuki", "takasebune", "merosu", "chumon", "kokoro", "rashomon") for k in "ab"]


def columns(im: np.ndarray) -> list:
    """x ranges that hold ink, split where 6 px or more are blank."""
    ink = (im.min(2) < 200).any(0)
    x, cols = 0, []
    while x < len(ink):
        if ink[x]:
            start = x
            while x < len(ink) and ink[x:x + 6].any():
                x += 1
            cols.append((start, x))
        x += 1
    return cols


def main():
    src, dst = sys.argv[1], sys.argv[2]
    os.makedirs(dst, exist_ok=True)
    rng = np.random.default_rng(1)
    for i in IDS:
        im = np.asarray(Image.open(f"{src}/{i}_v.png").convert("RGB")).copy()
        for start, end in columns(im):
            im[:, start:end] = np.roll(im[:, start:end], int(rng.choice([-2, -1, 1, 2])), axis=0)
        Image.fromarray(im).save(f"{dst}/{i}_v.png")


if __name__ == "__main__":
    main()
