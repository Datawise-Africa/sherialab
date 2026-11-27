#!/bin/sh
set -eu

case "${1:-api}" in
  init)
    python manage.py migrate --noinput
    python manage.py collectstatic --noinput
    ;;
  api)
    exec gunicorn config.wsgi:application \
      --bind 0.0.0.0:8000 \
      --worker-class gthread \
      --workers "${GUNICORN_WORKERS:-1}" \
      --threads "${GUNICORN_THREADS:-4}" \
      --timeout "${GUNICORN_TIMEOUT:-300}" \
      --access-logfile - --error-logfile - \
      --access-logformat '%(m)s %(U)s %(s)s %(b)s %(D)sus'
    ;;
  worker)
    exec celery -A config worker --loglevel=INFO --concurrency="${CELERY_CONCURRENCY:-1}"
    ;;
  *)
    exec "$@"
    ;;
esac
