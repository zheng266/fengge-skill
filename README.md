# fengge-skill

[![Release v1.0.0](https://img.shields.io/badge/release-v1.0.0-blue)](https://github.com/zheng266/fengge-skill/releases/tag/v1.0.0)

面向国际航行船舶与海运商务领域的技能库（Skills Repository）。每个技能为一个可独立安装、独立检索、可审计的数据包，遵循统一的目录约定与引用规范。

## 技能索引

| 技能 | 目录 | 版本 | 覆盖范围 | 状态 |
|---|---|---|---|---|
| 海事法规规则导航助手 | [`skills/maritime-law-rule-navigator/`](skills/maritime-law-rule-navigator/) | 1.0.0 | 140 件国际海事公约与中国现行海运法规，10,235 个章/条级切片 | 可用 |

## 仓库结构

```
fengge-skill/
├── README.md                     # 本文件：仓库总览与技能索引
├── .gitignore
├── skills/                       # 技能包本体（可直接安装）
│   └── maritime-law-rule-navigator/
│       ├── SKILL.md              # 能力层：触发条件、执行步骤、判定准则、输出格式
│       ├── README.md             # 技能说明与目录导览
│       ├── usage-notes.md        # 使用要点与注意事项
│       ├── references/           # 引用资料（按需加载）
│       │   ├── INDEX.md          # 140 件法规全量索引
│       │   ├── TOPIC-ROUTING.md  # 12 类主题路由
│       │   ├── CITATION-AND-LIMITS.md  # 引用规则与能力边界
│       │   └── CASES.md          # 自测样本
│       ├── scripts/
│       │   └── search.py         # 零第三方依赖的离线检索器
│       └── data/                 # 语料与元数据
│           ├── index.json        # 140 条元数据（含状态、施行日、覆盖度）
│           ├── chunks.jsonl.zip  # 切片语料（zip 内为 JSONL）
│           ├── coverage.tsv      # 逐件覆盖度
│           └── library_path.txt  # 原法规库路径配置（可选）
├── source/                       # 原始法规库清单与说明
│   ├── 法规库说明.md             # 原始库完整说明：目录结构、时效要点表、缺口清单
│   ├── MANIFEST.tsv
│   ├── MANIFEST.json
│   ├── download_log.jsonl        # 132 条下载成功记录（URL / 状态 / 页数 / 哈希）
│   └── README.md
└── tools/                        # 语料与清单的可复现构建脚本
    └── README.md
```

## 原始法规库

技能语料源自本地整理的**海事法规库**：140 件国际海事公约与中国现行海运法规（约 290MB）。

| 说明 | 位置 |
|---|---|
| 完整说明（目录结构、2025–2026 时效要点、缺口清单） | [`source/法规库说明.md`](source/法规库说明.md) |
| 结构化清单（16 字段，含来源 URL 与哈希） | [`source/MANIFEST.tsv`](source/MANIFEST.tsv) |
| 下载日志（可核验、可增量重抓） | [`source/download_log.jsonl`](source/download_log.jsonl) |
| 复现脚本 | [`tools/`](tools/) |

原始文件本身**不入库**（体积大且多为付费或需登录来源），按清单中的来源 URL 重新抓取即可，流程见 `tools/README.md`。

## 安装方式

### 方式一：下载 Release 安装包（推荐）

从 [Releases v1.0.0](https://github.com/zheng266/fengge-skill/releases/tag/v1.0.0) 下载 `maritime-law-rule-navigator-v1.0.0.zip`，解压到技能目录（包内无顶层目录，目录名须与 `SKILL.md` 的 `name` / `slug` 一致）：

```bash
unzip maritime-law-rule-navigator-v1.0.0.zip -d ~/.workbuddy/skills/maritime-law-rule-navigator/
```

### 方式二：从仓库克隆

```bash
git clone https://github.com/zheng266/fengge-skill.git
cp -R fengge-skill/skills/maritime-law-rule-navigator ~/.workbuddy/skills/
```

### 方式三：直接使用目录

将 `skills/maritime-law-rule-navigator/` 整体放入技能目录即可。

## 使用方式

技能通过自然语言触发，例如：

- 国际航行船舶、海运商务适用哪些公约与法规？
- 船舶油污损害赔偿范围包括什么？
- 新《海商法》何时施行？
- 船舶最低安全配员证书由谁核发？
- 海洋环境保护法是否已废止？

技能内部使用随包提供的离线检索器定位条文（不联网、不依赖第三方库）：

```bash
cd skills/maritime-law-rule-navigator

python3 scripts/search.py --query "最低安全配员" --top 5      # 全文检索
python3 scripts/search.py --doc CN-L-011 --article "第二百二十五条"  # 条级精确定位
python3 scripts/search.py --stats                             # 覆盖度统计
```

## 能力边界

- 仅依据随包语料作答，**不联网获取实时修正**；法规可能已被后续立法或修订改变，结论前须核对 `状态` 与 `施行/生效日` 字段。
- 国际公约中的 SOLAS、MARPOL、MLC、CISG 等 12 件为**无文本层扫描件**，条款级精查须打开原 PDF 视觉核对，禁止凭记忆引述。
- 不替代船旗国主管机关、船级社、港口国监督或执业律师的正式结论；**不构成法律意见**。

## 许可

内部专有许可（`LicenseRef-Proprietary`）。原始法规正文版权归各公约与立法机关所有，本仓库仅收录公开可得文本并保留出处标注。

## 免责声明

本仓库内容为技术性资料整理与检索工具，不构成法律意见。用于实际合规判断前，请核对官方最新文本。
