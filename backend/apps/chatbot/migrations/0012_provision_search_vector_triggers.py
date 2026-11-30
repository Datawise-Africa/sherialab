"""
Populate and maintain `search_vector` for Constitution articles and legislation.

Migration 0010 added `ConstitutionProvision.search_vector` and
`LegalProvision.search_vector` with their GIN indexes, but nothing ever wrote
them: every row stayed NULL, so `search_legal_sources` (which filters on
`search_vector @@ query`) could only ever return case law. This follows the
same approach as 0006 for `Case` — a BEFORE trigger that no writer can bypass
(ingest, bulk updates, admin) plus a one-off backfill of existing rows.

Weights mirror how the provisions are cited and searched:

* Constitution — A: "Article N" and the marginal note; B: chapter; C: text.
* Legislation  — A: locator ("section 268", "rule 5") and heading;
  B: instrument title/citation, part and chapter; C: text.

A legislation vector includes its instrument's title and citation, so a search
for "Penal Code theft" ranks the Penal Code's provisions first. An AFTER UPDATE
trigger on the instrument re-touches its provisions when either changes, so the
copied text can never go stale.
"""

from django.db import migrations


CONSTITUTION_VECTOR = """
    setweight(to_tsvector('english', 'Article ' || {row}article_number::text), 'A') ||
    setweight(to_tsvector('english', coalesce({row}title, '')), 'A') ||
    setweight(to_tsvector('english', coalesce({row}chapter, '')), 'B') ||
    setweight(to_tsvector('english', coalesce({row}text, '')), 'C')
"""

LEGISLATION_VECTOR = """
    setweight(to_tsvector('english', coalesce({row}provision_type, '') || ' ' || coalesce({row}number, '')), 'A') ||
    setweight(to_tsvector('english', coalesce({row}heading, '')), 'A') ||
    setweight(to_tsvector('english', coalesce({instrument}title, '')), 'B') ||
    setweight(to_tsvector('english', coalesce({instrument}citation, '')), 'B') ||
    setweight(to_tsvector('english', coalesce({row}part, '')), 'B') ||
    setweight(to_tsvector('english', coalesce({row}chapter, '')), 'B') ||
    setweight(to_tsvector('english', coalesce({row}text, '')), 'C')
"""

CREATE_TRIGGERS = f"""
CREATE OR REPLACE FUNCTION chatbot_constitution_search_vector_refresh()
RETURNS trigger AS $$
BEGIN
    NEW.search_vector := {CONSTITUTION_VECTOR.format(row='NEW.')};
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS chatbot_constitution_search_vector_trigger ON chatbot_constitutionprovision;

CREATE TRIGGER chatbot_constitution_search_vector_trigger
BEFORE INSERT OR UPDATE OF article_number, title, chapter, text
ON chatbot_constitutionprovision
FOR EACH ROW EXECUTE FUNCTION chatbot_constitution_search_vector_refresh();


CREATE OR REPLACE FUNCTION chatbot_legalprovision_search_vector_refresh()
RETURNS trigger AS $$
DECLARE
    instrument_title text;
    instrument_citation text;
BEGIN
    SELECT title, citation INTO instrument_title, instrument_citation
    FROM chatbot_legalinstrument WHERE id = NEW.instrument_id;
    NEW.search_vector := {LEGISLATION_VECTOR.format(row='NEW.', instrument='instrument_')};
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS chatbot_legalprovision_search_vector_trigger ON chatbot_legalprovision;

CREATE TRIGGER chatbot_legalprovision_search_vector_trigger
BEFORE INSERT OR UPDATE OF instrument_id, provision_type, number, heading, part, chapter, text
ON chatbot_legalprovision
FOR EACH ROW EXECUTE FUNCTION chatbot_legalprovision_search_vector_refresh();


-- Re-touching `heading` fires the provision trigger above for each row.
CREATE OR REPLACE FUNCTION chatbot_legalinstrument_search_vector_cascade()
RETURNS trigger AS $$
BEGIN
    UPDATE chatbot_legalprovision SET heading = heading WHERE instrument_id = NEW.id;
    RETURN NULL;
END
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS chatbot_legalinstrument_search_vector_trigger ON chatbot_legalinstrument;

CREATE TRIGGER chatbot_legalinstrument_search_vector_trigger
AFTER UPDATE OF title, citation
ON chatbot_legalinstrument
FOR EACH ROW
WHEN (OLD.title IS DISTINCT FROM NEW.title OR OLD.citation IS DISTINCT FROM NEW.citation)
EXECUTE FUNCTION chatbot_legalinstrument_search_vector_cascade();
"""

DROP_TRIGGERS = """
DROP TRIGGER IF EXISTS chatbot_legalinstrument_search_vector_trigger ON chatbot_legalinstrument;
DROP FUNCTION IF EXISTS chatbot_legalinstrument_search_vector_cascade();
DROP TRIGGER IF EXISTS chatbot_legalprovision_search_vector_trigger ON chatbot_legalprovision;
DROP FUNCTION IF EXISTS chatbot_legalprovision_search_vector_refresh();
DROP TRIGGER IF EXISTS chatbot_constitution_search_vector_trigger ON chatbot_constitutionprovision;
DROP FUNCTION IF EXISTS chatbot_constitution_search_vector_refresh();
"""

# Triggers only fire on write, so existing rows need one explicit pass.
BACKFILL = f"""
UPDATE chatbot_constitutionprovision SET search_vector = {CONSTITUTION_VECTOR.format(row='')};

UPDATE chatbot_legalprovision AS p SET search_vector = {LEGISLATION_VECTOR.format(row='p.', instrument='i.')}
FROM chatbot_legalinstrument AS i
WHERE i.id = p.instrument_id;
"""


class Migration(migrations.Migration):

    dependencies = [
        ('chatbot', '0011_conversationdocument'),
    ]

    operations = [
        migrations.RunSQL(CREATE_TRIGGERS, DROP_TRIGGERS),
        migrations.RunSQL(BACKFILL, migrations.RunSQL.noop),
    ]
