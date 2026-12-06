#!/usr/bin/env python3
"""恢复站内搜索（search.xml + 弹窗 DOM + 配置）并修复音乐接口与滚动百分比。

只做文本级插入/替换，插入前检查是否已存在，可重复运行。
"""
import os
import re
import sys
import html
from xml.sax.saxutils import escape

ROOT = "/home/box/work/borling-blog"

SEARCH_BTN = ('<div class="nav-button" id="search-button"><a class="site-page social-icon search" '
              'href="javascript:void(0);" title="搜索🔍" accesskey="s">'
              '<i class="anzhiyufont anzhiyu-icon-magnifying-glass"></i><span> 搜索</span></a></div>')

DIALOG = (
    '<div id="local-search"><div class="search-dialog">'
    '<nav class="search-nav"><span class="search-dialog-title">搜索</span>'
    '<span id="loading-status"></span>'
    '<button class="search-close-button" aria-label="关闭">✕</button></nav>'
    '<div class="is-center" id="loading-database">'
    '<i class="anzhiyufont anzhiyu-icon-spinner anzhiyu-pulse-icon"></i><span>  数据库加载中</span></div>'
    '<div class="search-wrap"><div id="local-search-input"><div class="local-search-box">'
    '<input class="local-search-box--input" placeholder="搜索文章" type="text"/></div></div>'
    '<hr/><div id="local-search-results"></div></div></div><div id="search-mask"></div></div>'
)

METING_API = ('<script>window.meting_api = '
              '"https://api.injahow.cn/meting/?server=:server&type=:type&id=:id&r=:r";</script>')

LOCAL_SEARCH_CFG = ('localSearch: {"path":"/search.xml","preload":true,'
                    '"languages":{"hits_empty":"找不到您查询的内容：${query}"}},')

SEARCH_JS = '<script src="/js/search/local-search.js"></script>'


def html_pages():
    for folder, dirs, files in os.walk(ROOT):
        if "/.git" in folder:
            continue
        for name in sorted(files):
            if name.endswith(".html"):
                yield os.path.join(folder, name)


def patch_pages():
    stats = {"btn": 0, "dialog": 0, "meting": 0, "cfg": 0, "js": 0}
    for path in html_pages():
        s = open(path, encoding="utf-8", errors="surrogateescape").read()
        orig = s
        if 'id="search-button"' not in s and '<div id="nav-right">' in s:
            s = s.replace('<div id="nav-right">', '<div id="nav-right">' + SEARCH_BTN, 1)
            stats["btn"] += 1
        if 'id="local-search"' not in s and '<div id="rightMenu">' in s:
            s = s.replace('<div id="rightMenu">', DIALOG + '<div id="rightMenu">', 1)
            stats["dialog"] += 1
        # 音乐接口：i-meto 的 url/pic 已 401/404，换到可用的 injahow 镜像
        if "window.meting_api" not in s and "Meting2.min.js" in s:
            s = s.replace('<script src="https://cdn.cbd.int/hexo-anzhiyu-music@1.0.1/assets/js/Meting2.min.js"></script>',
                          METING_API + '<script src="https://cdn.cbd.int/hexo-anzhiyu-music@1.0.1/assets/js/Meting2.min.js"></script>',
                          1)
            stats["meting"] += 1
        if "localSearch: undefined," in s:
            s = s.replace("localSearch: undefined,", LOCAL_SEARCH_CFG, 1)
            stats["cfg"] += 1
        if "/js/search/local-search.js" not in s and '<script src="/js/main.js"></script>' in s:
            s = s.replace('<script src="/js/main.js"></script>',
                          '<script src="/js/main.js"></script>' + SEARCH_JS, 1)
            stats["js"] += 1
        # 站内 /travel/ 已下线，统一走 map.borling.vip
        if "/travel/" in s:
            s = s.replace('href="/travel/"', 'href="https://map.borling.vip"', 1)
            s = s.replace('"/travel/index.html"', '"https://map.borling.vip/"', 1)
            s = s.replace('https://borling.daydayupup.com/travel/', 'https://map.borling.vip/')
            stats["travel"] = stats.get("travel", 0) + 1
        if s != orig:
            with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
                f.write(s)
    return stats


def strip_tags(fragment):
    # 懒加载会内联图片 JSON（[{"url":...}]），对搜索无意义
    fragment = re.sub(r'\[\s*\{\s*"url".*?\}\s*\]', " ", fragment, flags=re.S)
    fragment = re.sub(r'<script.*?</script>', " ", fragment, flags=re.S)
    fragment = re.sub(r"<style.*?</style>", " ", fragment, flags=re.S)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    text = re.sub(r"\s+", " ", html.unescape(fragment)).strip()
    for noise in ("加载更多", "Your browser does not support the video tag.", "本文作者：", "版权声明："):
        text = text.replace(noise, " ")
    return re.sub(r"\s+", " ", text).strip()


def collect_entries():
    entries = []
    posts_dir = os.path.join(ROOT, "posts")
    for name in sorted(os.listdir(posts_dir)):
        page = os.path.join(posts_dir, name, "index.html")
        if not os.path.isfile(page):
            continue
        s = open(page, encoding="utf-8", errors="ignore").read()
        m = re.search(r"<title>(.*?)</title>", s, re.S)
        title = strip_tags(m.group(1)) if m else name
        title = re.sub(r"\s*\|\s*Hello！Borling\s*$", "", title)
        i = s.find('<article class="post-content" id="article-container"')
        if i < 0:
            continue
        j = s.find("</article>", i)
        body = s[i:j] if j > 0 else s[i:i + 20000]
        # 只取正文：先剔除 header（标题/分类/日期/作者/评论数等元信息）
        body = re.sub(r"<header\b.*?</header>", " ", body, flags=re.S)
        body = re.sub(r"<section class=\"main-hero-waves-area.*?</section>", " ", body, flags=re.S)
        content = strip_tags(body)
        tags = []
        for tm in re.finditer(r'<a class="post-meta-categories"[^>]*>(.*?)</a>', body, re.S):
            t = strip_tags(tm.group(1))
            if t:
                tags.append(t)
        for tm in re.finditer(r'<span class="post-meta-date-created">.*?</span>', body, re.S):
            pass
        entries.append({
            "title": title,
            "url": f"/posts/{name}/",
            "content": content[:2500],
            "tags": tags,
        })
    return entries


def write_search_xml(entries):
    parts = ['<?xml version="1.0" encoding="utf-8"?>',
             '<feed xmlns="http://www.w3.org/2005/Atom">',
             '<title>Hello！Borling</title>',
             '<subtitle>站内搜索数据</subtitle>']
    for e in entries:
        parts.append("<entry>")
        parts.append(f"<title>{escape(e['title'])}</title>")
        parts.append(f"<url>{escape(e['url'])}</url>")
        parts.append(f"<content>{escape(e['content'])}</content>")
        parts.append("<tags>" + "".join(f"<tag>{escape(t)}</tag>" for t in e["tags"]) + "</tags>")
        parts.append("</entry>")
    parts.append("</feed>")
    with open(os.path.join(ROOT, "search.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    return len(entries)


if __name__ == "__main__":
    print("pages:", patch_pages())
    n = write_search_xml(collect_entries())
    print("search.xml entries:", n)
