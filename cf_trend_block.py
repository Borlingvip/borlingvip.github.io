"""把 Cloudflare 趋势数据渲染成统计页区块。

make_stats.py 构建时调用；没有数据就显示占位，不编造。
"""
import json, os, html, math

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


def _nice_max(v):
    """把纵轴上限取成 1/2/2.5/5 × 10^n 的整数，避免刻度是 17 这种怪数。"""
    if v <= 4:
        return 4
    exp = math.floor(math.log10(v))
    base = 10 ** exp
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * base:
            return int(math.ceil(m * base))
    return int(math.ceil(10 * base))


def _smooth_path(pts):
    """单调三次插值（Fritsch–Carlson），不会在 0 处插出负值。"""
    n = len(pts)
    if n < 2:
        return ""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    dx = [xs[i + 1] - xs[i] for i in range(n - 1)]
    dy = [ys[i + 1] - ys[i] for i in range(n - 1)]
    m = [dy[i] / dx[i] if dx[i] else 0.0 for i in range(n - 1)]
    t = [0.0] * n
    t[0], t[-1] = m[0], m[-1]
    for i in range(1, n - 1):
        t[i] = 0.0 if m[i - 1] * m[i] <= 0 else (m[i - 1] + m[i]) / 2
    for i in range(n - 1):
        if m[i] == 0:
            t[i] = t[i + 1] = 0.0
            continue
        a, b = t[i] / m[i], t[i + 1] / m[i]
        s = a * a + b * b
        if s > 9:
            tau = 3 / math.sqrt(s)
            t[i], t[i + 1] = tau * a * m[i], tau * b * m[i]
    d = f"M {xs[0]:.2f},{ys[0]:.2f}"
    for i in range(n - 1):
        h = dx[i]
        d += (f" C {xs[i] + h / 3:.2f},{ys[i] + t[i] * h / 3:.2f}"
              f" {xs[i + 1] - h / 3:.2f},{ys[i + 1] - t[i + 1] * h / 3:.2f}"
              f" {xs[i + 1]:.2f},{ys[i + 1]:.2f}")
    return d


def _line_chart(daily):
    """30 天折线：真实像素坐标系 + 网格 + 纵轴刻度（SVG，无图表库）。"""
    if not daily:
        return ""

    # 采集刚开始时前面是整段 0：裁到首个有数据的日子前 2 天，避免一条贴底长直线
    first_nz = next((i for i, d in enumerate(daily) if d["views"]), None)
    start = 0 if first_nz is None else max(0, first_nz - 2)
    points = daily[start:]
    dropped = start

    vals = [d["views"] for d in points]
    n = len(vals)
    if max(vals) == 0:
        return ('<div class="cf-empty">这 ' + str(n) + ' 天还没有浏览记录，'
                '有了数据这里会自动长出曲线。</div>')

    # 数据只有两三天时画曲线没意义（会被拉成尖三角），先给数字，攒够 4 天再出图
    if n < 4:
        rows = "".join(
            f'<li><span class="ds-k">{p["date"][5:]}</span>'
            f'<span class="ds-track"><i style="width:'
            f'{p["views"] / (max(vals) or 1) * 100:.0f}%"></i></span>'
            f'<span class="ds-v">{p["views"]}</span></li>'
            for p in reversed(points))
        return (f'<ul class="ds-rows">{rows}</ul>'
                '<div class="cf-note">刚接入统计，满 4 天后自动切换成趋势曲线。</div>')

    W, H = 860, 260
    L, R, T, B = 52, 18, 22, 34
    pw, ph = W - L - R, H - T - B
    ymax = _nice_max(max(vals))
    step_x = pw / max(n - 1, 1)

    def sx(i):
        return L + i * step_x

    def sy(v):
        return T + ph - (v / ymax) * ph

    # 横向网格 + 纵轴刻度
    grid = ""
    ticks = 4
    for k in range(ticks + 1):
        v = ymax * k / ticks
        y = sy(v)
        vt = f"{int(v)}" if v == int(v) else f"{v:g}"
        grid += (f'<line x1="{L}" y1="{y:.1f}" x2="{W - R}" y2="{y:.1f}" '
                 f'class="cf-grid"/>')
        grid += (f'<text x="{L - 10}" y="{y + 3.5:.1f}" text-anchor="end" '
                 f'class="cf-tick">{vt}</text>')

    pts = [(sx(i), sy(v)) for i, v in enumerate(vals)]
    line = _smooth_path(pts)
    area = (line + f" L {pts[-1][0]:.2f},{T + ph:.2f}"
                 f" L {pts[0][0]:.2f},{T + ph:.2f} Z")

    # 每个点都点一个小圆点，避免平滑曲线把离散日数据画成"连续分布"
    dots_all = ""
    if n <= 62:
        for i, (x, y) in enumerate(pts):
            if vals[i]:
                dots_all += (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.1" '
                             f'class="cf-dot cf-dot-s"/>')

    # 悬停提示（原生 title）+ 峰值/末点标注
    hot = ""
    for i, (x, y) in enumerate(pts):
        hot += (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="10" fill="transparent">'
                f'<title>{points[i]["date"]}　浏览 {vals[i]}　访问 '
                f'{points[i].get("visits", 0)}</title></circle>')

    peak_i = vals.index(max(vals))
    last_i = n - 1
    dot = (f'<circle cx="{pts[last_i][0]:.2f}" cy="{pts[last_i][1]:.2f}" r="4" '
           f'class="cf-dot"/>')
    lab = ""
    if vals[last_i]:
        lab += (f'<text x="{pts[last_i][0]:.2f}" y="{pts[last_i][1] - 12:.2f}" '
                f'text-anchor="end" class="cf-lab">{vals[last_i]}</text>')
    if peak_i != last_i and max(vals) > 0:
        lab += (f'<circle cx="{pts[peak_i][0]:.2f}" cy="{pts[peak_i][1]:.2f}" '
                f'r="3.5" class="cf-dot cf-dot-peak"/>')
        lab += (f'<text x="{pts[peak_i][0]:.2f}" y="{pts[peak_i][1] - 10:.2f}" '
                f'text-anchor="middle" class="cf-lab cf-lab-peak">'
                f'{vals[peak_i]}</text>')

    # x 轴：等距 5 个日期，避免挤在一起
    xs = ""
    want = 5 if n >= 5 else n
    idxs = sorted({round(i * (n - 1) / max(want - 1, 1)) for i in range(want)})
    for j, i in enumerate(idxs):
        anchor = "start" if j == 0 else ("end" if j == len(idxs) - 1 else "middle")
        xs += (f'<text x="{sx(i):.2f}" y="{H - 12}" text-anchor="{anchor}" '
               f'class="cf-tick">{points[i]["date"][5:]}</text>')

    note = ""
    if dropped:
        note = (f'<div class="cf-note">前面 {dropped} 天还没开始记录，已省略。</div>')

    return f'''
    <svg class="cf-line" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet"
         role="img" aria-label="近 {n} 天浏览趋势">
      <defs>
        <linearGradient id="cfGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="var(--glass-active)" stop-opacity=".26"/>
          <stop offset="100%" stop-color="var(--glass-active)" stop-opacity="0"/>
        </linearGradient>
      </defs>
      {grid}
      <path d="{area}" fill="url(#cfGrad)"/>
      <path d="{line}" fill="none" stroke="var(--glass-active)" stroke-width="2.2"
            stroke-linecap="round" stroke-linejoin="round"/>
      {dots_all}{dot}{lab}{hot}
      {xs}
    </svg>{note}'''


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
        <span class="cf-sub">近 30 天 · 浏览 {views} · 访问 {visits} · 折线为每日浏览</span>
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
