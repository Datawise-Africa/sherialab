"""Fast, source-aware legal search for the researcher workspace.

The chatbot's vector retrieval answers natural-language questions. This module
serves a different contract: deterministic, inspectable search results with
exact locator resolution, PostgreSQL full-text ranking and source-specific
facets. It deliberately does not require an LLM or ChromaDB.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date
from time import perf_counter

from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db.models import Case as SqlCase, F, FloatField, Q, Value, When

from .models import Case, ConstitutionProvision, LegalInstrument, LegalProvision
from .search_filters import (
    apply_judge_filter,
    apply_text_search,
    apply_year_filter,
    filter_by_taxonomy,
    build_case_facets,
)

SOURCE_TYPES = ("case", "constitution", "legislation")
MAX_PAGE_SIZE = 50
MAX_MERGE_WINDOW = 2_000

_CASE_CITATION = re.compile(r"\[(?P<year>\d{4})\]\s*(?P<court>[A-Z]{2,12})\s*(?P<number>\d+)", re.I)
_ARTICLE = re.compile(r"\barticle\s+(?P<number>\d{1,3})(?P<subclauses>(?:\([A-Za-z0-9]+\))*)", re.I)
_ORDER_RULE = re.compile(r"\border\s+(?P<order>[A-Z0-9]+)\s*[,/-]?\s*(?:rule|r\.?)\s*(?P<rule>\d+[A-Z]?)", re.I)
_SECTION = re.compile(r"\b(?:section|s\.?)\s*(?P<section>\d+[A-Z]{0,2})", re.I)


def _csv(request, key: str) -> list[str]:
    values = request.query_params.getlist(key)
    if len(values) == 1:
        values = values[0].split(",")
    return [value.strip() for value in values if value.strip()]


def _integer(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _uuids(values: list[str]) -> list[str]:
    valid = []
    for value in values:
        try:
            valid.append(str(uuid.UUID(value)))
        except (TypeError, ValueError, AttributeError):
            continue
    return valid


def _iso(value) -> str | None:
    if isinstance(value, date):
        return value.isoformat()
    return str(value) if value else None


def _clip(value: str | None, length: int = 420) -> str:
    text = " ".join((value or "").split())
    if len(text) <= length:
        return text
    return text[: length - 1].rstrip() + "…"


def interpret_query(query: str) -> dict:
    """Return deterministic legal identifiers found in a user's query."""
    case = _CASE_CITATION.search(query)
    article = _ARTICLE.search(query)
    order_rule = _ORDER_RULE.search(query)
    section = _SECTION.search(query)
    detected = "keywords"
    locator = None
    preferred_source = None
    if case:
        detected, preferred_source, locator = "case_citation", "case", case.group(0)
    elif article:
        detected, preferred_source = "constitution_article", "constitution"
        locator = f"Article {article.group('number')}{article.group('subclauses')}"
    elif order_rule:
        detected, preferred_source = "order_rule", "legislation"
        locator = f"Order {order_rule.group('order').upper()}, rule {order_rule.group('rule').upper()}"
    elif section:
        detected, preferred_source = "statutory_section", "legislation"
        locator = f"Section {section.group('section').upper()}"
    return {
        "kind": detected,
        "locator": locator,
        "preferred_source": preferred_source,
    }


@dataclass
class SearchRequest:
    q: str
    source_types: list[str]
    page: int
    page_size: int
    sort: str
    courts: list[str]
    judges: list[str]
    categories: list[str]
    legal_domains: list[str]
    outcomes: list[str]
    years: list[int]
    year_from: int | None
    year_to: int | None
    chapters: list[str]
    instruments: list[str]
    instrument_types: list[str]
    statuses: list[str]
    provision_types: list[str]
    current_only: bool

    @classmethod
    def from_request(cls, request) -> "SearchRequest":
        raw_sources = _csv(request, "source_types") or list(SOURCE_TYPES)
        sources = [item for item in raw_sources if item in SOURCE_TYPES]
        years = [_integer(value) for value in _csv(request, "years")]
        return cls(
            q=(request.query_params.get("q") or "").strip()[:1000],
            source_types=sources or list(SOURCE_TYPES),
            page=max(1, _integer(request.query_params.get("page"), 1)),
            page_size=max(1, min(MAX_PAGE_SIZE, _integer(request.query_params.get("page_size"), 20))),
            sort=request.query_params.get("sort", "relevance") if request.query_params.get("sort", "relevance") in {"relevance", "newest", "oldest"} else "relevance",
            courts=_csv(request, "courts"),
            judges=_csv(request, "judges"),
            categories=_csv(request, "categories"),
            legal_domains=_csv(request, "legal_domains"),
            outcomes=_csv(request, "outcomes"),
            years=[year for year in years if year is not None],
            year_from=_integer(request.query_params.get("year_from")),
            year_to=_integer(request.query_params.get("year_to")),
            chapters=_csv(request, "chapters"),
            instruments=_uuids(_csv(request, "instruments")),
            instrument_types=_csv(request, "instrument_types"),
            statuses=_csv(request, "statuses"),
            provision_types=_csv(request, "provision_types"),
            current_only=(request.query_params.get("current_only", "true").lower() != "false"),
        )


def _case_queryset(params: SearchRequest):
    qs = Case.objects.all()
    qs = filter_by_taxonomy(qs, "court_level", params.courts, mode="iexact")
    qs = apply_judge_filter(qs, params.judges)
    qs = filter_by_taxonomy(qs, "category", params.categories, mode="iexact")
    qs = filter_by_taxonomy(qs, "legal_domain", params.legal_domains, mode="iexact")
    qs = filter_by_taxonomy(qs, "outcome", params.outcomes, mode="iexact")
    qs = apply_year_filter(qs, params.years, params.year_from, params.year_to)
    is_fuzzy = False
    if params.q:
        qs, is_fuzzy = apply_text_search(qs, params.q)
    else:
        qs = qs.annotate(rank=Value(0.0, output_field=FloatField()))
    return qs, is_fuzzy


def _constitution_queryset(params: SearchRequest):
    qs = ConstitutionProvision.objects.all()
    if params.chapters:
        clause = Q()
        for chapter in params.chapters:
            clause |= Q(chapter__iexact=chapter)
        qs = qs.filter(clause)
    if params.q:
        search = SearchQuery(params.q, search_type="websearch", config="english")
        article = _ARTICLE.search(params.q)
        match = Q(search_vector=search)
        if article and 1 <= int(article.group("number")) <= 264:
            match |= Q(article_number=int(article.group("number")))
        qs = qs.filter(match).annotate(
            rank=SearchRank(F("search_vector"), search, weights=[0.05, 0.2, 0.7, 1.0])
        )
        if article and 1 <= int(article.group("number")) <= 264:
            qs = qs.annotate(
                exact_boost=SqlCase(
                    When(article_number=int(article.group("number")), then=Value(3.0)),
                    default=Value(0.0), output_field=FloatField(),
                )
            ).annotate(rank=F("rank") + F("exact_boost"))
    else:
        qs = qs.annotate(rank=Value(0.0, output_field=FloatField()))
    return qs


def _legislation_queryset(params: SearchRequest):
    qs = LegalProvision.objects.select_related("instrument")
    if params.current_only:
        qs = qs.filter(instrument__is_current=True)
    if params.instruments:
        qs = qs.filter(instrument_id__in=params.instruments)
    if params.instrument_types:
        qs = qs.filter(instrument__instrument_type__in=params.instrument_types)
    if params.statuses:
        qs = qs.filter(instrument__status__in=params.statuses)
    if params.provision_types:
        qs = qs.filter(provision_type__in=params.provision_types)
    if params.q:
        search = SearchQuery(params.q, search_type="websearch", config="english")
        order_rule = _ORDER_RULE.search(params.q)
        section = _SECTION.search(params.q)
        exact = Q(pk__isnull=True)
        if order_rule:
            exact = Q(
                path__iexact=(
                    f"order:{order_rule.group('order').casefold()}/"
                    f"rule:{order_rule.group('rule').casefold()}"
                )
            )
        elif section:
            exact = Q(path__iexact=f"section:{section.group('section').casefold()}")
        qs = qs.filter(Q(search_vector=search) | exact).annotate(
            rank=SearchRank(F("search_vector"), search, weights=[0.05, 0.2, 0.6, 1.0])
        )
        qs = qs.annotate(
            exact_boost=SqlCase(
                When(condition=exact, then=Value(3.0)),
                default=Value(0.0), output_field=FloatField(),
            )
        ).annotate(rank=F("rank") + F("exact_boost"))
    else:
        qs = qs.annotate(rank=Value(0.0, output_field=FloatField()))
    return qs


def _case_result(item) -> dict:
    return {
        "source_type": "case",
        "id": str(item.id),
        "title": item.case_name or "Untitled case",
        "citation": item.media_neutral_citation or item.case_number or "",
        "locator": "",
        "date": _iso(item.decision_date) or (str(item.year) if item.year else None),
        "status": "decided",
        "is_current": True,
        "source_url": item.source_url or "",
        "snippet": _clip(item.summary_text or item.introduction_and_background or item.analysis_and_determination),
        "matched_in": "case record",
        "score": float(getattr(item, "rank", 0) or 0),
        "metadata": {
            "court": item.court_name or item.court_level or "",
            "court_level": item.court_level or "",
            "judges": item.judges or "",
            "year": item.year,
            "category": item.category or "",
            "legal_domain": item.legal_domain or "",
            "outcome": _clip(item.outcome, 160),
        },
    }


def _constitution_result(item, query: str) -> dict:
    return {
        "source_type": "constitution",
        "id": str(item.id),
        "title": item.title or f"Article {item.article_number}",
        "citation": item.citation,
        "locator": f"Article {item.article_number}",
        "date": "2010-08-27",
        "status": "in_force",
        "is_current": True,
        "source_url": "",
        "snippet": _clip(item.text),
        "matched_in": "article",
        "score": float(getattr(item, "rank", 0) or 0),
        "metadata": {"chapter": item.chapter or "", "article_number": item.article_number},
    }


def _legislation_result(item) -> dict:
    instrument = item.instrument
    return {
        "source_type": "legislation",
        "id": str(item.id),
        "title": item.heading or item.locator,
        "citation": item.citation,
        "locator": item.locator,
        "date": _iso(instrument.expression_date),
        "status": instrument.status,
        "is_current": instrument.is_current,
        "source_url": instrument.source_url,
        "snippet": _clip(item.text),
        "matched_in": "provision",
        "score": float(getattr(item, "rank", 0) or 0),
        "metadata": {
            "instrument_id": str(instrument.id),
            "instrument": instrument.title,
            "instrument_citation": instrument.citation,
            "instrument_type": instrument.instrument_type,
            "provision_type": item.provision_type,
            "path": item.path,
            "part": item.part,
            "chapter": item.chapter,
            "expression_date": _iso(instrument.expression_date),
        },
    }


def _sort_results(results: list[dict], sort: str) -> list[dict]:
    if sort == "newest":
        return sorted(results, key=lambda row: (row.get("date") or "", row["score"]), reverse=True)
    if sort == "oldest":
        return sorted(results, key=lambda row: (row.get("date") or "9999", -row["score"]))
    return sorted(results, key=lambda row: (row["score"], row.get("date") or ""), reverse=True)


def _query_bounds(params: SearchRequest, count: int, single_source: bool) -> tuple[int, int]:
    if not single_source:
        return 0, min(MAX_MERGE_WINDOW, params.page * params.page_size)
    pages = max(1, (count + params.page_size - 1) // params.page_size)
    page = min(params.page, pages)
    start = (page - 1) * params.page_size
    return start, start + params.page_size


def _facets(source_counts: dict[str, int]) -> dict:
    from django.db.models import Count
    from django.core.cache import cache

    cache_key = "legal-search:global-facets:v1"
    try:
        cached = cache.get(cache_key)
    except Exception:
        cached = None
    if cached:
        return {
            **cached,
            "source_types": [
                {"value": source, "count": source_counts.get(source, 0)}
                for source in SOURCE_TYPES
            ],
        }

    instruments = LegalInstrument.objects.annotate(
        provision_count=Count("provisions")
    ).order_by("title", "-expression_date")
    case_facets = build_case_facets(Case.objects.all())
    static_facets = {
        "chapters": [
            {"value": value, "count": count}
            for value, count in _count_values(ConstitutionProvision.objects.all(), "chapter")
        ],
        "instruments": [
            {
                "value": str(item.id),
                "label": item.title,
                "count": item.provision_count,
                "is_current": item.is_current,
            }
            for item in instruments[:500]
        ],
        "instrument_types": _choice_counts(instruments, "instrument_type"),
        "statuses": _choice_counts(instruments, "status"),
        "provision_types": _choice_counts(LegalProvision.objects.all(), "provision_type"),
        **case_facets,
    }
    try:
        cache.set(cache_key, static_facets, 15 * 60)
    except Exception:
        pass
    return {
        **static_facets,
        "source_types": [
            {"value": source, "count": source_counts.get(source, 0)}
            for source in SOURCE_TYPES
        ],
    }


def _count_values(qs, field: str):
    from django.db.models import Count

    rows = (
        qs.exclude(**{f"{field}__isnull": True})
        .exclude(**{field: ""})
        .values(field)
        .annotate(count=Count("id"))
        .order_by(field)
    )
    return [(row[field], row["count"]) for row in rows]


def _choice_counts(qs, field: str) -> list[dict]:
    return [{"value": value, "count": count} for value, count in _count_values(qs, field)]


def search(request) -> dict:
    """Execute a bounded federated search and return the public API shape."""
    started = perf_counter()
    params = SearchRequest.from_request(request)
    single_source = len(params.source_types) == 1
    results: list[dict] = []
    counts = {source: 0 for source in SOURCE_TYPES}
    fuzzy_sources: list[str] = []

    if "case" in params.source_types:
        cases, is_fuzzy = _case_queryset(params)
        counts["case"] = cases.count()
        if is_fuzzy:
            fuzzy_sources.append("case")
        if params.sort == "oldest":
            ordering = "decision_date"
        elif params.sort == "newest" or not params.q:
            ordering = "-decision_date"
        else:
            ordering = "-rank"
        source_start, source_end = _query_bounds(params, counts["case"], single_source)
        results.extend(
            _case_result(item) for item in cases.order_by(ordering)[source_start:source_end]
        )

    if "constitution" in params.source_types:
        provisions = _constitution_queryset(params)
        counts["constitution"] = provisions.count()
        ordering = "-rank" if params.q and params.sort == "relevance" else "article_number"
        source_start, source_end = _query_bounds(params, counts["constitution"], single_source)
        results.extend(
            _constitution_result(item, params.q)
            for item in provisions.order_by(ordering)[source_start:source_end]
        )

    if "legislation" in params.source_types:
        legislation = _legislation_queryset(params)
        counts["legislation"] = legislation.count()
        if params.sort == "oldest":
            ordering = "instrument__expression_date"
        elif params.sort == "newest":
            ordering = "-instrument__expression_date"
        else:
            ordering = "-rank" if params.q else "instrument__title"
        source_start, source_end = _query_bounds(params, counts["legislation"], single_source)
        results.extend(
            _legislation_result(item)
            for item in legislation.order_by(ordering, "instrument__title", "ordinal")[source_start:source_end]
        )

    ordered = _sort_results(results, params.sort)
    total = sum(counts[source] for source in params.source_types)
    total_pages = max(1, (total + params.page_size - 1) // params.page_size)
    if not single_source:
        # Federated relevance sorting is deliberately bounded. This prevents
        # an untrusted deep-page request from loading an entire corpus into
        # Python while still exposing the true match count to the UI.
        total_pages = min(
            total_pages,
            max(1, (MAX_MERGE_WINDOW + params.page_size - 1) // params.page_size),
        )
    effective_page = min(params.page, total_pages)
    if single_source:
        page_results = ordered
    else:
        start = (effective_page - 1) * params.page_size
        page_results = ordered[start : start + params.page_size]

    return {
        "results": page_results,
        "pagination": {
            "page": effective_page,
            "page_size": params.page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "source_counts": counts,
        "facets": _facets(counts),
        "query_interpretation": interpret_query(params.q),
        "is_fuzzy": bool(fuzzy_sources),
        "fuzzy_sources": fuzzy_sources,
        "filters_applied": {
            key: value for key, value in vars(params).items()
            if key not in {"page", "page_size"} and value not in ([], "", None)
        },
        "latency_ms": round((perf_counter() - started) * 1000, 1),
    }


def source_detail(source_type: str, source_id: str) -> dict | None:
    """Resolve one public source to a full reader response."""
    try:
        if source_type == "case":
            item = Case.objects.filter(id=source_id).first()
            if not item:
                return None
            result = _case_result(item)
            result["content"] = item.get_full_text()
            return result
        if source_type == "constitution":
            item = ConstitutionProvision.objects.filter(id=source_id).first()
            if not item:
                return None
            result = _constitution_result(item, "")
            result["content"] = item.text
            return result
        if source_type == "legislation":
            item = LegalProvision.objects.select_related("instrument").filter(id=source_id).first()
            if not item:
                return None
            result = _legislation_result(item)
            result["content"] = item.text
            return result
    except (TypeError, ValueError):
        return None
    return None