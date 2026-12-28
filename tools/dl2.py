#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Curl-based fetch helper for the maritime law library."""
import hashlib, json, os, shutil, subprocess, sys

# 原始法规库根目录：优先取环境变量 MARITIME_LAW_LIBRARY，否则回退到 ~/maritime-law-library
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.environ.get("MARITIME_LAW_LIBRARY", os.path.join(os.path.expanduser("~"), "maritime-law-library"))
BASE = LIB
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
TMP = os.path.join(BASE, "_work", "_tmp.bin")


def sha256(b):
    return hashlib.sha256(b).hexdigest()[:16]


def validate(path):
    with open(path, "rb") as f:
        head = f.read(1024)
    if head[:5] == b"%PDF-":
        try:
            from pypdf import PdfReader
            n = len(PdfReader(path).pages)
            return ("pdf", n, None)
        except Exception as e:
            return ("pdf", None, f"pdf parse: {e}")
    low = head.lower()
    if b"<html" in low or b"<!doctype" in low or b"<script" in low:
        return ("html", None, None)
    return ("unknown", None, head[:80].decode("utf-8", "replace"))


def download(row, timeout=120):
    rid, rel, url, referer = row
    dest = os.path.join(BASE, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = TMP + "." + rid.replace("/", "_")
    cmd = ["curl", "-sS", "-L", "-m", str(timeout), "-A", UA,
           "-o", tmp, "-w", "%{http_code}\t%{content_type}", url]
    if referer:
        cmd += ["-e", referer]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 20)
    except Exception as e:
        return {"id": rid, "ok": False, "err": f"curl: {e}", "url": url}
    out = (p.stdout or "").strip().split("\t")
    code = out[0] if out else "000"
    ctype = out[1] if len(out) > 1 else ""
    size = os.path.getsize(tmp) if os.path.exists(tmp) else 0
    if code != "200" or size < 300:
        if os.path.exists(tmp):
            os.remove(tmp)
        return {"id": rid, "ok": False, "err": f"HTTP {code}, {size} bytes", "url": url}
    shutil.move(tmp, dest)
    kind, pages, warn = validate(dest)
    with open(dest, "rb") as f:
        data = f.read()
    return {"id": rid, "ok": True, "rel": rel, "url": url, "status": code,
            "bytes": size, "kind": kind, "pages": pages,
            "sha256_16": sha256(data), "warn": warn, "ctype": ctype}


if __name__ == "__main__":
    tsv = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "_work", "items.tsv")
    rows = []
    with open(tsv, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split(" | ")
            if len(parts) < 3:
                continue
            rid, rel, url = parts[0].strip(" |"), parts[1].strip(" |"), parts[2].strip(" |")
            ref = parts[3].strip(" |") if len(parts) > 3 else ""
            rows.append((rid, rel, url, ref))
    logpath = os.path.join(BASE, "_work", "download_log.jsonl")
    okrecs = {}
    if os.path.exists(logpath):
        for line in open(logpath, encoding="utf-8"):
            try:
                rec = json.loads(line)
                if rec.get("ok"):
                    okrecs[rec["id"]] = rec
            except Exception:
                pass
    for row in rows:
        rec = okrecs.get(row[0])
        if rec and os.path.exists(os.path.join(BASE, rec["rel"])):
            print(f"SKIP {row[0]:<34} {rec['rel']}")
            continue
        rec = download(row)
        if rec.get("ok"):
            okrecs[rec["id"]] = rec
        with open(logpath, "w", encoding="utf-8") as f:
            for r in okrecs.values():
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        if rec["ok"]:
            print(f"OK  {rec['id']:<34} {rec['kind']:<7} pages={rec['pages']} {rec['bytes']:>9} bytes  {rec['rel']}")
        else:
            print(f"ERR {rec['id']:<34} {rec['err']}  {rec['url'][:110]}")
