#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""海事法规库离线检索器（零第三方依赖，仅 Python 标准库）。

用法示例：
  python3 scripts/search.py --query "油污损害责任" --top 8
  python3 scripts/search.py --doc CN-L-011 --article "第二百零八条" --full
  python3 scripts/search.py --query "最低安全配员" --status 现行 --top 5
  python3 scripts/search.py --stats

环境变量：
  MARITIME_LAW_LIBRARY  法规库根目录（含 01_国际公约与规则 等子目录）
"""
import os, sys, json, re, argparse, collections

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
INDEX = os.path.join(DATA, "index.json")
CHUNKS = os.path.join(DATA, "chunks.jsonl")
CHUNKS_ZIP = os.path.join(DATA, "chunks.jsonl.zip")
LIBTXT = os.path.join(DATA, "library_path.txt")


def load_index():
    return json.load(open(INDEX, encoding="utf-8"))


def load_chunks():
    """切片语料：优先读未压缩 JSONL；未提供时读归档 zip（保持原文逐字保真）。"""
    if os.path.exists(CHUNKS):
        with open(CHUNKS, encoding="utf-8") as f:
            return [json.loads(line) for line in f]
    if os.path.exists(CHUNKS_ZIP):
        import zipfile
        with zipfile.ZipFile(CHUNKS_ZIP) as z:
            name = "chunks.jsonl" if "chunks.jsonl" in z.namelist() else z.namelist()[0]
            raw = z.read(name).decode("utf-8")
        return [json.loads(line) for line in raw.split("\n") if line.strip()]
    raise FileNotFoundError("未找到切片语料：data/chunks.jsonl 或 data/chunks.jsonl.zip")


def library_root(arg=None):
    if arg:
        return arg
    if os.environ.get("MARITIME_LAW_LIBRARY"):
        return os.environ["MARITIME_LAW_LIBRARY"]
    if os.path.exists(LIBTXT):
        for line in open(LIBTXT, encoding="utf-8").read().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if os.path.isdir(line):
                return line
            break
    for cand in ("海事法规库", "maritime-law-library"):
        if os.path.isdir(os.path.join(os.getcwd(), cand)):
            return os.path.join(os.getcwd(), cand)
    return ""


def citation(doc):
    eff = doc.get("施行/生效日") or "施行日未标注"
    return f"{doc['id']}｜{doc['名称']}｜{eff}｜{doc['状态']}"


def time_warning(doc, query=""):
    w = []
    if doc["状态"] == "已废止":
        w.append("**已废止**：不得作为现行依据，仅作历史对照")
    elif doc["状态"] == "未生效":
        w.append("**未生效/未加入**：不得作为现行强制依据")
    if "海洋环境保护法" in doc["名称"] and doc["状态"] == "已废止":
        w.append("海洋环保事项应优先适用《生态环境法典》（2026-08-15 施行，已废止《海洋环境保护法》）")
    if "海商法" in doc["名称"] and "2025" in doc.get("文件名", "") and "2026-05-01" in query:
        w.append("《海商法》2025 修订自 2026-05-01 施行")
    if "官方网页" in doc.get("获取方式", ""):
        w.append("据官方网页文本整理（非官方 PDF 排版）")
    if doc.get("coverage") == "scan_only":
        w.append("无文本层扫描件：本技能不含条文切片，须按相对路径打开原 PDF 视觉核对，禁止凭记忆引述条款")
    return w


def score(text, terms):
    t = text.lower()
    return sum(t.count(q.lower()) for q in terms)


def title_score(doc, terms):
    """标题级打分：整串优先；长词退化为 3 字滑窗子串，兼顾中文无分词的召回。"""
    t = (doc["名称"] + " " + doc["文件名"]).lower()
    total = 0
    for q in terms:
        ql = q.lower()
        if ql in t:
            total += 2
        elif len(ql) >= 4:
            grams = {ql[i:i + 3] for i in range(len(ql) - 2)}
            hit = sum(1 for g in grams if g in t)
            total += min(hit, 2) * 0.5
    return total


def main():
    ap = argparse.ArgumentParser(description="海事法规库离线检索")
    ap.add_argument("--query", "-q", default="", help="关键词，空格分隔，按命中频次排序")
    ap.add_argument("--doc", "-d", default="", help="限定文档 id，如 CN-L-011")
    ap.add_argument("--article", "-a", default="", help="限定条号，如 第二百零八条 / Article 5")
    ap.add_argument("--category", "-c", default="", help="按类别筛选（子串匹配）")
    ap.add_argument("--status", "-s", default="", help="按状态筛选：现行 / 未生效 / 已废止")
    ap.add_argument("--top", "-n", type=int, default=8, help="输出命中切片数（默认 8）")
    ap.add_argument("--full", action="store_true", help="输出切片全文而非 320 字摘录")
    ap.add_argument("--stats", action="store_true", help="输出库覆盖度统计")
    ap.add_argument("--library", default="", help="原法规库根目录（用于扫描件定位）")
    args = ap.parse_args()

    idx = load_index()
    by_id = {d["id"]: d for d in idx}
    root = library_root(args.library)

    if args.stats:
        print("=== 覆盖度统计 ===")
        print("文档总数:", len(idx))
        print("按状态:", dict(collections.Counter(d["状态"] for d in idx)))
        print("按类别:", dict(collections.Counter(d["类别"] for d in idx)))
        print("按覆盖:", dict(collections.Counter(d["coverage"] for d in idx)))
        print("按切片粒度:", dict(collections.Counter(d["granularity"] for d in idx)))
        chunks = load_chunks()
        print("切片总数:", len(chunks))
        print("原库路径:", root or "未配置（扫描件需手动指定 --library）")
        return

    terms = [t for t in re.split(r"\s+", args.query.strip()) if t]
    if not terms and not args.doc and not args.category and not args.status:
        ap.error("请提供 --query / --doc / --category / --status 之一")

    docs = idx
    if args.doc:
        docs = [d for d in docs if d["id"].upper() == args.doc.upper()]
        if not docs:
            print(f"[未找到文档] {args.doc}")
            return
    if args.category:
        docs = [d for d in docs if args.category in d["类别"] or args.category in d.get("子类", "")]
    if args.status:
        docs = [d for d in docs if d["状态"] == args.status]
    docids = {d["id"] for d in docs}

    chunks = load_chunks()
    hits = []
    for c in chunks:
        if c["doc_id"] not in docids:
            continue
        if args.article:
            blob = c["article"] + " " + c["chapter"]
            if args.article.lower() not in blob.lower():
                continue
        if terms:
            s = score(c["text"] + " " + c["article"] + " " + c["chapter"], terms)
            if s <= 0:
                continue
        else:
            s = 1
        hits.append((s, c))
    hits.sort(key=lambda x: -x[0])

    # 文档级命中（标题/文件名含关键词；多词按 OR 匹配，避免整串不在标题时漏检）
    doc_hits = []
    for d in docs:
        s = title_score(d, terms) if terms else 1
        if s > 0:
            doc_hits.append((s, d))
    doc_hits.sort(key=lambda x: -x[0])

    print("=== 命中文档（按相关度，含时效提示）===")
    shown = 0
    for _, d in doc_hits:
        if args.query and shown >= 12:
            break
        print(f"[{citation(d)}]  覆盖={d['coverage']} 粒度={d['granularity']} 切片={d['chunk_count']}")
        for w in time_warning(d, args.query):
            print("   ! " + w)
        p = os.path.join(root, d["相对路径"]) if root else d["相对路径"]
        if d["coverage"] == "scan_only":
            print("   原文路径: " + p)
        shown += 1
    if not doc_hits:
        print("（文档级匹配为空：关键词未出现在法规名称中；正文命中见下）" if hits
              else "（无匹配文档）")

    print(f"\n=== 命中切片（共 {len(hits)} 条，显示前 {min(args.top, len(hits))} 条）===")
    for s, c in hits[:args.top]:
        d = by_id.get(c["doc_id"], {})
        loc = " / ".join(x for x in (c.get("chapter", ""), c.get("article", "")) if x)
        pages = ("第 " + ",".join(str(p) for p in c["pages"][:8]) + " 页") if c.get("pages") else ""
        txt = c["text"] if args.full else c["text"][:320]
        if not args.full and len(c["text"]) > 320:
            txt += " …"
        print(f"\n-- {c['chunk_id']} | {d.get('名称','')} | {loc} | {pages} | 命中={s}")
        print("   " + txt.replace("\n", " "))
    if hits:
        print("\n=== 引用格式示例 ===")
        d0 = by_id.get(hits[0][1]["doc_id"], {})
        if d0:
            print(citation(d0) + "｜" + (hits[0][1].get("article") or hits[0][1]["chunk_id"]))
            if "官方网页" in d0.get("获取方式", ""):
                print("注：据官方网页文本整理")


if __name__ == "__main__":
    main()
