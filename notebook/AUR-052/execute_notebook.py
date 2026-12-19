"""Execute plain Python notebook cells without opening a kernel socket."""
import argparse
import contextlib
import io
import json
import sys
from pathlib import Path


class Tee(io.StringIO):
    def __init__(self, live):
        super().__init__()
        self.live = live

    def write(self, text):
        self.live.write(text)
        self.live.flush()
        return super().write(text)


def execute(source):
    doc = json.loads(source.read_text(encoding='utf-8'))
    if doc['nbformat'] != 4:
        raise ValueError('expected nbformat 4')
    cells = [c for c in doc['cells'] if c['cell_type'] == 'code']
    if any(c['execution_count'] is not None or c['outputs'] for c in cells):
        raise ValueError('refusing notebook with cached execution')
    ns = {'__name__': '__main__'}
    for index, cell in enumerate(cells, 1):
        text = ''.join(cell['source'])
        print(f'=== cell {index}/{len(cells)} ===', flush=True)
        buffers = {'stdout': Tee(sys.stdout), 'stderr': Tee(sys.stderr)}
        with contextlib.redirect_stdout(buffers['stdout']), contextlib.redirect_stderr(buffers['stderr']):
            exec(compile(text, f'{source.name}:cell-{index}', 'exec'), ns)
        cell['execution_count'] = index
        cell['outputs'] = [{'output_type': 'stream', 'name': name, 'text': buf.getvalue().splitlines(keepends=True)}
                           for name, buf in buffers.items() if buf.getvalue()]
    return doc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    target = Path('AUR-052.executed.ipynb')
    if target.exists():
        raise FileExistsError(target)
    doc = execute(Path('AUR-052.fixture.ipynb'))
    with target.open('x', encoding='utf-8') as stream:
        json.dump(doc, stream, indent=1, ensure_ascii=False, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    main()
