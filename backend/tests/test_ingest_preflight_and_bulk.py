"""Regression coverage for opt-in ingestion acceleration and read-only source mounts."""

from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.chatbot.management.commands.ingest_cases import Command
from apps.chatbot.models import Case


@pytest.mark.django_db
def test_preflight_stops_before_ingestion_when_a_pdf_cannot_be_read(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'data').mkdir()
    locked = tmp_path / 'data' / 'Penal Code.pdf'
    locked.write_bytes(b'%PDF-1.7')
    real_open = Path.open

    def refused_open(path, *args, **kwargs):
        if path.name == 'Penal Code.pdf':
            raise PermissionError(13, 'Permission denied', str(path))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', refused_open)
    with pytest.raises(CommandError, match='1 source file'):
        call_command('ingest_cases', preflight=True, skip_processed=True, strict_errors=True)
    assert Case.objects.count() == 0


@pytest.mark.django_db
def test_preflight_checks_readability_without_upserting(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'data').mkdir()
    (tmp_path / 'data' / 'civil.xlsx').write_bytes(b'not actually an excel file')
    call_command('ingest_cases', preflight=True, strict_errors=True)
    assert Case.objects.count() == 0


@pytest.mark.django_db
def test_batch_matches_existing_case_and_skips_no_op(tmp_path, monkeypatch):
    old = Case.objects.create(
        case_name='Example v Example', decision_date=date(2025, 1, 2),
        summary_text='Original',
    )
    frame = pd.DataFrame([{
        'case_name': 'Example v Example',
        'decision_date': pd.Timestamp('2025-01-02'),
        'summary_text': 'Revised',
        'media_neutral_citation': '[2025] KEHC 22 (KLR) Copy',
    }])
    ingest = Command()
    assert ingest._bulk_ingest_cases(frame, 100)[:3] == (0, 1, 0)
    old.refresh_from_db()
    assert old.summary_text == 'Revised'
    assert old.media_neutral_citation == '[2025] KEHC 22 (KLR)'
    assert ingest._bulk_ingest_cases(frame, 100) == (0, 1, 0, 1)
    assert Case.objects.filter(case_name='Example v Example').count() == 1


@pytest.mark.django_db
def test_batch_updates_pending_duplicate_without_changing_identity():
    frame = pd.DataFrame([
        {'case_name': 'X v Y', 'decision_date': pd.Timestamp('2024-01-02'), 'summary_text': 'First'},
        {'case_name': 'X v Y', 'decision_date': pd.Timestamp('2024-01-02'), 'summary_text': 'Last'},
    ])
    imported, matched, errors, unchanged = Command()._bulk_ingest_cases(frame, 100)
    assert (imported, matched, errors, unchanged) == (1, 1, 0, 0)
    assert Case.objects.get(case_name='X v Y').summary_text == 'Last'
