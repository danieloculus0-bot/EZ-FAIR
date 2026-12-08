"""Read-only capability discovery and candidate extraction for EZ-FAIR."""
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
import sys

_MANIFEST_JSON = "{\n  \"contract\": \"axiom-capability/1\",\n  \"program\": {\n    \"id\": \"ez-fair\",\n    \"name\": \"EZ-FAIR\",\n    \"version\": \"0.2.0b1\"\n  },\n  \"transports\": [\n    {\n      \"kind\": \"cli\",\n      \"command\": \"python -m ezfair_capabilities --capabilities\",\n      \"stdout\": \"this manifest\"\n    },\n    {\n      \"kind\": \"cli\",\n      \"command\": \"python -m ezfair_capabilities\",\n      \"stdin\": \"request JSON\",\n      \"stdout\": \"receipt JSON with ok; exit 0 success, 2 error\"\n    }\n  ],\n  \"request_envelope\": {\n    \"version\": 1,\n    \"operation\": \"extract_candidates\",\n    \"pdf_path\": \"caller-selected local PDF file\",\n    \"enable_ocr\": \"optional bool; false by default\"\n  },\n  \"units\": {\n    \"linear\": \"source drawing units; no unit conversion\",\n    \"angular\": \"degrees\",\n    \"rect\": \"PDF points\",\n    \"page_index\": \"zero-based index\"\n  },\n  \"effects\": {\n    \"read\": \"Read local PDF and return candidate rows; no output files or inspection approval\"\n  },\n  \"operations\": [\n    {\n      \"id\": \"extract_candidates\",\n      \"summary\": \"Extract native PDF, optional OCR, tolerance and GD&T candidates using the desktop's hybrid engine\",\n      \"category\": \"inspection\",\n      \"effect\": \"read\",\n      \"inputs\": {\n        \"pdf_path\": \"local PDF, maximum 64 MiB\",\n        \"enable_ocr\": \"bool; false by default; true requires configured local OCR\"\n      },\n      \"receipt\": [\n        \"source_sha256\",\n        \"candidate_count\",\n        \"characteristics\",\n        \"review_required\",\n        \"ocr_requested\",\n        \"limitations\"\n      ],\n      \"status\": \"experimental\",\n      \"requires\": \"Human review required; no released inspection plan or conformance decision\"\n    }\n  ]\n}"


def manifest():
    return json.loads(_MANIFEST_JSON)


def _digest(path):
    h = hashlib.sha256()
    size = 0
    with path.open('rb') as stream:
        while True:
            block = stream.read(1024 * 1024)
            if not block:
                break
            size += len(block)
            if size > 64 * 1024 * 1024:
                raise ValueError('PDF exceeds 64 MiB')
            h.update(block)
    return h.hexdigest()


def execute(request):
    if not isinstance(request, dict) or not {'version','operation','pdf_path'} <= request.keys() or set(request) - {'version','operation','pdf_path','enable_ocr'}:
        raise ValueError('Invalid request envelope')
    if type(request['version']) is not int or request['version'] != 1 or request['operation'] != 'extract_candidates':
        raise ValueError('Unsupported version or operation')
    ocr = request.get('enable_ocr', False)
    if type(ocr) is not bool or not isinstance(request['pdf_path'], str):
        raise ValueError('Expected PDF path string and boolean OCR option')
    path = Path(request['pdf_path'])
    if not path.is_file() or path.suffix.lower() != '.pdf':
        raise ValueError('Existing PDF file required')
    before = _digest(path)
    from ez_fair_enhancements import ExtractionSettings, extract_pdf_dimensions_enhanced
    settings = ExtractionSettings(auto_detect_title_block=True, enable_ocr_fallback=ocr)
    rows = [asdict(row) for row in extract_pdf_dimensions_enhanced(path, settings)]
    if _digest(path) != before:
        raise ValueError('Source PDF changed during extraction')
    return {'source_sha256':before, 'candidate_count':len(rows), 'characteristics':rows,
            'review_required':True, 'ocr_requested':ocr,
            'limitations':'Extraction candidates only; tolerances and units require drawing review. OCR requested does not establish OCR success.'}


def main():
    if sys.argv[1:] == ['--capabilities']:
        print(json.dumps(manifest(), sort_keys=True))
        return 0
    try:
        if sys.argv[1:]:
            raise ValueError('Unexpected arguments')
        raw = sys.stdin.buffer.read(1000001)
        if len(raw) > 1000000:
            raise ValueError('Request exceeds 1 MB')
        payload = json.dumps({'ok':True, **execute(json.loads(raw))}, allow_nan=False)
    except (ValueError, TypeError, OSError, RuntimeError, KeyError, UnicodeError) as exc:
        print(json.dumps({'ok':False,'error':str(exc)}))
        return 2
    print(payload)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
