#!/usr/bin/env python3
"""把重建后丢失 data-borling-glass 标记的 <link> 归一化回受管形态。

全量重建会覆盖注入结果，且不写标记；apply_glass.py 遇到无标记的
glass link 会拒绝改写。此脚本只做标记补齐，不动版本号。
"""
import os, re, sys
from pathlib import Path

CSS = '/css/glass.css'
PLAIN = re.compile(r'<link rel="stylesheet" href="' + re.escape(CSS) + r'(\?v=[\d.]+)?">')
FIXED = '<link rel="stylesheet" href="/css/glass.css?v=20261206.21" data-borling-glass>'

changed = skipped = 0
for f in Path('.').rglob('*.html'):
    if '.git' in f.parts or any(p.startswith('.bak') for p in f.parts):
        continue
    t = f.read_text(encoding='utf-8', errors='surrogateescape')
    if 'data-borling-glass' in t:
        skipped += 1
        continue
    new, n = PLAIN.subn(FIXED, t)
    if n:
        f.write_text(new, encoding='utf-8', errors='surrogateescape')
        changed += 1
print(f'normalized={changed} already_tagged={skipped}')

if __name__ == '__main__':
    pass
