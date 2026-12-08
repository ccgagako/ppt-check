---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: ff692e9a6734b0ecbba67930d7da21e9_35f844f6f34c11f1b78a525400de85a5
    ReservedCode1: 0O2lGAX380BBrsTglSd7D+BYQARJ4MseELx5G9UBalEr1CQmMDm8skibboJOw1nZzWp07sZsoGj5UqeonWVOXX7Kma3uxIsBBe87utoeOmQMPTwEJFMEZ5SZ7zQ7EribaT2C4N4FdSZm2gub1PUuW0rB3E1hE8MiXxmahGxJts/hwy5wVFxN9XOQ7DU=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: ff692e9a6734b0ecbba67930d7da21e9_35f844f6f34c11f1b78a525400de85a5
    ReservedCode2: 0O2lGAX380BBrsTglSd7D+BYQARJ4MseELx5G9UBalEr1CQmMDm8skibboJOw1nZzWp07sZsoGj5UqeonWVOXX7Kma3uxIsBBe87utoeOmQMPTwEJFMEZ5SZ7zQ7EribaT2C4N4FdSZm2gub1PUuW0rB3E1hE8MiXxmahGxJts/hwy5wVFxN9XOQ7DU=
name: ppt-check
description: >-
  PPT/PPTX 交付前自检：一次扫完整份稿子，检查模板占位符残留、空页、标题缺失或过长、正文过载、字号过小、术语不统一、重复页、字体种类过多、页码错乱等 16 类问题，输出按 ERROR/WARN/INFO 分级、可逐条勾掉的问题清单。当用户说「这份 PPT 要交付了，帮我看看有没有问题」「查一下还有没有占位符/TODO」「统一字号、页码、术语」，或要把 PPT 检查接进交付流程/CI 时使用。
---





# ppt-check：PPT 交付前自检

## 这个技能解决什么

PPT 在发出去之前，总有几类问题会反复出现，而且都是机器能查的：模板占位符没删干净、标题写成了主题而不是结论、字号小到投影看不清、术语前后两种写法、删页后页码没更新。手工翻一遍二三十页很费时，还容易漏。

这个技能把这些检查交给脚本，一次跑完，输出一份可以逐条勾掉的问题清单。

## 什么时候用

- 用户说「这个 PPT 要交付了，帮我看看有没有问题」
- 用户怀疑 PPT 里还有占位符 / TODO / 待补充没清
- 用户想统一检查字号、字体、页码、术语
- 用户在改完一版 PPT 后想知道还有哪些遗留问题
- 用户要建立交付前的检查流程，希望接进 CI

## 什么时候不用

- 用户要的是**内容层面**的审查（论点是否成立、数据是否准确、逻辑是否通顺）——这不是本技能的能力，本技能只做机械检查
- 用户要的是**版式美观**评价（配色、留白、对齐）——需要人眼判断
- 用户要**修改** PPT 内容——本技能只检测，不写入
- 输入的不是 `.pptx`（`.ppt` 老格式、Keynote、WPS 的 `.dps` 需要先另存为 `.pptx`）

## 怎么执行

脚本位于技能目录下 `scripts/check_ppt.py`，只用 Python 标准库，无需安装依赖。

```bash
# 最简：控制台输出分级清单
python scripts/check_ppt.py 待检查.pptx

# 需要留档：同时输出 JSON 与 Markdown 报告
python scripts/check_ppt.py 待检查.pptx --json report.json --md report.md

# 有自定义术语规范
python scripts/check_ppt.py 待检查.pptx --config my_rules.json

# 接 CI：有 ERROR 时退出码为 1
python scripts/check_ppt.py 待检查.pptx --strict

# 查看全部规则
python scripts/check_ppt.py --list-rules
```

执行时先跑一次默认配置，如果发现某类问题在该用户的文件里属于设计惯例（例如咨询风格 PPT 普遍用 8pt 正文），不要直接改脚本，而是通过 `--config` 传入调整后的阈值，并在回复中说明调整了什么、为什么。

## 输出怎么读

三个级别，含义固定：

| 级别 | 含义 | 交付要求 |
|---|---|---|
| ERROR | 硬伤，发出后会被对方直接看到 | 必须修，不修不能交付 |
| WARN | 大概率是问题，也可能是刻意设计 | 逐条判断，保留的要在回复里说明理由 |
| INFO | 风格统一性建议 | 可选，视交付对象决定 |

每条问题都带页码。全篇级问题（字体种类、页码连续性）页码显示为「全篇」。

## 回复用户时的写法

不要只丢一份清单。按这个结构讲：

1. 一句话结论：能不能交付。例：`必须修复 0 项，建议修复 3 项，可以交付但建议先处理第 13 页标题。`
2. 必须修复项逐条给页码和原文，说明为什么是问题
3. 建议修复项可以合并成表格，一行一条
4. 明确说出没检查什么：内容正确性、图表数据、版式美观都不在范围内，需要用户自己过一遍
5. 如果给了报告文件，把路径列出来

绝对不要：
- 说「全部检查通过」而实际有 WARN 未解释
- 对 WARN 级问题给出「已修复」的表述——本工具不改文件
- 在没有证据的情况下补出页码

## 判定不了的情况怎么处理

以下情形脚本会主动降级、或者直接不报，用户在回复里要知道：

- 页码如果是手工文本框加的，脚本未必能确认它是页码序列，会提示「建议人工确认」，这时不要替用户下结论
- 标题如果是用普通文本框而不是标题占位符做的，脚本会按「位置靠上 + 字号大」去推断，可能推断错；推断不出时按「未识别到标题」提示，由用户确认
- 同一个标题在同一文件里重复出现 3 页以上时，脚本判定它是章节页眉而非页面标题，会改用下一个候选作为本页标题；如果这份 PPT 就是每页同一个主题名，标题会被判成空，属预期行为
- 无文字但有图片 / 表格 / 图表的页面只给 INFO（纯视觉页），不判为 ERROR；确认为误删内容的空页需要人眼核对
- 术语统一检查依赖用户自己提供的对照表（`term_pairs`），没配就不检查，不要凭空判断哪种写法才对

## 边界（写清楚，别越界）

- **只读**：不写入、不另存、不修改原 PPTX
- **不做内容判断**：句子对不对、数字准不准、逻辑通不通，脚本一律不管
- **不做渲染**：不渲染成图片，因此查不出文字溢出、遮挡、错位这类视觉问题
- **不做跨文件比较**：一次只看一份 PPT。版本差异对比是另一个技能的事

## 配置项

`--config` 接收一个 JSON，覆盖默认值。字段完整说明见 `references/rules.md`。

| 字段 | 默认值 | 作用 |
| --- | --- | --- |
| `min_font_size` | 10 | L012 正文字号下限（pt） |
| `max_fonts` | 3 | L015 字体种类上限 |
| `max_chars_per_slide` | 600 | L011 中文页字数上限 |
| `max_words_per_slide` | 120 | L011 英文页词数上限 |
| `min_title_len` | 4 | L004 中文标题最短字数 |
| `max_title_len` | 40 | L004 中文标题最长字数 |
| `min_title_words` | 1 | L004 英文标题最短词数 |
| `max_title_words` | 15 | L004 英文标题最长词数 |
| `term_pairs` | `[]` | L013 术语对照表，每项第一个是标准写法，后面是待统一变体 |
| `placeholder_words` | 内置词表 | L001 占位符词表，覆盖式替换 |
| `check_ascii_paren` | `true` | L008 中文夹半角括号（INFO） |
| `check_continuous_space` | `false` | L009 连续空格（误报率高，默认关） |
| `footer_ratio` | 0.92 | 页脚判定线（页高比例） |
| `header_ratio` | 0.06 | 页眉判定线（页高比例） |

```json
{
  "term_pairs": [["碳排放", "二氧化碳排放", "CO2 排放"]],
  "min_font_size": 8,
  "max_words_per_slide": 150
}
```

调整阈值前先跑一次默认配置，把「这份文件属于什么类型」讲清楚再改：咨询与研究类 PPT 正文常用 8–10pt，投影汇报类应保持 10pt 以上。
*（内容由AI生成，仅供参考）*
*（内容由AI生成，仅供参考）*
