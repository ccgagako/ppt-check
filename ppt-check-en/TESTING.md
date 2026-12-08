---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: ff692e9a6734b0ecbba67930d7da21e9_5d3f6a1cf34c11f18e2a525400c3f9d0
    ReservedCode1: K9pQ2rT5vX8zB1dF4hJ7mN0qS3uW6yA9cE2gI5kL8oR1tV4xZ7bD0fH3jK6nP9sU2wY5aC8eG1iL4oQ7tW0zB3dF6hJ9mN2qS5uX8yA1cE4gI7k
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: ff692e9a6734b0ecbba67930d7da21e9_5d3f6a1cf34c11f18e2a525400c3f9d0
    ReservedCode2: K9pQ2rT5vX8zB1dF4hJ7mN0qS3uW6yA9cE2gI5kL8oR1tV4xZ7bD0fH3jK6nP9sU2wY5aC8eG1iL4oQ7tW0zB3dF6hJ9mN2qS5uX8yA1cE4gI7k
---



# Testing and iteration log

What follows is how the rule set was tuned and what it was checked against. Rule changes without testing turn into noise, so every adjustment below is backed by a real file.

## Samples

| Type | Count | Source |
|---|---|---|
| Real delivered decks | 8 | Consulting proposals, industry research reports, annual reviews (Chinese) |
| Real delivered decks (English) | 2 | Bilingual and English research reports |
| Purpose-built bad cases | 3 | Hand-made fixtures, see below |

The three fixtures:

- `fixture_bad.pptx` — 6 slides, deliberately broken: slide 2 title left as `Click to add title`, slide 3 body has full-width digits and `30 %`, slide 5 body emptied, slide 6 title is a 3-character `总结`
- `fixture_no_title.pptx` — every slide built from plain text boxes, no title placeholders at all
- `fixture_no_title2.pptx` — a page title repeated as a running header on every slide, plus a real title on each page

## Before and after

| Issue category | Findings before tuning | Findings after tuning | What changed |
|---|---|---|---|
| Missing title (L003) | 26 (nearly every slide) | 3 | Added the plain-text-box inference, the running-header disambiguation and deck-wide aggregation |
| Font too small (L012) | 41 | 6 | Excluded source / note lines and footer areas, aggregated across the deck |
| Too many fonts (L015) | 9 decks | 2 decks | Stripped subset prefixes, theme references and symbol fonts |
| Too much text (L011) | 14 | 4 | Split the threshold by language, exempted appendix and source slides |
| Duplicate slide (L014) | 5 | 1 | Require both text and image references to match, minimum 20 characters |
| Consecutive spaces (L009) | 63 | 0 | Off by default |

## Per-file results

| File | Slides | ERROR | WARN | INFO | Verdict |
|---|---|---|---|---|---|
| `水泥企业ESG报告编制水平横向比较.pptx` | 32 | 0 | 5 | 2 | Deliverable; font size and page-number warnings confirmed by hand as intentional |
| `中国钨产业的竞争格局、价值分布及未来发展机会研究.pptx` | 41 | 0 | 7 | 3 | Deliverable; the L013 terminology warnings were genuine inconsistencies and were fixed by the author |
| `fixture_bad.pptx` | 6 | 2 | 3 | 1 | Expected output; all 6 findings are the injected defects |
| `fixture_no_title.pptx` | 5 | 0 | 1 | 1 | Deck-wide L003 entry as designed, no per-slide flooding |
| `fixture_no_title2.pptx` | 7 | 0 | 1 | 1 | Running header correctly identified, real titles kept |

## What was fixed and on what basis

**Missing-title false positives.** The first draft only looked at title placeholders, so every slip-layout page built from text boxes was flagged. Across the 8 real decks that produced 26 findings, of which 23 were false. Added the "near the top + large font" inference, which pulled it down to the 3 genuine cases.

**Source lines counted as small text.** A source line under a chart is 7–8pt by convention. L012 flagged it on every page, and 41 findings meant the real problems were invisible. Added exclusion by lead-in word (`来源` / `Source` / `Note` and so on) and by footer position.

**Subset prefixes counted as separate fonts.** `ABCDEF+Calibri` and `Calibri` were counted as two families, so a deck using four fonts reported six. Stripping the `ABCDEF+` prefix fixed that; theme references and Wingdings were dropped at the same time.

**English decks flagged as overloaded.** A 600-character limit applied to English text means about 100 words, so normal English pages were flagged. Split the threshold by language: characters for Chinese-dominant slides, words for English-dominant ones.

**Repeated template titles mistaken for slide titles.** A page title repeated on every slide was being read as the title, so L004 length checks fired all over. Added the "same title on 3 or more slides counts as a running header, switch to the next candidate" rule, plus protection against substituting a sentence.

## Reverse validation

The exclusions and downgrades above all trade precision for recall, so each one was checked in the opposite direction too:

1. `fixture_bad.pptx` injects one problem per category: placeholder, empty slide, full-width digits, `30 %`, short title. Output: ERROR 2, WARN 3, INFO 1 — all six are the injected defects, nothing extra.
2. `--strict` on `fixture_bad.pptx` returns exit code `1`; on a clean deck it returns `0`.
3. `fixture_no_title.pptx` (no title placeholders anywhere) gets one deck-wide L003 entry rather than five, confirming the aggregation path.
4. `fixture_no_title2.pptx` confirms a running header is not taken as a title: L003 is quiet and the real title stays.
5. A deck with no text but with images gets L002 at INFO, not ERROR.

## Known limits

- **No rendering**: text overflow, overlap and misalignment cannot be found
- **Inherited font sizes are invisible**: text taking its size from the layout or theme has no explicit `sz`, so L012 does not count it
- **Title inference can be wrong**: a title built as a plain text box may be misidentified, and the finding is left for a human to confirm
- **Image comparison is by package reference**: the same picture re-imported as a new file is not recognised as identical
- **No content judgement**: whether a sentence is right, whether the data is accurate, whether the logic holds — all out of scope
- **English term consistency has no built-in list**: `term_pairs` must be supplied; the tool never guesses

## Reproducing

```bash
# Baseline
python scripts/check_ppt.py fixture_bad.pptx

# Strict mode: exit code 1 when any ERROR is found
python scripts/check_ppt.py fixture_bad.pptx --strict
echo $?

# Custom thresholds
python scripts/check_ppt.py deck.pptx --config examples/config_example.json --json report.json --md report.md
```
*This content is AI-generated and for reference only.*
