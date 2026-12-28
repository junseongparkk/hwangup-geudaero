#!/usr/bin/env python3
"""Playwright 레이아웃·시각·스크롤 모션 점검 — 폭 7종 가로 넘침 0, 겹치는 글자 0, 계산기 동작 100%, 모션 확인, 스크린샷.

    python3 scripts/visual_check.py
    python3 scripts/visual_check.py --skip-matrix --no-shots   # 계산기·모션만 빠르게

- app/ 폴더를 로컬 HTTP 로 띄워(상대 경로·폰트 로딩을 실제와 같게) 검사한다.
- 스크린샷은 페이지를 끝까지 훑어 등장 모션·카운트업·막대 성장을 모두 끝낸 '드러난 상태'에서 찍는다.
- 모션은 `prefers-reduced-motion: reduce` 와 JS 없는 HTML 을 해치지 않는 방식(app.js 가 html.js 를 붙일 때만)이다.
- 결과: screenshots/visual_report.json, screenshots/*.png
- 넘침·겹침·콘솔 오류·동작·모션 불일치가 하나라도 있으면 종료 코드 1.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import socketserver
import sys
import threading
import time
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
    // 아직 등장 전(스크롤 전)이라 일부러 숨겨 둔 글자는 화면에 보이지 않는다
    if (el.closest('[data-reveal]:not(.is-in)')) continue;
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

# 페이지를 위→아래로 훑어 IntersectionObserver 등장을 모두 발동시키고 맨 위로 돌아온다.
REVEAL_SCROLL_JS = r"""
async () => {
  const sleep = (ms) => new Promise(r => setTimeout(r, ms));
  const h = document.documentElement.scrollHeight;
  const vh = window.innerHeight;
  const step = Math.max(220, Math.floor(vh * 0.72));
  for (let y = 0; y < h; y += step) {
    window.scrollTo({ top: y, behavior: 'instant' });
    await sleep(70);
  }
  window.scrollTo({ top: h, behavior: 'instant' });
  await sleep(200);
  window.scrollTo({ top: 0, behavior: 'instant' });
  await sleep(140);
  return document.querySelectorAll('[data-reveal]').length;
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


def stable_text(page, selector: str, timeout: float = 2500.0) -> str:
    """부드럽게 굴러가는 숫자(rAF 트윈)가 멈춘 뒤의 글자를 읽는다 — 같은 값 3번 연속이면 완료."""
    deadline = time.time() + timeout / 1000.0
    prev2 = prev = None
    cur = page.inner_text(selector)
    while time.time() < deadline:
        cur = page.inner_text(selector)
        if cur == prev == prev2:
            return cur
        prev2, prev = prev, cur
        page.wait_for_timeout(70)
    return cur


def reveal_whole_page(page) -> None:
    """등장 모션·카운트업·막대 성장을 페이지 전체에서 끝낸 상태로 만든다(scroll-behavior: smooth 무시하고 즉시 이동)."""
    page.evaluate(REVEAL_SCROLL_JS)
    try:
        page.wait_for_function("document.querySelectorAll('[data-reveal]:not(.is-in)').length === 0", timeout=4000)
    except Exception:
        pass
    page.wait_for_timeout(1750)


def run_visual(do_matrix=True, do_shots=True) -> dict:
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    pages = discover_pages()
    handler = functools.partial(QuietHandler, directory=str(APP_DIR))
    srv = QuietServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}/"
    report = {"pages": pages, "widths": WIDTHS, "overflow": [], "overlaps": [], "console_errors": [], "console_warnings": [],
              "interactions": {}, "motion": {}, "screenshots": [], "pass": True}

    with sync_playwright() as p:
        browser = p.chromium.launch()
        # ---------------- 폭 매트릭스: 넘침 + 겹침 ----------------
        if do_matrix:
            page = browser.new_page()
            errs = []
            warns = []
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("console", lambda m: warns.append(m.text) if m.type == "warning" else None)
            page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            for w in WIDTHS:
                page.set_viewport_size({"width": w, "height": MOBILE_H if w < 700 else DESKTOP_H})
                for path in pages:
                    errs.clear()
                    warns.clear()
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
                    if warns:
                        report["console_warnings"].append({"path": path, "width": w, "warnings": warns[:5]})
            page.close()

        # ---------------- 계산기·필터 동작 (부드러운 숫자 트윈이 멈춘 뒤 읽는다) ----------------
        page = browser.new_page(viewport={"width": 390, "height": MOBILE_H})
        errs = []
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(base + "index.html", wait_until="load")
        page.evaluate("document.fonts.ready")
        inter = {}
        inter["initial_whole"] = stable_text(page, "#result-whole")
        inter["initial_fee_line"] = stable_text(page, "#result-fee-line")
        inter["initial_tag"] = stable_text(page, "#result-app-tag")
        inter["compare_label"] = stable_text(page, ".result-primary .r-label")
        inter["initial_basis"] = stable_text(page, "#result-basis")
        page.fill("#amount", "500000")
        inter["after_amount_whole"] = stable_text(page, "#result-whole")
        page.select_option("#app-select", "sontax-app")
        inter["sontax_fee_line"] = stable_text(page, "#result-fee-line")
        inter["sontax_hypo_hidden"] = page.evaluate("document.getElementById('hypo-box').hidden")
        inter["sontax_basis"] = stable_text(page, "#result-basis")
        page.select_option("#app-select", "samjjomsam")
        inter["sam_tag"] = stable_text(page, "#result-app-tag")
        inter["range_fee_line"] = stable_text(page, "#result-fee-line")
        inter["range_net"] = stable_text(page, "#result-net")
        inter["range_basis"] = stable_text(page, "#result-basis")
        inter["range_warn"] = stable_text(page, "#result-warn")
        inter["caution"] = stable_text(page, "#result-caution")
        # 비교 기준 라벨은 민간 앱을 골라도 그대로 남는다
        inter["compare_label_after_sam"] = stable_text(page, ".result-primary .r-label")
        page.fill("#hypo-rate", "10")
        inter["hypo_fee_line"] = stable_text(page, "#result-fee-line")
        inter["hypo_net"] = stable_text(page, "#result-net")
        page.click("#hypo-clear")
        inter["cleared_fee_line"] = stable_text(page, "#result-fee-line")
        inter["cleared_net"] = stable_text(page, "#result-net")
        # 범위형·부가세 별도·미확인 앱 각각의 계산 결과
        page.select_option("#app-select", "toss-income")
        inter["toss_income_fee_line"] = stable_text(page, "#result-fee-line")
        inter["toss_income_net"] = stable_text(page, "#result-net")
        inter["toss_income_warn"] = stable_text(page, "#result-warn")
        inter["toss_income_basis"] = stable_text(page, "#result-basis")
        page.select_option("#app-select", "deotsum")
        inter["deotsum_fee_line"] = stable_text(page, "#result-fee-line")
        inter["deotsum_net"] = stable_text(page, "#result-net")
        inter["deotsum_basis"] = stable_text(page, "#result-basis")
        page.select_option("#app-select", "toss")
        inter["toss_fee_line"] = stable_text(page, "#result-fee-line")
        inter["toss_net"] = stable_text(page, "#result-net")
        inter["toss_basis"] = stable_text(page, "#result-basis")
        page.select_option("#app-select", "kakaopay")
        inter["kakaopay_fee_line"] = stable_text(page, "#result-fee-line")
        inter["kakaopay_basis"] = stable_text(page, "#result-basis")
        page.select_option("#app-select", "samjjomsam")
        # 앱 알약 버튼 · 금액 빠른 선택 · 슬라이더
        page.click('.app-pill[data-app="sontax-app"]')
        inter["pill_sontax_fee_line"] = stable_text(page, "#result-fee-line")
        inter["pill_sontax_select"] = page.eval_on_selector("#app-select", "el => el.value")
        inter["pill_sontax_pressed"] = page.get_attribute('.app-pill[data-app="sontax-app"]', "aria-pressed")
        page.click('.app-pill[data-app="samjjomsam"]')
        inter["pill_sam_select"] = page.eval_on_selector("#app-select", "el => el.value")
        page.click('.q-amt[data-amount="1000000"]')
        inter["quick_whole"] = stable_text(page, "#result-whole")
        page.evaluate("() => { const r = document.getElementById('amount-range'); r.value = '700000'; r.dispatchEvent(new Event('input', {bubbles:true})); }")
        inter["slider_whole"] = stable_text(page, "#result-whole")
        inter["slider_amount"] = page.input_value("#amount")
        # 토스인컴: 100만 원 이상 → 고정 수수료 적용 가능(정액 비공개) 보류 / 100만 원 미만 → 15~20% 범위 + 최소 결제·저액 주의
        page.select_option("#app-select", "toss-income")
        page.fill("#amount", "1000000")
        inter["ti_hold_fee_line"] = stable_text(page, "#result-fee-line")
        inter["ti_hold_net"] = stable_text(page, "#result-net")
        inter["ti_hold_warn"] = stable_text(page, "#result-warn")
        inter["ti_hold_basis"] = stable_text(page, "#result-basis")
        page.fill("#amount", "800000")
        inter["ti_low_fee_line"] = stable_text(page, "#result-fee-line")
        inter["ti_low_net"] = stable_text(page, "#result-net")
        inter["ti_low_warn"] = stable_text(page, "#result-warn")
        page.fill("#amount", "500000")
        inter["ti_back_fee_line"] = stable_text(page, "#result-fee-line")
        # 필터
        inter["rows_total"] = page.evaluate("document.querySelectorAll('#rank-ledger .ledger-row').length")
        inter["rows_private"] = page.evaluate("document.querySelectorAll('#rank-ledger .ledger-row[data-kind=\"private\"]').length")
        inter["rows_public"] = page.evaluate("document.querySelectorAll('#rank-ledger .ledger-row[data-kind=\"public\"]').length")
        page.click('.filter .chip[data-filter="private"]')
        inter["private_visible"] = page.evaluate("document.querySelectorAll('#rank-ledger .ledger-row:not([hidden])').length")
        page.click('.filter .chip[data-filter="public"]')
        inter["public_visible"] = page.evaluate("document.querySelectorAll('#rank-ledger .ledger-row:not([hidden])').length")
        page.click('.filter .chip[data-filter="all"]')
        inter["all_visible"] = page.evaluate("document.querySelectorAll('#rank-ledger .ledger-row:not([hidden])').length")
        inter["fonts"] = page.evaluate("[...document.fonts].map(f => f.family + ':' + f.status).join(', ')")
        inter["console_errors"] = errs
        # 모바일 비교표 좌우 스크롤 안내 — 390에서는 보이고 1280에서는 숨김
        page.goto(base + "fees.html", wait_until="load")
        page.evaluate("document.fonts.ready")
        inter["hint_mobile_visible"] = page.evaluate(
            "(() => { const el = document.querySelector('.table-scroll-hint'); return !!el && getComputedStyle(el).display !== 'none' && (el.innerText || '').includes('표를 좌우로 밀어'); })()")
        page.set_viewport_size({"width": 1280, "height": DESKTOP_H})
        inter["hint_desktop_hidden"] = page.evaluate(
            "(() => { const el = document.querySelector('.table-scroll-hint'); return !!el && getComputedStyle(el).display === 'none'; })()")
        report["interactions"] = inter
        page.close()

        checks = {
            "whole_initial": inter["initial_whole"] == "300,000",
            "fee_free_initial": "별도 이용료 안내 확인되지 않음" in inter["initial_fee_line"] and "300,000원" in inter["initial_fee_line"],
            "public_initial_tag": inter["initial_tag"] == "공공 · 23/24회 · 공동 선두",
            "compare_basis_label": ("비교 기준" in inter["compare_label"] and "손택스 앱(공공)" in inter["compare_label"]
                                    and "별도 이용료 안내 확인되지 않음" in inter["compare_label"]
                                    and "비교 기준" in inter["compare_label_after_sam"]),
            "public_basis_shown": "판단 범위" in inter["initial_basis"] and "별도 이용료 안내" in inter["initial_basis"],
            "amount_updates": inter["after_amount_whole"] == "500,000",
            "sontax_free": "별도 이용료 안내 확인되지 않음" in inter["sontax_fee_line"] and "500,000원" in inter["sontax_fee_line"] and inter["sontax_hypo_hidden"] is True,
            "sontax_basis": "판단 범위" in inter["sontax_basis"] and "국세청" in inter["sontax_basis"],
            "sam_tag": inter["sam_tag"] == "민간 · 23/24회 · 공동 선두",
            "range_fee": "수수료 예상 범위" in inter["range_fee_line"] and "50,000~100,000원" in inter["range_fee_line"],
            "sam_reference_simulation": (inter["range_fee_line"].startswith("참고 시뮬레이션") and inter["range_fee_line"].count("참고 시뮬레이션") == 1
                                         and "2022년 공식 게시물의 10~20% 참고 범위 · 현재 적용 여부 미확인" in inter["range_basis"]
                                         and inter["range_net"].startswith("참고:")
                                         and "2022년 공식 게시물 참고 범위" in inter["range_warn"] and "최초 1회 결제" in inter["range_warn"]
                                         and "참고 시뮬레이션" not in inter["range_warn"]),
            "range_net": "삭감액 50,000~100,000원" in inter["range_net"] and "예상 실수령액 400,000~450,000원" in inter["range_net"],
            "range_basis": "확인일 2026-12-28" in inter["range_basis"] and "부가세 포함 여부 미확인" in inter["range_basis"],
            "caution_notice": inter["caution"].startswith("이 결과는 공개된 요율을 입력 금액에 적용한 단순 예상치입니다") and "결제 화면과 약관에서 확인하세요" in inter["caution"],
            "hypo_fee": "50,000원" in inter["hypo_fee_line"] and "10%" in inter["hypo_fee_line"],
            "hypo_net": "450,000원" in inter["hypo_net"] and "50,000원" in inter["hypo_net"],
            "hypo_cleared": "수수료 예상 범위" in inter["cleared_fee_line"] and "50,000~100,000원" in inter["cleared_fee_line"],
            "toss_income_range": ("75,000~100,000원" in inter["toss_income_fee_line"] and "15~20%" in inter["toss_income_fee_line"]
                                  and "400,000~425,000원" in inter["toss_income_net"] and "부가세 포함 여부 미확인" in inter["toss_income_basis"]),
            "toss_income_low_warn": ("100원" in inter["toss_income_warn"] and "900원" in inter["toss_income_warn"]
                                      and "ceil" in inter["toss_income_warn"] and "고정 수수료" in inter["toss_income_warn"]),
            "toss_income_hold": ("고정 수수료 적용 가능(정액 비공개) — 실제 금액은 결제 화면 확인" in inter["ti_hold_fee_line"]
                                 and "고정 수수료가 적용" in inter["ti_hold_net"] and "단순 곱셈으로 계산하지 않습니다" in inter["ti_hold_net"]
                                 and "100원" in inter["ti_hold_warn"] and "900원" in inter["ti_hold_warn"]
                                 and "부가세 포함 여부 미확인" in inter["ti_hold_basis"]),
            "toss_income_under_threshold": ("120,000~160,000원" in inter["ti_low_fee_line"] and "15~20%" in inter["ti_low_fee_line"]
                                            and "예상 실수령액 640,000~680,000원" in inter["ti_low_net"]
                                            and "100원" in inter["ti_low_warn"] and "900원" in inter["ti_low_warn"] and "ceil" in inter["ti_low_warn"]),
            "toss_income_returns": "75,000~100,000원" in inter["ti_back_fee_line"],
            "deotsum_vat": ("110,000원" in inter["deotsum_fee_line"] and "부가세 10%" in inter["deotsum_fee_line"]
                            and "390,000원" in inter["deotsum_net"] and "부가가치세 별도" in inter["deotsum_basis"]),
            "toss_pending": "수수료율 확인 중" in inter["toss_fee_line"] and "15~20%" in inter["toss_net"],
            "kakaopay_linked": ("수수료율 확인 중" in inter["kakaopay_fee_line"] and "SAVETAX" in inter["kakaopay_basis"]
                                and "10~30%" in inter["kakaopay_basis"]),
            "filter_counts": (inter["private_visible"] == inter["rows_private"] and inter["public_visible"] == inter["rows_public"]
                              and inter["all_visible"] == inter["rows_total"] and inter["rows_total"] >= 10
                              and inter["rows_private"] >= 1 and inter["rows_public"] >= 1),
            "app_pill_sync": (inter["pill_sontax_select"] == "sontax-app" and "별도 이용료 안내 확인되지 않음" in inter["pill_sontax_fee_line"]
                              and inter["pill_sontax_pressed"] == "true" and inter["pill_sam_select"] == "samjjomsam"),
            "quick_amount": inter["quick_whole"] == "1,000,000",
            "slider_amount": inter["slider_whole"] == "700,000" and inter["slider_amount"] == "700,000",
            "mobile_table_scroll_hint": inter["hint_mobile_visible"] is True and inter["hint_desktop_hidden"] is True,
            "no_console_errors": not errs,
            "fonts_loaded": "HGD Sans:loaded" in inter["fonts"],
        }
        report["interaction_checks"] = checks

        # ---------------- 스크롤 모션 점검 ----------------
        mpage = browser.new_page(viewport={"width": 1280, "height": DESKTOP_H})
        merrs = []
        mpage.on("console", lambda m: merrs.append(m.text) if m.type == "error" else None)
        mpage.on("pageerror", lambda e: merrs.append("pageerror: " + str(e)))
        mpage.goto(base + "index.html", wait_until="load")
        mpage.evaluate("document.fonts.ready")
        mpage.wait_for_timeout(220)
        motion = {}
        motion["nav_starts_light"] = not mpage.evaluate("document.querySelector('.masthead').classList.contains('is-dark')")
        mpage.evaluate(REVEAL_SCROLL_JS)
        try:
            mpage.wait_for_function("document.querySelectorAll('[data-reveal]:not(.is-in)').length === 0", timeout=4000)
        except Exception:
            pass
        mpage.wait_for_timeout(1750)
        motion["reveal_total"] = mpage.evaluate("document.querySelectorAll('[data-reveal]').length")
        motion["reveal_done"] = mpage.evaluate("document.querySelectorAll('[data-reveal].is-in').length")
        motion["count_total"] = mpage.evaluate("document.querySelectorAll('[data-count]').length")
        motion["count_done"] = mpage.evaluate("document.querySelectorAll('[data-count][data-counted=\"1\"]').length")
        motion["hero_stat_expected"] = mpage.evaluate("(() => { const el = document.querySelector('.hero .hf-num'); return el ? (el.getAttribute('data-count') || '') : ''; })()")
        motion["hero_stat_shown"] = mpage.evaluate("(document.querySelector('.hero .hf-num') || {textContent:''}).textContent.trim()")
        # 문서 중간에서 2px 진행선이 문서 비율만큼 자란다
        mpage.evaluate("() => { const h = document.documentElement.scrollHeight - window.innerHeight; window.scrollTo({ top: Math.round(h * 0.5), behavior: 'instant' }); }")
        mpage.wait_for_timeout(220)
        motion["progress_scale"] = mpage.evaluate("(() => { const t = getComputedStyle(document.querySelector('.scroll-progress')).transform; const m = new DOMMatrixReadOnly(t === 'none' ? undefined : t); return Math.round(m.a * 1000) / 1000; })()")
        # 히어로 패럴랙스(스크롤 연동 이동·축소·페이드)
        mpage.evaluate("window.scrollTo({ top: 320, behavior: 'instant' })")
        mpage.wait_for_timeout(180)
        motion["hero_parallax_opacity"] = mpage.evaluate("parseFloat(document.querySelector('[data-hero-copy]').style.opacity || '1')")
        motion["hero_parallax_transform"] = mpage.evaluate("document.querySelector('[data-hero-copy]').style.transform || ''")
        # 스토리 왼쪽 제목이 스크롤 중 상단에 붙어 있다
        mpage.evaluate("() => { const el = document.querySelector('#story'); const top = el.getBoundingClientRect().top + window.pageYOffset; window.scrollTo({ top: top + 260, behavior: 'instant' }); }")
        mpage.wait_for_timeout(200)
        motion["sticky_story_top"] = mpage.evaluate("Math.round(document.querySelector('.story-head').getBoundingClientRect().top)")
        # 다크 밴드가 내비게이션 아래에 들어오면 내비게이션이 어두워진다
        mpage.evaluate("() => { const el = document.querySelector('.band-dark'); const top = el.getBoundingClientRect().top + window.pageYOffset; window.scrollTo({ top: top + 6, behavior: 'instant' }); }")
        mpage.wait_for_timeout(420)
        motion["nav_dark_over_obsidian"] = mpage.evaluate("document.querySelector('.masthead').classList.contains('is-dark')")
        mpage.evaluate("window.scrollTo({ top: 0, behavior: 'instant' })")
        mpage.wait_for_timeout(420)
        motion["nav_light_again"] = not mpage.evaluate("document.querySelector('.masthead').classList.contains('is-dark')")
        hits = mpage.evaluate(OVERLAP_JS)
        motion["revealed_overlap_hits"] = len(hits)
        motion["console_errors"] = merrs
        report["motion"] = motion
        mpage.close()

        # prefers-reduced-motion: reduce 에서는 모든 내용이 처음부터 보이고 숫자는 최종값 그대로
        rpage = browser.new_page(viewport={"width": 1280, "height": DESKTOP_H}, reduced_motion="reduce")
        rpage.goto(base + "index.html", wait_until="load")
        rpage.evaluate("document.fonts.ready")
        rpage.wait_for_timeout(320)
        motion["reduce_reveal_opacity"] = rpage.evaluate("getComputedStyle(document.querySelector('.insight-head')).opacity")
        motion["reduce_hero_num"] = rpage.evaluate("document.querySelector('.hero .hf-num').textContent.trim()")
        motion["reduce_bar"] = rpage.evaluate(
            "(() => { const el = document.querySelector('.stage-card-public .sc-bar-fill'); if (!el) return null; "
            "const cs = getComputedStyle(el); const m = new DOMMatrixReadOnly(cs.transform === 'none' ? undefined : cs.transform); "
            "const sx = parseFloat(el.style.getPropertyValue('--sx')); return { a: Math.round(m.a * 1000) / 1000, sx: Number.isFinite(sx) ? sx : null }; })()")
        rpage.close()

        # JS 없이도 HTML 이 그대로 읽힌다(등장 모션은 html.js 가 있을 때만)
        nctx = browser.new_context(java_script_enabled=False, viewport={"width": 1280, "height": DESKTOP_H})
        npage = nctx.new_page()
        npage.goto(base + "index.html", wait_until="load")
        npage.wait_for_timeout(200)
        motion["nojs_reveal_opacity"] = npage.evaluate("getComputedStyle(document.querySelector('.insight-head')).opacity")
        motion["nojs_text_ok"] = npage.evaluate(
            "(() => { const t = document.body.innerText; const nums = [...document.querySelectorAll('.hero [data-count]')].map(e => e.getAttribute('data-count')); "
            "return t.includes('300,000') && nums.length > 0 && nums.every(n => t.includes(n)); })()")
        nctx.close()
        report["motion"] = motion

        motion_checks = {
            "nav_starts_light": motion["nav_starts_light"] is True,
            "reveal_all_in": motion["reveal_total"] > 0 and motion["reveal_done"] == motion["reveal_total"],
            "count_up_done": motion["count_total"] > 0 and motion["count_done"] == motion["count_total"],
            "hero_stat_shown": motion["hero_stat_expected"] != "" and motion["hero_stat_shown"] == motion["hero_stat_expected"],
            "hero_parallax": motion["hero_parallax_opacity"] < 0.95 and "scale(" in motion["hero_parallax_transform"],
            "sticky_head_pinned": abs(motion["sticky_story_top"] - 92) <= 3,
            "progress_hairline": isinstance(motion["progress_scale"], (int, float)) and motion["progress_scale"] > 0.2,
            "nav_dark_over_obsidian": motion["nav_dark_over_obsidian"] is True,
            "nav_light_again": motion["nav_light_again"] is True,
            "revealed_overlap_zero_1280": motion["revealed_overlap_hits"] == 0,
            "reduced_motion_respected": (motion["reduce_reveal_opacity"] == "1" and motion["reduce_hero_num"] == motion["hero_stat_expected"]
                                         and motion["reduce_bar"] is not None and motion["reduce_bar"]["sx"] is not None
                                         and abs(motion["reduce_bar"]["a"] - motion["reduce_bar"]["sx"]) < 0.02),
            "nojs_stays_readable": motion["nojs_reveal_opacity"] == "1" and motion["nojs_text_ok"] is True,
            "no_motion_console_errors": not merrs,
        }
        report["motion_checks"] = motion_checks

        # ---------------- 대표 스크린샷 (드러난 상태) ----------------
        if do_shots:
            shots = [
                ("index.html", 1280, DESKTOP_H, "desktop-home-1280.png", True, None),
                ("index.html", 390, MOBILE_H, "mobile-home-390.png", True, None),
                ("index.html", 320, MOBILE_H, "mobile-home-320.png", True, None),
                ("q/finance-tax-best-general.html", 390, MOBILE_H, "mobile-question-390.png", True, None),
                ("q/finance-tax-best-general.html", 1280, DESKTOP_H, "desktop-question-1280.png", False, None),
                ("app/samjjomsam.html", 390, MOBILE_H, "mobile-app-390.png", True, None),
                ("app/sontax-app.html", 1280, DESKTOP_H, "desktop-app-1280.png", False, None),
                ("c/software-finance-tax.html", 1280, DESKTOP_H, "desktop-category-1280.png", True, None),
                ("c/software-finance-tax.html", 390, MOBILE_H, "mobile-category-390.png", True, None),
                ("fees.html", 1280, DESKTOP_H, "desktop-fees-1280.png", True, None),
                ("fees.html", 390, MOBILE_H, "mobile-fees-390.png", True, None),
                ("fees.html", 1280, DESKTOP_H, "desktop-fees-summary-1280.png", False, '[aria-labelledby="f-compare-title"]'),
                ("fees.html", 390, MOBILE_H, "mobile-fees-summary-390.png", False, '[aria-labelledby="f-compare-title"]'),
                ("about.html", 1280, DESKTOP_H, "desktop-about-1280.png", False, None),
                # 스크롤로 드러난 밴드 단면 (검사용)
                ("index.html", 1280, DESKTOP_H, "desktop-home-insight-1280.png", False, "#insight"),
                ("index.html", 1280, DESKTOP_H, "desktop-home-simulator-1280.png", False, "#simulator"),
                ("index.html", 1280, DESKTOP_H, "desktop-home-story-1280.png", False, "#story"),
                ("index.html", 1280, DESKTOP_H, "desktop-home-ranking-1280.png", False, "#ranking"),
                ("index.html", 390, MOBILE_H, "mobile-home-insight-390.png", False, "#insight"),
                ("q/finance-tax-best-general.html", 1280, DESKTOP_H, "desktop-question-dark-1280.png", False, ".q-facts"),
                ("app/samjjomsam.html", 1280, DESKTOP_H, "desktop-app-fee-1280.png", False, ".fee-band"),
            ]
            for path, w, h, fname, full, selector in shots:
                pg = browser.new_page(viewport={"width": w, "height": h})
                pg.goto(base + path, wait_until="load")
                pg.evaluate("document.fonts.ready")
                pg.wait_for_timeout(120)
                reveal_whole_page(pg)
                if selector:
                    pg.evaluate("(sel) => { const el = document.querySelector(sel); if (el) window.scrollTo({ top: el.getBoundingClientRect().top + window.pageYOffset - 58, behavior: 'instant' }); }", selector)
                    pg.wait_for_timeout(320)
                else:
                    pg.evaluate("window.scrollTo({ top: 0, behavior: 'instant' })")
                    pg.wait_for_timeout(220)
                pg.screenshot(path=str(SHOT_DIR / fname), full_page=full)
                report["screenshots"].append(fname)
                pg.close()

            # 홈 시뮬레이터에서 삼쩜삼 선택 결과 (데스크톱·모바일)
            for w, h, fname in ((1280, DESKTOP_H, "desktop-simulator-samjjomsam-1280.png"),
                                (390, MOBILE_H, "mobile-simulator-samjjomsam-390.png")):
                pg = browser.new_page(viewport={"width": w, "height": h})
                pg.goto(base + "index.html", wait_until="load")
                pg.evaluate("document.fonts.ready")
                pg.wait_for_timeout(120)
                reveal_whole_page(pg)
                pg.select_option("#app-select", "samjjomsam")
                pg.wait_for_timeout(650)
                if w < 700:
                    pg.evaluate("() => { const el = document.querySelector('.tile-result'); "
                                "window.scrollTo({ top: el.getBoundingClientRect().top + window.pageYOffset - 70, behavior: 'instant' }); }")
                    pg.wait_for_timeout(320)
                    pg.screenshot(path=str(SHOT_DIR / fname), full_page=False)
                else:
                    pg.set_viewport_size({"width": w, "height": 1180})
                    pg.evaluate("() => { const el = document.querySelector('#calc-form'); "
                                "window.scrollTo({ top: el.getBoundingClientRect().top + window.pageYOffset - 64, behavior: 'instant' }); }")
                    pg.wait_for_timeout(350)
                    pg.screenshot(path=str(SHOT_DIR / fname), full_page=False)
                report["screenshots"].append(fname)
                pg.close()

            # 홈 시뮬레이터에서 토스인컴 100만 원 이상 → 고정 수수료 보류 화면 (데스크톱·모바일)
            for w, h, fname in ((1280, DESKTOP_H, "desktop-simulator-toss-income-hold-1280.png"),
                                (390, MOBILE_H, "mobile-simulator-toss-income-hold-390.png")):
                pg = browser.new_page(viewport={"width": w, "height": h})
                pg.goto(base + "index.html", wait_until="load")
                pg.evaluate("document.fonts.ready")
                pg.wait_for_timeout(120)
                reveal_whole_page(pg)
                pg.fill("#amount", "1000000")
                pg.select_option("#app-select", "toss-income")
                pg.wait_for_timeout(650)
                if w < 700:
                    pg.evaluate("() => { const el = document.querySelector('.tile-result'); "
                                "window.scrollTo({ top: el.getBoundingClientRect().top + window.pageYOffset - 70, behavior: 'instant' }); }")
                    pg.wait_for_timeout(320)
                    pg.screenshot(path=str(SHOT_DIR / fname), full_page=False)
                else:
                    pg.set_viewport_size({"width": w, "height": 1180})
                    pg.evaluate("() => { const el = document.querySelector('#calc-form'); "
                                "window.scrollTo({ top: el.getBoundingClientRect().top + window.pageYOffset - 64, behavior: 'instant' }); }")
                    pg.wait_for_timeout(350)
                    pg.screenshot(path=str(SHOT_DIR / fname), full_page=False)
                report["screenshots"].append(fname)
                pg.close()

        browser.close()
    srv.shutdown()

    report["pass"] = bool(not report["overflow"] and not report["overlaps"] and not report["console_errors"]
                          and not report["console_warnings"]
                          and all(report.get("interaction_checks", {}).values())
                          and all(report.get("motion_checks", {}).values()))
    (SHOT_DIR / "visual_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    ap = argparse.ArgumentParser(description="Playwright 시각·레이아웃·모션 점검")
    ap.add_argument("--skip-matrix", action="store_true", help="폭 매트릭스(넘침·겹침)를 건너뜀")
    ap.add_argument("--no-shots", action="store_true", help="스크린샷을 저장하지 않음")
    args = ap.parse_args()
    rep = run_visual(do_matrix=not args.skip_matrix, do_shots=not args.no_shots)
    print(f"pages: {len(rep['pages'])} · widths: {len(rep['widths'])}")
    print(f"overflow findings: {len(rep['overflow'])} · overlap findings: {len(rep['overlaps'])} · console errors: {len(rep['console_errors'])} · console warnings: {len(rep.get('console_warnings', []))}")
    for key, ok in rep.get("interaction_checks", {}).items():
        print(f"  [{'OK' if ok else 'FAIL'}] {key}")
    for key, ok in rep.get("motion_checks", {}).items():
        print(f"  [{'OK' if ok else 'FAIL'}] motion:{key}")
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
