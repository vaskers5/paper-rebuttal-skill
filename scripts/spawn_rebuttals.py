"""Spawn one rebuttal subprocess per reviewer via claude -p in parallel.

Mirrors the design of paper-review's spawn_reviewers.py but inverts the
workflow: instead of N anonymized reviewers writing reviews of one paper,
we have one rebuttal-author subprocess per real reviewer, each drafting
a point-by-point response to that reviewer's review.

Each subprocess writes to <output_dir>/rebuttal_<reviewer_id>.md. The
reviewer ID is taken from the input filename suffix
(review_R1.md -> R1, review_alfa.md -> alfa).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path


def build_prompt(
    template: Path,
    *,
    reviewer_id: str,
    review_text: str,
    paper_text: str,
    skill_dir: str,
    venue: str,
    tone: str,
    length_budget: int,
) -> str:
    text = template.read_text()
    return (
        text.replace("{reviewer_id}", reviewer_id)
        .replace("{review_text}", review_text)
        .replace("{paper_text}", paper_text)
        .replace("{skill_dir}", skill_dir)
        .replace("{venue}", venue)
        .replace("{tone}", tone)
        .replace("{length_budget}", str(length_budget))
    )


def main() -> int:
    p = argparse.ArgumentParser(
        description="Spawn parallel rebuttal subagents via claude -p."
    )
    p.add_argument("--paper-text-file", required=True)
    p.add_argument(
        "--reviews-dir",
        required=True,
        help="Directory containing review_<id>.md files (one per reviewer).",
    )
    p.add_argument("--output-dir", required=True)
    p.add_argument("--skill-dir", required=True)
    p.add_argument("--venue", default="generic")
    p.add_argument("--tone", default="balanced")
    p.add_argument("--length-budget", type=int, default=600)
    p.add_argument("--model", default="sonnet")
    p.add_argument("--overwrite", action="store_true")
    args = p.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    skill_dir = str(Path(args.skill_dir).resolve())
    paper_text = Path(args.paper_text_file).read_text()
    reviews_dir = Path(args.reviews_dir)
    template = Path(skill_dir) / "prompts" / "per_reviewer_rebuttal.md"

    review_files = sorted(reviews_dir.glob("review_*.md"))
    if not review_files:
        print(
            f"[spawn_rebuttals] no review_*.md files found in {reviews_dir}",
            file=sys.stderr,
        )
        return 2

    procs: list[tuple[str, subprocess.Popen | None, object, Path | None]] = []
    start = time.time()
    spawn_count = 0
    for review_path in review_files:
        # review_R1.md -> R1, review_alfa.md -> alfa
        reviewer_id = review_path.stem[len("review_"):]
        out_path = output_dir / f"rebuttal_{reviewer_id}.md"
        if out_path.exists() and not args.overwrite:
            print(
                f"[spawn_rebuttals] skip {reviewer_id} (exists, --overwrite not set)",
                file=sys.stderr,
                flush=True,
            )
            procs.append((reviewer_id, None, None, None))
            continue

        # Stagger spawns by 5 s so concurrent rebuttals don't all hit
        # arXiv simultaneously and trigger 429 cascades. Lighter stagger
        # than paper-review (10 s) because rebuttal arXiv use is
        # opportunistic, not mandatory.
        if spawn_count > 0:
            time.sleep(5)
        spawn_count += 1

        review_text = review_path.read_text()
        prompt = build_prompt(
            template,
            reviewer_id=reviewer_id,
            review_text=review_text,
            paper_text=paper_text,
            skill_dir=skill_dir,
            venue=args.venue,
            tone=args.tone,
            length_budget=args.length_budget,
        )
        out_fh = open(out_path, "w")
        proc = subprocess.Popen(
            [
                "claude",
                "--dangerously-skip-permissions",
                "--model", args.model,
                "-p",
            ],
            stdin=subprocess.PIPE,
            stdout=out_fh,
            stderr=subprocess.PIPE,
            text=True,
        )
        proc.stdin.write(prompt)
        proc.stdin.close()
        elapsed = time.time() - start
        print(
            f"[spawn_rebuttals] {reviewer_id} started (pid={proc.pid}, t+{elapsed:.1f}s)",
            file=sys.stderr,
            flush=True,
        )
        procs.append((reviewer_id, proc, out_fh, out_path))

    rc_total = 0
    for reviewer_id, proc, out_fh, out_path in procs:
        if proc is None:
            continue
        rc = proc.wait()
        if out_fh is not None:
            out_fh.close()
        elapsed = time.time() - start
        if rc != 0:
            err = proc.stderr.read() if proc.stderr else ""
            print(
                f"[spawn_rebuttals] {reviewer_id} FAIL rc={rc} (t+{elapsed:.1f}s): {err[:500]}",
                file=sys.stderr,
                flush=True,
            )
            rc_total = max(rc_total, rc)
            continue

        # Content validation — claude -p can exit 0 with empty / truncated
        # output (rate-limit cascade, max-turns cutoff). Treat that as a
        # content failure so the host doesn't silently accept a broken
        # rebuttal.
        content = out_path.read_text() if out_path is not None else ""
        size = len(content)
        # Structural checks: at least one numbered concern block + at least one
        # Classification line. These are produced by the prompt template, so a
        # rebuttal that doesn't contain them is malformed regardless of length.
        has_concern_block = "### Concern" in content
        has_classification = "**Classification:**" in content
        if size < 400 or not has_concern_block or not has_classification:
            print(
                f"[spawn_rebuttals] {reviewer_id} FAIL_CONTENT "
                f"(t+{elapsed:.1f}s, size={size}, has_concern={has_concern_block}, "
                f"has_classification={has_classification})",
                file=sys.stderr,
                flush=True,
            )
            rc_total = max(rc_total, 1)
            continue
        print(
            f"[spawn_rebuttals] {reviewer_id} OK (t+{elapsed:.1f}s, size={size})",
            file=sys.stderr,
            flush=True,
        )

    return rc_total


if __name__ == "__main__":
    sys.exit(main())
