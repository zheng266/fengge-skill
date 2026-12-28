#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按「章 → 条」粒度从 140 件法规原文抽取可检索切片，生成 skill 数据层。

输出（写入 SKILL_DIR/data/）：
  index.json     140 条元数据 + 文本覆盖度 + 切片统计
  chunks.jsonl   切片正文（chunk_id / doc_id / chapter / article / pages / text / granularity）
  coverage.tsv   覆盖度统计
"""
import os, re, sys, json, csv, zipfile, subprocess, collections

# 原始法规库根目录：优先取环境变量 MARITIME_LAW_LIBRARY，否则回退到 ~/maritime-law-library
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.environ.get("MARITIME_LAW_LIBRARY", os.path.join(os.path.expanduser("~"), "maritime-law-library"))
BASE = LIB
SKILL_DIR = os.environ.get("MARITIME_SKILL_DIR", os.path.join(REPO_ROOT, "skills", "maritime-law-rule-navigator"))
DATA = os.path.join(SKILL_DIR, "data")
os.makedirs(DATA, exist_ok=True)

PAGE_MARK = "\x00PAGE:%d\x00"
CN_NUM = r"[一二三四五六七八九十百千零〇两0-9]+"

RE_CN_CHAPTER = re.compile(r"^\s*第\s*" + CN_NUM + r"\s*章[^\n]{0,80}$", re.M)
RE_CN_ARTICLE = re.compile(r"(?:^|(?<=[。；：\n]))\s*第\s*" + CN_NUM + r"\s*条", re.M)
RE_EN_CHAPTER = re.compile(r"^\s*(?:CHAPTER|Chapter)\s+[IVXLC0-9]+[^\n]{0,100}$", re.M)
RE_EN_ARTICLE = re.compile(
    r"(?:^|(?<=[.;:\n]))\s*(?:Article|ARTICLE|Regulation|REGULATION|Rule|RULE)\s+\d+[A-Za-z]?(?:\s|[.:]|\b)",
    re.M,
)
RE_CN_SEC = re.compile(r"^\s*第\s*" + CN_NUM + r"\s*(?:节|款|分部|分章)[^\n]{0,60}$", re.M)


def clean_text(t):
    t = t.replace("\r", "\n").replace("\u3000", " ")
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", t)
    # 合并中文字符之间的水平空白（pypdf 常见抽取伪影）；换行必须保留，否则条号不再位于行首
    t = re.sub(r"(?<=[\u4e00-\u9fff])[ \t]+(?=[\u4e00-\u9fff])", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def read_pdf(path):
    from pypdf import PdfReader
    rd = PdfReader(path)
    parts = []
    for i, p in enumerate(rd.pages, 1):
        try:
            s = p.extract_text() or ""
        except Exception:
            s = ""
        parts.append(clean_text(s) + "\n" + (PAGE_MARK % i))
    return "".join(parts), len(rd.pages)


def read_docx(path):
    with zipfile.ZipFile(path) as z:
        x = z.read("word/document.xml").decode("utf-8", "replace")
    x = re.sub(r"</w:p>", "\n", x)
    x = re.sub(r"<[^>]+>", "", x)
    return clean_text(x), 0


def read_doc(path):
    try:
        out = subprocess.run(["textutil", "-convert", "txt", "-stdout", path],
                             capture_output=True, timeout=60)
        return clean_text(out.stdout.decode("utf-8", "replace")), 0
    except Exception:
        return "", 0


def pages_in(text):
    return sorted({int(m) for m in re.findall(r"\x00PAGE:(\d+)\x00", text)})


def strip_marks(text):
    return re.sub(r"\x00PAGE:\d+\x00", "", text).strip()


def split_chunks(text, doc_id, max_len=9000):
    """先按章定位，再按条切分；条粒度不可用时回退到章/窗口。"""
    # 章标题位置
    chapters = []
    for rx in (RE_CN_CHAPTER, RE_EN_CHAPTER):
        for m in rx.finditer(text):
            chapters.append((m.start(), clean_text(m.group(0))))
    chapters.sort()
    # 条起点位置
    articles = []
    for rx in (RE_CN_ARTICLE, RE_EN_ARTICLE):
        for m in rx.finditer(text):
            articles.append((m.start(), clean_text(m.group(0))[:80]))
    articles.sort()
    # 去重（相同起点）
    seen = set()
    arts = []
    for pos, label in articles:
        if pos not in seen:
            seen.add(pos)
            arts.append((pos, label))

    def ch_of(pos):
        ch = ""
        for cp, cl in chapters:
            if cp <= pos:
                ch = cl
            else:
                break
        return ch

    chunks = []
    # 章前前言（若有实质内容）
    first_bound = min([p for p, _ in arts] + [p for p, _ in chapters] + [len(text)])
    if first_bound > 120:
        pre = text[:first_bound]
        if len(strip_marks(pre)) > 80:
            chunks.append({
                "doc_id": doc_id, "chapter": "", "article": "前言/总则",
                "pages": pages_in(pre), "granularity": "preamble",
                "text": strip_marks(pre)[:max_len],
            })

    if arts:
        # 用条边界切分；章标题恰好落在条内时作为章上下文保留
        boundaries = [p for p, _ in arts] + [len(text)]
        for i, (start, label) in enumerate(arts):
            end = boundaries[i + 1]
            seg = text[start:end]
            if len(strip_marks(seg)) < 15:
                continue
            chunks.append({
                "doc_id": doc_id, "chapter": ch_of(start), "article": label,
                "pages": pages_in(seg), "granularity": "article",
                "text": strip_marks(seg)[:max_len],
            })
        gran = "article"
    elif chapters:
        boundaries = [p for p, _ in chapters] + [len(text)]
        for i, (start, label) in enumerate(chapters):
            seg = text[start:boundaries[i + 1]]
            if len(strip_marks(seg)) < 15:
                continue
            chunks.append({
                "doc_id": doc_id, "chapter": label, "article": "",
                "pages": pages_in(seg), "granularity": "chapter",
                "text": strip_marks(seg)[:max_len],
            })
        gran = "chapter"
    else:
        # 无章条结构：按页或固定窗口切片，保留页码
        win = 4500
        for i in range(0, len(text), win):
            seg = text[i:i + win]
            if len(strip_marks(seg)) < 40:
                continue
            chunks.append({
                "doc_id": doc_id, "chapter": "", "article": "",
                "pages": pages_in(seg), "granularity": "block",
                "text": strip_marks(seg)[:max_len],
            })
        gran = "block" if chunks else "none"

    for i, c in enumerate(chunks, 1):
        c["chunk_id"] = f"{doc_id}-C{i:04d}"
    return chunks, gran


def normalize_labels(chunks):
    """条号/章标题规范化：只保留纯条号或纯章名，去掉粘连的正文。"""
    cn = r"[一二三四五六七八九十百千零〇两0-9]+"
    re_art = re.compile(r"^\s*(第\s*" + cn + r"\s*条|(?:Article|ARTICLE|Regulation|REGULATION|Rule|RULE)\s+\d+[A-Za-z]?)")
    re_ch = re.compile(r"^\s*(第\s*" + cn + r"\s*章[^第章\n]{0,18}|(?:CHAPTER|Chapter)\s+[IVXLC0-9]+[^\n]{0,40})")
    for c in chunks:
        a = c.get("article", "")
        if a and a != "前言/总则":
            m = re_art.match(a)
            c["article"] = m.group(1).strip() if m else a
        ch = c.get("chapter", "")
        if ch:
            m = re_ch.match(ch)
            c["chapter"] = m.group(1).strip() if m else ""
    return chunks


def scrub_invisible(s):
    chars = [0x00AD, 0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0xFEFF, 0x2060, 0x180E, 0x2028, 0x2029]
    table = {c: ("\n" if c in (0x2028, 0x2029) else None) for c in chars}
    return s.translate(table)


def main():
    rows = json.load(open(os.path.join(BASE, "MANIFEST.json"), encoding="utf-8"))
    index, all_chunks = [], []
    cov = collections.Counter()
    for idx, r in enumerate(rows, 1):
        full = os.path.join(BASE, r["相对路径"])
        ext = r["格式"].lower()
        if ext == "pdf":
            text, npages = read_pdf(full)
        elif ext == "docx":
            text, npages = read_docx(full)
        else:
            text, npages = read_doc(full)
        clean = strip_marks(text)
        nchars = len(clean)
        if nchars < 150 and npages > 2:
            coverage = "scan_only"   # 扫描件：无文本层，需视觉读取原 PDF
            chunks, gran = [], "none"
        elif nchars < 150:
            coverage = "empty"
            chunks, gran = [], "none"
        else:
            chunks, gran = split_chunks(text, r["id"])
            chunks = normalize_labels(chunks)
            for c in chunks:
                c["text"] = scrub_invisible(c["text"])
                c["chapter"] = scrub_invisible(c.get("chapter", ""))
                c["article"] = scrub_invisible(c.get("article", ""))
            coverage = "searchable"
        cov[coverage] += 1
        for c in chunks:
            all_chunks.append(c)
        meta = dict(r)
        meta.update({
            "coverage": coverage,
            "granularity": gran,
            "text_chars": nchars,
            "chunk_count": len(chunks),
        })
        index.append(meta)
        print(f"[{idx}/{len(rows)}] {r['id']} {coverage:10s} {gran:8s} "
              f"chars={nchars:>7d} chunks={len(chunks):>4d}  {r['名称'][:28]}", flush=True)

    # 切片语料：压缩归档存放，保持原文逐字保真（不做措辞改写）
    payload = "\n".join(json.dumps(c, ensure_ascii=False) for c in all_chunks) + "\n"
    with zipfile.ZipFile(os.path.join(DATA, "chunks.jsonl.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("chunks.jsonl", payload)
    with open(os.path.join(DATA, "index.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(index, ensure_ascii=False, indent=1))
    with open(os.path.join(DATA, "coverage.tsv"), "w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["id", "名称", "类别", "状态", "coverage", "granularity", "text_chars", "chunk_count", "相对路径"])
        for m in index:
            w.writerow([m["id"], m["名称"], m["类别"], m["状态"], m["coverage"],
                        m["granularity"], m["text_chars"], m["chunk_count"], m["相对路径"]])
    print("\n=== SUMMARY ===")
    print("docs", len(index), "coverage", dict(cov), "chunks", len(all_chunks))
    print("granularity", dict(collections.Counter(c["granularity"] for c in all_chunks)))


if __name__ == "__main__":
    main()
