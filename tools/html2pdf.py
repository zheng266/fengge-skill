#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fetch official HTML pages of laws and convert to PDF (reportlab, CID Chinese font)."""
import os, re, sys, subprocess, json, datetime

import requests
from bs4 import BeautifulSoup

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph,
                                Spacer, PageBreak)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER
from reportlab.lib.colors import HexColor

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
# 原始法规库根目录：优先取环境变量 MARITIME_LAW_LIBRARY，否则回退到 ~/maritime-law-library
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.environ.get("MARITIME_LAW_LIBRARY", os.path.join(os.path.expanduser("~"), "maritime-law-library"))
BASE = LIB
TMP = "/tmp/lawpages"
os.makedirs(TMP, exist_ok=True)

pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

NOISE = ["ICP备", "京公网", "版权所有", "关于我们", "联系我们", "网站地图", "扫一扫",
         "分享", "打印本页", "关闭窗口", "字体：", "字号", "微信", "微博", "责任编辑：",
         "来源：中国政府网", "扫一扫在手机打开当前页", "中国政府网", "国务院公报", "首页 >"]

CAND_SELECTORS = ["div.publicForms_text", "div.TRS_Editor", "div#UCAP-CONTENT", "div.article-content",
                  "div.article_con", "div.content_box", "div#zoom", "div.zoom", "div.content",
                  "div.article", "div#content", "div.detail", "div.main-txt", "div.text"]


def fetch(url, cookie=False):
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    r = s.get(url, timeout=45, allow_redirects=True)
    raw = r.content
    enc = r.apparent_encoding if r.encoding in (None, "ISO-8859-1") else r.encoding
    try:
        return raw.decode(enc or "utf-8", "replace")
    except Exception:
        return raw.decode("utf-8", "replace")


def extract(html):
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    title = ""
    if soup.title:
        title = soup.title.get_text(strip=True)
    for sel in CAND_SELECTORS:
        el = soup.select_one(sel)
        if el is not None:
            txt = el.get_text("\n", strip=True)
            if len(txt) > 1500:
                return title, el
    # fallback: div with most '第..条'
    best, score = None, 0
    for el in soup.find_all("div"):
        txt = el.get_text(" ", strip=True)
        n = len(re.findall(r"第[一二三四五六七八九十百零〇]+条", txt))
        if n > score:
            best, score = el, n
    if best is not None and score >= 5:
        return title, best
    body = soup.body or soup
    return title, body


def paras_from(el):
    out = []
    for node in el.find_all(["p", "div", "h1", "h2", "h3", "li", "tr"], recursive=True):
        # only leaf-ish blocks
        if node.find(["p", "div", "tr", "table", "ul", "ol"]):
            continue
        txt = node.get_text(" ", strip=True)
        txt = re.sub(r"\s+", " ", txt).replace("\u3000", " ").strip()
        if len(txt) < 2:
            continue
        if any(n in txt for n in NOISE):
            continue
        if txt not in out:
            out.append(txt)
    if len("".join(out)) < 500:  # fallback raw lines
        lines = [re.sub(r"\s+", " ", x).strip() for x in el.get_text("\n").split("\n")]
        out = [x for x in lines if len(x) > 1 and not any(n in x for n in NOISE)]
    return out


def build_pdf(title, source_url, paras, out_pdf):
    doc = BaseDocTemplate(out_pdf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                          topMargin=20 * mm, bottomMargin=18 * mm,
                          title=title, author="official web text")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont("STSong-Light", 8)
        canvas.setFillColor(HexColor("#666666"))
        canvas.drawCentredString(A4[0] / 2.0, 10 * mm, "第 %d 页" % d.page)
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=footer)])
    st_title = ParagraphStyle("t", fontName="STSong-Light", fontSize=17, leading=26,
                              alignment=TA_CENTER, spaceAfter=6)
    st_src = ParagraphStyle("s", fontName="STSong-Light", fontSize=8, leading=12,
                            textColor=HexColor("#555555"), alignment=TA_CENTER, spaceAfter=14)
    st_body = ParagraphStyle("b", fontName="STSong-Light", fontSize=10.5, leading=17.5,
                             alignment=TA_JUSTIFY, firstLineIndent=21, spaceAfter=2,
                             wordWrap="CJK")
    flow = [Paragraph(esc(title), st_title),
            Paragraph(esc("来源：" + source_url + "（官方网页文本，本地排版生成，仅供检索参考）"), st_src)]
    for p in paras:
        flow.append(Paragraph(esc(p), st_body))
    doc.build(flow)


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace("｡", "。").replace("　", " "))


if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    log = []
    for it in cfg:
        name, url, out, disp_title = it["name"], it["url"], it["out"], it["title"]
        try:
            html = fetch(url)
            raw_title, el = extract(html)
            paras = paras_from(el)
            nchars = sum(len(p) for p in paras)
            if nchars < it.get("min_chars", 3000):
                print("WARN short", name, nchars, "raw_title", raw_title[:50], flush=True)
                continue
            out_pdf = os.path.join(BASE, out)
            os.makedirs(os.path.dirname(out_pdf), exist_ok=True)
            build_pdf(disp_title, url, paras, out_pdf)
            nb = os.path.getsize(out_pdf)
            print("OK", name, "chars", nchars, "paras", len(paras), "bytes", nb, flush=True)
            log.append({"name": name, "url": url, "out": out, "chars": nchars,
                        "bytes": nb, "paras": len(paras), "raw_title": raw_title})
        except Exception as e:
            print("ERR", name, type(e).__name__, e, flush=True)
    json.dump(log, open(os.path.join(BASE, "_work", "html2pdf_log.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
