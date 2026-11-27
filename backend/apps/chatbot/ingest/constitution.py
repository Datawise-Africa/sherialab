"""Parse the Constitution of Kenya PDF into article-level provisions.

The Constitution PDF has a clean, regular structure that we exploit:

    Chapter Four
    THE BILL OF RIGHTS
    ...
    49. Rights of arrested persons
    (1) An arrested person has the right—
        (a) to be informed promptly ...

So an Article begins on a line of the form ``<number>. <Title>`` at the very
start of a line, a Chapter is the line ``Chapter <Word>`` followed by an
ALL-CAPS title line, and everything else is body text belonging to the current
Article. Each page carries a running header (``Constitution of Kenya  Kenya``)
which we strip.

``parse_constitution`` returns a list of dicts ready to upsert into the
``ConstitutionProvision`` model — it does no database work itself, so it is
import-safe and unit-testable without Django.
"""

import re

# A running header repeated on every page; drop it wherever it appears.
_PAGE_HEADER = re.compile(r"^\s*Constitution of Kenya\s+Kenya\s*$", re.IGNORECASE)

# An Article heading: line starts with "49. Title". The number is 1–3 digits
# (the Constitution has Articles 1–264) and a title word must follow the dot,
# which distinguishes a real heading from a stray "1." Enumerated clauses use
# "(1)" / "(a)" instead, so they never match this.
_ARTICLE_HEADING = re.compile(r"^(\d{1,3})\.\s+(\S.*)$")

# "Chapter One", "Chapter Fourteen", etc.
_CHAPTER_LINE = re.compile(r"^Chapter\s+([A-Za-z]+)\s*$")

# Table-of-contents lines use dot leaders to a page number
# ("49. Rights of arrested persons .......... 15"). The TOC precedes the body,
# so without this guard the TOC entry would claim each Article's slot and the
# real text would be skipped.
_TOC_LEADER = re.compile(r"\.{3,}")

# Spelled-out chapter numbers used by the Constitution (One..Eighteen).
_CHAPTER_WORDS = {
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen",
}


def _extract_text(pdf_path: str) -> str:
    from pypdf import PdfReader  # imported lazily so the module imports without pypdf

    reader = PdfReader(pdf_path)
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages)


def _clean_lines(raw_text: str) -> list[str]:
    lines = []
    for line in raw_text.splitlines():
        if _PAGE_HEADER.match(line):
            continue
        lines.append(line.rstrip())
    return lines


def parse_constitution(pdf_path: str, *, pages: list[str] | None = None) -> list[dict]:
    """Parse the Constitution PDF into a list of article dicts.

    Each dict: ``{article_number, title, chapter, text}``. Articles are
    returned in document order; later duplicate numbers (e.g. a schedule that
    restarts numbering) are ignored so ``article_number`` stays unique.
    """
    lines = _clean_lines(_extract_text(pdf_path) if pages is None else "\n".join(pages))

    provisions: list[dict] = []
    seen_numbers: set[int] = set()

    current_chapter = ""
    current: dict | None = None
    body: list[str] = []
    prev_number = 0

    def flush():
        if current is not None:
            current["text"] = "\n".join(body).strip()
            provisions.append(current)

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Chapter heading: "Chapter Four" then an ALL-CAPS title on the next line(s).
        chap_match = _CHAPTER_LINE.match(stripped)
        if chap_match and chap_match.group(1).lower() in _CHAPTER_WORDS:
            title_parts = []
            j = i + 1
            while j < n and lines[j].strip() and lines[j].strip().upper() == lines[j].strip():
                title_parts.append(lines[j].strip())
                j += 1
            chapter_title = " ".join(title_parts).title()
            current_chapter = (
                f"{stripped} — {chapter_title}" if chapter_title else stripped
            )
            i = j
            continue

        art_match = _ARTICLE_HEADING.match(line)
        if art_match and _TOC_LEADER.search(art_match.group(2)):
            # A Table-of-contents entry, not a real Article heading — ignore it
            # entirely so it neither starts a provision nor pollutes body text.
            i += 1
            continue
        if art_match:
            number = int(art_match.group(1))
            # Only treat as a new Article if the number advances roughly in
            # sequence — guards against a stray "12." inside body text. We
            # allow any forward jump (chapters can skip) but never a number we
            # have already emitted.
            if number not in seen_numbers and number >= prev_number:
                flush()
                seen_numbers.add(number)
                prev_number = number
                current = {
                    "article_number": number,
                    "title": art_match.group(2).strip(),
                    "chapter": current_chapter,
                }
                body = []
                i += 1
                continue

        if current is not None:
            body.append(line)
        i += 1

    flush()
    return provisions


def validate_constitution_shape(provisions: list[dict]) -> None:
    """Reject a generic statute accidentally sent to the Constitution parser.

    The 2010 Constitution has Articles 1 through 264. Requiring the endpoints
    and nearly the full sequence is a cheap, deterministic data-integrity gate;
    without it, any PDF with numbered sections can overwrite article rows.
    """
    numbers = {item.get("article_number") for item in provisions}
    if len(numbers) < 250 or 1 not in numbers or 264 not in numbers:
        raise ValueError(
            "The PDF does not have the expected Constitution of Kenya article structure."
        )