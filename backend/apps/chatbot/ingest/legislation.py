"""Parse official Kenya Law PDFs into source-aware legal provisions.

The Kenya Law PDFs used here are generated from Akoma Ntoso and carry stable
headings.  Acts and codes are split at section level; the Civil Procedure Rules
are split at ``Order -> rule`` level.  Parts, chapters and Orders are retained
as hierarchy metadata rather than flattened into the provision text.
"""

from __future__ import annotations

import re
from pathlib import Path

from .source_catalog import SourceSpec, identify_source


_DOT_LEADER = re.compile(r"\.{3,}")
_SECTION = re.compile(r"^\s*(\d+[A-Z]{0,2})\.\s+(.+?)\s*$", re.IGNORECASE)
_RULE = re.compile(
    r"^\s*(\d+[A-Z]{0,2})\.\s+(.+?)\s+"
    r"\[Order\s+([A-Z0-9]+),\s*rule\s+([A-Z0-9]+)\]\s*$",
    re.IGNORECASE,
)
_ORDER = re.compile(r"^\s*ORDER\s+([A-Z0-9]+)\s*[-–—]\s*(.+?)\s*$", re.IGNORECASE)
_PART = re.compile(r"^\s*Part\s+([A-Z0-9]+)\s*[-–—]\s*(.+?)\s*$", re.IGNORECASE)
_CHAPTER = re.compile(r"^\s*Chapter\s+([A-Z0-9]+)(?:\s*[-–—]\s*(.+?))?\s*$", re.IGNORECASE)
_PAGE_NUMBER = re.compile(r"^\s*\d+\s*$")
_RUNNING_HEADER = re.compile(r"^.+?\(Cap\.\s*\d+[A-Z]?\)\s+Kenya\s*$", re.IGNORECASE)
_SCHEDULE = re.compile(
    r"^\s*(FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH)?\s*"
    r"SCHEDULE(?:\s+\[.*\])?\s*$",
    re.IGNORECASE,
)
_APPENDIX = re.compile(r"^\s*APPENDIX\s+([A-Z0-9]+)\s*$", re.IGNORECASE)


def extract_pdf_pages(pdf_path: str | Path) -> list[str]:
    from pypdf import PdfReader

    return [page.extract_text() or "" for page in PdfReader(str(pdf_path)).pages]


def _clean(value: str) -> str:
    return (
        (value or "")
        .replace("\ufb01", "fi")
        .replace("\ufb02", "fl")
        .replace("\u00a0", " ")
        .strip()
    )


def _lines(pages: list[str]) -> list[str]:
    output: list[str] = []
    for page in pages:
        for raw in page.splitlines():
            line = _clean(raw)
            if not line or _PAGE_NUMBER.fullmatch(line) or _RUNNING_HEADER.match(line):
                continue
            output.append(line)
    return output


def _join_wrapped_rule_headings(lines: list[str]) -> list[str]:
    """Join the occasional two-line rule title ending in ``[Order x, rule y]``."""
    joined: list[str] = []
    for line in lines:
        if re.search(r"\[Order\s+\w+,\s*rule\s+\w+\]\s*$", line, re.I) and joined:
            candidate = f"{joined[-1]} {line}"
            if _RULE.match(candidate) and not _RULE.match(line):
                joined[-1] = candidate
                continue
        joined.append(line)
    return joined


def parse_legislation_text(raw_pages: list[str], spec: SourceSpec) -> list[dict]:
    lines = _join_wrapped_rule_headings(_lines(raw_pages))
    return _parse_rules(lines) if spec.parser == "order_rules" else _parse_sections(lines)


def _parse_sections(lines: list[str]) -> list[dict]:
    provisions: list[dict] = []
    current: dict | None = None
    body: list[str] = []
    current_part = ""
    current_chapter = ""
    started = False
    seen: set[str] = set()

    def flush() -> None:
        nonlocal body
        if current is not None:
            current["text"] = "\n".join(body).strip()
            provisions.append(current)
        body = []

    in_schedules = False
    for line in lines:
        if _DOT_LEADER.search(line):
            continue
        schedule = _SCHEDULE.match(line)
        # Title-case "Schedule" occurs inside statutory forms; only an
        # all-caps unnamed SCHEDULE is a structural heading.
        if schedule and started and (schedule.group(1) or line == "SCHEDULE"):
            flush()
            in_schedules = True
            label = (schedule.group(1) or "Schedule").title()
            path = f"schedule:{label.casefold()}"
            current = {
                "provision_type": "schedule",
                "number": label,
                "heading": line,
                "path": path,
                "parent_path": "",
                "part": "",
                "chapter": "",
                "ordinal": len(provisions) + 1,
            }
            body = []
            continue
        if in_schedules:
            if current is not None:
                body.append(line)
            continue
        part = _PART.match(line)
        chapter = _CHAPTER.match(line)
        if part:
            current_part = f"Part {part.group(1)} — {part.group(2)}"
            continue
        if chapter:
            suffix = f" — {chapter.group(2)}" if chapter.group(2) else ""
            current_chapter = f"Chapter {chapter.group(1)}{suffix}"
            continue

        match = _SECTION.match(line)
        if match:
            number, heading = match.group(1).upper(), match.group(2).strip()
            # The first non-TOC section 1 marks the body.  Later repeated
            # numbers belong to schedules/forms and cannot overwrite sections.
            if not started and number != "1":
                continue
            if number not in seen:
                flush()
                started = True
                seen.add(number)
                current = {
                    "provision_type": "section",
                    "number": number,
                    "heading": heading,
                    "path": f"section:{number.casefold()}",
                    "parent_path": "",
                    "part": current_part,
                    "chapter": current_chapter,
                    "ordinal": len(provisions) + 1,
                }
                continue
        if started and current is not None:
            body.append(line)
    flush()
    return provisions


def _parse_rules(lines: list[str]) -> list[dict]:
    provisions: list[dict] = []
    current: dict | None = None
    body: list[str] = []
    current_order = ""
    order_heading = ""
    started = False
    seen: set[str] = set()

    def flush() -> None:
        nonlocal body
        if current is not None:
            current["text"] = "\n".join(body).strip()
            provisions.append(current)
        body = []

    # Wrapped table-of-contents entries can lose their dot leaders.  Start at
    # the real, non-TOC Order 1 heading so they can never become fake rules.
    start_at = 0
    for i, line in enumerate(lines):
        order = _ORDER.match(line)
        if order and order.group(1) == "1" and not _DOT_LEADER.search(line):
            start_at = i
            break

    in_appendices = False
    for line in lines[start_at:]:
        if _DOT_LEADER.search(line):
            continue
        appendix = _APPENDIX.match(line)
        if appendix:
            flush()
            in_appendices = True
            label = appendix.group(1).upper()
            current = {
                "provision_type": "schedule",
                "number": f"Appendix {label}",
                "heading": f"Appendix {label}",
                "path": f"appendix:{label.casefold()}",
                "parent_path": "",
                "part": "",
                "chapter": "",
                "ordinal": len(provisions) + 1,
            }
            body = []
            started = True
            continue
        if in_appendices:
            if current is not None:
                body.append(line)
            continue
        order = _ORDER.match(line)
        if order:
            current_order = order.group(1).upper()
            order_heading = order.group(2).strip()
            continue
        rule = _RULE.match(line)
        if rule:
            shown_number, heading, order_no, rule_no = rule.groups()
            order_no, rule_no = order_no.upper(), rule_no.upper()
            path = f"order:{order_no.casefold()}/rule:{rule_no.casefold()}"
            if path not in seen:
                flush()
                started = True
                seen.add(path)
                current_order = order_no
                current = {
                    "provision_type": "rule",
                    "number": rule_no,
                    "heading": heading.strip(),
                    "path": path,
                    "parent_path": f"order:{order_no.casefold()}",
                    "part": f"Order {order_no} — {order_heading}" if order_heading else f"Order {order_no}",
                    "chapter": "",
                    "ordinal": len(provisions) + 1,
                }
                continue
        if started and current is not None:
            body.append(line)
    flush()
    return provisions


def parse_legislation(
    pdf_path: str | Path, spec: SourceSpec | None = None, *, pages: list[str] | None = None
) -> tuple[SourceSpec, list[dict]]:
    if pages is None:
        pages = extract_pdf_pages(pdf_path)
    if spec is None:
        spec = identify_source(pdf_path, "\n".join(pages[:3]))
    if spec is None or spec.source_family != "legislation":
        raise ValueError(
            f"{Path(pdf_path).name} is not registered as a legislation source. "
            "Add authoritative metadata to source_catalog.py before ingestion."
        )
    provisions = parse_legislation_text(pages, spec)
    validate_legislation_shape(spec, provisions)
    return spec, provisions


def validate_legislation_shape(spec: SourceSpec, provisions: list[dict]) -> None:
    if len(provisions) < spec.expected_min_provisions:
        raise ValueError(
            f"{spec.title} produced only {len(provisions)} provisions; expected at "
            f"least {spec.expected_min_provisions}. The PDF layout/version may have changed."
        )
    paths = [p["path"] for p in provisions]
    if len(paths) != len(set(paths)):
        raise ValueError(f"{spec.title} contains duplicate provision paths.")
    for provision in provisions:
        if (provision.get("text") or "").strip():
            continue
        heading = provision.get("heading") or ""
        if re.search(r"\b(?:repealed|deleted|renumbered)\b", heading, re.I):
            continue
        raise ValueError(
            f"{spec.title} contains an empty active provision at {provision['path']}."
        )


def instrument_defaults(spec: SourceSpec, *, source_sha256: str) -> dict:
    return {
        "title": spec.title,
        "citation": spec.citation,
        "jurisdiction": "KE",
        "source_family": spec.source_family,
        "instrument_type": spec.instrument_type,
        "work_uri": spec.work_uri,
        "expression_uri": spec.expression_uri,
        "expression_date": spec.expression_date,
        "source_url": spec.source_url,
        "status": "in_force",
        "is_current": True,
        "aliases": list(spec.aliases),
        "source_sha256": source_sha256,
        "metadata": {"catalog_source_id": spec.source_id},
    }