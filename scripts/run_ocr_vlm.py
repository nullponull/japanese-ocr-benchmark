"""Read the 36 benchmark images with vision models on a local Ollama server, twice (standard library only).

Writes <root>/out/run{1,2}/<model slug>/<id>.txt in the layout score.py reads, and <root>/out/meta_vlm.json.
Same request for every general model; the two OCR models get the prompt from their model pages
(see README). Temperature 0, seed 42. Markdown code fences around the whole answer are removed;
everything else is kept as the model wrote it.

    python3 run_ocr_vlm.py [root=.] [ollama=http://127.0.0.1:11535] [tag,tag,...]

Models that can think (Ollama's /api/show capabilities) are asked with thinking off, as in the local LLM run:
qwen3-vl thinks by default and spent the whole 2,048-token budget on its reasoning in 42-54 of 72 requests,
which left the answer empty (2026-11-08).
"""
import base64
import glob
import json
import os
import re
import sys
import time
import urllib.request

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
OLLAMA = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:11535"
ONLY = sys.argv[3].split(",") if len(sys.argv) > 3 else None
GENERAL = "この画像の文字を、書かれている順にすべてそのまま書き出してください。説明や前置きは書かないでください。"
MODELS = {   # tag: prompt
    "glm-ocr": "Text Recognition:",
    "deepseek-ocr": "Free OCR.",
    "qwen3-vl:8b": GENERAL, "qwen3-vl:30b": GENERAL, "qwen2.5vl:7b": GENERAL,
    # the default qwen3-vl tags are the thinking builds: with thinking off they still reason first and reached
    # the 2,048-token limit before answering on about a third of the images, so the instruct builds are measured too
    "qwen3-vl:8b-instruct": GENERAL, "qwen3-vl:30b-a3b-instruct": GENERAL,
    "gemma3:12b": GENERAL, "gemma4:12b": GENERAL, "mistral-small3.2:24b": GENERAL,
}
FENCE = re.compile(r"^\s*```[^\n]*\n(.*?)\n?```\s*$", re.S)


def slug(tag):
    return "vlm_" + re.sub(r"[^A-Za-z0-9.-]+", "_", tag)


def post(path, body, timeout=900):
    req = urllib.request.Request(OLLAMA + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main():
    images = sorted(glob.glob(f"{ROOT}/data/*.png") + glob.glob(f"{ROOT}/data/*.jpg"))
    path = f"{ROOT}/out/meta_vlm.json"
    meta = json.load(open(path)) if os.path.exists(path) else {"ollama": None, "models": {}}   # keep finished models
    try:
        with urllib.request.urlopen(OLLAMA + "/api/version", timeout=30) as r:
            meta["ollama"] = json.loads(r.read()).get("version")
    except Exception as e:  # noqa: BLE001
        meta["ollama"] = f"unknown ({e})"
    for tag, prompt in MODELS.items():
        if ONLY and tag not in ONLY:
            continue
        try:
            info = post("/api/show", {"model": tag}, 120)
        except Exception as e:  # noqa: BLE001 - one missing model must not stop the others
            print(tag, "show failed", str(e)[:120], flush=True)
            info = {}
        think = False if "thinking" in info.get("capabilities", []) else None
        meta["models"][tag] = {"prompt": prompt, "digest": info.get("details", {}), "seconds": [], "errors": 0,
                               "truncated": 0, "think": think}
        for run in (1, 2):
            out = f"{ROOT}/out/run{run}/{slug(tag)}"
            os.makedirs(out, exist_ok=True)
            for img in images:
                iid = os.path.splitext(os.path.basename(img))[0]
                t0 = time.time()
                try:
                    r = post("/api/generate", {"model": tag, "prompt": prompt, "stream": False,
                                               "images": [base64.b64encode(open(img, "rb").read()).decode()],
                                               **({"think": False} if think is False else {}),
                                               "options": {"temperature": 0, "seed": 42, "num_predict": 2048,
                                                           "num_ctx": 8192}})
                    text = r.get("response", "")
                    if r.get("done_reason") == "length":
                        meta["models"][tag]["truncated"] += 1
                except Exception as e:  # noqa: BLE001 - a failed image is scored as an empty output
                    text, meta["models"][tag]["errors"] = "", meta["models"][tag]["errors"] + 1
                    print(tag, iid, "error", str(e)[:120], flush=True)
                m = FENCE.match(text)
                open(f"{out}/{iid}.txt", "w", encoding="utf-8").write(m.group(1) if m else text)
                meta["models"][tag]["seconds"].append(round(time.time() - t0, 2))
            print(tag, f"run{run}", len(images), "images", flush=True)
        json.dump(meta, open(path, "w"), ensure_ascii=False, indent=1)
    print("VLM_DONE", flush=True)


if __name__ == "__main__":
    main()
