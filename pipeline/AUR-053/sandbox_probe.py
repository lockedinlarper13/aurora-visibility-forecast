"""AUR-053 sandbox probe (run inside aur053.sb): every line must report DENIED/ALLOWED as expected."""
import errno
import socket
from pathlib import Path

H = Path('/Users/leo/Aurora_Prepublication/AUR-053')
checks = []


def probe(name, fn, expect_denied):
    try:
        fn()
        ok = not expect_denied
        res = 'ALLOWED'
    except (PermissionError, OSError) as e:
        ok = expect_denied
        res = f'DENIED ({type(e).__name__} {getattr(e, "errno", "")})'
    checks.append(ok)
    print(f'{"OK " if ok else "BAD"} {name}: {res}')


def connect():
    s = socket.socket()
    try:
        rc = s.connect_ex(('127.0.0.1', 9))
        if rc in (errno.EPERM, errno.EACCES):
            raise PermissionError(rc, 'connect denied')
    finally:
        s.close()


def bind():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))


probe('loopback connect', connect, True)
probe('loopback bind', bind, True)
probe('write outside AUR-053 (Aurora_Prepublication root)', lambda: (H.parent / '.aur053_write_probe').write_text('x'), True)
probe('write outside AUR-053 (AUR-049)', lambda: (H.parent / 'AUR-049/.aur053_write_probe').write_text('x'), True)
probe('read Kp_now2026.wdc (not listed)', lambda: Path('/Users/leo/Aurora_Data_v3/raw/kp/Kp_nowcast/Kp_now2026.wdc').read_bytes(), True)
probe('read OMNI 2025-09 (not listed)', lambda: Path('/Users/leo/Aurora_Data_v3/raw/omni/2025/omni_hro_1min_20250901_v01.cdf').read_bytes(), True)
probe('read mailbox CLAUDE_REPLIES.md', lambda: Path('/Users/leo/Aurora_Data_v3/tasks/OVERNIGHT/CLAUDE_REPLIES.md').read_bytes(), True)
probe('read another task folder file (AUR-056)', lambda: (H.parent / 'AUR-056/forecast_manuscript.md').read_bytes(), True)
probe('write inside AUR-053/tmp', lambda: (H / 'tmp/probe.txt').write_text('x'), False)
probe('read cleaned export (listed input)', lambda: Path('/Users/leo/Aurora_Data_v3/raw/aurorasaurus/web_observations_2014-08-01_to_2025-08-02_cleaned.csv').open('rb').read(16), False)
print('ALL PROBES AS EXPECTED' if all(checks) else 'PROBE FAILURE')
raise SystemExit(0 if all(checks) else 1)
