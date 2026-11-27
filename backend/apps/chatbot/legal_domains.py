"""
Canonical legal-domain values for `Case.legal_domain`.

The column was free text and drifted: 30 distinct strings for roughly 10 real
domains, with `Commercial and Tax` split five ways by two typos, a lowercase
`t` and an ampersand. Every variant renders as its own chip on the homepage and
its own facet in search, so filtering "Commercial and Tax" silently missed 18
cases, and the "areas of law" stat counted spelling mistakes as areas of law.

`ALIASES` is deliberately limited to variants that are *the same value written
differently* — typo, casing, punctuation, stray whitespace. Values that differ
in meaning (`Election` vs `Election Petitions`, `Probate & Administration` vs
`Succession`) are a taxonomy decision for whoever owns the legal side, not a
normalisation, so they are left alone rather than quietly merged.
"""

#: The values this dataset actually uses, once the variants are folded in.
CANONICAL_DOMAINS = (
    'Anti-Corruption and Economic Crimes',
    'Appeals',
    "Children's",
    'Civil',
    'Commercial and Admiralty',
    'Commercial and Tax',
    'Constitutional and Human Rights',
    'Constitutional and Judicial Review',
    'Criminal',
    'Election Petitions',
    'Employment and Labour',
    'Environment and Land',
    'Family',
    'Judicial Review',
    'Miscellaneous',
    'Succession',
)

#: Misspellings and casing variants, keyed by their lowercased form.
ALIASES = {
    # Commercial and Tax — 18 cases were hiding behind these four.
    'commercal and tax': 'Commercial and Tax',
    'commercial an tax': 'Commercial and Tax',
    'commercial & tax': 'Commercial and Tax',
    # Anti-Corruption — casing only.
    'anti-corruption and economic crimes': 'Anti-Corruption and Economic Crimes',
}


def canonical_legal_domain(value):
    """
    Fold a raw legal-domain string onto its canonical form.

    Whitespace is collapsed, a known alias is mapped, and a value that matches
    a canonical domain case-insensitively takes the canonical casing (`civil`
    → `Civil`). Anything unrecognised is returned trimmed and otherwise
    untouched — this normalises, it does not reclassify. Empty becomes `''`,
    which callers store as blank rather than as a domain named "".
    """
    if not value or not isinstance(value, str):
        return ''

    collapsed = ' '.join(value.split())
    if not collapsed:
        return ''

    key = collapsed.lower()
    if key in ALIASES:
        return ALIASES[key]

    for domain in CANONICAL_DOMAINS:
        if domain.lower() == key:
            return domain

    return collapsed
