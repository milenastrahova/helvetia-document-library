"""Illustrative equal-principal loan composition, not a credit pricing engine."""
from __future__ import annotations

import argparse
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from babel.dates import format_date
from babel.numbers import format_currency, format_percent
from lxml import etree
from weasyprint import HTML

from .compose import TEMPLATES, blocked_url, identifier, money, publish, transform, read_bounded

RELEASE = '1.0.0'
LABELS = json.loads((TEMPLATES / 'loan-labels.json').read_text(encoding='utf-8'))


@dataclass(frozen=True)
class Loan:
    reference: str
    currency: str
    principal_cents: int
    annual_rate_bps: int
    months: int
    first_due: date


@dataclass(frozen=True)
class Installment:
    number: int
    due: date
    principal: int
    interest: int
    remaining: int

    @property
    def payment(self) -> int:
        return self.principal + self.interest


def parse_loan(data: bytes) -> Loan:
    if len(data) > 16_384:
        raise ValueError('input too large')
    root = etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))
    if root.getroottree().docinfo.doctype:
        raise ValueError('DTD prohibited')
    etree.XMLSchema(etree.parse(str(TEMPLATES / 'loan.xsd'))).assertValid(root)
    principal = int(money(root.get('principal')) * 100)
    months = int(root.get('months'))
    rate = int(root.get('annualRateBps'))
    first = root.get('firstDue')
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', first):
        raise ValueError('calendar date required')
    due = date.fromisoformat(first)
    if not months <= principal <= 100_000_000_00:
        raise ValueError('principal must cover each monthly cent and be at most 100 million')
    if due.year + (due.month - 1 + months - 1) // 12 > 9999:
        raise ValueError('schedule exceeds calendar range')
    return Loan(identifier(root.get('reference')), root.get('currency'), principal, rate, months, due)


def due_date(anchor: date, offset: int) -> date:
    year, month = divmod(anchor.year * 12 + anchor.month - 1 + offset, 12)
    last = monthrange(year, month + 1)[1]
    return date(year, month + 1, min(anchor.day, last))


def schedule(loan: Loan) -> tuple[Installment, ...]:
    """Distribute remainder cents across the earliest installments.

    Monthly interest = opening cents * annual basis points / 120000.
    Integer half-up rounding is exact for nonnegative amounts.
    """
    base, remainder = divmod(loan.principal_cents, loan.months)
    balance = loan.principal_cents
    rows = []
    for i in range(loan.months):
        principal = base + int(i < remainder)
        interest = (balance * loan.annual_rate_bps + 60_000) // 120_000
        balance -= principal
        rows.append(Installment(i + 1, due_date(loan.first_due, i), principal, interest, balance))
    return tuple(rows)


def loan_view(loan: Loan, locale: str):
    if locale not in LABELS:
        raise ValueError('unsupported locale')
    rows = schedule(loan)

    def fmt(cents: int) -> str:
        return format_currency(Decimal(cents) / 100, loan.currency, locale=locale)

    total_interest = sum(row.interest for row in rows)
    root = etree.Element('loanSchedule', locale=locale, reference=loan.reference, currency=loan.currency,
                         principal=fmt(loan.principal_cents), rate=format_percent(Decimal(loan.annual_rate_bps) / 10000, format='#,##0.00%', locale=locale),
                         term=str(loan.months), interest=fmt(total_interest), total=fmt(loan.principal_cents + total_interest))
    labels = etree.SubElement(root, 'labels')
    for key, value in LABELS[locale].items():
        etree.SubElement(labels, key).text = value
    for row in rows:
        etree.SubElement(root, 'row', number=str(row.number), date=format_date(row.due, format='short', locale=locale),
                         capital=fmt(row.principal), charge=fmt(row.interest), payment=fmt(row.payment), balance=fmt(row.remaining))
    return root


def compose_loan(data: bytes, locale: str, out: Path, *, pdf: bool = True) -> dict:
    loan = parse_loan(data)
    v = loan_view(loan, locale)
    artifacts = {f'loan.{ext}': transform(v, f'loan-{ext}') for ext in ('html', 'fo')}
    if pdf:
        artifacts['loan.pdf'] = HTML(string=artifacts['loan.html'].decode('utf-8'), url_fetcher=blocked_url).write_pdf()
    manifest = {'document_type': 'loan', 'template_release': RELEASE, 'locale': locale,
                'source_sha256': sha256(data).hexdigest(), 'installment_count': loan.months,
                'renderer': 'WeasyPrint (HTML/CSS)' if pdf else 'none',
                'template_hashes': {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(TEMPLATES.glob('loan*'))},
                'artifacts': {name: sha256(content).hexdigest() for name, content in artifacts.items()}}
    publish(out, artifacts, manifest)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--locale', choices=LABELS, default='en_CH')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--no-pdf', action='store_true')
    args = parser.parse_args()
    try:
        print(json.dumps(compose_loan(read_bounded(args.source, 16_384), args.locale, args.out, pdf=not args.no_pdf), indent=2))
    except (ValueError, OSError, etree.Error) as exc:
        print(f'Composition rejected: {type(exc).__name__}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
