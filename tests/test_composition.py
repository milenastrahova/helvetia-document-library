from pathlib import Path
import tempfile
import unittest
from decimal import Decimal
import fitz
from lxml import etree
from helvetia.compose import compose, view, transform, LABELS, verify

SOURCE=Path('examples/statement.xml').read_bytes()
FO={'fo':'http://www.w3.org/1999/XSL/Format'}

def long_statement(n=95):
    r=etree.fromstring(SOURCE)
    for t in r.findall('transaction'): r.remove(t)
    r.find('closing').text=str(Decimal(r.findtext('opening'))+n)
    for i in range(n):
        t=etree.SubElement(r,'transaction',id=f'TX-LONG-{i:04d}'); etree.SubElement(t,'date').text='2026-11-15'; etree.SubElement(t,'signedAmount').text='1.00'
    return etree.tostring(r)

class CompositionTests(unittest.TestCase):
    def test_locales(self):
        for locale, labels in LABELS.items():
            with self.subTest(locale=locale), tempfile.TemporaryDirectory() as d:
                m=compose(SOURCE,locale,Path(d)); self.assertEqual(m['transaction_count'],3)
                with fitz.open(Path(d)/'statement.pdf') as pdf:
                    text=' '.join(p.get_text() for p in pdf); self.assertIn(labels['title'],text); self.assertIn('TX-003',text); self.assertEqual(len(pdf),1)
    def test_long_document(self):
        with tempfile.TemporaryDirectory() as d:
            compose(long_statement(), 'de_CH',Path(d))
            with fitz.open(Path(d)/'statement.pdf') as pdf:
                self.assertGreater(len(pdf),1)
                text=' '.join(p.get_text() for p in pdf)
                for i in range(95): self.assertEqual(text.count(f'TX-LONG-{i:04d}'),1)
                for p in pdf: self.assertIn('Buchungsdatum',p.get_text())
    def test_fo_structure(self):
        doc=etree.fromstring(transform(view(SOURCE,'fr_CH'),'statement-fo'))
        self.assertEqual(len(doc.xpath('//fo:table-body/fo:table-row',namespaces=FO)),3)
        self.assertEqual(len(doc.xpath('//fo:page-number-citation-last',namespaces=FO)),1)
    def test_balance(self):
        with self.assertRaises(ValueError): view(SOURCE.replace(b'1225.10',b'1225.11'),'en_CH')
    def test_invalid_locale(self):
        with self.assertRaises(ValueError): view(SOURCE,'xx')
    def test_dtd(self):
        with self.assertRaises(ValueError): view(b'<!DOCTYPE documentData>'+SOURCE.split(b'?>',1)[1],'en_CH')
    def test_date_range(self):
        with self.assertRaises(ValueError): view(SOURCE.replace(b'2026-11-20',b'2026-12-20'),'en_CH')
    def test_currency(self):
        with self.assertRaises((ValueError, etree.DocumentInvalid)): view(SOURCE.replace(b'CHF',b'USD'),'en_CH')
    def test_precision(self):
        with self.assertRaises((ValueError, etree.DocumentInvalid)): view(SOURCE.replace(b'350.00',b'350.001'),'en_CH')
    def test_duplicate(self):
        with self.assertRaises(ValueError): view(SOURCE.replace(b'TX-002',b'TX-001'),'en_CH')
    def test_empty(self):
        v=view(long_statement(0),'it_CH'); self.assertIn(LABELS['it_CH']['empty'],transform(v,'statement-html').decode())
    def test_reject_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            compose(SOURCE,'en_CH',Path(d),pdf=False)
            with self.assertRaises(ValueError): compose(SOURCE,'en_CH',Path(d),pdf=False)
    def test_invalid_schema(self):
        with self.assertRaises(etree.DocumentInvalid): view(SOURCE.replace(b'<opening>1000.00</opening>',b''),'en_CH')

    def test_manifest_verification_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            manifest = compose(SOURCE, 'en_CH', out, pdf=False)
            self.assertEqual(verify(out), manifest)
            (out / 'statement.fo').write_bytes(b'tampered')
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                verify(out)

    def test_locked_release_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / '.compose.lock').touch()
            with self.assertRaisesRegex(ValueError, 'locked'):
                compose(SOURCE, 'en_CH', out, pdf=False)
            with self.assertRaisesRegex(ValueError, 'interrupted'):
                verify(out)

    def test_publication_failure_rolls_back(self):
        from unittest.mock import patch
        import os
        real_link = os.link
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            def fail_second(source, dest):
                if Path(dest).name == 'statement.fo':
                    raise OSError('simulated disk failure')
                real_link(source, dest)
            with patch('helvetia.compose.os.link', side_effect=fail_second), self.assertRaises(OSError):
                compose(SOURCE, 'en_CH', out, pdf=False)
            self.assertEqual(list(out.iterdir()), [])

    def test_extra_file_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            compose(SOURCE, 'en_CH', out, pdf=False)
            (out / 'untracked.txt').touch()
            with self.assertRaisesRegex(ValueError, 'unexpected'):
                verify(out)

    def test_concurrent_publication(self):
        from concurrent.futures import ThreadPoolExecutor
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            def publish_once(_):
                try:
                    compose(SOURCE, 'en_CH', out, pdf=False)
                    return True
                except ValueError:
                    return False
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(sum(pool.map(publish_once, range(4))), 1)
            verify(out)
