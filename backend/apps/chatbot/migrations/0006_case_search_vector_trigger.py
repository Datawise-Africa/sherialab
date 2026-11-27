"""
Populate and maintain `Case.search_vector`, and enable trigram matching.

The vector is maintained by a database trigger rather than in `Case.save()` on
purpose: cases arrive through `ingest_cases`, bulk operations and the Django
admin as well as through the ORM's save path, and a Python-side hook would miss
most of them — exactly how `account_type` drifted elsewhere in this codebase.
A BEFORE trigger cannot be bypassed by any writer.

Weights follow how people actually search case law: A is identity (name,
parties, citation, number), B is judges, summary and outcome, C the
introduction, D the judgment body. A party named in the title then outranks a
passing mention deep in the analysis, which plain ILIKE could never express.
"""

from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations


SEARCH_VECTOR_SQL = """
    setweight(to_tsvector('english', coalesce(NEW.case_name, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(NEW.parties, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(NEW.media_neutral_citation, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(NEW.case_number, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(NEW.judges, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(NEW.court_name, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(NEW.summary_text, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(NEW.outcome, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(NEW.introduction_and_background, '')), 'C') ||
    setweight(to_tsvector('english', coalesce(NEW.analysis_and_determination, '')), 'D')
"""

CREATE_TRIGGER = f"""
CREATE OR REPLACE FUNCTION chatbot_case_search_vector_refresh()
RETURNS trigger AS $$
BEGIN
    NEW.search_vector := {SEARCH_VECTOR_SQL};
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS chatbot_case_search_vector_trigger ON chatbot_case;

CREATE TRIGGER chatbot_case_search_vector_trigger
BEFORE INSERT OR UPDATE OF
    case_name, parties, media_neutral_citation, case_number, judges,
    court_name, summary_text, outcome, introduction_and_background,
    analysis_and_determination
ON chatbot_case
FOR EACH ROW EXECUTE FUNCTION chatbot_case_search_vector_refresh();
"""

DROP_TRIGGER = """
DROP TRIGGER IF EXISTS chatbot_case_search_vector_trigger ON chatbot_case;
DROP FUNCTION IF EXISTS chatbot_case_search_vector_refresh();
"""

# The trigger only fires on write, so existing rows need one explicit pass.
# `NEW` is not available outside a trigger, hence the near-duplicate expression.
BACKFILL = """
UPDATE chatbot_case SET search_vector =
    setweight(to_tsvector('english', coalesce(case_name, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(parties, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(media_neutral_citation, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(case_number, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(judges, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(court_name, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(summary_text, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(outcome, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(introduction_and_background, '')), 'C') ||
    setweight(to_tsvector('english', coalesce(analysis_and_determination, '')), 'D');
"""


class Migration(migrations.Migration):

    dependencies = [
        ('chatbot', '0005_case_search_vector_case_chatbot_case_search_gin'),
    ]

    operations = [
        # Powers the "no exact matches — showing similar" fallback.
        TrigramExtension(),
        migrations.RunSQL(CREATE_TRIGGER, DROP_TRIGGER),
        migrations.RunSQL(BACKFILL, migrations.RunSQL.noop),
    ]
