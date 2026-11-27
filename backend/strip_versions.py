#!/usr/bin/env python3
"""Strip version pins from a requirements file.

Usage:
    python strip_versions.py                      # rewrites requirements.txt (makes a .bak)
    python strip_versions.py path/to/reqs.txt     # operate on a different file
    python strip_versions.py reqs.txt -o out.txt  # write result somewhere else

To regenerate the source list from the current environment first:
    pip freeze > requirements.txt
"""
import argparse
import re
import sys
from pathlib import Path

# Matches a package name (optionally with [extras]) followed by a version spec.
# Captures the "name[extras]" part and the trailing "; marker" part, drops the rest.
SPEC = re.compile(
    r"^\s*"
    r"(?P<name>[A-Za-z0-9._-]+(?:\[[^\]]+\])?)"   # foo  or  foo[extra1,extra2]
    r"\s*(?:[<>=!~]=?|===)\s*[^;#]*"               # the version specifier(s)
    r"(?P<marker>;.*)?$"                            # optional environment marker
)


def strip_line(line: str) -> str:
    raw = line.rstrip("\n")
    stripped = raw.strip()

    # Leave blanks, comments, options (-e, -r, --hash, ...) and VCS/URLs untouched.
    if (
        not stripped
        or stripped.startswith("#")
        or stripped.startswith("-")
        or "://" in stripped
    ):
        return raw

    m = SPEC.match(raw)
    if not m:
        return raw  # no version spec present; keep as-is

    name = m.group("name")
    marker = (m.group("marker") or "").strip()
    return f"{name} {marker}".strip()


def main() -> int:
    ap = argparse.ArgumentParser(description="Remove version pins from a requirements file.")
    ap.add_argument("path", nargs="?", default="requirements.txt", help="requirements file")
    ap.add_argument("-o", "--output", help="write here instead of editing in place")
    ap.add_argument("--no-backup", action="store_true", help="skip the .bak file on in-place edits")
    args = ap.parse_args()

    src = Path(args.path)
    if not src.exists():
        print(f"error: {src} not found", file=sys.stderr)
        return 1

    lines = src.read_text().splitlines()
    out_lines = [strip_line(ln) for ln in lines]
    result = "\n".join(out_lines) + "\n"

    if args.output:
        Path(args.output).write_text(result)
        print(f"wrote {args.output}")
    else:
        if not args.no_backup:
            backup = src.with_suffix(src.suffix + ".bak")
            backup.write_text(src.read_text())
            print(f"backup -> {backup}")
        src.write_text(result)
        print(f"stripped versions in {src}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
