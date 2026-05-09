---
name: paper-rebuttal
description: Use when the user asks for help responding to peer reviewers, drafting a rebuttal, addressing review comments, or writing an author response to peer reviews of an academic paper. Spawns one parallel subagent per reviewer to produce a point-by-point rebuttal, then synthesizes a cover letter to the area chair and a revision changelog. Triggers on phrases like "draft a rebuttal", "respond to reviewers", "author response", "what do we say to reviewer 2", "rebuttal for these reviews".
---

# Paper Rebuttal

Multi-reviewer rebuttal drafting for an academic paper under peer review. Companion to `paper-review`: where `paper-review` *generates* reviews of a manuscript, this skill *responds* to reviews you actually received and produces a venue-ready author response.

For each reviewer, a parallel Claude subagent drafts a point-by-point rebuttal. The main thread then synthesizes a cover letter for the area chair and extracts a revision changelog from all `[REVISION: ...]` commitments across rebuttals.

## Inputs

| Argument | Required | Default | Notes |
|---|---|---|---|
| `paper` | yes | — | Path to a PDF, DOCX, or `.txt`/`.md` of the manuscript currently under review. |
| `reviews` | yes | — | Either (a) a directory containing `review_<id>.md` files (one per reviewer; format produced by `paper-review`), or (b) a single concatenated file (will be split via `parse_reviews.py`). |
| `output_dir` | no | `./rebuttals/<paper-stem>/` | Where rebuttal artifacts are written. |
| `venue` | no | `generic` | e.g. `NeurIPS`, `ICLR`, `ICML`, `ACL`, `CVPR`. Affects expected length budget and conventions. |
| `length_per_reviewer` | no | venue-aware (default 600 words) | Word budget per reviewer rebuttal. NeurIPS-style ~600, ACL-style ~500. Going *under* is fine; going over wastes the AC's patience. |
| `tone` | no | `balanced` | One of `balanced` / `conciliatory` / `firm`. Default is balanced — confident, evidence-based, polite, no groveling, no combative. Use `firm` only when reviewers are factually wrong. |
| `skip_cover_letter` | no | `false` | If `true`, only per-reviewer rebuttals — no AC cover letter. |
| `overwrite` | no | `false` | If `false`, reuse any `rebuttal_<id>.md` already present and only run missing reviewers. |

If the user invokes the skill ambiguously, ask only for `paper` and `reviews` — infer the rest.

## Workflow

### 1. Extract paper text

- PDF → `pypdf` (`python -c "from pypdf import PdfReader; ..."`) or `pdftotext` if available.
- DOCX → `python-docx` or `pandoc`.
- `.txt`/`.md` → read directly.

If extraction yields fewer than ~1000 characters or the text is mostly garbled, tell the user and stop — OCR is out of scope.

### 2. Discover reviews

- If `reviews` is a directory: glob `review_*.md`. The reviewer ID is the filename suffix (`review_R1.md` → `R1`, `review_alfa.md` → `alfa`).
- If `reviews` is a single file: run

```bash
python3 {skill_dir}/scripts/parse_reviews.py \
  --input <reviews_file> \
  --out-dir /tmp/parsed_reviews
```

The script detects common reviewer headers (`## Reviewer 1`, `Reviewer #2:`, `R1:`, etc.). If it errors out with "no reviewer headers detected", ask the user to either pass `--separator '<regex>'` or pre-split the file manually into `review_<id>.md`.

### 3. Sanity check

Confirm each `review_<id>.md` actually contains review-shaped content (concerns, verdict, or substantive critique). If a file is empty or obviously not a review, drop it and warn the user.

### 4. Spawn rebuttal subagents in parallel via `spawn_rebuttals.py`

**Do NOT use the Agent tool to spawn rebuttals.** In headless `claude -p` mode the host serializes tool_use blocks, which collapses Agent-based parallelism into sequential runs. Use the script's `claude -p` subprocess approach instead — same pattern as `paper-review`'s `spawn_reviewers.py`.

Issue exactly **one Bash call**:

```bash
python3 {skill_dir}/scripts/spawn_rebuttals.py \
  --paper-text-file /tmp/paper_text.txt \
  --reviews-dir <reviews_dir> \
  --output-dir <output_dir> \
  --skill-dir {skill_dir} \
  --venue "<venue>" \
  --tone "<tone>" \
  --length-budget <N> \
  --model sonnet \
  $([ <overwrite> = true ] && echo --overwrite)
```

What this does:
- Forks one `claude -p --model sonnet` subprocess per `review_*.md` file. True OS-level parallelism — wall-clock = `max(rebuttal_time)`.
- Each child reads its prompt from stdin (paper_text + that reviewer's review + per-reviewer rebuttal template) and writes the response to `<output_dir>/rebuttal_<id>.md`.
- Spawns are staggered by 5 s to keep arXiv lookup polite under concurrent access.
- Skips reviewers whose `rebuttal_<id>.md` already exists, unless `--overwrite` is passed.

Progress lines on stderr:
- `[spawn_rebuttals] R1 started (pid=…, t+0.0s)` — spawn event.
- `[spawn_rebuttals] R1 OK (t+45.2s, size=4200)` — completed cleanly.
- `[spawn_rebuttals] R1 FAIL_CONTENT (t+45.2s, size=87)` — claude -p exited 0 but produced an empty/unstructured rebuttal. Treat as failed; surface to the user.
- `[spawn_rebuttals] R1 FAIL rc=N` — subprocess errored.

Sonnet is the design point. Don't downgrade or upgrade without explicit user request.

### 5. Synthesize the cover letter

Do this **in the main thread** (no subagent). Skip if `skip_cover_letter=true`.

- Read each `rebuttal_<id>.md` and each `review_<id>.md` back from disk.
- Build the prompt from `prompts/cover_letter.md` with `{reviews_text}` and `{rebuttals_text}` filled in (concatenate `Review/Rebuttal from <id>:\n\n<text>\n\n` blocks).
- Generate the cover letter yourself, then `Write` it to `<output_dir>/cover_letter.md`. Do NOT spawn a subagent for this — synthesis needs full context to weigh cross-reviewer consistency.

### 6. Extract the revision changelog

Parse `[REVISION: <where>]` tags out of every `rebuttal_<id>.md` (a small Python snippet or regex). Group by section/figure, dedupe near-identical entries, and save as `<output_dir>/revision_changelog.md` with this shape:

```markdown
# Revision changelog

## Section 3.2 (Methodology)
- Clarified the fan-out branching factor; prompted by R1 (concern 2) and R3 (concern 1).

## Figure 4
- Added error bars (n=5 seeds); prompted by R2 (concern 4).

## New Appendix B (ablation table)
- Adds the missing component-isolation ablation; prompted by R1 (concern 3).
```

If a rebuttal contains `[NEW EXPERIMENT REQUIRED: ...]` tags, list them under a separate `## Experiments to run before camera-ready` section so the authors see them at a glance.

### 7. Surface per-reviewer status to the user

In the final assistant message, include a compact status table — one line per reviewer — pulled from each `rebuttal_<id>.md`. Show: reviewer ID, original verdict, and a one-line summary of how the rebuttal addresses the headline concern. Example:

```
R1 — Major revision  → addressed via new ablation (App. B) and clarification of §3.2
R2 — Reject          → pushed back on baseline claim with arXiv:2401.xxxxx; offered §4.1 reframing
R3 — Borderline      → conceded scope; deferred to future work, no paper change
---
3 rebuttals, 4 paper revisions committed, 1 new experiment required
```

The user must see the per-reviewer state at a glance without opening files.

### 8. Save the bundle

Write `<output_dir>/results.json`:

```json
{
  "paper": "<paper-stem>",
  "venue": "<venue>",
  "rebuttals": { "R1": "…", "R2": "…", "R3": "…" },
  "cover_letter": "…",
  "revisions": [
    { "where": "Section 3.2", "summary": "...", "prompted_by": ["R1", "R3"] }
  ],
  "new_experiments_required": [
    { "description": "...", "prompted_by": ["R2"] }
  ]
}
```

## Outputs

```
<output_dir>/
  rebuttal_R1.md
  rebuttal_R2.md
  rebuttal_R3.md
  cover_letter.md
  revision_changelog.md
  results.json
```

## Rules

- **Use `spawn_rebuttals.py`, not the Agent tool.** Headless Claude Code serializes Agent calls; `claude -p` subprocesses do not.
- **Sonnet for rebuttal subagents is the default** (`spawn_rebuttals.py` defaults to `--model sonnet`). Don't override unless the user explicitly asks.
- **No fabrication.** Every number, citation, and experimental claim in the rebuttal must trace to the paper text or be explicitly tagged `[NEW EXPERIMENT REQUIRED]`. Do not promise revisions you cannot deliver.
- **Stay within the word budget.** A rebuttal that exceeds the venue limit will be cut by the AC anyway; better to fit. The per-reviewer template enforces this.
- **Tone discipline.** Default is balanced — confident and polite, evidence-grounded. Don't grovel ("we deeply apologize for the oversight..."). Don't lecture the reviewer. If a reviewer is factually wrong, push back with a paper quote and the relevant section pointer; don't just concede.
- **Reuse existing rebuttals** when `overwrite=false` and `rebuttal_<id>.md` already exists. Only run the missing reviewers + cover letter.
- **No revisionism.** If the paper genuinely has a flaw the reviewer caught, acknowledge it concretely (`[REVISION: ...]`) rather than handwaving. Reviewers can usually tell.
- **One reviewer's rebuttal does not see another's.** Subagents are isolated by design (separate stdin per subprocess). The cover letter is the *only* place where cross-reviewer synthesis happens.

## arXiv lookup (`scripts/arxiv_search.py`)

Each rebuttal subagent has access to `python3 {skill_dir}/scripts/arxiv_search.py "<query>"` via Bash. Useful for backing up `Disagree` responses with prior art (e.g., "the reviewer claims our baseline is weak; arXiv:2401.xxxxx shows the same baseline is standard"). The script is identical to the one in `paper-review` — same 5 s delay + 4 retries, same `[arxiv_id]` output shape.

Rules enforced in the rebuttal prompt:
- **Max 3 calls per rebuttal.** No mandatory minimum (unlike review generation — for rebuttals, lookup is only needed when defending a position).
- **Cite by arXiv ID only.** Never cite a paper not seen in search output.
- **Silent fallback on error** (`Error: arxiv package not installed`, `HTTP 429`).

Dependency: `pip install arxiv`. Without it, rebuttals degrade gracefully (no external citation backing, otherwise normal).

## Tone presets

The `tone` argument maps to a sentence inserted into each rebuttal prompt:

- `balanced` (default): "Be confident, polite, and evidence-grounded. Concede where the reviewer is right, push back where they are wrong, with paper quotes or arXiv IDs as evidence."
- `conciliatory`: "Lean toward concession. When in doubt, accept the reviewer's framing and propose a clarifying revision rather than push back."
- `firm`: "Push back hard where the reviewer misreads the paper. Cite the exact passage they missed. Use this only when the reviewer is factually wrong, not when they raise a legitimate concern you'd rather avoid."

Default to `balanced` unless the user signals otherwise.

## Installation

This directory is the skill. To make it discoverable by Claude Code:

```bash
# project-level (recommended for the project whose paper you are rebuttaling)
ln -s "$(pwd)" <your-project>/.claude/skills/paper-rebuttal

# or user-level (available in every project)
ln -s "$(pwd)" ~/.claude/skills/paper-rebuttal
```

Restart the Claude Code session afterwards so the skill is picked up.

## Companion to paper-review

The two skills share the same artifact convention (`review_<id>.md`):

```
paper.pdf
   │
   ├──► [ paper-review ] ──► papers/<stem>/review_alfa.md  (synthetic reviews of your draft)
   │                          papers/<stem>/review_bravo.md
   │                          papers/<stem>/meta_review.md
   │
   └──► [ paper-rebuttal ] ──► rebuttals/<stem>/rebuttal_R1.md  (responses to real reviews you received)
                               rebuttals/<stem>/rebuttal_R2.md
                               rebuttals/<stem>/cover_letter.md
                               rebuttals/<stem>/revision_changelog.md
```

You can pipe `paper-review`'s output into `paper-rebuttal` (e.g., to dry-run a rebuttal against synthetic reviewers before submission), but the typical use is real reviews from a venue.
