#!/usr/bin/env python3
"""把站内所有页面的内联 SVG 字标换成 logo.svg 的最新版本。

用法：先更新 /tmp/logo.svg（从 OSS 拉最新），再运行本脚本。
  python3 apply_site_logo.py            # 应用到全部页面
  python3 apply_site_logo.py index.html # 只改单页（调试用）
  python3 apply_site_logo.py --dry      # 只看会改多少页

logo.svg 可能含多个 <path>，全部按顺序内联，统一用 fill="currentColor"，
这样浅色/暗色模式自动跟随导航文字色。
"""
import os, re, sys, glob

ROOT = "/home/box/work/borling-blog"
os.chdir(ROOT)
SVG_PATH = "/tmp/logo.svg"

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

# 匹配已有的内联字标（不管里面是几个 path、什么内容）
OLD_RE = re.compile(r'<svg class="site-logo"[^>]*>.*?</svg>', re.S)
# 兜底：还停留在纯文本 .title 的页面
TEXT_RE = re.compile(r'(<a id="site-name"[^>]*>\s*<div class="title">).*?(</div>)', re.S)


def run(dry=False, only=None):
    pages = [only] if only else sorted(glob.glob("**/*.html", recursive=True))
    pages = [p for p in pages if not p.startswith(".bak-")]
    replaced = added = 0
    for p in pages:
        s = open(p, encoding="utf-8").read()
        orig = s
        if 'class="site-logo"' in s:
            s, n = OLD_RE.subn(NEW_SVG, s)
            replaced += n
        elif 'id="site-name"' in s:
            s, n = TEXT_RE.subn(lambda m: m.group(1) + NEW_SVG + m.group(2), s)
            added += n
        else:
            continue
        if s != orig and not dry:
            open(p, "w", encoding="utf-8").write(s)
    print(("dry-run" if dry else "written"),
          f"更新已有字标 {replaced} 页，新增 {added} 页")


if __name__ == "__main__":
    only = next((a for a in sys.argv[1:] if a.endswith(".html")), None)
    run(dry="--dry" in sys.argv, only=only)
