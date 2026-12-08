---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: ff692e9a6734b0ecbba67930d7da21e9_3a2c9e28f34c11f1a06b525400e11f43
    ReservedCode1: Z1uTsqBFzNQy9KaRXCBdqmW0Z1xvsRTBnEqA3mJGkb2VYIdJ1y0XKuMEXZO/Aut2rCnawpDoQN1w1Dp2D6WvupLz49EEKsLQ1pU4bIdZ7n4cyz6nO5gDBmnGnLTCMQBB
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: ff692e9a6734b0ecbba67930d7da21e9_3a2c9e28f34c11f1a06b525400e11f43
    ReservedCode2: Z1uTsqBFzNQy9KaRXCBdqmW0Z1xvsRTBnEqA3mJGkb2VYIdJ1y0XKuMEXZO/Aut2rCnawpDoQN1w1Dp2D6WvupLz49EEKsLQ1pU4bIdZ7n4cyz6nO5gDBmnGnLTCMQBB
---



# Rule reference

16 rules by default: 2 ERROR, 10 WARN, 4 INFO. Every rule below lists its level, its trigger condition, how the decision is made, and its limits. The limits matter more than the rules — you need to know what the tool is **not** telling you.

## L001 Leftover placeholders — ERROR

**Trigger**: a word from `placeholder_words` still appears in the title or body text.

**Built-in word list** (Chinese entries are kept for Chinese template wording; English entries cover what English templates and rough drafts leave behind):

`点击输入` `单击此处` `在此输入` `点击添加` `点击此处` `请输入标题` `请输入正文` `请输入文本` `此处输入` `这里输入` `添加标题` `Lorem ipsum` `TODO` `TBD` `XXX` `待补充` `待完善` `（略）` `Click to add` `Click to edit` `Click to add title` `Click to add text` `Click to add subtitle` `Click to add body text` `Double-click to add text` `Add title` `Add text` `Add subtitle` `Enter title` `Enter text` `Insert title` `Insert text` `Your text here` `Sample text` `TBC`

**Why ERROR**: there is no scenario where delivering this is acceptable. As soon as the recipient sees "Click to add title" they conclude nobody proofread the deck.

**Note**: words from `--config` are **appended** to the built-in list, they never replace it. This is deliberate: if config could replace the list, one careless config would silently switch this rule off and the deck would ship with placeholders in it.

**Limit**: matching is literal substring matching. `TBD` inside a legitimate abbreviation will be flagged. If that happens, take `TBD` out of the config list — do not ignore it.

## L002 Empty slide — ERROR / INFO

**Trigger**: a slide whose body text is empty after stripping.

**How it is decided**:

- Body text is empty **and** the slide contains no images / tables / charts: **ERROR** (a genuinely empty page, content almost certainly missing)
- Body text is empty **but** the slide contains images, tables or charts: **INFO** (a visual-only page; courseware and chart decks look like that all the time, do not treat it as an error)

**Limit**: "has content" is judged by element count (`p:pic` / `p:graphicFrame`), not by rendering, so it cannot tell whether the image actually loaded or whether a chart rendered blank. A visual-only slide that the user considers a mistake has to be caught by a human.

## L003 Missing title — WARN

**Trigger**: on slides 2 and later, no title can be detected and the slide does have body text. The cover is exempt (a cover title is often an image, or deliberately absent).

**Title detection order** (L003 / L004 / L005 all rely on it, so it is spelled out):

1. A placeholder of type `title` or `ctrTitle`
2. Otherwise, infer from **near the top of the page + large font**: a plain text box with `y` in the top 30% of the page, and its largest font at 12pt or more, or its text at least 6 characters long
3. Otherwise, **section divider / cover** fallback: a text block **anywhere on the page** with a font of 20pt or more and at least 2 characters (dividers and covers centre their title)
4. **Running header disambiguation**: when the same title appears on 3 or more slides, it is treated as a running header / master title and the next candidate is used. Text carrying sentence traits (ending in `。；;，,、：:！!？?`, or containing a comma or full stop and longer than 12 characters) or longer than 60 characters is not substituted, to avoid trading one false positive for another

**Aggregation**: when 5 or more slides (and at least half of the deck) have no detectable title, one deck-wide entry is reported instead of one per slide; a file that is a bare template skeleton lands here.

**Limit**: when a title is built as a plain text box rather than a placeholder, inference can be wrong — body text sitting high on the page with a large font can be mistaken for a title, and a genuinely missing title can be inferred from some other text block. When that happens the finding says "No title detected" and the decision stays with a human.

## L004 Title too short / too long — WARN

**Trigger**: a title length outside the configured range.

**Chinese vs English, decided separately**:

- Chinese-dominant title (2 or more CJK characters): counted in **characters** after removing spaces, `min_title_len=4`, `max_title_len=40`
- English-dominant title: counted in **words**, `min_title_words=1`, `max_title_words=15`
- Titles containing `= < > ≥ ≤ ±` skip this rule entirely: they are conclusion-style data statements (e.g. `ROE = 18.4%`) and splitting them by length is meaningless

**Exemptions**:

- Section dividers (`01`, `第2章`, `03节`, `PART 4`) — the title is the section number
- Structural titles (`目录` / `Contents` / `Agenda` / `谢谢` / `Q&A` / `Appendix` / `谢谢观看` and similar) — these words are fine short

**Limit**: length is a weak proxy. A title can be the right length and still say nothing; that is L005's job, and it matches a fixed set of lead-ins only.

## L005 Topic-style title — INFO

**Trigger**: a title starting with `关于` / `浅析` / `浅谈` / `概述` / `简介`.

**Why INFO**: whether a title should carry a conclusion depends on the genre. Research reports often use topic headings, sales decks do not. INFO is a reminder, not a defect.

**Limit**: this rule only matches those five lead-ins. English titles get no such check at all (`Overview of...` is not matched) — by design, since English topic titles cover too wide a range to enumerate.

## L006 Full-width digits — WARN

**Trigger**: a character in the `０-９` range.

**Why WARN**: full-width digits come from copy-pasting Chinese web pages or from a Chinese input method left in full-width mode. They are visibly wider than half-width digits and look out of place next to numbers elsewhere in the deck.

**Limit**: only digits are checked, not full-width letters or punctuation (`Ａ`, `，` and `％` are not flagged; `％` appears in the L007 check instead).

## L007 Number separated from percent sign — WARN

**Trigger**: matching `\d\s+[%％]`, e.g. `30 %` or `30 ％`.

**Why WARN**: `30 %` and `30%` on two different slides look sloppy side by side, and a space before the percent sign is exactly the kind of detail a client notices.

**Limit**: only "number + space + percent sign" is matched. Spacing elsewhere (between a number and its unit, e.g. `30 亿元` / `30 bn`) is not normalised — that convention varies by user, and a fixed rule would generate more false positives than value.

## L008 Half-width parentheses around Chinese — INFO

**Trigger**: matching `[\u4e00-\u9fa5]\([\u4e00-\u9fa5]+\)`, a half-width `( )` pair with Chinese on both sides.

**Why INFO**: it is a typographic detail, not a defect. Mixed Chinese-English decks where the parenthetical content is English legitimately use half-width parentheses.

**Off switch**: `check_ascii_paren: false`.

**Limit**: only "Chinese (Chinese)" is matched. A half-width pair wrapping English or a number is not flagged, and neither is a mismatched pair such as `（abc)`.

## L009 Consecutive spaces — INFO

**Trigger**: matching `[^\s]  +[^\s]` (two or more spaces between non-space characters).

**Off by default** (`check_continuous_space: false`): headers built with spaces, table cells aligned by spaces and layout spacing all produce this. Turn it on only when the user is specifically worried about copy-paste leftovers.

**Limit**: only two or more plain spaces are matched. Non-breaking spaces and tabs are not.

## L010 Leading / trailing spaces in a paragraph — INFO

**Trigger**: a paragraph's text differs from its stripped form.

**Why INFO**: text boxes are often positioned by leaning on leading spaces, and it is invisible until the font is changed and everything shifts.

**Limit**: one finding per slide, so a deck with the same habit on every slide does not produce thirty entries.

## L011 Too much body text on one slide — WARN

**Trigger**: body text over the per-slide limit.

**Chinese and English counted separately**:

- If `CJK characters >= English words`, the slide counts as Chinese-dominant: characters after removing spaces, `max_chars_per_slide=600`
- Otherwise it counts as English-dominant: words, `max_words_per_slide=120`

**Why the split**: 600 English characters is only about 100 words. Counting English by characters flagged perfectly normal bilingual decks as overloaded. The threshold is per language.

**Exemptions**: appendix slides and source / reference slides (title contains `附录` / `Appendix` / `资料来源` / `参考文献`) — those are naturally dense, and flagging them is pure noise.

**Limit**: this counts text, it does not predict overflow. Whether the text actually runs off the page depends on the box size, font size, line spacing and layout; judging that needs rendering.

## L012 Body font too small — WARN

**Trigger**: a body font size below `min_font_size` (10pt by default).

**Exclusions**:

- Title placeholders, footer / page-number / date placeholders
- Text in the footer area (top ratio > `footer_ratio`, 0.92)
- Source / note lines: a paragraph starting with `来源` `资料来源` `数据来源` `注释` `备注` `注：` (or `Source` / `Sources` / `Note` / `Notes` / `Data source` / `Reference` / `References`) is skipped in full. A source line under a chart is conventionally 7–8pt and flagging it every time makes the rule worthless.

**Aggregation**: one deck-wide entry, carrying the number of slides affected, the smallest size, and the slide numbers.

**Limit**: the reported size is the smallest explicit `sz` on the shape, in points. Text inheriting its size from the theme or the layout has no explicit `sz` and is therefore not counted — so a "clean" result does not mean no text is small, only that no small text is explicitly set.

## L013 Inconsistent term spelling — WARN

**Trigger**: two or more spellings from the same `term_pairs` group appear in the deck.

**How it is decided**: `term_pairs` is a list of groups, `[["carbon emissions", "CO2 emissions", "carbon emission"]]`. The first entry is the preferred form; the rest are variants to unify. Every variant found is reported, with the preferred form given in the message.

**Requires configuration**: with no `term_pairs` the rule does nothing. This is deliberate — the tool does not guess which spelling the user wants.

**Limit**: literal substring matching within the deck, no normalisation (case, singular/plural, hyphenation). `CO2 emissions` and `CO2 emission` are two separate variants and both must be listed.

## L014 Duplicate slide — WARN

**Trigger**: two slides whose body text **and** image references are both identical.

**Why both**: "same text, different image" (a repeated template page with a new chart) and "continued" slides are normal. Flagging them as duplicates would be wrong. Only text plus images both matching counts.

**Minimum length**: identical text must be longer than 20 characters. Short text (a divider, a one-word page) matching is meaningless.

**Limit**: images are compared by file reference inside the package; the same picture re-imported as a separate file will not be recognised as identical. Text is compared after removing spaces only — a single word changed and it is not a duplicate.

## L015 Too many font families — WARN

**Trigger**: more than `max_fonts` distinct font families in the deck (3 by default).

**Cleaning before counting**:

- `ABCDEF+` subset prefixes are stripped (`ABCDEF+Calibri` → `Calibri`)
- Theme font references (`+mn-ea` / `+mj-lt`) are dropped, since they are not real families
- Symbol and icon fonts are dropped (`Wingdings`, `Wingdings 2/3`, `Webdings`, `Symbol`, `Marlett`, `MT Extra`, `Monotype Sorts`, `MS Reference Specialty`)

**Aggregation**: one deck-wide entry listing every family found.

**Limit**: only `latin` / `ea` / `cs` font attributes are collected. Fonts declared only inside theme XML (`theme1.xml`) and never applied to a shape are not seen, and neither are fonts that exist only in an embedded picture.

## L016 Page numbers do not match slide order, or are missing — WARN / INFO

**Trigger**: page numbers present somewhere in the deck.

**How it is decided**:

1. Collect page numbers from the `sldNum` placeholder; if there are none, fall back to **single digits in the footer area** (a footer text box holding only `1`–`999`). Page numbers are often added as manual text boxes, and those would otherwise be invisible to the check.
2. Compute `page number − slide index` for every slide. The most common value is the baseline.
3. Slides that deviate from the baseline are reported as **WARN** ("page numbers may not have been updated after deleting slides"), listing the offending slides.
4. If every page number matches but some slides have none: **INFO** ("add page numbers for external delivery").
5. If the deck has no page numbers at all: **INFO**.

**Why the mode rather than "page number must equal index"**: many decks start numbering on slide 2, or continue from an earlier section number. A fixed "must equal index" rule would flag those decks entirely and say nothing.

**Limit**: cannot tell whether a page number was typed by hand; it can only confirm internal consistency. When both a `sldNum` placeholder and a manual footer number exist, the placeholder wins — so a deck with a stale placeholder and a correct manual number is judged on the placeholder.
*This content is AI-generated and for reference only.*
