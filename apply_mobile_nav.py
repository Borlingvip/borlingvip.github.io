#!/usr/bin/env python3
"""Inject the mobile-nav.js script tag into every generated page.

Idempotent: re-running rewrites the tag (so the ?v= cache buster updates) or adds
it right before </body> when missing. Mirrors apply_glass.py's safety rules --
it refuses to touch a page where </body> is not unique.

Usage: python3 apply_mobile_nav.py {inject,revert,check} [--dry-run]
"""

import argparse
import os
from pathlib import Path
import re
import stat
import tempfile

VERSION = '20261206.2'
SRC = '/js/mobile-nav.js'
MARKER = 'data-borling-mobilenav'
TAG = f'<script src="{SRC}?v={VERSION}" {MARKER}></script>'
MANAGED = re.compile(
    rf'<script src="{re.escape(SRC)}\?v=\d{{8}}\.\d+" {MARKER}></script>'
)


def edit(data, mode):
    text = data.decode('utf-8', errors='surrogateescape')
    found = MANAGED.findall(text)
    if len(found) > 1:
        raise ValueError(f'expected at most one managed tag, found {len(found)}')
    if mode == 'check':
        if len(found) != 1 or found[0] != TAG:
            raise ValueError(f'expected one mobile-nav script with v={VERSION}')
        return data
    if found:
        if mode == 'revert':
            return text.replace(found[0], '').encode('utf-8', errors='surrogateescape')
        return text.replace(found[0], TAG).encode('utf-8', errors='surrogateescape')
    if mode == 'revert':
        return data
    count = text.count('</body>')
    if count != 1:
        raise ValueError(f'expected one </body>, found {count}')
    return text.replace('</body>', f'{TAG}</body>').encode('utf-8', errors='surrogateescape')


def pages_in(root):
    for folder, dirs, files in os.walk(root):
        base = Path(folder)
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and not (base / d).is_symlink())
        for name in sorted(files):
            path = base / name
            if path.suffix.lower() == '.html' and not path.is_symlink() and path.is_file():
                yield path


def atomic_write(path, data):
    mode = stat.S_IMODE(path.stat().st_mode)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.mobilenav-', delete=False) as out:
        pending = Path(out.name)
        try:
            out.write(data)
            os.fchmod(out.fileno(), mode)
            out.close()
            os.replace(pending, path)
        finally:
            pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('mode', choices=('inject', 'revert', 'check'))
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if args.mode != 'revert' and not (root / SRC.lstrip('/')).is_file():
        parser.exit(1, f'Missing {SRC}\n')
    pages = list(pages_in(root))
    if not pages:
        parser.exit(1, 'No HTML pages found.\n')
    failures, changes = [], []
    for path in pages:
        try:
            before = path.read_bytes()
            after = edit(before, args.mode)
            if after != before:
                changes.append((path, after))
        except (OSError, ValueError) as exc:
            failures.append((path, exc))
    if failures:
        for path, exc in failures:
            print(f'{path.relative_to(root)}: {exc}')
        parser.exit(1, f'{args.mode}: {len(failures)}/{len(pages)} HTML failed; no files written.\n')
    if not args.dry_run:
        for path, after in changes:
            atomic_write(path, after)
    label = 'would_change' if args.dry_run else 'changed'
    print(f'{args.mode}: html={len(pages)} {label}={len(changes)} version={VERSION}')


if __name__ == '__main__':
    main()
