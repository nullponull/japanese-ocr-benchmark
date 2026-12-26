"""Turn an Aozora Bunko text file into plain reference text, split at its section headings.

Ruby (《…》 and the ｜ marker), editor notes (［＃…］), the header block and the colophon (底本…) are removed.
"""
import re

_KANJI = r"[\u3005\u3006\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff々〆〇ヶ]"


def clean(raw: bytes, ruby_as_reading: bool = False) -> str:
    """Plain text. With ruby_as_reading, a word that has ruby is replaced by its ruby (the reading the reader used)."""
    t = raw.decode("shift_jis", errors="replace").replace("\r\n", "\n")
    if ruby_as_reading:
        t = re.sub(r"｜([^《\n]+)《([^》]*)》", r"\2", t)
        t = re.sub(_KANJI + r"+《([^》]*)》", r"\1", t)
    parts = re.split(r"\n-{20,}\n", t)
    if len(parts) >= 3:
        body = parts[2]
    else:
        # files without the notation block start with the title and the author's name
        lines = [ln for ln in t.split("\n")]
        heads = [i for i, ln in enumerate(lines) if ln.strip()][:2]
        body = "\n".join(lines[heads[-1] + 1:]) if len(heads) == 2 else t
    body = body.split("\n底本：")[0]
    body = re.sub(r"《[^》]*》", "", body)
    body = body.replace("｜", "")
    body = re.sub(r"［＃[^］]*］", "", body)
    return body.strip()

def sections(body: str) -> list:
    """Split at lines that are only a kanji numeral (一, 二, …), the way these works mark sections."""
    lines = body.split("\n")
    out, cur = [], []
    for ln in lines:
        if re.fullmatch(r"\s*[一二三四五六七八九十]+\s*", ln):
            if cur:
                out.append("\n".join(cur).strip())
            cur = []
            continue
        cur.append(ln)
    if cur:
        out.append("\n".join(cur).strip())
    return [s for s in out if s]
