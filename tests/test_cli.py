import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase


class CliTests(TestCase):
    def test_english_defaults(self):
        with TemporaryDirectory() as tmp:
            for module, name in [('compose', 'statement'), ('loan', 'loan')]:
                with self.subTest(module=module):
                    out = Path(tmp) / name
                    subprocess.run([sys.executable, '-m', 'helvetia.' + module, 'examples/' + name + '.xml', '--out', str(out), '--no-pdf'], check=True, capture_output=True)
                    manifest = json.loads((out / 'manifest.json').read_text())
                    self.assertEqual(manifest['locale'], 'en_CH')

    def test_oversized_input_rejected_without_output(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'large.xml'
            source.write_bytes(b'x' * 2_000_001)
            for module in ('compose', 'loan'):
                with self.subTest(module=module):
                    out = Path(tmp) / module
                    run = subprocess.run([sys.executable, '-m', 'helvetia.' + module, str(source), '--out', str(out), '--no-pdf'], capture_output=True)
                    self.assertEqual(run.returncode, 1)
                    self.assertFalse(out.exists())
