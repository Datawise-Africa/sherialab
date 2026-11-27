"""Safe-regression checks for the offline corpus management workflow."""

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError


@pytest.mark.django_db
def test_ingestion_strict_mode_rejects_missing_source_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(CommandError, match='No Excel or PDF files'):
        call_command('ingest_cases', skip_processed=True, strict_errors=True)


@pytest.mark.django_db
def test_embedding_rebuild_rejects_empty_database_without_touching_vector_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(CommandError, match='No matching PostgreSQL sources'):
        call_command('build_embeddings', rebuild=True, strict_errors=True)
    assert not (tmp_path / 'chroma_db').exists()


@pytest.mark.django_db
def test_embedding_dry_run_is_model_free_and_does_not_create_index(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    call_command('build_embeddings', dry_run=True)
    output = capsys.readouterr().out
    assert 'No index changes or model downloads' in output
    assert not (tmp_path / 'chroma_db').exists()


@pytest.mark.django_db
def test_embedding_rejects_invalid_batch_size(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(CommandError, match='must both be positive'):
        call_command('build_embeddings', dry_run=True, encode_batch_size=0)
