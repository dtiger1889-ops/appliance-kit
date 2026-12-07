#!/usr/bin/env python3
"""Download a candidate manual URL and check it is really the manual.

Usage:
    fetch_manual.py URL --out-dir KIT/manual --model GSD5560G00SS [--name "GE GSD5560G owner's manual"]

Checks: the response is a PDF (magic bytes, not just the content type), it opens
with pymupdf, and its text names the model or its series stem (GSD5560G -> GSD5500
counts too: manuals often list the series). Prints JSON with the saved path, page
count, which model strings were found, and a verdict: ok / wrong-model / not-pdf / failed.
A wrong-model file is kept under its name with a .unverified suffix so nothing is lost.
"""
import argparse
import json
import os
import re
import sys
import tempfile
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def model_patterns(model):
    """The full model, trimmed no shorter than its core (GSD5560G00SS -> ... GSD5560G), plus the series.

    Never a bare prefix like GSD55: that would accept a different model's manual (GSD5599).
    """
    m = re.sub(r"[^A-Z0-9]", "", model.upper())
    core = re.match(r"[A-Z]*\d+[A-Z]?", m)
    floor = max(len(core.group(0)) if core else len(m), 5)
    pats = {m[:n] for n in range(len(m), floor - 1, -1)}
    # Series form: GSD5560G -> GSD55 + "00" (GSD5500), the way manuals list families.
    d = re.match(r"([A-Z]+)(\d{2})(\d{2})", m)
    if d:
        pats.add(d.group(1) + d.group(2) + "00")
    return sorted(pats, key=len, reverse=True)


def found_patterns(model, raw_text):
    text = raw_text.upper().replace("-", "")
    forms = (re.sub(r"\s+", " ", text), re.sub(r"\s+", "", text))
    found = []
    for pattern in model_patterns(model):
        bounded = (r"(?<!\d)" if pattern[:1].isdigit() else "") + re.escape(pattern)
        bounded += r"(?!\d)" if pattern[-1:].isdigit() else ""
        if any(re.search(bounded, form) for form in forms):
            found.append(pattern)
    return found


def safe_name(s):
    return re.sub(r'[<>:"/\\|?*]+', "", s).strip() or "manual"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--name", default="")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)

    out = {"url": a.url, "path": None, "pages": 0, "found": [], "verdict": "failed", "error": None}
    tmp = None
    try:
        req = urllib.request.Request(a.url, headers={"User-Agent": UA, "Accept": "application/pdf,*/*"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
        if not data.startswith(b"%PDF"):
            out["verdict"] = "not-pdf"
            out["error"] = "The link did not return a PDF (often a web page that loads the manual with JavaScript)."
        else:
            base = a.name or os.path.basename(urllib.parse.urlparse(a.url).path) or "manual.pdf"
            base = safe_name(base)
            if not base.lower().endswith(".pdf"):
                base += ".pdf"
            path = os.path.join(a.out_dir, base)
            # Checked under a temporary name, so a bad candidate never replaces a good manual.
            fd, tmp = tempfile.mkstemp(dir=a.out_dir, suffix=".part")
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            try:
                import pymupdf
                with pymupdf.open(tmp) as doc:
                    out["pages"] = doc.page_count
                    text = "\n".join(p.get_text() for p in doc)
            except Exception:
                os.remove(tmp)
                raise
            out["found"] = found_patterns(a.model, text)
            if out["found"]:
                os.replace(tmp, path)
                out["verdict"] = "ok"
                out["path"] = path
            else:
                bad = path + ".unverified"
                os.replace(tmp, bad)
                out["path"] = bad
                out["verdict"] = "wrong-model"
                out["error"] = "The PDF does not mention this model or its series."
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)
    json.dump(out, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
