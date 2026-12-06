"""把 Cloudflare 趋势数据渲染成统计页区块。

make_stats.py 构建时调用；没有数据就显示占位，不编造。
"""
import json, os, html

CF_JSON = "/tmp/cf_stats.json"


def load():
    if not os.path.exists(CF_JSON):
        return None
    try:
        d = json.load(open(CF_JSON, encoding="utf-8"))
    except Exception:
        return None
    return d if d.get("ok") else None


def _fmt(n):
    n = int(n or 0)
    if n >= 10000:
        return f"{n / 10000:.1f}".rstrip("0").rstrip(".") + "万"
    return f"{n:,}"


def _line_chart(daily):
    """30 天折线（SVG，无图表库）。"""
    if not daily:
        return ""
    vals = [d["views"] for d in daily]
    mx = max(vals) or 1
    W, H, PAD = 100, 34, 3          # 用百分比坐标，随容器自适应
    n = len(vals)
    step = (W - PAD * 2) / max(n - 1, 1)

    pts = []
    for i, v in enumerate(vals):
        x = PAD + i * step
        y = H - PAD - (v / mx) * (H - PAD * 2)
        pts.append((x, y))

    poly = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
    area = f"{PAD},{H - PAD} " + poly + f" {pts[-1][0]:.2f},{H - PAD}"

    # 只标最高的几天，避免挤
    dots = ""
    peak = max(vals)
    for i, (x, y) in enumerate(pts):
        if vals[i] == peak and peak > 0:
            dots += (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.1" '
                     f'fill="var(--glass-active)"/>')
            dots += (f'<text x="{x:.2f}" y="{y - 2:.2f}" text-anchor="middle" '
                     f'font-size="2.6" fill="var(--glass-muted)">{vals[i]}</text>')

    # x 轴：首、中、尾三个日期
    xs = ""
    for idx, anchor in ((0, "start"), (n // 2, "middle"), (n - 1, "end")):
        x = PAD + idx * step
        xs += (f'<text x="{x:.2f}" y="{H - 0.4}" text-anchor="{anchor}" '
               f'font-size="2.4" fill="var(--glass-muted)">'
               f'{daily[idx]["date"][5:]}</text>')

    return f'''
    <svg class="cf-line" viewBox="0 0 {W} {H}" preserveAspectRatio="none"
         role="img" aria-label="近 30 天浏览趋势">
      <defs>
        <linearGradient id="cfGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="var(--glass-active)" stop-opacity=".28"/>
          <stop offset="100%" stop-color="var(--glass-active)" stop-opacity="0"/>
        </linearGradient>
      </defs>
      <polygon points="{area}" fill="url(#cfGrad)"/>
      <polyline points="{poly}" fill="none" stroke="var(--glass-active)"
                stroke-width=".55" stroke-linejoin="round" stroke-linecap="round"
                vector-effect="non-scaling-stroke"/>
      {dots}
      {xs}
    </svg>'''


def _list(rows, key, empty):
    if not rows:
        return f'<span class="ds-empty">{empty}</span>'
    mx = max(r["views"] for r in rows) or 1
    out = ""
    for r in rows[:6]:
        name = html.escape(str(r[key]))
        title = name if len(name) <= 42 else name[:42] + "…"
        out += (f'<li><span class="ds-k cf-k" title="{name}">{title}</span>'
                f'<span class="ds-track"><i style="width:{r["views"] / mx * 100:.0f}%"></i></span>'
                f'<span class="ds-v">{_fmt(r["views"])}</span></li>')
    return f'<ul class="ds-rows">{out}</ul>'


def render():
    d = load()
    if not d:
        return '''
    <div class="ds-card ds-block" id="cf-block">
      <div class="ds-h">访问趋势</div>
      <div class="ds-note" style="margin-top:0">
        Cloudflare 已接入并在记录，但趋势数据还没拉到。配置 API Token 后这里会显示
        近 30 天曲线、热门页面、来源和地区。
      </div>
    </div>'''

    daily = d.get("daily") or []
    views = _fmt(d.get("total_views", 0))
    visits = _fmt(d.get("total_visits", 0))
    gen = d.get("generated", "")

    return f'''
    <div class="ds-card ds-block" id="cf-block">
      <div class="ds-h">访问趋势
        <span class="cf-sub">近 30 天 · 浏览 {views} · 访问 {visits}</span>
      </div>
      {_line_chart(daily)}
    </div>

    <div class="ds-two">
      <div class="ds-card ds-block">
        <div class="ds-h">热门页面</div>
        {_list(d.get("paths"), "path", "这 30 天还没有页面浏览记录")}
      </div>
      <div class="ds-card ds-block">
        <div class="ds-h">访问来源</div>
        {_list(d.get("refs"), "host", "还没有来源数据")}
      </div>
    </div>

    <div class="ds-card ds-block">
      <div class="ds-h">访问地区</div>
      {_list(d.get("countries"), "name", "还没有地区数据")}
      <div class="ds-note">数据来自 Cloudflare Web Analytics，更新于 {gen}</div>
    </div>'''
