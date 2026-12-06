"""把 Cloudflare beacon 注入全站（有 CF_BEACON_TOKEN 时才执行）。

beacon token 会出现在页面源码里，本来就是公开的，不存在泄密问题。
"""
import glob, os, sys

ROOT = "/home/box/work/borling-blog"
os.chdir(ROOT)


def load_env():
    p = ".env.cloudflare"
    if not os.path.exists(p):
        return {}
    env = {}
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def run(dry=False):
    token = load_env().get("CF_BEACON_TOKEN", "")
    if not token:
        print("未配置 CF_BEACON_TOKEN，跳过 beacon 注入")
        return
    tag = (f'<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
           f'data-cf-beacon=\'{{"token": "{token}"}}\'></script>')
    pages = [p for p in sorted(glob.glob("**/*.html", recursive=True))
             if not p.startswith(".bak-")]
    added = skipped = 0
    for p in pages:
        s = open(p, encoding="utf-8").read()
        if "cloudflareinsights.com/beacon" in s:
            skipped += 1
            continue
        if "</body>" not in s:
            continue
        s = s.replace("</body>", tag + "\n</body>", 1)
        if not dry:
            open(p, "w", encoding="utf-8").write(s)
        added += 1
    print(("dry-run" if dry else "done"),
          f"注入 beacon {added} 页，已存在 {skipped} 页")


if __name__ == "__main__":
    run(dry="--dry" in sys.argv)
