#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Crawl law.mot.gov.cn currently-valid laws by legalValidity (1=法律,2=行政法规,3=部颁规章)."""
import re, time, os
from concurrent.futures import ThreadPoolExecutor
import requests

BASE = "http://law.mot.gov.cn/LawSearch/listSearchResult.action"
HDR = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}
# 原始法规库根目录：优先取环境变量 MARITIME_LAW_LIBRARY，否则回退到 ~/maritime-law-library
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.environ.get("MARITIME_LAW_LIBRARY", os.path.join(os.path.expanduser("~"), "maritime-law-library"))
WD = os.path.join(LIB, "_work")
os.makedirs(WD, exist_ok=True)

def fetch(page, lv):
    params = {"page_jsp": page, "s_title": "", "s_validity": "1", "s_legalValidity": lv,
              "s_publishOrg": "", "s_publishDateS": "", "s_publishDateE": "",
              "s_effectiveDateS": "", "s_effectiveDateE": "", "s_referenceNumber": ""}
    for _ in range(3):
        try:
            r = requests.get(BASE, params=params, headers=HDR, timeout=40)
            if r.status_code == 200 and len(r.text) > 2000:
                return r.text
        except Exception:
            pass
        time.sleep(1.2)
    return ""

def parse(html):
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        m = re.search(r'showLaw\.action\?law\.id=(\d+)[^>]*>(.*?)</a>', tr, re.S)
        if not m:
            continue
        lid, name = m.group(1), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        c = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip() for x in tds]
        rows.append((lid, name, c[1] if len(c) > 1 else "", c[2] if len(c) > 2 else "", c[3] if len(c) > 3 else ""))
    return rows

for lv, tag in (("1", "law"), ("2", "admin"), ("3", "dept")):
    first = fetch(1, lv)
    tot = re.search(r"共有\s*&nbsp;\s*<b>(\d+)</b>", first)
    pg = re.search(r"第\s*&nbsp;\s*<b>\d+\s*/\s*(\d+)</b>", first)
    total = int(tot.group(1)) if tot else 0
    npages = int(pg.group(1)) if pg else 1
    print(tag, "total", total, "pages", npages, flush=True)
    htmls = {1: first}
    if npages > 1:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for p, h in zip(range(2, npages + 1), ex.map(lambda p: fetch(p, lv), range(2, npages + 1))):
                htmls[p] = h
    seen, out = set(), []
    for p in range(1, npages + 1):
        for r in parse(htmls.get(p, "")):
            if r[0] not in seen:
                seen.add(r[0]); out.append(r)
    with open(os.path.join(WD, f"mot_valid_{tag}.tsv"), "w", encoding="utf-8") as f:
        for r in out:
            f.write(" | ".join(r) + "\n")
    print("  wrote", len(out))
