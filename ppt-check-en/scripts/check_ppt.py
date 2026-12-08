#!/usr/bin/env python3
"""ppt-check: mechanical pre-delivery self-check for PPTX files.

Read-only. No file is ever modified. Findings are reported at three levels:
ERROR / WARN / INFO.

Usage:
    python check_ppt.py your_file.pptx
    python check_ppt.py your_file.pptx --json report.json --md report.md
    python check_ppt.py your_file.pptx --config my_rules.json --strict

Standard library only (parses OOXML directly), no pip install required.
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

DEFAULT_PAGE_H = 6858000  # 4:3 default page height (EMU)

DEFAULT_CONFIG = {
    # Words that raise an ERROR when still present in the deck
    # Chinese entries are kept so the built-in list still covers Chinese decks;
    # English entries cover the placeholders produced by English templates.
    "placeholder_words": [
        "点击输入", "单击此处", "在此输入", "点击添加", "点击此处",
        "请输入标题", "请输入正文", "请输入文本", "此处输入", "这里输入", "添加标题",
        "Lorem ipsum", "TODO", "TBD", "XXX", "待补充", "待完善", "（略）",
        "Click to add", "Click to edit",
        "Click to add title", "Click to add text", "Click to add subtitle",
        "Click to add body text", "Double-click to add text",
        "Add title", "Add text", "Add subtitle",
        "Enter title", "Enter text", "Insert title", "Insert text",
        "Your text here", "Sample text", "TBC",
    ],
    # Term consistency: [preferred form, variant 1, variant 2, ...]
    "term_pairs": [],
    "max_fonts": 3,
    "min_font_size": 10,
    # Body text per slide: characters for Chinese, words for English
    # (600 English characters is only ~100 words, which is not a lot)
    "max_chars_per_slide": 600,
    "max_words_per_slide": 120,
    # Title length: characters for Chinese, words for English
    "min_title_len": 4,
    "max_title_len": 40,
    "min_title_words": 1,
    "max_title_words": 15,
    "check_ascii_paren": True,
    # Consecutive spaces produce many false positives (header separators, layout
    # spacing), so this check is off by default
    "check_continuous_space": False,
    # Region thresholds treated as footer / header (ratio of page height)
    "footer_ratio": 0.92,
    "header_ratio": 0.06,
}

LEVEL_ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}
LEVEL_LABEL = {"ERROR": "must fix", "WARN": "should fix", "INFO": "optional"}

RULES = [
    ("L001", "ERROR", "Unreplaced placeholders (Click to add, TODO, TBD, etc.)"),
    ("L002", "ERROR", "Empty slide (no text and no image/table; image-only slides downgraded to INFO)"),
    ("L003", "WARN", "Missing title"),
    ("L004", "WARN", "Title too short / too long"),
    ("L005", "INFO", "Title states a topic instead of a conclusion"),
    ("L006", "WARN", "Full-width digits"),
    ("L007", "WARN", "Space between number and percent sign"),
    ("L008", "INFO", "Half-width parentheses in Chinese text"),
    ("L009", "INFO", "Consecutive spaces (disabled by default)"),
    ("L010", "INFO", "Leading / trailing spaces in a paragraph"),
    ("L011", "WARN", "Too much body text on a single slide (characters for Chinese, words for English)"),
    ("L012", "WARN", "Font too small in the body area (source / note lines excluded)"),
    ("L013", "WARN", "Inconsistent term spelling"),
    ("L014", "WARN", "Duplicate slide (identical text and images)"),
    ("L015", "WARN", "Too many font families (subset prefixes and symbol fonts excluded)"),
    ("L016", "WARN", "Page numbers do not match slide order, or are missing"),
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


# ---------------------------------------------------------------- OOXML parsing

def _slide_order(zf):
    """Return slide part paths in the real order defined by presentation.xml."""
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


# Symbol / icon fonts are excluded from the body font-family count
SYMBOL_FONTS = {
    "Wingdings", "Wingdings 2", "Wingdings 3", "Webdings", "Symbol",
    "Marlett", "MT Extra", "Monotype Sorts", "MS Reference Specialty",
}

# Source / note lines: industry convention is a small font, so they are excluded
# from the body font-size check. Chinese markers are kept for content parity.
NOTE_LINE_RE = re.compile(
    r"^\s*(来源|资料来源|数据来源|注释|备注|注\s*[:：]|"
    r"source|sources|note|notes|data source|reference|references)",
    re.I,
)


def _clean_font(face):
    """Strip OOXML subset prefixes (e.g. ACPLQH+Wingdings); drop theme fonts and symbol fonts."""
    face = (face or "").strip()
    if not face or face.startswith("+"):  # +mj-lt / +mn-ea are theme refs, not real fonts
        return None
    face = re.sub(r"^[A-Z]{6}\+", "", face).strip()
    if not face or face in SYMBOL_FONTS:
        return None
    return face


def _shape_fonts_sizes(sp):
    """Return (fonts, body font sizes); source / note lines are skipped when collecting sizes."""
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


CHROME_TYPES = {"footer", "sldNum", "dt"}  # footer, page number, date: not body text

# Structural slide titles: length and conclusion checks are skipped
STRUCT_TITLES = ("目录", "议程", "CONTENTS", "Contents", "AGENDA", "Agenda",
                 "谢谢", "感谢", "封底", "Q&A", "附录", "Appendix", "APPENDIX",
                 "THANKS", "THANKYOU", "OUTLINE", "OVERVIEW")

# Appendix-style slides are naturally dense: skip the text-volume check
APPENDIX_WORDS = ("附录", "Appendix", "APPENDIX", "资料来源", "参考文献")


def parse_slide(xml_bytes, index, path, page_h, media_map=None):
    root = ET.fromstring(xml_bytes)

    # Visual elements: a slide with images / tables / charts is not empty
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
    title_candidates = []  # (y_ratio, max_size, text): upper-page candidates
    all_candidates = []  # page-wide candidates: section dividers center their title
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

        # Footer area: collect digits from plain text boxes at the bottom
        # (page numbers are often added as manual text boxes), ignore the rest
        if y_ratio is not None and y_ratio > DEFAULT_CONFIG["footer_ratio"]:
            if len(paras) == 1 and re.fullmatch(r"\d{1,3}", paras[0]):
                bottom_nums.append(int(paras[0]))
            continue

        content_paras.extend(paras)
        body_sizes |= sp_sizes

        # Title candidates: upper-page text first; also record every text block so
        # section dividers can fall back to the largest font on the page
        max_size = max(sp_sizes) if sp_sizes else 0
        head = paras[0].strip()
        # If the first paragraph is a bare section number (Part 01 / 01), merge it
        # with the next paragraph so the number is neither taken as the title nor lost
        if SECTION_NO_RE.match(head) and len(paras) > 1:
            head = f"{head} {paras[1].strip()}".strip()
        if re.search(r"[A-Za-z\u4e00-\u9fff]", head) and not SECTION_NO_RE.match(head):
            all_candidates.append((y_ratio if y_ratio is not None else 0.5, max_size, head))
            if y_ratio is not None and y_ratio < 0.3:
                title_candidates.append((y_ratio, max_size, head))

    title = "".join(title_parts).strip()

    # No title placeholder: fall back to "near the top + large font"
    if not title and title_candidates:
        title_candidates.sort(key=lambda c: (round(c[0], 2), -c[1]))
        top = title_candidates[0]
        if top[1] >= 12 or len(top[2]) >= 6:
            title = top[2]

    # Still no title: section divider / cover layouts center the title, so take the
    # largest text block on the page
    if not title and all_candidates:
        big = [c for c in all_candidates if c[1] >= 20 and len(c[2]) >= 2]
        if big:
            big.sort(key=lambda c: (-c[1], c[0]))
            title = big[0][2]

    # Candidate sequence: upper-page candidates first, then page-wide large-font
    # candidates, so cross-slide header disambiguation can fall back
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
    """rId -> media file name, used to compare images across slides (duplicate detection)."""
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
    """Whether a candidate looks like a title: reject sentences, slogans and long body lines."""
    t = (t or "").strip()
    if not t:
        return False
    if len(t) > 60:
        return False
    # Sentence traits: ending punctuation, dense punctuation inside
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
    """A title repeated across slides is usually a running header / master title; use the next candidate."""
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
            # Only replace when the candidate clearly looks like a title; long body
            # sentences keep the original verdict to avoid introducing new false positives
            if not _looks_like_title(cand):
                continue
            s["title"] = cand
            break
    return slides


def load_deck(pptx_path):
    if not zipfile.is_zipfile(pptx_path):
        raise ValueError(
            f"Not a valid PPTX file (broken zip structure or wrong format): {pptx_path}"
        )
    with zipfile.ZipFile(pptx_path) as zf:
        page_h = _page_height(zf)
        slides = [
            parse_slide(zf.read(path), i, path, page_h, _slide_media_map(zf, path))
            for i, path in enumerate(_slide_order(zf), start=1)
        ]
    return _demote_running_headers(slides)


# ---------------------------------------------------------------- rules

CN_NUM_RE = re.compile(r"[\uff10-\uff19]")
# Section divider titles (01 / 第1章 / PART 2): the title is a number, so no length check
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
        # Normalized title (whitespace removed) for appendix exemptions, so that
        # "附 录 ｜ 说明" is not missed
        title_norm = re.sub(r"\s", "", title)
        all_fonts |= s["fonts"]

        # L001 leftover placeholder (both body and title are checked)
        for w in placeholder_words:
            if w in text or w in title:
                rep.add("ERROR", idx, "L001", f'unreplaced placeholder found: "{w}"', w)

        # L002 empty slide: only when there is neither text nor image / table
        if not text.strip():
            if s.get("visual_count"):
                rep.add(
                    "INFO", idx, "L002",
                    "no text, only image / table elements; confirm it is "
                    "intentionally a visual-only slide",
                )
            else:
                rep.add(
                    "ERROR", idx, "L002",
                    "no body text and no images; it looks empty or "
                    "its content is missing",
                )

        # L003 missing title (cover excluded); image-only slides are covered by L002
        if idx > 1 and not title and text.strip():
            missing_titles.append(idx)

        # L004 title length: characters for Chinese, words for English; section
        # dividers and structural titles are exempt
        if title and not any(k.upper() in title_norm.upper() for k in STRUCT_TITLES):
            t_clean = title.strip()
            cjk_n = len(re.findall(r"[\u4e00-\u9fff]", t_clean))
            word_n = len(re.findall(r"[A-Za-z][A-Za-z'’\-]*", t_clean))
            if SECTION_NO_RE.match(t_clean):
                pass  # section divider, the title is the section number
            elif cjk_n >= 2:
                n = len(re.sub(r"\s", "", t_clean))
                if n < min_title:
                    rep.add(
                        "WARN", idx, "L004",
                        f"title too short ({n} characters); it may carry too little information",
                        title,
                    )
                elif n > max_title:
                    rep.add(
                        "WARN", idx, "L004",
                        f"title too long ({n} characters, limit {max_title}); consider shortening it",
                        title,
                    )
            elif not re.search(r"[=＝<>≥≤±]", t_clean):
                if word_n < min_title_words:
                    rep.add(
                        "WARN", idx, "L004",
                        f"title too short ({word_n} English words); it may carry too little information",
                        title,
                    )
                elif word_n > max_title_words:
                    rep.add(
                        "WARN", idx, "L004",
                        f"title too long ({word_n} English words, limit {max_title_words}); consider shortening it",
                        title,
                    )

            # L005 topic-style title
            if re.match(r"^(关于|浅析|浅谈|概述|简介)", title):
                rep.add(
                    "INFO", idx, "L005",
                    "title reads as a topic rather than a conclusion; write the answer into the title",
                    title,
                )

        # L006 full-width digits
        m = CN_NUM_RE.search(text)
        if m:
            rep.add(
                "WARN", idx, "L006",
                "full-width digits found; use half-width digits for consistency",
                _snippet(text, m.start()),
            )

        # L007 number separated from percent sign
        m = PCT_SPACE_RE.search(text)
        if m:
            rep.add(
                "WARN", idx, "L007",
                "space between the number and the percent sign; set them tight (e.g. 30%)",
                _snippet(text, m.start()),
            )

        # L008 half-width parentheses around Chinese
        if cfg.get("check_ascii_paren", True):
            m = CN_PAREN_RE.search(text)
            if m:
                rep.add(
                    "INFO", idx, "L008",
                    "half-width parentheses used inside Chinese text; use full-width parentheses instead",
                    m.group(),
                )

        # L009 consecutive spaces (disabled by default)
        if cfg.get("check_continuous_space", False):
            m = DOUBLE_SPACE_RE.search(text)
            if m:
                rep.add(
                    "INFO", idx, "L009",
                    "consecutive spaces found; possible layout leftover",
                    _snippet(text, m.start()),
                )

        # L010 leading / trailing spaces in a paragraph
        for para in s["paragraphs"]:
            if para and para != para.strip():
                rep.add(
                    "INFO", idx, "L010",
                    "paragraph has leading or trailing spaces",
                    para.strip()[:20],
                )
                break

        # L011 body text volume: characters for Chinese, words for English
        # (counting characters on English decks produces widespread false positives)
        if not any(k in title_norm for k in APPENDIX_WORDS):
            cjk_n = len(re.findall(r"[\u4e00-\u9fff]", text))
            word_n = len(re.findall(r"[A-Za-z][A-Za-z'’\-]*", text))
            if cjk_n >= word_n:
                n_body, limit, unit = len(re.sub(r"\s", "", text)), max_chars, "characters"
            else:
                n_body, limit, unit = word_n, max_words, "words"
            if n_body > limit:
                rep.add(
                    "WARN", idx, "L011",
                    f"body text has {n_body} {unit} (limit {limit} {unit}); risk of overflow "
                    "or information overload",
                    title or "",
                )

        # L012 body font too small (collect first, aggregate across the deck to avoid noise)
        small = sorted(x for x in s["sizes"] if x < min_font)
        if small:
            small_pages.append((idx, small[0]))

        # L013 inconsistent terms
        for pair in term_pairs:
            if not pair:
                continue
            std, variants = pair[0], pair[1:]
            for v in variants:
                if v and v in text:
                    rep.add(
                        "WARN", idx, "L013",
                        f'inconsistent term: "{v}" found; use "{std}" instead',
                        v,
                    )

        # L014 duplicate slide: only when both text and images match, so "continuation"
        # or "same text, new image" slides are not flagged
        key = re.sub(r"\s", "", text)
        if key and len(key) > 20:
            sig = (key, tuple(sorted(s.get("media_refs") or ())))
            if sig in seen_text:
                rep.add(
                    "WARN", idx, "L014",
                    f"same text and images as slide {seen_text[sig]}; possible duplicate slide",
                )
            else:
                seen_text[sig] = idx

    # L003 aggregated output: a deck-wide title problem is merged into one entry
    if missing_titles:
        total = len(slides)
        page_str = ", ".join(str(p) for p in missing_titles[:15])
        if len(missing_titles) > 15:
            page_str += ", ..."
        if len(missing_titles) >= 5 and total and len(missing_titles) / total >= 0.5:
            rep.add(
                "WARN", None, "L003",
                f"{len(missing_titles)}/{total} slides have no detectable title; the file may be a "
                "template skeleton, or titles may not use placeholders",
                f"Slides: {page_str}",
            )
        else:
            for pg in missing_titles:
                rep.add(
                    "WARN", pg, "L003",
                    "no title detected; confirm whether this slide should have one",
                )

    # L012 aggregated output
    if small_pages:
        smallest = min(v for _, v in small_pages)
        page_str = ", ".join(str(pg) for pg, _ in small_pages[:10])
        if len(small_pages) > 10:
            page_str += ", ..."
        rep.add(
            "WARN", None, "L012",
            f"{len(small_pages)} slides have body text smaller than {min_font}pt "
            f"(smallest {smallest}pt); may be hard to read when projected",
            f"Slides: {page_str}",
        )

    # L015 font families
    if len(all_fonts) > max_fonts:
        rep.add(
            "WARN", None, "L015",
            f"uses {len(all_fonts)} fonts (limit {max_fonts}); consider consolidating "
            "them for consistency",
            ", ".join(sorted(all_fonts)),
        )

    # L016 page numbers: check equal spacing (page number - slide index should be
    # constant), which points straight at the offending slides
    pairs = [(s["index"], int(s["footer_num"])) for s in slides if s["footer_num"]]
    source = "page-number placeholder"
    if not pairs:
        pairs = [(s["index"], s["bottom_nums"][0]) for s in slides if s["bottom_nums"]]
        source = "footer digits"

    if pairs:
        deltas = [num - pg for pg, num in pairs]
        major = max(set(deltas), key=deltas.count)
        bad = [(pg, num) for pg, num in pairs if num - pg != major]
        if bad:
            detail = ", ".join(f"slide {pg} shows {num}" for pg, num in bad[:6])
            more = f" and {len(bad)} slides in total" if len(bad) > 6 else ""
            rep.add(
                "WARN", None, "L016",
                f"page numbers do not match slide order ({source}): {detail}{more}; "
                "page numbers may not have been updated after deleting slides",
                f"{len(bad)} slides affected",
            )
        else:
            covered = {pg for pg, _ in pairs}
            miss = [s["index"] for s in slides if s["index"] not in covered]
            if miss:
                rep.add(
                    "INFO", None, "L016",
                    f"no page number detected on {len(miss)} slides; add page numbers to every "
                    "slide for external delivery",
                    "Slides: " + ", ".join(str(p) for p in miss[:10]),
                )
    else:
        rep.add(
            "INFO", None, "L016",
            "no page numbers detected in this deck; add them for external delivery",
        )

    return rep


# ---------------------------------------------------------------- output

def print_console(rep, deck_name, total):
    print(f"\nFile: {deck_name}")
    print(f"Slides: {total}")
    print(
        f"Issues: must fix {rep.count('ERROR')} | should fix {rep.count('WARN')} | "
        f"optional {rep.count('INFO')}\n"
    )

    if not rep.issues:
        print("No issues found.")
        return

    current = None
    for issue in rep.by_level():
        if issue["level"] != current:
            current = issue["level"]
            print(f"[{current} · {LEVEL_LABEL[current]}]")
        where = f"Slide {issue['slide']}: " if issue["slide"] else "Deck: "
        print(f"  [{issue['rule']}] {where}{issue['message']}")
        if issue["evidence"]:
            print(f"      ↳ {issue['evidence']}")
    print("\nNote: this tool only reports issues; it never modifies the file.")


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
        "# PPT Pre-Delivery Self-Check Report",
        "",
        f"- File: `{os.path.basename(deck_name)}`",
        f"- Slides: {total}",
        f"- Result: must fix {rep.count('ERROR')} · should fix {rep.count('WARN')} · "
        f"optional {rep.count('INFO')}",
        "",
    ]
    for level in ("ERROR", "WARN", "INFO"):
        items = [i for i in rep.issues if i["level"] == level]
        if not items:
            continue
        lines.append(f"## {level} · {LEVEL_LABEL[level]} ({len(items)})")
        lines.append("")
        lines.append("| Location | Rule | Issue | Evidence |")
        lines.append("|---|---|---|---|")
        for i in items:
            # Location and issue are separate table columns, so the prefix is not
            # concatenated into the message here (a colon would leave a trailing
            # space in the cell); the console output joins them as "Slide N: ..."
            where = f"Slide {i['slide']}" if i["slide"] else "Deck"
            ev = (i["evidence"] or "").replace("|", "\\|")
            lines.append(f"| {where} | {i['rule']} | {i['message']} | {ev} |")
        lines.append("")
    lines.append(
        "> Generated by ppt-check. The tool only reports issues and never modifies the "
        "original file."
    )
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Pre-delivery self-check for PPTX files (read-only)")
    ap.add_argument("deck", nargs="?", help="path to the .pptx file to check")
    ap.add_argument("--config", help="path to a custom rules JSON file")
    ap.add_argument("--json", dest="json_out", help="path for the JSON report")
    ap.add_argument("--md", dest="md_out", help="path for the Markdown report")
    ap.add_argument("--strict", action="store_true", help="exit with code 1 when any ERROR is found (for CI)")
    ap.add_argument("--list-rules", action="store_true", help="list all rules and exit")
    args = ap.parse_args()

    if args.list_rules:
        print(f"{'Rule':<8}{'Level':<8}Description")
        for rid, lvl, desc in RULES:
            print(f"{rid:<8}{lvl:<8}{desc}")
        return 0

    if not args.deck:
        ap.print_help()
        return 2

    cfg = dict(DEFAULT_CONFIG)
    if args.config:
        if not os.path.isfile(args.config):
            print(f"Error: config file not found: {args.config}", file=sys.stderr)
            return 2
        with open(args.config, "r", encoding="utf-8") as f:
            user_cfg = json.load(f)
        # Placeholder words are merged: a user config only appends, so it cannot
        # override the built-in list and cause missed detections
        extra = user_cfg.pop("placeholder_words", None)
        cfg.update(user_cfg)
        if extra:
            cfg["placeholder_words"] = list(dict.fromkeys(list(cfg["placeholder_words"]) + list(extra)))

    if not os.path.isfile(args.deck):
        print(f"Error: file not found: {args.deck}", file=sys.stderr)
        return 2

    try:
        slides = load_deck(args.deck)
    except (ValueError, KeyError, ET.ParseError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    rep = lint(slides, cfg)
    print_console(rep, args.deck, len(slides))

    if args.json_out:
        write_json(rep, args.json_out, args.deck, len(slides))
        print(f"JSON report: {args.json_out}")
    if args.md_out:
        write_md(rep, args.md_out, args.deck, len(slides))
        print(f"Markdown report: {args.md_out}")

    if args.strict and rep.count("ERROR") > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
