/* 手机端导航整合：左上风车接管右侧汉堡。
   主题的汉堡（#toggle-menu）不是按屏幕宽度出现的，而是当导航栏放不下菜单时
   由 main.js 给 #nav 加 .hide-menu 才显示——手机上几乎必然命中，窄桌面窗口也会。
   它打开的 #sidebar-menus 抽屉里有「站点统计 + 显示模式 + 分组菜单 + 标签云」，
   和风车的 hover 面板高度重合，于是两处入口只留风车。

   做法：
   1. 汉堡可见时给 <body> 加 .windmill-nav，样式表据此隐藏汉堡、关掉风车的
      hover 面板、把抽屉改成从左侧滑出（细节见 css/glass.css 同名小节）。
   2. 点风车时复用主题绑在汉堡上的打开逻辑，不另写一份抽屉动画。

   汉堡元素必须留在 DOM：main.js 的 openMobileMenu()/refreshFn() 要给它绑事件，
   resize 时还用 anzhiyu.isHidden() 判断要不要关抽屉，所以不能 display:none 了事。 */
(function () {
  var CLASS = "windmill-nav";

  function hamburger() {
    return document.getElementById("toggle-menu");
  }

  /* 主题的判定逻辑（js/main.js adjustMenu）：窗口 ≤768px 或菜单放不下时，
     给 #nav 加 .hide-menu，CSS 才把汉堡显示出来。所以这里必须读 #nav 的类，
     不能读汉堡自身的 computed display——本脚本的样式会把汉堡隐掉，读出来永远是 none。 */
  function navWantsHamburger() {
    var nav = document.getElementById("nav");
    return !!(nav && nav.classList.contains("hide-menu") && hamburger());
  }

  function sync() {
    var on = navWantsHamburger();
    document.body.classList.toggle(CLASS, on);
    // 抽屉本该由汉堡控制；一旦风车接手，用户手上可能还开着抽屉，
    // 切到宽屏时把它收掉，免得留一个关不掉的侧栏。
    if (!on) {
      var menus = document.getElementById("sidebar-menus");
      if (menus && menus.classList.contains("open")) {
        menus.classList.remove("open");
      }
    }
  }

  // 只在没挂这个类的时候接管点击：类由 CSS 隐藏汉堡，但判断必须用
  // body 的类而不是汉堡自身的 display——一旦隐藏，visibility 一类的
  // 计算值就不可靠了。
  document.addEventListener(
    "click",
    function (e) {
      if (!document.body.classList.contains(CLASS)) return;
      var target = e.target;
      if (!target || !target.closest) return;
      var btn = target.closest("#nav .back-home-button");
      if (!btn) return;
      // 点到风车面板里的条目时保持原生跳转
      if (target.closest(".back-menu-list-groups")) return;
      e.preventDefault();
      e.stopPropagation();
      var h = hamburger();
      if (h) h.click();
    },
    true
  );

  function boot() {
    sync();
    window.addEventListener("resize", sync);
    // 主题的 adjustMenu 在 refreshFn/initAdjust 里跑，可能晚于本脚本首帧，
    // 观察 #nav 的 class 变化再同步一次。
    var nav = document.getElementById("nav");
    if (nav && window.MutationObserver) {
      new MutationObserver(sync).observe(nav, { attributes: true, attributeFilter: ["class"] });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
  // PJAX 换页后 #nav 会被就地改写，主题重跑 adjustMenu，再对齐一次。
  window.addEventListener("load", sync);
  document.addEventListener("pjax:complete", sync);
})();
