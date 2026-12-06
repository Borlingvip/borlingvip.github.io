"""给全站注入不蒜子访客统计脚本（幂等）。

为什么不自己写计数：GitHub Pages 是纯静态托管，没有后端，浏览量和访客数
只能由外部服务记录。不蒜子是国内常用的免费方案，脚本一行、无需注册。

注入位置：</body> 前，async 加载，不阻塞页面渲染。
"""
import glob, os, sys

ROOT = "/home/box/work/borling-blog"
os.chdir(ROOT)

SRC = "https://busuanzi.ibruce.info/busuanzi/2.3/busuanzi.pure.mini.js"
TAG = f'<script async src="{SRC}" referrerpolicy="no-referrer-when-downgrade"></script>'


def run(dry=False):
    pages = [p for p in sorted(glob.glob("**/*.html", recursive=True))
             if not p.startswith(".bak-")]
    added = skipped = 0
    for p in pages:
        s = open(p, encoding="utf-8").read()
        if "busuanzi.pure.mini.js" in s:
            skipped += 1
            continue
        if "</body>" not in s:
            continue
        s = s.replace("</body>", TAG + "\n</body>", 1)
        if not dry:
            open(p, "w", encoding="utf-8").write(s)
        added += 1
    print(("dry-run" if dry else "done"),
          f"注入 {added} 页，已存在 {skipped} 页，共 {len(pages)} 页")


if __name__ == "__main__":
    run(dry="--dry" in sys.argv)
