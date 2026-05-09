# paper-rebuttal-skill

A [Claude Code](https://claude.com/claude-code) skill that drafts a peer-review rebuttal: one point-by-point response per reviewer, plus a cover letter to the area chair and a deduplicated revision changelog.

Companion to [`ai-peer-review-skill`](https://github.com/AlexWortega/ai-peer-review-skill) — same `review_<id>.md` artifact convention, opposite workflow direction.

## What it does

Given the manuscript under review and the reviews you received, the skill:

1. Extracts the paper text (PDF / DOCX / `.txt` / `.md`).
2. Discovers the reviews — either a directory of `review_<id>.md` files (matching `paper-review`'s output) or a single concatenated file (split via `parse_reviews.py`).
3. **Spawns one rebuttal subagent per reviewer in parallel** (real OS-level parallelism via `claude -p` subprocesses, not the Agent tool — the host serializes Agent calls). Each subagent reads only that reviewer's review plus the paper, and produces a point-by-point response classified as `Accept` / `Clarify` / `Disagree` / `Defer`, with `[REVISION: ...]`, `[NEW EXPERIMENT REQUIRED: ...]`, or `[NO PAPER CHANGE]` action tags.
4. **Synthesizes a cover letter** for the area chair in the main thread, listing major revisions, common concerns, and a pointer table reviewer-concern → revised-location.
5. **Extracts a revision changelog** by parsing `[REVISION: ...]` tags across all rebuttals, deduplicated and grouped by section.
6. Bundles everything into `results.json`.

Output layout:

```
rebuttals/<paper-stem>/
├── rebuttal_R1.md
├── rebuttal_R2.md
├── rebuttal_R3.md
├── cover_letter.md
├── revision_changelog.md
└── results.json
```

## Why this exists

Drafting a rebuttal under a 7-day window is mostly mechanical: classify each concern, write the response, commit to a paper edit (or not), keep within the venue's word limit. A skill compresses that into one parallel pass and surfaces the per-reviewer state at a glance, freeing your attention for the 2-3 hard concerns where you genuinely need to think.

The skill enforces the disciplines that humans most often skip under deadline pressure:
- No fabricated citations or experimental claims.
- Every `[REVISION: ...]` tag is a concrete commitment with a section pointer.
- Word budget enforced per reviewer (NeurIPS-style ~600 words).
- Tone calibrated (default `balanced`; `conciliatory` and `firm` available).

## Install

```bash
git clone https://github.com/vaskers5/paper-rebuttal-skill.git
ln -s "$(pwd)/paper-rebuttal-skill" ~/.claude/skills/paper-rebuttal
# or symlink into <your-paper-project>/.claude/skills/paper-rebuttal for project-local install
```

Restart your Claude Code session afterwards so the skill is picked up.

## Use

In Claude Code:

> Draft a rebuttal for `~/papers/lua/manuscript.pdf` using the reviews in `~/papers/lua/reviews/`. Venue is NeurIPS.

or

> /paper-rebuttal ~/papers/lua/manuscript.pdf reviews:~/papers/lua/reviews/

Optional knobs (just say them in plain language):

- `venue` — `NeurIPS`, `ICLR`, `ICML`, `ACL`, `CVPR`, etc.
- `tone` — `balanced` (default), `conciliatory`, or `firm`.
- `length_per_reviewer` — word budget per rebuttal (default ~600).
- `output_dir` — defaults to `./rebuttals/<paper-stem>/`.
- `skip_cover_letter` — only per-reviewer rebuttals.
- `overwrite` — regenerate existing `rebuttal_*.md` files.

## Layout

```
.
├── SKILL.md                              # frontmatter + workflow Claude follows
├── prompts/
│   ├── per_reviewer_rebuttal.md          # per-reviewer rebuttal template
│   └── cover_letter.md                   # AC cover-letter / global-response template
├── scripts/
│   ├── spawn_rebuttals.py                # parallel claude -p launcher (one subprocess / reviewer)
│   ├── parse_reviews.py                  # split a concatenated reviews file into review_<id>.md
│   └── arxiv_search.py                   # arXiv lookup helper for grounded counter-citations
└── README.md
```

## Companion to paper-review

The two skills share the `review_<id>.md` convention:

- `paper-review` (synthesis): `paper.pdf` → `papers/<stem>/review_alfa.md` (synthetic reviews of *your* draft)
- `paper-rebuttal` (response): `paper.pdf + review_*.md` → `rebuttals/<stem>/rebuttal_*.md` (responses to real reviews you received)

You can pipe one into the other (e.g., dry-run a rebuttal against synthetic reviewers before submission), but the typical use is real reviews from a venue.

## Credits

- Skill scaffolding and parallel-subprocess pattern adapted from [AlexWortega/ai-peer-review-skill](https://github.com/AlexWortega/ai-peer-review-skill).

## License

MIT.
