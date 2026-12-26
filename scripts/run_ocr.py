"""Run one CPU OCR engine over the 36 images, twice. Runs inside the engine's container.

    python run_ocr.py <engine> [root=/work]

Reads  <root>/data/*.png|jpg, writes <root>/out/run{1,2}/<engine>/<id>.txt and <root>/out/meta_<engine>.json
(versions, seconds per image). Text is each tool's default output order, joined without separators.
Engines: tesseract, tesseract_psm5 (jpn_vert images only, --psm 5), paddleocr, ndlocr, easyocr.
"""
import glob
import importlib.metadata as md
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

engine = sys.argv[1]
root = sys.argv[2] if len(sys.argv) > 2 else "/work"
imgs = sorted(glob.glob(f"{root}/data/*.png") + glob.glob(f"{root}/data/*.jpg"))
stem = lambda p: os.path.splitext(os.path.basename(p))[0]  # noqa: E731
vertical = lambda p: stem(p).endswith(("_v", "_s"))  # noqa: E731
imgs = [p for p in imgs if engine != "tesseract_psm5" or vertical(p)]
meta = {"engine": engine, "n_images": len(imgs), "seconds": {}}


def ver(pkg):
    try:
        return md.version(pkg)
    except md.PackageNotFoundError:
        return None


def make_tesseract(psm=None):
    meta["tesseract"] = subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stderr.split("\n")[0] or \
        subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stdout.split("\n")[0]
    meta["tessdata"] = "tessdata_best (jpn.traineddata, jpn_vert.traineddata)"
    env = dict(os.environ, TESSDATA_PREFIX=f"{root}/tessdata", OMP_THREAD_LIMIT="1")

    def run(p):
        cmd = ["tesseract", p, "stdout", "-l", "jpn_vert" if vertical(p) else "jpn"]
        if psm:
            cmd += ["--psm", str(psm)]
        return subprocess.run(cmd, capture_output=True, text=True, env=env).stdout
    return run


def make_paddle():
    from paddleocr import PaddleOCR
    meta.update(paddleocr=ver("paddleocr"), paddlepaddle=ver("paddlepaddle"),
                model="PP-OCRv5 (lang=japan, PP-OCRv5_server det and rec, the pipeline default)")
    ocr = PaddleOCR(lang="japan", ocr_version="PP-OCRv5", use_doc_orientation_classify=False,
                    use_doc_unwarping=False, use_textline_orientation=False, cpu_threads=16,
                    enable_mkldnn=False)  # oneDNN path fails in paddlepaddle 3.x on CPU
    return lambda p: "".join(ocr.predict(p)[0]["rec_texts"])


def make_paddle_rtl():
    """PaddleOCR with its lines put in reading order for vertical text (right column first, then top to bottom).

    By default PaddleOCR lists vertical columns from left to right, so a correct reading of every line still
    scores as a high error rate. This variant separates "reads the characters" from "puts the lines in order".
    """
    from paddleocr import PaddleOCR
    meta.update(paddleocr=ver("paddleocr"), paddlepaddle=ver("paddlepaddle"),
                model="PP-OCRv5 (lang=japan, PP-OCRv5_server det and rec, the pipeline default)")
    ocr = PaddleOCR(lang="japan", ocr_version="PP-OCRv5", use_doc_orientation_classify=False,
                    use_doc_unwarping=False, use_textline_orientation=False, cpu_threads=16, enable_mkldnn=False)
    meta.update(variant="lines sorted right to left by box centre (vertical and scan images only)")

    def run(p):
        r = ocr.predict(p)[0]
        texts = list(r["rec_texts"])
        if stem(p).endswith(("_v", "_s")):
            boxes = r["rec_boxes"]
            key = [(-round((b[0] + b[2]) / 2 / 20), (b[1] + b[3]) / 2) for b in boxes]   # 20px column bins
            texts = [t for _, t in sorted(zip(key, texts), key=lambda kt: kt[0])]
        return "\n".join(texts)
    return run


def make_easy():
    import easyocr
    meta.update(easyocr=ver("easyocr"), torch=ver("torch"), model="japanese_g2 + craft_mlt_25k")
    r = easyocr.Reader(["ja"], gpu=False, model_storage_directory=f"{root}/cache/easyocr")
    return lambda p: "".join(r.readtext(p, detail=0, paragraph=False))


def run_ndl_batch(outdir):
    """The tool's own batch mode over the whole data dir; its txt per image is the output."""
    src = f"{root}/ndlocr-lite/src"
    rev = f"{root}/work/ndl_rev.txt"  # git is not in the slim image; the host writes the clone's HEAD here
    meta["ndlocr_lite"] = open(rev).read().strip() if os.path.exists(rev) else None
    tmp = tempfile.mkdtemp(dir=f"{root}/work")
    t = time.time()
    r = subprocess.run([sys.executable, "ocr.py", "--sourcedir", f"{root}/data", "--output", tmp],
                       cwd=src, capture_output=True, text=True)
    total = time.time() - t
    meta.setdefault("log_tail", []).append((r.stdout + r.stderr)[-600:])
    for p in imgs:
        f = os.path.join(tmp, stem(p) + ".txt")
        txt = open(f, encoding="utf-8").read() if os.path.exists(f) else ""
        open(os.path.join(outdir, stem(p) + ".txt"), "w", encoding="utf-8").write(txt)
        meta["seconds"].setdefault(stem(p), []).append(total / len(imgs))
    shutil.rmtree(tmp, ignore_errors=True)
    return total


for run_no in (1, 2):
    outdir = f"{root}/out/run{run_no}/{engine}"
    os.makedirs(outdir, exist_ok=True)
    if engine == "ndlocr":
        meta.setdefault("batch_total_seconds", []).append(run_ndl_batch(outdir))
        continue
    fn = {"tesseract": make_tesseract, "tesseract_psm5": lambda: make_tesseract(5),
          "paddleocr": make_paddle, "paddleocr_rtl": make_paddle_rtl, "easyocr": make_easy}[engine]()
    if run_no == 1 or "model_loaded" not in meta:
        meta["model_loaded"] = True
    for p in imgs:
        t = time.time()
        txt = fn(p)
        meta["seconds"].setdefault(stem(p), []).append(time.time() - t)
        open(os.path.join(outdir, stem(p) + ".txt"), "w", encoding="utf-8").write(txt)
json.dump(meta, open(f"{root}/out/meta_{engine}.json", "w"), ensure_ascii=False, indent=1)
print("done", engine, len(imgs))
