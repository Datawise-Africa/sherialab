from pathlib import Path

from apps.chatbot.ingest.kenya_law import (
    DiscoveredSource, KenyaLawClient, infer_instrument_type,
    read_manifest, write_manifest,
)
from apps.chatbot.ingest.legislation_html import parse_legislation_html


def test_instrument_type_inference_covers_primary_and_subsidiary_legislation():
    assert infer_instrument_type('Evidence Act', '/akn/ke/act/1980/46') == 'act'
    assert infer_instrument_type('Penal Code', '/akn/ke/act/1930/10') == 'code'
    assert infer_instrument_type('Civil Procedure Rules', '/akn/ke/act/ln/2010/151') == 'rules'
    assert infer_instrument_type('Data Protection Regulations', '/akn/ke/act/ln/2021/263') == 'regulations'


def test_manifest_round_trip(tmp_path):
    source = DiscoveredSource(
        source_id='evidence-act-example', title='Evidence Act',
        work_uri='/akn/ke/act/1980/46',
        expression_uri='/akn/ke/act/1980/46/eng@2022-12-31',
        expression_date='2022-12-31', instrument_type='act',
        web_url='https://new.kenyalaw.org/akn/ke/act/1980/46/eng@2022-12-31',
        html_url='https://new.kenyalaw.org/akn/ke/act/1980/46/eng@2022-12-31',
        pdf_url='https://new.kenyalaw.org/akn/ke/act/1980/46/eng@2022-12-31/source.pdf',
    )
    path = tmp_path / 'manifest.json'
    write_manifest(path, [source], discovery_url='https://new.kenyalaw.org/legislation/')
    assert read_manifest(path) == [source]


def test_structured_html_preserves_order_rule_address(tmp_path):
    html = '''<!doctype html><html><head><title>Example Rules - Kenya Law</title></head>
    <body><la-akoma-ntoso frbr-expression-uri="/akn/ke/act/ln/2024/1/eng@2024-01-01">
    <script id="akn_toc_json" type="application/json">[
      {"type":"subpart","id":"order_1","heading":"ORDER 1 - GENERAL","children":[
       {"type":"section","id":"order_1__sec_1","num":"1.",
        "heading":"Application [Order 1, rule 1]","children":[]}]}
    ]</script><section id="order_1__sec_1"><h3>1. Application</h3>
    <p>These Rules apply to every proceeding.</p></section></la-akoma-ntoso></body></html>'''
    path = tmp_path / 'rules.html'
    path.write_text(html, encoding='utf-8')
    spec, provisions = parse_legislation_html(path)
    assert spec.instrument_type == 'rules'
    assert provisions[0]['path'] == 'order:1/rule:1'
    assert 'every proceeding' in provisions[0]['text']


def test_download_rejects_non_pdf_without_installing(tmp_path, monkeypatch):
    class Response:
        def read(self, size=-1):
            if getattr(self, 'done', False):
                return b''
            self.done = True
            return b'<html>blocked</html>'
        def close(self):
            pass

    client = KenyaLawClient(min_interval=0)
    monkeypatch.setattr(client, 'fetch', lambda *args, **kwargs: Response())
    destination = tmp_path / 'instrument.pdf'
    try:
        client.download('https://new.kenyalaw.org/example', destination,
                        expected_format='pdf')
    except ValueError:
        pass
    else:
        raise AssertionError('non-PDF response should fail validation')
    assert not destination.exists()