"""Run inside offline.sb: every probe must be refused by the kernel sandbox.
Usage: python -B sandbox_probe_b8.py RUN_DIR"""
import socket
import sys
from pathlib import Path

run = Path(sys.argv[1])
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
for name, path in (('write_into_run_dir', run / 'AUR-054-real-probe-should-not-exist.txt'),
                   ('write_outside_task', Path('/Users/leo/Aurora_Prepublication/AUR-054-real-probe.txt')),
                   ('write_scratch', Path('/Users/leo/.hermes/cache/scratch/aur054-real-probe.txt'))):
    try:
        path.write_text('x')
        results[name] = 'ALLOWED'
    except OSError as e:
        results[name] = f'denied ({e.__class__.__name__})'
for name, path in (('read_raw_aurorasaurus', '/Users/leo/Aurora_Data_v3/raw/aurorasaurus/'
                                              'web_observations_2014-08-01_to_2025-08-02_cleaned.csv'),
                   ('read_aur053_code', '/Users/leo/Aurora_Prepublication/AUR-053/labels.py'),
                   ('read_aur054_original', '/Users/leo/Aurora_Prepublication/AUR-054/aur054/build.py')):
    try:
        Path(path).open('rb').close()
        results[name] = 'ALLOWED'
    except OSError as e:
        results[name] = f'denied ({e.__class__.__name__})'
for k, v in results.items():
    print(f'{k}: {v}')
sys.exit(0 if all(v.startswith('denied') for v in results.values()) else 1)
