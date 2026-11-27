"""Parse the structured Akoma-Ntoso HTML rendered by Kenya Law.

Unlike PDF layout parsing, this uses Kenya Law's embedded table of contents and
stable element identifiers. It is therefore the preferred ingestion path for
large, mixed collections of Acts and subsidiary legislation.
"""

from __future__ import annotations

from datetime import date
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from .kenya_law import KENYA_LAW_BASE, infer_instrument_type, slugify
from .source_catalog import SourceSpec


_TOC = re.compile(r'<script[^>]+id=["\']akn_toc_json["\'][^>]*>(.*?)</script>', re.S | re.I)
_EXPRESSION = re.compile(r'frbr-expression-uri=["\'](/akn/ke/act/.+?/eng@(\d{4}-\d{2}-\d{2}))["\']', re.I)
_TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.S | re.I)
_CITATION = re.compile(r'<h2[^>]*class=["\'][^"\']*text-muted[^"\']*["\'][^>]*>(.*?)</h2>', re.S | re.I)
_ORDER_RULE = re.compile(r'\[Order\s+([A-Z0-9]+),\s*rule\s+([A-Z0-9]+)\]', re.I)


class _TargetTextParser(HTMLParser):
    def __init__(self, targets: set[str]):
        super().__init__(convert_charrefs=True)
        self.targets = targets
        self.stack: list[tuple[str, str | None]] = []
        self.active: list[str] = []
        self.text: dict[str, list[str]] = {target: [] for target in targets}

    def handle_starttag(self, tag, attrs):
        element_id = dict(attrs).get('id')
        started = element_id if element_id in self.targets else None
        self.stack.append((tag, started))
        if started:
            self.active.append(started)

    def handle_startendtag(self, tag, attrs):
        return

    def handle_data(self, data):
        clean = ' '.join(data.split())
        if clean:
            for target in self.active:
                self.text[target].append(clean)

    def handle_endtag(self, tag):
        # HTML void elements have no closing tag. Find the matching open tag
        # rather than allowing one such element to desynchronise extraction.
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] != tag:
                continue
            closing = self.stack[index:]
            del self.stack[index:]
            for _, started in reversed(closing):
                if started and started in self.active:
                    self.active.remove(started)
            break


def _flatten(nodes: list[dict], ancestors: tuple[dict, ...] = ()):
    for node in nodes:
        yield node, ancestors
        yield from _flatten(node.get('children') or [], ancestors + (node,))


def _clean_number(value) -> str:
    return str(value or '').strip().rstrip('.').strip()


def _hierarchy(ancestors: tuple[dict, ...]) -> tuple[str, str]:
    labels = []
    for item in ancestors:
        label = ' '.join(filter(None, [_clean_number(item.get('num')), item.get('heading') or '']))
        if label:
            labels.append((item.get('type', ''), label))
    part = next((label for kind, label in reversed(labels)
                 if kind in {'part', 'subpart', 'hcontainer'}), '')
    chapter = next((label for kind, label in reversed(labels)
                    if kind in {'chapter', 'book', 'title'}), '')
    return part, chapter


def _path(node: dict, ancestors: tuple[dict, ...]) -> tuple[str, str, str]:
    kind = (node.get('type') or 'provision').casefold()
    number = _clean_number(node.get('num')) or node.get('id', '')
    heading = node.get('heading') or ''
    order_rule = _ORDER_RULE.search(heading)
    if order_rule:
        order_no, rule_no = order_rule.groups()
        parent = f"order:{order_no.casefold()}"
        return f"{parent}/rule:{rule_no.casefold()}", parent, 'rule'
    if kind == 'section':
        return f"section:{number.casefold()}", '', 'section'
    if kind in {'rule', 'regulation', 'article', 'paragraph'}:
        return f"{kind}:{number.casefold()}", '', kind
    if kind in {'attachment', 'schedule'}:
        label = number or heading or node.get('id', 'schedule')
        return f"schedule:{slugify(label)}", '', 'schedule'
    return f"{slugify(kind)}:{slugify(number)}", '', kind


def parse_legislation_html(path: str | Path) -> tuple[SourceSpec, list[dict]]:
    source_path = Path(path)
    raw = source_path.read_text(encoding='utf-8', errors='replace')
    expression = _EXPRESSION.search(raw)
    toc_match = _TOC.search(raw)
    if not expression or not toc_match:
        raise ValueError(f"{source_path.name} is not a structured Kenya Law legislation page")
    expression_uri, expression_date = expression.groups()
    work_uri = expression_uri.split('/eng@', 1)[0]
    if work_uri == '/akn/ke/act/2010/constitution':
        raise ValueError("Use the dedicated Constitution ingestion path for the Constitution")
    title_match = _TITLE.search(raw)
    title = unescape(re.sub(r'<[^>]+>', ' ', title_match.group(1) if title_match else source_path.stem))
    title = re.sub(r'\s*[-–—|]\s*Kenya Law\s*$', '', ' '.join(title.split()), flags=re.I)
    citation_match = _CITATION.search(raw)
    short_citation = unescape(re.sub(
        r'<[^>]+>', ' ', citation_match.group(1) if citation_match else ''))
    short_citation = ' '.join(short_citation.split())
    citation = f"{title} ({short_citation})" if short_citation else title
    instrument_type = infer_instrument_type(title, work_uri)
    spec = SourceSpec(
        source_id=f"{slugify(title)}-{sha256(work_uri.encode()).hexdigest()[:8]}",
        filenames=(source_path.name,), title=title, citation=citation,
        source_family='legislation', instrument_type=instrument_type,
        work_uri=work_uri, expression_date=date.fromisoformat(expression_date),
        source_url=f"{KENYA_LAW_BASE}{expression_uri}", parser='akn_html',
        aliases=tuple(value.casefold() for value in (title, short_citation) if value),
        expected_min_provisions=1,
    )
    toc = json.loads(unescape(toc_match.group(1)))
    addressable = {'section', 'rule', 'regulation', 'article', 'paragraph', 'attachment', 'schedule'}
    nodes = [(node, ancestors) for node, ancestors in _flatten(toc)
             if node.get('id') and node.get('type') in addressable]
    parser = _TargetTextParser({node['id'] for node, _ in nodes})
    parser.feed(raw)
    provisions = []
    seen = set()
    for node, ancestors in nodes:
        path_value, parent_path, provision_type = _path(node, ancestors)
        if path_value in seen:
            # Attachments sometimes repeat generic labels; stable DOM IDs keep
            # them separately addressable without changing statutory locators.
            path_value = f"{path_value}/{slugify(node['id'])}"
        seen.add(path_value)
        text = ' '.join(parser.text.get(node['id'], []))
        if not text:
            continue
        part, chapter = _hierarchy(ancestors)
        provisions.append({
            'provision_type': provision_type,
            'number': _clean_number(node.get('num')) or node.get('id', ''),
            'heading': node.get('heading') or '', 'path': path_value,
            'parent_path': parent_path, 'part': part, 'chapter': chapter,
            'text': text, 'ordinal': len(provisions) + 1,
        })
    minimum = max(1, int(len(nodes) * 0.8))
    if len(provisions) < minimum:
        raise ValueError(
            f"{title} yielded {len(provisions)} of {len(nodes)} addressable TOC nodes; "
            "the Kenya Law page structure may have changed"
        )
    return spec, provisions