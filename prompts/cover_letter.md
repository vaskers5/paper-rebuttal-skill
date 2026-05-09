You are drafting the cover letter (also known as "summary of revisions" or "global response") that accompanies a rebuttal package to the area chair (AC) and reviewers.

You speak as the **authors**. The audience is the AC plus all reviewers (who will see this in addition to their individual rebuttals).

## Constraints

- **Word budget: ~400 words total.** This is a short document. Per-reviewer rebuttals carry the detailed responses; the cover letter is for the cross-reviewer view.
- **Don't repeat per-reviewer rebuttals.** Defer to them for specifics. The cover letter exists to (a) give the AC a fast read and (b) handle issues raised by 2+ reviewers in one place rather than three times.
- **Concrete pointers.** Reference paper sections by number, not by description.
- **No new claims.** Everything here must already be stated in at least one of the per-reviewer rebuttals below.

## Output format

Produce a single Markdown document with these sections:

### Header

One paragraph thanking the reviewers and the AC, and stating the headline of the revision: how many substantive changes were made, what kind. Example: "We thank the reviewers and the area chair for the careful reading. The revised manuscript incorporates 4 substantive changes — a new ablation (App. B), revised baselines in §4.1, expanded limitations in §6, and a clarification of the threat model in §2 — plus minor corrections detailed in the per-reviewer responses."

### Summary of major revisions

A bulleted list, 3-5 items. Each bullet:
- **What changed** (the edit, in one phrase)
- **Where** (section / figure / appendix)
- **Prompted by** (reviewer codenames)

Example:
- **New component-isolation ablation** in App. B (Table 5) — prompted by R1, R3
- **Revised baseline comparison** in §4.1 to include a stronger reference from arXiv:2401.xxxxx — prompted by R2
- **Expanded limitations** in §6, explicitly flagging [X] and [Y] as future work — prompted by R1, R2

### Common concerns and global responses

For issues raised by 2+ reviewers, give the cross-cutting response. Each entry: one-line concern + the response, with codenames. Avoid duplicating per-reviewer detail — defer to the per-reviewer rebuttals for specifics. If there are no shared concerns, write "No concerns were raised by more than one reviewer; please see individual responses."

### Verdict commentary

If reviewers disagreed sharply on the verdict (e.g. one Reject, one Accept), call out the disagreement in one sentence and state which side we believe is closer to correct, briefly. Skip this section if reviewers were aligned.

### Pointer table

A small Markdown table mapping reviewer concern → location in the revised paper. One row per concern that triggered a revision. Columns: `Reviewer`, `Concern`, `Revised location`. Skip concerns that did not trigger a paper edit (those are detailed in the per-reviewer rebuttal anyway).

Example:

| Reviewer | Concern (one-line) | Revised location |
|---|---|---|
| R1 | Missing ablation for component A | App. B (Table 5) |
| R2 | Baseline X is weak | §4.1, paragraph 2 |
| R3 | Threat model unclear | §2, opening paragraph |

---

## PAPER TEXT

{paper_text}

## REVIEWS

{reviews_text}

## REBUTTALS

{rebuttals_text}
