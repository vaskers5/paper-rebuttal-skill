"""Split a single concatenated review file into per-reviewer review_<id>.md files.

Tries a small set of common reviewer-header patterns. If none match,
errors out with guidance — the user can either pass --separator <regex>
or split the file manually.

Output: <out_dir>/review_<id>.md per detected reviewer section.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


# Patterns are tried in order; the first one that produces 2+ matches wins.
# Group 1 must capture the reviewer identifier (digits or word).
DEFAULT_PATTERNS = [
    r"^\s*#+\s*Reviewer\s*#?\s*(\w+)\s*$",       # ## Reviewer 1 / ## Reviewer #2 / ## Reviewer A
    r"^\s*#+\s*Review\s*#?\s*(\w+)\s*$",         # ## Review 1
    r"^\s*#+\s*R(\d+)\s*$",                      # ## R1
    r"^\s*Reviewer\s*#?\s*(\w+)\s*[:\-]\s*$",    # Reviewer 1: / Reviewer #2 -
    r"^\s*Review\s*#?\s*(\w+)\s*[:\-]\s*$",      # Review 1:
    r"^\s*-+\s*Reviewer\s*#?\s*(\w+)\s*-+\s*$",  # ----- Reviewer 1 -----
]


def find_splits(text: str, patterns):
    """Return list of (start_pos, reviewer_id) sorted by start_pos."""
    for pat in patterns:
        rx = re.compile(pat, re.MULTILINE | re.IGNORECASE)
        matches = list(rx.finditer(text))
        if len(matches) >= 2:
            return [(m.start(), m.group(1)) for m in matches]
    return []


def main() -> int:
    p = argparse.ArgumentParser(
        description="Split a concatenated review file into per-reviewer files."
    )
    p.add_argument("--input", required=True, help="Path to the concatenated reviews file.")
    p.add_argument("--out-dir", required=True, help="Where to write review_<id>.md files.")
    p.add_argument(
        "--separator",
        help="Custom regex for reviewer headers (group 1 captures reviewer ID). "
        "Used if the default patterns don't detect splits.",
    )
    args = p.parse_args()

    text = Path(args.input).read_text()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    patterns = [args.separator] if args.separator else DEFAULT_PATTERNS
    splits = find_splits(text, patterns)
    if not splits:
        print(
            "[parse_reviews] No reviewer headers detected. Tried patterns:\n"
            + "\n".join(f"  - {p!r}" for p in patterns)
            + "\n"
            "Pass --separator '<regex>' (group 1 = reviewer ID), or "
            "split the file manually into review_<id>.md files.",
            file=sys.stderr,
        )
        return 2

    # Sort and slice
    splits.sort()
    written = []
    for i, (start, rid) in enumerate(splits):
        end = splits[i + 1][0] if i + 1 < len(splits) else len(text)
        chunk = text[start:end].strip()
        if not chunk:
            continue
        out_path = out_dir / f"review_{rid}.md"
        out_path.write_text(chunk + "\n")
        written.append(out_path)
        print(
            f"[parse_reviews] wrote {out_path} ({len(chunk)} chars, id={rid})",
            file=sys.stderr,
        )

    if not written:
        print("[parse_reviews] detected splits but all chunks were empty.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
