#!/usr/bin/env python3
"""Playwright 레이아웃·시각 점검 — 폭 7종 가로 넘침 0, 겹치는 글자 0, 계산기 동작, 스크린샷 저장.

    python3 scripts/visual_check.py
    python3 scripts/visual_check.py --screenshots-only   # 대표 스크린샷만 다시 찍기

- app/ 폴더를 로컬 HTTP 로 띄워(상대 경로·폰트 로딩을 실제와 같게) 검사한다.
- 결과: screenshots/visual_report.json, screenshots/*.png
- 넘침·겹침·콘솔 오류·동작 불일치가 하나라도 있으면 종료 코드 1.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import socketserver
import sys
import threading
from pathlib import Path

# pip install playwright && playwright install chromium 필요
from playwright.sync_api import sync_playwright  # noqa: E402

APP_DIR = Path(__file__).resolve().parent.parent
SHOT_DIR = APP_DIR / "screenshots"
WIDTHS = [320, 360, 390, 430, 768, 900, 1280]
MOBILE_H = 844
DESKTOP_H = 900

OVERFLOW_JS = r"""
() => {
  const vw = document.documentElement.clientWidth;
  const out = {
    scrollWidth: document.documentElement.scrollWidth,
    bodyScrollWidth: document.body.scrollWidth,
    innerWidth: window.innerWidth,
    offenders: [],
  };
  for (const el of document.querySelectorAll('body *')) {
    if (el.classList && el.classList.contains('skip')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.right > vw + 1 || (r.left < -1 && r.right > 0)) {
      let p = el.parentElement, inScroll = false;
      while (p && p !== document.body) {
        const pcs = getComputedStyle(p);
        if (pcs.overflowX === 'auto' || pcs.overflowX === 'scroll') { inScroll = true; break; }
        p = p.parentElement;
      }
      if (!inScroll) out.offenders.push({
        tag: el.tagName, cls: String(el.className || '').slice(0, 40),
        left: Math.round(r.left), right: Math.round(r.right),
        text: (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 32),
      });
    }
  }
  out.offenders = out.offenders.slice(0, 15);
  return out;
}
"""

OVERLAP_JS = r"""
() => {
  const rects = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const raw = n.textContent || '';
    if (!raw.trim()) continue;
    const el = n.parentElement;
    if (!el) continue;
    if (el.closest('script, style, noscript, [aria-hidden="true"], details:not([open]), .sr-only')) continue;
    if (el.classList && el.classList.contains('skip')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    const list = range.getClientRects();
    for (const r of list) {
      if (r.width < 3 || r.height < 3) continue;
      rects.push({ x: r.left + window.scrollX, y: r.top + window.scrollY, w: r.width, h: r.height,
                   text: raw.trim().replace(/\s+/g, ' ').slice(0, 24), tag: el.tagName });
    }
  }
  const hits = [];
  // 글자 상자(em box)의 위아래 18%는 실제 잉크가 닿지 않는다 — 그만큼 줄여 "잉크가 겹치는가"로 본다.
  const T = 0.18;
  const trim = (r) => ({ x: r.x, y: r.y + r.h * T, w: r.w, h: r.h * (1 - 2 * T) });
  const tr = rects.map(trim);
  for (let i = 0; i < tr.length; i++) {
    const a = tr[i];
    for (let j = i + 1; j < tr.length; j++) {
      const b = tr[j];
      const ox = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
      const oy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
      if (ox > 2 && oy > 2) {
        const inter = ox * oy;
        const minArea = Math.min(a.w * a.h, b.w * b.h);
        if (inter / minArea > 0.15 && oy > 0.35 * Math.min(a.h, b.h)) {
          hits.push({ a: rects[i].text, b: rects[j].text, ratio: Math.round(inter / minArea * 100) / 100,
                      ox: Math.round(ox), oy: Math.round(oy) });
          if (hits.length >= 30) return hits;
        }
      }
    }
  }
  return hits;
}
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args, **kwargs):
        pass


class QuietServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def discover_pages() -> list[str]:
    pages = ["index.html"]
    for sub in ("q", "app", "c"):
        d = APP_DIR / sub
        if d.is_dir():
            pages += sorted(f"{sub}/{p.name}" for p in d.glob("*.html"))
    for p in ("fees.html", "about.html"):
        if (APP_DIR / p).exists():
            pages.append(p)
    return pages


def run_visual(do_matrix=True, do_shots=True) -> dict:
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    pages = discover_pages()
    handler = functools.partial(QuietHandler, directory=str(APP_DIR))
    srv = QuietServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}/"
    report = {"pages": pages, "widths": WIDTHS, "overflow": [], "overlaps": [], "console_errors": [],
              "interactions": {}, "screenshots": [], "pass": True}

    with sync_playwright() as p:
        browser = p.chromium.launch()
        # ---------------- 폭 매트릭스: 넘침 + 겹침 ----------------
        if do_matrix:
            page = browser.new_page()
            errs = []
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            for w in WIDTHS:
                page.set_viewport_size({"width": w, "height": MOBILE_H if w < 700 else DESKTOP_H})
                for path in pages:
                    errs.clear()
                    page.goto(base + path, wait_until="load")
                    page.evaluate("document.fonts.ready")
                    page.wait_for_timeout(60)
                    ov = page.evaluate(OVERFLOW_JS)
                    if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScrollWidth"] > ov["innerWidth"] + 1 or ov["offenders"]:
                        report["overflow"].append({"path": path, "width": w, "scrollWidth": ov["scrollWidth"],
                                                   "innerWidth": ov["innerWidth"], "offenders": ov["offenders"]})
                    if w in (320, 390, 768, 1280):
                        hits = page.evaluate(OVERLAP_JS)
                        if hits:
                            report["overlaps"].append({"path": path, "width": w, "hits": hits[:10]})
                    if errs:
                        report["console_errors"].append({"path": path, "width": w, "errors": errs[:5]})
            page.close()

        # ---------------- 계산기·필터 동작 ----------------
        page = browser.new_page(viewport={"width": 390, "height": MOBILE_H})
        errs = []
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.goto(base + "index.html", wait_until="load")
        page.evaluate("document.fonts.ready")
        inter = {}
        inter["initial_whole"] = page.inner_text("#result-whole")
        inter["initial_fee_line"] = page.inner_text("#result-fee-line")
        page.fill("#amount", "500000")
        inter["after_amount_whole"] = page.inner_text("#result-whole")
        page.select_option("#app-select", "sontax-app")
        inter["sontax_fee_line"] = page.inner_text("#result-fee-line")
        inter["sontax_hypo_hidden"] = page.evaluate("document.getElementById('hypo-box').hidden")
        page.select_option("#app-select", "samjjomsam")
        page.fill("#hypo-rate", "10")
        inter["hypo_fee_line"] = page.inner_text("#result-fee-line")
        inter["hypo_net"] = page.inner_text("#result-net")
        page.click("#hypo-clear")
        inter["cleared_fee_line"] = page.inner_text("#result-fee-line")
        # 앱 알약 버튼 · 금액 빠른 선택 · 슬라이더
        page.click('.app-pill[data-app="sontax-app"]')
        inter["pill_sontax_fee_line"] = page.inner_text("#result-fee-line")
        inter["pill_sontax_select"] = page.eval_on_selector("#app-select", "el => el.value")
        inter["pill_sontax_pressed"] = page.get_attribute('.app-pill[data-app="sontax-app"]', "aria-pressed")
        page.click('.app-pill[data-app="samjjomsam"]')
        inter["pill_sam_select"] = page.eval_on_selector("#app-select", "el => el.value")
        page.click('.q-amt[data-amount="1000000"]')
        inter["quick_whole"] = page.inner_text("#result-whole")
        page.evaluate("() => { const r = document.getElementById('amount-range'); r.value = '700000'; r.dispatchEvent(new Event('input', {bubbles:true})); }")
        inter["slider_whole"] = page.inner_text("#result-whole")
        inter["slider_amount"] = page.input_value("#amount")
        # 필터
        page.click('.filter .chip[data-filter="private"]')
        inter["private_visible"] = page.evaluate("document.querySelectorAll('#rank-ledger .ledger-row:not([hidden])').length")
        page.click('.filter .chip[data-filter="public"]')
        inter["public_visible"] = page.evaluate("document.querySelectorAll('#rank-ledger .ledger-row:not([hidden])').length")
        page.click('.filter .chip[data-filter="all"]')
        inter["all_visible"] = page.evaluate("document.querySelectorAll('#rank-ledger .ledger-row:not([hidden])').length")
        inter["fonts"] = page.evaluate("[...document.fonts].map(f => f.family + ':' + f.status).join(', ')")
        inter["console_errors"] = errs
        report["interactions"] = inter
        page.close()

        checks = {
            "whole_initial": inter["initial_whole"] == "300,000",
            "fee_pending_initial": "수수료율 확인 중" in inter["initial_fee_line"],
            "amount_updates": inter["after_amount_whole"] == "500,000",
            "sontax_free": "수수료 0원" in inter["sontax_fee_line"] and "500,000원" in inter["sontax_fee_line"] and inter["sontax_hypo_hidden"] is True,
            "hypo_fee": "50,000원" in inter["hypo_fee_line"] and "10%" in inter["hypo_fee_line"],
            "hypo_net": "450,000원" in inter["hypo_net"] and "50,000원" in inter["hypo_net"],
            "hypo_cleared": "수수료율 확인 중" in inter["cleared_fee_line"],
            "filter_counts": inter["private_visible"] == 5 and inter["public_visible"] == 5 and inter["all_visible"] == 10,
            "app_pill_sync": (inter["pill_sontax_select"] == "sontax-app" and "수수료 0원" in inter["pill_sontax_fee_line"]
                              and inter["pill_sontax_pressed"] == "true" and inter["pill_sam_select"] == "samjjomsam"),
            "quick_amount": inter["quick_whole"] == "1,000,000",
            "slider_amount": inter["slider_whole"] == "700,000" and inter["slider_amount"] == "700,000",
            "no_console_errors": not errs,
            "fonts_loaded": "HGD Sans:loaded" in inter["fonts"],
        }
        report["interaction_checks"] = checks

        # ---------------- 대표 스크린샷 ----------------
        if do_shots:
            shots = [
                ("index.html", 1280, DESKTOP_H, "desktop-home-1280.png", True),
                ("index.html", 390, MOBILE_H, "mobile-home-390.png", True),
                ("index.html", 320, MOBILE_H, "mobile-home-320.png", True),
                ("q/finance-tax-best-general.html", 390, MOBILE_H, "mobile-question-390.png", True),
                ("q/finance-tax-best-general.html", 1280, DESKTOP_H, "desktop-question-1280.png", False),
                ("app/samjjomsam.html", 390, MOBILE_H, "mobile-app-390.png", True),
                ("app/sontax-app.html", 1280, DESKTOP_H, "desktop-app-1280.png", False),
                ("c/software-finance-tax.html", 1280, DESKTOP_H, "desktop-category-1280.png", True),
                ("c/software-finance-tax.html", 390, MOBILE_H, "mobile-category-390.png", True),
                ("fees.html", 1280, DESKTOP_H, "desktop-fees-1280.png", True),
                ("fees.html", 390, MOBILE_H, "mobile-fees-390.png", True),
                ("about.html", 1280, DESKTOP_H, "desktop-about-1280.png", False),
            ]
            for path, w, h, fname, full in shots:
                pg = browser.new_page(viewport={"width": w, "height": h})
                pg.goto(base + path, wait_until="load")
                pg.evaluate("document.fonts.ready")
                pg.wait_for_timeout(120)
                pg.screenshot(path=str(SHOT_DIR / fname), full_page=full)
                report["screenshots"].append(fname)
                pg.close()

        browser.close()
    srv.shutdown()

    report["pass"] = bool(not report["overflow"] and not report["overlaps"] and not report["console_errors"]
                          and all(report.get("interaction_checks", {}).values()))
    (SHOT_DIR / "visual_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    ap = argparse.ArgumentParser(description="Playwright 시각·레이아웃 점검")
    ap.add_argument("--skip-matrix", action="store_true", help="폭 매트릭스(넘침·겹침)를 건너뜀")
    ap.add_argument("--no-shots", action="store_true", help="스크린샷을 저장하지 않음")
    args = ap.parse_args()
    rep = run_visual(do_matrix=not args.skip_matrix, do_shots=not args.no_shots)
    print(f"pages: {len(rep['pages'])} · widths: {rep['widths']}")
    print(f"overflow findings: {len(rep['overflow'])} · overlap findings: {len(rep['overlaps'])} · console errors: {len(rep['console_errors'])}")
    for key, ok in rep.get("interaction_checks", {}).items():
        print(f"  [{'OK' if ok else 'FAIL'}] {key}")
    if rep["overflow"]:
        for item in rep["overflow"][:6]:
            print("  OVERFLOW", item["path"], item["width"], item["scrollWidth"], ">", item["innerWidth"], item["offenders"][:2])
    if rep["overlaps"]:
        for item in rep["overlaps"][:6]:
            print("  OVERLAP", item["path"], item["width"], item["hits"][:2])
    if rep["console_errors"]:
        print("  CONSOLE", rep["console_errors"][:3])
    print("PASS" if rep["pass"] else "FAIL", "→", SHOT_DIR / "visual_report.json")
    sys.exit(0 if rep["pass"] else 1)


if __name__ == "__main__":
    main()
