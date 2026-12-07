/* Borling · 页脚一行式运行状态
   数据源：https://status.borling.vip/api/data（UptimeFlare，CORS 全开）
   形态：小圆点 + 一行字，5 分钟刷新一次，等价于安知鱼页脚那颗绿点，
   但不依赖 Uptime Kuma 的 heartbeat 接口。
   状态：ok=全部在线 / partial=有服务掉线 / error=接口取不到。 */
(function () {
  'use strict';

  var ENDPOINT = 'https://status.borling.vip/api/data';
  var PAGE = 'https://status.borling.vip';
  var REFRESH = 5 * 60 * 1000;
  var TIMEOUT = 8000;
  var TEXTS = {
    loading: '状态获取中...',
    ok: '所有业务正常',
    partial: '部分服务异常',
    error: '状态获取失败'
  };

  var state = 'loading';
  var lastFetch = 0;
  var observer = null;

  function ensure() {
    // 挂在「©2020 - 2026 By Borling」右边：插进 .footer-bar-left 里
    // #footer-bar-tips 的后面，跟版权行同排。找不到版权块时退回右侧栏。
    var anchor = document.querySelector('#footer-bar-tips');
    var host = anchor && anchor.parentElement;
    var bar = host || document.querySelector('#footer-bar .footer-bar-right');
    if (!bar) return null;

    var el = bar.querySelector('.borling-status-dot');
    if (el) return el;

    el = document.createElement('a');
    el.className = 'borling-status-dot';
    el.href = PAGE;
    el.target = '_blank';
    el.rel = 'noopener';
    el.title = '查看我的项目状态';
    el.setAttribute('aria-label', '项目运行状态');
    el.setAttribute('role', 'status');

    var dot = document.createElement('span');
    dot.className = 'bsd-dot';
    dot.setAttribute('aria-hidden', 'true');

    var text = document.createElement('span');
    text.className = 'bsd-text';

    el.appendChild(dot);
    el.appendChild(text);
    if (bar.contains(anchor)) {
      anchor.insertAdjacentElement('afterend', el);
    } else {
      bar.appendChild(el);
    }
    return el;
  }

  function paint() {
    var el = ensure();
    var label = TEXTS[state] || '';
    if (el) {
      el.setAttribute('data-state', state);
      var text = el.querySelector('.bsd-text');
      if (text && text.textContent !== label) text.textContent = label;
    }
    document.documentElement.setAttribute('data-bsd-state', state);
  }

  function load() {
    lastFetch = Date.now();
    var ctl = typeof AbortController === 'function' ? new AbortController() : null;
    var timer = ctl ? setTimeout(function () { ctl.abort(); }, TIMEOUT) : null;

    fetch(ENDPOINT, {
      cache: 'no-store',
      mode: 'cors',
      signal: ctl ? ctl.signal : undefined
    })
      .then(function (res) {
        if (timer) clearTimeout(timer);
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        if (!data || typeof data.down !== 'number') {
          state = 'error';
        } else {
          state = data.down === 0 ? 'ok' : 'partial';
        }
        paint();
      })
      .catch(function () {
        if (timer) clearTimeout(timer);
        state = 'error';
        paint();
      });
  }

  function watch() {
    if (observer || typeof MutationObserver !== 'function' || !document.body) return;
    var pending = false;
    observer = new MutationObserver(function () {
      if (pending) return;
      pending = true;
      requestAnimationFrame(function () {
        pending = false;
        if (!document.querySelector('#footer-bar .borling-status-dot')) paint();
      });
    });
    observer.observe(document.body, { childList: true, subtree: true });
  }

  function boot() {
    paint();
    watch();
    load();
    setInterval(function () {
      if (document.visibilityState === 'hidden') return;
      if (Date.now() - lastFetch < REFRESH - 5000) return;
      load();
    }, REFRESH);
  }

  // pjax 换页会替换 footer，重新挂一次（有节流，不重复请求）
  document.addEventListener('pjax:complete', function () {
    paint();
    watch();
    if (Date.now() - lastFetch > REFRESH - 5000) load();
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
