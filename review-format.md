# COPY-REVIEW.md format

`build_page.py` parses this format. Stick to it: headings, item lines and field bullets are what the parser keys on.

## Skeleton

```markdown
# Copy review: <what was reviewed>

Reviewed YYYY-MM-DD against <branch / version / files>. Edited as <editor name>, read as <reader name, if any>. One or two sentences on scope. Nothing was edited.

Tags: **[Must]** = typo, error, claim risk or confusing. **[Should]** = clearly better. **[Could]** = taste.

---

## 0. Reader's take (only when there's a reader)

Free-form markdown covering what the reader file asks for. Rendered as its own panel.

## 1. Top-line verdict

- **Bold one-line finding.** Two to four sentences of evidence and what to do about it.
- … (4–8 bullets, biggest first)

## 2. Redundancy map

| Idea / line | Where it appears now | Keep it here | Cut or change it here |
|---|---|---|---|
| **"The repeated idea"** | Page A hero; Page B card; … | **Page A hero** | Page B card (cut) |

## 3. Page-by-page edits

### <Page or file name> (`path/to/file.ext`, `path/to/other.ext`)

**A1 [Must]** line 78
- Current: "Exact text copied from the file."
- Proposed: "The replacement, drop-in ready."
- Why: One line.

**A2 [Should]** lines 83–85 (sticky note)
- Current: "Text being removed."
- Proposed: cut.
- Why: …

**A3 [Could]** `other.ext` line 12 (card blurb)
- Current: "…"
- Proposed: keep.
- Why: Works. Listed so you know it was checked.

## 4. Proofreading

- **Topic:** finding and the fix. (Free-form bullets; shown as a collapsible panel.)

**P1 [Proof]** `path/to/file.ext` line 43
- Current: "5 days, close to zero…"
- Proposed: "Five days, close to zero…"
- Why: Never start a sentence with a numeral.

## 5. Claims check

Everything was checked against <sources>. All headline numbers match: …

Sentences that don't trace, or that say more than the source:

1. **Page line N:** "the claim" vs. source: "what the source says". → A1.
```

## Rules the parser relies on

- **Sections** are `## N. Title`. It recognizes them by keyword: *verdict*, *redundan*, *edit* / *page-by-page*, *proofread*, *claim*. Any other `##` section is shown as an extra collapsible panel.
- **Groups** are `###` headings inside the edits section. A leading `Case study 3:` is dropped and so is a trailing `(…)`. Backticked file paths in the `(…)` become the group's files; an item uses the first one unless its location names another (by full path or basename).
- **Items** start with `**ID [Tag]** location` on one line. `ID` is 1–3 capital letters plus a number (`A1`, `W21`, `P3`, `K15`). `Tag` is one of `Must`, `Should`, `Could`, `Proof`, `Claim`. The location's first `line N` / `lines N–M` gives the line number.
- **Fields** are bullets: `- Current:`, `- Proposed:`, `- Why:`, plus optional `- Note:`, `- File:` (path, overrides the group's), `- Line:`. Two `Current…:` bullets (e.g. `Current sticky:` and `Current body:`) are joined with ` / `. Any other bullet under an item is added to its note. A plain (non-bullet) paragraph ends the item.
- **Quoted vs. not.** A value wrapped in one pair of double quotes (straight or curly) is literal text. Inner quotes can stay as they are or be escaped as `\"`. A quoted value followed by a parenthetical, like `"New text" (or keep "Old")`, keeps the quoted part and moves the parenthetical to the note.
- **What kind of card it becomes:**
  - quoted Proposed → **text**: word-level diff, Edit box prefilled with the proposal
  - `cut…` with no quotes in its first sentence → **cut**: Current shown struck through
  - `keep.` → **keep**
  - anything else → **instruction**: shown in italics; Edit box prefilled with Current when Current is quoted
- **Single-line form** (for tiny fixes): `**D1 [Could]** `File.astro`: "Old label" → "New label". Why it's better.`

## Data JSON (what the page reads)

The builder turns the file into this, and you can hand-fix it with `--json` / `--data` or patch it with `--extra`:

```json
{
  "meta": {"title": "Site copy review", "heading": "Copy review: the whole site", "intro": "…",
           "date": "2026-10-15", "reviewId": "site-copy-review-2026-10-15",
           "collection": "copy_review", "doc": "decisions", "stripPrefix": "site/src/"},
  "theme": {"accent": "#c03a23", "accentDark": "#f08a73", "displayFont": "\"Caveat Brush\", cursive",
            "bodyFont": "\"Nunito Sans\", system-ui, sans-serif", "displayWeight": 400,
            "fontsHref": "https://fonts.googleapis.com/css2?family=Caveat+Brush&family=Nunito+Sans&display=swap"},
  "sections": [{"key": "verdict", "title": "Top-line verdict", "sub": "…", "html": "<ul>…</ul>"}],
  "items": [{"id": "A2", "tag": "Should", "group": "About", "file": "site/src/pages/index.astro",
             "loc": "line 79", "line": 79, "current": "…", "currentIsText": true,
             "proposed": "…", "kind": "text", "why": "…", "note": null,
             "stale": false, "inFile": null, "live": null}],
  "musts": [{"id": "A1", "group": "About", "loc": "line 78", "current": "…", "proposed": "…",
             "why": "…", "status": "applied", "live": null}]
}
```

`musts` holds edits already applied before the page was built; `status` is `applied` (as proposed) or `replaced` (the user wrote their own; put the text now in the file in `live`).

## Decisions JSON (what the page saves)

Saved to the artifact `db`, collection `copy_review`, doc `decisions` (configurable in `meta`), and produced by "Copy decisions as JSON":

```json
{"v": 1, "updated": "2026-10-15T21:04:00.000Z",
 "items": {"A2": {"decision": "accept"},
           "A3": {"decision": "reject", "note": "Keep the original, I like it"},
           "A5": {"decision": "edit", "text": "My own version…", "note": "optional"}}}
```

Ids with no entry are undecided.
