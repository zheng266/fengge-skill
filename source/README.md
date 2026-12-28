# 原始法规库

本目录只保存法规库的**清单与索引**；原始文件（PDF / DOCX / DOC，共 140 件、约 290MB）不随仓库分发。

## 清单

| 文件 | 内容 |
|---|---|
| `MANIFEST.tsv` | 140 行 × 16 列制表符分隔清单：名称、文件名、类别、子类、状态、文号/缔约、发布或通过日、施行或生效日、格式、页数、字节、sha256_16、获取方式、来源 URL、相对路径 |
| `MANIFEST.json` | 同一清单的 JSON 版本，供程序读取 |

## 覆盖结构

| 类别 | 件数 |
|---|---|
| 国际公约与规则 | 32 |
| 中国法规·法律 | 19 |
| 中国法规·行政法规 | 16 |
| 中国法规·部门规章 | 71 |
| 未生效/参考 | 2 |

## 获取方式与可信度

| 获取方式 | 说明 | 可信度 |
|---|---|---|
| 官方PDF | 外交部条约库、交通部法规库导出、海事局官网、UN/UNCITRAL 官方直链 | 高 |
| 官方DOC / DOCX | 海事局与交通部官网附件原文 | 高 |
| 官方网页→本地排版PDF | 仅官方网页提供全文而无 PDF 者，由本机排版生成，已在清单 `获取方式` 列逐条标注 | 中高（版式非官方） |

## 原始文件位置

原始库根目录由环境变量 `MARITIME_LAW_LIBRARY` 或命令行 `--library` 指定，详见
[`skills/maritime-law-rule-navigator/data/library_path.txt`](../skills/maritime-law-rule-navigator/data/library_path.txt)。
原始文件不在本仓库中，需要时请按 `来源 URL` 列重新抓取，或使用 `tools/` 下的脚本复现。

## 重建方法

```bash
cd tools
python3 build_manifest.py     # 由原始库目录重建 MANIFEST
python3 build_chunks.py       # 由原始库目录抽取章/条切片并重建语料
```

脚本中默认路径为本机绝对路径，迁移后需按注释修改为实际路径。
