"""生成 /stats/ 数据统计页。

数据全部来自站内文章：从 4 个列表页抽出 32 篇的日期/分类/标签，
统计后内联成静态 HTML，不依赖任何第三方统计服务，也不发外部请求。
"""
import json, os, re, html, sys
from collections import Counter

ROOT = "/home/box/work/borling-blog"
TPL_PAGE = os.path.join(ROOT, "archives/index.html")
OUT_DIR = os.path.join(ROOT, "stats")
POSTS = json.load(open("/tmp/blog_posts.json"))
SITE_START = "2021-03-31"          # 与侧栏「建站天数」一致

# ---------- 统计 ----------
total = len(POSTS)
years = Counter(p["year"] for p in POSTS)
months = Counter(p["month"] for p in POSTS)
cats = Counter(c for p in POSTS for c in p["cats"])
tags = Counter(t for p in POSTS for t in p["tags"])
dates = sorted(p["date"] for p in POSTS)
first, last = dates[0], dates[-1]

# 连续月份时间轴（中间空月补 0）
def month_seq(start, end):
    ys, ms = int(start[:4]), int(start[5:7])
    ye, me = int(end[:4]), int(end[5:7])
    out = []
    while (ys, ms) <= (ye, me):
        out.append(f"{ys}-{ms:02d}")
        ms += 1
        if ms > 12:
            ms, ys = 1, ys + 1
    return out

seq = month_seq(first[:7], last[:7])
series = [(m, months.get(m, 0)) for m in seq]
mx = max(v for _, v in series) or 1

# 发文热度：年 × 月 网格（替代 83 根挤在一起的柱子）
all_years = sorted(years.keys())
heat_rows = ""
for y in sorted(all_years, reverse=True):
    cells = ""
    for mo in range(1, 13):
        key = f"{y}-{mo:02d}"
        n = months.get(key, 0)
        lv = 0 if n == 0 else min(4, n)
        cells += (f'<i class="ds-cell" data-lv="{lv}" '
                  f'title="{key}　{n} 篇">{n or ""}</i>')
    heat_rows += (f'<div class="ds-heat-row"><span class="ds-heat-y">{y}</span>'
                  f'<span class="ds-heat-cells">{cells}</span>'
                  f'<span class="ds-heat-n">{years[y]}</span></div>')

heat_months = "".join(f'<i class="ds-cell ds-cell-h">{m}</i>' for m in range(1, 13))

# 年份行
year_rows = "".join(
    f'<li><span class="ds-k">{y}</span>'
    f'<span class="ds-track"><i style="width:{n / max(years.values()) * 100:.0f}%"></i></span>'
    f'<span class="ds-v">{n}</span></li>'
    for y, n in sorted(years.items(), reverse=True)
)

# 分类行
cat_rows = "".join(
    f'<li><span class="ds-k">{html.escape(k)}</span>'
    f'<span class="ds-track"><i style="width:{n / max(cats.values()) * 100:.0f}%"></i></span>'
    f'<span class="ds-v">{n}</span></li>'
    for k, n in cats.most_common()
)

tag_html = "".join(
    f'<a class="ds-tag" href="/tags/{html.escape(k)}/">{html.escape(k)}<sup>{n}</sup></a>'
    for k, n in tags.most_common()
) or '<span class="ds-empty">还没有给文章打标签</span>'

recent = "".join(
    f'<li><a href="{p["href"]}">{html.escape(p["title"])}</a>'
    f'<time>{p["date"]}</time></li>'
    for p in sorted(POSTS, key=lambda x: x["date"], reverse=True)[:6]
)

avg = total / max(len(years), 1)

# Cloudflare 趋势区（没拿到数据时返回占位卡片，不编造）
sys.path.insert(0, ROOT)
try:
    from cf_trend_block import render as cf_render
    CF_TREND = cf_render()
except Exception as _e:  # pragma: no cover
    print("趋势区渲染跳过:", _e)
    CF_TREND = ""

BODY = f'''
<div class="layout" id="content-inner">
  <div id="stats-page">
    <div class="ds-hero">
      <div class="ds-hero-title">数据统计</div>
      <div class="ds-hero-sub">{first} — {last}　·　共 {total} 篇文章</div>
    </div>

    <div class="ds-grid">
      <div class="ds-card"><div class="ds-num">{total}</div><div class="ds-label">文章总数</div></div>
      <div class="ds-card"><div class="ds-num">{len(cats)}</div><div class="ds-label">分类</div></div>
      <div class="ds-card"><div class="ds-num">{len(tags)}</div><div class="ds-label">标签</div></div>
      <div class="ds-card"><div class="ds-num">{avg:.1f}</div><div class="ds-label">年均发文</div></div>
    </div>

    <div class="ds-card ds-block">
      <div class="ds-h">访客</div>
      <div class="ds-grid ds-grid-3 ds-visit">
        <div class="ds-card"><div class="ds-num ds-bsz" id="busuanzi_value_site_uv">—</div><div class="ds-label">访客数</div></div>
        <div class="ds-card"><div class="ds-num ds-bsz" id="busuanzi_value_site_pv">—</div><div class="ds-label">总浏览量</div></div>
        <div class="ds-card"><div class="ds-num ds-bsz" id="busuanzi_value_page_pv">—</div><div class="ds-label">本页浏览</div></div>
      </div>
      <div class="ds-note">
        由不蒜子统计，从 <span id="bz-since">2026-12-06</span> 起累计。之前的历史访问没有记录，无法补算。
      </div>
    </div>

    {CF_TREND}

    <div class="ds-card ds-block">
      <div class="ds-h">发文热度</div>
      <div class="ds-heat">
        <div class="ds-heat-row ds-heat-head">
          <span class="ds-heat-y"></span>
          <span class="ds-heat-cells">{heat_months}</span>
          <span class="ds-heat-n">篇</span>
        </div>
        {heat_rows}
      </div>
    </div>

    <div class="ds-two">
      <div class="ds-card ds-block">
        <div class="ds-h">按年份</div>
        <ul class="ds-rows">{year_rows}</ul>
      </div>
      <div class="ds-card ds-block">
        <div class="ds-h">分类占比</div>
        <ul class="ds-rows">{cat_rows}</ul>
      </div>
    </div>

    <div class="ds-card ds-block">
      <div class="ds-h">标签</div>
      <div class="ds-tags">{tag_html}</div>
    </div>

    <div class="ds-card ds-block">
      <div class="ds-h">最近更新</div>
      <ul class="ds-recent">{recent}</ul>
    </div>
  </div>
</div>
'''

CSS = """
/* ---- 数据统计页 /stats/ ---- */
#content-inner #stats-page {
  width: 100%;
  max-width: 900px;
  margin-inline: auto;
  padding-inline: 4px;
}

.ds-hero {
  padding: 30px 32px;
  margin-bottom: 20px;
  border-radius: 18px;
  background: var(--glass-surface);
  box-shadow: var(--glass-paper-shadow);
}
.ds-hero-title { font-size: 26px; font-weight: 700; color: var(--glass-ink); letter-spacing: .02em; }
.ds-hero-sub { margin-top: 6px; font-size: 14px; color: var(--glass-muted); }

.ds-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}
.ds-grid .ds-card { padding: 22px 24px; text-align: center; }
.ds-num { font-size: 30px; font-weight: 700; color: var(--glass-ink); line-height: 1.2; font-variant-numeric: tabular-nums; }
.ds-label { margin-top: 6px; font-size: 13px; color: var(--glass-muted); }

/* 访客区：三列，卡片内再套一层卡，去掉多余阴影和底色 */
.ds-grid-3 { grid-template-columns: repeat(3, 1fr); margin-bottom: 0; }
.ds-visit .ds-card { background: var(--glass-raised); box-shadow: none; }
.ds-note { margin-top: 14px; font-size: 12px; line-height: 1.7; color: var(--glass-muted); opacity: .85; }

/* Cloudflare 趋势区 */
.cf-sub { margin-left: 10px; font-size: 12px; font-weight: 400; color: var(--glass-muted); }
.cf-line { display: block; width: 100%; height: auto; max-height: 300px; overflow: visible; }
.cf-k { flex-basis: 118px; font-size: 12px; }
.cf-grid { stroke: color-mix(in srgb, var(--glass-ink) 9%, transparent); stroke-width: 1; }
.cf-tick { font-size: 11px; fill: color-mix(in srgb, var(--glass-ink) 60%, transparent); font-variant-numeric: tabular-nums; }
.cf-dot { fill: var(--glass-active); stroke: var(--glass-paper, #fff); stroke-width: 1.5; }
.cf-dot-s { stroke-width: 1; opacity: .75; }
.cf-dot-peak { fill: none; stroke: var(--glass-active); stroke-width: 1.5; opacity: .55; }
.cf-lab { font-size: 12px; font-weight: 600; fill: var(--glass-ink); font-variant-numeric: tabular-nums; }
.cf-legend { display: flex; align-items: center; gap: 6px; margin: -8px 0 10px; font-size: 12px; color: var(--glass-muted); }
.cf-legend i { display: block; width: 14px; height: 3px; border-radius: 2px; background: var(--glass-active); }
.cf-note { margin-top: 6px; font-size: 12px; color: var(--glass-muted); opacity: .85; }
.cf-empty {
  padding: 34px 0; text-align: center; font-size: 13px; color: var(--glass-muted);
  border-radius: 12px; background: color-mix(in srgb, var(--glass-ink) 4%, transparent);
}

@media screen and (max-width: 768px) {
  .cf-line { max-height: 220px; }
  .cf-tick { font-size: 13px; }
  .cf-lab { font-size: 13px; }
}

.ds-card {
  border-radius: 18px;
  background: var(--glass-surface);
  box-shadow: var(--glass-paper-shadow);
}
.ds-block { padding: 24px 26px; margin-bottom: 20px; }
.ds-h { font-size: 16px; font-weight: 700; color: var(--glass-ink); margin-bottom: 18px; }

/* 发文热度网格 */
.ds-heat { display: flex; flex-direction: column; gap: 5px; }
.ds-heat-row { display: flex; align-items: center; gap: 10px; }
.ds-heat-y { flex: 0 0 34px; font-size: 12px; color: var(--glass-muted); font-variant-numeric: tabular-nums; }
.ds-heat-cells { display: grid; grid-template-columns: repeat(12, 1fr); gap: 5px; flex: 1; }
.ds-heat-n { flex: 0 0 24px; text-align: right; font-size: 12px; color: var(--glass-muted); font-variant-numeric: tabular-nums; }
.ds-heat-head .ds-heat-cells .ds-cell-h { font-size: 10px; color: var(--glass-muted); text-align: center; font-style: normal; }
.ds-cell {
  display: flex; align-items: center; justify-content: center;
  height: 26px; border-radius: 6px; font-style: normal;
  font-size: 11px; color: var(--glass-muted); font-variant-numeric: tabular-nums;
  background: color-mix(in srgb, var(--glass-ink) 6%, transparent);
}
.ds-cell[data-lv="1"] { background: color-mix(in srgb, var(--glass-active) 22%, transparent); color: var(--glass-ink); }
.ds-cell[data-lv="2"] { background: color-mix(in srgb, var(--glass-active) 42%, transparent); color: var(--glass-ink); }
.ds-cell[data-lv="3"] { background: color-mix(in srgb, var(--glass-active) 68%, transparent); color: #fff; }
.ds-cell[data-lv="4"] { background: var(--glass-active); color: #fff; }

/* 条形行 */
.ds-rows { list-style: none; margin: 0; padding: 0; }
.ds-rows li { display: flex; align-items: center; gap: 12px; padding: 7px 0; }
.ds-k { flex: 0 0 88px; font-size: 13px; color: var(--glass-ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ds-track { flex: 1; height: 8px; border-radius: 999px; background: color-mix(in srgb, var(--glass-ink) 8%, transparent); overflow: hidden; }
.ds-track > i { display: block; height: 100%; border-radius: 999px; background: var(--glass-active); }
.ds-v { flex: 0 0 28px; text-align: right; font-size: 12px; color: var(--glass-muted); font-variant-numeric: tabular-nums; }

.ds-two { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
.ds-two .ds-block { margin-bottom: 20px; }

.ds-tags { display: flex; flex-wrap: wrap; gap: 8px; }
.ds-tag {
  padding: 4px 12px;
  font-size: 12px;
  border-radius: 999px;
  color: var(--glass-muted);
  background: var(--glass-raised);
  border: 1px solid var(--glass-control-line);
}
.ds-tag sup { margin-left: 1px; font-size: .72em; opacity: .7; }
.ds-empty { font-size: 13px; color: var(--glass-muted); }

.ds-recent { list-style: none; margin: 0; padding: 0; }
.ds-recent li { display: flex; justify-content: space-between; gap: 16px; padding: 9px 0; border-bottom: 1px solid var(--glass-line); }
.ds-recent li:last-child { border-bottom: 0; }
.ds-recent a { font-size: 14px; color: var(--glass-ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ds-recent time { flex: 0 0 auto; font-size: 12px; color: var(--glass-muted); }

@media screen and (max-width: 768px) {
  .ds-grid { grid-template-columns: repeat(2, 1fr); }
  .ds-grid-3 { grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .ds-visit .ds-num { font-size: 19px; }
  .ds-visit .ds-label { font-size: 11px; }
  .ds-two { grid-template-columns: 1fr; }
  .ds-hero { padding: 22px 20px; }
  .ds-block { padding: 18px 16px; }
  .ds-num { font-size: 24px; }
  .ds-k { flex-basis: 68px; }
}

/* 手机端统计页与其它页保持同样的 20px 左右留白 */
@media screen and (max-width: 768px) {
  #content-inner #stats-page { padding-inline: 20px; }
  .ds-heat-row { gap: 6px; }
  .ds-heat-cells { gap: 3px; }
  .ds-cell { height: 22px; font-size: 10px; border-radius: 5px; }
  .ds-heat-y { flex-basis: 28px; font-size: 11px; }
  .ds-heat-n { flex-basis: 18px; font-size: 11px; }
}
"""

# ---------- 套用归档页外壳 ----------
s = open(TPL_PAGE, encoding="utf-8").read()
head_end = s.find("<body")
head = s[:head_end]
head = head.replace("<title>归档 | Hello！Borling</title>", "<title>数据统计 | Hello！Borling</title>")
head = head.replace('<link rel="canonical" href="https://borling.daydayupup.com/archives/">',
                    '<link rel="canonical" href="https://borling.daydayupup.com/stats/">')

main_start = s.find('<main id="blog-container"')
main_end = s.find("</main>") + len("</main>")
prefix = s[head_end:main_start]      # <body ...> 到 main 前（导航/侧栏抽屉）
tail = s[main_end:]                  # </main> 之后的 footer + 脚本

# 面包屑/页码名改成「数据统计」
prefix = prefix.replace("PAGE_NAME", "数据统计")

html_out = head + prefix + '<main id="blog-container">' + BODY + "</main>" + tail
# 注入页面专属样式
html_out = html_out.replace("</head>", "<style>" + CSS + "</style></head>", 1)

# 千分位：不蒜子把纯数字塞进 span，这里监听变化再格式化，不动它的取值逻辑
# 手机上 8 位数会把卡片撑爆，超过 5 位改用「万 / 亿」缩写
FMT_JS = """
<script>
(function(){
  function fmt(el){
    var raw = el.textContent.replace(/[^0-9]/g, '');
    if(!raw) return;
    var n = parseInt(raw, 10), out, w = window.innerWidth;
    if(n >= 1e8)      out = (n / 1e8).toFixed(1).replace(/\\.0$/, '') + '亿';
    else if(n >= 1e4) out = w < 768
                            ? (n / 1e4).toFixed(1).replace(/\\.0$/, '') + '万'
                            : n.toLocaleString('en-US');
    else              out = String(n);
    if(el.textContent !== out) el.textContent = out;
    el.title = raw.replace(/\\B(?=(\\d{3})+(?!\\d))/g, ',');
  }
  function run(){
    document.querySelectorAll('.ds-bsz').forEach(fmt);
  }
  window.addEventListener('load', function(){
    run();
    document.querySelectorAll('.ds-bsz').forEach(function(el){
      new MutationObserver(function(){ fmt(el); })
        .observe(el, {childList:true, characterData:true, subtree:true});
    });
  });
  window.addEventListener('resize', run);
})();
</script>
"""
html_out = html_out.replace("</body>", FMT_JS + "</body>", 1)

os.makedirs(OUT_DIR, exist_ok=True)
open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8").write(html_out)
print("写入 stats/index.html", len(html_out), "字节")
print("文章", total, "分类", len(cats), "标签", len(tags), "月份跨度", len(series))
