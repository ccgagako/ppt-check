#!/usr/bin/env python3
"""ppt-check: PPTX 交付前机械自检。

只读取、不修改任何文件。检出结果按 ERROR / WARN / INFO 三级输出。

用法:
    python check_ppt.py 你的文件.pptx
    python check_ppt.py 你的文件.pptx --json report.json --md report.md
    python check_ppt.py 你的文件.pptx --config my_rules.json --strict

仅依赖 Python 标准库（直接解析 OOXML），无需 pip install。
"""

import argparse
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"

DEFAULT_PAGE_H = 6858000  # 4:3 默认页高（EMU）

DEFAULT_CONFIG = {
    # 命中即 ERROR 的残留词
    "placeholder_words": [
        "点击输入", "单击此处", "在此输入", "点击添加", "点击此处",
        "请输入标题", "请输入正文", "请输入文本", "此处输入", "这里输入", "添加标题",
        "Lorem ipsum", "TODO", "TBD", "XXX", "待补充", "待完善", "（略）",
        "Click to add", "Click to edit",
    ],
    # 术语统一：[标准写法, 变体1, 变体2, ...]
    "term_pairs": [],
    "max_fonts": 3,
    "min_font_size": 10,
    # 单页正文上限：中文按字数，英文按词数（英文一页 600 字符≈100 词并不算多）
    "max_chars_per_slide": 600,
    "max_words_per_slide": 120,
    # 标题长度：中文按字数，英文按词数
    "min_title_len": 4,
    "max_title_len": 40,
    "min_title_words": 1,
    "max_title_words": 15,
    "check_ascii_paren": True,
    # 连续空格误报率高（页眉分隔、版式留白），默认关闭
    "check_continuous_space": False,
    # 视为页眉页脚的区域阈值（占页高比例）
    "footer_ratio": 0.92,
    "header_ratio": 0.06,
}

LEVEL_ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}
LEVEL_LABEL = {"ERROR": "必须修复", "WARN": "建议修复", "INFO": "可选优化"}

RULES = [
    ("L001", "ERROR", "占位符残留（点击输入、请输入标题、TODO、待补充等）"),
    ("L002", "ERROR", "空页（无文字也无图片/表格；纯图页降为提示）"),
    ("L003", "WARN", "标题缺失"),
    ("L004", "WARN", "标题过短 / 过长"),
    ("L005", "INFO", "标题为主题式而非结论句"),
    ("L006", "WARN", "全角数字"),
    ("L007", "WARN", "数字与百分号分离"),
    ("L008", "INFO", "中文内容使用半角括号"),
    ("L009", "INFO", "连续空格（默认关闭）"),
    ("L010", "INFO", "段落首尾多余空格"),
    ("L011", "WARN", "单页正文文字量过大（中文按字/英文按词）"),
    ("L012", "WARN", "正文区域字号过小（来源、注释行不计）"),
    ("L013", "WARN", "术语写法不统一"),
    ("L014", "WARN", "重复页（文字与图片均相同）"),
    ("L015", "WARN", "字体种类过多（已剔除子集前缀与符号字体）"),
    ("L016", "WARN", "页码与页序不一致或未设置"),
]


class Report:
    def __init__(self):
        self.issues = []

    def add(self, level, slide, rule, message, evidence=""):
        self.issues.append(
            {
                "level": level,
                "slide": slide,
                "rule": rule,
                "message": message,
                "evidence": evidence,
            }
        )

    def by_level(self):
        return sorted(
            self.issues,
            key=lambda i: (LEVEL_ORDER[i["level"]], i["slide"] or 0, i["rule"]),
        )

    def count(self, level):
        return sum(1 for i in self.issues if i["level"] == level)


# ---------------------------------------------------------------- 解析 OOXML

def _slide_order(zf):
    """按 presentation.xml 中的真实顺序返回 slide 部件路径列表。"""
    try:
        pres = ET.fromstring(zf.read("ppt/presentation.xml"))
        rels = ET.fromstring(zf.read("ppt/_rels/presentation.xml.rels"))
    except KeyError:
        names = [n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)]
        return sorted(names, key=lambda n: int(re.findall(r"\d+", n)[-1]))

    rel_map = {}
    for rel in rels.findall(f"{{{PKG_REL}}}Relationship"):
        target = rel.get("Target", "")
        if target.startswith("slides/"):
            rel_map[rel.get("Id")] = "ppt/" + target

    order = []
    lst = pres.find(f"{{{P}}}sldIdLst")
    if lst is not None:
        for sld in lst.findall(f"{{{P}}}sldId"):
            rid = sld.get(f"{{{R}}}id")
            if rid in rel_map and rel_map[rid] in zf.namelist():
                order.append(rel_map[rid])

    if not order:
        order = sorted(
            [n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)],
            key=lambda n: int(re.findall(r"\d+", n)[-1]),
        )
    return order


def _page_height(zf):
    try:
        pres = ET.fromstring(zf.read("ppt/presentation.xml"))
        sz = pres.find(f"{{{P}}}sldSz")
        if sz is not None and sz.get("cy", "").isdigit():
            return int(sz.get("cy"))
    except (KeyError, ET.ParseError):
        pass
    return DEFAULT_PAGE_H


def _paragraph_text(p):
    return "".join(t.text or "" for t in p.iter(f"{{{A}}}t"))


def _placeholder_type(sp):
    ph = sp.find(f"{{{P}}}nvSpPr/{{{P}}}nvPr/{{{P}}}ph")
    if ph is None:
        return None
    return ph.get("type") or "body"


def _top_ratio(sp, page_h):
    xfrm = sp.find(f"{{{P}}}spPr/{{{A}}}xfrm")
    if xfrm is None:
        return None
    off = xfrm.find(f"{{{A}}}off")
    if off is None or not page_h:
        return None
    try:
        return int(off.get("y", "0")) / page_h
    except ValueError:
        return None


# 符号 / 图标字体不计入正文字体种类统计
SYMBOL_FONTS = {
    "Wingdings", "Wingdings 2", "Wingdings 3", "Webdings", "Symbol",
    "Marlett", "MT Extra", "Monotype Sorts", "MS Reference Specialty",
}

# 来源 / 注释行：行业惯例使用小字号，不计入正文字号检查
NOTE_LINE_RE = re.compile(
    r"^\s*(来源|资料来源|数据来源|注释|备注|注\s*[:：]|"
    r"source|sources|note|notes|data source|reference|references)",
    re.I,
)


def _clean_font(face):
    """剥离 OOXML 子集前缀（如 ACPLQH+Wingdings），过滤主题字体引用与符号字体。"""
    face = (face or "").strip()
    if not face or face.startswith("+"):  # +mj-lt / +mn-ea 为主题字体引用，非具体字体
        return None
    face = re.sub(r"^[A-Z]{6}\+", "", face).strip()
    if not face or face in SYMBOL_FONTS:
        return None
    return face


def _shape_fonts_sizes(sp):
    """返回 (字体集合, 正文字号集合)；字号收集跳过来源 / 注释行。"""
    fonts, sizes = set(), set()
    for tag_face in (f"{{{A}}}latin", f"{{{A}}}ea", f"{{{A}}}cs"):
        for el in sp.iter(tag_face):
            f = _clean_font(el.get("typeface"))
            if f:
                fonts.add(f)

    for p in sp.iter(f"{{{A}}}p"):
        if NOTE_LINE_RE.match(_paragraph_text(p)):
            continue
        for tag in (f"{{{A}}}rPr", f"{{{A}}}defRPr", f"{{{A}}}endParaRPr"):
            for el in p.iter(tag):
                sz = el.get("sz")
                if sz and sz.isdigit():
                    sizes.add(int(sz) / 100.0)
    return fonts, sizes


CHROME_TYPES = {"footer", "sldNum", "dt"}  # 页脚、页码、日期，不参与正文检查

# 结构性页面标题，不做长度与结论句检查
STRUCT_TITLES = ("目录", "议程", "CONTENTS", "Contents", "AGENDA", "Agenda",
                 "谢谢", "感谢", "封底", "Q&A", "附录", "Appendix", "APPENDIX",
                 "THANKS", "THANKYOU", "OUTLINE", "OVERVIEW")

# 附录类页面天然信息密集，不做文字量检查
APPENDIX_WORDS = ("附录", "Appendix", "APPENDIX", "资料来源", "参考文献")


def parse_slide(xml_bytes, index, path, page_h, media_map=None):
    root = ET.fromstring(xml_bytes)

    # 页面视觉元素：有图片 / 表格 / 图表时不算空页
    visual_count = len(root.findall(f".//{{{P}}}pic")) + len(
        root.findall(f".//{{{P}}}graphicFrame")
    )
    media_refs = set()
    if media_map:
        for blip in root.iter(f"{{{A}}}blip"):
            rid = blip.get(f"{{{R}}}embed") or blip.get(f"{{{R}}}link")
            if rid and rid in media_map:
                media_refs.add(media_map[rid])

    title_parts = []
    content_paras = []
    chrome_num = ""
    body_sizes = set()
    fonts = set()
    title_candidates = []  # (y_ratio, max_size, text)：页面上部候选
    all_candidates = []  # 全页候选：章节分隔页标题常居中，需靠字号识别
    bottom_nums = []

    for sp in root.iter(f"{{{P}}}sp"):
        ph = _placeholder_type(sp)
        y_ratio = _top_ratio(sp, page_h)
        sp_fonts, sp_sizes = _shape_fonts_sizes(sp)
        fonts |= sp_fonts

        paras = [_paragraph_text(p).strip() for p in sp.iter(f"{{{A}}}p")]
        paras = [t for t in paras if t]
        if not paras:
            continue

        if ph in ("title", "ctrTitle"):
            title_parts.extend(paras)
            continue

        if ph == "sldNum":
            m = re.search(r"\d+", " ".join(paras))
            if m:
                chrome_num = m.group()
            continue

        if ph in CHROME_TYPES:
            continue

        # 页脚区域：收集底部普通文本框中的数字（页码常为手工文本框），其余忽略
        if y_ratio is not None and y_ratio > DEFAULT_CONFIG["footer_ratio"]:
            if len(paras) == 1 and re.fullmatch(r"\d{1,3}", paras[0]):
                bottom_nums.append(int(paras[0]))
            continue

        content_paras.extend(paras)
        body_sizes |= sp_sizes

        # 标题候选：页面上部文字优先；同时记录全页文字块，供章节分隔页按字号回退
        max_size = max(sp_sizes) if sp_sizes else 0
        head = paras[0].strip()
        # 首段若是纯序号（Part 01 / 01），与第二段合并，避免把序号当标题或丢掉整块
        if SECTION_NO_RE.match(head) and len(paras) > 1:
            head = f"{head} {paras[1].strip()}".strip()
        if re.search(r"[A-Za-z\u4e00-\u9fff]", head) and not SECTION_NO_RE.match(head):
            all_candidates.append((y_ratio if y_ratio is not None else 0.5, max_size, head))
            if y_ratio is not None and y_ratio < 0.3:
                title_candidates.append((y_ratio, max_size, head))

    title = "".join(title_parts).strip()

    # 无 title 占位符时，按「靠上 + 字号大」回退识别
    if not title and title_candidates:
        title_candidates.sort(key=lambda c: (round(c[0], 2), -c[1]))
        top = title_candidates[0]
        if top[1] >= 12 or len(top[2]) >= 6:
            title = top[2]

    # 仍无标题：章节分隔页 / 封面式版式的标题常居中，取该页字号最大的一块文字
    if not title and all_candidates:
        big = [c for c in all_candidates if c[1] >= 20 and len(c[2]) >= 2]
        if big:
            big.sort(key=lambda c: (-c[1], c[0]))
            title = big[0][2]

    # 候选序列：页面顶部候选在前，其后是全页大字号候选，供跨页页眉消歧时回退
    cands = []
    seen = set()
    ordered = sorted(title_candidates, key=lambda c: (round(c[0], 2), -c[1])) + sorted(
        all_candidates, key=lambda c: (-c[1], c[0])
    )
    for y, sz, txt in ordered:
        key = re.sub(r"\s", "", txt)
        if key in seen:
            continue
        seen.add(key)
        cands.append((y, sz, txt))

    return {
        "index": index,
        "path": path,
        "title": title,
        "cands": cands,
        "paragraphs": content_paras,
        "text": "\n".join(content_paras),
        "fonts": fonts,
        "sizes": body_sizes,
        "footer_num": chrome_num,
        "bottom_nums": bottom_nums,
        "visual_count": visual_count,
        "media_refs": media_refs,
    }


def _slide_media_map(zf, slide_path):
    """rId → 媒体文件名，用于跨页比较图片是否相同（判断重复页时用）。"""
    rel_path = slide_path.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
    if rel_path not in zf.namelist():
        return {}
    try:
        root = ET.fromstring(zf.read(rel_path))
    except ET.ParseError:
        return {}
    mapping = {}
    for rel in root:
        rid, target = rel.get("Id"), rel.get("Target") or ""
        if rid and "media/" in target:
            mapping[rid] = target.split("media/")[-1]
    return mapping


def _looks_like_title(t, max_words=15):
    """候选是否像标题：排除句子、口号、正文长句，避免页眉消歧把正文当标题。"""
    t = (t or "").strip()
    if not t:
        return False
    if len(t) > 60:
        return False
    # 句子特征：句末标点、句中标点密集
    if re.search(r"[。；;，,、：:！!？?]$", t):
        return False
    if t.count("，") + t.count("。") >= 1 and len(t) > 12:
        return False
    cjk_n = len(re.findall(r"[\u4e00-\u9fff]", t))
    word_n = len(re.findall(r"[A-Za-z][A-Za-z'’\-]*", t))
    if cjk_n >= 2:
        if cjk_n > 40:
            return False
    elif word_n > max_words:
        return False
    return True


def _demote_running_headers(slides):
    """跨页重复出现的标题多是章节页眉 / 母版标题，改用该页下一个候选作为本页标题。"""
    if len(slides) < 3:
        return slides

    def norm(t):
        return re.sub(r"\s", "", t).upper()

    freq = {}
    for s in slides:
        if s["title"]:
            freq[norm(s["title"])] = freq.get(norm(s["title"]), 0) + 1
    running = {k for k, v in freq.items() if v >= 3}
    if not running:
        return slides

    for s in slides:
        if not s["title"] or norm(s["title"]) not in running:
            continue
        for _, _, cand in s.get("cands", []):
            if norm(cand) in running:
                continue
            # 只有明显像标题的候选才替换，正文长句保持原判，避免引入新的误报
            if not _looks_like_title(cand):
                continue
            s["title"] = cand
            break
    return slides


def load_deck(pptx_path):
    if not zipfile.is_zipfile(pptx_path):
        raise ValueError(f"不是有效的 PPTX 文件（zip 结构损坏或格式不符）：{pptx_path}")
    with zipfile.ZipFile(pptx_path) as zf:
        page_h = _page_height(zf)
        slides = [
            parse_slide(zf.read(path), i, path, page_h, _slide_media_map(zf, path))
            for i, path in enumerate(_slide_order(zf), start=1)
        ]
    return _demote_running_headers(slides)


# ---------------------------------------------------------------- 检查规则

CN_NUM_RE = re.compile(r"[\uff10-\uff19]")
# 章节分隔页标题（01 / 第1章 / PART 2），标题本身就是序号，不做长度检查
SECTION_NO_RE = re.compile(r"^(第?\s*0?\d{1,2}\s*[章节篇部]?|PART\s*\d{1,2})$", re.I)
PCT_SPACE_RE = re.compile(r"\d\s+[%％]")
CN_PAREN_RE = re.compile(r"[\u4e00-\u9fa5]\([\u4e00-\u9fa5]+\)")
DOUBLE_SPACE_RE = re.compile(r"[^\s]  +[^\s]")


def _snippet(text, pos, width=24):
    start = max(0, pos - 8)
    return text[start : start + width].replace("\n", " ")


def lint(slides, cfg):
    rep = Report()
    placeholder_words = cfg.get("placeholder_words", [])
    term_pairs = cfg.get("term_pairs", [])
    max_fonts = cfg.get("max_fonts", 3)
    min_font = cfg.get("min_font_size", 10)
    max_chars = cfg.get("max_chars_per_slide", 600)
    max_words = cfg.get("max_words_per_slide", 120)
    min_title = cfg.get("min_title_len", 4)
    max_title = cfg.get("max_title_len", 40)
    min_title_words = cfg.get("min_title_words", 1)
    max_title_words = cfg.get("max_title_words", 15)

    all_fonts = set()
    seen_text = {}
    small_pages = []
    missing_titles = []

    for s in slides:
        idx, text, title = s["index"], s["text"], s["title"]
        # 标题规范化（去空白），用于附录类豁免判定，避免「附 录 ｜ 说明」漏判
        title_norm = re.sub(r"\s", "", title)
        all_fonts |= s["fonts"]

        # L001 占位符残留（正文与标题都要查）
        for w in placeholder_words:
            if w in text or w in title:
                rep.add("ERROR", idx, "L001", f"发现未替换的占位符「{w}」", w)

        # L002 空页：既无文字又无图片 / 表格，才算空页
        if not text.strip():
            if s.get("visual_count"):
                rep.add("INFO", idx, "L002", "该页无文字，仅含图片 / 表格元素，请确认是否为纯图页")
            else:
                rep.add("ERROR", idx, "L002", "该页没有任何正文文字与图片，疑似空页或内容缺失")

        # L003 标题缺失（封面除外）；纯图页由 L002 提示，不重复报标题缺失
        if idx > 1 and not title and text.strip():
            missing_titles.append(idx)

        # L004 标题长度：中文按字数，英文按词数；章节分隔页与结构性标题豁免
        if title and not any(k.upper() in title_norm.upper() for k in STRUCT_TITLES):
            t_clean = title.strip()
            cjk_n = len(re.findall(r"[\u4e00-\u9fff]", t_clean))
            word_n = len(re.findall(r"[A-Za-z][A-Za-z'’\-]*", t_clean))
            if SECTION_NO_RE.match(t_clean):
                pass  # 章节分隔页，标题即序号
            elif cjk_n >= 2:
                n = len(re.sub(r"\s", "", t_clean))
                if n < min_title:
                    rep.add("WARN", idx, "L004", f"标题过短（{n} 字），信息量可能不足", title)
                elif n > max_title:
                    rep.add("WARN", idx, "L004", f"标题过长（{n} 字，阈值 {max_title}），建议压缩", title)
            elif not re.search(r"[=＝<>≥≤±]", t_clean):
                if word_n < min_title_words:
                    rep.add("WARN", idx, "L004", f"标题过短（{word_n} 个英文词），信息量可能不足", title)
                elif word_n > max_title_words:
                    rep.add(
                        "WARN", idx, "L004",
                        f"标题过长（{word_n} 个英文词，阈值 {max_title_words}），建议压缩", title,
                    )

            # L005 主题式标题
            if re.match(r"^(关于|浅析|浅谈|概述|简介)", title):
                rep.add("INFO", idx, "L005", "标题偏主题式，建议改写为结论句（把答案写进标题）", title)

        # L006 全角数字
        m = CN_NUM_RE.search(text)
        if m:
            rep.add("WARN", idx, "L006", "存在全角数字，建议统一为半角", _snippet(text, m.start()))

        # L007 数字与百分号分离
        m = PCT_SPACE_RE.search(text)
        if m:
            rep.add("WARN", idx, "L007", "数字与百分号之间有空格，建议紧排（如 30%）", _snippet(text, m.start()))

        # L008 半角括号夹中文
        if cfg.get("check_ascii_paren", True):
            m = CN_PAREN_RE.search(text)
            if m:
                rep.add("INFO", idx, "L008", "中文内容中使用了半角括号，建议统一为全角（）", m.group())

        # L009 连续空格（默认关闭）
        if cfg.get("check_continuous_space", False):
            m = DOUBLE_SPACE_RE.search(text)
            if m:
                rep.add("INFO", idx, "L009", "存在连续空格，可能是排版残留", _snippet(text, m.start()))

        # L010 段落首尾空格
        for para in s["paragraphs"]:
            if para and para != para.strip():
                rep.add("INFO", idx, "L010", "段落首尾存在多余空格", para.strip()[:20])
                break

        # L011 单页正文文字量：中文按字数，英文按词数（英文按字符算会大面积误报）
        if not any(k in title_norm for k in APPENDIX_WORDS):
            cjk_n = len(re.findall(r"[\u4e00-\u9fff]", text))
            word_n = len(re.findall(r"[A-Za-z][A-Za-z'’\-]*", text))
            if cjk_n >= word_n:
                n_body, limit, unit = len(re.sub(r"\s", "", text)), max_chars, "字"
            else:
                n_body, limit, unit = word_n, max_words, "词"
            if n_body > limit:
                rep.add(
                    "WARN", idx, "L011",
                    f"单页正文 {n_body} {unit}（阈值 {limit} {unit}），存在溢出或信息过载风险",
                    title or "",
                )

        # L012 正文区域字号过小（先收集，最后全篇聚合，避免逐页刷屏）
        small = sorted(x for x in s["sizes"] if x < min_font)
        if small:
            small_pages.append((idx, small[0]))

        # L013 术语不统一
        for pair in term_pairs:
            if not pair:
                continue
            std, variants = pair[0], pair[1:]
            for v in variants:
                if v and v in text:
                    rep.add("WARN", idx, "L013", f"术语写法不统一：出现「{v}」，建议统一为「{std}」", v)

        # L014 重复页：文字相同且图片相同才算，避免「续页 / 换图页」误报
        key = re.sub(r"\s", "", text)
        if key and len(key) > 20:
            sig = (key, tuple(sorted(s.get("media_refs") or ())))
            if sig in seen_text:
                rep.add("WARN", idx, "L014", f"与第 {seen_text[sig]} 页文字与图片均相同，疑似重复页")
            else:
                seen_text[sig] = idx

    # L003 聚合输出：整篇大面积无标题时合并为一条，避免逐页刷屏
    if missing_titles:
        total = len(slides)
        page_str = "、".join(str(p) for p in missing_titles[:15])
        if len(missing_titles) > 15:
            page_str += " 等"
        if len(missing_titles) >= 5 and total and len(missing_titles) / total >= 0.5:
            rep.add(
                "WARN", None, "L003",
                f"{len(missing_titles)}/{total} 页未识别到标题，该文件可能是模板骨架，或标题未使用占位符",
                f"页码：{page_str}",
            )
        else:
            for pg in missing_titles:
                rep.add("WARN", pg, "L003", "未识别到标题，建议确认该页是否有标题")

    # L012 聚合输出
    if small_pages:
        smallest = min(v for _, v in small_pages)
        page_str = "、".join(str(pg) for pg, _ in small_pages[:10])
        if len(small_pages) > 10:
            page_str += " 等"
        rep.add(
            "WARN", None, "L012",
            f"{len(small_pages)} 页正文存在小于 {min_font}pt 的字号（最小 {smallest}pt），投影时可能看不清",
            f"页码：{page_str}",
        )

    # L015 字体种类
    if len(all_fonts) > max_fonts:
        rep.add(
            "WARN", None, "L015",
            f"全篇使用 {len(all_fonts)} 种字体（阈值 {max_fonts}），建议收敛以保持统一",
            "、".join(sorted(all_fonts)),
        )

    # L016 页码：与页序做等距校验（页码 - 页序 应恒定），能直接定位到异常页
    pairs = [(s["index"], int(s["footer_num"])) for s in slides if s["footer_num"]]
    source = "页码占位符"
    if not pairs:
        pairs = [(s["index"], s["bottom_nums"][0]) for s in slides if s["bottom_nums"]]
        source = "页脚数字"

    if pairs:
        deltas = [num - pg for pg, num in pairs]
        major = max(set(deltas), key=deltas.count)
        bad = [(pg, num) for pg, num in pairs if num - pg != major]
        if bad:
            detail = "、".join(f"第 {pg} 页显示 {num}" for pg, num in bad[:6])
            more = f" 等 {len(bad)} 页" if len(bad) > 6 else ""
            rep.add(
                "WARN", None, "L016",
                f"页码与页序不一致（{source}）：{detail}{more}，疑似删页后未更新页码",
                f"共 {len(bad)} 页异常",
            )
        else:
            covered = {pg for pg, _ in pairs}
            miss = [s["index"] for s in slides if s["index"] not in covered]
            if miss:
                rep.add(
                    "INFO", None, "L016",
                    f"{len(miss)} 页未检测到页码，对外交付时建议每页都加",
                    "页码：第 " + "、".join(str(p) for p in miss[:10]) + " 页",
                )
    else:
        rep.add("INFO", None, "L016", "全篇未检测到页码，对外交付时建议加上")

    return rep


# ---------------------------------------------------------------- 输出

def print_console(rep, deck_name, total):
    print(f"\n文件: {deck_name}")
    print(f"页数: {total}")
    print(
        f"问题: 必须修复 {rep.count('ERROR')} | 建议修复 {rep.count('WARN')} | 可选优化 {rep.count('INFO')}\n"
    )

    if not rep.issues:
        print("未发现问题。")
        return

    current = None
    for issue in rep.by_level():
        if issue["level"] != current:
            current = issue["level"]
            print(f"【{current} · {LEVEL_LABEL[current]}】")
        where = f"第 {issue['slide']} 页" if issue["slide"] else "全篇"
        print(f"  [{issue['rule']}] {where} {issue['message']}")
        if issue["evidence"]:
            print(f"      ↳ {issue['evidence']}")
    print("\n提示: 本工具只做检测，不会修改任何内容。")


def write_json(rep, out_path, deck_name, total):
    payload = {
        "file": os.path.basename(deck_name),
        "slides": total,
        "summary": {
            "error": rep.count("ERROR"),
            "warn": rep.count("WARN"),
            "info": rep.count("INFO"),
        },
        "issues": rep.by_level(),
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def write_md(rep, out_path, deck_name, total):
    lines = [
        "# PPT 交付前自检报告",
        "",
        f"- 文件：`{os.path.basename(deck_name)}`",
        f"- 页数：{total}",
        f"- 结果：必须修复 {rep.count('ERROR')} · 建议修复 {rep.count('WARN')} · 可选优化 {rep.count('INFO')}",
        "",
    ]
    for level in ("ERROR", "WARN", "INFO"):
        items = [i for i in rep.issues if i["level"] == level]
        if not items:
            continue
        lines.append(f"## {level} · {LEVEL_LABEL[level]}（{len(items)}）")
        lines.append("")
        lines.append("| 位置 | 规则 | 问题 | 证据 |")
        lines.append("|---|---|---|---|")
        for i in items:
            where = f"第 {i['slide']} 页" if i["slide"] else "全篇"
            ev = (i["evidence"] or "").replace("|", "\\|")
            lines.append(f"| {where} | {i['rule']} | {i['message']} | {ev} |")
        lines.append("")
    lines.append("> 本报告由 ppt-check 生成，工具只做检测，不修改原文件。")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description="PPTX 交付前自检（只读）")
    ap.add_argument("deck", nargs="?", help="待检查的 .pptx 文件路径")
    ap.add_argument("--config", help="自定义规则 JSON 路径")
    ap.add_argument("--json", dest="json_out", help="输出 JSON 报告路径")
    ap.add_argument("--md", dest="md_out", help="输出 Markdown 报告路径")
    ap.add_argument("--strict", action="store_true", help="存在 ERROR 时返回退出码 1，可用于 CI")
    ap.add_argument("--list-rules", action="store_true", help="列出全部检查规则后退出")
    args = ap.parse_args()

    if args.list_rules:
        print(f"{'规则':<8}{'级别':<8}说明")
        for rid, lvl, desc in RULES:
            print(f"{rid:<8}{lvl:<8}{desc}")
        return 0

    if not args.deck:
        ap.print_help()
        return 2

    cfg = dict(DEFAULT_CONFIG)
    if args.config:
        if not os.path.isfile(args.config):
            print(f"错误: 找不到配置文件 {args.config}", file=sys.stderr)
            return 2
        with open(args.config, "r", encoding="utf-8") as f:
            user_cfg = json.load(f)
        # 占位符词表取并集：用户配置只做追加，避免覆盖内置词表后漏检
        extra = user_cfg.pop("placeholder_words", None)
        cfg.update(user_cfg)
        if extra:
            cfg["placeholder_words"] = list(dict.fromkeys(list(cfg["placeholder_words"]) + list(extra)))

    if not os.path.isfile(args.deck):
        print(f"错误: 找不到文件 {args.deck}", file=sys.stderr)
        return 2

    try:
        slides = load_deck(args.deck)
    except (ValueError, KeyError, ET.ParseError) as e:
        print(f"错误: {e}", file=sys.stderr)
        return 2

    rep = lint(slides, cfg)
    print_console(rep, args.deck, len(slides))

    if args.json_out:
        write_json(rep, args.json_out, args.deck, len(slides))
        print(f"JSON 报告: {args.json_out}")
    if args.md_out:
        write_md(rep, args.md_out, args.deck, len(slides))
        print(f"Markdown 报告: {args.md_out}")

    if args.strict and rep.count("ERROR") > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
