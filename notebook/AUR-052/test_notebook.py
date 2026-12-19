import json
import tempfile
import unittest
from pathlib import Path

import execute_notebook as runner


class NotebookRunnerTests(unittest.TestCase):
    def test_runs_notebook_source_from_clean_shared_namespace(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as work:
            path = Path(work) / 'source.ipynb'
            doc = {'nbformat': 4, 'nbformat_minor': 5, 'metadata': {}, 'cells': [
                {'id': 'set', 'cell_type': 'code', 'metadata': {}, 'source': 'value = 41\n',
                 'execution_count': None, 'outputs': []},
                {'id': 'check', 'cell_type': 'code', 'metadata': {}, 'source': ['print(value + 1)\n'],
                 'execution_count': None, 'outputs': []},
            ]}
            path.write_text(json.dumps(doc))
            out = runner.execute(path)
            self.assertEqual([c['execution_count'] for c in out['cells']], [1, 2])
            self.assertEqual(''.join(out['cells'][1]['outputs'][0]['text']), '42\n')
            self.assertEqual(json.loads(path.read_text()), doc)

    def test_rejects_cached_output(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as work:
            path = Path(work) / 'source.ipynb'
            path.write_text(json.dumps({'nbformat': 4, 'cells': [
                {'cell_type': 'code', 'source': 'raise AssertionError("must not run")',
                 'execution_count': 1, 'outputs': []}]}))
            with self.assertRaisesRegex(ValueError, 'cached'):
                runner.execute(path)
