"""Document retrieval: ChromaDB vector search → Postgres fetch → context.

Two corpora are searched and merged into one context:

* **Constitution of Kenya** (``constitution`` collection → ``ConstitutionProvision``)
  — states *what the law is*, cited precisely by Article. Used for general
  legal questions ("what does the Constitution say about arrest?").
* **Case law** (``sharia_cases`` collection → ``Case``) — the references and
  worked examples that become the source cards shown in the UI.

The flow for each corpus:
1. Embed the user query and ask ChromaDB for similar vectors.
2. Drop hits whose distance is above the relevance cutoff, so a question with
   no genuine match in a corpus contributes nothing rather than noise.
3. Fetch the full rows from Postgres (preserving Chroma's ordering).
4. Render each into a context block. Cases also yield a structured source dict.

Only cases populate ``sources`` (the UI's case cards). Constitution provisions
appear inline in the context so the model can cite "Article 49" in prose.
"""

import re

from .formatters import (
    legislation_source_dict,
    render_case_block,
    render_legal_provision_block,
    render_provision_block,
    source_dict,
)

# Relevance cutoffs on Chroma cosine distance (0 = identical, 2 = opposite).
# Anything above the cutoff is treated as "not really about this" and dropped,
# which is what stops irrelevant cases from being forced into every answer.
# Recalibrated 2026-07 for the CHUNKED index (per-section embeddings): strong
# topical matches land at ~0.39-0.50, useful mid-range matches (a case whose
# analysis genuinely discusses the concept) at ~0.50-0.61, and true noise
# ("speed limit on highways" against this corpus) clusters at ~0.62+.
_CASE_DISTANCE_MAX = 0.61
_CONSTITUTION_DISTANCE_MAX = 0.60
_LEGISLATION_DISTANCE_MAX = 0.58
# How many Constitution articles to surface for a general legal question.
_CONSTITUTION_K = 3

# The triage model often pads the search query with location/boilerplate
# ("...in Kenya", "Kenyan law") which drags the embedding toward generic
# prominent cases and away from the actual concept. The whole corpus is already
# Kenyan, so we strip that padding deterministically before embedding. Plumbing,
# not judgment — kept here rather than relying on the small model to comply.
_QUERY_PADDING = re.compile(
    r"\b(?:in|under|according to|as per)?\s*(?:the\s+)?kenyan?(?:\s+law|\s+constitution)?\b",
    re.IGNORECASE,
)
_NON_CONSTITUTION_MARKERS = re.compile(
    r"Civil Procedure Rules|Legal Notice\s+151|\[Order\s+\d+\s*,\s*rule|"
    r"^ORDER\s+\d+\s+-",
    re.IGNORECASE | re.MULTILINE,
)


def _normalize_query(query: str) -> str:
    cleaned = _QUERY_PADDING.sub(" ", query or "")
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,.-")
    # Never let normalization eat the whole query.
    return cleaned or (query or "").strip()


def _is_plausible_constitution_provision(provision) -> bool:
    """Fail closed when an old ingestion polluted the Constitution table."""
    sample = f"{provision.title or ''}\n{provision.text or ''}"
    return not _NON_CONSTITUTION_MARKERS.search(sample)

# Per-intent k overrides — chosen so case_inquiry / list_request get more
# breadth, brief queries get less, and everything else uses the default.
_K_BY_INTENT = {
    'case_inquiry': 7,
    'comparison_query': 8,
    'list_request': 10,
    'procedure_request': 5,
    'definition_request': 5,
    # Statutory interpretation needs enough breadth to surface cases that
    # apply or construe the provision the user named.
    'statutory_interpretation': 7,
}


def _resolve_k(default_k: int, intent_context: dict | None) -> int:
    if not intent_context:
        return default_k
    intent = intent_context.get('primary_intent')
    if intent in _K_BY_INTENT:
        return _K_BY_INTENT[intent]
    if intent_context.get('query_type') == 'brief':
        return 3
    return 5


def _retrieve_cases(collection, query_embedding, k):
    """Top-k case hits within the relevance cutoff → (context_parts, sources).

    The index holds several chunks per case (profile/summary/background/
    analysis/outcome), so we over-fetch chunks and dedupe to the best-matching
    chunk per case before taking the top k cases.
    """
    from ..models import Case

    results = collection.query(query_embeddings=[query_embedding], n_results=k * 4)
    if not results.get("metadatas") or not results["metadatas"][0]:
        return [], []

    metadatas = results["metadatas"][0]
    distances = results.get("distances", [[]])[0] or []

    # Best (lowest) distance per case, chunks over the cutoff dropped.
    best: dict[int, float] = {}
    for i, metadata in enumerate(metadatas):
        raw_id = metadata.get("case_id")
        distance = distances[i] if i < len(distances) else 0
        if raw_id is None or distance > _CASE_DISTANCE_MAX:
            continue
        try:
            cid = int(raw_id)
        except (ValueError, TypeError):
            continue
        if cid not in best or distance < best[cid]:
            best[cid] = float(distance)

    kept = sorted(best.items(), key=lambda kv: kv[1])[:k]
    if not kept:
        return [], []

    cases_dict = {c.id: c for c in Case.objects.filter(id__in=[cid for cid, _ in kept])}
    context_parts, sources = [], []
    for cid, distance in kept:  # preserve Chroma ordering (most relevant first)
        case = cases_dict.get(cid)
        if case is None:
            continue
        context_parts.append(render_case_block(case, distance))
        sources.append(source_dict(case, distance))
    return context_parts, sources


def _retrieve_constitution(collection, query_embedding, k):
    """Top-k Constitution provisions within the cutoff → context_parts."""
    if collection is None:
        return []
    from ..models import ConstitutionProvision

    # Articles are chunked clause-by-clause in the index; dedupe to the
    # best-matching chunk per provision before taking the top k articles.
    results = collection.query(query_embeddings=[query_embedding], n_results=k * 3)
    if not results.get("metadatas") or not results["metadatas"][0]:
        return []

    metadatas = results["metadatas"][0]
    distances = results.get("distances", [[]])[0] or []
    document_batches = results.get("documents") or [[]]
    documents = document_batches[0] or []

    best: dict[int, tuple[float, str | None]] = {}
    for i, metadata in enumerate(metadatas):
        raw_id = metadata.get("provision_id")
        distance = distances[i] if i < len(distances) else 0
        if raw_id is None or distance > _CONSTITUTION_DISTANCE_MAX:
            continue
        try:
            pid = int(raw_id)
        except (ValueError, TypeError):
            continue
        matched_text = documents[i] if i < len(documents) else None
        if pid not in best or distance < best[pid][0]:
            best[pid] = (float(distance), matched_text)

    kept = sorted(best.items(), key=lambda kv: kv[1][0])[:k]
    if not kept:
        return []

    prov_dict = {
        p.id: p for p in ConstitutionProvision.objects.filter(id__in=[pid for pid, _ in kept])
    }
    context_parts = []
    for pid, (distance, matched_text) in kept:
        provision = prov_dict.get(pid)
        if provision is not None and _is_plausible_constitution_provision(provision):
            # The vector matched one clause-sized chunk. Sending the entire DB
            # row defeats chunking and previously expanded one contaminated
            # record into a 578k-character answer prompt.
            context_parts.append(
                render_provision_block(provision, distance, matched_text=matched_text)
            )
    return context_parts


def lookup_constitution_article(article_number: int) -> str:
    """Fetch an explicitly named Article directly instead of semantic guessing."""
    from ..models import ConstitutionProvision

    try:
        number = int(article_number)
    except (TypeError, ValueError):
        return ""
    if not 1 <= number <= 264:
        return ""
    provision = ConstitutionProvision.objects.filter(article_number=number).first()
    if provision is None or not _is_plausible_constitution_provision(provision):
        return ""
    return render_provision_block(provision, 0.0)


def _retrieve_legislation(collection, query_embedding, k: int = 5):
    """Top legislation chunks, deduped to addressable provisions."""
    if collection is None:
        return [], []
    from ..models import LegalProvision

    results = collection.query(query_embeddings=[query_embedding], n_results=k * 4)
    metadatas = (results.get("metadatas") or [[]])[0] or []
    distances = (results.get("distances") or [[]])[0] or []
    documents = (results.get("documents") or [[]])[0] or []
    best: dict[str, tuple[float, str | None]] = {}
    for i, metadata in enumerate(metadatas):
        pid = metadata.get("provision_id")
        distance = distances[i] if i < len(distances) else 0
        if not pid or distance > _LEGISLATION_DISTANCE_MAX:
            continue
        matched = documents[i] if i < len(documents) else None
        if pid not in best or distance < best[pid][0]:
            best[pid] = (float(distance), matched)
    kept = sorted(best.items(), key=lambda item: item[1][0])[:k]
    if not kept:
        return [], []
    provision_map = {
        str(p.id): p for p in LegalProvision.objects.filter(
            id__in=[pid for pid, _ in kept], instrument__is_current=True
        ).select_related("instrument")
    }
    blocks, sources = [], []
    for pid, (distance, matched) in kept:
        provision = provision_map.get(pid)
        if provision is None:
            continue
        blocks.append(render_legal_provision_block(provision, distance, matched))
        sources.append(legislation_source_dict(provision, distance))
    return blocks, sources


def _normalise_instrument_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").casefold()).strip()


def _instrument_matches(name: str):
    from ..models import LegalInstrument

    needle = _normalise_instrument_name(name)
    candidates = list(LegalInstrument.objects.filter(is_current=True).order_by("title"))
    exact, partial = [], []
    for instrument in candidates:
        names = [instrument.title, instrument.citation, *(instrument.aliases or [])]
        normalised = {_normalise_instrument_name(v) for v in names if v}
        if needle in normalised:
            exact.append(instrument)
        elif needle and any(needle in item or item in needle for item in normalised):
            partial.append(instrument)
    return exact or partial


def _normalise_provision_path(provision: str) -> tuple[str | None, str | None, str | None]:
    value = (provision or "").strip()
    order_rule = re.search(
        r"\border\s+([A-Z0-9]+)\s*[,/-]?\s*(?:rule|r\.?)[\s:]*(\d+[A-Z]?)\b",
        value, re.I,
    )
    if order_rule:
        order, rule = order_rule.group(1).casefold(), order_rule.group(2).casefold()
        return f"order:{order}/rule:{rule}", None, None
    section = re.search(r"\b(?:section|s\.?)[\s:]*(\d+[A-Z]{0,2})\b", value, re.I)
    if section:
        return f"section:{section.group(1).casefold()}", None, None
    rule = re.search(r"\b(?:rule|r\.?)[\s:]*(\d+[A-Z]?)\b", value, re.I)
    if rule:
        return None, "rule", rule.group(1).upper()
    return None, None, None


def lookup_legislation_provision(instrument: str, provision: str):
    """Exact current-expression lookup by instrument and statutory locator."""
    matches = _instrument_matches(instrument)
    if not matches:
        return "", []
    path, provision_type, number = _normalise_provision_path(provision)
    blocks, sources = [], []
    for item in matches[:3]:
        qs = item.provisions.all()
        if path:
            qs = qs.filter(path=path)
        elif provision_type and number:
            qs = qs.filter(provision_type=provision_type, number__iexact=number)
        else:
            continue
        for found in qs.select_related("instrument")[:5]:
            blocks.append(render_legal_provision_block(found, 0.0))
            sources.append(legislation_source_dict(found, 0.0))
    return "\n\n".join(blocks), sources


def search_legislation(*, embedding_model, collection, query: str, k: int = 5):
    query_embedding = embedding_model.encode(_normalize_query(query)).tolist()
    parts, sources = _retrieve_legislation(collection, query_embedding, k)
    return "\n\n".join(parts), sources


def extract_legislation_references(text: str) -> list[tuple[str, str]]:
    """Find explicit instrument+locator pairs for deterministic exact lookup."""
    from ..models import LegalInstrument

    lowered = (text or "").casefold()
    found: list[tuple[str, str]] = []
    for instrument in LegalInstrument.objects.filter(is_current=True):
        names = [instrument.title, *(instrument.aliases or [])]
        if not any(name and name.casefold() in lowered for name in names):
            continue
        if instrument.instrument_type == "rules":
            matches = list(re.finditer(
                r"\border\s+([A-Z0-9]+)\s*[,/-]?\s*(?:rules?|r\.?)[\s:]*"
                r"(\d+[A-Z]?(?:\s*(?:,|and)\s*\d+[A-Z]?)*)",
                text, re.I,
            ))
            for match in matches[:4]:
                order = match.group(1)
                for rule in re.findall(r"\d+[A-Z]?", match.group(2), re.I)[:4]:
                    found.append((instrument.title, f"Order {order} rule {rule}"))
        else:
            matches = list(re.finditer(
                r"\bsections?[\s:]+(\d+[A-Z]{0,2}(?:\s*(?:,|and)\s*\d+[A-Z]{0,2})*)",
                text, re.I,
            ))
            # Also support the common abbreviated singular form "s. 7".
            matches.extend(re.finditer(r"\bs\.[\s:]*(\d+[A-Z]{0,2})\b", text, re.I))
            for match in matches[:6]:
                for section in re.findall(r"\d+[A-Z]{0,2}", match.group(1), re.I)[:6]:
                    found.append((instrument.title, f"section {section}"))
    return list(dict.fromkeys(found))


# Tokens to ignore when matching a case by name: the connective "v", court /
# procedure words, and the very common party "Republic". What's left are the
# distinctive party names that actually identify the case.
_NAME_STOPWORDS = {
    "v", "vs", "versus", "republic", "another", "others", "and", "the", "of",
    "in", "re", "matter", "estate", "application", "petition", "cause", "civil",
    "criminal", "case", "appeal", "misc", "miscellaneous", "no", "ex", "parte",
    "suit", "ruling", "judgment", "order",
}


def _name_tokens(name: str) -> list[str]:
    raw = re.split(r"[^A-Za-z]+", (name or "").lower())
    return [t for t in raw if len(t) >= 3 and t not in _NAME_STOPWORDS]


def _cases_matching_name(name: str, limit: int):
    """Name-token AND-match against ``case_name``, with a loosened fallback."""
    from ..models import Case

    tokens = _name_tokens(name)
    if not tokens:
        return []

    qs = Case.objects.all()
    for token in tokens:
        qs = qs.filter(case_name__icontains=token)
    cases = list(qs[:limit])

    if not cases:
        longest = max(tokens, key=len)
        cases = list(Case.objects.filter(case_name__icontains=longest)[:limit])
    return cases


def lookup_cases_by_name(name: str, limit: int = 3):
    """Exact-ish case lookup by name, straight from Postgres.

    Semantic search collides on similar-sounding names ("Sirtui" → "Sirma"), so
    when the user names a specific case we match it the way the filter UI does:
    require every distinctive name token to appear in ``case_name``. Falls back
    to the single most distinctive token if the strict AND-match finds nothing.

    Returns ``(context_parts, sources)`` — empty if the case isn't in the DB.
    """
    context_parts, sources = [], []
    for case in _cases_matching_name(name, limit):
        # Distance 0.0 → an exact name match, not a fuzzy semantic one.
        context_parts.append(render_case_block(case, 0.0))
        sources.append(source_dict(case, 0.0))
    return context_parts, sources


def get_case_details(name: str):
    """The COMPLETE record of the best-matching case, untruncated.

    Exposed as the agent's depth tool: search first, then pull full detail
    for the one or two cases actually worth comparing against the user's
    situation. Returns ``(context_parts, sources)``.
    """
    context_parts, sources = [], []
    for case in _cases_matching_name(name, limit=1):
        context_parts.append(render_case_block(case, 0.0, full=True))
        sources.append(source_dict(case, 0.0))
    return context_parts, sources


def search_cases(*, embedding_model, collection, query: str, k: int = 5):
    """Single-corpus case-law search, exposed as an agent tool.

    Returns ``(context, sources)`` — the same rendered blocks and UI source
    cards the merged retrieval produces, for one corpus and one query.
    """
    query_embedding = embedding_model.encode(_normalize_query(query)).tolist()
    parts, sources = _retrieve_cases(collection, query_embedding, k)
    return "\n\n".join(parts), sources


def search_constitution(*, embedding_model, collection, query: str,
                        k: int = _CONSTITUTION_K) -> str:
    """Single-corpus Constitution search, exposed as an agent tool."""
    query_embedding = embedding_model.encode(_normalize_query(query)).tolist()
    parts = _retrieve_constitution(collection, query_embedding, k)
    return "\n\n".join(parts)


def retrieve_docs_with_sources(
    *,
    embedding_model,
    collection,
    query: str,
    k: int = 5,
    intent_context: dict | None = None,
    constitution_collection=None,
    legislation_collection=None,
    case_name: str | None = None,
):
    """Search both corpora and merge into one context.

    Returns ``(context, sources)`` where ``context`` leads with the relevant
    Constitution provisions (the law) followed by case law (the examples), and
    ``sources`` holds only the case cards for the UI.

    When ``case_name`` is set (the user named a specific case), we look it up by
    name in Postgres first — exact matching beats semantic search for names —
    and, if found, return that case alone instead of the noisier vector results.
    """
    if case_name:
        name_parts, name_sources = lookup_cases_by_name(case_name)
        if name_parts:
            context = (
                "THE CASE THE USER NAMED (this is the case to explain — "
                "speak about it directly and confidently):\n\n"
                + "\n\n".join(name_parts)
            )
            return context, name_sources

    k = _resolve_k(k, intent_context)
    query_embedding = embedding_model.encode(_normalize_query(query)).tolist()

    constitution_parts = _retrieve_constitution(
        constitution_collection, query_embedding, _CONSTITUTION_K
    )
    legislation_parts, legislation_sources = _retrieve_legislation(
        legislation_collection, query_embedding, k
    )
    case_parts, sources = _retrieve_cases(collection, query_embedding, k)
    sources = [*legislation_sources, *sources]

    sections: list[str] = []
    if constitution_parts:
        sections.append(
            "CONSTITUTION OF KENYA (the governing law — cite these Articles):\n\n"
            + "\n\n".join(constitution_parts)
        )
    if legislation_parts:
        sections.append(
            "KENYAN LEGISLATION (current ingested expressions — cite the exact provision and as-at date):\n\n"
            + "\n\n".join(legislation_parts)
        )
    if case_parts:
        sections.append(
            "RELEVANT CASE LAW (examples and authority):\n\n" + "\n\n".join(case_parts)
        )

    return ("\n\n" + "=" * 50 + "\n\n").join(sections), sources