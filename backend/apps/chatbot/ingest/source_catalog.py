"""Authoritative source catalogue for the Sheria Lab legal corpus.

The catalogue is the data-source ontology at the ingestion boundary.  A file
is never classified merely because it is a PDF: it must match a known source
by filename or by the Kenya Law FRBR URI printed inside it.  This prevents an
Act or court rule from ever entering the Constitution table again.

``source_family`` answers what kind of authority the chatbot is consulting:
Constitution, legislation, case law, or a user-supplied matter document.
Within the legislation family, ``instrument_type`` distinguishes Acts/codes,
rules, regulations and other subsidiary instruments.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
import re


@dataclass(frozen=True)
class SourceSpec:
    source_id: str
    filenames: tuple[str, ...]
    title: str
    citation: str
    source_family: str
    instrument_type: str
    work_uri: str
    expression_date: date
    source_url: str
    parser: str
    aliases: tuple[str, ...]
    expected_min_provisions: int

    @property
    def expression_uri(self) -> str:
        return f"{self.work_uri}/eng@{self.expression_date.isoformat()}"

    @property
    def download_url(self) -> str:
        return f"{KENYA_LAW_BASE}{self.expression_uri}/source.pdf"


KENYA_LAW_BASE = "https://new.kenyalaw.org"

SOURCE_FAMILY_MEANINGS = {
    "constitution": {
        "authority": "supreme_law",
        "addressing": "article",
        "use": "constitutional text, validity, rights and state powers",
    },
    "legislation": {
        "authority": "enacted_law",
        "addressing": "section_or_subsidiary_locator",
        "use": "Acts, codes, rules, regulations, orders, notices and schedules",
    },
    "case_law": {
        "authority": "judicial_decision",
        "addressing": "case_citation",
        "use": "interpretation, application, precedent and outcome",
    },
    "matter_document": {
        "authority": "untrusted_matter_material",
        "addressing": "document_name",
        "use": "party facts, allegations, evidence and drafting instructions",
    },
}

BUILTIN_SOURCES: tuple[SourceSpec, ...] = (
    SourceSpec(
        source_id="constitution-2010",
        filenames=("Constitution of Kenya.pdf",),
        title="Constitution of Kenya, 2010",
        citation="Constitution of Kenya, 2010",
        source_family="constitution",
        instrument_type="constitution",
        work_uri="/akn/ke/act/2010/constitution",
        expression_date=date(2010, 8, 27),
        source_url="https://new.kenyalaw.org/akn/ke/act/2010/constitution",
        parser="constitution",
        aliases=("constitution", "constitution of kenya", "cok 2010"),
        expected_min_provisions=264,
    ),
    SourceSpec(
        source_id="civil-procedure-act-cap-21",
        filenames=("Civil Procedure Act.pdf",),
        title="Civil Procedure Act",
        citation="Civil Procedure Act (Cap. 21)",
        source_family="legislation",
        instrument_type="act",
        work_uri="/akn/ke/act/1924/3",
        expression_date=date(2022, 12, 31),
        source_url="https://new.kenyalaw.org/akn/ke/act/1924/3",
        parser="sections",
        aliases=("civil procedure act", "cap 21", "cpa"),
        expected_min_provisions=80,
    ),
    SourceSpec(
        source_id="civil-procedure-rules-ln-151-2010",
        filenames=("Civil Procedure Rules.pdf", "Civil Procedure Rules 2010.pdf"),
        title="Civil Procedure Rules",
        citation="Civil Procedure Rules, 2010 (Legal Notice 151 of 2010)",
        source_family="legislation",
        instrument_type="rules",
        work_uri="/akn/ke/act/ln/2010/151",
        expression_date=date(2022, 12, 31),
        source_url="https://new.kenyalaw.org/akn/ke/act/ln/2010/151",
        parser="order_rules",
        aliases=("civil procedure rules", "civil procedure rules 2010", "cpr"),
        expected_min_provisions=300,
    ),
    SourceSpec(
        source_id="criminal-procedure-code-cap-75",
        filenames=("Criminal Procedure Code.pdf",),
        title="Criminal Procedure Code",
        citation="Criminal Procedure Code (Cap. 75)",
        source_family="legislation",
        instrument_type="code",
        work_uri="/akn/ke/act/1930/11",
        expression_date=date(2023, 12, 11),
        source_url="https://new.kenyalaw.org/akn/ke/act/1930/11",
        parser="sections",
        aliases=("criminal procedure code", "cap 75", "cpc"),
        expected_min_provisions=350,
    ),
    SourceSpec(
        source_id="penal-code-cap-63",
        filenames=("Penal Code.pdf",),
        title="Penal Code",
        citation="Penal Code (Cap. 63)",
        source_family="legislation",
        instrument_type="code",
        work_uri="/akn/ke/act/1930/10",
        expression_date=date(2023, 12, 11),
        source_url="https://new.kenyalaw.org/akn/ke/act/1930/10",
        parser="sections",
        aliases=("penal code", "cap 63"),
        expected_min_provisions=300,
    ),
)


_FRBR_URI = re.compile(r"FRBR URI:\s*(/akn/\S+)", re.IGNORECASE)


def get_source(source_id: str) -> SourceSpec:
    for spec in BUILTIN_SOURCES:
        if spec.source_id == source_id:
            return spec
    raise KeyError(f"Unknown legal source id: {source_id}")


def identify_source(path: str | Path, first_pages_text: str = "") -> SourceSpec | None:
    """Identify a local source by exact filename or its embedded FRBR URI."""
    filename = Path(path).name.casefold()
    uri_match = _FRBR_URI.search(first_pages_text or "")
    expression_uri = uri_match.group(1).rstrip("/") if uri_match else ""
    embedded_uri = expression_uri.split("/eng@")[0] if expression_uri else ""
    if embedded_uri:
        for spec in BUILTIN_SOURCES:
            if embedded_uri.rstrip("/") == spec.work_uri.rstrip("/"):
                date_match = re.search(r"/eng@(\d{4}-\d{2}-\d{2})", expression_uri)
                return replace(
                    spec,
                    expression_date=date.fromisoformat(date_match.group(1))
                    if date_match else spec.expression_date,
                )
        # A positive but unknown FRBR identity must never be overridden by a
        # familiar filename; that would silently mislabel another instrument.
        return None
    for spec in BUILTIN_SOURCES:
        if filename in {name.casefold() for name in spec.filenames}:
            return spec
    return None


def legislation_sources() -> tuple[SourceSpec, ...]:
    return tuple(s for s in BUILTIN_SOURCES if s.source_family == "legislation")