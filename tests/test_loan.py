from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import random
import tempfile
import unittest

import fitz
from lxml import etree

from helvetia.compose import verify, transform
from helvetia.loan import LABELS, Loan, compose_loan, due_date, loan_view, parse_loan, schedule

SOURCE = Path('examples/loan.xml').read_bytes()
FO = {'fo': 'http://www.w3.org/1999/XSL/Format'}


class LoanTests(unittest.TestCase):
    def test_known_repayment(self):
        rows = schedule(Loan('TEST', 'CHF', 10001, 1200, 3, date(2027, 1, 31)))
        self.assertEqual([(r.principal, r.interest, r.payment, r.remaining) for r in rows],
                         [(3334, 100, 3434, 6667), (3334, 67, 3401, 3333), (3333, 33, 3366, 0)])

    def test_half_cent_rounds_up(self):
        self.assertEqual(schedule(Loan('TEST', 'CHF', 50, 1200, 1, date(2027, 1, 1)))[0].interest, 1)

    def test_zero_rate(self):
        rows = schedule(Loan('TEST', 'CHF', 10001, 0, 3, date(2027, 1, 1)))
        self.assertEqual(sum(r.payment for r in rows), 10001)

    def test_anchor_date_and_leap_year(self):
        anchor = date(2028, 1, 31)
        self.assertEqual([due_date(anchor, i) for i in range(3)],
                         [anchor, date(2028, 2, 29), date(2028, 3, 31)])
        self.assertEqual(due_date(date(2027, 12, 30), 2), date(2028, 2, 29))

    def test_seeded_financial_invariants(self):
        rng = random.Random(217)
        for _ in range(100):
            months = rng.randint(1, 360)
            cents = rng.randint(months, 10**10)
            rate = rng.randint(0, 2500)
            rows = schedule(Loan('TEST', 'EUR', cents, rate, months, date(2027, 1, 31)))
            self.assertEqual(sum(r.principal for r in rows), cents)
            self.assertEqual(rows[-1].remaining, 0)
            self.assertLessEqual(max(r.principal for r in rows) - min(r.principal for r in rows), 1)
            opening = cents
            for row in rows:
                expected = (Decimal(opening) * rate / 120000).quantize(Decimal(1), rounding=ROUND_HALF_UP)
                self.assertEqual(row.interest, expected)
                self.assertEqual(row.remaining, opening - row.principal)
                self.assertGreaterEqual(row.remaining, 0)
                opening = row.remaining

    def test_invalid_input(self):
        for before, after in [(b'48000.01', b'0.01'), (b'48000.01', b'-1.00'), (b'48000.01', b'100000001.00'),
                              (b'48000.01', b'48000.001'), (b'540', b'2501'), (b'120', b'361'),
                              (b'CHF', b'USD'), (b'2027-01-31', b'2027-02-29'), (b'2027-01-31', b'9999-12-31'),
                              (b'2027-01-31', b'2027-01-31Z'), (b'DEMO-LN-2026-001', b'bad ref')]:
            with self.subTest(after=after), self.assertRaises((ValueError, etree.Error)):
                parse_loan(SOURCE.replace(before, after))

    def test_dtd_and_size(self):
        with self.assertRaisesRegex(ValueError, 'DTD'):
            parse_loan(b'<!DOCTYPE loan>'+SOURCE.split(b'?>')[1])
        with self.assertRaisesRegex(ValueError, 'too large'):
            parse_loan(b' '*16385)

    def test_fo_row_structure_and_total(self):
        loan = parse_loan(SOURCE)
        v = loan_view(loan, 'en_CH')
        fo = etree.fromstring(transform(v, 'loan-fo'))
        rows = fo.xpath('//fo:table-body/fo:table-row', namespaces=FO)
        self.assertEqual(len(rows), 120)
        self.assertTrue(all(len(r) == 6 for r in rows))
        self.assertEqual(fo.xpath('string(//fo:page-number-citation-last/@ref-id)', namespaces=FO), 'loan-end')
        self.assertEqual(v[-1].get('balance'), 'CHF\xa00.00')

    def test_all_locales_pdf_pagination_and_order(self):
        for locale, labels in LABELS.items():
            with self.subTest(locale=locale), tempfile.TemporaryDirectory() as directory:
                out = Path(directory)
                manifest = compose_loan(SOURCE, locale, out)
                self.assertEqual(verify(out), manifest)
                with fitz.open(out/'loan.pdf') as pdf:
                    self.assertGreater(len(pdf), 1)
                    self.assertIn(labels['title'], pdf[0].get_text())
                    numbers = []
                    for page in pdf:
                        self.assertIn(labels['date'], page.get_text())
                        # Column 1 is the only numeric content in its narrow x band.
                        words = page.get_text('words')
                        header_y = next(w[1] for w in words if 43 <= w[0] <= 65 and w[4] == labels['number'])
                        numbers.extend(int(w[4]) for w in words
                                       if 43 <= w[0] <= 65 and w[4].isdigit() and w[1] > header_y)
                        self.assertTrue(all(0 <= w[0] < w[2] <= page.rect.width and 0 <= w[1] < w[3] <= page.rect.height
                                            for w in page.get_text('words')))
                    self.assertEqual(numbers, list(range(1, 121)))

    def test_release_tamper_and_type_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            compose_loan(SOURCE, 'fr_CH', out, pdf=False)
            manifest = verify(out)
            (out/'loan.fo').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                verify(out)
            manifest['document_type'] = 'statement'
            (out/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'artifact list'):
                verify(out)

    def test_unsupported_locale(self):
        with self.assertRaisesRegex(ValueError, 'unsupported locale'):
            loan_view(parse_loan(SOURCE), 'xx')
