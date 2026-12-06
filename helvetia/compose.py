from __future__ import annotations
import argparse
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
import os
import tempfile
from pathlib import Path
import re
import sys
from babel.numbers import format_currency
from babel.dates import format_date
from lxml import etree
from weasyprint import HTML

TEMPLATES = Path(__file__).parent / 'templates'
LABELS = json.loads((TEMPLATES / 'labels.json').read_text(encoding='utf-8'))
RELEASE = '1.1.0'

def read_bounded(path: Path, limit: int) -> bytes:
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('input too large')
    return data


def parse(data: bytes):
    if len(data) > 2_000_000:
        raise ValueError('input too large')
    root = etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))
    if root.getroottree().docinfo.doctype:
        raise ValueError('DTD prohibited')
    etree.XMLSchema(etree.parse(str(TEMPLATES / 'statement.xsd'))).assertValid(root)
    return root

def money(value: str) -> Decimal:
    value = value.strip()
    if not re.fullmatch(r'[+-]?[0-9]{1,12}(?:\.[0-9]{1,2})?', value):
        raise ValueError('amount must have at most 12 integer and two fractional digits')
    return Decimal(value)

def identifier(value: str) -> str:
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,47}', value):
        raise ValueError('invalid identifier')
    return value

def view(data: bytes, locale: str):
    if locale not in LABELS:
        raise ValueError('unsupported locale')
    root = parse(data)
    currency = root.get('currency')
    if currency not in ('CHF', 'EUR'):
        raise ValueError('unsupported currency')
    start, end = (date.fromisoformat(root.get(k)) for k in ('from','to'))
    if start > end:
        raise ValueError('invalid period')
    opening, closing = (money(root.findtext(k)) for k in ('opening','closing'))
    rows = []
    seen = set()
    for t in root.findall('transaction'):
        key = identifier(t.get('id'))
        day = date.fromisoformat(t.findtext('date'))
        amount = money(t.findtext('signedAmount'))
        if key in seen or not start <= day <= end:
            raise ValueError('duplicate transaction or out-of-period date')
        seen.add(key)
        rows.append((day, key, amount))
    if opening + sum((a for _,_,a in rows), Decimal(0)) != closing:
        raise ValueError('balance mismatch')
    def fmt(a): return format_currency(a, currency, locale=locale)
    def dt(d): return format_date(d, format='medium', locale=locale)
    v = etree.Element('statement', locale=locale, release=RELEASE, reference=identifier(root.get('statementId')), account=identifier(root.get('account')), period=f'{dt(start)} – {dt(end)}', opening=fmt(opening), closing=fmt(closing))
    labels = etree.SubElement(v,'labels')
    for k,val in LABELS[locale].items(): etree.SubElement(labels,k).text=val
    for day,key,amount in sorted(rows):
        etree.SubElement(v,'row',date=dt(day),id=key,amount=fmt(amount))
    return v

def transform(v, kind):
    stylesheet = etree.parse(str(TEMPLATES / f'{kind}.xsl'))
    xslt = etree.XSLT(stylesheet, access_control=etree.XSLTAccessControl.DENY_ALL)
    return bytes(xslt(v))

def blocked_url(*args, **kwargs):
    raise ValueError('external resources prohibited')

def compose(data: bytes, locale: str, out: Path, *, pdf=True):
    v = view(data,locale)
    html, fo = (transform(v,k) for k in ('statement-html','statement-fo'))
    artifacts={'statement.html':html,'statement.fo':fo}
    if pdf:
        artifacts['statement.pdf']=HTML(string=html.decode('utf-8'),url_fetcher=blocked_url).write_pdf()
    manifest={'template_release':RELEASE,'template_hashes':{p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(TEMPLATES.iterdir()) if p.is_file() and not p.name.startswith('loan')},'locale':locale,'source_sha256':sha256(data).hexdigest(),'transaction_count':len(v.findall('row')),'renderer':'WeasyPrint (HTML/CSS)' if pdf else 'none','artifacts':{k:sha256(b).hexdigest() for k,b in artifacts.items()}}
    publish(out, artifacts, manifest)
    return manifest


def publish(out: Path, artifacts: dict[str, bytes], manifest: dict):
    """Publish with an exclusive writer lock and a manifest-last commit marker.

    Staging and publication share a filesystem. An interrupted writer may leave
    an incomplete directory with a lock, but verification refuses that directory.
    Recovery is explicit: discard it and compose into a fresh directory.
    """
    out.mkdir(parents=True, exist_ok=True)
    lock = out / '.compose.lock'
    try:
        lock.touch(exist_ok=False)
    except FileExistsError as exc:
        raise ValueError('output directory already locked') from exc
    published = []
    try:
        if any(path != lock for path in out.iterdir()):
            raise ValueError('use a fresh output directory')
        with tempfile.TemporaryDirectory(prefix='.stage-', dir=out) as directory:
            stage = Path(directory)
            files = dict(artifacts)
            files['manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode('utf-8')
            for name, data in files.items():
                with (stage / name).open('xb') as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
            # Hard links fail rather than overwrite existing destinations.
            for name in files:
                destination = out / name
                os.link(stage / name, destination)
                published.append(destination)
    except BaseException:
        for path in reversed(published):
            path.unlink(missing_ok=True)
        raise
    finally:
        lock.unlink(missing_ok=True)


def verify(out: Path) -> dict:
    """Validate a committed release and reject extra, missing or tampered artifacts."""
    if (out / '.compose.lock').exists():
        raise ValueError('release has an active or interrupted writer')
    manifest_path = out / 'manifest.json'
    if manifest_path.is_symlink() or manifest_path.stat().st_size > 65536:
        raise ValueError('invalid manifest')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if not isinstance(manifest, dict):
        raise ValueError('invalid manifest')
    expected = manifest.get('artifacts')
    family = manifest.get('document_type', 'statement')
    if family not in ('statement', 'loan'):
        raise ValueError('unknown document type')
    required = {f'{family}.html', f'{family}.fo'}
    if not isinstance(expected, dict) or set(expected) not in (required, required | {f'{family}.pdf'}):
        raise ValueError('invalid manifest artifact list')
    if {p.name for p in out.iterdir()} != set(expected) | {'manifest.json'}:
        raise ValueError('unexpected or missing release file')
    for name, checksum in expected.items():
        path = out / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 50_000_000:
            raise ValueError(f'invalid artifact: {name}')
        if not isinstance(checksum, str) or not re.fullmatch('[a-f0-9]{64}', checksum):
            raise ValueError('invalid checksum')
        with path.open('rb') as stream:
            from hashlib import file_digest
            actual = file_digest(stream, 'sha256').hexdigest()
        if actual != checksum:
            raise ValueError(f'artifact digest mismatch: {name}')
    return manifest

def main():
    p=argparse.ArgumentParser(description='Compose a localized statement from LedgerBridge canonical XML')
    p.add_argument('source',type=Path); p.add_argument('--locale',choices=LABELS,default='en_CH'); p.add_argument('--out',type=Path,required=True); p.add_argument('--no-pdf',action='store_true')
    a=p.parse_args()
    try:
        print(json.dumps(compose(read_bounded(a.source, 2_000_000),a.locale,a.out,pdf=not a.no_pdf),indent=2))
    except (ValueError,OSError,etree.Error) as e:
        print(f'Composition rejected: {type(e).__name__}',file=sys.stderr); return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
