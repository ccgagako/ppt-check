---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: ff692e9a6734b0ecbba67930d7da21e9_0ae000e1f35011f1b78a525400de85a5
    ReservedCode1: l2iziFJLg+mICwXPjz+SpEksOlNzOo23hqqFCHG/Je37OBfLTu/gm8jfzk0ipJJWO0ZJgHSnqr7Jw3aigLIUAg4nHQ+god3BbJExz6Cz9Hv2YRKqFzTvnd0DLkpWPayeZwYGehRYhngJSrStNxtpHaNLSiIzfG00GXPO9kzaVOWqpHA1ZZMnUo3q860=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: ff692e9a6734b0ecbba67930d7da21e9_0ae000e1f35011f1b78a525400de85a5
    ReservedCode2: l2iziFJLg+mICwXPjz+SpEksOlNzOo23hqqFCHG/Je37OBfLTu/gm8jfzk0ipJJWO0ZJgHSnqr7Jw3aigLIUAg4nHQ+god3BbJExz6Cz9Hv2YRKqFzTvnd0DLkpWPayeZwYGehRYhngJSrStNxtpHaNLSiIzfG00GXPO9kzaVOWqpHA1ZZMnUo3q860=
---

# ppt-check

**中文** | [English](#english)

交付前那一遍人工翻稿，翻的总是同一批东西：模板占位符没删干净、标题只写了话题没给结论、正文字号投到大屏看不清、删页之后页码没跟着改、同一个概念前后两种叫法。这些不需要人眼抽查，需要人做的是内容判断。

ppt-check 把 16 条交付检查压成一条命令。纯 Python 标准库，零依赖，不用 `pip install`；只读解析 PPTX，不修改、不另存、不动你的交付文件。

[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.7%2B-blue.svg)](https://www.python.org/)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)
![Rules](https://img.shields.io/badge/rules-16-blueviolet.svg)

**跑一次：**

```bash
git clone https://github.com/ccgagako/ppt-check.git
cd ppt-check/ppt-check-zh
python scripts/check_ppt.py 你的文件.pptx
```

英文版把 `ppt-check-zh` 换成 `ppt-check-en`，其余不变。规则集合、判定阈值、CLI 参数、JSON 结构、退出码两版一致，只有面向用户的文案语言不同。

**真实效果**：20 份实际 PPT 各跑一遍，按报告逐条修完再复检。

| 指标 | 修复前 | 修复后 |
| --- | --- | --- |
| 问题总数 | 182 | 93 |
| ERROR（必须改） | 37 | 13 |
| WARN（建议改） | 131 | 36 |
| INFO（可选） | 14 | 44 |

16 条规则编号 L001–L016。交付前要清零的是 ERROR；`--strict` 打开后 WARN 一并阻断，INFO 是可选的优化提示。MIT License · Yuan Kangqi。

---

## 中文

### 这是什么

一条命令检查整份 PPTX，按严重程度分组返回问题清单。

只读工具：不修改原文件、不保存副本、不动你的交付物。

```
must fix 0 | should fix 3 | optional 1
```

### 为什么做这个

每次交付前都要人工翻一遍稿子，找的其实是同样几件事：模板占位符没替换、标题只写了话题没写结论、字号投到大屏上根本看不清、删页之后页码没跟着改、同一个概念前后两种叫法。这些都能机器查，但没人查就会漏到客户面前。

三十页的稿子，跑一次一到两秒。

### 特性

- 仅依赖 Python 标准库（3.7+），无需 `pip install`
- 16 条规则，分三档：`ERROR`（必须改）、`WARN`（建议改）、`INFO`（可选）
- 支持 `--json` / `--md` 结构化报告，便于接入流水线
- 支持 `--strict` 让 `WARN` 也阻断交付，支持 `--list-rules` 查看规则清单
- 支持配置文件自定义阈值，未配置时使用内置默认值

### 安装

```bash
git clone https://github.com/ccgagako/ppt-check.git
cd ppt-check/ppt-check-zh
python scripts/check_ppt.py 你的文件.pptx
```

### 用法

```bash
# 控制台输出
python scripts/check_ppt.py 你的文件.pptx

# JSON 报告（便于流水线消费）
python scripts/check_ppt.py 你的文件.pptx --json report.json

# Markdown 报告（便于贴进评审文档）
python scripts/check_ppt.py 你的文件.pptx --md report.md

# 严格模式：WARN 也视为不通过
python scripts/check_ppt.py 你的文件.pptx --strict

# 查看全部规则
python scripts/check_ppt.py --list-rules
```

规则明细与判定阈值见 [ppt-check-zh/references/rules.md](ppt-check-zh/references/rules.md)。

---

## English

### What this is

One command checks a whole PPTX and returns an issue list grouped by severity.

Read-only. It does not modify, does not save a copy, does not touch your file.

```
must fix 0 | should fix 3 | optional 1
```

### Why this exists

Before every delivery I was flipping through the deck by hand looking for the same things: template placeholders still in place, titles that state a topic instead of a conclusion, fonts too small to read when projected, page numbers that were never updated after a slide was deleted, one concept called two different things on two different slides. All of that is machine-checkable, and all of it leaks to the client if nobody checks.

A thirty-slide deck finishes in one or two seconds.

### Features

- Standard library only (Python 3.7+), no `pip install` needed
- 16 rules in three severities: `ERROR` (must fix), `WARN` (should fix), `INFO` (optional)
- `--json` / `--md` structured reports for CI pipelines
- `--strict` makes `WARN` blocking; `--list-rules` prints the rule inventory
- Configurable thresholds via config file, with sane defaults

### Install

```bash
git clone https://github.com/ccgagako/ppt-check.git
cd ppt-check/ppt-check-en
python scripts/check_ppt.py your_file.pptx
```

### Usage

```bash
# Console output
python scripts/check_ppt.py your_file.pptx

# JSON report
python scripts/check_ppt.py your_file.pptx --json report.json

# Markdown report
python scripts/check_ppt.py your_file.pptx --md report.md

# Strict mode: WARN is also a failure
python scripts/check_ppt.py your_file.pptx --strict

# Print all rules
python scripts/check_ppt.py --list-rules
```

Rule definitions and thresholds: [ppt-check-en/references/rules.md](ppt-check-en/references/rules.md).

---

## 两个版本的关系 / How the two versions relate

| 项目 | 是否一致 | 说明 |
| --- | --- | --- |
| 规则集合 | 一致 | 均为 16 条（L001–L016），规则 ID 相同 |
| 判定阈值 / 默认配置 | 一致 | 配置字段名与默认值相同 |
| CLI 参数 | 一致 | `--config` / `--json` / `--md` / `--strict` / `--list-rules` |
| JSON 报告结构 | 一致 | 字段名、规则 ID、严重级别标识不翻译，便于两版结果直接对比 |
| 退出码 | 一致 | 通过 / 不通过判定逻辑相同 |
| 面向用户的文案 | 不同 | 控制台输出、问题描述与证据、`--list-rules` 文案、文档语言 |
| Skill 名称 | 不同 | frontmatter `name` 分别为 `ppt-check` 与 `ppt-check-en`，可同时安装、互不覆盖 |

## 目录结构 / Layout

```
ppt-check/
├── ppt-check-zh/          # 中文版 skill
│   ├── SKILL.md
│   ├── README.md
│   ├── TESTING.md
│   ├── references/rules.md
│   ├── examples/
│   └── scripts/check_ppt.py
├── ppt-check-en/          # English skill
│   ├── SKILL.md
│   ├── README.md
│   ├── TESTING.md
│   ├── references/rules.md
│   ├── examples/
│   └── scripts/check_ppt.py
├── LICENSE
├── .gitignore
└── README.md
```

## 作为 Skill 使用 / Using as a skill

把需要的那个目录整体放入你的 skills 目录即可（目录名可保持 `ppt-check-zh` / `ppt-check-en`，识别依据是 `SKILL.md` 的 frontmatter `name`）。两个目录可以并存，互不覆盖。

Copy the directory you need into your skills folder. Both can coexist; the skill identity comes from `name` in `SKILL.md`'s frontmatter, not from the folder name.

## 说明 / Notes

- 两个子目录各自保留独立的 `LICENSE` 与 `.gitignore`，便于单独取用；仓库根另有统一的一份。
- 样例与实际输出说明见各自的 `README.md` 与 `TESTING.md`。
- 本工具只读，不会改动被检查的 PPTX。

## License

MIT License, Copyright (c) 2026 Yuan Kangqi. See [LICENSE](LICENSE).
*（内容由AI生成，仅供参考）*
