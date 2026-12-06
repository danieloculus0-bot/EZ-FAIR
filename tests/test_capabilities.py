import hashlib
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

from ezfair_capabilities import manifest, execute


class CapabilityTests(unittest.TestCase):
    def test_actual_pdf_extraction_and_discovery(self):
        import pymupdf as fitz
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / 'synthetic.pdf'
            with fitz.open() as doc:
                page = doc.new_page(width=792, height=612)
                page.insert_text((100,120), '17.000', fontsize=12)
                page.insert_text((500,566), 'THREE PLACE DECIMAL 0.005', fontsize=10)
                doc.save(pdf)
            original = pdf.read_bytes()
            req = {'version':1,'operation':'extract_candidates','pdf_path':str(pdf),'enable_ocr':False}
            receipt = execute(req)
            m = manifest()
            self.assertEqual(m['contract'], 'axiom-capability/1')
            self.assertTrue(set(m['operations'][0]['receipt']) <= receipt.keys())
            self.assertEqual(receipt['source_sha256'], hashlib.sha256(original).hexdigest())
            self.assertTrue(receipt['review_required'])
            self.assertEqual(pdf.read_bytes(), original)
            self.assertEqual(list(Path(tmp).iterdir()), [pdf])
            self.assertEqual(receipt['candidate_count'], len(receipt['characteristics']))
            self.assertTrue(any(abs(c['nominal']-17)<1e-8 for c in receipt['characteristics']))
            out = subprocess.check_output([sys.executable,'-m','ezfair_capabilities'],input=json.dumps(req),text=True)
            self.assertTrue(json.loads(out)['ok'])
            with self.assertRaises(ValueError):
                execute({**req,'operation':'approve'})
        self.assertEqual(json.loads(subprocess.check_output([sys.executable,'-m','ezfair_capabilities','--capabilities'],text=True)), manifest())
