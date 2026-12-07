#!/usr/bin/env python3
"""Verify the footer status dot renders and switches state.

Usage: /home/box/imgvenv/bin/python verify_status_dot.py [base_url]

Checks:
  1. element exists inside #footer-bar .footer-bar-right
  2. live /api/data actually drives the state (not stuck on loading)
  3. simulated ok / partial / error states paint the right colours
  4. dot + text stay on one line and inside the footer at 1280 / 768 / 390
Saves screenshots to /tmp/bsd-*.png
"""
import json
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
CHROME = "/home/box/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome"

PROBE = """() => {
  const el = document.querySelector('#footer-bar .borling-status-dot');
  if (!el) return {found: false};
  const dot = el.querySelector('.bsd-dot');
  const text = el.querySelector('.bsd-text');
  const r = el.getBoundingClientRect();
  const fr = document.querySelector('#footer-bar').getBoundingClientRect();
  const ds = getComputedStyle(dot);
  return {
    found: true,
    state: el.getAttribute('data-state'),
    label: text ? text.textContent : null,
    dotColor: ds.backgroundColor,
    dotShadow: ds.boxShadow,
    textColor: getComputedStyle(text).color,
    width: Math.round(r.width),
    height: Math.round(r.height),
    overflowRight: Math.round(r.right - fr.right),
    overflowBottom: Math.round(r.bottom - fr.bottom),
    sameLine: Math.abs(r.top - text.getBoundingClientRect().top) < 14,
  };
}"""


def run():
    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])

        for label, width, height in [("desktop", 1280, 900), ("tablet", 768, 900), ("mobile", 390, 844)]:
            page = browser.new_page(viewport={"width": width, "height": height})
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))

            def route(r):
                url = r.request.url
                if url.startswith("http://127.0.0.1") or "status.borling.vip" in url:
                    r.continue_()
                else:
                    r.abort()

            page.route("**/*", route)
            page.goto(BASE + "/", wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(9000)

            live = page.evaluate(PROBE)
            results[label] = {"live": live, "console_errors": errors[:5]}

            if label == "desktop":
                # 三种状态各自的颜色
                for state in ("ok", "partial", "error", "loading"):
                    page.evaluate(
                        """(s) => {
                          const el = document.querySelector('#footer-bar .borling-status-dot');
                          el.setAttribute('data-state', s);
                        }""",
                        state,
                    )
                    page.wait_for_timeout(250)
                    results.setdefault("states", {})[state] = page.evaluate(PROBE)
                    page.screenshot(path=f"/tmp/bsd-{state}.png",
                                    clip={"x": 0, "y": height - 120, "width": width, "height": 120})

            page.screenshot(path=f"/tmp/bsd-{label}.png", full_page=False)
            page.close()

        browser.close()
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
