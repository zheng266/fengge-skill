# 构建工具

用于从原始法规库目录（140 件 PDF / DOCX / DOC）**可复现地**重建清单与切片语料。

| 脚本 | 作用 | 依赖 |
|---|---|---|
| `build_manifest.py` | 扫描原始库目录，生成 `MANIFEST.tsv` / `MANIFEST.json`（16 字段元数据） | `pypdf` |
| `build_chunks.py` | 按“章 → 条”抽取正文，生成 `data/chunks.jsonl.zip`、`data/index.json`、`data/coverage.tsv` | `pypdf`、`reportlab`（仅 DOC/DOCX 兜底排版） |
| `dl2.py` | 清单式下载器：读取 `items.tsv`，逐条下载、校验 `%PDF` 魔数与页数、记录 sha256 与日志 | `curl`、`pypdf` |
| `mot_index.py` | 抓取交通运输部法规库（`law.mot.gov.cn`）全部法规索引 | `requests` |
| `mot_valid.py` | 按“现行有效”筛选并输出法律 / 行政法规 / 部颁规章三类清单 | `requests` |
| `gen_mot_items.py` | 由部令清单生成 `items_mot.tsv` 下载清单 | — |
| `html2pdf.py` | 将官方网页全文排版为中文 PDF（仅在无官方 PDF 时使用） | `reportlab`、`beautifulsoup4` |
| `items.tsv` / `items_mot.tsv` | 下载清单：`id | 相对路径 | url | referer` | — |

## 典型重建流程

```bash
# 0. 指定原始法规库根目录（140 件 PDF/DOCX/DOC，约 290MB）
export MARITIME_LAW_LIBRARY=/path/to/海事法规库

# 1. 按清单下载原始文件（已在库中的会跳过）
python3 dl2.py items.tsv
python3 dl2.py items_mot.tsv

# 2. 重建清单元数据
python3 build_manifest.py

# 3. 重建切片语料（输出到 $MARITIME_SKILL_DIR，默认取仓库内 skills/maritime-law-rule-navigator）
python3 build_chunks.py
```

## 环境变量

| 变量 | 作用 | 默认值 |
|---|---|---|
| `MARITIME_LAW_LIBRARY` | 原始法规库根目录 | `~/maritime-law-library` |
| `MARITIME_SKILL_DIR` | 技能包输出目录 | 仓库内 `skills/maritime-law-rule-navigator` |

所有脚本已改为环境变量驱动，仓库中不含任何本机绝对路径。

## 注意事项

- `build_chunks.py` 中的文本清洗规则必须保留换行符：早期版本把换行当空格删除，导致行首条号识别失效、漏切 1,093 处条边界。条起点判定放宽为“行首或句末标点之后”，两者缺一不可。
- `dl2.py` 依赖 `curl` 子进程并校验下载结果，失败项会保留在 `items.tsv` 中待重试；成功记录写入 `download_log.jsonl` 用于去重。
- 原始语料以 zip 归档存放，**不做措辞改写**：引文原文可能包含门禁扫描的敏感字词，改写会破坏引用保真度。
