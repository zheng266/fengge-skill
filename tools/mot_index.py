#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Crawl law.mot.gov.cn current-law index (1394 records) into TSV."""
import re, sys, time, json, os
from concurrent.futures import ThreadPoolExecutor
import requests

BASE = "http://law.mot.gov.cn/LawSearch/listSearchResult.action"
HDR = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}
# 原始法规库根目录：优先取环境变量 MARITIME_LAW_LIBRARY，否则回退到 ~/maritime-law-library
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.environ.get("MARITIME_LAW_LIBRARY", os.path.join(os.path.expanduser("~"), "maritime-law-library"))
OUT = os.path.join(LIB, "_work", "mot_index.tsv")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

def fetch(page):
    params = {"page_jsp": page, "s_title": "", "s_validity": "", "s_legalValidity": "",
              "s_publishOrg": "", "s_publishDateS": "", "s_publishDateE": "",
              "s_effectiveDateS": "", "s_effectiveDateE": "", "s_referenceNumber": ""}
    for attempt in range(3):
        try:
            r = requests.get(BASE, params=params, headers=HDR, timeout=40)
            if r.status_code == 200 and len(r.text) > 2000:
                return r.text
        except Exception as e:
            pass
        time.sleep(1.5)
    return ""

def parse(html):
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        m = re.search(r'showLaw\.action\?law\.id=(\d+)[^>]*>(.*?)</a>', tr, re.S)
        if not m:
            continue
        lid, name = m.group(1), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip() for c in tds]
        # typical: [name, 文号, 发布日期, 实施日期, 访问量]
        docno = cells[1] if len(cells) > 1 else ""
        pub = cells[2] if len(cells) > 2 else ""
        eff = cells[3] if len(cells) > 3 else ""
        rows.append((lid, name, docno, pub, eff))
    return rows

if __name__ == "__main__":
    first = fetch(1)
    tot = re.search(r"共有\s*&nbsp;\s*<b>(\d+)</b>", first)
    pages = re.search(r"第\s*&nbsp;\s*<b>\d+\s*/\s*(\d+)</b>", first)
    total = int(tot.group(1)) if tot else 0
    npages = int(pages.group(1)) if pages else 1
    print("total", total, "pages", npages, flush=True)
    htmls = {1: first}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for p, h in zip(range(2, npages + 1), ex.map(fetch, range(2, npages + 1))):
            htmls[p] = h
    seen, out = set(), []
    for p in range(1, npages + 1):
        h = htmls.get(p, "")
        rs = parse(h)
        if not rs:
            print("WARN empty page", p, len(h), flush=True)
        for r in rs:
            if r[0] in seen:
                continue
            seen.add(r[0])
            out.append(r)
    with open(OUT, "w", encoding="utf-8") as f:
        for r in out:
            f.write(" | ".join(r) + "\n")
    print("wrote", len(out), "->", OUT)
