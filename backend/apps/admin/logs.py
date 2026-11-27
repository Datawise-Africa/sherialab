"""
Reading the server's own log files, for the admin log viewer.

An administrator asking "is anything wrong right now?" should not need SSH and
`tail`. This module turns the two rotating files the project writes into
records a page can render — and, more importantly, into a severity a page can
colour, so an ERROR is visible without reading a word.

Two things shape the implementation:

* **The files are large.** `debug.log` rotates at 5 MB and its predecessor on
  this machine reached 73 MB. Nothing here ever reads a whole file: it seeks to
  the end and reads a bounded tail, because the only part anyone wants is the
  most recent part.
* **An entry is not a line.** A traceback is one event spread over twenty
  lines, and splitting it would bury the exception under its own stack. Lines
  that do not begin a new record are attached to the record above them.
"""

import os
import re

from django.conf import settings

#: Matches the `verbose` formatter in `config/settings/production.py`:
#: ``[{asctime}] {levelname} {name} ({module}:{lineno}) — {message}``
_ENTRY = re.compile(
    r'^\[(?P<timestamp>[^\]]+)\]\s+'
    r'(?P<level>[A-Z]+)\s+'
    r'(?P<logger>\S+)\s+'
    r'\((?P<origin>[^)]*)\)\s+'
    r'[—-]\s*'
    r'(?P<message>.*)$'
)

#: What the viewer paints each level. Red demands attention, amber invites it,
#: green is the system saying it is fine — the three states an administrator
#: scans for, rather than five levels they have to interpret.
SEVERITY_BY_LEVEL = {
    'CRITICAL': 'error',
    'FATAL': 'error',
    'ERROR': 'error',
    'WARNING': 'warning',
    'WARN': 'warning',
    'INFO': 'ok',
    'DEBUG': 'ok',
    'NOTSET': 'ok',
}

#: The two files the project writes. `audit` is the deliberate record of what
#: happened; `debug` is everything Django had to say about it.
SOURCES = {
    'audit': 'AUDIT_LOG_PATH',
    'debug': 'DEBUG_LOG_PATH',
}

DEFAULT_SOURCE = 'audit'

#: How much of the tail to read. Roughly 10k lines of this format — far more
#: than a page shows, enough for a filter to have something to find, and a hard
#: ceiling on what one request can cost.
TAIL_BYTES = 2 * 1024 * 1024


def severity_of(level):
    """The colour bucket for a level name. Unknown levels are not reassuring."""
    return SEVERITY_BY_LEVEL.get((level or '').upper(), 'warning')


def source_path(source):
    """The configured path for a source name, or ``None`` if it is not one."""
    setting = SOURCES.get(source)
    return getattr(settings, setting, None) if setting else None


def tail(path, max_bytes=TAIL_BYTES):
    """Return ``(text, truncated)`` for the last `max_bytes` of a file.

    A file smaller than the window is returned whole. A larger one loses its
    first (partial) line rather than reporting a fragment as a record.
    """
    try:
        size = os.path.getsize(path)
    except OSError:
        return '', False

    truncated = size > max_bytes

    try:
        with open(path, 'rb') as handle:
            if truncated:
                handle.seek(size - max_bytes)
            raw = handle.read()
    except OSError:
        return '', False

    text = raw.decode('utf-8', errors='replace')
    if truncated:
        # Drop whatever the seek landed in the middle of.
        _, _, text = text.partition('\n')
    return text, truncated


def parse(text):
    """Parse log text into records, oldest first.

    Continuation lines — the body of a traceback — are appended to the record
    they belong to. Text before the first recognised header (which a tail can
    easily produce) is discarded rather than guessed at.
    """
    records = []

    for line in text.splitlines():
        match = _ENTRY.match(line)
        if match:
            fields = match.groupdict()
            records.append({
                'timestamp': fields['timestamp'],
                'level': fields['level'].upper(),
                'severity': severity_of(fields['level']),
                'logger': fields['logger'],
                'origin': fields['origin'],
                'message': fields['message'],
            })
        elif records and line.strip():
            records[-1]['message'] += '\n' + line

    return records


def read_entries(source, *, levels=None, search='', max_bytes=TAIL_BYTES):
    """
    Records from one log file, newest first, filtered.

    `levels` is a collection of level names; `search` matches the message, the
    logger or the origin, case-insensitively. Returns
    ``(entries, truncated)`` — `truncated` says the file was longer than the
    window, so the page can say it is showing the most recent part rather than
    implying the file starts here.
    """
    path = source_path(source)
    if not path:
        return [], False

    text, truncated = tail(path, max_bytes=max_bytes)
    entries = parse(text)

    if levels:
        wanted = {level.upper() for level in levels}
        entries = [entry for entry in entries if entry['level'] in wanted]

    needle = (search or '').strip().lower()
    if needle:
        entries = [
            entry for entry in entries
            if needle in entry['message'].lower()
            or needle in entry['logger'].lower()
            or needle in entry['origin'].lower()
        ]

    entries.reverse()
    return entries, truncated


def counts_by_severity(entries):
    """How many of each colour, for the summary the page leads with."""
    tally = {'error': 0, 'warning': 0, 'ok': 0}
    for entry in entries:
        tally[entry['severity']] = tally.get(entry['severity'], 0) + 1
    return tally
