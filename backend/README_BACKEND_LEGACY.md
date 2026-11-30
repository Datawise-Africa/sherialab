# Datawise GPT

Backend for **Sheria Lab**, the Datawise Africa LLM service. Django + DRF API
that exposes a chatbot grounded in Kenyan case law **and the Constitution of
Kenya** (Postgres + ChromaDB + Groq) along with authentication and an admin
analytics dashboard.

The chatbot is **prompt-driven**: routing and answer behaviour live in editable
markdown prompts under `apps/chatbot/prompts/` (`triage.md`, `answer.md`,
`system.md`) rather than hardcoded Python rules. Retrieval runs over two
separate vector collections — case law and the Constitution — and named cases
are looked up by exact name. See [Retrieval & prompts](#retrieval--prompts).

## Project layout

```
datawise_gpt/
├── apps/                 # Django apps
│   ├── authentication/   # users, JWT auth, profiles
│   ├── chatbot/          # conversations, cases, RAG service
│   │   ├── prompts/      # triage.md / answer.md / system.md (LLM behaviour)
│   │   ├── services/     # retrieval.py, constitution_parser.py
│   │   └── management/commands/   # ingest_cases, build_embeddings
│   └── admin/            # admin analytics dashboard
├── config/               # project settings, urls, wsgi/asgi, celery
│   └── settings/         # base / development / production / testing
├── tests/                # cross-app pytest suite
├── utils/                # shared helpers
├── chroma_db/            # local ChromaDB vector store (generated)
├── data/, my_docs/       # source case files for ingestion
├── config_keys/          # JWT RS256 keypair (generated, gitignored)
├── manage.py
└── requirements.txt
```

## Prerequisites

- Python 3.10+ (3.12 tested)
- PostgreSQL 14+ running locally (or reachable via `DB_HOST`)
- Redis (for Celery broker / result backend)
- A Groq API key for LLM completions

## Setup

### 1. Clone and create a virtualenv

```bash
git clone <repo-url> datawise_gpt
cd datawise_gpt

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables

Copy the example env file and fill in the values:

```bash
cp .env.example .env
```

At minimum you must set:

- `SECRET_KEY` — any non-empty Django secret
- `FIELD_ENCRYPTION_KEY` — Fernet key (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`)
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` — Postgres connection
- `GROQ_API_KEY` — for the chatbot LLM
- `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` — Redis URL

### 3. Generate JWT signing keys

Authentication uses RS256, so a keypair is required on first run:

```bash
mkdir -p config_keys
python generate_keys.py
```

This writes `config_keys/jwt_rs256_private.pem` and `jwt_rs256_public.pem`.

### 4. Create the database and run migrations

```bash
createdb sheria_db          # or whatever DB_NAME you set
python manage.py migrate
python manage.py createsuperuser
```

## Running the project

By default `manage.py` uses `config.settings.development`. Override with
`DJANGO_SETTINGS_MODULE=config.settings.production` (or `.testing`) when needed.

### API server

```bash
python manage.py runserver
```

The API is then available at `http://localhost:8000/`:

- Swagger UI: `/`
- ReDoc: `/redoc/`
- Auth endpoints: `/auth/...`
- Chatbot endpoints: `/api/chatbot/...`
- Admin analytics: `/api/admin/...`
- Django admin: `/admin/`

### Celery worker (background tasks)

In a second terminal, with the venv active:

```bash
celery -A config worker -l info
```

### Ingesting data (cases + Constitution)

The chatbot answers from two corpora, both stored in Postgres (source of truth)
and embedded into **separate ChromaDB collections** (`cases` and
`constitution`):

| Source file | Goes to model | Drop it in |
|-------------|---------------|------------|
| Excel `.xlsx` of cases | `Case` | `data/` |
| `Constitution of Kenya.pdf` | `ConstitutionProvision` (one row per Article) | `data/` |

**Step 1 — load source files into Postgres** with `ingest_cases`. It routes
Excel → cases and PDF → Constitution provisions automatically:

```bash
# Ingest everything found in data/
python manage.py ingest_cases

# Ingest one specific file
python manage.py ingest_cases --file "data/Constitution of Kenya.pdf"

# Preview without writing
python manage.py ingest_cases --dry-run
```

Useful flags: `--file <path>` (one file only), `--dry-run` (preview, no writes),
`--no-move` (don't move processed files into `processed/`), `--wipe`
(**destructive** — deletes existing rows for a clean rebuild).

**Step 2 — build the vector embeddings** with `build_embeddings`. The same
command embeds cases into the `cases` collection and the Constitution into its
own `constitution` collection (kept separate so cases never need re-embedding
when the Constitution changes):

```bash
# Embed everything currently in Postgres into chroma_db/
python manage.py build_embeddings

# Wipe and rebuild both collections from scratch
python manage.py build_embeddings --rebuild
```

Useful flags: `--rebuild` (clear collections first), `--batch-size <n>`
(default 100), `--db-path <path>` (default `./chroma_db`), `--dry-run`.

> Order matters: run `ingest_cases` **before** `build_embeddings` — embeddings
> are generated from what's in Postgres. Re-run both whenever source files change.

### Retrieval & prompts

The RAG flow lives in `apps/chatbot/services/retrieval.py` and is steered by the
markdown prompts in `apps/chatbot/prompts/`:

- **`triage.md`** — routing. Classifies each message (greeting / legal /
  off-topic / unclear), extracts a clean bare-concept `search_query`, detects a
  specific `case_name` for exact-name lookup, and asks a clarifying question for
  vague topic-only queries instead of searching blindly.
- **`answer.md`** — answer generation. Picks the right mode per question
  (settled law / Constitution / case law / a named case), cites Constitution
  Articles by number, and avoids inventing section numbers or citations.
- **`system.md`** — the assistant persona and global rules.

Because behaviour lives in these files, tuning the bot usually means editing a
prompt, not Python — no redeploy of logic required.

## Testing

```bash
pytest                 # full suite, uses config.settings.testing
pytest tests/test_chatbot.py -v
```

## Common issues

- **`ModuleNotFoundError: No module named 'apps'`** — run commands from the
  project root, not from inside `apps/`.
- **JWT errors on auth endpoints** — make sure `config_keys/` contains the
  RS256 keypair (step 3 above).
- **Empty chatbot answers** — confirm `GROQ_API_KEY` is set and that
  `ingest_cases` + `build_embeddings` have been run.
- **Celery can't connect** — start Redis (`redis-server`) and double-check
  `CELERY_BROKER_URL`.
