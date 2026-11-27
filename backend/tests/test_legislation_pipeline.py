from datetime import date
from pathlib import Path

import pytest

from apps.chatbot.ingest.legislation import parse_legislation_text
from apps.chatbot.ingest.source_catalog import get_source, identify_source
from apps.chatbot.rag.retrieval import _normalise_provision_path


def test_source_identity_uses_embedded_frbr_expression_date():
    text = "FRBR URI: /akn/ke/act/1930/11/eng@2023-12-11"
    spec = identify_source("arbitrary.pdf", text)
    assert spec.source_id == "criminal-procedure-code-cap-75"
    assert spec.expression_date == date(2023, 12, 11)


def test_unknown_positive_frbr_does_not_fall_back_to_filename():
    text = "FRBR URI: /akn/ke/act/2026/999/eng@2026-01-01"
    assert identify_source("Penal Code.pdf", text) is None


def test_sections_parser_ignores_toc_and_preserves_hierarchy():
    spec = get_source("civil-procedure-act-cap-21")
    spec = type(spec)(**{**spec.__dict__, "expected_min_provisions": 2})
    pages = [
        "1. Short title .......... 2\n2. Interpretation .......... 2",
        "Part I – PRELIMINARY\n1. Short title\nThis Act may be cited as the Test Act.\n"
        "2. Interpretation\nIn this Act, test means test.",
    ]
    provisions = parse_legislation_text(pages, spec)
    assert [p["path"] for p in provisions] == ["section:1", "section:2"]
    assert provisions[0]["part"] == "Part I — PRELIMINARY"
    assert "cited as the Test Act" in provisions[0]["text"]


def test_rules_parser_keeps_order_and_rule_in_unique_path():
    spec = get_source("civil-procedure-rules-ln-151-2010")
    spec = type(spec)(**{**spec.__dict__, "expected_min_provisions": 2})
    pages = [
        "ORDER 1 - PARTIES TO SUITS\n"
        "1. Who may be joined [Order 1, rule 1]\nRule one text.\n"
        "ORDER 2 - PLEADINGS\n"
        "1. Pleadings generally [Order 2, rule 1]\nRule two text."
    ]
    provisions = parse_legislation_text(pages, spec)
    assert [p["path"] for p in provisions] == [
        "order:1/rule:1", "order:2/rule:1"
    ]
    assert provisions[1]["part"] == "Order 2 — PLEADINGS"


@pytest.mark.parametrize(
    ("filename", "minimum", "anchor"),
    [
        ("Civil Procedure Act.pdf", 100, "section:7"),
        ("Civil Procedure Rules.pdf", 600, "order:42/rule:6"),
        ("Criminal Procedure Code 2023-12-11.pdf", 400, "section:36a"),
        ("Penal Code.pdf", 400, "section:203"),
    ],
)
def test_bundled_official_instruments_parse(filename, minimum, anchor):
    path = Path(__file__).parents[1] / "processed" / filename
    if not path.exists():
        pytest.skip("official corpus file not included in this checkout")
    _, provisions = __import__(
        "apps.chatbot.ingest.legislation", fromlist=["parse_legislation"]
    ).parse_legislation(path)
    assert len(provisions) >= minimum
    assert anchor in {item["path"] for item in provisions}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("section 203", "section:203"),
        ("s. 7", "section:7"),
        ("Order 42 rule 6", "order:42/rule:6"),
        ("Order 1, r. 10", "order:1/rule:10"),
    ],
)
def test_exact_locator_normalisation(value, expected):
    assert _normalise_provision_path(value)[0] == expected