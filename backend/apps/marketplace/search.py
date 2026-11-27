"""
Marketplace search and ranking (spec §34–§37, §85).

Uses plain PostgreSQL through the ORM — spec §85 is explicit that no new search
engine should be introduced. Name matching is `icontains`, which is honest about
what it is: adequate at MVP scale (hundreds to low thousands of approved
profiles), and the point at which it stops being adequate is documented below.

The ranking rule that matters most is a negative one: **a verification badge
never boosts position** (spec §37, Rule 16). Paid placement that looked like
merit would mislead people choosing a lawyer, so `verified_badge_active` is
filterable but absent from the sort.
"""

from django.db.models import Q, Prefetch

# Sort options exposed to the API. Every one is a deterministic ordering with a
# tiebreak, so pagination cannot show the same profile on two pages.
SORT_OPTIONS = {
    'relevance': ['-average_rating', '-review_count', '-created_at', 'pk'],
    'rating': ['-average_rating', '-review_count', 'pk'],
    'reviews': ['-review_count', '-average_rating', 'pk'],
    'experience': ['-years_of_experience', '-average_rating', 'pk'],
    'newest': ['-created_at', 'pk'],
}

# Firms have no years_of_experience column; fall back to how long they have
# been established rather than 500-ing on an unknown field.
FIRM_SORT_OVERRIDES = {
    'experience': ['-year_established', '-average_rating', 'pk'],
}


def parse_filters(query_params):
    """
    Normalise query parameters into a plain dict.

    Unknown values are dropped rather than rejected: a stale bookmark with a
    retired practice-area slug should show unfiltered results, not an error page.
    """
    def multi(name):
        return [v for v in query_params.getlist(name) if v]

    min_rating = query_params.get('min_rating')
    try:
        min_rating = float(min_rating) if min_rating else None
    except ValueError:
        min_rating = None

    return {
        'q': (query_params.get('q') or '').strip(),
        'practice_areas': multi('practice_area'),
        'specializations': multi('specialization'),
        'counties': multi('county'),
        'city': (query_params.get('city') or '').strip(),
        'languages': multi('language'),
        'remote': _tri_state(query_params.get('remote')),
        'verified': _tri_state(query_params.get('verified')),
        'min_rating': min_rating,
        'sort': query_params.get('sort') if query_params.get('sort') in SORT_OPTIONS else 'relevance',
    }


def _tri_state(value):
    """None means 'no opinion' — an absent filter must not act as False."""
    if value is None or value == '':
        return None
    return value.lower() in ('1', 'true', 'yes')


def _firm_practice_area_q(**lookup):
    """
    Match a firm through the practice areas of its advocates.

    A firm has no practice areas of its own — `FirmProfile.practice_areas` is
    derived — so the two places an area can come from are matched here: the
    roster the firm listed on its application, and members who hold their own
    advocate profile. `lookup` is the condition to apply to the area itself,
    e.g. `slug__in=[...]` or `name__icontains=term`.

    The `members__is_active` term rides in the same Q as the member lookup on
    purpose: conditions in one Q are applied to the same joined row, so this
    cannot match an inactive member's areas via a second join.
    """
    roster = {f'roster__practice_areas__{key}': value for key, value in lookup.items()}
    member = {
        f'members__lawyer_profile__practice_areas__{key}': value
        for key, value in lookup.items()
    }
    return Q(**roster) | Q(members__is_active=True, **member)


def _apply_shared_filters(queryset, filters, *, county_path, practice_area_q=None):
    if filters['practice_areas']:
        if practice_area_q is None:
            queryset = queryset.filter(practice_areas__slug__in=filters['practice_areas'])
        else:
            queryset = queryset.filter(practice_area_q(slug__in=filters['practice_areas']))
    if filters['specializations']:
        queryset = queryset.filter(specializations__slug__in=filters['specializations'])
    if filters['languages']:
        queryset = queryset.filter(languages__slug__in=filters['languages'])
    if filters['counties']:
        queryset = queryset.filter(**{f'{county_path}__slug__in': filters['counties']})
    if filters['verified'] is not None:
        queryset = queryset.filter(verified_badge_active=filters['verified'])
    if filters['min_rating'] is not None:
        queryset = queryset.filter(average_rating__gte=filters['min_rating'])
    return queryset


def search_lawyers(filters):
    """Approved lawyers matching `filters`, ordered."""
    from apps.marketplace.models import LawyerProfile

    queryset = (
        LawyerProfile.objects.public()
        .select_related('county', 'position')
        .prefetch_related('practice_areas', 'specializations', 'languages')
    )
    queryset = _apply_shared_filters(queryset, filters, county_path='county')

    if filters['city']:
        queryset = queryset.filter(city__icontains=filters['city'])
    if filters['remote'] is not None:
        queryset = queryset.filter(remote_consultation_available=filters['remote'])
    if filters['q']:
        term = filters['q']
        queryset = queryset.filter(
            Q(first_name__icontains=term)
            | Q(last_name__icontains=term)
            | Q(display_name__icontains=term)
            | Q(professional_title__icontains=term)
            | Q(practice_areas__name__icontains=term)
            | Q(specializations__name__icontains=term)
        )

    # Joining across several to-many relations multiplies rows; without this a
    # lawyer with three practice areas would appear three times.
    return queryset.distinct().order_by(*SORT_OPTIONS[filters['sort']])


def search_firms(filters):
    """Approved firms matching `filters`, ordered."""
    from apps.marketplace.models import FirmMember, FirmProfile

    queryset = (
        FirmProfile.objects.public()
        .prefetch_related(
            'specializations', 'languages', 'offices__county',
            'roster__practice_areas',
            Prefetch(
                'members',
                queryset=FirmMember.objects.filter(is_active=True)
                    .select_related('lawyer_profile')
                    .prefetch_related('lawyer_profile__practice_areas'),
                to_attr='_public_active_members',
            ),
        )
    )
    queryset = _apply_shared_filters(
        queryset, filters,
        county_path='offices__county',
        practice_area_q=_firm_practice_area_q,
    )

    if filters['city']:
        queryset = queryset.filter(offices__city__icontains=filters['city'])
    if filters['remote'] is not None and filters['remote']:
        # Firms carry no remote flag of their own. Rather than silently ignoring
        # the filter, treat a firm as remote-capable if any of its member
        # lawyers is — which is what a client asking the question means.
        queryset = queryset.filter(
            members__is_active=True,
            members__lawyer_profile__remote_consultation_available=True,
        )
    if filters['q']:
        term = filters['q']
        queryset = queryset.filter(
            Q(name__icontains=term)
            | Q(trading_name__icontains=term)
            | _firm_practice_area_q(name__icontains=term)
            | Q(specializations__name__icontains=term)
        )

    ordering = FIRM_SORT_OVERRIDES.get(filters['sort'], SORT_OPTIONS[filters['sort']])
    return queryset.distinct().order_by(*ordering)


class CombinedMarketplaceResults:
    """Count both sources in SQL; materialize only the requested result window.

    Django's Paginator uses `.count()` and `__getitem__(slice)`; this object
    retains its standard paging/next/previous response without materializing
    every approved lawyer and firm on the first query.
    """

    def __init__(self, filters):
        self.filters = filters
        # Preserve the legacy mixed-results ranking (rating, except newest)
        # and make each SQL TOP-N match its Python merge ordering.
        source_filters = {**filters, 'sort': 'newest' if filters['sort'] == 'newest' else 'relevance'}
        self.lawyers = search_lawyers(source_filters)
        self.firms = search_firms(source_filters)
        self._count = None

    def count(self):
        if self._count is None:
            self._count = self.lawyers.count() + self.firms.count()
        return self._count

    def __getitem__(self, key):
        if not isinstance(key, slice):
            raise TypeError('Combined results must be paginated using slices')
        start, stop, step = key.indices(self.count())
        if step != 1:
            raise ValueError('Only contiguous pages are supported')
        if start >= stop:
            return []

        # For a page ending at N, only the top N from *each* source can be
        # candidates for that page. Do not load the entire matching tables.
        lawyers = list(self.lawyers[:stop])
        firms = list(self.firms[:stop])

        if self.filters['sort'] == 'newest':
            merged = sorted(
                lawyers + firms,
                key=lambda item: (-item.created_at.timestamp(), str(item.pk)),
            )
        else:
            merged = sorted(
                lawyers + firms,
                key=lambda item: (
                    -float(item.average_rating or 0),
                    -(item.review_count or 0),
                    -item.created_at.timestamp(),
                    str(item.pk),
                ),
            )
        return merged[start:stop]


def combined_results(filters):
    """Lazy mixed-directory list for Django/DRF page-number pagination."""
    return CombinedMarketplaceResults(filters)
