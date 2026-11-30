# syntax=docker/dockerfile:1.6
FROM python:3.11-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_PREFER_BINARY=1 \
    DJANGO_SETTINGS_MODULE=config.settings.container \
    HF_HOME=/home/app/.cache/huggingface \
    OMP_NUM_THREADS=2 \
    TOKENIZERS_PARALLELISM=false \
    ANONYMIZED_TELEMETRY=False

RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates libgomp1 libpq5 && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /srv/app
COPY requirements.docker.txt ./
# CPU-only torch is deliberately a separate layer. Changing another Python
# dependency will not force us to reinstall torch. BuildKit's pip cache mount
# persists downloads between builds even when a layer must be regenerated.
# This still requires a first download on a fresh Docker builder.
RUN --mount=type=cache,id=sheria-pip-cpu,target=/root/.cache/pip,sharing=locked \
    python -m pip install --upgrade pip && \
    python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.5.1'

RUN --mount=type=cache,id=sheria-pip-cpu,target=/root/.cache/pip,sharing=locked \
    python -m pip install -r requirements.docker.txt && \
    python -m pip check

RUN groupadd --gid 10001 app && useradd -m --uid 10001 --gid 10001 app
COPY --chown=app:app . /srv/app
RUN mkdir -p /srv/app/chroma_db /srv/app/staticfiles /srv/app/media /srv/app/private_media \
      /srv/app/logs "$HF_HOME" && \
    chown -R app:app /srv/app /home/app
COPY --chown=app:app docker/entrypoint.sh /usr/local/bin/sheria-entrypoint
RUN chmod +x /usr/local/bin/sheria-entrypoint
USER app
EXPOSE 8000
ENTRYPOINT ["sheria-entrypoint"]
CMD ["api"]

FROM runtime AS test
USER root
RUN --mount=type=cache,id=sheria-pip-cpu,target=/root/.cache/pip,sharing=locked \
    python -m pip install 'pytest>=8,<10' 'pytest-django>=4.8,<5' 'pytest-cov>=5,<8'
USER app
CMD ["pytest", "-q"]