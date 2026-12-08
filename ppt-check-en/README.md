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

> **English** · [中文版 / Chinese version](../ppt-check-zh/README.md) · [Repository home](../README.md)

Every deck goes out with the same leftovers: a placeholder nobody replaced, a title that names the topic instead of stating the point, body text too small to read on a projector, page numbers that stopped matching the deck the moment a slide was cut, one concept called two different things on two slides. None of that needs a human eyeball. What needs judgement is the content.

ppt-check turns 16 pre-delivery checks into one command: standard-library Python only, zero dependencies, no `pip install`; it parses the PPTX read-only and never modifies, saves or touches your file.

[![License](https://img.shields.io/badge/license-MIT-green.svg)](../LICENSE)
[![Python](https://img.shields.io/badge/python-3.7%2B-blue.svg)](https://www.python.org/)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)
![Rules](https://img.shields.io/badge/rules-16-blueviolet.svg)

**Run it:**

```bash
git clone https://github.com/ccgagako/ppt-check.git
cd ppt-check/ppt-check-en
python scripts/check_ppt.py your_file.pptx
```

The Chinese build is the same command inside `ppt-check-zh`. Rule set, thresholds, CLI flags, JSON shape and exit codes are identical across both; only the user-facing wording is translated.

**Real numbers:** 20 production decks, each checked, fixed against the report, then re-checked.

| Metric | Before | After |
| --- | --- | --- |
| Total issues | 182 | 93 |
| ERROR (must fix) | 37 | 13 |
| WARN (should fix) | 131 | 36 |
| INFO (optional) | 14 | 44 |

16 rules, IDs L001–L016. ERROR is what has to reach zero before delivery; `--strict` also blocks on WARN, and INFO stays advisory.

## Why this exists

Before every delivery I was flipping through the deck by hand looking for the same things: template placeholders still in place, titles that state a topic, fonts too small to read when projected, page numbers that were never updated after a slide was deleted, one concept called two different things on two different slides. All of that is machine-checkable, and all of it leaks to the client if nobody checks.

This tool pins those checks down. A thirty-slide deck finishes in one or two seconds.

## Install

One script, standard library only (3.7+), no `pip install` needed.

```bash
git clone https://github.com/ccgagako/ppt-check.git
cd ppt-check/ppt-check-en
python scripts/check_ppt.py your_file.pptx
```

## Usage

```bash
# Console output
python scripts/check_ppt.py your_file.pptx

# Export reports as well
python scripts/check_ppt.py your_file.pptx --json report.json --md report.md

# Custom rules
python scripts/check_ppt.py your_file.pptx --config my_rules.json

# CI: exit code 1 when any ERROR is found
python scripts/check_ppt.py your_file.pptx --strict

# List the rules
python scripts/check_ppt.py --list-rules
```

Example output:

```
File: consulting_proposal_v2.pptx
Slides: 22
Issues: must fix 1 | should fix 2 | optional 2

[ERROR · must fix]
  [L001] Slide 7: unreplaced placeholder found: "Click to add title"
      ↳ Click to add title

[WARN · should fix]
  [L012] Deck: 9 slides have body text smaller than 10pt (smallest 7.0pt); may be hard to read when projected
      ↳ Slides: 2, 3, 5, 6, 7, 8, 9, 10, 13
  [L016] Deck: page numbers do not match slide order (page-number placeholder): slide 22 shows 24; page numbers may not have been updated after deleting slides
      ↳ 1 slides affected

[INFO · optional]
  [L002] Slide 15: no text, only image / table elements; confirm it is intentionally a visual-only slide
  [L016] Deck: no page number detected on 1 slides; add page numbers to every slide for external delivery
      ↳ Slides: 1

Note: this tool only reports issues; it never modifies the file.
```

## Rules

| Rule | Level | What it checks |
|---|---|---|
| L001 | ERROR | Leftover placeholders (Click to add, TODO, TBD, etc.) |
| L002 | ERROR/INFO | Empty slide (no text and no image is ERROR; image-only slides drop to INFO) |
| L003 | WARN | Missing title (reported when no title can be detected; image-only slides are not reported twice) |
| L004 | WARN | Title too short / too long (characters for Chinese, words for English; section numbers exempt) |
| L005 | INFO | Title states a topic instead of a conclusion |
| L006 | WARN | Full-width digits |
| L007 | WARN | Space between number and percent sign (e.g. `30 %`) |
| L008 | INFO | Half-width parentheses in Chinese text |
| L009 | INFO | Consecutive spaces (disabled by default) |
| L010 | INFO | Leading / trailing spaces in a paragraph |
| L011 | WARN | Too much body text on one slide (characters for Chinese, words for English) |
| L012 | WARN | Font too small in the body area (source / note lines excluded) |
| L013 | WARN | Inconsistent term spelling |
| L014 | WARN | Duplicate slide (identical text and images) |
| L015 | WARN | Too many font families (subset prefixes and symbol fonts excluded) |
| L016 | INFO/WARN | Page numbers do not match slide order, or are missing |

Detailed triggers are in [references/rules.md](references/rules.md).

## Configuration

Every default can be overridden. Write a JSON file and pass it in:

```json
{
  "term_pairs": [["carbon emissions", "CO2 emissions", "carbon emission"]],
  "min_font_size": 8,
  "max_fonts": 4,
  "max_words_per_slide": 150,
  "check_continuous_space": true
}
```

| Field | Default | Description |
|---|---|---|
| `placeholder_words` | built-in list | Words that raise an ERROR when still present; words in the config are **appended** to the built-in list, never replace it |
| `term_pairs` | `[]` | Term table: the first entry is the preferred form, the rest are variants to unify |
| `max_fonts` | 3 | Maximum number of font families allowed |
| `min_font_size` | 10 | Minimum body font size (pt) |
| `max_chars_per_slide` | 600 | Maximum body characters on a Chinese-dominant slide |
| `max_words_per_slide` | 120 | Maximum body words on an English-dominant slide |
| `min_title_len` | 4 | Minimum Chinese title length (characters) |
| `max_title_len` | 40 | Maximum Chinese title length (characters) |
| `min_title_words` | 1 | Minimum English title length (words) |
| `max_title_words` | 15 | Maximum English title length (words) |
| `check_ascii_paren` | true | Check half-width parentheses inside Chinese text |
| `check_continuous_space` | false | Check consecutive spaces (high false-positive rate, off by default) |
| `footer_ratio` | 0.92 | Page-height ratio above which a region counts as footer |
| `header_ratio` | 0.06 | Page-height ratio below which a region counts as header (excluded from body statistics) |

## Deliberate trade-offs

**Better to miss one than to make noise.** In the first draft of the rules, "missing title" fired on every single slide and "consecutive spaces" fired on every header decoration. Nobody reads that report twice. So:

- Deck-wide issues (font size, fonts, page numbers) are aggregated into one entry instead of one per slide
- High-false-positive rules (consecutive spaces) are off by default; turn them on when needed
- Page numbers use the mode of "page number − slide index" as the baseline, so only slides that deviate get "probably not updated after a delete"; a deck with no page numbers gets an INFO only
- Slides with no text but with images / tables / charts get an INFO, not an empty-slide ERROR — courseware and chart decks look like that all the time
- Chinese and English use separate thresholds (characters vs words), so English decks are no longer flagged as overloaded by character count
- Font counting strips `ABCDEF+` subset prefixes, theme-font references and Wingdings-style symbol fonts
- A title repeated on 3 or more slides is treated as a running header and the next candidate is used; candidates carrying sentence traits such as full stops or commas are not substituted
- Contents, back cover, appendix and acknowledgement slides are exempt from length and text-volume checks

**If it cannot tell, it says so.** When a title is a plain text box rather than a placeholder, the tool infers it from position and font size; when inference fails it reports "No title detected" instead of inventing a title.

## What it cannot do

- Does not check content correctness: whether sentences are right, whether data is accurate
- Does not render: cannot catch text overflow, overlap or misalignment
- Does not judge visual design: colour, alignment, whitespace
- Does not support legacy `.ppt` (save as `.pptx` first)

## Compatibility

Tested on `.pptx` files saved by Office 2016+ and WPS. A PPTX is a zip of XML, so the script parses OOXML directly and depends on neither PowerPoint nor python-pptx.

## License

MIT
*This content is AI-generated and for reference only.*
