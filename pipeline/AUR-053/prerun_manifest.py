"""Pin every label-blind pre-run artifact consumed by run_all.py (SHA-256), so the single run can verify
that nothing changed between preparation and execution. Writes prerun/PRERUN_MANIFEST.json."""
import json

import common as c

files = sorted(p for p in (c.HERE / 'prerun').rglob('*') if p.is_file() and p.name != 'PRERUN_MANIFEST.json')
man = {'created_utc_note': 'label-blind preparation; no label had been read', 'files':
       {str(p.relative_to(c.HERE)): c.sha256_file(p) for p in files}}
c.need(not c.labels_module_loaded(), 'labels module loaded')
(c.HERE / 'prerun/PRERUN_MANIFEST.json').write_text(json.dumps(man, indent=1, sort_keys=True) + '\n')
print(len(man['files']), 'files pinned')
