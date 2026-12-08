---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: ff692e9a6734b0ecbba67930d7da21e9_37a5355cf34c11f1a3df525400cd780f
    ReservedCode1: dC7U0T9+SglTnbikEZ6gYEjWAZlTNb4xo+uBGVDtxoQ+vLND1mgQcl5G11203hTZVQ2EVSTlXnmICo4yzeM9JUsogj/HTdchFJSaO6nn4zHqqQ143O4jCWkHMRmmD172M3NfXNzOwYHr3gNUXjVUwghR22Z9NYjaFk1l4QQ+QwzojP1IKbIMm4HVfDE=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: ff692e9a6734b0ecbba67930d7da21e9_37a5355cf34c11f1a3df525400cd780f
    ReservedCode2: dC7U0T9+SglTnbikEZ6gYEjWAZlTNb4xo+uBGVDtxoQ+vLND1mgQcl5G11203hTZVQ2EVSTlXnmICo4yzeM9JUsogj/HTdchFJSaO6nn4zHqqQ143O4jCWkHMRmmD172M3NfXNzOwYHr3gNUXjVUwghR22Z9NYjaFk1l4QQ+QwzojP1IKbIMm4HVfDE=
---



# ppt-check

> **中文版** · [English version](../ppt-check-en/README.md) · [仓库首页](../README.md)

交付前那一遍人工翻稿，翻的总是同一批东西：模板占位符没删干净、标题只写了话题没给结论、正文字号投到大屏看不清、删页之后页码没跟着改、同一个概念前后两种叫法。这些不需要人眼抽查。

ppt-check 把 16 条交付检查压成一条命令：Python 标准库，零依赖，不用 `pip install`；只读解析 PPTX，不修改原文件。

[![License](https://img.shields.io/badge/license-MIT-green.svg)](../LICENSE)
[![Python](https://img.shields.io/badge/python-3.7%2B-blue.svg)](https://www.python.org/)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)
![Rules](https://img.shields.io/badge/rules-16-blueviolet.svg)

**跑一次：**

```bash
git clone https://github.com/ccgagako/ppt-check.git
cd ppt-check/ppt-check-zh
python scripts/check_ppt.py 你的文件.pptx
```

**真实效果**：20 份实际 PPT 各跑一遍，按报告逐条修完再复检。

| 指标 | 修复前 | 修复后 |
| --- | --- | --- |
| 问题总数 | 182 | 93 |
| ERROR（必须改） | 37 | 13 |
| WARN（建议改） | 131 | 36 |
| INFO（可选） | 14 | 44 |

规则编号 L001–L016，分 ERROR / WARN / INFO 三档；`--json`、`--md`、`--config`、`--strict`、`--list-rules` 见下方用法。

## 为什么做这个

每次交付前都在手工翻 PPT 找这些东西：模板占位符没删、标题写成了主题、字号小到投影看不清、页码删页后没更新、同一个概念前后两种叫法。都能被机器查出来，但不查就会漏到客户手里。

这个工具把这些检查固定下来，三十页的 PPT 一两秒跑完。

## 安装

只有一个脚本，只依赖 Python 标准库（3.7+），不需要 `pip install`。

```bash
git clone https://github.com/ccgagako/ppt-check.git
cd ppt-check/ppt-check-zh
python scripts/check_ppt.py 你的文件.pptx
```

## 用法

```bash
# 控制台输出
python scripts/check_ppt.py 你的文件.pptx

# 同时导出报告
python scripts/check_ppt.py 你的文件.pptx --json report.json --md report.md

# 自定义规则
python scripts/check_ppt.py 你的文件.pptx --config my_rules.json

# CI：有 ERROR 时退出码 1
python scripts/check_ppt.py 你的文件.pptx --strict

# 看规则清单
python scripts/check_ppt.py --list-rules
```

输出示例：

```
文件: 咨询方案_v2.pptx
页数: 22
问题: 必须修复 1 | 建议修复 2 | 可选优化 2

【ERROR · 必须修复】
  [L001] 第 7 页 发现未替换的占位符「点击输入」
      ↳ 点击输入核心判断

【WARN · 建议修复】
  [L012] 全篇 9 页正文存在小于 10pt 的字号（最小 7.0pt），投影时可能看不清
      ↳ 页码：2、3、5、6、7、8、9、10、13
  [L016] 全篇 页码与页序不一致（页码）：第 22 页显示 24，疑似删页后未更新页码

【INFO · 可选优化】
  [L002] 第 15 页 该页无文字，仅含图片 / 表格元素，请确认是否为纯图页
  [L016] 全篇 1 页未检测到页码，对外交付时建议每页都加

提示: 本工具只做检测，不会修改任何内容。
```

## 检查规则

| 规则 | 级别 | 检查内容 |
|---|---|---|
| L001 | ERROR | 占位符残留（点击输入、TODO、待补充等） |
| L002 | ERROR/INFO | 空页（无文字也无图片为 ERROR，纯图页降为 INFO） |
| L003 | WARN | 标题缺失（识别不到标题时报告，纯图页不重复报） |
| L004 | WARN | 标题过短 / 过长（中文按字、英文按词，章节序号豁免） |
| L005 | INFO | 标题为主题式而非结论句 |
| L006 | WARN | 全角数字 |
| L007 | WARN | 数字与百分号分离（如 `30 %`） |
| L008 | INFO | 中文内容使用半角括号 |
| L009 | INFO | 连续空格（默认关闭） |
| L010 | INFO | 段落首尾多余空格 |
| L011 | WARN | 单页正文文字量过大（中文按字、英文按词） |
| L012 | WARN | 正文区域字号过小（来源、注释行不计） |
| L013 | WARN | 术语写法不统一 |
| L014 | WARN | 重复页（文字与图片均相同） |
| L015 | WARN | 字体种类过多（已剔除子集前缀与符号字体） |
| L016 | INFO/WARN | 页码与页序不一致或未设置 |

详细触发条件见 [references/rules.md](references/rules.md)。

## 配置

默认值都能覆盖。写一个 JSON 传进去：

```json
{
  "term_pairs": [["碳排放", "二氧化碳排放", "CO2 排放"]],
  "min_font_size": 8,
  "max_fonts": 4,
  "max_words_per_slide": 150,
  "check_continuous_space": true
}
```

| 字段 | 默认 | 说明 |
|---|---|---|
| `placeholder_words` | 内置词表 | 命中即报 ERROR 的残留词；配置里的词是**追加**到内置词表，不会覆盖 |
| `term_pairs` | `[]` | 术语对照，每项第一个是标准写法，其余是需统一的变体 |
| `max_fonts` | 3 | 允许的字体种类上限 |
| `min_font_size` | 10 | 正文字号下限（pt） |
| `max_chars_per_slide` | 600 | 中文为主的页面，单页正文字数上限 |
| `max_words_per_slide` | 120 | 英文为主的页面，单页正文词数上限 |
| `min_title_len` | 4 | 中文标题字数下限 |
| `max_title_len` | 40 | 中文标题字数上限 |
| `min_title_words` | 1 | 英文标题词数下限 |
| `max_title_words` | 15 | 英文标题词数上限 |
| `check_ascii_paren` | true | 检查中文里的半角括号 |
| `check_continuous_space` | false | 检查连续空格（误报率偏高，默认关） |
| `footer_ratio` | 0.92 | 页高比例，超过视为页脚区域 |
| `header_ratio` | 0.06 | 页高比例，小于视为页眉区域（不参与正文统计） |

## 设计上刻意的取舍

**宁可漏报，不制造噪音。** 一版规则的初稿里，「标题缺失」在每一页都报、「连续空格」在页眉装饰上每页都报——这种报告没人会看第二眼。所以：

- 整份文件级的问题（字号、字体、页码）聚合为一条，不逐页刷屏
- 误报率高的规则（连续空格）默认关闭，需要时自行打开
- 页码用「页码 − 页序」的众数做基准，只有偏离基准的页才报「疑似删页后未更新」，全篇没页码只给提示
- 无文字但有图片 / 表格 / 图表的页面只给提示，不判空页——课件和图表页大量长这样
- 中文按字、英文按词分别设阈值，避免英文课件按字符数被误判过载
- 字体统计剔除 `ABCDEF+` 子集前缀、主题字体引用和 Wingdings 类符号字体
- 同一标题在 3 页以上重复出现，判定为章节页眉，改用该页下一个候选；候选带句号、逗号等句子特征时不替换
- 目录、封底、附录、致谢页豁免长度与文字量检查

**判断不了就说判断不了。** 标题是普通文本框而非占位符时，工具按位置和字号推断；推断不出就报「未识别到标题」，而不是编一个标题出来。

## 不能做什么

- 不检查内容正确性：句子对不对、数据准不准
- 不渲染画面：查不出文字溢出、遮挡、错位
- 不评价版式美观：配色、对齐、留白
- 不支持 `.ppt` 老格式（先另存为 `.pptx`）

## 兼容性

在 Office 2016+ / WPS 保存的 `.pptx` 上测试通过。PPTX 本质是 zip + XML，脚本直接解析 OOXML，不依赖 PowerPoint 或 python-pptx。

## License

MIT
*（内容由AI生成，仅供参考）*
*（内容由AI生成，仅供参考）*
