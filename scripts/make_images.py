"""Build the OCR test images: 6 Aozora works x 2 passages x 3 conditions = 36 images.

    python3 scripts/make_images.py <out_dir>

Writes <out_dir>/<id>.png|jpg and <out_dir>/gt.json ({id: reference text, no newlines}).
The passages sit at fixed fractions of each work (10% and 50% of the body), so a rerun gives the same text.
Needs network (Aozora zips, Google Fonts) and Playwright's Chromium.
"""
import html
import io
import json
import os
import re
import sys
import urllib.request
import zipfile

import numpy as np
from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aozora_text import clean  # noqa: E402

SEED = 20261108
BASE = "https://www.aozora.gr.jp/cards/"
WORKS = {  # id: (zip path, title)
    "sangetsuki": ("000119/files/624_ruby_5668.zip", "山月記"),
    "takasebune": ("000129/files/45245_ruby_21882.zip", "高瀬舟"),
    "merosu": ("000035/files/1567_ruby_4948.zip", "走れメロス"),
    "chumon": ("000081/files/43752_ruby_17595.zip", "どんぐりと山猫"),   # id kept; card 43752 is this story
    "kokoro": ("000148/files/773_ruby_5968.zip", "こころ"),
    "rashomon": ("000879/files/127_ruby_150.zip", "羅生門"),
}
FRACTIONS = {"a": 0.10, "b": 0.50}  # start of the passage, as a share of the body's characters
TARGET, HARD_MAX = 350, 450

CSS_H = ("body{margin:0;background:#fff}#t{width:900px;padding:30px;box-sizing:content-box;color:#000;"
         "font:400 24px/1.8 'Noto Sans JP',sans-serif}p{margin:0}")
CSS_V = ("body{margin:0;background:#fff}#t{display:inline-block;height:900px;padding:30px;color:#000;"
         "writing-mode:vertical-rl;font:400 24px/1.8 'Noto Serif JP',serif}p{margin:0}")
FONTS = ("https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400&family=Noto+Serif+JP:wght@400&display=swap")


def fetch_body(path: str) -> str:
    raw = urllib.request.urlopen(BASE + path, timeout=60).read()
    z = zipfile.ZipFile(io.BytesIO(raw))
    name = [n for n in z.namelist() if n.endswith(".txt")][0]
    body = clean(z.read(name))
    # 山月記: the one gaiji (U+50AA, 傪, outside Shift_JIS) is a ※ in the text; put the character back so the page can be read
    return body.replace("袁※", "袁傪")


def paragraphs(body: str) -> list:
    out = []
    for ln in body.split("\n"):
        ln = ln.strip().strip("　")
        # drop section numerals and rule lines (no kana or kanji)
        if ln and not re.fullmatch(r"[一二三四五六七八九十]+", ln) and re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", ln):
            out.append(ln)
    return out


def pick(paras: list, frac: float) -> list:
    """From the paragraph at `frac` of the body, the first start whose whole paragraphs add up to 280-450 characters."""
    total = sum(len(p) for p in paras)
    pos, i = 0, 0
    while i < len(paras) - 1 and pos + len(paras[i]) <= total * frac:
        pos += len(paras[i])
        i += 1
    best = None
    for s in list(range(i, len(paras))) + list(range(i - 1, -1, -1)):  # forward first, then back
        sel, n = [], 0
        for p in paras[s:]:
            if "※" in p or n + len(p) > HARD_MAX:
                break
            sel.append(p)
            n += len(p)
            if n >= TARGET:
                break
        if 280 <= n <= HARD_MAX and len(sel[0]) >= 15:
            return sel
    raise SystemExit("no passage found")


def render(page, css: str, paras: list, out_png: str):
    body = "".join(f"<p>{html.escape(p)}</p>" for p in paras)
    page.set_content(f"<html><head><link rel='stylesheet' href='{FONTS}'><style>{css}</style></head>"
                     f"<body><div id='t'>{body}</div></body></html>")
    page.evaluate("document.fonts.load(\"24px 'Noto Sans JP'\")")
    page.evaluate("document.fonts.load(\"24px 'Noto Serif JP'\")")
    page.evaluate("document.fonts.ready")
    page.wait_for_load_state("networkidle")
    page.locator("#t").screenshot(path=out_png)


def scan_look(png: str, out_jpg: str, rng: np.random.Generator):
    im = Image.open(png).convert("RGB")
    w, h = im.size
    im = im.rotate(0.8, resample=Image.BICUBIC, expand=False, fillcolor=(255, 255, 255))
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    a = np.asarray(im, dtype=np.float32) + rng.normal(0, 8, (h, w, 1)).astype(np.float32)  # grey noise
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    im = im.resize((round(w * 0.7), round(h * 0.7)), Image.LANCZOS).resize((w, h), Image.BILINEAR)
    paper = np.array([0xF2, 0xEF, 0xE6], dtype=np.float32) / 255.0
    a = np.asarray(im, dtype=np.float32) * paper
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(out_jpg, "JPEG", quality=55)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(SEED)
    gt, jobs = {}, []
    for wid, (path, title) in WORKS.items():
        paras = paragraphs(fetch_body(path))
        for k, frac in FRACTIONS.items():
            sel = pick(paras, frac)
            text = "".join(sel)
            print(f"{wid}_{k} ({title}): {len(text)} chars, {len(sel)} paragraphs: {text[:20]}...")
            jobs.append((f"{wid}_{k}", sel, text))
    with sync_playwright() as p:
        br = p.chromium.launch()
        page = br.new_page(viewport={"width": 1100, "height": 1100})
        for iid, sel, text in jobs:
            render(page, CSS_H, sel, os.path.join(out, iid + "_h.png"))
            render(page, CSS_V, sel, os.path.join(out, iid + "_v.png"))
            scan_look(os.path.join(out, iid + "_v.png"), os.path.join(out, iid + "_s.jpg"), rng)
            for c in "hvs":
                gt[f"{iid}_{c}"] = text
        br.close()
    with open(os.path.join(out, "gt.json"), "w", encoding="utf-8") as f:
        json.dump(gt, f, ensure_ascii=False, indent=1)
    print(len(gt), "images")


if __name__ == "__main__":
    main()
