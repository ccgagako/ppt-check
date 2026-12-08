---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: ff692e9a6734b0ecbba67930d7da21e9_35f844f6f34c11f1b78a525400de85a5
    ReservedCode1: 0O2lGAX380BBrsTglSd7D+BYQARJ4MseELx5G9UBalEr1CQmMDm8skibboJOw1nZzWp07sZsoGj5UqeonWVOXX7Kma3uxIsBBe87utoeOmQMPTwEJFMEZ5SZ7zQ7EribaT2C4N4FdSZm2gub1PUuW0rB3E1hE8MiXxmahGxJts/hwy5wVFxN9XOQ7DU=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: ff692e9a6734b0ecbba67930d7da21e9_35f844f6f34c11f1b78a525400de85a5
    ReservedCode2: 0O2lGAX380BBrsTglSd7D+BYQARJ4MseELx5G9UBalEr1CQmMDm8skibboJOw1nZzWp07sZsoGj5UqeonWVOXX7Kma3uxIsBBe87utoeOmQMPTwEJFMEZ5SZ7zQ7EribaT2C4N4FdSZm2gub1PUuW0rB3E1hE8MiXxmahGxJts/hwy5wVFxN9XOQ7DU=
name: ppt-check-en
description: >-
  Pre-delivery self-check for PPT/PPTX decks: 16 rules covering unreplaced placeholders, blank slides, missing or overlong titles, overloaded body text, undersized fonts, inconsistent terminology, duplicate slides, too many font families and page-number mismatches, reported as ERROR/WARN/INFO. Use when the user asks to review a deck before delivery, find leftover placeholders or TODOs, unify fonts/page numbers/terminology, or wire deck checks into CI.
---





# ppt-check: pre-delivery self-check for PPT decks

## What this skill solves

Before a deck goes out, a handful of problems keep coming back, and all of them can be checked by a machine: template placeholders left in, titles that state a topic instead of a conclusion, fonts too small to read when projected, the same term spelled two different ways, page numbers not updated after slides were deleted. Flipping through twenty or thirty slides by hand is slow and easy to get wrong.

This skill hands those checks to a script. One run, one list of issues you can tick off one by one.

## When to use it

- The user says "this deck is about to be delivered, can you check it for problems"
- The user suspects placeholders / TODO / TBD are still in the deck
- The user wants a consistent check of font sizes, fonts, page numbers and terminology
- The user has just revised a deck and wants to know what is still outstanding
- The user wants a pre-delivery gate they can wire into CI

## When not to use it

- The user wants a **content-level** review (does the argument hold, is the data accurate, is the logic sound). That is outside this skill; this skill does mechanical checks only.
- The user wants a **visual design** judgement (colour, whitespace, alignment). That needs human eyes.
- The user wants to **edit** the deck. This skill only inspects; it never writes.
- The input is not `.pptx` (legacy `.ppt`, Keynote, or WPS `.dps` must be saved as `.pptx` first).

## How to run it

The script lives at `scripts/check_ppt.py` inside the skill directory. It uses the Python standard library only, so there is nothing to install.

```bash
# Simplest: a severity-grouped list in the console
python scripts/check_ppt.py deck_to_check.pptx

# Keep a record: write JSON and Markdown reports as well
python scripts/check_ppt.py deck_to_check.pptx --json report.json --md report.md

# With a house terminology standard
python scripts/check_ppt.py deck_to_check.pptx --config my_rules.json

# For CI: exit code 1 when any ERROR is found
python scripts/check_ppt.py deck_to_check.pptx --strict

# List every rule
python scripts/check_ppt.py --list-rules
```

Run once with the default configuration first. If some class of issue turns out to be a house convention for this user (consulting decks routinely set body text at 8pt, for example), do not edit the script: pass the adjusted thresholds through `--config` and explain in your reply what you changed and why.

## How to read the output

Three levels with fixed meanings:

| Level | Meaning | Delivery requirement |
|---|---|---|
| ERROR | A hard defect the recipient will notice immediately | Must be fixed; do not deliver without fixing |
| WARN | Probably a problem, possibly a deliberate choice | Judge each one; if you keep it, explain why in your reply |
| INFO | Consistency suggestion | Optional, depending on the audience |

Every issue is printed as `[RULE] Slide N: message`. Deck-wide issues (font families, page-number continuity) replace the `Slide N: ` prefix with `Deck: `. Evidence, when present, goes on the following line after a `↳`.

## How to reply to the user

Do not just drop a list on them. Follow this structure:

1. One-sentence verdict: can it ship. Example: `0 must-fix items, 3 should-fix items; it can ship, but fix the slide 13 title first.`
2. For each must-fix item: slide number, the original text, and why it is a problem
3. Should-fix items can be merged into a table, one row each
4. State explicitly what was not checked: content correctness, chart data and visual design are out of scope and need the user's own pass
5. If report files were written, list their paths

Never:
- Say "all checks passed" while WARN items remain unexplained
- Describe a WARN item as "fixed" — this tool does not touch the file
- Invent slide numbers without evidence

## What to do when the tool cannot tell

The script deliberately downgrades or stays silent in the following cases, and the user should be told:

- If page numbers were added as manual text boxes, the script may not be able to confirm they form a sequence; it will say "confirm manually". Do not decide for the user here.
- If titles were built as plain text boxes rather than title placeholders, the script infers them from "near the top + large font" and can get it wrong. When inference fails it reports "No title detected" and leaves the decision to the user.
- When the same title appears on 3 or more slides, the script treats it as a running header rather than a slide title and switches to the next candidate. If the deck really does repeat one topic name on every slide, titles will come out empty. That is expected behaviour.
- Slides with no text but with images / tables / charts get INFO only (visual-only pages) and are not judged ERROR. A genuinely emptied slide needs a human check.
- The term check relies on a mapping table the user supplies (`term_pairs`). With nothing configured it does nothing; never guess which spelling is correct.

## Boundaries (state them, do not overreach)

- **Read-only**: no writes, no Save As, no changes to the original PPTX
- **No content judgement**: sentence quality, data accuracy and logic are out of scope
- **No rendering**: nothing is rasterised, so text overflow, overlap and misalignment cannot be detected
- **No cross-file comparison**: one deck per run. Version diffing belongs to another skill

## Configuration

`--config` takes a JSON file that overrides the defaults. Full field descriptions are in `references/rules.md`.

| Field | Default | Purpose |
| --- | --- | --- |
| `min_font_size` | 10 | L012 minimum body font size (pt) |
| `max_fonts` | 3 | L015 maximum number of font families |
| `max_chars_per_slide` | 600 | L011 character limit per Chinese slide |
| `max_words_per_slide` | 120 | L011 word limit per English slide |
| `min_title_len` | 4 | L004 minimum Chinese title length (characters) |
| `max_title_len` | 40 | L004 maximum Chinese title length (characters) |
| `min_title_words` | 1 | L004 minimum English title length (words) |
| `max_title_words` | 15 | L004 maximum English title length (words) |
| `term_pairs` | `[]` | L013 term table: the first entry is the preferred form, the rest are variants to unify |
| `placeholder_words` | built-in list | L001 placeholder list; words from the config are appended |
| `check_ascii_paren` | `true` | L008 half-width parentheses inside Chinese text (INFO) |
| `check_continuous_space` | `false` | L009 consecutive spaces (high false-positive rate, off by default) |
| `footer_ratio` | 0.92 | Footer threshold (ratio of page height) |
| `header_ratio` | 0.06 | Header threshold (ratio of page height) |

```json
{
  "term_pairs": [["carbon emissions", "CO2 emissions", "carbon emission"]],
  "min_font_size": 8,
  "max_words_per_slide": 150
}
```

Before adjusting a threshold, run the default configuration once and describe what kind of document this is. Consulting and research decks commonly carry body text at 8–10pt, while decks meant for projection should stay at 10pt or above.
*This content is AI-generated and for reference only.*
