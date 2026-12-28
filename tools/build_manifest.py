#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build MANIFEST.tsv / MANIFEST.json from the library folder + logs."""
import os, re, json, hashlib, csv, datetime

# 原始法规库根目录：优先取环境变量 MARITIME_LAW_LIBRARY，否则回退到 ~/maritime-law-library
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.environ.get("MARITIME_LAW_LIBRARY", os.path.join(os.path.expanduser("~"), "maritime-law-library"))
BASE = LIB
WD = os.path.join(BASE, "_work")

# ---------------- static metadata for international files (stem -> dict) ----------------
INTL = {
 "SOLAS1974_国际海上人命安全公约_中文本": ("SOLAS 1974 国际海上人命安全公约", "1974-11-01", "1980-05-25", "CHN缔约国"),
 "SOLAS1988议定书_中文本": ("SOLAS 1988年议定书", "1988-11-11", "2000-02-03", "CHN缔约国"),
 "COLREG1972_国际海上避碰规则_中文本": ("1972年国际海上避碰规则公约", "1972-10-20", "1977-07-15", "CHN缔约国"),
 "LL1966_国际船舶载重线公约_中文本": ("1966年国际载重线公约", "1966-04-05", "1968-07-21", "CHN缔约国"),
 "LL1988议定书_中文本": ("1966年国际载重线公约1988年议定书", "1988-11-11", "2000-02-03", "CHN缔约国"),
 "TONNAGE1969_国际船舶吨位丈量公约_中文本": ("1969年国际船舶吨位丈量公约", "1969-06-23", "1982-07-18", "CHN缔约国"),
 "STCW1978_海员培训发证和值班标准国际公约_中文本": ("STCW 1978 海员培训、发证和值班标准国际公约", "1978-07-07", "1984-04-28", "CHN缔约国（2010马尼拉修正案）"),
 "MARPOL7378_公约与1978年议定书_中文本": ("MARPOL 73/78 防污公约及1978年议定书", "1973-11-02", "1983-10-02", "CHN缔约国"),
 "MARPOL综合文本2022_补遗2024-05_English": ("MARPOL综合文本2022（2024-05补遗）", "", "", ""),
 "MARPOL综合文本2022_补遗2026-03_English": ("MARPOL综合文本2022（2026-03补遗）", "", "", ""),
 "BWM2004_压载水管理公约_中文本": ("2004年国际船舶压载水和沉积物控制与管理公约", "2004-02-13", "2017-09-08", "CHN缔约国"),
 "AFS2001_国际控制船舶有害防污底系统公约_中文本": ("2001年国际控制船舶有害防污底系统公约", "2001-10-05", "2008-09-17", "CHN缔约国"),
 "OPRC1990_国际油污防备响应和合作公约_中文本": ("1990年国际油污防备、反应和合作公约", "1990-11-30", "1995-05-13", "CHN缔约国"),
 "INTERVENTION1969_国际干预公海油污事故公约_中文本": ("1969年国际干预公海油污事故公约", "1969-11-29", "1975-05-06", "CHN缔约国"),
 "MLC2006_海事劳工公约_中文本": ("2006年海事劳工公约", "2006-02-23", "2013-08-20", "CHN缔约国"),
 "CLC1992_国际油污损害民事责任公约_中文本": ("1992年国际油污损害民事责任公约", "1992-11-27", "1996-05-30", "CHN缔约国"),
 "FUND1992_国际油污损害赔偿基金公约_中文本": ("1992年国际油污损害赔偿基金公约", "1992-11-27", "1996-05-30", "CHN缔约国"),
 "BUNKERS2001_国际燃油污染损害民事责任公约_中文本": ("2001年国际燃油污染损害民事责任公约", "2001-03-23", "2008-11-21", "CHN缔约国"),
 "LLMC1996_海事索赔责任限制公约1996年议定书_中文本": ("1976年海事索赔责任限制公约1996年议定书", "1996-05-02", "2004-05-13", "CHN缔约国"),
 "NAIROBI2007_内罗毕国际船舶残骸清除公约_中文本": ("2007年内罗毕国际船舶残骸清除公约", "2007-05-23", "2015-04-14", "CHN缔约国"),
 "SALVAGE1989_国际救助公约_中文本": ("1989年国际救助公约", "1989-04-28", "1996-07-14", "CHN缔约国"),
 "ATHENS1974_海上旅客及其行李运输雅典公约_中文本": ("1974年海上旅客及其行李运输雅典公约", "1974-12-13", "1987-04-28", "CHN未加入（参考）"),
 "HamburgRules1978_汉堡规则_English": ("1978年联合国海上货物运输公约（汉堡规则）", "1978-03-31", "1992-11-01", "CHN未加入"),
 "MLETR2017_电子可转让记录示范法_English": ("UNCITRAL电子可转让记录示范法（MLETR）", "2017-07-13", "", "示范法（非条约）"),
 "NewYorkConvention1958_纽约公约_English": ("1958年承认及执行外国仲裁裁决公约（纽约公约）", "1958-06-10", "1959-06-07", "CHN缔约国"),
 "NewYorkConvention1958_纽约公约_中文本": ("1958年承认及执行外国仲裁裁决公约（纽约公约）", "1958-06-10", "1959-06-07", "CHN缔约国"),
 "CISG1980_联合国国际货物销售合同公约_中文本": ("联合国国际货物销售合同公约（CISG）", "1980-04-11", "1988-01-01", "CHN缔约国"),
 "UNCLOS1982_联合国海洋法公约_中文": ("1982年联合国海洋法公约", "1982-12-10", "1994-11-16", "CHN缔约国"),
 "UNCLOS1982_联合国海洋法公约_English": ("1982年联合国海洋法公约", "1982-12-10", "1994-11-16", "CHN缔约国"),
 "BBNJ协定_2023_中文": ("BBNJ协定（国家管辖范围以外区域海洋生物多样性）", "2023-06-19", "2026-01-17", "CHN缔约国"),
 "BBNJ协定_2023_English": ("BBNJ协定（国家管辖范围以外区域海洋生物多样性）", "2023-06-19", "2026-01-17", "CHN缔约国"),
 "SUA1988_制止危及海上航行安全非法行为公约_中文本": ("1988年制止危及海上航行安全非法行为公约", "1988-03-10", "1992-03-01", "CHN缔约国"),
 "RotterdamRules2008_鹿特丹规则_English_未生效": ("2008年联合国全程或部分海上国际货物运输合同公约（鹿特丹规则）", "2008-12-11", "", "未生效；CHN未签署"),
}

CN_EXTRA = {
 "海洋环境保护法_2023修订_2026-08-15废止": ("已废止（2026-08-15被《生态环境法典》废止）", "主席令第12号", "2023-10-24", "2024-01-01", "官方网页→本地排版PDF"),
 "海商法_2025修订_2026-05-01施行": ("现行", "主席令第58号", "2025-10-28", "2026-05-01", "官方PDF（海事局）"),
 "国际海运条例_2025第五次修订": ("现行", "国务院令", "2025-09-28", "2002-01-01", "官方PDF（交通部法规库）"),
 "海洋环境保护法_2023修订": ("已废止（2026-08-15被生态环境法典废止）", "主席令第12号", "2023-10-24", "2024-01-01", "官方网页→本地排版PDF"),
 "海事诉讼特别程序法_1999": ("现行", "主席令第28号", "1999-12-25", "2000-07-01", "官方网页→本地排版PDF"),
 "船舶吨税法_2018修正": ("现行", "主席令第85号（2018修正）", "2017-12-27", "2018-07-01", "官方网页（财政部法规库）→本地排版PDF"),
 "仲裁法_2025修订_2026-03-01施行": ("现行", "主席令", "2025-09-12", "2026-03-01", "官方网页（司法部）→本地排版PDF"),
 "海警法_2021": ("现行", "主席令第71号", "2021-01-22", "2021-02-01", "官方网页（中国海警局）→本地排版PDF"),
 "对外贸易法_2025修订_2026-03-01施行": ("现行", "主席令第67号", "2025-12-27", "2026-03-01", "官方网页（中国人大网）→本地排版PDF"),
 "生态环境法典_2026-03-12通过_2026-08-15施行": ("现行", "全国人大", "2026-03-12", "2026-08-15", "官方DOC（长江海事局附件）"),
}

# folder -> (层级/类别, 子类)
CN_TOPICS = [
    ("船员与劳工", ["船员", "海员", "值班", "适任", "培训", "外派", "最低安全配员", "海员证"]),
    ("防污染与应急", ["污染", "油污", "岸电", "防污", "拆船", "应急", "生态环境法典", "海洋环境"]),
    ("船舶与检验", ["船舶检验", "船舶登记", "船舶识别号", "老旧运输船舶", "船舶安全监督", "船舶交通管理", "船舶升挂国旗", "船舶无线电台", "船舶吨税", "吨税法", "船舶和海上设施检验", "船检", "船舶保安", "船舶引航"]),
    ("通航与安全", ["通航", "航行", "航标", "航道", "引航", "渡口", "渡船", "高速客船", "滚装", "水上水下", "水上交通", "交通事故", "航行警告", "卫星", "长江", "三峡", "桥区", "交通管制"]),
    ("港口与工程", ["港口", "码头", "岸线", "水运工程", "水运建设", "工程招标"]),
    ("商事与运输", ["海运", "水路运输", "货运", "客运", "班轮", "无船承运", "多式联运", "合同", "运价", "理货", "国际海运", "海商法", "仲裁法", "对外贸易", "民法典", "公司法", "保险法"]),
    ("保安与执法", ["保安", "海警", "行政处罚", "行政许可", "口岸检查", "口岸", "反恐怖", "数据安全", "外国籍船舶", "统计办法", "定额管理"]),
]

def cn_topic(rel):
    stem = os.path.splitext(os.path.basename(rel))[0]
    for label, kws in CN_TOPICS:
        if any(k in stem for k in kws):
            return label
    return "综合/其他"

def classify(rel):
    parts = rel.split("/")
    top = parts[0]
    if top == "01_国际公约与规则":
        return "国际公约与规则", parts[1]
    if top == "02_中国法规":
        return "中国法规·" + parts[1].split("_")[1], cn_topic(rel)
    if top == "03_未生效与参考":
        return "未生效/参考", (parts[1] if len(parts) > 2 else "未生效")
    return top, ""

def sha16(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]

def pages_of(path):
    if not path.lower().endswith(".pdf"):
        return ""
    try:
        from pypdf import PdfReader
        return str(len(PdfReader(path).pages))
    except Exception:
        return "?"

def main():
    # logs
    log = {}
    for line in open(os.path.join(WD, "download_log.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        log[r["rel"]] = r
    h2p = {}
    hj = os.path.join(WD, "html2pdf_log.json")
    if os.path.exists(hj):
        for r in json.load(open(hj, encoding="utf-8")):
            h2p[r["out"]] = r
    # MOT id -> meta
    motmeta = {}
    idmap = {}
    for line in open(os.path.join(WD, "items_mot.tsv"), encoding="utf-8"):
        p = [x.strip() for x in line.rstrip("\n").split(" | ")]
        m = re.match(r"MOT_[LAD](\d+)", p[0])
        if m:
            idmap[p[1]] = m.group(1)
    for tag in ("law", "admin", "dept"):
        f = os.path.join(WD, f"mot_valid_{tag}.tsv")
        for line in open(f, encoding="utf-8"):
            p = [x.strip() for x in line.rstrip("\n").split(" | ")]
            if len(p) < 5:
                p += [""] * (5 - len(p))
            motmeta[p[0]] = {"docno": p[2], "pub": p[3], "eff": p[4]}

    files = []
    for root, dirs, fs in os.walk(BASE):
        dirs[:] = [d for d in dirs if d != "_work"]
        for fn in fs:
            if fn.lower().endswith((".pdf", ".doc", ".docx")):
                full = os.path.join(root, fn)
                files.append(os.path.relpath(full, BASE))
    files.sort()

    rows = []
    counters = {}
    for rel in files:
        full = os.path.join(BASE, rel)
        stem = os.path.splitext(os.path.basename(rel))[0]
        cls, sub = classify(rel)
        # prefix for id
        if cls.startswith("中国法规"):
            pre = {"中国法规·法律": "CN-L", "中国法规·行政法规": "CN-A", "中国法规·部门规章": "CN-R"}.get(cls, "CN-X")
        elif cls == "国际公约与规则":
            pre = "INT"
        else:
            pre = "REF"
        counters[pre] = counters.get(pre, 0) + 1
        rid = f"{pre}-{counters[pre]:03d}"

        status, docno, pub, eff, mode = "现行", "", "", "", ""
        name = stem
        if cls == "国际公约与规则" or cls == "未生效/参考":
            pass
        # MOT
        if rel in idmap:
            mm = motmeta.get(idmap[rel], {})
            docno = mm.get("docno", "")
            pub = mm.get("pub", "").replace(".", "-")
            eff = mm.get("eff", "").replace(".", "-")
            mode = "官方PDF（交通部法规库导出）"
            status = "现行"
        elif stem in CN_EXTRA:
            st, dn, pd, ed, md = CN_EXTRA[stem]
            status, docno, pub, eff, mode = st, dn, pd, ed, md
        elif stem in INTL:
            nm, pd, ed, cst = INTL[stem]
            name = stem
            pub, eff = pd, ed
            mode = "官方PDF" if rel.lower().endswith(".pdf") else "官方DOC"
            status = "现行" if cls == "国际公约与规则" else "未生效"
            docno = cst
        elif stem == "RotterdamRules2008_鹿特丹规则_English_未生效":
            status = "未生效"

        # source url
        src = ""
        if rel in log:
            src = log[rel].get("url", "")
            if not mode:
                mode = "官方PDF" if log[rel].get("kind") == "pdf" else "官方文档"
        if not src and rel in h2p:
            src = h2p[rel]["url"]
        if not src:
            if "BWM2004" in rel:
                src = "https://www.sd.msa.gov.cn/art/2017/9/8/art_15221_19732.html ; https://www.sd.msa.gov.cn/attach/-1/2010171046298929709.docx"
                mode = "官方DOC（山东海事局网页附件）"
            elif "生态环境法典" in rel:
                src = "https://cj.msa.gov.cn/xxgk/zc/zcfg/202608/t20260824_3591346.shtml"
                mode = "官方DOC（长江海事局附件）"
            elif "海洋环境保护法_2023" in rel:
                src = "https://www.gov.cn/yaowen/liebiao/202310/content_6911482.htm"
                mode = "官方网页→本地排版PDF"

        # clean display name
        if stem in INTL:
            disp = INTL[stem][0] + ("（中文）" if stem.endswith(("中文", "中文本")) else ("（英文）" if stem.endswith("English") else ""))
        else:
            disp = stem.split("_")[0]
        if rel.startswith("03_未生效与参考/已废止"):
            status = "已废止"
        row = {
            "id": rid,
            "名称": disp,
            "文件名": os.path.basename(rel),
            "类别": cls,
            "子类": sub,
            "状态": status,
            "文号/缔约": docno,
            "发布/通过日": pub,
            "施行/生效日": eff,
            "格式": os.path.splitext(rel)[1].lstrip(".").upper(),
            "页数": pages_of(full),
            "字节": os.path.getsize(full),
            "sha256_16": sha16(full),
            "获取方式": mode,
            "来源URL": src,
            "相对路径": rel,
        }
        rows.append(row)

    # tsv
    cols = list(rows[0].keys())
    with open(os.path.join(BASE, "MANIFEST.tsv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    json.dump(rows, open(os.path.join(BASE, "MANIFEST.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("rows", len(rows))
    from collections import Counter
    print(Counter(r["类别"] for r in rows))
    print(Counter(r["获取方式"] for r in rows))
    print(Counter(r["格式"] for r in rows))

if __name__ == "__main__":
    main()
