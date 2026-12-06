"""把 /stats/ 加进导航菜单「更多」（全部 95 页）。

幂等：已存在则跳过。用 <li> 结构与其他子项保持一致。
"""
import glob, os, re, sys

ROOT = "/home/box/work/borling-blog"
os.chdir(ROOT)

ITEM = ('<li><a class="site-page child faa-parent animated-hover" href="/stats/">'
        '<i class="anzhiyufont anzhiyu-icon-chart-line faa-tada" style="font-size: 0.9em;"></i>'
        '<span> 统计</span></a></li>')

# 挂在「装备」后面
ANCHOR_RE = re.compile(
    r'(<li><a class="site-page child faa-parent animated-hover" href="/equipment/">.*?</li>)',
    re.S)


def run(dry=False):
    pages = [p for p in sorted(glob.glob("**/*.html", recursive=True))
             if not p.startswith(".bak-")]
    done = skipped = nomatch = 0
    for p in pages:
        s = open(p, encoding="utf-8").read()
        if 'href="/stats/"' in s:
            skipped += 1
            continue
        if 'href="/equipment/"' not in s:
            nomatch += 1
            continue
        new, n = ANCHOR_RE.subn(lambda m: m.group(1) + ITEM, s, count=1)
        if n and not dry:
            open(p, "w", encoding="utf-8").write(new)
            done += 1
        elif n:
            done += 1
    print(("dry-run" if dry else "done"), f"新增 {done} 页，已存在 {skipped} 页，无菜单 {nomatch} 页")


if __name__ == "__main__":
    run(dry="--dry" in sys.argv)
