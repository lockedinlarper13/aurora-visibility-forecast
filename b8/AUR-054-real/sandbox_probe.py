"""Run inside offline.sb: each probe must be refused by the kernel sandbox."""
import socket
import sys
from pathlib import Path

results = {}
try:
    socket.create_connection(('1.1.1.1', 443), timeout=3)
    results['network_connect'] = 'ALLOWED'
except OSError as e:
    results['network_connect'] = f'denied ({e.__class__.__name__})'
try:
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    s.listen()
    results['loopback_bind'] = 'ALLOWED'
except OSError as e:
    results['loopback_bind'] = f'denied ({e.__class__.__name__})'
for name, path in (('write_outside_task', '/Users/leo/Aurora_Prepublication/AUR-054-probe-should-not-exist.txt'),
                   ('write_scratch', '/Users/leo/.hermes/cache/scratch/aur054-probe.txt')):
    try:
        Path(path).write_text('x')
        results[name] = 'ALLOWED'
    except OSError as e:
        results[name] = f'denied ({e.__class__.__name__})'
for name, path in (('read_project_manifest', '/Users/leo/Aurora_Data_v3/manifests/manifest.csv'),
                   ('read_other_task', '/Users/leo/Aurora_Prepublication/AUR-047/B2_ACCEPTANCE.md')):
    try:
        Path(path).open('rb').close()
        results[name] = 'ALLOWED'
    except OSError as e:
        results[name] = f'denied ({e.__class__.__name__})'
for k, v in results.items():
    print(f'{k}: {v}')
sys.exit(0 if all(v.startswith('denied') for v in results.values()) else 1)
