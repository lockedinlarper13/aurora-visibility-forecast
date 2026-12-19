"""Exact membership and SHA-256 check of the extracted deposit against its SHA256SUMS. Standard library only.
Usage: python -B tools/verify.py PACKAGE_DIR      (run by ./reproduce.sh --verify-only under a write-deny sandbox)
"""
import hashlib
import os
import stat
import sys
from pathlib import Path, PurePosixPath


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def verify(root):
    root = Path(root).resolve()
    listed = {}
    for line in (root / 'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        h, n = line.split('  ', 1)
        if n in listed or len(h) != 64 or PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts:
            raise SystemExit(f'malformed SHA256SUMS line: {line}')
        listed[n] = h
    dirs = {a.as_posix() for n in listed for a in PurePosixPath(n).parents} | {'SHA256SUMS'}
    seen = set()
    for cur, ds, fs in os.walk(root, followlinks=False):
        for name in ds + fs:
            f = Path(cur) / name
            rel = f.relative_to(root).as_posix()
            st = f.lstat()
            if stat.S_ISDIR(st.st_mode) and rel in dirs:
                continue
            if rel == 'SHA256SUMS' and stat.S_ISREG(st.st_mode):
                continue
            if not stat.S_ISREG(st.st_mode) or rel not in listed:
                raise SystemExit(f'unexpected member: {rel}')
            if digest(f) != listed[rel]:
                raise SystemExit(f'SHA-256 mismatch: {rel}')
            seen.add(rel)
    missing = sorted(set(listed) - seen)
    if missing:
        raise SystemExit(f'missing members: {missing[:10]}')
    return len(seen) + 1


if __name__ == '__main__':
    n = verify(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
    print(f'PASS package verification: {n} files (exact membership; SHA-256 of every member listed in SHA256SUMS)')
