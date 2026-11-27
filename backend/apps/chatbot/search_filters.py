"""Case-search domain logic: taxonomy normalization, filters, and facets.

Everything here answers "which cases match, and what filter options exist"
against the real Case columns — no HTTP, no serialization. The search views
parse request params, call into this module, and shape the response.
"""

import re
from collections import Counter

from django.contrib.postgres.search import (
    SearchHeadline,
    SearchQuery,
    SearchRank,
    TrigramWordSimilarity,
)
from django.db import connection
from django.db.models import Count, F, Q
from django.db.models.functions import Lower, Trim

# ── Full-text search ────────────────────────────────────────────────────────
#
# The corpus is ~4.7k judgments / 53MB. That is small enough that the old
# seven-way `ILIKE '%q%'` "worked", but it could never rank: a party named in
# the case title scored exactly the same as one word buried in paragraph forty,
# so results looked random and multi-word queries missed entirely (ILIKE needs
# the phrase contiguous, so "County Government of Kajiado" found 8 cases while
# the tsquery finds 19).

SEARCH_CONFIG = 'english'

# Ordered [D, C, B, A] as Postgres expects. The gap between A and D is what
# pushes identity matches above passing mentions; tightening D toward 0 makes
# search behave more like "title and parties only" without changing what is
# found.
RANK_WEIGHTS = [0.05, 0.2, 0.5, 1.0]

# The `%>` word-similarity operator, unlike a `similarity() >= x` comparison,
# is answered by the trigram GIN indexes on case_name and parties. It honours
# Postgres's own `pg_trgm.word_similarity_threshold` (0.6 by default), which is
# strict enough to keep Mohamed/Mohammed together without pulling in every name
# that shares three letters. Filtering on a computed similarity instead cost
# 5.4s per misspelled query — a sequential scan over every party string.

# Ceiling on the fallback result set. See `apply_text_search`.
FUZZY_MAX_RESULTS = 300

# Word-similarity floor for the fallback, set explicitly rather than inheriting
# Postgres's 0.6 default. Measured against real Kenyan names: Mohamed/Mohammed
# and Abdalah/Abdallah both score 0.70 and clear either threshold, but short
# surnames do not — Koome/Kome is 0.571, and short surnames are everywhere in
# this corpus. 0.5 catches them; going lower starts matching unrelated names
# that merely share three letters.
FUZZY_WORD_SIMILARITY = 0.5

# `<mark>` rather than the Postgres default `<b>`: the frontend renders these
# through a strict allowlist, and `mark` is the element that means "matched
# your search" to a screen reader.
HEADLINE_OPTIONS = {
    'start_sel': '<mark>',
    'stop_sel': '</mark>',
    'max_words': 34,
    'min_words': 18,
    'max_fragments': 2,
    'fragment_delimiter': ' … ',
}

# Checked in order; the first field containing a query term names the match.
# Purely for the "matched in" label — ranking is Postgres's job.
_MATCH_FIELDS = [
    ('case_name', 'name'),
    ('parties', 'parties'),
    ('media_neutral_citation', 'citation'),
    ('case_number', 'citation'),
    ('judges', 'judges'),
    ('summary_text', 'summary'),
    ('outcome', 'outcome'),
    ('introduction_and_background', 'background'),
    ('analysis_and_determination', 'judgment'),
]


def build_search_query(q):
    """
    `websearch` accepts what people already type into search engines: quoted
    phrases, OR, and -exclusion, and it never raises on malformed input the way
    `plainto`/`raw` can.
    """
    return SearchQuery(q, search_type='websearch', config=SEARCH_CONFIG)


def apply_text_search(queryset, q):
    """
    Narrow to cases matching `q`, ranked by weighted relevance.

    Returns `(queryset, is_fuzzy)`. `is_fuzzy` is True when the strict search
    found nothing and the results are trigram-similar names instead —
    the caller has to say so in the response, because showing "Mohammed" to
    someone who typed "Mohamed" without a word of explanation is the behaviour
    this search is being fixed for.
    """
    search_query = build_search_query(q)

    strict = queryset.filter(search_vector=search_query).annotate(
        rank=SearchRank(F('search_vector'), search_query, weights=RANK_WEIGHTS),
    )

    # `.count()` here is an indexed bitmap scan — cheap enough to spend before
    # deciding whether the fallback is warranted.
    strict_count = strict.count()
    # Never replace a genuine lexical hit with a larger set of similarly named
    # cases. Fuzzy retrieval is a spelling-recovery path only. This preserves
    # rare but exact authorities and keeps the UI's "no exact matches" message
    # truthful.
    if strict_count > 0:
        return strict, False

    # Resolved to primary keys in one pass, then re-entered as an `id__in`.
    #
    # The trigram match on `parties` costs ~130ms even index-assisted, because
    # the column runs to thousands of characters. Left as a live predicate it
    # would be re-executed by the count, the page fetch and all six facet
    # queries — eight times, for well over a second. Pinning the ids pays it
    # once. Capped because this is a spell-correction fallback, not a browse:
    # nobody pages to result 500 of a query they mistyped.
    # `%>` reads its threshold from a session GUC, so it has to be set before
    # the query rather than passed to it. Set on every use, which makes it
    # deterministic even though the connection is pooled and even though a
    # surrounding transaction will roll it back.
    with connection.cursor() as cursor:
        cursor.execute(
            'SET pg_trgm.word_similarity_threshold = %s', [FUZZY_WORD_SIMILARITY]
        )

    fuzzy_ids = list(
        queryset.filter(
            Q(case_name__trigram_word_similar=q)
            | Q(parties__trigram_word_similar=q)
        ).values_list('id', flat=True)[:FUZZY_MAX_RESULTS]
    )

    # Only claim a fallback if it actually beat the strict result.
    if not fuzzy_ids:
        return strict, False

    # Ranked on the case name alone — `parties` contributes almost nothing to
    # the ordering of a list nobody expected to see, and costs the most.
    fuzzy = queryset.filter(id__in=fuzzy_ids).annotate(
        rank=TrigramWordSimilarity(q, 'case_name'),
    )
    return fuzzy, True


def annotate_snippets(queryset, q):
    """
    Attach a highlighted excerpt showing *why* each row matched.

    Apply this to one page of results, never to the whole queryset:
    `ts_headline` is not index-assisted and re-parses the judgment body, which
    averages 8KB and reaches 47KB.
    """
    search_query = build_search_query(q)
    return queryset.annotate(
        # `highlight_all` on the title: it is short, and the whole of it is
        # shown, so excerpting would only risk cutting the matched words out.
        name_snippet=SearchHeadline(
            'case_name',
            search_query,
            config=SEARCH_CONFIG,
            highlight_all=True,
            start_sel=HEADLINE_OPTIONS['start_sel'],
            stop_sel=HEADLINE_OPTIONS['stop_sel'],
        ),
        # Body excerpts, in the order the serializer prefers them: the summary
        # reads best, the introduction next, the judgment last. A match can sit
        # in any one of them, so all three are asked.
        summary_snippet=SearchHeadline(
            'summary_text',
            search_query,
            config=SEARCH_CONFIG,
            **HEADLINE_OPTIONS,
        ),
        intro_snippet=SearchHeadline(
            'introduction_and_background',
            search_query,
            config=SEARCH_CONFIG,
            **HEADLINE_OPTIONS,
        ),
        snippet=SearchHeadline(
            'analysis_and_determination',
            search_query,
            config=SEARCH_CONFIG,
            **HEADLINE_OPTIONS,
        ),
        # Last resort, and the reason a case can match without a word of it
        # appearing anywhere else: an advocate or co-party named only in the
        # parties string.
        parties_snippet=SearchHeadline(
            'parties',
            search_query,
            config=SEARCH_CONFIG,
            **HEADLINE_OPTIONS,
        ),
    )


def query_terms(q):
    """Bare words from a query, for the cheap `matched_in` label."""
    return [
        term.strip('"\'').lower()
        for term in re.split(r'\s+', q or '')
        if len(term.strip('"\'')) > 2
    ]


def matched_in(case, terms):
    """
    Which field a result matched on, for the "matched in" chip.

    A substring test, not a lexeme test, so a stemmed match ("determining" for
    "determine") can fall through to the last field. That is acceptable for a
    label — Postgres already decided the ranking.
    """
    if not terms:
        return None
    for field, label in _MATCH_FIELDS:
        value = (getattr(case, field, None) or '').lower()
        if value and any(term in value for term in terms):
            return label
    return None


# Judicial titles/suffixes that appear interleaved in the comma-separated judges field
# (e.g. "DK Maraga, CJ, PM Mwilu, DCJ & V-P, ..., SCJJ"). Stripped during parsing.
_JUDGE_TITLE_TOKENS = {
    'CJ', 'DCJ', 'V-P', 'VP', 'V.P', 'V.P.', 'P', 'AG',
    'SCJJ', 'SCJ', 'JJ', 'J', 'JA', 'JJA', 'JSC',
}

# Matches "Initials Lastname" — e.g. "PM Mwilu", "DK Maraga", "I Lenaola"
_JUDGE_NAME_RE = re.compile(
    r'^[A-Z][A-Za-z\.\-]*\s+[A-Z][A-Za-z\.\-]+(?:\s+[A-Z][A-Za-z\.\-]+)?$'
)

# Outcome facet thresholds: rows over this length are full judgment-narrative
# paragraphs leaking in from upstream data, and singleton entries are usually
# one-off procedural cost-order phrases — neither belongs in the outcome filter.
OUTCOME_LABEL_MAX_LEN = 50
OUTCOME_MIN_COUNT = 2


def extract_judge_names(text):
    """Parse a comma/ampersand-separated judges field into a list of judge names."""
    if not text:
        return []
    seen = set()
    judges = []
    for raw in re.split(r'[,&]', text):
        tok = raw.strip()
        if not tok or tok.upper() in _JUDGE_TITLE_TOKENS:
            continue
        if _JUDGE_NAME_RE.match(tok) and tok not in seen:
            seen.add(tok)
            judges.append(tok)
    return judges


def aggregate_judges(judges_texts):
    """Aggregate judge names + counts from an iterable of raw judges-field strings."""
    counter = Counter()
    for text in judges_texts:
        for name in extract_judge_names(text):
            counter[name] += 1
    return counter


def normalize_taxonomy(value):
    """Strip + collapse whitespace. Casing left intact (matched case-insensitively)."""
    if value is None:
        return ''
    return ' '.join(str(value).split())


def canonical_choices_counted(pairs, max_length=None, min_count=1):
    """
    As `canonical_choices`, but from `(value, count)` pairs already grouped by
    the database.

    The row-at-a-time version had to stream every matching case into Python once
    per facet dimension — six passes over the filtered queryset per search, which
    was most of the response time. `GROUP BY` returns one row per distinct value
    instead, so the work scales with the size of the vocabulary rather than the
    size of the result set.
    """
    groups: dict[str, Counter] = {}
    for raw, count in pairs:
        norm = normalize_taxonomy(raw)
        if not norm:
            continue
        if max_length is not None and len(norm) > max_length:
            continue
        groups.setdefault(norm.lower(), Counter())[norm] += count

    out = []
    for variants in groups.values():
        total = sum(variants.values())
        if total < min_count:
            continue
        display, _ = max(
            variants.items(),
            key=lambda kv: (kv[1], not kv[0].islower(), -ord(kv[0][:1]) if kv[0] else 0),
        )
        out.append({"value": display, "count": total})
    return sorted(out, key=lambda x: x["value"].lower())


def canonical_choices(raw_values, max_length=None, min_count=1):
    """
    Group a flat iterable of taxonomy strings (category / legal_domain / outcome / etc.)
    case-insensitively after whitespace normalization, and return a sorted list of
    {"value": <display>, "count": <n>}. Display label = most common original casing
    in the dataset, so the frontend gets one clean entry per concept.

    `max_length` (optional) drops entries whose normalized text exceeds the cap.
    `min_count`  (optional) drops entries whose grouped count is below the threshold.

    Both are used for `outcome`, where some rows store full judgment-narrative
    paragraphs or one-off procedural cost-order phrases rather than a categorical
    label — those would otherwise pollute the filter.
    """
    groups: dict[str, Counter] = {}
    for raw in raw_values:
        norm = normalize_taxonomy(raw)
        if not norm:
            continue
        if max_length is not None and len(norm) > max_length:
            continue
        groups.setdefault(norm.lower(), Counter())[norm] += 1

    out = []
    for variants in groups.values():
        total = sum(variants.values())
        if total < min_count:
            continue
        # Pick the most-frequent original casing; tie-break favors a non-all-lower
        # variant ("Civil" over "civil") then alphabetic.
        display, _ = max(
            variants.items(),
            key=lambda kv: (kv[1], not kv[0].islower(), -ord(kv[0][:1]) if kv[0] else 0),
        )
        out.append({"value": display, "count": total})
    return sorted(out, key=lambda x: x["value"].lower())


def filter_by_taxonomy(queryset, field_name, values, *, mode="iexact"):
    """
    Filter `queryset` so that `field_name` matches any of `values`, ignoring case
    and whitespace differences in the stored DB rows. `mode="iexact"` for short
    categorical fields (category, legal_domain, court_level); `mode="icontains"`
    for free-text-ish fields where users may pick a canonical phrase but rows
    contain it as a substring (outcome occasionally has trailing context).
    """
    if not values:
        return queryset
    norm_targets = [normalize_taxonomy(v).lower() for v in values if normalize_taxonomy(v)]
    if not norm_targets:
        return queryset

    annot_alias = f"_norm_{field_name}"
    queryset = queryset.annotate(**{annot_alias: Lower(Trim(field_name))})
    if mode == "icontains":
        clause = Q()
        for target in norm_targets:
            clause |= Q(**{f"{annot_alias}__icontains": target})
        return queryset.filter(clause)
    return queryset.filter(**{f"{annot_alias}__in": norm_targets})


def apply_judge_filter(queryset, judges_filter):
    """Narrow to cases whose judges field contains any of the requested names."""
    if not judges_filter:
        return queryset
    judge_q = Q()
    for judge in judges_filter:
        judge_q |= Q(judges__icontains=judge)
    return queryset.filter(judge_q)


def apply_year_filter(queryset, year_values, year_from, year_to):
    """Year filter — a discrete multi-select list wins over a from/to range."""
    if year_values:
        return queryset.filter(year__in=year_values)
    if year_from is not None:
        queryset = queryset.filter(year__gte=year_from)
    if year_to is not None:
        queryset = queryset.filter(year__lte=year_to)
    return queryset


def _grouped(queryset, field):
    """`(value, count)` pairs for one column, grouped by Postgres."""
    return (
        queryset.exclude(**{f'{field}__isnull': True})
        .exclude(**{field: ''})
        .values_list(field)
        .annotate(_n=Count('id'))
        .order_by()
    )


def build_case_facets(queryset):
    """
    Build facet counts for the filter UI from a Case queryset (filtered or not).
    Each dimension (category, legal_domain, outcome, year, court, judges) is
    returned independently — no conflated 'topics' bucket.

    Every dimension groups in SQL. That matters more than it looks: these six
    queries re-run whatever filter the caller applied, so while text search was
    an unindexed `ILIKE` over 53MB of judgment text, this function alone was
    ~3.4s of a ~4s search response. It is cheap now for two reasons — the
    `GROUP BY` returns one row per distinct value, and the text filter it
    re-runs is index-assisted.
    """
    courts = canonical_choices_counted(_grouped(queryset, 'court_level'))
    categories = canonical_choices_counted(_grouped(queryset, 'category'))
    legal_domains = canonical_choices_counted(_grouped(queryset, 'legal_domain'))
    outcomes = canonical_choices_counted(
        _grouped(queryset, 'outcome'),
        max_length=OUTCOME_LABEL_MAX_LEN,
        min_count=OUTCOME_MIN_COUNT,
    )

    years_qs = (
        queryset.exclude(year__isnull=True)
                .values('year')
                .annotate(count=Count('id'))
                .order_by('-year')
    )

    # Judges cannot be grouped into an answer directly — the column packs
    # several names and their titles into one string ("DK Maraga, CJ, PM Mwilu,
    # DCJ") and has to be parsed. Grouping first still helps: identical benches
    # are parsed once each instead of once per case.
    judges_counter = Counter()
    for text, count in _grouped(queryset, 'judges'):
        for name in extract_judge_names(text):
            judges_counter[name] += count

    return {
        "courts": courts,
        "categories": categories,
        "legal_domains": legal_domains,
        "outcomes": outcomes,
        "years": [{"value": y['year'], "count": y['count']} for y in years_qs],
        "judges": [
            {"value": name, "count": count}
            for name, count in sorted(judges_counter.items())
        ],
    }