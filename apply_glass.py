#!/usr/bin/env python3
"""Manage the single Glass stylesheet link in the static site.

Usage: python3 apply_glass.py {inject,revert,check} [--dry-run]
Update VERSION whenever publishing a changed stylesheet. This tool does not
rewrite HTML formatting, stage files, or do anything to a remote.
"""

import argparse
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import stat
import tempfile
from urllib.parse import unquote, urlsplit

VERSION = '20261206.19'
CSS_PATH = '/css/glass.css'
MARKER = 'data-borling-glass'
TAG = f'<link rel="stylesheet" href="{CSS_PATH}?v={VERSION}" {MARKER}>'
MANAGED_TAG = re.compile(
    rf'<link rel="stylesheet" href="{re.escape(CSS_PATH)}\?v=\d{{8}}\.\d+" {MARKER}>'
)


class Document(HTMLParser):
    """Find actual HTML tags, not strings in JS or comments."""

    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.lines = [0, *(m.end() for m in re.finditer('\n', text))]
        self.in_head = False
        self.heads = []
        self.links = []
        self.feed(text)
        self.close()

    def source_offset(self):
        row, column = self.getpos()
        return self.lines[row - 1] + column

    def handle_starttag(self, tag, attrs):
        if tag == 'head':
            # travel/map.html contains an embedded second HTML document.
            # Its head is ignored here, just as it is by the browser parser.
            self.in_head = not self.heads
        if tag != 'link':
            return
        attrs = dict(attrs)
        path = unquote(urlsplit(attrs.get('href') or '').path)
        if MARKER not in attrs and not re.search(r'(?:^|/)css/glass\.css$', path):
            return
        self.links.append((self.source_offset(), self.get_starttag_text(), self.in_head))

    def handle_endtag(self, tag):
        if tag == 'head' and self.in_head:
            self.heads.append(self.source_offset())
            self.in_head = False


def edit(data, mode):
    text = data.decode('utf-8', errors='surrogateescape')
    doc = Document(text)
    if len(doc.heads) != 1:
        raise ValueError(f'expected one explicit HTML head, found {len(doc.heads)}')
    if any(not MANAGED_TAG.fullmatch(raw) or not in_head for _, raw, in_head in doc.links):
        raise ValueError('unexpected glass link or marker; no automatic rewrite')
    if len(doc.links) > 1:
        raise ValueError(f'expected at most one glass link, found {len(doc.links)}')
    current = doc.links[0] if doc.links else None
    if mode == 'check':
        if current is None or current[1] != TAG:
            raise ValueError(f'expected one glass stylesheet with v={VERSION}')
        return data
    if current is not None:
        start, raw, _ = current
        end = start + len(raw)
    elif mode == 'inject':
        start = end = doc.heads[0]
    else:
        return data
    new = TAG if mode == 'inject' else ''
    return (text[:start] + new + text[end:]).encode('utf-8', errors='surrogateescape')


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
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.glass-', delete=False) as out:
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
    parser.add_argument('--dry-run', action='store_true', help='validate and count without writing')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if args.mode != 'revert' and not (root / CSS_PATH.lstrip('/')).is_file():
        parser.exit(1, f'Missing {CSS_PATH}\n')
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
