#!/usr/bin/env python3
"""给站内七牛图片 URL 统一加上 imageView2 缩略参数，降低 CDN 流量。

- 只改 *.html 里的图片直链（jpg/jpeg/png/gif/webp/bmp），svg 不动
- og:image / twitter:image 的 meta 不动（社交抓取兼容性）
- qiniu_imgview_skip.json 里列出的超大图（>20MB，七牛 imageView2 会报
  File too large）不加参数，否则图片直接 400 加载失败
- 幂等：已经带 imageView2 的不重复加
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PARAM = "imageView2/2/w/1600/format/webp"
SKIP_FILE = os.path.join(ROOT, "qiniu_imgview_skip.json")

SKIP = set()
if os.path.exists(SKIP_FILE):
    SKIP = set(json.load(open(SKIP_FILE, encoding="utf-8")))

IMG_RE = re.compile(
    r"(?<![\w.-])oss\.borling\.daydayupup\.com/[^\"'\s)<>,]+?\.(?:jpe?g|png|gif|webp|bmp)(?:\?[^\"'\s)<>,]*)?",
    re.I,
)
META_RE = re.compile(
    r"<meta[^>]+(?:property=[\"']og:image|name=[\"']twitter:image)[^>]*>", re.I
)


def add_param(url: str) -> str:
    if "imageView2" in url:
        return url
    if url in SKIP:
        return url
    return url + ("&" if "?" in url else "?") + PARAM


def process(html: str) -> tuple[str, int]:
    metas = []

    def stash(m):
        metas.append(m.group(0))
        return f"\x00META{len(metas)-1}\x00"

    html = META_RE.sub(stash, html)
    counter = {"n": 0}

    def repl(m):
        u = m.group(0)
        new = add_param(u)
        if new != u:
            counter["n"] += 1
        return new

    html = IMG_RE.sub(repl, html)
    for i, s in enumerate(metas):
        html = html.replace(f"\x00META{i}\x00", s)
    return html, counter["n"]


def main():
    total = 0
    files = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if ".git" in dirpath.split(os.sep):
            continue
        for fn in filenames:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(dirpath, fn)
            src = open(p, encoding="utf-8", errors="strict").read()
            dst, n = process(src)
            if n:
                open(p, "w", encoding="utf-8").write(dst)
                total += n
                files += 1
    print(f"改了 {files} 个 html 文件，共 {total} 处图片链接")


if __name__ == "__main__":
    main()
