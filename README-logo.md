# 左上角 SVG 字标（发版后加工）

源码模板 `nav.pug` 里只有纯文本站点名，所以这份字标是**发版后**用 `apply_logo.py`
塞进每页 `.title` 里的内联 SVG（`logo.svg`）。样式规则在 `css/glass.css` 的
`#nav #site-name .title .site-logo`。

**每次从 Hexo 源码重新 `hexo g` 之后必须再跑一次：**

    python3 apply_logo.py        # 幂等，可重复跑
    python3 apply_logo.py --dry  # 只看会改多少页

否则字标会变回纯文本「Hello！Borling」（2026-12-07 就是这么丢的）。
