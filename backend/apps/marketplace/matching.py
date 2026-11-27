"""Consent-safe legal-need triage and explainable marketplace matching."""

import re
from urllib.parse import urlencode

from django.db.models import Q

from .models import PracticeArea, Specialization
from .search import search_firms, search_lawyers

STOP_WORDS = {'about', 'after', 'against', 'because', 'before', 'from', 'have', 'need', 'that', 'their', 'there', 'this', 'with', 'would'}


def _tokens(text):
    return {token for token in re.findall(r"[a-zA-Z]{3,}", text.lower()) if token not in STOP_WORDS}


def infer_taxonomy(description, limit=3):
    """Return transparent lexical suggestions; the user must confirm one."""
    tokens = _tokens(description)
    candidates = []
    for area in PracticeArea.objects.filter(is_active=True).prefetch_related('specializations'):
        area_tokens = _tokens(f"{area.name} {area.description}")
        specialization_hits = []
        score = len(tokens & area_tokens) * 3
        for specialization in area.specializations.filter(is_active=True):
            overlap = tokens & _tokens(f"{specialization.name} {specialization.description}")
            if overlap:
                score += len(overlap) * 2
                specialization_hits.append({'slug': specialization.slug, 'name': specialization.name})
        if score:
            candidates.append({
                'slug': area.slug,
                'name': area.name,
                'score': score,
                'specializations': specialization_hits[:3],
            })
    candidates.sort(key=lambda item: (-item['score'], item['name']))
    return candidates[:limit]


def recommend_matches(*, description, practice_area='', county='', remote=None, language='', pro_bono=None, limit=5):
    suggestions = infer_taxonomy(description)
    selected_area = practice_area or (suggestions[0]['slug'] if suggestions else '')
    filters = {
        'q': description[:300],
        'practice_areas': [selected_area] if selected_area else [],
        'specializations': [],
        'counties': [county] if county else [],
        'city': '',
        'languages': [language] if language else [],
        'remote': remote,
        'verified': True,
        'accepting': True,
        'pro_bono': pro_bono,
        'professional_kind': 'advocate',
        'min_rating': None,
        'sort': 'relevance',
    }
    # If free text is not present in profiles, practice-area filtering should
    # still produce useful results. Fall back from textual rank to taxonomy rank.
    lawyers = list(search_lawyers(filters)[:limit])
    firms = list(search_firms(filters)[:limit])
    if not lawyers and not firms:
        filters['q'] = ''
        lawyers = list(search_lawyers(filters)[:limit])
        firms = list(search_firms(filters)[:limit])
    candidates = lawyers + firms
    candidates.sort(key=lambda item: (-float(item.average_rating or 0), -item.review_count, str(item.pk)))
    matches = []
    for item in candidates[:limit]:
        reasons = []
        if selected_area:
            reasons.append('Relevant practice area')
        if county:
            reasons.append(f'Serves {county.replace("-", " ").title()}')
        if remote:
            reasons.append('Remote consultation available')
        if pro_bono:
            reasons.append('Offers pro bono support')
        reasons.append('Current verification recorded')
        matches.append({'item': item, 'reasons': reasons})
    query = [('practice_area', selected_area), ('verified', 'true'), ('accepting', 'true')]
    if county:
        query.append(('county', county))
    if remote is not None:
        query.append(('remote', str(remote).lower()))
    return {
        'suggestions': suggestions,
        'selected_practice_area': selected_area or None,
        'matches': matches,
        'search_url': f"/find-legal-help?{urlencode(query)}",
        'notice': 'Suggestions help narrow the directory; they are not legal advice or an endorsement.',
    }