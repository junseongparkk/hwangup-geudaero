#!/usr/bin/env python3
"""SSG — data/{week} + derived + fees → 정적 HTML (index, q/*, app/*, c/*, fees, about), sitemap, robots, og.

    python3 scripts/build_site.py            # data/index.json 의 latest 주로 빌드
    python3 scripts/build_site.py --out /tmp/x --no-og --no-fonts   # 테스트용

JS 없이 첫 HTML 에 핵심 숫자·문장이 들어간다. 모든 내부 링크는 상대 경로(GitHub Pages 프로젝트 주소 호환).
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import APP_DIR, DATA_DIR, DERIVED_DIR, load_json  # noqa: E402
import make_fonts  # noqa: E402
import make_og  # noqa: E402
import normalize  # noqa: E402

TAG_TEXT = {"public": "공공", "private": "민간"}
KIND_LABEL = {"public": "공공 · 수수료 없음", "private": "민간 · 요율 확인 중"}
STATUS_KO = {"active": "측정 중", "retired": "종료"}

CLEAR_GOV_URL = "https://www.hometax.go.kr/"


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def seed_chip(is_seed: bool) -> str:
    return '<span class="seed-chip">시드</span>' if is_seed else ""


def fmt1(x) -> str:
    return "" if x is None else f"{float(x):.1f}"


def fmt_weight(w) -> str:
    if w is None:
        return "—"
    return f"{round(float(w) * 100):d}%"


# --------------------------------------------------------------------------- 공통 조각
def source_line(v, url, extra=None) -> str:
    """데이터 옆에 붙는 출처 줄 — '출처: GenRank.com' 과 측정 주, 원 페이지 링크가 한 줄에."""
    extra_html = "".join(extra or [])
    link_label = "GenRank에서 보기"
    return (f'<p class="source-line"><span class="source-strong">출처: GenRank.com</span>'
            f'<span class="sep" aria-hidden="true">·</span><span>{esc(v["week"])} 주({esc(v["week_label"])}) 측정</span>'
            f'<span class="sep" aria-hidden="true">·</span><a href="{esc(url)}" rel="noopener">{link_label}</a>{extra_html}</p>')


NAV = [
    ("calc", "계산기", "index.html"),
    ("questions", "질문 4", "c/software-finance-tax.html#questions"),
    ("apps", "앱 10", "c/software-finance-tax.html#apps"),
    ("fees", "수수료 근거", "fees.html"),
    ("about", "소개", "about.html"),
]


WM_MARK = ('<span class="wm-mark" aria-hidden="true"><svg viewBox="0 0 32 32" width="22" height="22" focusable="false">'
           '<rect width="32" height="32" rx="8" fill="#0071E3"/>'
           '<rect x="8" y="17" width="4" height="8" rx="1.5" fill="#FFFFFF"/>'
           '<rect x="14" y="13" width="4" height="12" rx="1.5" fill="#FFFFFF"/>'
           '<rect x="20" y="8" width="4" height="17" rx="1.5" fill="#FFFFFF"/>'
           '</svg></span>')


def masthead(rel: str, active: str) -> str:
    links = []
    for key, label, href in NAV:
        cur = ' aria-current="page"' if key == active else ""
        links.append(f'<a href="{rel}{href}"{cur}>{label}</a>')
    return (f'<header class="masthead"><div class="masthead-in">'
            f'<a class="wordmark" href="{rel}index.html">{WM_MARK}환급 그대로</a>'
            f'<nav aria-label="주요 메뉴">{"".join(links)}</nav></div></header>')


def banner_html(v) -> str:
    out = []
    if v["source"] == "seed":
        out.append('<div class="notice-strip" role="note"><div class="notice-strip-in">'
                   '<strong>미리보기 시드</strong>'
                   '<span>2026-52주 공개 페이지에서 확인한 값과, API 키 연결 전 합성한 시드 값(답변 원문·AI별 내역)을 구분해 표시합니다. '
                   'GENRANK_API_KEY 연결 빌드에서 실제 API 응답으로 대체됩니다.</span></div></div>')
    fresh = v.get("freshness") or {}
    if str(fresh.get("status", "")).startswith("fallback"):
        out.append('<div class="notice-strip notice-strip-warn" role="status"><div class="notice-strip-in">'
                   '<strong>이번 주 자동 갱신 지연</strong>'
                   '<span>마지막 자동 수집이 실패해 직전 저장본을 보여 드립니다. 다음 주간 갱신에 다시 시도합니다.</span>'
                   '</div></div>')
    return "".join(out)


def colophon(v, rel: str) -> str:
    q_links = "".join(f'<li><a href="{rel}q/{esc(q["slug"])}.html">{esc(q["text"])}</a></li>' for q in v["questions"])
    data_line = (f'GenRank.com {esc(v["week"])} 주({esc(v["week_label"])}) · 방법론 v{esc(v["methodology_version"])}'
                 + (" · 시드 미리보기" if v["source"] == "seed" else ""))
    return (f'<footer class="colophon"><div class="colophon-in">'
            f'<div class="colophon-top">'
            f'<div><p class="colophon-brand">환급 그대로</p><p class="colophon-tag">환급금, 수수료에 깎이지 않게.</p></div>'
            f'<ul class="colophon-links">'
            f'<li><a href="{rel}index.html">계산기</a></li>'
            f'<li><a href="{rel}c/software-finance-tax.html">세금 신고 소프트웨어</a></li>'
            f'<li><a href="{rel}fees.html">수수료 근거표</a></li>'
            f'<li><a href="{rel}about.html">소개와 방법론</a></li>'
            f'</ul></div>'
            f'<div class="colophon-mid"><p class="colophon-sub">질문 4개</p><ul class="colophon-q">{q_links}</ul></div>'
            f'<div class="colophon-bottom">'
            f'<p><strong>출처: GenRank.com</strong> · {data_line}</p>'
            f'<p><a href="https://www.genrank.com/ko-kr/c/software-finance-tax" rel="noopener">GenRank.com 세금 신고 소프트웨어 페이지</a>'
            f' · 만든 사람 {esc(v["site"].get("author", ""))}</p>'
            f'</div></div></footer>')


def page_html(v, *, path: str, title: str, desc: str, og: str, body: str, active: str,
              extra_head: str = "", extra_body_end: str = "") -> str:
    site = v["site"]
    base = site["base_url"].rstrip("/") + "/"
    rel = "../" if "/" in path else ""
    canonical = base + path
    og_url = base + f"og/{og}.png"
    banner = banner_html(v)
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="환급 그대로">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{esc(og_url)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:url" content="{esc(canonical)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#FFFFFF">
<link rel="icon" href="{rel}assets/favicon.svg" type="image/svg+xml">
<link rel="preload" href="{rel}assets/fonts/sans-subset.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{rel}assets/fonts/sans-bold-subset.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{rel}style.css">{extra_head}
</head>
<body>
<a class="skip" href="#main">본문으로 건너뛰기</a>
{masthead(rel, active)}
{banner}
<main id="main">
{body}
</main>
{colophon(v, rel)}
{extra_body_end}
<script src="{rel}app.js" defer></script>
</body>
</html>
"""


# --------------------------------------------------------------------------- 원장(순위표) 조각
def ledger_row(r, rel: str, link_prefix: str = "app/", max_score=None) -> str:
    kind = r.get("kind")
    tag = f'<span class="tag tag-{kind}">{TAG_TEXT[kind]}</span>' if kind in TAG_TEXT else ""
    if r.get("local_slug"):
        opener = f'<a class="ledger-link" href="{rel}{link_prefix}{esc(r["local_slug"])}.html">'
        closer = "</a>"
    else:
        opener = '<div class="ledger-link ledger-static">'
        closer = "</div>"
    meta_bits = []
    if r.get("operator"):
        meta_bits.append(esc(r["operator"]))
    if r.get("mentions") is not None and r.get("trials") is not None:
        meta_bits.append(f'{r["mentions"]}/{r["trials"]}답')
    if r.get("stdev") is not None:
        meta_bits.append(f'±{fmt1(r["stdev"])}')
    if not meta_bits and r.get("previous_rank") is not None:
        meta_bits.append("전주와 같은 순위" if r["previous_rank"] == r["rank"] else f'전주 {r["previous_rank"]}위')
    meta_html = f'<span class="l-meta">{" · ".join(meta_bits)}</span>' if meta_bits else ""
    bar_html = ""
    if r.get("score") is not None and max_score:
        val = float(r["score"])
        pct = round(max(1.5, min(100.0, val / float(max_score) * 100.0)), 1) if val > 0 else 0.0
        bar_html = (f'<span class="l-bar" aria-hidden="true">'
                    f'<span class="l-bar-fill" style="width:{pct}%"></span></span>')
    score_html = (f'<span class="l-score">{fmt1(r["score"])}</span>' if r.get("score") is not None
                  else '<span class="l-score l-score-empty" aria-label="점수 없음">—</span>')
    return (f'<li class="ledger-row" data-kind="{kind or "none"}">{opener}'
            f'<span class="l-rank">{r["rank"]}</span>'
            f'<span class="l-main"><span class="l-name">{esc(r["name"])} {tag}</span>'
            f'{meta_html}{bar_html}</span>'
            f'{score_html}{closer}</li>')


def ledger_html(rows, rel: str, link_prefix: str = "app/", id: str | None = None) -> str:
    id_attr = f' id="{id}"' if id else ""
    scores = [float(r["score"]) for r in rows if r.get("score") is not None]
    max_score = max(scores) if scores else None
    return (f'<ol class="ledger"{id_attr}>'
            + "".join(ledger_row(r, rel, link_prefix, max_score) for r in rows) + "</ol>")


def highlight_text(text: str, snippets) -> str:
    parts = [(text, False)]
    for sn in snippets:
        if not sn:
            continue
        key = sn[:-1] if sn.endswith("…") else sn
        new = []
        for seg, marked in parts:
            if marked or key not in seg:
                new.append((seg, marked))
                continue
            i = seg.index(key)
            if seg[:i]:
                new.append((seg[:i], False))
            new.append((key, True))
            if seg[i + len(key):]:
                new.append((seg[i + len(key):], False))
        parts = new
    return "".join(f"<mark>{esc(s)}</mark>" if m else esc(s) for s, m in parts if s)


# --------------------------------------------------------------------------- 홈
def home_body(v) -> tuple[str, str]:
    q1_slug = v["primary_question_slug"]
    q1 = next((q for q in v["questions"] if q["slug"] == q1_slug), v["questions"][0])
    top = q1["rows"][0] if q1["rows"] else None
    dv = q1["derived"]
    n_pub, n_priv = v["counts"]["public"], v["counts"]["private"]
    seed = v["source"] == "seed"

    facts = []
    if top:
        facts.append('<li><span class="hf-k">AI 1위</span><span class="hf-v">'
                     f'{esc(top["name"])} <span class="hf-sub">{top["mentions"]}/{top["trials"]}답 · {fmt1(top["score"])}</span></span></li>')
    facts.append('<li><span class="hf-k">24답 중 수수료를 말한 답</span>'
                 f'<span class="hf-v">{dv["fee_mentioned"]}개 <span class="hf-sub">/ {dv["total"]}답</span> {seed_chip(seed)}</span></li>')
    facts.append(f'<li><span class="hf-k">민간 앱 {n_priv}곳 수수료율</span><span class="hf-v">확인 중</span></li>')

    options = []
    default_slug = None
    for b in v["brands"]:
        fee = b.get("fee") or {}
        status = fee.get("fee_status", "needs_verification")
        tail = "수수료 없음" if status == "public_free" else "요율 확인 중"
        rank = (b.get("q1") or {}).get("rank")
        label = f'{b["name"]} · AI {rank}위 · {tail}' if rank else f'{b["name"]} · {tail}'
        options.append(f'<option value="{esc(b["slug"])}"{" selected" if b["slug"] == "samjjomsam" else ""}>{esc(label)}</option>')
        if b["slug"] == "samjjomsam":
            default_slug = b["slug"]
    if default_slug is None and v["brands"]:
        default_slug = v["brands"][0]["slug"]
        options[0] = options[0].replace("<option ", "<option selected ", 1)
    default_brand = next((b for b in v["brands"] if b["slug"] == default_slug), v["brands"][0])
    default_is_public = ((default_brand.get("fee") or {}).get("fee_status") == "public_free")

    calc_data = {
        "defaultApp": default_slug,
        "apps": {
            b["slug"]: {
                "name": b["name"], "kind": b["kind"],
                "rank": (b.get("q1") or {}).get("rank"),
                "fee_status": (b.get("fee") or {}).get("fee_status", "needs_verification"),
                "rate": (b.get("fee") or {}).get("fee_rate_percent"),
                "operator": b.get("operator"),
            } for b in v["brands"]
        },
    }

    hero_lede = ("예상 환급액을 넣으면, AI 6곳이 1위로 꼽은 무료 앱으로 받을 때와 "
                 "수수료가 붙는 민간 앱에 맡길 때의 차이를 계산해 보여 드립니다.")

    if default_is_public:
        d_fee_line = "수수료 0원 — 그대로 받습니다"
        d_net = "공공기관 공개 서비스입니다."
    else:
        d_fee_line = "수수료율 확인 중 · 계산 보류"
        d_net = "공식 약관·요금 페이지에서 요율을 확인하기 전에는 금액을 계산하지 않습니다."
    hypo_hidden = " hidden" if default_is_public else ""
    d_rank = (default_brand.get("q1") or {}).get("rank")
    d_tag = f'{"공공" if default_is_public else "민간"} · AI {d_rank}위' if d_rank else ("공공" if default_is_public else "민간")
    d_kind = "public" if default_is_public else "private"
    d_fee_cls = "is-free" if default_is_public else "is-pending"

    pills = {"public": [], "private": []}
    for b in v["brands"]:
        on = b["slug"] == default_slug
        pills.setdefault(b["kind"], []).append(
            f'<button type="button" class="app-pill{" is-on" if on else ""}" data-app="{esc(b["slug"])}" '
            f'data-kind="{esc(b["kind"])}" aria-pressed="{"true" if on else "false"}">{esc(b["name"])}</button>')
    QUICK_AMOUNTS = [(300000, "30만"), (500000, "50만"), (1000000, "100만"), (2000000, "200만")]
    quick_btns = "".join(
        f'<button type="button" class="q-amt" data-amount="{amt}">{label}</button>' for amt, label in QUICK_AMOUNTS)

    hero = f"""<section class="hero" aria-labelledby="hero-title">
  <div class="hero-copy">
    <p class="overline">GenRank.com · {esc(v["week_label"])} · 세금 환급 조회</p>
    <h1 id="hero-title">환급금,<br>수수료에 깎이지 않게.</h1>
    <p class="lede">{esc(hero_lede)}</p>
    <ul class="hero-facts">{"".join(facts)}</ul>
  </div>
  <form class="notice" id="calc-form" novalidate aria-label="환급액 계산기">
    <div class="notice-head">
      <p class="notice-kicker">환급 통지서 시뮬레이터</p>
      <p class="notice-no">제 {esc(v["week_label"])}호 · {esc(v["week"])} 측정</p>
    </div>
    <div class="sim-grid">
      <div class="sim-controls">
        <div class="field field-amount">
          <label for="amount">예상 환급액</label>
          <div class="amount-box">
            <input id="amount" name="amount" type="text" inputmode="numeric" autocomplete="off" spellcheck="false" value="300,000" aria-describedby="amount-help">
            <span class="unit">원</span>
          </div>
          <input class="amount-slider" id="amount-range" type="range" min="0" max="2000000" step="10000" value="300000" aria-label="예상 환급액 조절">
          <div class="amount-quick" role="group" aria-label="금액 빠른 선택">{quick_btns}</div>
          <p class="help" id="amount-help">숫자만 넣거나 슬라이더를 움직이면 바로 다시 계산됩니다.</p>
        </div>
        <div class="field field-app">
          <div class="app-pick-head">
            <label for="app-select">내가 쓰려던 앱</label>
            <select id="app-select" name="app" aria-label="전체 앱 목록에서 고르기">{"".join(options)}</select>
          </div>
          <div class="app-pills">
            <div class="app-group" role="group" aria-label="공공 무료 앱">
              <span class="app-group-label">공공 무료</span>{"".join(pills.get("public", []))}
            </div>
            <div class="app-group" role="group" aria-label="민간 유료 앱">
              <span class="app-group-label">민간 유료</span>{"".join(pills.get("private", []))}
            </div>
          </div>
        </div>
      </div>
      <div class="sim-result">
        <div class="result-primary">
          <p class="r-label">그대로 받는 금액 <span class="r-sub">{esc(top["name"]) if top else "손택스 앱"} · 국세청 · 수수료 0원</span></p>
          <p class="r-amount"><span id="result-whole">300,000</span><span class="won">원</span></p>
        </div>
        <hr class="rule">
        <div class="result-compare" aria-live="polite">
          <p class="r-label">선택한 앱으로 받으면 — <span id="result-app-name">{esc(default_brand["name"])}</span> <span class="tag tag-{d_kind}" id="result-app-tag">{esc(d_tag)}</span></p>
          <p class="r-fee {d_fee_cls}" id="result-fee-line">{esc(d_fee_line)}</p>
          <p class="r-net" id="result-net">{esc(d_net)}</p>
          <div class="hypo" id="hypo-box"{hypo_hidden}>
            <label for="hypo-rate">요율을 직접 알고 있다면 (%)</label>
            <div class="hypo-row">
              <input id="hypo-rate" type="text" inputmode="decimal" autocomplete="off" placeholder="예: 10">
              <button type="button" class="btn-mini" id="hypo-clear">지우기</button>
            </div>
            <p class="help">직접 입력한 요율은 이 사이트가 확인한 값이 아닙니다. 계산식: 수수료 = 올림(환급액 × 요율).</p>
          </div>
        </div>
      </div>
    </div>
    <div class="notice-actions">
      <a class="btn btn-primary" href="{CLEAR_GOV_URL}" rel="noopener" target="_blank">국세청 홈택스(손택스)에서 받기</a>
      <a class="btn btn-quiet" href="c/software-finance-tax.html#apps">앱 10곳 비교하기 →</a>
    </div>
    {source_line(v, q1["genrank_url"])}
  </form>
</section>"""

    # ---- 순위 + 편향 탐색기 ----
    strip = []
    for r in q1["rows"]:
        cls = "s-public" if r.get("kind") == "public" else ("s-private" if r.get("kind") == "private" else "s-none")
        strip.append(f'<span class="strip-cell {cls}">{r["rank"]}</span>')
    pub_ranks = "·".join(str(r["rank"]) for r in q1["rows"] if r.get("kind") == "public")
    priv_ranks = "·".join(str(r["rank"]) for r in q1["rows"] if r.get("kind") == "private")
    strip_label = f"1위부터 10위까지 — 공공 {pub_ranks}위, 민간 {priv_ranks}위" if q1["rows"] else "순위 없음"

    ranking_section = f"""<section class="section" id="ranking" aria-labelledby="rank-title">
  <div class="section-head">
    <p class="sec-no">01</p>
    <h2 id="rank-title">AI 6곳이 꼽은 환급 조회 앱 10곳</h2>
    <p class="sec-desc">질문 「{esc(q1["text"])}」의 {esc(v["week_label"])} 순위입니다. 1위는 무료 공공 앱이고, 2위 이하에는 민간 앱이 섞여 있습니다. 공공·민간으로 걸러 볼 수 있습니다.</p>
  </div>
  <div class="strip-wrap">
    <p class="strip-title">순위 자리 1–10 · 운영 주체</p>
    <div class="strip" role="img" aria-label="{esc(strip_label)}">{"".join(strip)}</div>
    <p class="strip-legend"><span class="lg-dot lg-public" aria-hidden="true"></span>공공 — 수수료 없음
      <span class="lg-dot lg-private" aria-hidden="true"></span>민간 — 요율 확인 중</p>
  </div>
  <div class="filter" role="group" aria-label="운영 주체로 거르기">
    <button type="button" class="chip is-on" data-filter="all" aria-pressed="true">전체 {len(q1["rows"])}</button>
    <button type="button" class="chip" data-filter="public" aria-pressed="false">공공 무료 {n_pub}</button>
    <button type="button" class="chip" data-filter="private" aria-pressed="false">민간 유료 {n_priv}</button>
  </div>
  {ledger_html(q1["rows"], "", "app/", id="rank-ledger")}
  <p class="ledger-caption">점수는 GenRank.com 점수(가중 합)이고 ±는 표준편차입니다. ‘23/24답’은 AI 6곳이 4회씩 답한 24답 중 그 앱을 언급한 답의 수입니다.</p>
  {source_line(v, q1["genrank_url"], [' · <a href="c/software-finance-tax.html">카테고리 페이지</a>'])}
</section>"""

    # ---- 질문 목록 ----
    q_items = []
    for i, q in enumerate(v["questions"], start=1):
        top3 = ", ".join(r["name"] for r in q["rows"][:3]) if q["rows"] else "순위 준비 중"
        extra = f'{q["derived"]["fee_mentioned"]}/{q["derived"]["total"]}답' if q["derived"]["total"] else "답변 준비 중"
        q_items.append(
            f'<li><a href="q/{esc(q["slug"])}.html">'
            f'<span class="idx">{i:02d}</span>'
            f'<span class="idx-main"><strong>{esc(q["text"])}</strong>'
            f'<small>상위 3 · {esc(top3)} · 24답 중 수수료 언급 {extra}{" " + seed_chip(seed) if seed else ""}</small></span>'
            f'<span class="idx-go" aria-hidden="true">→</span></a></li>')
    questions_section = f"""<section class="section" id="questions" aria-labelledby="q-title">
  <div class="section-head">
    <p class="sec-no">02</p>
    <h2 id="q-title">GenRank 질문 4개</h2>
    <p class="sec-desc">카테고리 「{esc(v["category"]["name_ko"])}」의 질문마다 AI 6곳이 4회씩 답한 24답을 모았습니다. 질문 페이지에서 순위와 답변 원문을 함께 볼 수 있습니다.</p>
  </div>
  <ol class="index-list">{"".join(q_items)}</ol>
</section>"""

    # ---- 수수료 요약 ----
    pub_names = " · ".join(b["name"] for b in v["brands"] if b["kind"] == "public")
    priv_names = " · ".join(b["name"] for b in v["brands"] if b["kind"] == "private")
    fees_section = f"""<section class="section" id="fees" aria-labelledby="fees-title">
  <div class="section-head">
    <p class="sec-no">03</p>
    <h2 id="fees-title">수수료는 어디까지 확인했나</h2>
    <p class="sec-desc">공공 앱 {n_pub}곳은 국세청·행정안전부가 직접 운영하는 공개 서비스입니다. 민간 앱 {n_priv}곳의 요율은 공식 약관에서 원문을 확인하기 전까지 계산하지 않고 ‘확인 중’으로 둡니다.</p>
  </div>
  <dl class="fact-rows">
    <div class="fact-row"><dt>공공 앱 {n_pub}곳</dt><dd>수수료 없음 · {esc(pub_names)}</dd></div>
    <div class="fact-row"><dt>민간 앱 {n_priv}곳</dt><dd>요율 확인 중 · {esc(priv_names)}</dd></div>
  </dl>
  <p class="more-link"><a href="fees.html">수수료 근거표 전체 보기 →</a></p>
</section>"""

    body = hero + ranking_section + questions_section + fees_section
    data_json = json.dumps(calc_data, ensure_ascii=False).replace("</", "<\\/")
    extra_end = f'<script id="calc-data" type="application/json">{data_json}</script>'
    return body, extra_end


# --------------------------------------------------------------------------- 질문 페이지
def question_body(v, q) -> str:
    rel = "../"
    seed = q["seed"]
    dv = q["derived"]
    status = q["status"]
    status_ko = STATUS_KO.get(status, status)

    parts = []
    # breadcrumb
    parts.append(f'<nav class="crumbs" aria-label="위치"><a href="{rel}index.html">계산기</a>'
                 f'<span aria-hidden="true">›</span><a href="{rel}c/software-finance-tax.html">{esc(v["category"]["name_ko"])}</a>'
                 f'<span aria-hidden="true">›</span><span aria-current="page">질문</span></nav>')
    parts.append(f"""<header class="page-head">
  <p class="overline">GenRank 질문 · {esc(v["week_label"])}</p>
  <h1>{esc(q["text"])}</h1>
  <p class="page-meta">질문 <code>{esc(q["slug"])}</code> · 상태 {esc(status_ko)} · AI 6곳 × 4회 = 최대 24답</p>
  {source_line(v, q["genrank_url"])}
</header>""")

    if status != "active":
        rb = q.get("replaced_by")
        rb_html = ""
        if rb:
            rb_html = f' 후속 질문: <a href="{rel}q/{esc(rb)}.html">{esc(rb)}</a>'
        parts.append(f'<div class="notice-box" role="note"><strong>종료된 질문입니다.</strong> '
                     f'이 질문은 측정이 끝났습니다.{rb_html} 아래 수치는 마지막 측정 주 기준입니다.</div>')

    # 요약
    parts.append(f"""<section class="facts" aria-label="질문 요약">
  <dl class="fact-rows fact-big">
    <div class="fact-row"><dt>수수료를 말한 답</dt><dd><span class="big-num">{dv["fee_mentioned"]}</span><span class="of"> / {dv["total"]}답</span> {seed_chip(seed)}</dd></div>
    <div class="fact-row"><dt>무료를 말한 답</dt><dd><span class="big-num">{dv["free_mentioned"]}</span><span class="of"> / {dv["total"]}답</span> {seed_chip(seed)}</dd></div>
  </dl>
  <p class="fact-note">답변 원문에 ‘수수료 · 성공보수 · 수수료율 · %’ 중 하나라도 나오면 ‘수수료를 말한 답’으로 셉니다. ‘무료 · 공짜 · 수수료 없 · 0원’은 ‘무료를 말한 답’입니다. <a href="{rel}about.html#rules">집계 규칙</a></p>
</section>""")

    # 순위
    if q["rows"]:
        rank_block = ledger_html(q["rows"], rel, "app/")
    else:
        rank_block = '<p class="empty-note">이 질문의 순위 데이터가 아직 없습니다. 다음 측정 주에 다시 확인해 주세요.</p>'
    note_html = ""
    if q.get("ranking_note"):
        note_html = f'<p class="note">{esc(q["ranking_note"])}</p>'
    if q["ranking_complete"]:
        rank_desc = f'{esc(v["week_label"])} · GenRank.com 점수 · ‘n/24답’은 언급한 답의 수입니다.'
    else:
        rank_desc = f'{esc(v["week_label"])} · 공개 페이지에서 확인한 상위 {len(q["rows"])}개 이름입니다. 점수·언급 수는 API 연결 후 표시합니다.'
    parts.append(f"""<section class="section" aria-labelledby="q-rank-title">
  <div class="section-head">
    <p class="sec-no">01</p>
    <h2 id="q-rank-title">이 질문의 앱 순위</h2>
    <p class="sec-desc">{rank_desc}</p>
  </div>
  {rank_block}
  {note_html}
  {source_line(v, q["genrank_url"])}
</section>""")

    # AI 서피스별
    bm = dv.get("by_model") or [
        {"model_id": m["model_id"], "name": m["name"], "weight": m.get("weight"), "answers": 0,
         "fee_mentioned": 0, "free_mentioned": 0} for m in v["models"]
    ]
    rows_html = "".join(
        f'<tr><th scope="row">{esc(m["name"])}</th><td>{fmt_weight(m.get("weight"))}</td>'
        f'<td>{m.get("answers", 0)}</td><td>{m.get("fee_mentioned", 0)}</td><td>{m.get("free_mentioned", 0)}</td></tr>'
        for m in bm)
    parts.append(f"""<section class="section" aria-labelledby="q-ai-title">
  <div class="section-head">
    <p class="sec-no">02</p>
    <h2 id="q-ai-title">AI 서피스별 답변 {seed_chip(seed)}</h2>
    <p class="sec-desc">GenRank.com 패널 6곳이 질문마다 4회씩 답합니다. 가중치는 GenRank.com {esc(v["week_label"])} 패널 값입니다.</p>
  </div>
  <div class="table-wrap">
  <table class="data-table">
    <thead><tr><th scope="col">AI 서피스</th><th scope="col">가중치</th><th scope="col">답변</th><th scope="col">수수료 언급</th><th scope="col">무료 언급</th></tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
  </div>
  <p class="table-note">답변·언급 수는 {('시드 답변에서 센 값입니다.' if seed else 'API 원문에서 센 값입니다.')}</p>
</section>""")

    # 24답 원문
    answers_html = []
    if not q["has_responses"]:
        answers_html.append('<p class="empty-note">이 질문에 저장된 답변이 아직 없습니다. 다음 측정 주에 다시 확인해 주세요.</p>')
    else:
        by_model = {}
        for r in q["responses"]:
            by_model.setdefault(r["model_id"], []).append(r)
        order = [m["model_id"] for m in v["models"]] + [mid for mid in by_model if mid not in {m["model_id"] for m in v["models"]}]
        name_of = {m["model_id"]: m["name"] for m in v["models"]}
        first_open = True
        for mid in order:
            rs = by_model.get(mid, [])
            if not rs:
                continue
            k = sum(1 for r in rs if r["fee"])
            li = []
            for j, r in enumerate(rs, start=1):
                badges = ""
                if r["fee"]:
                    badges += '<span class="mark-tag mark-fee">수수료 언급</span>'
                if r["free"]:
                    badges += '<span class="mark-tag mark-free">무료 언급</span>'
                text_html = highlight_text(r["text"], [r.get("fee_snippet"), r.get("free_snippet")])
                li.append(f'<li class="answer"><p class="a-meta">{esc(name_of.get(mid, mid))} · {j}번째 답 {badges}</p>'
                          f'<p class="a-text">{text_html}</p></li>')
            open_attr = " open" if first_open else ""
            first_open = False
            answers_html.append(
                f'<details class="answer-group"{open_attr}><summary><span class="ag-name">{esc(name_of.get(mid, mid))}</span>'
                f'<span class="ag-meta">{len(rs)}답 · 수수료 언급 {k}</span></summary>'
                f'<ol class="answers">{"".join(li)}</ol></details>')
    answer_note = ("시드 예시 답변입니다 — GENRANK_API_KEY 연결 빌드에서 실제 API 원문으로 대체됩니다."
                   if seed else "GenRank.com API의 responses[].response_text 원문을 그대로 싣고, 수수료·무료 문장에 표시를 했습니다.")
    parts.append(f"""<section class="section" aria-labelledby="q-ans-title">
  <div class="section-head">
    <p class="sec-no">03</p>
    <h2 id="q-ans-title">24답 원문</h2>
    <p class="sec-desc">{answer_note}</p>
  </div>
  <div class="answer-groups">{"".join(answers_html)}</div>
</section>""")
    return "".join(parts)


# --------------------------------------------------------------------------- 앱(브랜드) 페이지
def brand_body(v, b) -> str:
    rel = "../"
    fee = b.get("fee") or {}
    q1 = b.get("q1")
    cat_row = b.get("category_rank")
    kind = b["kind"]
    kind_label = KIND_LABEL[kind]

    meta_bits = []
    if b.get("operator"):
        meta_bits.append(esc(b["operator"]))
    meta_bits.append(kind_label)
    if cat_row:
        meta_bits.append(f'카테고리 {cat_row["rank"]}위 / {v["category_total"] or v["category"]["brands"]}곳')
    else:
        meta_bits.append("카테고리 상위 10 밖")

    parts = []
    parts.append(f'<nav class="crumbs" aria-label="위치"><a href="{rel}index.html">계산기</a>'
                 f'<span aria-hidden="true">›</span><a href="{rel}c/software-finance-tax.html">{esc(v["category"]["name_ko"])}</a>'
                 f'<span aria-hidden="true">›</span><span aria-current="page">{esc(b["name"])}</span></nav>')
    parts.append(f"""<header class="page-head">
  <p class="overline">앱 · {esc(v["category"]["name_ko"])}</p>
  <h1>{esc(b["name"])}</h1>
  <p class="page-meta">{" · ".join(meta_bits)}</p>
  {source_line(v, b.get("genrank_url") or q_first_url(v))}
</header>""")

    # AI 추천에서의 자리
    rows = []
    for a in b["appearances"]:
        bits = [f'{a["rank"]}위']
        if a.get("mentions") is not None and a.get("trials") is not None:
            bits.append(f'{a["mentions"]}/{a["trials"]}답')
        if a.get("score") is not None:
            s = f'점수 {fmt1(a["score"])}'
            if a.get("stdev") is not None:
                s += f' ±{fmt1(a["stdev"])}'
            bits.append(s)
        if not a.get("complete"):
            bits.append("이름만 확인")
        rows.append(f'<div class="fact-row"><dt><a href="{rel}q/{esc(a["slug"])}.html">「{esc(a["text"])}」</a></dt>'
                    f'<dd>{esc(" · ".join(bits))}</dd></div>')
    if rows:
        pos_html = f'<dl class="fact-rows">{"".join(rows)}</dl>'
    else:
        pos_html = '<p class="empty-note">확인된 질문 순위에 이 앱이 아직 없습니다.</p>'
    parts.append(f"""<section class="section" aria-labelledby="b-pos-title">
  <div class="section-head">
    <p class="sec-no">01</p>
    <h2 id="b-pos-title">AI 추천에서의 자리</h2>
    <p class="sec-desc">이 앱이 나온 질문과 순위입니다. 점수와 표준편차는 GenRank.com이 공개한 값입니다.</p>
  </div>
  {pos_html}
  {source_line(v, q_first_url(v))}
</section>""")

    # 수수료
    status = fee.get("fee_status", "needs_verification")
    if status == "public_free":
        fee_head = "수수료 없음"
        fee_sub = fee.get("basis") or (b.get("operator") or "") + " 공개 서비스"
        ev_link = ""
        if fee.get("evidence_url"):
            ev_link = (f'<p class="fee-evidence">근거 페이지: <a href="{esc(fee["evidence_url"])}" rel="noopener" target="_blank">'
                       f'{esc(fee.get("evidence_title") or fee["evidence_url"])}</a> · 확인일 {esc(fee.get("checked_at") or "확인 전")}</p>')
    else:
        fee_head = "수수료율 확인 중"
        fee_sub = "민간 앱 · 공식 약관 확인 전"
        ev_link = ""
    parts.append(f"""<section class="section" id="fee" aria-labelledby="b-fee-title">
  <div class="section-head">
    <p class="sec-no">02</p>
    <h2 id="b-fee-title">수수료</h2>
  </div>
  <p class="fee-headline">{esc(fee_head)} <span class="fee-sub">{esc(fee_sub)}</span></p>
  <p class="fee-note">{esc(fee.get("verification_note", ""))}</p>
  {ev_link}
  <p class="more-link"><a href="{rel}fees.html">수수료 근거표에서 보기 →</a></p>
</section>""")

    # AI별 언급
    if b.get("per_model"):
        pm_rows = "".join(
            f'<tr><th scope="row">{esc(m["name"])}</th><td>{m.get("trials")}</td><td>{m.get("mentions")}</td></tr>'
            for m in b["per_model"])
        win = v.get("q1_window") or {}
        win_txt = (f'{win["from_week"]} ~ {win["to_week"]} 4주 창' if win.get("from_week") and win.get("to_week") else "4주 창")
        pm = f"""<section class="section" aria-labelledby="b-pm-title">
  <div class="section-head">
    <p class="sec-no">03</p>
    <h2 id="b-pm-title">AI 서피스별 언급 {seed_chip(v["source"] == "seed")}</h2>
    <p class="sec-desc">질문 「{esc(next(q["text"] for q in v["questions"] if q["slug"] == v["primary_question_slug"]))}」의 {esc(win_txt)} 셀입니다.</p>
  </div>
  <div class="table-wrap">
  <table class="data-table data-table-narrow">
    <thead><tr><th scope="col">AI 서피스</th><th scope="col">시도</th><th scope="col">언급</th></tr></thead>
    <tbody>{pm_rows}</tbody>
  </table>
  </div>
  <p class="table-note">{('시드 셀 값입니다.' if v["source"] == "seed" else 'GenRank.com API cells_4w 값입니다.')}</p>
</section>"""
    else:
        pm = ""
    parts.append(pm)
    return "".join(parts)


def q_first_url(v) -> str:
    q1 = next((q for q in v["questions"] if q["slug"] == v["primary_question_slug"]), v["questions"][0])
    return q1["genrank_url"]


# --------------------------------------------------------------------------- 카테고리 페이지
def category_body(v) -> str:
    rel = "../"
    c = v["category"]
    seed = v["source"] == "seed"
    parts = []
    parts.append(f'<nav class="crumbs" aria-label="위치"><a href="{rel}index.html">계산기</a>'
                 f'<span aria-hidden="true">›</span><span aria-current="page">{esc(c["name_ko"])}</span></nav>')
    streak_html = ""
    st = v.get("streak")
    if st:
        streak_html = (f'<p class="streak"><span class="streak-k">연속 기록</span> {esc(" · ".join(st["top3"]))} 상위 3곳이 '
                       f'{esc(st["from_week"])}부터 {st["weeks"]}주 연속 같은 자리입니다.</p>')
    parts.append(f"""<header class="page-head">
  <p class="overline">카테고리 · {esc(c["key"])}</p>
  <h1>{esc(c["name_ko"])}</h1>
  <p class="page-meta">질문 {c["questions"]}개 · 브랜드 {v["category_total"] or c["brands"]}곳 · {esc(v["week_label"])} · 방법론 v{esc(v["methodology_version"])}</p>
  {streak_html}
  {source_line(v, c["genrank_url"])}
</header>""")

    top_rows = v["category_ranking"][:10]
    parts.append(f"""<section class="section" id="rank" aria-labelledby="c-rank-title">
  <div class="section-head">
    <p class="sec-no">01</p>
    <h2 id="c-rank-title">카테고리 순위 상위 {len(top_rows)}</h2>
    <p class="sec-desc">카테고리 「{esc(c["name_ko"])}」의 {esc(v["week_label"])} 순위입니다. 점수는 GenRank.com 점수(가중 합)입니다.</p>
  </div>
  {ledger_html(top_rows, rel, "app/")}
  {source_line(v, c["genrank_url"])}
</section>""")

    q_items = []
    for i, q in enumerate(v["questions"], start=1):
        top3 = ", ".join(r["name"] for r in q["rows"][:3]) if q["rows"] else "순위 준비 중"
        q_items.append(
            f'<li><a href="{rel}q/{esc(q["slug"])}.html"><span class="idx">{i:02d}</span>'
            f'<span class="idx-main"><strong>{esc(q["text"])}</strong>'
            f'<small>상위 3 · {esc(top3)}</small></span><span class="idx-go" aria-hidden="true">→</span></a></li>')
    parts.append(f"""<section class="section" id="questions" aria-labelledby="c-q-title">
  <div class="section-head">
    <p class="sec-no">02</p>
    <h2 id="c-q-title">질문 {len(v["questions"])}개</h2>
  </div>
  <ol class="index-list">{"".join(q_items)}</ol>
</section>""")

    app_items = []
    for b in sorted(v["brands"], key=lambda x: ((x.get("q1") or {}).get("rank") or 99)):
        rank = (b.get("q1") or {}).get("rank")
        kind = b["kind"]
        meta_bits = [KIND_LABEL[kind]]
        if b.get("operator"):
            meta_bits.insert(0, b["operator"])
        if rank:
            meta_bits.append(f"AI {rank}위")
        app_items.append(
            f'<li><a href="{rel}app/{esc(b["slug"])}.html"><span class="idx">{rank if rank else "–"}</span>'
            f'<span class="idx-main"><strong>{esc(b["name"])} <span class="tag tag-{kind}">{TAG_TEXT[kind]}</span></strong>'
            f'<small>{esc(" · ".join(meta_bits))}</small></span><span class="idx-go" aria-hidden="true">→</span></a></li>')
    parts.append(f"""<section class="section" id="apps" aria-labelledby="c-apps-title">
  <div class="section-head">
    <p class="sec-no">03</p>
    <h2 id="c-apps-title">앱 {len(v["brands"])}곳</h2>
    <p class="sec-desc">질문 「{esc(v["questions"][0]["text"])}」 상위 10곳의 앱 페이지입니다.</p>
  </div>
  <ol class="index-list index-apps">{"".join(app_items)}</ol>
</section>""")

    panel_rows = "".join(
        f'<tr><th scope="row">{esc(p["name"])}</th><td>{p["weight_percent"]}%</td></tr>' for p in v.get("panel", []))
    if panel_rows:
        parts.append(f"""<section class="section" id="panel" aria-labelledby="c-panel-title">
  <div class="section-head">
    <p class="sec-no">04</p>
    <h2 id="c-panel-title">AI 패널 6곳과 가중치</h2>
    <p class="sec-desc">GenRank.com이 {esc(v["week_label"])} 점수에 적용한 패널입니다.</p>
  </div>
  <div class="table-wrap">
  <table class="data-table data-table-narrow">
    <thead><tr><th scope="col">AI 서피스</th><th scope="col">가중치</th></tr></thead>
    <tbody>{panel_rows}</tbody>
  </table>
  </div>
  <p class="table-note">가중치 원본은 GenRank.com API <code>/models</code> 입니다.</p>
  {source_line(v, c["genrank_url"])}
</section>""")
    return "".join(parts)


# --------------------------------------------------------------------------- 수수료 근거 페이지
def fees_body(v) -> str:
    rel = ""
    fees = v["fees"]
    items = []
    for b in v["brands"]:
        fee = b.get("fee") or {}
        status = fee.get("fee_status", "needs_verification")
        kind = b["kind"]
        if status == "public_free":
            rate = '<strong>0원</strong> <span class="cell-sub">수수료 없음</span>'
            basis = esc(fee.get("basis") or "공공기관 공개 서비스")
            ev = (f'<a href="{esc(fee["evidence_url"])}" rel="noopener" target="_blank">{esc(fee.get("evidence_title") or "공식 페이지")}</a>'
                  if fee.get("evidence_url") else "—")
        else:
            rate = '<strong class="cell-pending">확인 중</strong> <span class="cell-sub">요율 미확인</span>'
            basis = "공식 약관·요금 페이지 확인 전"
            ev = "—"
        checked = esc(fee.get("checked_at") or "확인 전")
        items.append(
            f'<li class="fee-item">'
            f'<div class="fee-item-head">'
            f'<a class="fee-name" href="app/{esc(b["slug"])}.html">{esc(b["name"])}</a>'
            f'<span class="tag tag-{kind}">{TAG_TEXT[kind]}</span>'
            f'<span class="fee-rate">{rate}</span>'
            f'</div>'
            f'<dl class="fee-meta">'
            f'<div><dt>운영</dt><dd>{esc(b.get("operator") or "민간")}</dd></div>'
            f'<div><dt>근거</dt><dd>{basis}</dd></div>'
            f'<div><dt>근거 페이지</dt><dd>{ev}</dd></div>'
            f'<div><dt>확인일</dt><dd>{checked}</dd></div>'
            f'</dl></li>')

    body = f"""<nav class="crumbs" aria-label="위치"><a href="index.html">계산기</a><span aria-hidden="true">›</span><span aria-current="page">수수료 근거표</span></nav>
<header class="page-head">
  <p class="overline">수수료 근거</p>
  <h1>수수료 근거표</h1>
  <p class="lede">앱마다 수수료가 붙는지, 붙는다면 요율이 얼마인지 적은 표입니다. 요율은 각 사 공식 약관·요금 페이지에서 원문을 확인하기 전까지 비워 두고 ‘확인 중’으로 표시합니다.</p>
</header>
<section class="section" aria-labelledby="f-table-title">
  <h2 id="f-table-title" class="sr-only">앱별 수수료 근거</h2>
  <ol class="fee-list">{"".join(items)}</ol>
  <p class="table-note">‘확인 전’은 이 사이트가 아직 공식 원문을 확인하지 않았다는 뜻입니다. 확인되면 요율·원문 링크·확인일을 함께 적습니다.</p>
</section>
<section class="section" aria-labelledby="f-formula-title">
  <h2 id="f-formula-title" class="h2-line">계산식</h2>
  <p class="formula">수수료 = ceil(환급액 × 요율)</p>
  <p class="sec-desc">{esc(fees.get("formula", ""))}</p>
  <ul class="rule-list">
    <li>요율이 확인되지 않은 앱은 금액을 계산하지 않습니다. 계산기에서 요율을 직접 입력하면 가정 계산만 보여 드립니다.</li>
    <li>직접 입력한 요율은 이 사이트가 확인한 값이 아니며, 결과에 ‘직접 입력’으로 표시됩니다.</li>
    <li>부정적인 형용사 없이 사실·숫자·링크만 적습니다.</li>
    <li>각 사에 최소 수수료나 구간별 규칙이 있으면 확인 후 그 규칙을 그대로 옮깁니다.</li>
  </ul>
  <p class="more-link"><a href="index.html#ranking">계산기로 돌아가기 →</a></p>
  {source_line(v, v["category"]["genrank_url"])}
</section>"""
    return body


# --------------------------------------------------------------------------- 소개
def about_body(v) -> str:
    rel = ""
    seed = v["source"] == "seed"
    rules = v["derived"].get("rules", {})
    api_paths = [
        ("GET /runs?language=ko", "가장 최근 완료된 측정 주(week_start) 확인"),
        ("GET /categories?language=ko&q=세금", "카테고리 key 확인"),
        ("GET /categories/software-finance-tax", "카테고리 이름·질문/브랜드 수"),
        ("GET /categories/software-finance-tax/rankings", "카테고리 순위"),
        ("GET /categories/software-finance-tax/questions", "질문 4개와 상태(active/retired)"),
        ("GET /categories/software-finance-tax/history", "최근 주 순위 추이"),
        ("GET /questions/{slug}/results?language=ko", "질문별 원문 24답·엔티티·4주 셀"),
        ("GET /entities/search?q={앱 이름}&language=ko", "앱의 엔티티 id 확인"),
        ("GET /entities/{id}/overview?language=ko", "앱의 카테고리 순위·질문별 언급"),
        ("GET /models?language=ko", "AI 패널 6곳과 가중치"),
        ("GET /methodology?language=ko", "방법론 버전"),
    ]
    api_rows = "".join(f'<li><code>{esc(p)}</code><span>{esc(d)}</span></li>' for p, d in api_paths)

    body = f"""<nav class="crumbs" aria-label="위치"><a href="index.html">계산기</a><span aria-hidden="true">›</span><span aria-current="page">소개와 방법론</span></nav>
<header class="page-head">
  <p class="overline">소개와 방법론</p>
  <h1>환급 그대로</h1>
  <p class="lede">환급금, 수수료에 깎이지 않게. 예상 환급액 하나로 AI 6곳이 1위로 꼽은 무료 앱과 수수료가 붙는 민간 앱의 차이를 계산해 보여 드리는 정적 웹사이트입니다.</p>
</header>

<section class="section" aria-labelledby="a-what-title">
  <h2 id="a-what-title" class="h2-line">무엇을 하나</h2>
  <p class="body-p">1월은 연말정산 환급금을 조회하는 시즌입니다. AI에게 “세금 환급 조회해 주는 앱 뭐가 있어?”라고 물으면 상위에 국세청 손택스 앱과 민간 환급 앱이 함께 나옵니다. 이 사이트는 그 순위를 GenRank.com 데이터로 그대로 보여 주고, 환급액을 넣었을 때 무료 앱으로 받을 금액과 민간 앱에 맡길 때의 차이를 계산합니다. 민간 앱의 수수료율은 공식 약관에서 확인되기 전까지 계산하지 않고 ‘확인 중’으로 표시합니다.</p>
</section>

<section class="section" aria-labelledby="a-data-title">
  <h2 id="a-data-title" class="h2-line">데이터</h2>
  <dl class="fact-rows">
    <div class="fact-row"><dt>측정 주</dt><dd>{esc(v["week"])} 주({esc(v["week_label"])}) · 방법론 v{esc(v["methodology_version"])}</dd></div>
    <div class="fact-row"><dt>카테고리</dt><dd>software-finance-tax · {esc(v["category"]["name_ko"])} · 질문 {v["category"]["questions"]}개 · 브랜드 {v["category"]["brands"]}곳</dd></div>
    <div class="fact-row"><dt>패널</dt><dd>AI 6곳 × 질문당 4회 = 24답</dd></div>
    <div class="fact-row"><dt>현재 빌드</dt><dd>{"시드 미리보기 (2026-52주 공개 페이지 확인값 + 시드 합성값)" if seed else "라이브 수집 (GENRANK_API_KEY)"}</dd></div>
  </dl>
  <p class="body-p">모든 순위·점수·언급 수의 출처는 GenRank.com 입니다. 화면에 보이는 데이터 옆에는 측정 주와 그 데이터가 나온 GenRank 페이지 링크를 함께 둡니다. GenRank.com 약관 3조에 따라 출처로 GenRank.com을 밝히고, 지수를 그대로 다시 배포하지 않습니다.</p>
</section>

<section class="section" aria-labelledby="a-api-title">
  <h2 id="a-api-title" class="h2-line">쓰는 API 경로 (GenRank API v2)</h2>
  <ul class="api-list">{api_rows}</ul>
  <p class="table-note">키는 서버(Actions)의 환경변수 <code>GENRANK_API_KEY</code> 로만 읽고 저장소·화면에 남기지 않습니다.</p>
</section>

<section class="section" id="rules" aria-labelledby="a-rules-title">
  <h2 id="a-rules-title" class="h2-line">수수료를 말한 답 세는 규칙</h2>
  <p class="body-p">질문마다 AI 6곳이 4회씩 답한 원문 24개에서 아래 정규식으로 찾습니다. 답변 하나에 한 번이라도 나오면 그 답변을 언급으로 셉니다.</p>
  <pre class="formula formula-code">수수료 언급  {esc(rules.get("fee_pattern", ""))}
무료 언급    {esc(rules.get("free_pattern", ""))}</pre>
  <p class="body-p">수치가 낮거나 0이면 0 그대로 보여 드립니다. “AI가 수수료를 말하지 않는다”는 식의 주장 없이, 센 개수와 규칙만 표시합니다.</p>
</section>

<section class="section" aria-labelledby="a-update-title">
  <h2 id="a-update-title" class="h2-line">갱신과 안정성</h2>
  <ul class="rule-list">
    <li>주 1회, 월요일 07:00 KST 에 새 측정 주를 읽어 정적 페이지를 다시 만듭니다. 일요일은 API 한도가 낮아 피합니다.</li>
    <li>매 요청에 ETag 를 보내 바뀐 것만 다시 받고, 응답 JSON 은 data/{{측정 주}}/ 에 저장해 오프라인에서도 사이트를 재생성할 수 있습니다.</li>
    <li>수집이 실패하면(키 없음·401·429·503·응답 형식 불일치) 직전 저장본으로 사이트를 유지하고 화면 위에 ‘이번 주 자동 갱신 지연’을 표시합니다.</li>
    <li>질문이 종료(retired)되면 질문 페이지에 종료 안내와 후속 질문을 표시합니다. 답변이 비어 있으면 ‘저장된 답변이 아직 없습니다’를 표시합니다.</li>
    <li>화면에 보이는 스크립트는 계산기·필터용 자체 스크립트 하나뿐이며 외부 스크립트는 없습니다.</li>
  </ul>
</section>

<section class="section" aria-labelledby="a-limit-title">
  <h2 id="a-limit-title" class="h2-line">한계</h2>
  <ul class="rule-list">
    <li>민간 앱의 수수료율은 아직 공식 원문을 확인하지 않았습니다. 확인되기 전까지 민간 앱의 수수료 금액은 계산하지 않습니다.</li>
    <li>질문 2~4의 점수·언급 수는 공개 페이지에서 상위 3개 이름만 확인한 상태입니다. API 연결 빌드에서 채워집니다.</li>
    <li>이 사이트는 투자·세무 조언이 아닙니다. 환급금은 국세청 홈택스·손택스 안내를 기준으로 확인해 주세요.</li>
  </ul>
  <p class="more-link"><a href="index.html">계산기로 돌아가기 →</a> · <a href="fees.html">수수료 근거표 →</a></p>
  {source_line(v, v["category"]["genrank_url"])}
</section>"""
    return body


# --------------------------------------------------------------------------- 정적 파일
def sitemap_xml(v, paths) -> str:
    base = v["site"]["base_url"].rstrip("/") + "/"
    items = "".join(f"<url><loc>{esc(base + p)}</loc></url>\n" for p in paths)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + items + '</urlset>\n')


def robots_txt(v) -> str:
    base = v["site"]["base_url"].rstrip("/") + "/"
    return f"User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n"


# --------------------------------------------------------------------------- build
def build(data_dir=None, derived_dir=None, out_dir=None, week=None, with_og=True, with_fonts=True) -> dict:
    out_dir = Path(out_dir or APP_DIR)
    data_dir = Path(data_dir) if data_dir else DATA_DIR
    derived_dir = Path(derived_dir) if derived_dir else DERIVED_DIR

    v = normalize.load_view(week=week, data_dir=data_dir, derived_dir=derived_dir, derive=True)
    paths = []

    def write_page(path: str, html_text: str):
        p = out_dir / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html_text, encoding="utf-8")
        paths.append(path)

    # 홈
    body, extra_end = home_body(v)
    q1 = next((q for q in v["questions"] if q["slug"] == v["primary_question_slug"]), v["questions"][0])
    home_desc = (f"예상 환급액을 넣으면 AI가 1위로 꼽은 무료 앱(손택스 앱)과 수수료 붙는 민간 앱의 차이를 계산해 보여 드립니다. "
                 f"GenRank.com {v['week_label']} 데이터.")
    write_page("index.html", page_html(
        v, path="index.html", title="환급 그대로 — 환급금, 수수료에 깎이지 않게", desc=home_desc,
        og="home", body=body, active="calc", extra_body_end=extra_end))

    # 질문 4
    for q in v["questions"]:
        top_name = q["rows"][0]["name"] if q["rows"] else "무료 앱"
        desc = (f"GenRank.com 질문 「{q['text']}」의 {v['week_label']} 순위와 AI 6곳 24답 중 수수료를 말한 답 "
                f"{q['derived']['fee_mentioned']}개. AI가 1위로 꼽은 앱은 {top_name}.")
        write_page(f"q/{q['slug']}.html", page_html(
            v, path=f"q/{q['slug']}.html", title=f"「{q['text']}」 — AI 24답과 앱 순위 | 환급 그대로",
            desc=desc, og=f"q-{q['slug']}", body=question_body(v, q), active="questions"))

    # 앱 10
    for b in v["brands"]:
        q1r = b.get("q1")
        fee_status = (b.get("fee") or {}).get("fee_status", "needs_verification")
        fee_txt = "수수료 없음(공공)" if fee_status == "public_free" else "수수료율 확인 중(민간)"
        if q1r:
            desc = (f"AI 6곳이 「{q1['text']}」에서 {b['name']}을 {q1r['rank']}위로 꼽았습니다. "
                    f"{q1r.get('mentions')}/{q1r.get('trials')}답 · 점수 {fmt1(q1r.get('score'))}. {fee_txt}.")
        else:
            desc = f"{b['name']} — AI 추천 순위와 {fee_txt}. GenRank.com {v['week_label']} 데이터."
        write_page(f"app/{b['slug']}.html", page_html(
            v, path=f"app/{b['slug']}.html", title=f"{b['name']} — AI 추천 순위·수수료 | 환급 그대로",
            desc=desc, og=f"app-{b['slug']}", body=brand_body(v, b), active="apps"))

    # 카테고리
    c = v["category"]
    cat_desc = (f"GenRank.com {c['name_ko']} 카테고리 {v['week_label']} 순위. 질문 {c['questions']}개 · 브랜드 {c['brands']}곳. "
                f"1위 {v['category_ranking'][0]['name']} {fmt1(v['category_ranking'][0]['score'])}." if v["category_ranking"] else
                f"GenRank.com {c['name_ko']} 카테고리 {v['week_label']} 순위.")
    write_page(f"c/{c['key']}.html", page_html(
        v, path=f"c/{c['key']}.html", title=f"{c['name_ko']} — 카테고리 순위 | 환급 그대로",
        desc=cat_desc, og=f"c-{c['key']}", body=category_body(v), active="questions"))

    # 수수료 근거 · 소개
    write_page("fees.html", page_html(
        v, path="fees.html", title="수수료 근거표 — 환급 그대로",
        desc="환급 앱별 수수료 근거표. 공공 앱은 수수료 없음, 민간 앱은 공식 약관 확인 전까지 요율 확인 중으로 표시합니다.",
        og="fees", body=fees_body(v), active="fees"))
    write_page("about.html", page_html(
        v, path="about.html", title="소개와 방법론 — 환급 그대로",
        desc="「환급 그대로」가 쓰는 GenRank.com API v2 경로, 수수료 언급 집계 규칙, 주간 갱신 방식, 출처 표기.",
        og="about", body=about_body(v), active="about"))

    # sitemap · robots
    (out_dir / "sitemap.xml").write_text(sitemap_xml(v, paths), encoding="utf-8")
    (out_dir / "robots.txt").write_text(robots_txt(v), encoding="utf-8")

    result = {"week": v["week"], "source": v["source"], "pages": paths}
    if with_og:
        try:
            result["og"] = [str(p.name) for p in make_og.generate(v, out_dir / "og")]
        except Exception as e:  # Pillow/폰트가 없으면 og 없이 진행
            result["og_error"] = f"{type(e).__name__}: {e}"
    if with_fonts:
        result["fonts"] = make_fonts.build_fonts(out_dir)
    return result


def main():
    ap = argparse.ArgumentParser(description="환급 그대로 정적 사이트 빌드")
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--derived-dir", default=None)
    ap.add_argument("--out", default=None, help="출력 폴더 (기본: app/)")
    ap.add_argument("--week", default=None)
    ap.add_argument("--no-og", action="store_true")
    ap.add_argument("--no-fonts", action="store_true")
    args = ap.parse_args()
    res = build(args.data_dir, args.derived_dir, args.out, args.week,
                with_og=not args.no_og, with_fonts=not args.no_fonts)
    print(f"build: week {res['week']} ({res['source']}) → {len(res['pages'])} pages")
    for p in res["pages"]:
        print("  ", p)
    if res.get("og_error"):
        print("  og skipped:", res["og_error"])
    if res.get("fonts") and not res["fonts"].get("ok"):
        print("  fonts skipped:", res["fonts"].get("reason"))
    elif res.get("fonts"):
        print(f"  fonts: sans {res['fonts'].get('sans-subset.woff2', 0):,} B · bold {res['fonts'].get('sans-bold-subset.woff2', 0):,} B")


if __name__ == "__main__":
    main()
