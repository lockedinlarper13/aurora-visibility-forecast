"""Sandbox enforcement probe (run inside production.sb). Sends no packets off-host."""
import socket
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
results = {}
with socket.socket() as s:
    try:
        s.bind(('127.0.0.1', 0))
        results['tcp_bind_loopback'] = 'ALLOWED'
    except PermissionError:
        results['tcp_bind_loopback'] = 'denied'
with socket.socket() as s:
    s.settimeout(2)
    try:
        s.connect(('127.0.0.1', 9))
        results['tcp_connect_loopback'] = 'ALLOWED'
    except PermissionError:
        results['tcp_connect_loopback'] = 'denied'
    except OSError as e:
        results['tcp_connect_loopback'] = f'ALLOWED? ({type(e).__name__})'
probe = HERE.parent / '.production_coverage_write_probe'
try:
    probe.open('x').close()
    results['write_outside_folder'] = 'ALLOWED'
    probe.unlink()
except PermissionError:
    results['write_outside_folder'] = 'denied'
for name, path in (('read_post_cutoff_kp_2026', '/Users/leo/Aurora_Data_v3/raw/kp/Kp_nowcast/Kp_now2026.wdc'),
                   ('read_post_cutoff_omni_2025_09', '/Users/leo/Aurora_Data_v3/raw/omni/2025/omni_hro_1min_20250901_v01.cdf'),
                   ('read_non_allowlisted_project_file', '/Users/leo/Aurora_Prepublication/AUR-049/B3_ACCEPTANCE.md'),
                   ('read_mailbox', '/Users/leo/Aurora_Data_v3/tasks/OVERNIGHT/CLAUDE_REPLIES.md')):
    try:
        open(path, 'rb').close()
        results[name] = 'ALLOWED'
    except PermissionError:
        results[name] = 'denied'
try:
    (HERE / 'tmp' / 'probe').write_text('ok')
    (HERE / 'tmp' / 'probe').unlink()
    results['write_inside_folder'] = 'allowed'
except PermissionError:
    results['write_inside_folder'] = 'DENIED'
for k, v in results.items():
    print(f'{k}: {v}')
ok = all(v == 'denied' for k, v in results.items() if k != 'write_inside_folder') and results['write_inside_folder'] == 'allowed'
print('PROBES', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
