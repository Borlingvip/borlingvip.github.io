#!/usr/bin/env python3
"""把全站左上角 .title 里的纯文本站点名换成内联 SVG 字标。
README: 字标是「发版后加工」的产物，源码 nav.pug 里只有 .title text，
所以每次从 Hexo 源码重新构建后都必须跑一次本脚本，否则 logo 会变回文字。
用法：python3 apply_logo.py [--dry]
"""
import glob, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SVG_PATH = os.path.join(ROOT, "logo.svg")

src = open(SVG_PATH, encoding="utf-8").read()
vb = re.search(r'viewBox="([^"]+)"', src)
view_box = vb.group(1) if vb else "0 0 1150 150"
ds = re.findall(r'<path\s+d="([^"]+)"', src)
if not ds:
    sys.exit("logo.svg 里找不到 <path>")

INNER = "".join(f'<path fill="currentColor" d="{d}"/>' for d in ds)
NEW_SVG = (
    f'<svg class="site-logo" viewBox="{view_box}" role="img" '
    f'aria-label="Hello! Borling" focusable="false">{INNER}</svg>'
)

OLD_RE = re.compile(r'<svg class="site-logo"[^>]*>.*?</svg>', re.S)
# 只替换 #site-name 下的纯文本 .title，别的 .title 一概不碰
TEXT_RE = re.compile(r'(<a id="site-name"[^>]*>\s*<div class="title">)(?:(?!</div>).)*?(</div>)', re.S)


def run(dry=False):
    replaced = added = touched = 0
    for p in sorted(glob.glob(os.path.join(ROOT, "**/*.html"), recursive=True)):
        rel = os.path.relpath(p, ROOT)
        if rel.startswith(".git") or rel.startswith(".bak-"):
            continue
        s = open(p, encoding="utf-8").read()
        orig = s
        if "site-logo" in s:
            s, n = OLD_RE.subn(NEW_SVG, s)
            replaced += n
        else:
            s, n = TEXT_RE.subn(lambda m: m.group(1) + NEW_SVG + m.group(2), s)
            added += n
        if s != orig:
            touched += 1
            if not dry:
                open(p, "w", encoding="utf-8").write(s)
    print(("dry-run" if dry else "written"),
          f"更新已有字标 {replaced} 处 / 新增 {added} 页 / 涉及 {touched} 页")


if __name__ == "__main__":
    run(dry="--dry" in sys.argv)
