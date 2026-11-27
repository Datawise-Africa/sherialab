"""Case-row extraction and normalization for the Excel ingest.

Pure functions: Excel row in, model-ready dict out. The management command
(`ingest_cases`) owns file discovery, transactions, and console output.
"""

import pandas as pd
from apps.chatbot.legal_domains import canonical_legal_domain


def normalize_taxonomy(value):
    # Strip + collapse internal whitespace/newlines so 'Civil ',
    # 'Commercial and Tax\n', 'Ruling ' don't fragment the filter list.
    # Casing is left intact and handled case-insensitively at query time.
    if not value or not isinstance(value, str):
        return value or ''
    return ' '.join(value.split())


def normalize_court_level(value):
    # court_level is a strict controlled vocabulary (Supreme Court,
    # High Court, Court of Appeal, ...). Title-case it so casing
    # variants like 'Supreme court' / 'high court' don't split the
    # dataset and break exact-match filters downstream.
    norm = normalize_taxonomy(value)
    return norm.title() if norm else norm


def extract_case_data(row):
    """Extract case data from Excel row and prepare for database insertion"""

    def safe_get(key, default=None):
        """Safely get value from row, handling NaN and None"""
        value = row.get(key, default)
        if pd.isna(value):
            return default
        if isinstance(value, str):
            return value.strip() if value.strip() else default
        return value

    # Handle decision_date (convert from datetime to date)
    decision_date = safe_get('decision_date')
    if pd.notna(decision_date) and hasattr(decision_date, 'date'):
        decision_date = decision_date.date()
    else:
        decision_date = None

    # Handle year (convert float/str to int; reject non-numeric)
    year_raw = safe_get('year')
    year = None
    if year_raw is not None and pd.notna(year_raw):
        try:
            year = int(float(year_raw))
        except (TypeError, ValueError):
            year = None
    # Backfill year from decision_date if missing — common dataset gap
    if year is None and decision_date is not None:
        year = decision_date.year

    return {
        'case_number': safe_get('case_number', ''),
        'case_name': safe_get('case_name', ''),
        'media_neutral_citation': safe_get('media_neutral_citation', ''),
        'court_name': safe_get('court_name', ''),
        'court_level': normalize_court_level(safe_get('court_level', '')),
        'judges': safe_get('judges', ''),
        'decision_date': decision_date,
        'year': year,
        'filing_county': safe_get('filing_county', ''),
        'parties': safe_get('parties', ''),
        'summary_text': safe_get('summary_text', ''),
        'introduction_and_background': safe_get('introduction_and_background', ''),
        'analysis_and_determination': safe_get('analysis_and_determination', ''),
        'outcome': normalize_taxonomy(safe_get('outcome', '')),
        'category': normalize_taxonomy(safe_get('category', '')),
        'legal_domain': canonical_legal_domain(safe_get('legal_domain', '')),
        'source_url': safe_get('source_url', ''),
    }
