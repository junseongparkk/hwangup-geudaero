#!/usr/bin/env python3
"""정적 사이트 빌더 — data/{week} + derived + fees → HTML 18쪽, sitemap, robots, og 이미지.

    python3 scripts/build_site.py
    python3 scripts/build_site.py --out /tmp/x --no-og --no-fonts

모든 내부 링크는 상대 경로. 첫 HTML 에 핵심 숫자와 문장이 들어가고, 모션은 app.js 가 html.js 를 붙일 때만 켠다.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import APP_DIR, DATA_DIR, DERIVED_DIR, load_json  # noqa: E402
import make_fonts  # noqa: E402
import make_og  # noqa: E402
import normalize  # noqa: E402

TAG_TEXT = {"public": "공공", "private": "민간"}
STATUS_KO = {"active": "측정 중", "retired": "종료"}
VERIFIED_STATUSES = ("verified_range", "verified_fixed")
REFERENCE_STATUS = "historical_official_range"
CALCULABLE_STATUSES = VERIFIED_STATUSES + (REFERENCE_STATUS,)
WEEK_LABEL_NOTE = "GenRank 자체 주간 측정 라벨(일요일 시작)"
PUBLIC_BASIS_OFFICIAL = "official_free_stated"
PUBLIC_BASIS_NO_NOTICE = "no_fee_notice_found"
PUBLIC_BASIS_LABELS = {
    PUBLIC_BASIS_OFFICIAL: "수수료 0원(공식 무료 안내)",
    PUBLIC_BASIS_NO_NOTICE: "공공 직접 서비스 · 별도 이용료 안내 확인되지 않음",
}
ESTIMATION_NOTICE = ("이 결과는 공개된 요율을 입력 금액에 적용한 단순 예상치입니다. 실제 결제액은 신고 유형, 적용 구간, "
                    "최종 확정 환급액, 최소·고정 요금 및 부가세 조건에 따라 달라질 수 있습니다. "
                    "최종 금액은 각 서비스의 결제 화면과 약관에서 확인하세요.")
VAT_UNKNOWN_TEXT = "부가세 포함 여부 미확인"

CLEAR_GOV_URL = "https://www.hometax.go.kr/"


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def fee_status_of(fee) -> str:
    return (fee or {}).get("fee_status", "needs_verification")


def public_basis_level(fee) -> str:
    """공공 서비스 0원 표기의 근거 수준 — 공식 문서가 무료를 명시한 경우와 별도 이용료 안내만 확인되지 않은 경우를 구분한다."""
    lvl = (fee or {}).get("fee_basis_level")
    return lvl if lvl in PUBLIC_BASIS_LABELS else PUBLIC_BASIS_NO_NOTICE


def public_basis_label(fee) -> str:
    return PUBLIC_BASIS_LABELS[public_basis_level(fee)]


def public_basis_short(fee) -> str:
    """‘공공’ 태그 뒤에 붙는 짧은 근거 표기."""
    return public_basis_label(fee).replace("공공 직접 서비스 · ", "")


def week_range_text(v) -> str:
    """‘2026-53주 · 2026-12-27~2027-01-02 (일요일 시작)’."""
    return f"{v['week_label']} · {v.get('week_range', '')} (일요일 시작)"


def week_rule_text(v) -> str:
    return f"{week_range_text(v)} — GenRank 자체 주간 측정 라벨"


def fee_option_label(fee) -> str:
    """선택 목록·요약에 쓰는 짧은 수수료 표기."""
    fee = fee or {}
    status = fee_status_of(fee)
    if status == "public_free":
        return public_basis_label(fee)
    if status in CALCULABLE_STATUSES:
        return fee.get("fee_rate_display") or ""
    return "요율 확인 중"


def fee_inline_label(fee) -> str:
    """‘수수료 ’ 뒤에 붙는 표기 — 공공은 근거 수준 표기, 확인된 요율은 범위/요율, 과거 참고 범위는 ‘참고’, 확인 전은 확인 중."""
    fee = fee or {}
    status = fee_status_of(fee)
    if status == "public_free":
        return public_basis_label(fee)
    if status == REFERENCE_STATUS:
        lo, hi = fee.get("fee_rate_min_percent"), fee.get("fee_rate_max_percent")
        base = f"{lo:g}~{hi:g}%" if lo is not None and hi is not None else (fee.get("fee_rate_display") or "")
        return "참고 " + base
    if status in VERIFIED_STATUSES:
        return fee.get("fee_rate_display") or ""
    return "확인 중"


def fee_range(fee):
    """(최소 요율, 최대 요율, 부가세 별도 여부) — 확인 전이면 None.

    부가세는 3상태(true | false | None)를 그대로 돌려준다. bool()로 바꾸지 않는다 — null은 ‘미확인’이지 ‘별도 아님’이 아니다.
    """
    fee = fee or {}
    status = fee_status_of(fee)
    vat = fee.get("vat_separate")
    if status == "public_free":
        return 0.0, 0.0, None
    if status in ("verified_range", REFERENCE_STATUS):
        lo, hi = fee.get("fee_rate_min_percent"), fee.get("fee_rate_max_percent")
        if lo is None or hi is None:
            return None
        return float(lo), float(hi), vat
    if status == "verified_fixed":
        r = fee.get("fee_rate_percent")
        if r is None:
            return None
        return float(r), float(r), vat
    return None


def vat_status_text(fee) -> str:
    """요약표·결과 카드에 쓰는 부가세 상태 3상태 표기."""
    fee = fee or {}
    status = fee_status_of(fee)
    v = fee.get("vat_separate")
    if status == "public_free":
        return "해당 없음(공공 서비스)"
    if v is True:
        return "부가세 별도(요율에 10% 가산)"
    if v is False:
        return "부가세 별도 아님(공식 확인)"
    if status == "needs_verification":
        return "미확인"
    return VAT_UNKNOWN_TEXT


def vat_short_text(fee) -> str:
    fee = fee or {}
    status = fee_status_of(fee)
    v = fee.get("vat_separate")
    if status == "public_free":
        return "해당 없음"
    if v is True:
        return "별도(+10%)"
    if v is False:
        return "별도 아님"
    if status == "needs_verification":
        return "미확인"
    return "포함 여부 미확인"


def fee_reference_label(fee) -> str:
    """과거 공식 게시물 참고 범위를 현재 확정 요율과 구분하는 표기."""
    fee = fee or {}
    if fee_status_of(fee) != REFERENCE_STATUS:
        return ""
    pub = fee.get("published_or_effective_date")
    return (f"2022년 공식 게시물 참고 범위{'(' + pub + ')' if pub else ''} — 현재 적용 여부 미확인 · 참고 시뮬레이션")


def fee_kind_label(b) -> str:
    fee = b.get("fee") or {}
    if fee_status_of(fee) == "public_free":
        return f"{TAG_TEXT[b['kind']]} · {public_basis_short(fee)}"
    return f"{TAG_TEXT[b['kind']]} · {fee_option_label(fee)}"


def fee_sources_html(fee) -> str:
    links = []
    for s in fee.get("sources") or []:
        if s.get("url"):
            links.append(f'<a href="{esc(s["url"])}" rel="noopener" target="_blank">{esc(s.get("title") or s["url"])}</a>')
    if not links and fee.get("evidence_url"):
        links.append(f'<a href="{esc(fee["evidence_url"])}" rel="noopener" target="_blank">'
                     f'{esc(fee.get("evidence_title") or "공식 페이지")}</a>')
    return " · ".join(links) if links else "—"


def seed_chip(is_seed: bool) -> str:
    return '<span class="seed-chip">시드</span>' if is_seed else ""


def fmt1(x) -> str:
    return "" if x is None else f"{float(x):.1f}"


def fmt_krw_short(n) -> str:
    """1000000 → '100만 원', 그 외는 쉼표 숫자 + '원'."""
    if n is None:
        return ""
    n = int(n)
    if n % 10000 == 0 and n >= 10000:
        return f"{n // 10000}만 원"
    return f"{n:,}원"


def fmt_weight(w) -> str:
    if w is None:
        return "—"
    return f"{round(float(w) * 100):d}%"


def mention_breakdown_html(dv) -> str:
    """수수료 언급 집계 — 핵심 수치 다섯 개와 부정 표현만 답의 소속 집합을 함께 적는다."""
    total = dv.get("total", dv.get("answers", 0))
    fee = dv.get("fee_mentioned", 0)
    free = dv.get("free_mentioned", 0)
    both = dv.get("both_mentioned", 0)
    fee_only = dv.get("fee_only", 0)
    free_only = dv.get("free_only", 0)
    neither = dv.get("neither", 0)
    neg = dv.get("negated_only", 0)
    neg_in_free = dv.get("negated_only_in_free_mentioned", 0)
    neg_not_free = dv.get("negated_only_not_free_mentioned", neg - neg_in_free)
    cells = [("전체 답변", total), ("수수료 언급", fee), ("무료 언급", free),
             ("수수료·무료 동시", both), ("수수료만", fee_only)]
    dl = ('<dl class="mention-sums" aria-label="수수료 언급 핵심 수치">'
          + "".join(f'<div><dt>{esc(k)}</dt><dd>{v}</dd></div>' for k, v in cells) + '</dl>')
    if neg == 0:
        where = "부정 표현만 답은 없습니다"
    elif neg_in_free == neg and neg_not_free == 0:
        where = f"부정 표현만 {neg}답은 수수료 언급 {fee}에 들지 않고 무료 언급 {free}의 부분집합인 무료만 {free_only}답에 포함됩니다"
    elif neg_in_free == 0:
        where = f"부정 표현만 {neg}답은 수수료 언급 {fee}·무료 언급 {free} 둘 다에 들지 않아 둘 다 아님 {neither}에 포함됩니다"
    else:
        where = (f"부정 표현만 {neg}답 중 {neg_in_free}답은 무료만 {free_only}답에, "
                 f"{neg_not_free}답은 둘 다 아님 {neither}에 포함됩니다")
    note = (f'<p class="mention-note">합계 확인: 동시 {both} + 수수료만 {fee_only} + 무료만 {free_only} + 둘 다 아님 {neither} = 전체 {total}. '
            f'수수료 언급·무료 언급·부정 표현만 세 플래그는 서로 독립이며 중복을 허용합니다. {esc(where)}.</p>')
    return dl + note


# --------------------------------------------------------------------------- 공통 조각
def source_line(v, url, extra=None, dark: bool = False) -> str:
    """데이터 옆에 붙는 출처 줄 — '출처: GenRank.com' 과 측정 주, 주차 규칙, 원 페이지 링크가 한 줄에."""
    extra_html = "".join(extra or [])
    link_label = "GenRank에서 보기"
    cls = "source-line source-line-dark" if dark else "source-line"
    return (f'<p class="{cls}"><span class="source-strong">출처: GenRank.com</span>'
            f'<span class="sep" aria-hidden="true">·</span><span>{esc(v["week"])} 주({esc(v["week_label"])}) 측정</span>'
            f'<span class="sep" aria-hidden="true">·</span><span class="week-note">{esc(week_rule_text(v))}</span>'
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
    return (f'<header class="masthead"><span class="scroll-progress" aria-hidden="true"></span><div class="masthead-in">'
            f'<a class="wordmark" href="{rel}index.html">{WM_MARK}환급 그대로</a>'
            f'<nav aria-label="주요 메뉴">{"".join(links)}</nav></div></header>')


def banner_html(v) -> str:
    out = []
    if v["source"] == "seed":
        out.append('<div class="notice-strip" role="note"><div class="notice-strip-in">'
                   '<strong>미리보기 시드</strong>'
                   '<span>2026-52주 공개 페이지에서 확인한 값은 그대로 두고, 답변 원문과 AI별 내역은 시드로 채워 둔 상태입니다. '
                   'GENRANK_API_KEY를 연결하면 실제 API 응답으로 바뀝니다.</span></div></div>')
    fresh = v.get("freshness") or {}
    if str(fresh.get("status", "")).startswith("fallback"):
        out.append('<div class="notice-strip notice-strip-warn" role="status"><div class="notice-strip-in">'
                   '<strong>이번 주 자동 갱신 지연</strong>'
                   '<span>마지막 자동 수집이 실패해 지난 저장본을 보여 줍니다. 다음 주간 갱신에 다시 시도합니다.</span>'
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


OG_IMAGE_PATH = "assets/og-thumbnail.png"
OG_IMAGE_ALT = "환급 그대로 — AI 1번 자리 사전 검수 영수증"


def og_image_for(path: str) -> str:
    """페이지마다 그 내용에 맞는 공유 그림(og/*.png)을 고른다. 파일이 없으면 공용 썸네일로 폴백."""
    fixed = {"index.html": "og/home.png", "about.html": "og/about.png", "fees.html": "og/fees.png"}
    if path in fixed:
        name = fixed[path]
    elif path.startswith("c/") and path.endswith(".html"):
        name = "og/c-" + path[2:-5] + ".png"
    elif path.startswith("q/") and path.endswith(".html"):
        name = "og/q-" + path[2:-5] + ".png"
    elif path.startswith("app/") and path.endswith(".html"):
        name = "og/app-" + path[4:-5] + ".png"
    else:
        name = OG_IMAGE_PATH
    return name if (APP_DIR / name).exists() else OG_IMAGE_PATH


def page_html(v, *, path: str, title: str, desc: str, body: str, active: str,
              extra_head: str = "", extra_body_end: str = "") -> str:
    site = v["site"]
    base = site["base_url"].rstrip("/") + "/"
    rel = "../" if "/" in path else ""
    canonical = base + path
    og_url = base + og_image_for(path)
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
<meta property="og:image:alt" content="{esc(OG_IMAGE_ALT)}">
<meta property="og:url" content="{esc(canonical)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(og_url)}">
<meta name="theme-color" content="#000000">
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
def ledger_row(r, rel: str, link_prefix: str = "app/", max_score=None, index: int = 0) -> str:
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
    if r.get("mention_label"):
        meta_bits.append(esc(r["mention_label"]))
    elif r.get("mentions") is not None and r.get("trials") is not None:
        meta_bits.append(f'{r["mentions"]}/{r["trials"]}회')
    if r.get("leader") == "공동 선두" and r.get("sort_label"):
        meta_bits.append(esc(r["sort_label"]))
    if r.get("stdev") is not None:
        meta_bits.append(f'±{fmt1(r["stdev"])}')
    if not meta_bits and r.get("previous_rank") is not None:
        meta_bits.append("전주와 같은 순위" if r["previous_rank"] == r["rank"] else f'전주 {r["previous_rank"]}위')
    meta_html = f'<span class="l-meta">{" · ".join(meta_bits)}</span>' if meta_bits else ""
    delay = min(index, 9) * 55
    bar_html = ""
    if r.get("score") is not None and max_score:
        val = float(r["score"])
        pct = round(max(1.5, min(100.0, val / float(max_score) * 100.0)), 1) if val > 0 else 0.0
        bar_html = (f'<span class="l-bar" aria-hidden="true">'
                    f'<span class="l-bar-fill" style="--sx:{pct / 100:.4f}"></span></span>')
    if r.get("score") is not None:
        score_html = (f'<span class="l-score" data-count="{fmt1(r["score"])}" data-decimals="1">'
                      f'{fmt1(r["score"])}</span>')
    else:
        score_html = '<span class="l-score l-score-empty" aria-label="점수 없음">—</span>'
    gu = r.get("genrank_url")
    src_html = (f'<a class="l-genrank" href="{esc(gu)}" rel="noopener" target="_blank" '
                f'aria-label="{esc(r["name"])} GenRank 원문 페이지">GenRank 원문 ↗</a>') if gu else ""
    return (f'<li class="ledger-row" data-kind="{kind or "none"}" data-reveal style="--reveal-delay:{delay}ms">{opener}'
            f'<span class="l-rank">{r["rank"]}</span>'
            f'<span class="l-main"><span class="l-name">{esc(r["name"])} {tag}</span>'
            f'{meta_html}{bar_html}</span>'
            f'{score_html}{closer}{src_html}</li>')


def ledger_html(rows, rel: str, link_prefix: str = "app/", id: str | None = None) -> str:
    id_attr = f' id="{id}"' if id else ""
    scores = [float(r["score"]) for r in rows if r.get("score") is not None]
    max_score = max(scores) if scores else None
    return (f'<ol class="ledger" data-reveal-group{id_attr}>'
            + "".join(ledger_row(r, rel, link_prefix, max_score, i) for i, r in enumerate(rows)) + "</ol>")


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


def score_ruler(score: float, tone: str, scale_max: float = 100.0) -> str:
    """히어로 점수 눈금자 — 0–100(또는 scale_max) 스케일 · 1px 베이스라인 · 4px 규칙선 · 마이크로 틱.

    카테고리 점수 눈금자는 0–100이 아니라 그 주 최고점을 끝으로 잡아 라벨도 그 값에 맞춘다(질문별 0–100 점수로 오인되지 않게).
    """
    pct = max(0.0, min(100.0, float(score) / float(scale_max or 100.0) * 100.0))
    ticks = []
    for i in range(21):
        cls = ' class="maj"' if i % 5 == 0 else ""
        ticks.append(f'<i{cls} style="left:{i * 5}%"></i>')
    if abs(float(scale_max) - 100.0) < 0.01:
        labels = ["0", "25", "50", "75", "100"]
    else:
        labels = [("0" if i == 0 else f"{round(float(scale_max) * i / 4, 1):g}") for i in range(5)]
    labels_html = "".join(f"<b>{esc(x)}</b>" for x in labels)
    return (f'<span class="sc-ruler" aria-hidden="true">'
            f'<span class="sc-track"><span class="sc-bar-fill {tone}" style="--sx:{pct / 100:.3f}"></span>'
            f'<span class="sc-needle" style="left:{pct:.1f}%"></span></span>'
            f'<span class="sc-ticks">{"".join(ticks)}</span>'
            f'<span class="sc-labels">{labels_html}</span>'
            f'</span>')


# --------------------------------------------------------------------------- 교차 진단 (실데이터 계산)
PUBLIC_FREE_NAMES = ("손택스", "홈택스")
DIAG_DEFAULT_AMOUNT = 300000
DIAG_DEFAULT_SLUG = "samjjomsam"


def calc_net_at(amount, fee):
    """환급액 amount에서의 예상 실수령 — app.js 계산기와 같은 규칙.

    공공은 그대로(전액), 확인 요율은 ceil(환급액×요율) 범위, 부가세 별도(true)만 10% 가산,
    100만 원 이상 고정 수수료 앱은 계산 보류, 요율 미확인 앱은 보류.
    """
    import math
    fee = fee or {}
    status = fee_status_of(fee)
    if status == "public_free":
        return {"pending": False, "kind": "free", "min": amount, "max": amount, "fee_min": 0, "fee_max": 0}
    if status in ("verified_range", REFERENCE_STATUS, "verified_fixed"):
        rg = fee_range(fee)
        if not rg:
            return {"pending": True, "kind": "unverified"}
        lo, hi, vat = rg
        if vat is True:
            lo = round(lo * 1.1 * 100) / 100
            hi = round(hi * 1.1 * 100) / 100
        thr = fee.get("fixed_fee_threshold_krw") or 0
        if thr and amount >= thr:
            return {"pending": True, "kind": "fixed_threshold", "threshold": thr}
        fmin = math.ceil(amount * lo / 100)
        fmax = math.ceil(amount * hi / 100)
        kind = (REFERENCE_STATUS if status == REFERENCE_STATUS
                else ("fixed" if status == "verified_fixed" else "range"))
        return {"pending": False, "kind": kind, "min": amount - fmax, "max": amount - fmin,
                "fee_min": fmin, "fee_max": fmax, "rate_lo": lo, "rate_hi": hi}
    return {"pending": True, "kind": "unverified"}


def _tracked_rank(v):
    """질문 1 언급 기준 추적 앱 10곳의 순위(동률은 질문 1 정렬 순서)."""
    def key(b):
        q = b.get("q1") or {}
        return (-(q.get("mentions") or 0), q.get("rank") or 9999, b["name"])
    order = sorted(v["brands"], key=key)
    return {b["slug"]: i for i, b in enumerate(order, start=1)}


def _short_q(slug, idx):
    return f"질문 {idx}"


def compute_cross_insights(v):
    """2026-12-27 스냅샷에서 빌드 시점에 직접 계산하는 교차 수치 — 지어낸 값 없음."""
    qs = v["questions"]
    per_q = []
    for i, q in enumerate(qs, start=1):
        rows = [r for r in q["rows"] if (r.get("mentions") or 0) > 0]
        total = sum((r.get("mentions") or 0) for r in rows)
        hhi = sum(((r.get("mentions") or 0) / total) ** 2 for r in rows) if total else 0.0
        top_m = max((r.get("mentions") or 0 for r in rows), default=0)
        top_names = [r["name"] for r in rows if (r.get("mentions") or 0) == top_m and top_m > 0]
        # 상위 3위권(동률 포함): 경쟁 순위 = 1 + 나보다 언급이 많은 앱 수
        top3 = [r["name"] for r in rows
                if (r.get("mentions") or 0) > 0
                and 1 + sum(1 for o in rows if (o.get("mentions") or 0) > (r.get("mentions") or 0)) <= 3]
        cutoff = top_m
        resps = [r for r in q["responses"] if r.get("status") == "ok" and r.get("text")]
        no_free = [r for r in resps if not any(n in r["text"] for n in PUBLIC_FREE_NAMES)]
        per_q.append({
            "idx": i, "slug": q["slug"], "text": q["text"],
            "n_entities": len(rows), "total_mentions": total,
            "hhi": round(hhi, 4), "top1_mentions": top_m, "top1_share": round((top_m / total) if total else 0.0, 4),
            "top1_names": top_names, "top3_names": top3, "top3_cutoff": cutoff,
            "answers": len(resps), "no_free_answers": len(no_free), "son_answers": sum(1 for r in resps if "손택스" in r["text"]),
            "home_answers": sum(1 for r in resps if "홈택스" in r["text"]),
        })
    tot_answers = sum(p["answers"] for p in per_q)
    tot_no_free = sum(p["no_free_answers"] for p in per_q)
    # 4개 질문 모두 상위 3위권(동률 포함)에 든 앱
    common_top3 = None
    for p in per_q:
        s = set(p["top3_names"])
        common_top3 = s if common_top3 is None else (common_top3 & s)
    common_top3 = sorted(common_top3 or [])
    # 1위 그룹 변동
    top1_groups = [tuple(p["top1_names"]) for p in per_q]
    distinct_top1 = len(set(top1_groups))
    # 질문×추적 앱 언급 행렬
    brands = v["brands"]
    tr = _tracked_rank(v)
    matrix = []
    for b in brands:
        cells = []
        for q in qs:
            row = next((r for r in q["rows"] if r.get("local_slug") == b["slug"]), None)
            cells.append((row or {}).get("mentions") or 0)
        matrix.append({"slug": b["slug"], "name": b["name"], "kind": b["kind"],
                       "tracked_rank": tr[b["slug"]], "cells": cells,
                       "genrank_url": b.get("genrank_url")})
    # 300,000원 기준 언급 순위 vs 실수령 순위
    amount = DIAG_DEFAULT_AMOUNT
    net_rows = []
    for b in brands:
        nr = calc_net_at(amount, b.get("fee"))
        net_rows.append({"slug": b["slug"], "name": b["name"], "kind": b["kind"],
                         "tracked_rank": tr[b["slug"]], "net": nr,
                         "q1_mentions": (b.get("q1") or {}).get("mentions") or 0})
    calculable = [x for x in net_rows if not x["net"]["pending"]]
    for x in calculable:
        x["net_rank"] = 1 + sum(1 for y in calculable if y["net"]["min"] > x["net"]["min"])
        x["delta"] = x["tracked_rank"] - x["net_rank"]
    best_net = max((x["net"]["max"] for x in calculable), default=amount)
    best_names = [x["name"] for x in calculable if x["net"]["max"] == best_net]
    riser = max(calculable, key=lambda x: (x["delta"], -x["tracked_rank"])) if calculable else None
    faller = min(calculable, key=lambda x: (x["delta"], x["tracked_rank"])) if calculable else None
    pending_top = sorted([x for x in net_rows if x["net"]["pending"]], key=lambda x: x["tracked_rank"])
    highest_share = max(per_q, key=lambda p: p["hhi"]) if per_q else None
    lowest_share = min(per_q, key=lambda p: p["hhi"]) if per_q else None
    return {
        "per_q": per_q, "answers": tot_answers, "no_free_answers": tot_no_free,
        "no_free_pct": round(100.0 * tot_no_free / tot_answers, 1) if tot_answers else 0.0,
        "common_top3": common_top3, "distinct_top1": distinct_top1, "n_questions": len(per_q),
        "matrix": matrix, "amount": amount, "net_rows": net_rows, "calculable_count": len(calculable),
        "best_net": best_net, "best_names": best_names, "riser": riser, "faller": faller,
        "pending_top": pending_top, "highest_share": highest_share, "lowest_share": lowest_share,
        "tracked_rank": tr,
    }


def fmt_won(n):
    return f"{int(round(n)):,}"


def compute_board_insights(v, cross):
    """검증 보드에 박는 스냅샷 JSON 기반 결정론적 수치 — 지어낸 값 없음."""
    cal = [x for x in cross["net_rows"] if not x["net"]["pending"]]
    changed = [x for x in cal if x.get("delta") not in (0, None)]
    n_cal = len(cal)
    n_changed = len(changed)
    paid = [b for b in v["brands"] if b["kind"] == "private" and (b.get("q1") or {}).get("mentions") is not None]
    paid.sort(key=lambda b: (-((b.get("q1") or {}).get("mentions") or 0), cross["tracked_rank"][b["slug"]], b["name"]))
    top_paid = paid[0] if paid else None
    fb = next((x for x in cross["net_rows"] if top_paid and x["slug"] == top_paid["slug"] and not x["net"]["pending"]), None)
    tied = bool(fb and sum(1 for y in cal if y["net"]["min"] == fb["net"]["min"]) > 1)
    return {
        "calculable_count": n_cal, "reversal_count": n_changed,
        "reversal_pct": round(100.0 * n_changed / n_cal, 1) if n_cal else 0.0,
        "top_paid_slug": top_paid["slug"] if top_paid else None,
        "top_paid_name": top_paid["name"] if top_paid else "",
        "top_paid_mentions": (top_paid.get("q1") or {}).get("mentions") if top_paid else None,
        "top_paid_trials": (top_paid.get("q1") or {}).get("trials") if top_paid else None,
        "top_paid_mention_label": (top_paid.get("q1") or {}).get("mention_label") if top_paid else None,
        "top_paid_tracked_rank": fb["tracked_rank"] if fb else None,
        "top_paid_net_rank": fb.get("net_rank") if fb else None,
        "top_paid_delta": fb.get("delta") if fb else None,
        "top_paid_tied": tied,
        "answers": cross["answers"], "no_free_answers": cross["no_free_answers"],
        "no_free_pct": cross["no_free_pct"],
        "riser": cross["riser"], "faller": cross["faller"],
        "best_name": best_name(cross), "best_net": cross["best_net"],
    }


def _rank_move_arrow(net_delta):
    """실수령 순위 - 언급 순위. 양수면 순위가 내려갔다는 뜻이라 ▼."""
    if net_delta is None:
        return ""
    if net_delta > 0:
        return f"▼{net_delta}"
    if net_delta < 0:
        return f"▲{-net_delta}"
    return "변동 없음"


def _cross_delta_arrow(delta):
    """compute_cross_insights 의 delta = 언급 순위 - 실수령 순위. 양수면 순위가 올랐다는 뜻이라 ▲."""
    if delta is None:
        return ""
    if delta > 0:
        return f"▲{delta}"
    if delta < 0:
        return f"▼{-delta}"
    return "변동 없음"


def board_insight_text(ri, n_ai):
    """보드 하단 한 줄 인사이트 — 미언급 공공 경로 비율 · 유료 1위 역전 · 순위 뒤집힘 비율."""
    if not (ri["top_paid_name"] and ri["top_paid_net_rank"] and ri["riser"]):
        return ""
    tie = "공동 " if ri["top_paid_tied"] else ""
    down = _cross_delta_arrow(ri["top_paid_delta"]) if ri["top_paid_delta"] is not None else ""
    rz = ri["riser"]
    return (f"AI {n_ai}곳의 {ri['answers']}답 중 {ri['no_free_answers']}답({ri['no_free_pct']:.1f}%)은 공공 경로(손택스·홈택스)를 한 번도 말하지 않았습니다. "
            f"가장 많이 언급된 유료 앱 {ri['top_paid_name']}({ri['top_paid_mentions']}/{ri['top_paid_trials']}회)의 언급 순위는 "
            f"{ri['top_paid_tracked_rank']}위지만 실수령은 {tie}{ri['top_paid_net_rank']}위({down})로 내려갑니다 — "
            f"언급 {rz['tracked_rank']}위 {rz['name']}의 실수령 순위는 {rz['net_rank']}위(▲{rz['delta']})이고, "
            f"계산 가능한 {ri['calculable_count']}곳 중 {ri['reversal_count']}곳({ri['reversal_pct']:.1f}%)은 언급 순위와 실수령 순위가 다릅니다.")


STAMP_TEXT = {
    "switch": {"kind": "switch", "lines": ["전환", "권장"], "text": "전환 권장"},
    "pass": {"kind": "pass", "lines": ["통과", "0원"], "text": "통과 · 0원"},
    "hold": {"kind": "hold", "lines": ["계산", "보류"], "text": "계산 보류"},
    "check": {"kind": "check", "lines": ["확인", "중"], "text": "확인 중"},
}


def receipt_code(slug: str) -> str:
    """검수번호 뒤 3글자 — slug 에서 결정적으로 만든 표시(실제 영수증 번호 아님)."""
    parts = [p for p in str(slug or "").split("-") if p]
    if not parts:
        return "APP"
    if len(parts) == 1:
        return parts[0][:3].upper()
    return (parts[0][:2] + parts[1][:1]).upper()


def receipt_number(week_label: str, amount, slug: str) -> str:
    """검수번호 HGD-53-300000-SAM — 주차·금액·앱 코드로 결정적 생성."""
    wk = str(week_label or "").split("-")[-1]
    wk = "".join(ch for ch in wk if ch.isdigit()) or "00"
    return f"HGD-{wk}-{int(amount or 0)}-{receipt_code(slug)}"


def fee_rate_short(fee) -> str:
    """원장 수수료 줄 옆에 붙는 짧은 요율 표기."""
    fee = fee or {}
    status = fee_status_of(fee)
    if status == "public_free":
        return "0원"
    if status == REFERENCE_STATUS:
        lo, hi = fee.get("fee_rate_min_percent"), fee.get("fee_rate_max_percent")
        return f"{rate_plain(lo)}~{rate_plain(hi)}% 참고" if lo is not None and hi is not None else "참고 요율"
    if status == "verified_fixed":
        r = fee.get("fee_rate_percent")
        if r is None:
            return "요율 확인 중"
        return f"{rate_plain(r)}% + 부가세" if fee.get("vat_separate") is True else f"{rate_plain(r)}%"
    if status == "verified_range":
        lo, hi = fee.get("fee_rate_min_percent"), fee.get("fee_rate_max_percent")
        return f"{rate_plain(lo)}~{rate_plain(hi)}%" if lo is not None and hi is not None else "요율 확인 중"
    return "요율 확인 중"


def board_calc(amount, slug, v, cross):
    """영수증 분기 계산 — app.js boardCalc 와 같은 규칙·같은 문구(스냅샷 JSON 결정론)."""
    b = next((x for x in v["brands"] if x["slug"] == slug), v["brands"][0])
    fee = b.get("fee") or {}
    nr = calc_net_at(amount, fee)
    tr = cross["tracked_rank"][b["slug"]]
    q1r = b.get("q1") or {}
    margin = q1r.get("mention_label") or (f"{q1r.get('mentions')}/{q1r.get('trials')}회" if q1r.get("mentions") is not None else "")
    name = b["name"]
    best = best_name(cross)
    # 최고 실수령은 입력 금액에서 계산 가능한 앱의 최대 실수령(app.js bestNetOf 와 같은 규칙)
    _nets = [calc_net_at(amount, x.get("fee")) for x in v["brands"]]
    _vals = [n["max"] for n in _nets if not n["pending"]]
    best_net = max(_vals) if _vals else amount
    # 실수령 순위는 300,000원 기준 cross 가 아니라 입력 금액 기준으로 계산한다
    cal = [{"net": calc_net_at(amount, x.get("fee"))} for x in v["brands"]]
    cal = [x for x in cal if not x["net"]["pending"]]
    rank_kind = "공공" if b["kind"] == "public" else "민간"
    conv = []
    for label, a in (("30만", 300000), ("50만", 500000), ("100만", 1000000)):
        n = calc_net_at(a, fee)
        if n["pending"]:
            txt, pend = "—", True
        elif n["kind"] == "free":
            txt, pend = "0원", False
        else:
            txt, pend = fee_range_text(n["fee_min"], n["fee_max"]) + "원", False
        conv.append({"label": label, "amt": a, "text": txt, "pending": pend, "on": a == amount})
    rcp_no = receipt_number(v["week_label"], amount, b["slug"])
    out = {
        "slug": b["slug"], "name": name, "kind": b["kind"], "amount": amount,
        "tracked_rank": tr,
        "mention_meta": f"{name} · {margin} · {rank_kind}" if margin else f"{name} · {rank_kind}",
        "no_line": "검수번호 " + rcp_no, "receipt_no": rcp_no,
        "rate_short": fee_rate_short(fee),
        "best_name": best, "conv": conv,
    }
    if nr["pending"]:
        if nr["kind"] == "unverified":
            loss_sub = "요율 확인 중 — 공식 문서에 자체 요율이 없습니다"
            verdict = f"{name} — 공식 문서에서 요율을 확인하지 못해 계산을 보류합니다. 홈택스로 직접 신고하면 0원."
            st = STAMP_TEXT["check"]
        else:
            thr = nr.get("threshold", 1000000)
            loss_sub = f"고정 수수료 적용 가능 — 정액 비공개({fmt_won(thr)}원 이상)"
            verdict = f"예상 환급액 {fmt_won(thr)}원 이상은 {name} 고정 수수료 적용 가능(정액 비공개)으로 계산을 보류합니다."
            st = STAMP_TEXT["hold"]
        calc_note = f"금액을 계산하지 않았습니다 — {loss_sub}. 예상치이며 실제 환급액·수수료는 다를 수 있습니다."
        out.update({
            "status": "pending", "loss_text": "계산 보류", "fee_display": "계산 보류", "loss_sub": loss_sub,
            "gap_text": "계산 보류", "net_text": "계산 보류", "rank_text": f"{tr}위 → 계산 불가",
            "verdict": verdict, "calc_note": calc_note,
            "stamp_kind": st["kind"], "stamp_lines": st["lines"], "stamp_text": st["text"],
            "annual": "—", "advice": "권장 경로 · 홈택스 직접 신고 (요율 확인 전)", "advice_kind": "switch",
        })
        return out
    net_rank = 1 + sum(1 for y in cal if y["net"]["min"] > nr["min"])
    tied = sum(1 for y in cal if y["net"]["min"] == nr["min"]) > 1
    delta = net_rank - tr
    rank_text = f"{tr}위 → {'공동 ' if tied else ''}{net_rank}위 ({_rank_move_arrow(delta)})"
    lo_gap, hi_gap = best_net - nr["max"], best_net - nr["min"]
    gap_text = "0" if lo_gap == 0 and hi_gap == 0 else (fmt_won(lo_gap) if lo_gap == hi_gap else f"{fmt_won(lo_gap)}~{fmt_won(hi_gap)}")
    if nr["kind"] == "free":
        st = STAMP_TEXT["pass"]
        out.update({
            "status": "free", "loss_text": "0", "fee_display": "0",
            "loss_sub": "공공 직접 서비스 · 별도 이용료 안내 확인되지 않음",
            "gap_text": gap_text, "net_text": fmt_won(amount), "rank_text": rank_text,
            "verdict": "이미 공공 경로입니다 — 수수료 0원. 홈택스에서 그대로 신고하세요.",
            "calc_note": f"{fmt_won(amount)}원 전액 입금 예상 · 수수료 0원. 예상치이며 실제 환급액은 다를 수 있습니다.",
            "stamp_kind": st["kind"], "stamp_lines": st["lines"], "stamp_text": st["text"],
            "annual": "공공 직접 서비스 · 누적 손실 0원",
            "advice": "권장 경로 · 홈택스에서 그대로 신고", "advice_kind": "keep",
        })
        return out
    loss_text = fee_range_text(nr["fee_min"], nr["fee_max"])
    net_text = fmt_won(nr["min"]) if nr["min"] == nr["max"] else f"{fmt_won(nr['min'])}~{fmt_won(nr['max'])}"
    # 요율 표기는 부가세 가산 전 원래 요율(앱 문서에 적힌 값)로 적는다 — app.js 의 rawLo/rawHi 와 같음
    raw_lo = fee.get("fee_rate_percent") if fee_status_of(fee) == "verified_fixed" else fee.get("fee_rate_min_percent")
    raw_hi = fee.get("fee_rate_percent") if fee_status_of(fee) == "verified_fixed" else fee.get("fee_rate_max_percent")
    if nr["kind"] in ("reference", REFERENCE_STATUS):
        loss_sub = f"참고 {rate_plain(raw_lo)}~{rate_plain(raw_hi)}% · 2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인"
        calc_note = f"{fmt_won(amount)}원 × {rate_plain(raw_lo)}~{rate_plain(raw_hi)}% = {loss_text}원 · 예상치이며 실제 환급액·수수료는 다를 수 있습니다."
    elif nr["kind"] == "fixed":
        loss_sub = f"요율 {rate_plain(raw_lo)}% + 부가세 10% 별도 (포함 {rate_plain(nr['rate_hi'])}%) · 공식 고객센터·약관 확인"
        calc_note = f"{fmt_won(amount)}원 × {rate_plain(raw_lo)}% + 부가세 10% = {loss_text}원 · 예상치이며 실제 환급액·수수료는 다를 수 있습니다."
    else:
        bits = [f"요율 {rate_plain(raw_lo)}~{rate_plain(raw_hi)}% · 공식 고객센터·약관 확인"]
        if fee.get("vat_separate") is None:
            bits.append("부가세 포함 여부 미확인")
        thr = fee.get("fixed_fee_threshold_krw")
        if thr:
            bits.append(f"{fmt_won(thr)}원 이상 고정 수수료 전환")
        loss_sub = " · ".join(bits)
        calc_note = f"{fmt_won(amount)}원 × {rate_plain(raw_lo)}~{rate_plain(raw_hi)}% = {loss_text}원 · 예상치이며 실제 환급액·수수료는 다를 수 있습니다."
    verdict = f"{name}에 내면 {loss_text}원이 수수료로 나갑니다. 홈택스로 직접 신고하면 0원."
    annual = f"연 1회 환급 기준 · 3년 누적 {fee_range_text(3 * nr['fee_min'], 3 * nr['fee_max'])}원"
    st = STAMP_TEXT["switch"]
    out.update({
        "status": "loss", "loss_text": loss_text, "fee_display": "−" + loss_text, "loss_sub": loss_sub,
        "gap_text": gap_text, "net_text": net_text, "rank_text": rank_text,
        "verdict": verdict, "calc_note": calc_note,
        "stamp_kind": st["kind"], "stamp_lines": st["lines"], "stamp_text": st["text"],
        "annual": annual,
        "advice": "권장 경로 · 홈택스 직접 신고 (약 10분)", "advice_kind": "switch",
    })
    return out


def board_initial(v, cross, amount=DIAG_DEFAULT_AMOUNT, slug=DIAG_DEFAULT_SLUG):
    """보드 첫 HTML 값 — app.js boardCalc 가 같은 규칙·같은 문구로 다시 계산한다."""
    return board_calc(amount, slug, v, cross)


def week_label_for(week_start: str) -> str:
    """주차 라벨 규칙 — 주 시작일(일요일)이 속한 해의 1월 1일이 든 주를 1번째로 놓고 7일씩 센다."""
    import datetime as _dt
    d = _dt.date.fromisoformat(str(week_start)[:10])
    jan1 = _dt.date(d.year, 1, 1)
    first_sun = jan1 - _dt.timedelta(days=(jan1.weekday() + 1) % 7)
    return f"{d.year}-{((d - first_sun).days // 7) + 1}주"


def compute_week_moves(v, cross):
    """이전 주 → 이번 주 카테고리 순위·점수 변동.

    근거는 모두 API 실데이터다 — rankings.json 의 previous_rank(94곳 전부)와
    history.json 의 주별 rank·score(상위 21곳, 11주). 언급 수는 4주 창(cells_4w) 합계라
    이번 주 기준값만 보여 주고, 다음 주 재방문 때 브라우저에 저장한 기준값과 비교한다.
    """
    hist = v.get("history") or {}
    weeks = [w for w in (hist.get("weeks") or []) if w]
    cur_week = v["week"]
    prev_week = None
    if len(weeks) >= 2:
        prev_week = weeks[-2] if weeks[-1] == cur_week else weeks[-1]
    pts = {}
    for p in hist.get("points") or []:
        pts[(p.get("entity_id"), p.get("week_start"))] = (p.get("rank"), p.get("score"))
    ent_by_slug = {}
    for eid, e in (hist.get("entities") or {}).items():
        if e.get("slug"):
            ent_by_slug[e["slug"]] = eid
    cat_by_slug = {c["local_slug"]: c for c in (v.get("category_ranking") or []) if c.get("local_slug")}
    rows = []
    for b in v["brands"]:
        c = cat_by_slug.get(b["slug"]) or {}
        rank, prev_rank, score = c.get("rank"), c.get("previous_rank"), c.get("score")
        slug = (b.get("genrank_url") or "").rsplit("/", 1)[-1] if b.get("genrank_url") else None
        eid = ent_by_slug.get(slug) or ent_by_slug.get(b.get("entity_slug") or "")
        prev_score = None
        if eid and prev_week and (eid, prev_week) in pts:
            prev_score = pts[(eid, prev_week)][1]
        rank_delta = (prev_rank - rank) if (prev_rank is not None and rank is not None) else None
        score_delta = round(score - prev_score, 1) if (score is not None and prev_score is not None) else None
        rows.append({
            "slug": b["slug"], "name": b["name"], "kind": b["kind"],
            "rank": rank, "prev_rank": prev_rank, "rank_delta": rank_delta,
            "score": score, "prev_score": prev_score, "score_delta": score_delta,
            "mentions": (b.get("q1") or {}).get("mentions"), "trials": (b.get("q1") or {}).get("trials"),
            "genrank_url": b.get("genrank_url"),
        })
    rows.sort(key=lambda r: (r["rank"] if r["rank"] is not None else 999, r["name"]))
    moved = [r for r in rows if r["rank_delta"] not in (0, None)]
    movers = []
    for c in v.get("category_ranking") or []:
        pr, rk = c.get("previous_rank"), c.get("rank")
        if pr is None or rk is None or pr == rk or rk > 25:
            continue
        slug = (c.get("genrank_url") or "").rsplit("/", 1)[-1] if c.get("genrank_url") else None
        eid = ent_by_slug.get(slug)
        ps = pts.get((eid, prev_week), (None, None))[1] if (eid and prev_week) else None
        movers.append({
            "name": c["name"], "rank": rk, "prev_rank": pr, "delta": pr - rk,
            "score_delta": round(c["score"] - ps, 1) if (c.get("score") is not None and ps is not None) else None,
            "genrank_url": c.get("genrank_url"),
        })
    movers.sort(key=lambda m: (-abs(m["delta"]), m["rank"]))
    return {
        "prev_week": prev_week, "prev_label": week_label_for(prev_week) if prev_week else "",
        "cur_week": cur_week, "cur_label": v["week_label"],
        "rows": rows, "moved": moved, "n": len(rows), "movers": movers,
    }


PUBLIC_SLOT_NAMES = ("손택스 앱", "홈택스", "위택스", "정부24", "스마트위택스")


def compute_slot_insights(v, cross):
    """GenRank API 응답만으로 계산하는 '1번 자리' 지표 — 앱 요금표(fees.json)는 쓰지 않는다.

    질문 4개 x AI 6곳의 이번 주 답변마다 GenRank 가 답변 원문에서 뽑아 매긴 엔티티 순번
    (question-*.json responses[].entities[].rank) 1번 앱을 센다. 또 질문 1 의 4주 창
    cells_4w mean_rank 로 '답변 안 평균 순번'을 계산해 언급 순위와 비교한다.
    """
    brand_by_name = {}
    for b in v["brands"]:
        brand_by_name[b["name"]] = b
        for al in b.get("aliases") or []:
            brand_by_name[al] = b
    models = v.get("models") or []
    # AI 패널 순서는 질문 1 응답에 실린 순서(패널 가중치 순)를 따른다 — 없으면 models.json 순서.
    model_order = []
    for r in ((v["questions"][0].get("responses") if v.get("questions") else None) or []):
        nm = r.get("model_name") or r.get("model_id")
        if nm and nm not in model_order:
            model_order.append(nm)
    for m in models:
        if m["name"] not in model_order:
            model_order.append(m["name"])
    weight_by_name = {m["name"]: m.get("weight") for m in models}
    per_model = {n: {"name": n, "weight": weight_by_name.get(n), "seats": [], "public": 0, "private": 0}
                 for n in model_order}
    seats = []
    per_q = []
    for i, q in enumerate(v["questions"], start=1):
        qseats = []
        for r in q.get("responses") or []:
            if r.get("status") != "ok":
                continue
            fe = r.get("first_entity")
            if not fe:
                continue
            nm = fe.get("name") or ""
            b = brand_by_name.get(nm)
            is_public = bool(nm in PUBLIC_SLOT_NAMES or (b and b.get("kind") == "public"))
            mname = r.get("model_name") or r.get("model_id") or "AI"
            seat = {
                "q_idx": i, "q_slug": q["slug"], "q_text": q["text"],
                "model_name": mname, "app": nm, "app_slug": b["slug"] if b else None,
                "app_kind": "public" if is_public else "private", "is_public": is_public,
                "genrank_url": q.get("genrank_url"),
                "anchor": (q.get("genrank_url") or "") + "#model-answers",
            }
            qseats.append(seat)
            seats.append(seat)
            pm = per_model.setdefault(mname, {"name": mname, "weight": weight_by_name.get(mname),
                                               "seats": [], "public": 0, "private": 0})
            pm["seats"].append(seat)
            pm["public" if is_public else "private"] += 1
        counts = {}
        for s in qseats:
            counts[s["app"]] = counts.get(s["app"], 0) + 1
        top_apps = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        pub = sum(1 for s in qseats if s["is_public"])
        per_q.append({
            "idx": i, "slug": q["slug"], "text": q["text"], "genrank_url": q.get("genrank_url"),
            "seats": qseats, "answers": len(qseats), "public": pub, "private": len(qseats) - pub,
            "top_apps": [{"name": n, "n": c} for n, c in top_apps],
            "unanimous": bool(top_apps and top_apps[0][1] == len(qseats)),
        })
    total = len(seats)
    public_total = sum(1 for s in seats if s["is_public"])
    per_model_rows = [per_model[n] for n in model_order if n in per_model]
    for n, pm in per_model.items():
        if n not in model_order:
            per_model_rows.append(pm)
    # ---- 질문 1 · 추적 10곳: 언급 횟수 vs 답변 안 평균 순번(cells_4w mean_rank) ----
    tracked = sorted(v["brands"], key=lambda b: cross["tracked_rank"][b["slug"]])
    with_mr = [b for b in tracked if b.get("q1_mean_rank") is not None]
    ment_vals = [(b.get("q1") or {}).get("mentions") for b in tracked]

    def _comp_rank(m):
        return 1 + sum(1 for x in ment_vals if x is not None and m is not None and x > m)

    pos_rows = []
    for b in tracked:
        mr = b.get("q1_mean_rank")
        q1r = b.get("q1") or {}
        ment = q1r.get("mentions")
        mrank = _comp_rank(ment)
        mtied = sum(1 for x in ment_vals if x is not None and x == ment) > 1
        pos_rank = None
        tied = False
        if mr is not None:
            pos_rank = 1 + sum(1 for x in with_mr if x["q1_mean_rank"] < mr - 1e-9)
            tied = sum(1 for x in with_mr if abs(x["q1_mean_rank"] - mr) < 1e-9) > 1
        pos_rows.append({
            "slug": b["slug"], "name": b["name"], "kind": b["kind"],
            "mentions": ment, "trials": q1r.get("trials"),
            "mention_rank": cross["tracked_rank"][b["slug"]],
            "mention_comp_rank": mrank, "mention_tied": mtied,
            "mention_label": q1r.get("mention_label"),
            "mean_rank": mr, "pos_rank": pos_rank, "pos_tied": tied,
            "pos_delta": (mrank - pos_rank) if pos_rank is not None else None,
            "genrank_url": b.get("genrank_url"),
        })
    with_mr_rows = [r for r in pos_rows if r["mean_rank"] is not None]
    pos_sorted = sorted(with_mr_rows, key=lambda r: (r["mean_rank"], r["mention_comp_rank"]))
    # 같은 언급 횟수로 공동 선두인 앱들의 평균 순번 차이
    top_ment = max((r["mentions"] or 0 for r in pos_rows), default=0)
    top_group = sorted([r for r in pos_rows if top_ment > 0 and (r["mentions"] or 0) == top_ment
                        and r["mean_rank"] is not None], key=lambda r: r["mean_rank"])
    top_gap = None
    if len(top_group) >= 2:
        top_gap = round(top_group[-1]["mean_rank"] - top_group[0]["mean_rank"], 2)
    # 가장 많이 언급된 민간 앱의 AI별 평균 순번 (질문 1 · 4주 창)
    paid_rows = [b for b in tracked if b["kind"] == "private" and (b.get("q1") or {}).get("mentions") is not None]
    paid_rows.sort(key=lambda b: (-((b.get("q1") or {}).get("mentions") or 0), cross["tracked_rank"][b["slug"]]))
    top_paid = None
    if paid_rows:
        pb = paid_rows[0]
        pms = [{"name": m.get("name"), "mean_rank": m.get("mean_rank"), "mentions": m.get("mentions")}
               for m in (pb.get("per_model") or []) if (m.get("mentions") or 0) and m.get("mean_rank") is not None]
        pms.sort(key=lambda m: (m["mean_rank"], m["name"] or ""))
        top_paid = {"slug": pb["slug"], "name": pb["name"], "per_model": pms,
                    "genrank_url": pb.get("genrank_url")}
    best_q = max(per_q, key=lambda p: (p["public"], -p["idx"])) if per_q else None
    worst_q = min(per_q, key=lambda p: (p["public"], p["idx"])) if per_q else None
    return {
        "total": total, "public": public_total, "private": total - public_total,
        "per_q": per_q, "per_model": per_model_rows, "pos_rows": pos_rows,
        "pos_sorted": pos_sorted, "top_group": top_group, "top_gap": top_gap,
        "top_paid": top_paid, "best_q": best_q, "worst_q": worst_q,
    }


def compute_receipt_facts(v, cross=None, slots=None):
    """영수증 각주 ②·검수번호 파생 사실 — GenRank API 응답 원문 텍스트('무료' 언급)와
    엔티티 순번 1번을 같은 답변에서 교차한다. 외부 데이터 0."""
    cross = cross or compute_cross_insights(v)
    brand_by_name = {}
    for b in v["brands"]:
        brand_by_name[b["name"]] = b
        for al in b.get("aliases") or []:
            brand_by_name[al] = b
    per_q = []
    first_by_app = {}
    first_by_slug = {}
    total = public_first = private_first = private_first_free = free_total = 0
    for i, q in enumerate(v["questions"], start=1):
        q_ans = q_priv = q_priv_free = q_pub = q_free = 0
        for r in q.get("responses") or []:
            if r.get("status") != "ok":
                continue
            fe = r.get("first_entity") or {}
            nm = fe.get("name") or ""
            if not nm:
                continue
            b = brand_by_name.get(nm)
            is_public = bool(nm in PUBLIC_SLOT_NAMES or (b and b.get("kind") == "public"))
            is_free = bool(r.get("free"))
            q_ans += 1
            first_by_app[nm] = first_by_app.get(nm, 0) + 1
            if b:
                first_by_slug[b["slug"]] = first_by_slug.get(b["slug"], 0) + 1
            if is_free:
                q_free += 1
            if is_public:
                q_pub += 1
            else:
                q_priv += 1
                if is_free:
                    q_priv_free += 1
        total += q_ans
        public_first += q_pub
        private_first += q_priv
        private_first_free += q_priv_free
        free_total += q_free
        per_q.append({"idx": i, "slug": q["slug"], "answers": q_ans, "public": q_pub,
                      "private": q_priv, "private_free": q_priv_free, "free": q_free})
    return {
        "answers": total, "n_ai": len(v.get("models") or []), "n_questions": len(v["questions"]),
        "public_first": public_first, "private_first": private_first,
        "private_first_free": private_first_free, "free_mentioned": free_total,
        "first_by_app": first_by_app, "first_by_slug": first_by_slug, "per_q": per_q,
    }


def receipt_note_genrank(facts, week_label, slug, kind="private"):
    """각주 ② 문안 — 이번 주(주차) 답변 기준 한정 문구. 앱별 n/24 만 바뀐다."""
    ans = facts["answers"]; priv = facts["private_first"]; pf = facts["private_first_free"]
    pub = facts["public_first"]; n_ai = facts["n_ai"]; nq = facts["n_questions"]
    app_n = facts["first_by_slug"].get(slug, 0)
    if kind == "public":
        return (f"GenRank.com {week_label} — AI {n_ai}곳 × 질문 {nq}개 = 답변 {ans}개 중 1번 자리에 공공 앱을 "
                f"놓은 답변은 {pub}/{ans}입니다. 이 앱이 1번 자리에 오른 답변 {app_n}/{ans}")
    return (f"GenRank.com {week_label} — AI {n_ai}곳 × 질문 {nq}개 = 답변 {ans}개 중 1번 자리에 민간 앱을 "
            f"놓은 {priv}개 모두 같은 답변에서 '무료'를 말했습니다({pf}/{priv}). "
            f"이 앱이 1번 자리에 오른 답변 {app_n}/{ans}")


URL_RE = re.compile(r"https?://\S+")
RATE_RANGE_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:\\~|~|∼|–|—|-)\s*\d+(?:\.\d+)?\s*%")
RATE_WINDOW_CHARS = 30
RATE_WINDOW_WORD = "환급액"
# 1번 자리에 오르지만 추적 10곳 밖(약관 요율·질문 1 4주 창 없음)인 앱의 선택용 slug — 값을 지어내지 않고 1번 자리 좌석만 보여 준다.
FS_UNTRACKED_SLUGS = {"세무통": "semutong", "SSEM": "ssem"}
FS_RATE_RULE = ("수수료율 명시 = 답변 원문(URL 제외)에서 '환급액' ±30자 안에 퍼센트 범위"
                "(예: 10~20%)가 있는 답변 · 엔티티 순번 1번 = responses[].entities[].rank 최소값")


def rate_disclosure(text):
    """답변 원문에서 '환급액' ±30자 안의 퍼센트 범위만 '수수료율 명시'로 센다(원문 텍스트만 사용).

    URL 은 먼저 지워 퍼센트 인코딩 오탐을 막는다. '3.3% 원천징수'·'시중가 대비 30~40%' 문구는
    '환급액' 창 밖이라 걸리지 않는다.
    """
    t = URL_RE.sub(" ", text or "")
    hits = []
    for m in RATE_RANGE_RE.finditer(t):
        win = t[max(0, m.start() - RATE_WINDOW_CHARS): m.end() + RATE_WINDOW_CHARS]
        if RATE_WINDOW_WORD in win:
            val = re.sub(r"\s+", "", m.group(0)).replace("\\~", "~")
            hits.append({"value": val, "snippet": re.sub(r"\s+", " ", win).strip()})
    return hits


def compute_first_seat_facts(v, slots=None):
    """8차 — GenRank API 응답만으로 계산하는 '1번 자리 × 환급 수수료율 언급' 교차 사실.

    · 1번 자리: 질문 4개 × AI 6곳 = 답변 24개마다 responses[].entities[].rank 최소값의 앱.
    · 수수료율 명시: 그 답변 원문에서 '환급액' ±30자 안의 퍼센트 범위(rate_disclosure).
    · 교차: 1번 자리가 민간 앱인 답변 → 수수료율 명시 0개 / 공공 앱인 답변 → 3개(이번 주).
    fees.json(약관 요율)은 쓰지 않는다.
    """
    brand_by_name = {}
    for b in v["brands"]:
        brand_by_name[b["name"]] = b
        for al in b.get("aliases") or []:
            brand_by_name[al] = b
    url_by_name = {}
    for q in v["questions"]:
        for r in q.get("rows") or []:
            if r.get("name") and r.get("genrank_url"):
                url_by_name.setdefault(r["name"], r["genrank_url"])
    for b in v["brands"]:
        if b.get("genrank_url"):
            url_by_name[b["name"]] = b["genrank_url"]

    per_q = []
    counts = {}
    seats_all = []
    rate_answers = []
    for i, q in enumerate(v["questions"], start=1):
        anchor = (q.get("genrank_url") or "") + "#model-answers"
        qseats = []
        q_rate = q_pub_rate = q_priv_rate = 0
        for r in q.get("responses") or []:
            if r.get("status") != "ok":
                continue
            fe = r.get("first_entity") or {}
            nm = fe.get("name") or ""
            if not nm:
                continue
            b = brand_by_name.get(nm)
            is_public = bool(nm in PUBLIC_SLOT_NAMES or (b and b.get("kind") == "public"))
            hits = rate_disclosure(r.get("text") or "")
            rate_value = hits[0]["value"] if hits else ""
            seat = {
                "q_idx": i, "q_slug": q["slug"], "q_text": q["text"],
                "genrank_url": q.get("genrank_url"), "anchor": anchor,
                "model_name": r.get("model_name") or r.get("model_id") or "AI",
                "app": nm, "app_slug": b["slug"] if b else None,
                "is_public": is_public, "rate": bool(hits), "rate_value": rate_value,
            }
            qseats.append(seat)
            seats_all.append(seat)
            c = counts.setdefault(nm, {"name": nm, "n": 0, "is_public": is_public,
                                       "slug": b["slug"] if b else None,
                                       "genrank_url": url_by_name.get(nm) or (b or {}).get("genrank_url") or ""})
            c["n"] += 1
            if hits:
                q_rate += 1
                if is_public:
                    q_pub_rate += 1
                else:
                    q_priv_rate += 1
                rate_answers.append({**seat, "value": rate_value, "snippet": hits[0]["snippet"]})
        pub = sum(1 for s in qseats if s["is_public"])
        per_q.append({"idx": i, "slug": q["slug"], "text": q["text"], "genrank_url": q.get("genrank_url"),
                      "anchor": anchor, "answers": len(qseats), "public": pub, "private": len(qseats) - pub,
                      "rate": q_rate, "rate_public": q_pub_rate, "rate_private": q_priv_rate, "seats": qseats})

    total = len(seats_all)
    public_first = sum(1 for s in seats_all if s["is_public"])
    private_first = total - public_first
    rate_total = len(rate_answers)
    public_first_rate = sum(1 for s in rate_answers if s["is_public"])
    private_first_rate = rate_total - public_first_rate

    def _models_for(sl):
        models = []
        for s in sl:
            hit = next((m for m in models if m["name"] == s["model_name"]), None)
            if hit is None:
                hit = {"name": s["model_name"], "qs": []}
                models.append(hit)
            hit["qs"].append(s["q_idx"])
        models.sort(key=lambda m: (-len(m["qs"]), m["name"]))
        return models

    by_slug = {}
    for b in v["brands"]:
        sl = [s for s in seats_all if s["app_slug"] == b["slug"]]
        q1r = b.get("q1") or {}
        by_slug[b["slug"]] = {
            "name": b["name"], "kind": b["kind"], "first": len(sl),
            "first_rate": sum(1 for s in sl if s["rate"]),
            "models": _models_for(sl),
            "genrank_url": b.get("genrank_url") or url_by_name.get(b["name"]) or "",
            "mentions": q1r.get("mentions"), "trials": q1r.get("trials"),
            "mean_rank": b.get("q1_mean_rank"), "tracked": True,
        }
    seat_counts = sorted(counts.values(), key=lambda c: (-c["n"], c["name"]))
    # 추적 10곳 밖이라도 이번 주 1번 자리에 오른 앱(세무통·SSEM)은 선택할 수 있게 by_slug 에 넣는다.
    # 1번 자리 좌석·수수료율 언급만 계산하고 약관 요율·질문 1 4주 창 값은 지어내지 않는다(None 유지).
    fs_extra = []
    for c in seat_counts:
        if c.get("slug") or c["n"] <= 0:
            continue
        extra_slug = FS_UNTRACKED_SLUGS.get(c["name"])
        if not extra_slug:
            extra_slug = re.sub(r"[^a-z0-9]+", "-", c["name"].lower()).strip("-") or f"seat-{len(fs_extra) + 1}"
        if extra_slug in by_slug:
            continue
        sl = [s for s in seats_all if s["app"] == c["name"]]
        by_slug[extra_slug] = {
            "name": c["name"], "kind": "private", "first": len(sl),
            "first_rate": sum(1 for s in sl if s["rate"]),
            "models": _models_for(sl),
            "genrank_url": c.get("genrank_url") or "",
            "mentions": None, "trials": None, "mean_rank": None, "tracked": False,
        }
        fs_extra.append({"slug": extra_slug, "name": c["name"], "first": len(sl),
                         "genrank_url": c.get("genrank_url") or ""})
    return {
        "answers": total, "n_ai": len(v.get("models") or []), "n_questions": len(v["questions"]),
        "public_first": public_first, "private_first": private_first,
        "rate_total": rate_total, "public_first_rate": public_first_rate,
        "private_first_rate": private_first_rate,
        "rate_values": sorted(set(a["value"] for a in rate_answers)),
        "per_q": per_q, "seats": seats_all, "rate_answers": rate_answers,
        "seat_counts": seat_counts, "by_slug": by_slug, "extra": fs_extra,
    }


def fs_receipt_number(week_label, slug):
    """8차 검수번호 HGD-53-1ST-SAM — 주차·앱 코드로 결정적 생성(금액 없음)."""
    wk = "".join(ch for ch in str(week_label or "").split("-")[-1] if ch.isdigit()) or "00"
    return f"HGD-{wk}-1ST-{receipt_code(slug)}"


def fs_stamp_for(fs, slug):
    """1번 자리 도장 — kind: seat(민간 자리 있음) · public(공공 자리 있음) · none(0석)."""
    e = fs["by_slug"].get(slug) or {}
    n = e.get("first") or 0
    if n <= 0:
        return {"kind": "none", "lines": ["1번 자리", "0석"], "text": "1번 자리 0석"}
    if e.get("kind") == "public":
        return {"kind": "public", "lines": ["1번 자리", f"{n}석"], "text": f"1번 자리 {n}석"}
    return {"kind": "seat", "lines": ["1번 자리", f"{n}석"], "text": f"1번 자리 {n}석"}


def fs_verdict_text(fs, slug):
    """선택한 앱의 1번 자리 판정 문장 — GenRank API 응답만 계산(app.js fsVerdict 와 같은 문구)."""
    e = fs["by_slug"].get(slug) or {}
    name = e.get("name") or ""
    n = e.get("first") or 0
    k = e.get("first_rate") or 0
    ans = fs["answers"]
    if n <= 0:
        bits = []
        if e.get("mentions") is not None and e.get("trials"):
            bits.append(f"4주 창 언급 {e['mentions']}/{e['trials']}회")
        if e.get("mean_rank") is not None:
            bits.append(f"답변 평균 순번 {e['mean_rank']:.1f}번째")
        tail = (" · ".join(bits) + ".") if bits else ""
        return f"{name} — 1번 자리 0/{ans}석. {tail}".strip()
    return (f"{name} — 1번 자리 {n}/{ans}석. 이 앱이 1번에 오른 답변 {n}개 중 "
            f"환급 수수료율을 말한 답변은 {k}개.")


def fs_models_text(fs, slug):
    """1번에 놓은 AI 목록 — 'Gemini 3.5 Flash-Lite (질문 1·3)'. 0석이면 없음 문구."""
    e = fs["by_slug"].get(slug) or {}
    ms = e.get("models") or []
    if not ms:
        return "1번에 놓은 AI 없음"
    return "1번에 놓은 AI · " + " · ".join(
        f'{m["name"]} (질문 {"·".join(str(q) for q in m["qs"])})' for m in ms)


def fs_app_meta_text(fs, slug):
    """질문 1 4주 창 언급 · 답변 평균 순번 한 줄."""
    e = fs["by_slug"].get(slug) or {}
    bits = []
    if e.get("mentions") is not None and e.get("trials"):
        bits.append(f"4주 창 언급 {e['mentions']}/{e['trials']}회")
    if e.get("mean_rank") is not None:
        bits.append(f"답변 평균 순번 {e['mean_rank']:.1f}번째")
    if bits:
        return " · ".join(bits)
    if e.get("tracked") is False:
        return "추적 10곳 밖 앱 · 질문 1 4주 창 값 없음"
    return "질문 1 4주 창 값 없음"


def slot_strip_html(slots):
    """히어로 보드 안 '1번 자리 의석 띠' — 24개 답변의 1번 자리를 점 24개로 센다(API만 계산)."""
    per_q = slots["per_q"]
    groups = []
    for p in per_q:
        seat_i = "".join(
            f'<i class="vb-seat {"is-pub" if s["is_public"] else "is-priv"}" '
            f'title="질문 {p["idx"]} · {esc(s["model_name"])} → {esc(s["app"])}"></i>'
            for s in p["seats"])
        groups.append(
            f'<li class="vb-seatg"><a class="vb-seatg-ql" href="{esc(p["genrank_url"])}" rel="noopener" target="_blank" '
            f'title="질문 {p["idx"]} GenRank 원문">질문 {p["idx"]}</a>'
            f'<span class="vb-seatg-row" aria-hidden="true">{seat_i}</span>'
            f'<span class="vb-seatg-n"><b>{p["public"]}</b>/{p["answers"]}</span></li>')
    bq, wq = slots["best_q"], slots["worst_q"]
    fact = ""
    if bq and wq and bq["idx"] != wq["idx"]:
        wt = wq["top_apps"][0]["name"] if wq["top_apps"] else ""
        fact = (f'질문 {bq["idx"]}은 {bq["answers"]}곳 중 {bq["public"]}곳, 질문 {wq["idx"]}는 {wq["public"]}곳만 '
                f'1번 자리에 공공 앱을 놓았습니다'
                + (f'(질문 {wq["idx"]} {wq["answers"]}곳 모두 {esc(wt)})' if wq["unanimous"] else "") + '.')
    return (f'<div class="vb-slots" id="vb-slots" aria-label="GenRank API 계산 · AI 6곳이 답변에서 1번으로 매긴 앱 24석">\n'
            f'        <div class="vb-slots-top">\n'
            f'          <p class="vb-slots-k">GenRank API 계산 · {slots["total"]}개 답변의 1번 자리</p>\n'
            f'          <p class="vb-slots-v"><strong class="is-pub">공공 {slots["public"]}석</strong><span class="vb-slots-sep" aria-hidden="true">·</span><strong class="is-priv">민간 {slots["private"]}석</strong></p>\n'
            f'        </div>\n'
            f'        <ol class="vb-seatgs">{"".join(groups)}</ol>\n'
            f'        <p class="vb-slots-fact" id="vb-slots-fact">{fact} <a href="#slot-matrix">의석표 전체 보기 →</a></p>\n'
            f'      </div>')


def slot_section_html(slots, v, cross):
    """본문 섹션 — AI 6곳 × 질문 4개 1번 자리 의석표와 언급 순위 vs 답변 안 평균 순번 표(API만 계산)."""
    per_q = slots["per_q"]
    qhead = "".join(
        f'<th scope="col"><a href="{esc(p["genrank_url"])}" rel="noopener" target="_blank" title="{esc(p["text"])}">질문 {p["idx"]}</a></th>'
        for p in per_q)
    rows = []
    for m in slots["per_model"]:
        cells = []
        for p in per_q:
            s = next((x for x in p["seats"] if x["model_name"] == m["name"]), None)
            if s is None:
                cells.append('<td class="slot-cell is-none">답변 없음</td>')
            else:
                cells.append(
                    f'<td class="slot-cell {"is-pub" if s["is_public"] else "is-priv"}">'
                    f'<a href="{esc(s["anchor"])}" rel="noopener" target="_blank" '
                    f'title="질문 {p["idx"]} · {esc(m["name"])} → {esc(s["app"])} · GenRank 원문">{esc(s["app"])}</a></td>')
        rows.append(f'<tr><th scope="row" class="slot-ai">{esc(m["name"])}</th>{"".join(cells)}'
                    f'<td class="slot-pm-total"><b>{m["public"]}</b>/{m["public"] + m["private"]}</td></tr>')
    foot = "".join(f'<td><b>{p["public"]}</b>/{p["answers"]}</td>' for p in per_q)
    br = []
    for p in per_q:
        top_txt = " · ".join(f'{esc(t["name"])} {t["n"]}' for t in p["top_apps"])
        br.append(f'<li><a href="{esc(p["genrank_url"])}" rel="noopener" target="_blank">질문 {p["idx"]}</a> '
                  f'«{esc(p["text"])}» · {top_txt} <span class="slot-br-pub">공공 {p["public"]}/{p["answers"]}</span></li>')
    prs = []
    for r in slots["pos_rows"]:
        mr = r["mean_rank"]
        if mr is None:
            prs.append(f'<tr><th scope="row">{esc(r["name"])}</th><td class="slot-num">{r["mentions"] if r["mentions"] is not None else "—"}</td>'
                       f'<td class="slot-num">{r["mention_rank"]}위</td><td class="slot-num">—</td><td class="slot-num">—</td><td>—</td></tr>')
            continue
        d = r["pos_delta"]
        if d is None or d == 0:
            arrow = '<span class="slot-flat">변동 없음</span>'
        elif d > 0:
            arrow = f'<span class="slot-up">▲{d}</span>'
        else:
            arrow = f'<span class="slot-down">▼{abs(d)}</span>'
        tie = "공동 " if r["pos_tied"] else ""
        mtie = "공동 " if r.get("mention_tied") else ""
        ment_lbl = f'{r["mentions"]}/{r["trials"]}회' if r["mentions"] is not None and r["trials"] else "—"
        prs.append(f'<tr><th scope="row">{esc(r["name"])}</th><td class="slot-num">{esc(ment_lbl)}</td>'
                   f'<td class="slot-num">{mtie}{r["mention_comp_rank"]}위</td><td class="slot-num"><b>{mr:.1f}</b>번째</td>'
                   f'<td class="slot-num">{tie}{r["pos_rank"]}위</td><td>{arrow}</td></tr>')
    hi = []
    tg = slots["top_group"]
    if len(tg) >= 2 and slots["top_gap"] is not None:
        names = " · ".join(f'{esc(x["name"])} {x["mean_rank"]:.1f}번째' for x in tg)
        hi.append(f'4주 창 언급이 {tg[0]["mentions"]}/{tg[0]["trials"]}회로 같은 {len(tg)}곳의 답변 평균 순번은 {names}로 '
                  f'{slots["top_gap"]:.1f}칸 차이입니다.')
    tp = slots.get("top_paid")
    if tp and len(tp["per_model"]) >= 2:
        lo, hi_m = tp["per_model"][0], tp["per_model"][-1]
        hi.append(f'가장 많이 언급된 민간 앱 {esc(tp["name"])}의 답변 평균 순번은 AI마다 달랐습니다: '
                  f'{esc(lo["name"])} {lo["mean_rank"]:.1f}번째에서 {esc(hi_m["name"])} {hi_m["mean_rank"]:.1f}번째까지.')
    bq, wq = slots["best_q"], slots["worst_q"]
    if bq and wq and bq["idx"] != wq["idx"]:
        hi.append(f'1번 자리에 공공 앱이 오른 답은 질문 {bq["idx"]}에서 {bq["public"]}/{bq["answers"]}, '
                  f'질문 {wq["idx"]}에서 {wq["public"]}/{wq["answers"]}입니다.')
    hi_txt = " ".join(hi)
    q1_link = next((p["genrank_url"] for p in per_q if p["idx"] == 1), (v["questions"][0].get("genrank_url") or ""))
    return f"""<section class="section slot-section" id="slot-matrix" aria-labelledby="slot-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">첨부 1 · GenRank API 근거</p>
    <h2 id="slot-title">첨부 1 · GenRank API 근거 — AI 6곳 답변 24개의 1번 자리</h2>
    <p class="sec-desc">질문 4개에 대한 AI 6곳의 이번 주 답변마다, GenRank API가 답변 원문에서 엔티티로 뽑아 순번 1을 매긴 앱을 세었습니다(<code>question-*.json</code> <code>responses[].entities[].rank</code>). 24개 답변 중 공공 앱(손택스 앱·홈택스)이 1번 자리에 오른 답은 <strong>{slots['public']}개</strong>, 민간 앱이 1번 자리에 오른 답은 <strong>{slots['private']}개</strong>입니다. 이 표에는 수수료와 공식 약관 요율이 들어가지 않습니다. 셀을 누르면 GenRank 질문 원문으로 갑니다.</p>
  </div>
  <div class="slot-strip-wrap" data-reveal>{slot_strip_html(slots)}</div>
  <div class="slot-matrix-wrap" data-reveal>
    <table class="slot-matrix">
      <caption>AI 6곳 × 질문 4개 · 각 답변에서 GenRank 엔티티 순번 1번으로 매긴 앱</caption>
      <thead><tr><th scope="col">AI 6곳 ↓ / 질문 →</th>{qhead}<th scope="col">공공 1번 자리</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
      <tfoot><tr><th scope="row">질문별 공공 1번 자리</th>{foot}<td><b>{slots['public']}</b>/{slots['total']}</td></tr></tfoot>
    </table>
    <p class="slot-legend"><span class="slot-dot is-pub" aria-hidden="true"></span>공공 앱(손택스 앱·홈택스) <span class="slot-dot is-priv" aria-hidden="true"></span>민간 앱 · 셀 값은 그 AI가 그 질문의 답변에서 1번으로 매긴 앱 이름입니다.</p>
  </div>
  <div class="slot-break" data-reveal>
    <h3 class="slot-h3">질문별 1번 자리 분포</h3>
    <ul class="slot-br-list">{''.join(br)}</ul>
  </div>
  <div class="slot-pos" data-reveal>
    <h3 class="slot-h3">언급 횟수는 같은데, AI가 놓은 순번은 다릅니다</h3>
    <p class="slot-pos-lead">{esc(hi_txt)}</p>
    <div class="slot-pos-scroll" tabindex="0" role="region" aria-label="언급 순위와 답변 안 평균 순번 비교 표 · 좌우로 스크롤할 수 있습니다">
      <table class="slot-pos-table">
        <thead><tr><th scope="col">추적 앱 10곳 (질문 1)</th><th scope="col">4주 창 언급</th><th scope="col">언급 순위 (동률 포함)</th><th scope="col">답변 평균 순번</th><th scope="col">순번 순위</th><th scope="col">언급→순번</th></tr></thead>
        <tbody>{''.join(prs)}</tbody>
      </table>
    </div>
    <p class="slot-note">언급은 질문 1 최근 4주 창 <code>cells_4w</code> 합계(24회 시도), 답변 평균 순번은 AI별 <code>mean_rank</code>를 언급 횟수로 가중 평균한 값입니다. 순번 순위가 언급 순위보다 앞이면 ▲, 뒤면 ▼입니다. 원문: <a href="{esc(q1_link)}" rel="noopener" target="_blank">질문 1 GenRank 원문 ↗</a></p>
  </div>
</section>"""


def best_name(cross):
    return cross["best_names"][0] if cross["best_names"] else "손택스 앱"


def rate_plain(x):
    return f"{round(float(x) * 100) / 100:g}"


def fee_range_text(lo, hi):
    return fmt_won(lo) if lo == hi else f"{fmt_won(lo)}~{fmt_won(hi)}"


def build_ics(v) -> str:
    """다음 5월 종합소득세 환급·신고 시즌 리마인더 캘린더 파일."""
    y = int(str(v["week"])[:4])
    m = int(str(v["week"])[5:7])
    target_year = y + 1 if m > 5 else y
    dtstart = f"{target_year}0501"
    dtend = f"{target_year}0502"
    stamp = str(v.get("generated_at") or "2026-12-28T00:00:00+09:00")
    digits = "".join(ch for ch in stamp[:19] if ch.isdigit())
    dtstamp = (digits + "0000")[:15] + "Z" if len(digits) >= 14 else "20261228T000000Z"
    uid = f"refund-season-{target_year}@junseongparkk.github.io"
    return "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//환급 그대로//Refund Season Reminder//KO",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{dtstamp}",
        f"DTSTART;VALUE=DATE:{dtstart}", f"DTEND;VALUE=DATE:{dtend}",
        f"SUMMARY:{target_year}년 5월 종합소득세 환급·신고 시즌 — 홈택스·손택스에서 확인",
        "DESCRIPTION:5월은 종합소득세 확정신고·납부의 달입니다. 국세청 홈택스·손택스에서 환급금과 신고 내역을 확인하세요. 안내용 일정이며 세무 조언이 아닙니다. 환급 그대로 https://junseongparkk.github.io/hwangup-geudaero/",
        "LOCATION:https://www.hometax.go.kr/",
        "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:5월 종합소득세 환급·신고 시즌 시작", "TRIGGER:-P1D", "END:VALARM",
        "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:5월 종합소득세 환급·신고 시즌 (일주일 전)", "TRIGGER:-P7D", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR", ""
    ])


# --------------------------------------------------------------------------- 홈
def snapshot_payload(v) -> dict:
    """앱이 비동기로 읽는 런타임 스냅샷 — 같은 스냅샷 JSON에서 빌드 시점에 만든다."""
    tr = _tracked_rank(v)
    cross = compute_cross_insights(v)
    slots = compute_slot_insights(v, cross)
    apps = {}
    for b in v["brands"]:
        fee = b.get("fee") or {}
        q1r = b.get("q1") or {}
        apps[b["slug"]] = {
            "name": b["name"], "kind": b["kind"], "operator": b.get("operator"),
            "tracked_rank": tr[b["slug"]],
            "rank": q1r.get("rank"), "mentions": q1r.get("mentions"), "trials": q1r.get("trials"),
            "mention_label": q1r.get("mention_label"), "leader": q1r.get("leader"),
            "mean_rank": b.get("q1_mean_rank"),
            "cat_rank": (b.get("category_rank") or {}).get("rank"),
            "fee_status": fee_status_of(fee), "calculation_mode": fee.get("calculation_mode"),
            "rate": fee.get("fee_rate_percent"), "rate_min": fee.get("fee_rate_min_percent"),
            "rate_max": fee.get("fee_rate_max_percent"), "vat_separate": fee.get("vat_separate"),
            "fixed_fee_threshold_krw": fee.get("fixed_fee_threshold_krw"),
            "checked_at": fee.get("checked_at"),
        }
    return {
        "week": v["week"], "week_label": v["week_label"], "week_range": v.get("week_range", ""),
        "generated_at": v.get("generated_at"), "methodology_version": v.get("methodology_version"),
        "source": v["source"],
        "counts": {"apps": len(apps), "questions": len(v["questions"]),
                   "answers": sum(q["derived"].get("total", 0) for q in v["questions"])},
        "slot": {"total": slots["total"], "public": slots["public"], "private": slots["private"],
                 "per_q": [{"idx": p["idx"], "slug": p["slug"], "public": p["public"],
                            "answers": p["answers"],
                            "top_apps": p["top_apps"]} for p in slots["per_q"]]},
        "defaultApp": "sontax-app", "apps": apps,
    }


# --------------------------------------------------------------------------- 홈
def home_body(v) -> tuple[str, str]:
    q1_slug = v["primary_question_slug"]
    q1 = next((q for q in v["questions"] if q["slug"] == q1_slug), v["questions"][0])
    top = q1["rows"][0] if q1["rows"] else None
    dv = q1["derived"]
    n_pub, n_priv = v["counts"]["public"], v["counts"]["private"]
    n_ai = len(v["models"])
    seed = v["source"] == "seed"
    rows = q1["rows"]

    pub_best = [r for r in rows if r.get("kind") == "public" and r.get("score") is not None]
    priv_best = [r for r in rows if r.get("kind") == "private" and r.get("score") is not None]
    pub_top = max(pub_best, key=lambda r: r["score"]) if pub_best else None
    priv_top = max(priv_best, key=lambda r: r["score"]) if priv_best else None
    score_scope = "질문 점수"
    if not (pub_top and priv_top and pub_top.get("score") is not None and priv_top.get("score") is not None):
        # 라이브 수집 주에는 질문별 공개 점수가 없다 — API /categories/{key}/rankings 의 카테고리 점수로 대신한다.
        cpub = [r for r in v["category_ranking"] if r.get("kind") == "public" and r.get("score") is not None]
        cpriv = [r for r in v["category_ranking"] if r.get("kind") == "private" and r.get("score") is not None]
        if cpub and cpriv:
            pub_top = max(cpub, key=lambda r: r["score"])
            priv_top = max(cpriv, key=lambda r: r["score"])
            score_scope = "카테고리 점수"

    # ---- 히어로 ----
    st = v.get("streak") or {}
    is_cat_scope = (score_scope != "질문 점수")

    # 질문 1의 최근 4주 언급 집계(cells_4w) — 카테고리 점수와 따로 설명한다.
    top_mention = max((r.get("mentions") or 0 for r in rows), default=0)
    tied_rows = [r for r in rows if (r.get("mentions") or 0) == top_mention and top_mention > 0]
    tie_trials = tied_rows[0].get("trials") if tied_rows else 0
    tie_names = "·".join(r["name"] for r in tied_rows[:4])
    tie_word = "공동 선두" if len(tied_rows) > 1 else "선두"
    tie_sentence = ""
    if tied_rows:
        tie_sentence = f"질문 1 최근 4주 언급 집계: {tie_names} 각 {top_mention}/{tie_trials}회 {tie_word}"
        if len(tied_rows) > 1:
            tie_sentence += (f" — 동률 {len(tied_rows)}곳은 나열 순서만 카테고리 순위 기준 정렬: "
                             + " · ".join(f"{r['name']} {r.get('sort_label', '')}".strip() for r in tied_rows[:4]))
        tie_sentence += "."

    def _q1_row(top):
        if not top:
            return None
        for r in rows:
            if (top.get("local_slug") and r.get("local_slug") == top.get("local_slug")) or r.get("name") == top.get("name"):
                return r
        return None

    pub_q1 = _q1_row(pub_top)
    priv_q1 = _q1_row(priv_top)
    pub_ment = pub_top.get("mentions") if (pub_top or {}).get("mentions") is not None else (pub_q1 or {}).get("mentions")
    pub_trials = pub_top.get("trials") if (pub_top or {}).get("trials") is not None else (pub_q1 or {}).get("trials")
    priv_ment = priv_top.get("mentions") if (priv_top or {}).get("mentions") is not None else (priv_q1 or {}).get("mentions")
    priv_trials = priv_top.get("trials") if (priv_top or {}).get("trials") is not None else (priv_q1 or {}).get("trials")
    pub_rank = (pub_top or {}).get("rank")
    priv_rank = (priv_top or {}).get("rank")
    pub_stat_label = (f"카테고리 {pub_rank}위 · 공공" if is_cat_scope and pub_rank else "공공 앱 1위")
    priv_stat_label = (f"카테고리 {priv_rank}위 · 민간" if is_cat_scope and priv_rank else "민간 앱 1위")
    hero_kicker_extra = (f"브랜드 {v['category_total'] or v['category']['brands']}곳" if is_cat_scope
                         else f"AI {n_ai}곳의 답 {dv['total']}개")
    hero_foot_extra = (f"AI {n_ai}곳 패널 가중 합" if is_cat_scope else f"{dv['total']}개 AI 답변")
    score_kicker = "카테고리 점수" if is_cat_scope else f"AI {n_ai}곳 {score_scope}"

    hero_stage = ""
    pub_brand = next((b for b in v["brands"] if pub_top and b["slug"] == pub_top.get("local_slug")), None)
    pub_fee = pub_brand.get("fee") if pub_brand else None
    pub_fee_basis_short = public_basis_short(pub_fee)
    priv_brand = next((b for b in v["brands"] if priv_top and b["slug"] == priv_top.get("local_slug")), None)
    priv_fee = priv_brand.get("fee") if priv_brand else None
    priv_fee_status = fee_status_of(priv_fee)
    priv_fee_txt = fee_inline_label(priv_fee)
    priv_fee_cls = ("is-free" if priv_fee_status == "public_free"
                    else ("is-range" if priv_fee_status in CALCULABLE_STATUSES else "is-pending"))
    priv_foot_cls = ("mp-free" if priv_fee_status == "public_free"
                     else ("mp-range" if priv_fee_status in CALCULABLE_STATUSES else "mp-pending"))
    if pub_top and priv_top and pub_top.get("score") is not None and priv_top.get("score") is not None:
        diff = abs(float(pub_top["score"]) - float(priv_top["score"]))
        hero_scale = 100.0 if score_scope == "질문 점수" else max(float(pub_top["score"]), float(priv_top["score"])) or 1.0
        streak_item = f'<span class="foot-item">{st["weeks"]}주 연속 같은 1·2·3위</span>' if st else ""
        hero_aria = ("카테고리 상위 공공 서비스와 민간 서비스 비교" if is_cat_scope
                     else "같은 질문에서 공공 1위와 민간 1위 비교")
        hero_stage = f"""<div class="hero-stage" role="group" aria-label="{esc(hero_aria)}">
        <div class="stage-top">
          <span class="stage-kicker"><span class="stage-idx">01</span>{esc(score_scope)} · {esc(hero_kicker_extra)}</span>
          <span class="stage-gap"><span class="sg-num">+{fmt1(diff)}</span>점 격차</span>
        </div>
        <div class="stage-cards">
          <article class="stage-card stage-card-public">
            <p class="sc-label"><i class="sc-dot" aria-hidden="true"></i>{esc(pub_stat_label)}</p>
            <p class="sc-name">{esc(pub_top["name"])}</p>
            <p class="sc-score-row"><span class="sc-score hf-num" data-count="{fmt1(pub_top["score"])}" data-decimals="1">{fmt1(pub_top["score"])}</span><span class="sc-unit">점</span></p>
            {score_ruler(pub_top["score"], "pub", hero_scale)}
            <p class="sc-fee sc-fee-basis"><span>수수료</span><strong class="is-free">{esc(pub_fee_basis_short)}</strong></p>
          </article>
          <article class="stage-card stage-card-private">
            <p class="sc-label"><i class="sc-dot" aria-hidden="true"></i>{esc(priv_stat_label)}</p>
            <p class="sc-name">{esc(priv_top["name"])}</p>
            <p class="sc-score-row"><span class="sc-score" data-count="{fmt1(priv_top["score"])}" data-decimals="1">{fmt1(priv_top["score"])}</span><span class="sc-unit">점</span></p>
            {score_ruler(priv_top["score"], "priv", hero_scale)}
            <p class="sc-fee"><span>수수료</span><strong class="{priv_fee_cls}">{esc(priv_fee_txt)}</strong></p>
          </article>
        </div>
        <div class="stage-foot">
          <span class="foot-item"><span class="mp-free">공공 직접 서비스</span> vs <span class="{priv_foot_cls}">{esc(priv_fee_txt)}</span></span>
          <span class="foot-item">{esc(hero_foot_extra)}</span>
          {streak_item}
        </div>
      </div>"""

    # ---- 히어로: AI 환급 추천 검증 보드 · 3단계 경로 전환기 ----
    cross = compute_cross_insights(v)
    ri = compute_board_insights(v, cross)
    diag0 = board_calc(DIAG_DEFAULT_AMOUNT, DIAG_DEFAULT_SLUG, v, cross)
    insight_text = board_insight_text(ri, n_ai)
    moves = compute_week_moves(v, cross)
    slots = compute_slot_insights(v, cross)
    slot_section = slot_section_html(slots, v, cross)
    brand_by_slug = {b["slug"]: b for b in v["brands"]}
    qv_by_slug = {q["slug"]: q for q in v["questions"]}
    q1_url = q1["genrank_url"]
    q1_anchor = q1_url + "#model-answers"
    window_trials = q1.get("window_trials") or 24

    def _with_won(txt):
        t = str(txt)
        if t in ("계산 보류", "—"):
            return esc(t)
        return esc(t) + '<span class="vb-unit">원</span>'

    def _model_items(slug):
        b = brand_by_slug.get(slug) or {}
        pm = sorted(b.get("per_model") or [], key=lambda x: (-(x.get("mentions") or 0), x["name"]))
        if not pm:
            return ('<li class="vb-model vb-model-none">질문 1 4주 창 셀에 이 앱의 AI별 값이 없습니다 — '
                    f'<a href="{esc(q1_anchor)}" rel="noopener" target="_blank">GenRank 질문 원문에서 보기 ↗</a></li>')
        items = []
        for m in pm:
            items.append(
                f'<li class="vb-model"><a href="{esc(q1_anchor)}" rel="noopener" target="_blank" '
                f'title="GenRank 질문 1 원문 — AI별 답변에서 {esc(m["name"])} 확인">'
                f'<span class="vbm-name">{esc(m["name"])}</span>'
                f'<span class="vbm-val">{m.get("mentions")}/{m.get("trials")}</span></a></li>')
        return "".join(items)

    def _miss_models(qv):
        miss = {}
        for r in qv.get("responses") or []:
            if r.get("status") != "ok" or not r.get("text"):
                continue
            if not any(nm in r["text"] for nm in PUBLIC_FREE_NAMES):
                key = r.get("model_name") or "AI"
                miss[key] = miss.get(key, 0) + 1
        return list(miss.items())

    vb_pills = []
    for b in sorted(v["brands"], key=lambda x: cross["tracked_rank"][x["slug"]]):
        on = b["slug"] == diag0["slug"]
        vb_pills.append(
            f'<button type="button" class="vb-pill{" is-on" if on else ""}" data-app="{esc(b["slug"])}" '
            f'aria-pressed="{"true" if on else "false"}">{esc(b["name"])}</button>')
    vb_conv = "".join(
        f'<li class="vb-conv-item{" is-on" if c["on"] else ""}{" is-pending" if c["pending"] else ""}" data-amt="{c["amt"]}">'
        f'<span class="vb-conv-label">{esc(c["label"])}</span><strong>{esc(c["text"])}</strong></li>'
        for c in diag0["conv"])
    vb_quick = "".join(
        f'<button type="button" class="vb-q{" is-on" if amt == DIAG_DEFAULT_AMOUNT else ""}" data-amount="{amt}">{label}</button>'
        for amt, label in ((300000, "30만"), (500000, "50만"), (1000000, "100만")))

    # 1단계 — 질문 4개 × AI 6곳 추천 편향 교차 대조 카드
    vb_qcards = []
    for i, p in enumerate(cross["per_q"]):
        qv = qv_by_slug.get(p["slug"]) or {}
        miss = _miss_models(qv)
        if p["no_free_answers"] == 0:
            who = f"AI {n_ai}곳 모두 손택스 또는 홈택스를 언급"
        else:
            who = " · ".join(nm for nm, _ in miss) + " 답변"
        top_txt = "·".join(p["top1_names"])
        vb_qcards.append(
            f'<li class="vb-qcard" data-reveal style="--reveal-delay:{i * 40}ms">'
            f'<p class="vb-qk">질문 {p["idx"]}</p>'
            f'<p class="vb-qt">«{esc(p["text"])}»</p>'
            f'<p class="vb-qs">공공 경로 미언급 <strong>{p["no_free_answers"]}/{p["answers"]}답</strong> <span class="vb-qwho">{esc(who)}</span></p>'
            f'<p class="vb-qs">언급 1위 <strong>{esc(top_txt)}</strong> {p["top1_mentions"]}/{window_trials}회</p>'
            f'<a class="vb-qlink" href="{esc(qv.get("genrank_url") or q1_url)}" rel="noopener" target="_blank">GenRank 질문 {p["idx"]} 원문 ↗</a>'
            f'</li>')

    # 3단계 — 이전 주 대비 순위·점수 변동 (history.json · rankings.json previous_rank)
    def _delta_html(d):
        if d is None:
            return '<span class="vb-delta vb-flat">—</span>'
        if d > 0:
            return f'<span class="vb-delta vb-up">▲{d}</span>'
        if d < 0:
            return f'<span class="vb-delta vb-down">▼{abs(d)}</span>'
        return '<span class="vb-delta vb-flat">변동 없음</span>'

    vb_move_rows = []
    for m in moves["rows"]:
        if m["score"] is None:
            score_txt = "—"
        elif m["prev_score"] is not None and m["score_delta"] is not None:
            sign = "+" if m["score_delta"] > 0 else ("−" if m["score_delta"] < 0 else "±")
            score_txt = f'{fmt1(m["prev_score"])} → {fmt1(m["score"])} ({sign}{abs(m["score_delta"]):.1f})'
        else:
            score_txt = fmt1(m["score"])
        mention_txt = (f'{m["mentions"]}/{m["trials"]}회' if m.get("mentions") is not None else "—")
        link = (f'<a href="{esc(m["genrank_url"])}" rel="noopener" target="_blank">원문 ↗</a>'
                if m.get("genrank_url") else "—")
        vb_move_rows.append(
            f'<tr><th scope="row">{esc(m["name"])}</th>'
            f'<td>{m["prev_rank"] if m["prev_rank"] is not None else "—"}위</td>'
            f'<td>{m["rank"] if m["rank"] is not None else "—"}위</td>'
            f'<td>{_delta_html(m["rank_delta"])}</td>'
            f'<td class="vb-num">{esc(score_txt)}</td>'
            f'<td class="vb-num">{esc(mention_txt)}</td>'
            f'<td>{link}</td></tr>')
    vb_movers_txt = " · ".join(
        f'{esc(m["name"])} {m["prev_rank"]}→{m["rank"]} ({"▲" if m["delta"] > 0 else "▼"}{abs(m["delta"])})'
        for m in moves["movers"][:5])
    moved_n = len(moves["moved"])

    def _entity_url(slug):
        b = brand_by_slug.get(slug) or {}
        return b.get("genrank_url") or q1_url

    _clean_q = [p["idx"] for p in cross["per_q"] if p["no_free_answers"] == 0]
    _dirty_q = [p for p in cross["per_q"] if p["no_free_answers"] > 0]
    _dirty_bits = []
    for p in _dirty_q:
        _names = " · ".join(nm for nm, _ in _miss_models(qv_by_slug.get(p["slug"]) or {}))
        _dirty_bits.append(f'질문 {p["idx"]} {p["no_free_answers"]}/{p["answers"]}답({_names})')
    vb_bias_line = ((f'질문 {", ".join(map(str, _clean_q))}은 공공 경로 미언급 0/6답' if _clean_q else "")
                    + (" · " if _clean_q and _dirty_bits else "")
                    + " · ".join(_dirty_bits) + ".") if (cross["per_q"]) else ""

    vb_models0 = _model_items(diag0["slug"])
    keep_url0 = _entity_url(diag0["slug"])
    keep_name0 = diag0["name"]

    data_status_html = f"""<div class="data-status" id="data-status" data-snapshot-url="data/snapshot.json" data-week="{esc(v['week'])}" data-week-label="{esc(v['week_label'])}" data-generated="{esc(v.get('generated_at') or '')}" data-state="initial" role="status" aria-live="polite">
      <p class="ds-line" id="ds-line"><span class="ds-dot" aria-hidden="true"></span>내장 스냅샷({esc(v['week'])} 주)으로 동작합니다 · data/snapshot.json 연결 상태 확인 중…</p>
      <div class="ds-state ds-loading" id="ds-loading" hidden>
        <div class="ds-skel" aria-hidden="true"><span></span><span></span><span></span></div>
        <p class="ds-line">최신 스냅샷(data/snapshot.json)을 불러오는 중…</p>
      </div>
      <div class="ds-state ds-slow" id="ds-slow" hidden>
        <p class="ds-line">스냅샷 응답이 2.5초 넘게 느립니다 — 지금은 내장 스냅샷({esc(v['week'])} 주)으로 계산하고, 응답이 오면 자동으로 바꿉니다.</p>
        <button type="button" class="btn-mini ds-retry" data-retry="slow">다시 시도</button>
      </div>
      <div class="ds-banner ds-err" id="ds-error" role="alert" hidden>
        <span>스냅샷을 불러오지 못했습니다 — 내장 스냅샷({esc(v['week'])} 주)으로 계속 동작합니다.</span>
        <button type="button" class="btn-mini ds-retry" data-retry="error">다시 시도</button>
      </div>
      <div class="ds-banner ds-warn" id="ds-empty" role="status" hidden>
        <span>스냅샷에 앱 데이터가 없습니다 — 내장 스냅샷({esc(v['week'])} 주)으로 표시합니다.</span>
        <button type="button" class="btn-mini ds-retry" data-retry="empty">다시 시도</button>
      </div>
      <div class="ds-banner ds-warn" id="ds-cached" role="status" hidden>
        <span id="ds-cached-text">오프라인 — 저장된 캐시 스냅샷({esc(v['week'])} 주)으로 계속 동작합니다. 화면의 계산은 내장 스냅샷과 같은 값입니다.</span>
        <button type="button" class="btn-mini ds-retry" data-retry="cached">다시 시도</button>
      </div>
      <p class="ds-line ds-recovered" id="ds-recovered" hidden><span class="ds-dot ds-ok" aria-hidden="true"></span>스냅샷이 다시 연결되었습니다 — 최신 스냅샷으로 계산합니다.</p>
      <noscript><p class="ds-noscript">JavaScript가 꺼져 있어도 이 페이지의 기준 금액·순위·영수증 첫 값은 서버에서 미리 계산된 그대로 보입니다. 실시간 스냅샷 동기화, 조건별 재계산, 조건 저장·공유는 스크립트를 켜면 동작합니다.</p></noscript>
    </div>"""

    _wk = v["week"]
    _rr = v.get("refresh_run") or {}
    _ls = _rr.get("last_scheduled") or {}
    _lr = _rr.get("last_run") or {}
    refresh_line = ""
    if _ls:
        _fetch_note = (
            " — 이 실행은 <code>GENRANK_API_KEY</code> 시크릿이 설정되지 않아 수집 단계를 건너뛰고 "
            "체크인 스냅샷으로 다시 빌드·Pages 배포했습니다. 시크릿이 설정되면 같은 예약 실행이 "
            "<code>scripts/fetch_genrank.py</code> 로 새 측정 주를 수집합니다."
            if _ls.get("fetch_step") == "skipped_no_secret" else " — 새 측정 주를 수집해 다시 빌드·Pages 배포했습니다.")
        refresh_line = (
            f'<p class="vb-refresh" id="vb-refresh"><span class="vb-refresh-k">주간 자동 갱신</span> '
            f'<a href="{esc(_rr.get("workflow_url") or "")}" rel="noopener" target="_blank"><code>.github/workflows/weekly.yml</code></a> · '
            f'예약 cron <code>{esc(_rr.get("schedule_cron") or "")}</code> — {esc(_rr.get("schedule_label") or "")} · '
            f'최근 예약 실행 <a href="{esc(_ls.get("url") or "")}" rel="noopener" target="_blank">#{_ls.get("id")} '
            f'({esc(_ls.get("created_kst") or "")}, {esc(_ls.get("conclusion") or "")})</a>{_fetch_note}'
            + (f' · 최근 실행 <a href="{esc(_lr.get("url") or "")}" rel="noopener" target="_blank">#{_lr.get("id")} '
               f'({esc(_lr.get("event") or "")}, {esc(_lr.get("created_kst") or "")}, {esc(_lr.get("conclusion") or "")})</a>'
               if _lr else "")
            + '</p>')

    vb_states = f"""<div class="vb-states" id="vb-states" aria-label="빈 결과·느린 응답·오류·오프라인 안내 상태">
        <p class="vb-states-title">연결 상태 안내 — 스냅샷이 느리거나(2.5초 초과)·실패하거나·비어 있거나·오프라인이면 이 보드 안에 아래 안내 띠와 <code>다시 시도</code> 버튼이 뜨고, 계산은 내장 스냅샷({esc(_wk)} 주)으로 계속됩니다. 상태는 <code>#data-status[data-state]</code> 값으로 바뀝니다(initial → loading → ok · slow · error · empty · cached → recovered).</p>
        <ul class="vb-states-list">
          <li><span class="vb-state-k">지연</span> 스냅샷 응답이 2.5초 넘게 느립니다 — 지금은 내장 스냅샷({esc(_wk)} 주)으로 계산하고, 응답이 오면 자동으로 바꿉니다. <span class="vb-state-btn">다시 시도</span></li>
          <li><span class="vb-state-k">오류</span> 스냅샷을 불러오지 못했습니다 — 내장 스냅샷({esc(_wk)} 주)으로 계속 동작합니다. <span class="vb-state-btn">다시 시도</span></li>
          <li><span class="vb-state-k">빈 결과</span> 스냅샷에 앱 데이터가 없습니다 — 내장 스냅샷({esc(_wk)} 주)으로 표시합니다. <span class="vb-state-btn">다시 시도</span></li>
          <li><span class="vb-state-k">오프라인</span> 오프라인 — 저장된 캐시 스냅샷({esc(_wk)} 주)으로 계속 동작합니다. 화면의 계산은 내장 스냅샷과 같은 값입니다. <span class="vb-state-btn">다시 시도</span></li>
          <li><span class="vb-state-k">복구</span> 스냅샷이 다시 연결되었습니다 — 최신 스냅샷으로 계산합니다.</li>
        </ul>
      </div>"""

    facts = compute_receipt_facts(v, cross, slots)
    note2_0 = receipt_note_genrank(facts, v["week_label"], diag0["slug"], diag0["kind"])
    stamp = STAMP_TEXT.get(diag0["stamp_kind"], STAMP_TEXT["switch"])
    fee_disp0 = diag0.get("fee_display", diag0["loss_text"])
    app_first0 = facts["first_by_slug"].get(diag0["slug"], 0)
    priv_note0 = (f'AI {facts["n_ai"]}곳 × 질문 {facts["n_questions"]}개 = 답변 {facts["answers"]}개 중 '
                  f'1번 자리에 민간 앱을 놓은 {facts["private_first"]}개 모두 같은 답변에서 \'무료\'를 말했습니다'
                  f'({facts["private_first_free"]}/{facts["private_first"]}).')

    board = f"""<article class="receipt" id="verify-board" aria-labelledby="board-title" data-default-app="{esc(diag0['slug'])}" data-default-amount="{DIAG_DEFAULT_AMOUNT}">
      <div class="rcpt-slip">
        <div class="rcpt-perf rcpt-perf-top" aria-hidden="true"><i></i><i></i></div>
        <header class="rcpt-head">
          <div class="rcpt-head-top">
            <p class="rcpt-meta-line">검수 기준 {esc(v["week_label"])} ({esc(v.get("week_range", ""))}) · 출처: GenRank.com</p>
          </div>
          <h2 class="rcpt-title" id="board-title">환급금 사전 검수 영수증</h2>
          <p class="rcpt-no" id="vb-no">{esc(diag0['no_line'])}</p>
        </header>
        <div class="rcpt-input">
          <div class="rcpt-field rcpt-field-amount">
            <label class="rcpt-label" for="vb-amount">예상 환급액</label>
            <div class="rcpt-amount-line">
              <div class="rcpt-amount-box">
                <input id="vb-amount" type="text" inputmode="numeric" autocomplete="off" spellcheck="false" value="{fmt_won(DIAG_DEFAULT_AMOUNT)}" aria-label="예상 환급액">
                <span class="rcpt-won">원</span>
              </div>
              <div class="vb-quick rcpt-quick" role="group" aria-label="환급액 빠른 선택">{vb_quick}</div>
            </div>
          </div>
          <div class="rcpt-field rcpt-field-app">
            <span class="rcpt-label" id="vb-app-label">쓰려던 앱</span>
            <button type="button" class="rcpt-app-btn" id="rcpt-app-toggle" aria-expanded="false" aria-controls="vb-pills"><span id="rcpt-app-name">{esc(keep_name0)}</span><span class="rcpt-caret" aria-hidden="true">▾</span></button>
            <div class="vb-pills rcpt-pills" id="vb-pills" role="group" aria-labelledby="vb-app-label" hidden>{"".join(vb_pills)}</div>
          </div>
        </div>
        <div class="rcpt-ledger" aria-live="polite">
          <div class="rcpt-row">
            <span class="rcpt-row-k">예상 환급액</span>
            <span class="rcpt-row-v" id="vb-keep-amount">{_with_won(fmt_won(DIAG_DEFAULT_AMOUNT))}</span>
          </div>
          <div class="rcpt-row">
            <span class="rcpt-row-k"><span id="rcpt-fee-label">유료 앱 수수료</span> <span class="rcpt-rate" id="vb-keep-rate">{esc(diag0['rate_short'])}</span></span>
            <span class="rcpt-row-v rcpt-fee-val" id="vb-keep-fee">{_with_won(fee_disp0)}</span>
          </div>
          <div class="rcpt-row rcpt-sub">
            <span class="rcpt-row-k" id="rcpt-net-label">유료 앱 예상 입금</span>
            <span class="rcpt-row-v" id="vb-keep-net">{_with_won(diag0['net_text'])}</span>
          </div>
          <div class="rcpt-row">
            <span class="rcpt-row-k">홈택스 직접 신고 수수료</span>
            <span class="rcpt-row-v" id="vb-switch-fee">0원</span>
          </div>
          <div class="rcpt-row rcpt-sub">
            <span class="rcpt-row-k">홈택스 예상 입금</span>
            <span class="rcpt-row-v" id="vb-switch-net">{_with_won(fmt_won(DIAG_DEFAULT_AMOUNT))}</span>
          </div>
          <div class="rcpt-big">
            <span class="rcpt-big-k">그대로 내면 잃는 금액</span>
            <strong class="rcpt-big-v{" is-zero" if diag0['status'] == "free" else ""}{" is-pending" if diag0['status'] == "pending" else ""}" id="vb-keep-gap">{_with_won(diag0['gap_text'])}</strong>
          </div>
        </div>
        <div class="rcpt-verdict-wrap">
          <div class="rcpt-stamp" id="rcpt-stamp" data-kind="{esc(diag0['stamp_kind'])}" aria-hidden="true"><span class="rcpt-stamp-in"><span class="rcpt-stamp-l1" id="rcpt-stamp-l1">{esc(stamp['lines'][0])}</span><span class="rcpt-stamp-l2" id="rcpt-stamp-l2">{esc(stamp['lines'][1])}</span></span></div>
          <div class="rcpt-verdict-col">
            <p class="rcpt-verdict" aria-live="polite"><strong id="vb-verdict">{esc(diag0['verdict'])}</strong></p>
            <p class="rcpt-advice-row"><span class="vb-advice" id="vb-advice">{esc(diag0['advice'])}</span></p>
          </div>
        </div>
        <a class="rcpt-cta" id="rcpt-cta" href="{CLEAR_GOV_URL}" rel="noopener" target="_blank">홈택스로 무료 신고 →</a>
        <div class="rcpt-notes">
          <p class="rcpt-note"><span class="rcpt-note-no">①</span> <span id="vb-keep-fee-sub">{esc(diag0['loss_sub'])}</span> · <a href="fees.html">수수료 근거표 ↗</a></p>
          <p class="rcpt-note" id="rcpt-note-genrank"><span class="rcpt-note-no">②</span> <span id="rcpt-note-genrank-text">{esc(note2_0)}</span> · <a id="rcpt-note-genrank-link" href="{esc(q1_anchor)}" rel="noopener" target="_blank">원문 6답 ↗</a> · <a class="vb-inline-src rcpt-app-src" id="vb-keep-genrank" href="{esc(keep_url0)}" rel="noopener" target="_blank">{esc(keep_name0)} GenRank 원문 ↗</a></p>
          <p class="rcpt-note" id="rcpt-note-calc"><span class="rcpt-note-no">③</span> <span id="rcpt-note-calc-text">{esc(diag0['calc_note'])}</span></p>
        </div>
        <div class="rcpt-perf rcpt-perf-bottom" aria-hidden="true"><i></i><i></i></div>
      </div>
      <div class="rcpt-hold" aria-label="이 영수증 보관">
        <button type="button" class="btn-mini rcpt-hold-btn" id="vb-save">이 영수증 보관</button>
        <button type="button" class="btn-mini rcpt-hold-btn js-share-link" id="share-link">링크 복사</button>
        <a class="btn-mini rcpt-hold-btn btn-ics" id="ics-download" href="refund-season-reminder.ics" download>5월 알림(.ics)</a>
        <button type="button" class="btn-mini rcpt-hold-btn" id="vb-print">인쇄·PDF</button>
      </div>
      <details class="rcpt-hold-more" id="vb-revisit" aria-label="관심 앱 고정 · 최근 영수증 · 공유">
        <summary>관심 앱 고정 · 최근 영수증 · 공유</summary>
        <div class="rcpt-hold-more-in">
          <div class="rcpt-hold-actions">
            <button type="button" class="btn-mini" id="vb-share">공유</button>
            <span class="share-status" id="share-status" aria-live="polite"></span>
          </div>
          <p class="vb-mention-base vb-mention-inhero"><strong>주간 AI 언급 변화 비교</strong> <span id="vb-mention-note">이번 주 4주 창 언급 기준값을 저장하는 중…</span><span class="vb-mention-diff" id="vb-mention-diff" hidden></span></p>
          <div class="vb-watch" id="vb-watch" aria-label="관심 앱 고정과 지난 방문 대비 변화">
            <button type="button" class="btn-mini vb-watch-btn" id="vb-watch-toggle" aria-pressed="false">이 앱 관심 고정</button>
            <span class="vb-watch-note" id="vb-watch-note">고정하면 이 앱의 이번 주 값(언급·순위·평균 순번·요율 확인일)을 저장하고, 다음 방문 때 달라진 점을 여기에 표시합니다.</span>
            <p class="vb-watch-diff" id="vb-watch-diff" role="status" aria-live="polite" hidden></p>
          </div>
          <details class="vb-hist">
            <summary>최근 조건·결과 비교 기록 <span class="history-note">이 브라우저에만 저장됩니다 — 누르면 그 조건을 다시 불러옵니다</span></summary>
            <div class="history-head"><p class="vb-revisit-sub">저장된 조건</p><button type="button" class="btn-mini" id="history-clear">기록 전체 삭제</button></div>
            <ol class="history-list" id="calc-history" hidden></ol>
            <p class="history-empty" id="history-empty">아직 저장된 조건이 없습니다 — 금액이나 앱을 바꾸면 여기에 자동으로 저장되고, 누르면 그 조건을 다시 불러옵니다.</p>
          </details>
        </div>
      </details>
      <details class="vb-more" id="vb-more">
        <summary><span class="vb-more-k">자세히</span> 경로 A·B 상세 비교 · AI {n_ai}곳 언급 · 3년 누적 · 3단계 로드맵</summary>
        <div class="vb-more-in">
          <ol class="vb-road">
            <li><span class="vb-road-n">1단계</span>질문 4개 × AI {n_ai}곳 추천 편향 교차 대조</li>
            <li><span class="vb-road-n">2단계</span>내 조건 입력 → 유료 앱 유지 vs 공공 직접 신고 분기</li>
            <li><span class="vb-road-n">3단계</span>이전 주 대비 순위·언급 변동 추적 + 직접 신고 실행</li>
          </ol>
          <div class="vb-branches">
            <article class="vb-branch vb-keep" id="vb-keep" aria-label="경로 A 유지">
              <p class="vb-branch-kicker">경로 A · 유지</p>
              <h4 class="vb-branch-title">AI가 많이 추천한 앱 유지 — <span id="vb-keep-name-detail">{esc(keep_name0)}</span></h4>
              <p class="vb-result-meta" id="vb-keep-meta">{esc(diag0['mention_meta'])}</p>
              <dl class="vb-lines">
                <div><dt>AI 언급 → 실수령 순위</dt><dd id="vb-keep-rank">{esc(diag0['rank_text'])}</dd></div>
                <div><dt>연 1회 환급 기준</dt><dd id="vb-keep-annual">{esc(diag0['annual'])}</dd></div>
              </dl>
              <p class="vb-more-picked">선택한 앱: <span id="vb-keep-name">{esc(keep_name0)}</span></p>
              <ul class="vb-conv" id="vb-conv">{vb_conv}</ul>
              <p class="vb-models-title">질문 1 · AI {n_ai}곳이 이 앱을 언급한 답 (최근 4주 4회 시도 · 숫자를 누르면 GenRank 원문)</p>
              <ul class="vb-models" id="vb-models">{vb_models0}</ul>
            </article>
            <article class="vb-branch vb-switch is-recommended" id="vb-switch" aria-label="경로 B 전환">
              <p class="vb-branch-kicker">경로 B · 전환</p>
              <h4 class="vb-branch-title">공공 직접 신고로 전환 — 손택스 앱 · 홈택스</h4>
              <p class="vb-branch-sub">국세청이 직접 운영하는 공개 환급 조회·신고 서비스</p>
              <p class="vb-big"><span class="vb-big-k">수수료</span><strong class="vb-free">0<span class="vb-unit">원</span></strong> <a class="vb-inline-src" href="{esc(_entity_url('sontax-app'))}" rel="noopener" target="_blank">손택스 앱 GenRank 원문 ↗</a></p>
              <p class="vb-fee-sub">공공 직접 서비스 · 별도 이용료 안내 확인되지 않음</p>
              <dl class="vb-lines">
                <div><dt>유지 대비 남는 금액</dt><dd id="vb-switch-gap">{_with_won(diag0['gap_text'])}</dd></div>
                <div><dt>이동</dt><dd><a href="{CLEAR_GOV_URL}" rel="noopener" target="_blank">국세청 홈택스 열기 ↗</a> · <a href="app/sontax-app.html">손택스 앱 안내</a></dd></div>
              </dl>
              <p class="vb-src"><a href="{esc(_entity_url('hometax'))}" rel="noopener" target="_blank">홈택스 GenRank 원문 ↗</a> · <a href="{esc(q1_url)}" rel="noopener" target="_blank">질문 1 GenRank 원문 ↗</a></p>
            </article>
          </div>
          <p class="vb-insight" id="vb-insight"><span class="vb-insight-tag">스냅샷 JSON 계산</span>{esc(insight_text)}</p>
        </div>
      </details>
      {vb_states}
      {data_status_html}
      {refresh_line}
    </article>"""

    # ---- 8차: AI 1번 자리 사전 검수 영수증 — GenRank API 응답만으로 계산한 주인공 결과 ----
    fs = compute_first_seat_facts(v, slots)
    fs0 = fs["by_slug"].get(diag0["slug"]) or {}
    fs0_stamp = fs_stamp_for(fs, diag0["slug"])
    fs0_verdict = fs_verdict_text(fs, diag0["slug"])
    fs0_models = fs_models_text(fs, diag0["slug"])
    fs0_meta = fs_app_meta_text(fs, diag0["slug"])
    fs_app_url0 = fs0.get("genrank_url") or keep_url0
    fs_no0 = fs_receipt_number(v["week_label"], diag0["slug"])
    fs_note_calc0 = (f"{v['week_label']} 답변 {fs['answers']}개 기준 · 외부 요율표 미사용(답변 원문 숫자만) · "
                     "소표본 · 다음 주 갱신 시 달라질 수 있습니다.")

    def _fs_app_link(c):
        nm = f'{c["name"]} {c["n"]}'
        if c.get("genrank_url"):
            return (f'<a class="fs-inline-src" href="{esc(c["genrank_url"])}" rel="noopener" target="_blank" '
                    f'title="{esc(c["name"])} GenRank 원문">{esc(nm)}</a>')
        return esc(nm)

    fs_pub_list = " · ".join(_fs_app_link(c) for c in fs["seat_counts"] if c["is_public"])
    fs_priv_list = " · ".join(_fs_app_link(c) for c in fs["seat_counts"] if not c["is_public"])
    fs_rate_links = " · ".join(
        f'<a class="fs-inline-src" href="{esc(a["anchor"])}" rel="noopener" target="_blank" '
        f'title="질문 {a["q_idx"]} · {esc(a["model_name"])} → {esc(a["app"])} · {esc(a["value"])}">'
        f'질문 {a["q_idx"]} {esc(a["model_name"])}</a>'
        for a in fs["rate_answers"])
    fs_rate_links_short = " · ".join(
        f'<a class="fs-inline-src" href="{esc(a["anchor"])}" rel="noopener" target="_blank" '
        f'title="질문 {a["q_idx"]} · {esc(a["model_name"])} → {esc(a["app"])} · {esc(a["value"])}">'
        f'질문 {a["q_idx"]}</a>'
        for a in fs["rate_answers"])
    fs_note_genrank0 = (f"GenRank.com {v['week_label']} — 답변 {facts['answers']}개 중 1번 자리에 민간 앱을 놓은 "
                        f"{facts['private_first']}개 모두 같은 답변에서 '무료'를 말했습니다"
                        f"({facts['private_first_free']}/{facts['private_first']}) · 이 앱 1번 자리 "
                        f"{facts['first_by_slug'].get(diag0['slug'], 0)}/{facts['answers']}")
    fs_priv_by_q = " · ".join(
        f'<a class="fs-inline-src" href="{esc(p["anchor"])}" rel="noopener" target="_blank" '
        f'title="질문 {p["idx"]} — {esc(p["text"])}">질문 {p["idx"]} {p["private"]}</a>'
        for p in fs["per_q"] if p["private"])

    def _fs_seat_html(s):
        cls = "fs-seat " + ("is-pub" if s["is_public"] else "is-priv") + (" is-rate" if s["rate"] else "")
        ttl = f'질문 {s["q_idx"]} · {s["model_name"]} → {s["app"]}'
        if s["rate"]:
            ttl += f' · 수수료율 {s["rate_value"]} 언급'
        return (f'<a class="{cls}" href="{esc(s["anchor"])}" rel="noopener" target="_blank" '
                f'data-app="{esc(s["app"])}" aria-label="{esc(ttl)}" title="{esc(ttl)}"></a>')

    fs_seat_groups = "".join(
        f'<li class="fs-seatg"><a class="fs-seatg-q" href="{esc(p["genrank_url"])}" rel="noopener" target="_blank" '
        f'title="질문 {p["idx"]} GenRank 원문 — {esc(p["text"])}">질문 {p["idx"]}</a>'
        f'<span class="fs-seatrow">{"".join(_fs_seat_html(s) for s in p["seats"])}</span>'
        f'<span class="fs-seatg-n"><b>{p["public"]}</b>/{p["answers"]}</span></li>'
        for p in fs["per_q"])

    fs_pills = "".join(
        f'<button type="button" class="fs-pill{" is-on" if b["slug"] == diag0["slug"] else ""}" '
        f'data-app="{esc(b["slug"])}" aria-pressed="{"true" if b["slug"] == diag0["slug"] else "false"}">{esc(b["name"])}</button>'
        for b in sorted(v["brands"], key=lambda x: cross["tracked_rank"][x["slug"]]))
    fs_pills += "".join(
        f'<button type="button" class="fs-pill" data-app="{esc(e["slug"])}" aria-pressed="false" '
        f'title="{esc(e["name"])} · 1번 자리 {e["first"]}석">{esc(e["name"])}</button>'
        for e in fs["extra"])

    fs_slip = f"""<div class="rcpt-slip fs-slip">
        <div class="rcpt-perf rcpt-perf-top" aria-hidden="true"><i></i><i></i></div>
        <header class="rcpt-head">
          <div class="rcpt-head-top">
            <p class="rcpt-meta-line">검수 기준 {esc(v["week_label"])} ({esc(v.get("week_range", ""))}) · 출처: GenRank.com</p>
          </div>
          <h2 class="rcpt-title" id="board-title">AI 1번 자리 사전 검수 영수증</h2>
          <p class="rcpt-no" id="fs-no">검수번호 {esc(fs_no0)}</p>
        </header>
        <div class="rcpt-input">
          <div class="rcpt-field rcpt-field-app">
            <span class="rcpt-label" id="fs-app-label">쓰려던 앱</span>
            <button type="button" class="rcpt-app-btn" id="fs-app-toggle" aria-expanded="false" aria-controls="fs-pills"><span id="fs-app-name">{esc(diag0["name"])}</span><span class="rcpt-caret" aria-hidden="true">▾</span></button>
            <div class="vb-pills rcpt-pills fs-pills" id="fs-pills" role="group" aria-labelledby="fs-app-label" hidden>{fs_pills}</div>
          </div>
        </div>
        <div class="rcpt-ledger" aria-live="polite">
          <div class="rcpt-row">
            <span class="rcpt-row-k">1번 자리 · 공공 앱</span>
            <span class="rcpt-row-v" id="fs-public">{fs["public_first"]}석</span>
          </div>
          <p class="rcpt-subline" id="fs-public-sub">{fs_pub_list}</p>
          <div class="rcpt-row">
            <span class="rcpt-row-k">1번 자리 · 민간 앱</span>
            <span class="rcpt-row-v" id="fs-private">{fs["private_first"]}석</span>
          </div>
          <p class="rcpt-subline" id="fs-private-sub">{fs_priv_list}</p>
          <div class="rcpt-row">
            <span class="rcpt-row-k">환급 수수료율(%)을 말한 답변</span>
            <span class="rcpt-row-v" id="fs-rate">{fs["rate_total"]}개</span>
          </div>
          <p class="rcpt-subline" id="fs-rate-sub"><span class="fs-long">{fs_rate_links}</span><span class="fs-short">{fs_rate_links_short}</span></p>
          <div class="rcpt-row">
            <span class="rcpt-row-k"><span id="fs-app-first-k">{esc(diag0["name"])}</span> 1번 자리</span>
            <span class="rcpt-row-v" id="fs-app-first">{fs0["first"]} / {fs["answers"]}석</span>
          </div>
          <p class="rcpt-subline" id="fs-app-meta">{esc(fs0_meta)}</p>
          <div class="rcpt-big">
            <span class="rcpt-big-k">1번에 민간 앱을 놓고 수수료율을 말한 답변</span>
            <strong class="rcpt-big-v" id="fs-big">{fs["private_first_rate"]} / {fs["private_first"]}</strong>
            <span class="rcpt-big-sub" id="fs-big-sub">{fs["private_first"]}개 = {fs_priv_by_q}</span>
          </div>
        </div>
        <div class="fs-strip" id="fs-strip" aria-label="GenRank API 계산 — 답변 {fs['answers']}개의 1번 자리 · 칸을 누르면 그 답변 원문">
          <div class="fs-strip-top">
            <p class="fs-strip-k"><span id="fs-answers">AI {fs['n_ai']}곳 × 질문 {fs['n_questions']}개 = 답변 {fs['answers']}개</span>의 1번 자리 — 칸을 누르면 그 답변 원문</p>
            <p class="fs-strip-v"><strong class="is-pub">공공 {fs['public_first']}석</strong><span class="vb-slots-sep" aria-hidden="true">·</span><strong class="is-priv">민간 {fs['private_first']}석</strong><span class="vb-slots-sep" aria-hidden="true">·</span><strong class="is-rate">수수료율 {fs['rate_total']}답</strong></p>
          </div>
          <ol class="fs-seatgs">{fs_seat_groups}</ol>
        </div>
        <div class="rcpt-verdict-wrap">
          <div class="rcpt-stamp" id="fs-stamp" data-kind="{esc(fs0_stamp['kind'])}" aria-hidden="true"><span class="rcpt-stamp-in"><span class="rcpt-stamp-l1" id="fs-stamp-l1">{esc(fs0_stamp['lines'][0])}</span><span class="rcpt-stamp-l2" id="fs-stamp-l2">{esc(fs0_stamp['lines'][1])}</span></span></div>
          <div class="rcpt-verdict-col">
            <p class="rcpt-verdict" aria-live="polite"><strong id="fs-verdict">{esc(fs0_verdict)}</strong></p>
            <p class="rcpt-advice-row"><span class="vb-advice" id="fs-advice">{esc(fs0_models)}</span></p>
          </div>
        </div>
        <a class="rcpt-cta" id="fs-cta" href="{CLEAR_GOV_URL}" rel="noopener" target="_blank">홈택스로 무료 신고 →</a>
        <div class="rcpt-notes">
          <p class="rcpt-note" id="fs-note-rule"><span class="rcpt-note-no">①</span> <span id="fs-note-rule-text">규칙 — 1번 자리 = GenRank API가 답변 원문에서 순번 1로 매긴 앱(entities[].rank) · 수수료율 명시 = 원문 ‘환급액’ ±30자 안의 퍼센트 범위(10~20%) · 3.3% 원천징수·시중가 대비 30~40%·건당 고정비(3만3천원)는 수수료율이 아니어서 제외 · 표시: 검은 테두리 = 수수료율 언급, 파란 테두리 = 선택한 앱</span> · <a id="fs-note-rule-link" href="{esc(q1_url)}" rel="noopener" target="_blank">질문 1 원문 ↗</a></p>
          <p class="rcpt-note" id="fs-note-genrank"><span class="rcpt-note-no">②</span> <span id="fs-note-genrank-text">{esc(fs_note_genrank0)}</span> · <a id="fs-note-genrank-link" href="{esc(q1_anchor)}" rel="noopener" target="_blank">원문 6답 ↗</a> · <a class="vb-inline-src rcpt-app-src" id="fs-app-link" href="{esc(fs_app_url0)}" rel="noopener" target="_blank">{esc(diag0["name"])} GenRank 원문 ↗</a></p>
          <p class="rcpt-note" id="fs-note-calc"><span class="rcpt-note-no">③</span> <span id="fs-note-calc-text">{esc(fs_note_calc0)}</span></p>
        </div>
        <div class="rcpt-perf rcpt-perf-bottom" aria-hidden="true"><i></i><i></i></div>
      </div>"""

    # 7차 금액 영수증(약관 요율 계산)은 참고 섹션으로 내리고 id 충돌을 피한다 — 슬립만 떼어 새 id 로.
    # 추적 10곳 밖의 앱(세무통·SSEM)을 고르면 이 금액 영수증은 숫자를 지어내는 대신 '약관 요율 미확인' 안내만 보여 준다.
    _fee_inner = board.split('<div class="rcpt-hold"', 1)[0]
    _fee_untracked = (
        '<div class="fee-untracked" id="fee-untracked" hidden>\n'
        f'          <p class="rcpt-meta-line">검수 기준 {esc(v["week_label"])} ({esc(v.get("week_range", ""))}) · 출처: GenRank.com</p>\n'
        '          <h2 class="rcpt-title" id="fee-untracked-title">약관 요율 미확인</h2>\n'
        '          <p class="rcpt-no" id="fee-untracked-no">금액 계산 없음</p>\n'
        '          <div class="rcpt-ledger">\n'
        '            <div class="rcpt-row">\n'
        '              <span class="rcpt-row-k">수수료율</span>\n'
        '              <span class="rcpt-row-v" id="fee-untracked-rate">약관 요율 미확인</span>\n'
        '            </div>\n'
        '          </div>\n'
        '          <p class="fee-untracked-body"><strong id="fee-untracked-name">세무통</strong>은(는) 이 사이트가 공식 약관에서 '
        '요율을 확인한 추적 10곳 밖의 앱입니다. 확인한 약관 요율이 없어 수수료 금액을 계산하지 않습니다. '
        '1번 자리 검수 결과는 위 「AI 1번 자리 사전 검수 영수증」에 그대로 있습니다.</p>\n'
        '          <p class="fee-untracked-links"><a href="fees.html">수수료 근거표 →</a></p>\n'
        '        </div>')
    fee_board = (_fee_inner.replace('id="verify-board"', 'id="fee-receipt"', 1)
                 .replace('aria-labelledby="board-title"', 'aria-labelledby="fee-board-title"', 1)
                 .replace('id="board-title"', 'id="fee-board-title"', 1)
                 .replace('class="receipt"', 'class="receipt fee-receipt"', 1)
                 .replace('<div class="rcpt-slip">', '<div class="rcpt-slip">\n        ' + _fee_untracked, 1)
                 + '\n    </article>')
    _tail = '<div class="rcpt-hold"' + board.split('<div class="rcpt-hold"', 1)[1].rsplit('</article>', 1)[0]
    _hold_end = '<button type="button" class="btn-mini rcpt-hold-btn" id="vb-print">인쇄·PDF</button>\n      </div>'
    _hold_new = ('<button type="button" class="btn-mini rcpt-hold-btn" id="vb-print">인쇄·PDF</button>\n'
                 '        <button type="button" class="btn-mini rcpt-hold-btn" id="fs-card-save">1번 자리 카드 저장</button>\n'
                 '        <button type="button" class="btn-mini rcpt-hold-btn" id="fs-copy">요약 복사</button>\n'
                 '        <span class="share-status" id="fs-card-status" aria-live="polite"></span>\n      </div>')
    if _hold_end in _tail:
        _tail = _tail.replace(_hold_end, _hold_new, 1)
    fs_board = f"""<article class="receipt fs-receipt" id="verify-board" aria-labelledby="board-title" data-default-app="{esc(diag0['slug'])}" data-default-amount="{DIAG_DEFAULT_AMOUNT}">
      {fs_slip}
      {_tail}
    </article>"""

    fee_calc_section = f"""<section class="section fee-calc" id="fee-calc" aria-labelledby="fee-calc-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">참고 · 약관 요율</p>
    <h2 id="fee-calc-title">환급액 수수료 계산 — 약관 요율 기준</h2>
    <p class="sec-desc">AI 1번 자리 검수와 별개로, 예상 환급액과 쓰려던 앱을 넣으면 유료 앱 수수료·실수령·홈택스 0원 차액을 각 사 공식 약관에서 확인한 요율(<code>data/fees.json</code>, 확인일 2026-12-28)로 계산합니다. 여기의 요율은 GenRank API 가 아니라 약관에서 확인한 값입니다.</p>
  </div>
  <details class="fee-calc-fold" id="fee-calc-details">
    <summary>예상 환급액으로 수수료 영수증 계산하기 — 금액 입력 · 도장 · 홈택스 0원 차액</summary>
    {fee_board}
  </details>
</section>"""

    hero_short_lede = ("5월 종합소득세·연말정산 환급을 앞둔 직장인·프리랜서 — GenRank.com API의 AI 6곳 × 질문 4개 = "
                       "답변 24개에서 1번 자리와 수수료율 언급을 교차 검수합니다.")
    hero = f"""<section class="band-full hero verify-hero" aria-labelledby="hero-title">
  <div class="hero-grid" aria-hidden="true"><span></span><span></span><span></span><span></span><span></span><span></span></div>
  <div class="band-in hero-in">
    <div class="hero-copy">
      <div class="hero-lead" data-hero-copy>
        <p class="overline"><span class="ov-k">GenRank.com</span><i aria-hidden="true"></i><span>{esc(v["week_label"])}</span><i aria-hidden="true"></i><span>AI 1번 자리 사전 검수기</span></p>
        <h1 id="hero-title">AI가 1번에 놓은 앱,<br>수수료율은 말했을까?</h1>
        <p class="lede">{esc(hero_short_lede)}</p>
      </div>
      {fs_board}
    </div>
    <a class="scroll-cue" href="#switch-plan" aria-label="3단계 실행 카드로 이동"><span class="scroll-cue-text">스크롤</span><span class="scroll-cue-line" aria-hidden="true"></span></a>
  </div>
</section>"""
    # ---- 1단계 상세 — 질문 4개 × AI 6곳 추천 편향 교차 대조 (교차 진단 섹션 상단에 붙인다) ----
    bias_section = f"""<div class="bias-board" id="bias-board">
    <div class="section-head section-head-tight" data-reveal>
      <p class="sec-no">1단계 · 추천 편향 교차 대조</p>
      <h3 class="bias-title" id="bias-title">질문 4개 × AI {n_ai}곳 — 어떤 질문에서 공공 경로가 빠졌나</h3>
      <p class="sec-desc">질문마다 AI {n_ai}곳의 이번 주 원문 {cross['answers'] // max(1, len(cross['per_q']))}답을 같은 규칙(답변 원문에 ‘손택스’ 또는 ‘홈택스’가 있는지만 셈)으로 세고, 언급 1위 앱과 공공 경로 미언급 답을 함께 적었습니다. 카드마다 GenRank 질문 원문으로 바로 갑니다. {esc(vb_bias_line)}</p>
    </div>
    <ol class="vb-qboard vb-qboard-detail">{"".join(vb_qcards)}</ol>
  </div>"""

    # ---- 3단계 상세 — 이전 주 대비 순위·언급 변동 추적 ----
    moves_section = f"""<section class="section moves-section" id="weekly-moves" aria-labelledby="wm-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">첨부 2 · 지난주 대비</p>
    <h2 id="wm-title">이전 주 대비 순위·언급 변동 추적</h2>
    <p class="sec-desc">지난주 {esc(moves['prev_label'])}({esc(moves['prev_week'] or '')}) → 이번 주 {esc(moves['cur_label'])}({esc(moves['cur_week'])}) — 카테고리 94곳의 <code>previous_rank</code> 와 <code>history.json</code> 주별 점수에서 빌드 시점에 계산했습니다. 추적 {moves['n']}곳 중 <strong>{moved_n}곳</strong>의 순위가 바뀌었습니다. 앱마다 GenRank 원문 페이지로 가는 링크가 붙어 있습니다.</p>
  </div>
  <div class="vb-moves-scroll" tabindex="0" role="region" aria-label="이전 주 대비 순위 변동 표 — 좌우로 스크롤할 수 있습니다">
    <table class="vb-moves">
      <thead><tr><th scope="col">추적 앱 (질문 1 언급 순위)</th><th scope="col">지난주</th><th scope="col">이번 주</th><th scope="col">순위 변동</th><th scope="col">점수 (지난주 → 이번 주)</th><th scope="col">4주 창 언급</th><th scope="col">GenRank 원문</th></tr></thead>
      <tbody>{"".join(vb_move_rows)}</tbody>
    </table>
  </div>
  <p class="vb-movers">이번 주 주요 변동(카테고리 상위 25위 안): {vb_movers_txt}<br>점수는 history.json 주별 점수가 있는 상위 21곳만 지난주 → 이번 주로 적고, 없는 앱은 이번 주 점수만 적었습니다. 4주 창 언급은 cells_4w 합계(24회 시도)입니다.</p>
  <p class="vb-mention-base"><strong>주간 AI 언급 변화 비교</strong> — 이번 주 4주 창(cells_4w) 언급 기준값은 위 표의 ‘4주 창 언급’ 열입니다. 이 값을 이 브라우저에 저장해 두고 다음 주에 다시 열면 앱별·AI 엔진별로 달라진 언급 칸(▲▼)을 위 표와 검증 보드에 표시합니다.</p>
  <p class="source-line"><span class="source-strong">출처: GenRank.com</span><span class="sep" aria-hidden="true">·</span><span>{esc(v["week"])} 주({esc(v["week_label"])}) 측정</span><span class="sep" aria-hidden="true">·</span><span class="week-note">{esc(week_rule_text(v))}</span><span class="sep" aria-hidden="true">·</span><a href="{esc(q1_url)}" rel="noopener" target="_blank">질문 1 GenRank 원문 ↗</a> · <a href="{esc(v["category"]["genrank_url"])}" rel="noopener" target="_blank">카테고리 원문 ↗</a></p>
</section>"""

    # ---- 결과 바로 아래: 유지 vs 공공 직접 신고 전환 3단계 실행 카드 ----
    switch_plan = f"""<section class="section switch-plan" id="switch-plan" aria-labelledby="sp-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">02 · 결과 뒤 실행</p>
    <h2 id="sp-title">유지 vs 전환 — 3단계 실행 카드</h2>
    <p class="sec-desc">위 영수증의 계산 결과(삼쩜삼 유지 시 수수료 30,000~60,000원 · 공공 직접 신고 0원) 바로 아래에 붙는 실행 카드입니다. 권장 경로는 <strong>전환(공공 직접 신고)</strong>이며, ① 준비물 체크 → ② 이동 버튼 → ③ 알림·저장 순서로 약 10분이면 끝납니다. 유지(경로 A)를 고르면 결제 전에 확인할 3가지를 함께 적었습니다. — 직접 신고 실행 체크리스트 3단계.</p>
  </div>
  <div class="switch-grid">
    <article class="switch-card switch-card-go" id="sp-switch-card">
      <p class="sp-kicker">권장 · 경로 B 전환 · 예상 소요 약 10분</p>
      <h3 class="sp-title">공공 직접 신고로 전환 — 홈택스 · 손택스</h3>
      <p class="sp-lead">수수료 0원 · 예상 실수령 300,000원(입력한 환급액 전액) · 공공 직접 서비스 · 별도 이용료 안내 확인되지 않음 · <a class="sp-src" href="{esc(_entity_url('sontax-app'))}" rel="noopener" target="_blank">손택스 앱 GenRank 원문 ↗</a> · <a class="sp-src" href="{esc(_entity_url('hometax'))}" rel="noopener" target="_blank">홈택스 원문 ↗</a></p>
      <ol class="rs-list" id="run-steps" aria-label="직접 신고 3단계 실행 체크리스트">
        <li class="rs-item">
          <label class="rs-check" for="step-1"><input type="checkbox" id="step-1" data-step="1"><span class="rs-num">1</span><span class="rs-body"><strong>준비물 확인 · 약 3분</strong><span>간편인증(민간인증서) 또는 공동인증서, 환급받을 계좌, 소득·공제 자료(원천징수 내역·카드 사용 내역)를 준비합니다.</span></span></label>
        </li>
        <li class="rs-item">
          <label class="rs-check" for="step-2"><input type="checkbox" id="step-2" data-step="2"><span class="rs-num">2</span><span class="rs-body"><strong>경로 이동 · 약 5분</strong><span>국세청 홈택스(손택스)에서 환급 조회·신고를 열거나, 내가 고른 앱 안내 페이지를 확인합니다.</span></span></label>
          <div class="rs-links">
            <a class="rs-link" href="{CLEAR_GOV_URL}" rel="noopener" target="_blank">국세청 홈택스(손택스) 열기 ↗</a>
            <a class="rs-link" id="step-app-link" href="app/sontax-app.html">손택스 앱 안내 페이지 보기</a>
            <a class="rs-link" href="app/hometax.html">홈택스 안내 페이지 보기</a>
          </div>
        </li>
        <li class="rs-item">
          <label class="rs-check" for="step-3"><input type="checkbox" id="step-3" data-step="3"><span class="rs-num">3</span><span class="rs-body"><strong>알림·저장 · 약 2분</strong><span>5월 신고 시즌 알림(.ics)을 캘린더에 넣고, 내 결과 요약을 복사하거나 조건을 저장해 둡니다.</span></span></label>
          <div class="rs-actions">
            <a class="btn-mini btn-ics" href="refund-season-reminder.ics" download>5월 종합소득세 환급 시즌 .ics 받기</a>
            <button type="button" class="btn-mini" id="copy-summary">내 결과 요약 복사</button>
            <button type="button" class="btn-mini" id="print-report">리포트 인쇄·PDF 저장</button>
            <span class="share-status" id="copy-status" aria-live="polite"></span>
          </div>
        </li>
      </ol>
      <div class="rs-head"><p class="rs-progress" id="step-progress">0/3 완료</p><p class="rs-note">체크 상태는 이 브라우저에만 저장됩니다. 진행 중에 창을 닫아도 이어서 할 수 있습니다.</p></div>
    </article>
    <article class="switch-card switch-card-keep" id="sp-keep-card">
      <p class="sp-kicker">경로 A 유지 — 추천 1위 유료 앱</p>
      <h3 class="sp-title">삼쩜삼 유지 — 누르기 전에 3가지만 확인</h3>
      <p class="sp-lead">300,000원 중 30,000~60,000원이 수수료로 나갑니다(참고 10~20% · 2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인) · <a class="sp-src" href="{esc(_entity_url('samjjomsam'))}" rel="noopener" target="_blank">삼쩜삼 GenRank 원문 ↗</a></p>
      <ul class="sp-checks">
        <li>예상 환급액 조회는 무료인지, 실제 이용료는 <strong>최종 확정 환급액 기준 최초 1회 결제</strong>인지 확인합니다.</li>
        <li>현행 고객센터 FAQ는 신고 유형·공제 반영 여부·최종 결정 환급액 등을 종합해 이용료를 정한다고 안내하며 구체 숫자 요율을 제시하지 않습니다.</li>
        <li>결제 화면에서 최종 환급액·요율·부가세 포함 여부를 확인하고 공공 경로(0원)와 비교한 뒤 결제합니다.</li>
      </ul>
      <p class="sp-links"><a href="app/samjjomsam.html">삼쩜삼 수수료 근거 보기 →</a> · <a href="fees.html">수수료 근거표 →</a> · <a href="{esc(q1_url)}" rel="noopener" target="_blank">질문 1 GenRank 원문 ↗</a></p>
    </article>
  </div>
</section>"""

    # ---- 핵심 숫자 밴드 ----
    if pub_top and priv_top and pub_top.get("score") is not None and priv_top.get("score") is not None:
        hi = max(float(pub_top["score"]), float(priv_top["score"])) or 1.0
        pub_sx = max(0.04, float(pub_top["score"]) / hi)
        priv_sx = max(0.04, float(priv_top["score"]) / hi)
        diff = abs(float(pub_top["score"]) - float(priv_top["score"]))
        same_mentions = (pub_ment is not None and pub_ment == priv_ment and pub_trials == priv_trials)
        if same_mentions and is_cat_scope:
            versus_note = (f'{fmt1(diff)}점 차이(카테고리 점수). 두 앱 모두 질문 1 최근 4주 언급 '
                           f'{pub_ment}/{pub_trials}회로 {tie_word}입니다.')
        elif same_mentions:
            versus_note = f'{fmt1(diff)}점 차이. 두 앱 모두 {pub_trials}답 중 {pub_ment}답에 나왔습니다.'
        else:
            versus_note = f'{fmt1(diff)}점 차이{chr(40) + "카테고리 점수" + chr(41) if is_cat_scope else ""}.'
        pub_cnt = f'{pub_ment}/{pub_trials}답 · ' if pub_ment is not None and pub_trials else ''
        priv_cnt = f'{priv_ment}/{priv_trials}답 · ' if priv_ment is not None and priv_trials else ''
        pub_mention_txt = (pub_q1 or {}).get("mention_label") or (f'{pub_ment}/{pub_trials}회' if pub_ment is not None and pub_trials else '')
        priv_mention_txt = (priv_q1 or {}).get("mention_label") or (f'{priv_ment}/{priv_trials}회' if priv_ment is not None and priv_trials else '')
        pub_sub_bits = [score_kicker] + ([pub_mention_txt] if pub_mention_txt else []) + [pub_fee_basis_short]
        priv_sub_bits = [score_kicker] + ([priv_mention_txt] if priv_mention_txt else []) + [f"수수료 {fee_inline_label(priv_fee)}"]
        n_pub_official = sum(1 for b in v["brands"] if b["kind"] == "public"
                             and public_basis_level(b.get("fee")) == PUBLIC_BASIS_OFFICIAL)
        n_pub_no_notice = n_pub - n_pub_official
        if n_pub_official == n_pub and n_pub:
            zero_stat_head = "수수료 0원(공식 무료 안내)"
            zero_stat_sub = "공식 문서가 무료를 명시 · 국세청·행정안전부 공개 서비스"
        elif n_pub_no_notice == n_pub and n_pub:
            zero_stat_head = "별도 이용료<br>안내 확인되지 않음"
            zero_stat_sub = "공공 직접 서비스 · 국세청·행정안전부 직접 운영"
        else:
            zero_stat_head = f"공식 무료 안내 {n_pub_official}곳<br>별도 이용료 안내 미확인 {n_pub_no_notice}곳"
            zero_stat_sub = "공공 직접 서비스 · 국세청·행정안전부"
        def _tile_src(url, label="GenRank 원문 ↗"):
            return (f'<a class="tile-src" href="{esc(url)}" rel="noopener" target="_blank">{label}</a>' if url else "")
        stat_pub = (f'<article class="stat-tile" data-reveal>'
                    f'<p class="stat-label">{esc(pub_stat_label)}</p>'
                    f'<p class="stat-name">{esc(pub_top["name"])}</p>'
                    f'<p class="stat-num"><span data-count="{fmt1(pub_top["score"])}" data-decimals="1">{fmt1(pub_top["score"])}</span></p>'
                    f'<p class="stat-sub">{esc(" · ".join(pub_sub_bits))}</p>'
                    f'{_tile_src(pub_top.get("genrank_url"), esc(pub_top["name"]) + " 원문 ↗")}'
                    f'</article>')
        stat_priv = (f'<article class="stat-tile" data-reveal style="--reveal-delay:90ms">'
                     f'<p class="stat-label">{esc(priv_stat_label)}</p>'
                     f'<p class="stat-name">{esc(priv_top["name"])}</p>'
                     f'<p class="stat-num"><span data-count="{fmt1(priv_top["score"])}" data-decimals="1">{fmt1(priv_top["score"])}</span></p>'
                     f'<p class="stat-sub">{esc(" · ".join(priv_sub_bits))}</p>'
                     f'{_tile_src(priv_top.get("genrank_url"), esc(priv_top["name"]) + " 원문 ↗")}'
                     f'</article>')
        stat_zero = (f'<article class="stat-tile stat-tile-zero" data-reveal style="--reveal-delay:180ms">'
                     f'<p class="stat-label">공공 앱 {n_pub}곳 수수료</p>'
                     f'<p class="stat-num stat-num-text">{zero_stat_head}</p>'
                     f'<p class="stat-sub">{esc(zero_stat_sub)}</p>'
                     f'{_tile_src(v["category"]["genrank_url"], "카테고리 원문 ↗")}'
                     f'</article>')
        if is_cat_scope:
            insight_title = "카테고리 상위<br>공공 서비스와 민간 서비스."
            cat_sentence = (f'{fmt1(pub_top["score"])}점과 {fmt1(priv_top["score"])}점은 질문별 점수가 아니라 '
                            f'카테고리 점수입니다.')
            insight_desc = (tie_sentence + ' ' if tie_sentence else '') + cat_sentence + ' ' \
                           + '민간 앱 수수료는 공식 문서에서 확인한 요율(과거 공개 게시물의 참고 범위는 참고 시뮬레이션)로 계산하고, 요율이 확인되지 않은 앱은 계산하지 않습니다.'
        else:
            insight_title = "같은 질문에서<br>무료 1위와 유료 1위."
            insight_desc = (f'질문 「{q1["text"]}」에 대한 {v["week_label"]} GenRank.com 질문 점수입니다. '
                            f'공공 1위 {pub_top["name"]} {fmt1(pub_top["score"])}점, 민간 1위 {priv_top["name"]} '
                            f'{fmt1(priv_top["score"])}점 — {fmt1(diff)}점 차이입니다. '
                            '민간 앱은 각 사 공식 고객센터·약관에서 확인한 요율 범위로 계산하고, 요율이 확인되지 않은 앱은 계산하지 않습니다.')
        insight_body = f"""    <div class="insight-head" data-reveal>
      <p class="sec-no sec-no-dark">04 · 핵심 숫자</p>
      <h2 id="insight-title">{insight_title}</h2>
      <p class="sec-desc">{esc(insight_desc)}</p>
    </div>
    <div class="insight-stats">{stat_pub}{stat_priv}{stat_zero}</div>
    <div class="versus" data-reveal style="--reveal-delay:80ms">
      <div class="versus-row">
        <span class="v-name">{esc(pub_top["name"])} <span class="tag tag-public">공공</span></span>
        <span class="v-track" aria-hidden="true"><span class="v-fill v-fill-public" style="--sx:{pub_sx:.3f}"></span></span>
        <span class="v-score">{fmt1(pub_top["score"])}{(' <a class="v-src" href="' + esc(pub_top["genrank_url"]) + '" rel="noopener" target="_blank">원문 ↗</a>') if pub_top.get("genrank_url") else ""}</span>
      </div>
      <div class="versus-row">
        <span class="v-name">{esc(priv_top["name"])} <span class="tag tag-private">민간</span></span>
        <span class="v-track" aria-hidden="true"><span class="v-fill v-fill-private" style="--sx:{priv_sx:.3f}"></span></span>
        <span class="v-score">{fmt1(priv_top["score"])}{(' <a class="v-src" href="' + esc(priv_top["genrank_url"]) + '" rel="noopener" target="_blank">원문 ↗</a>') if priv_top.get("genrank_url") else ""}</span>
      </div>
      <p class="versus-note">{esc(versus_note)}</p>
    </div>
    <p class="insight-cta" data-reveal><a href="#simulator">내 환급액으로 차이 계산하기 →</a></p>
    {source_line(v, q1["genrank_url"], dark=True)}"""
    else:
        insight_body = f"""    <div class="insight-head" data-reveal>
      <p class="sec-no sec-no-dark">04 · 핵심 숫자</p>
      <h2 id="insight-title">카테고리 상위<br>공공 서비스와 민간 서비스.</h2>
    </div>
    {source_line(v, q1["genrank_url"], dark=True)}"""
    insight_band = f"""<section class="band-full band-dark insight" id="insight" aria-labelledby="insight-title">
  <div class="band-in insight-in">
{insight_body}
  </div>
</section>"""

    # ---- 시뮬레이터 데이터 ----
    options = []
    # 첫 결과가 바로 숫자로 보이도록 공공 무료 1위(없으면 첫 공공 앱)를 기본 선택한다.
    default_slug = None
    if pub_top and pub_top.get("local_slug"):
        default_slug = pub_top["local_slug"]
    if default_slug is None:
        pub_brand = next((b for b in v["brands"] if (b.get("fee") or {}).get("fee_status") == "public_free"), None)
        default_slug = pub_brand["slug"] if pub_brand else (v["brands"][0]["slug"] if v["brands"] else None)
    for b in v["brands"]:
        fee = b.get("fee") or {}
        tail = fee_option_label(fee)
        q1r = b.get("q1") or {}
        bits = [b["name"]]
        if q1r.get("mention_label"):
            bits.append(q1r["mention_label"])
        elif q1r.get("rank"):
            bits.append(f"질문 1 {q1r['rank']}번째")
        bits.append(tail)
        label = " · ".join(bits)
        options.append(f'<option value="{esc(b["slug"])}"{" selected" if b["slug"] == default_slug else ""}>{esc(label)}</option>')
    default_brand = next((b for b in v["brands"] if b["slug"] == default_slug), v["brands"][0])
    default_is_public = ((default_brand.get("fee") or {}).get("fee_status") == "public_free")
    rank_prefix = "질문 1 언급 " if q1.get("scores_missing") else "질문 1 "

    def _calc_app(b):
        fee = b.get("fee") or {}
        lp = fee.get("linked_provider") or None
        q1r = b.get("q1") or {}
        is_public = fee_status_of(fee) == "public_free"
        return {
            "name": b["name"], "kind": b["kind"],
            "rank": q1r.get("rank"),
            "tracked_rank": cross["tracked_rank"].get(b["slug"]),
            "mentions": q1r.get("mentions"), "trials": q1r.get("trials"),
            "mention_label": q1r.get("mention_label"), "sort_label": q1r.get("sort_label"),
            "leader": q1r.get("leader"),
            "fee_status": fee_status_of(fee),
            "calculation_mode": fee.get("calculation_mode"),
            "rate": fee.get("fee_rate_percent"),
            "rate_min": fee.get("fee_rate_min_percent"),
            "rate_max": fee.get("fee_rate_max_percent"),
            "vat_separate": fee.get("vat_separate"),
            "vat_status": vat_status_text(fee),
            "rate_display": fee.get("fee_rate_display"),
            "rate_basis": fee.get("fee_rate_basis"),
            "note": fee.get("verification_note"),
            "evidence_title": fee.get("evidence_title"),
            "checked_at": fee.get("checked_at"),
            "published_or_effective_date": fee.get("published_or_effective_date"),
            "fixed_fee_threshold_krw": fee.get("fixed_fee_threshold_krw"),
            "min_payment_krw_values": fee.get("min_payment_krw_values"),
            "relation_note": fee.get("relation_note"),
            "operator": b.get("operator"),
            "fee_basis_level": public_basis_level(fee) if is_public else None,
            "fee_basis_label": public_basis_label(fee) if is_public else None,
            "basis_scope": fee.get("basis_scope"),
            "linked_provider": ({"name": lp.get("name"), "display": lp.get("fee_rate_display"),
                                 "relation": lp.get("relation")} if lp else None),
            "genrank_url": b.get("genrank_url"),
            "mean_rank": b.get("q1_mean_rank"),
            "cat_rank": (b.get("category_rank") or {}).get("rank"),
            "per_model": [{"name": m.get("name"), "mentions": m.get("mentions"), "trials": m.get("trials"),
                           "mean_rank": m.get("mean_rank")}
                          for m in (b.get("per_model") or [])],
        }

    calc_data = {
        "defaultApp": default_slug,
        "week": v["week"], "week_label": v["week_label"], "week_range": v.get("week_range", ""),
        "generated_at": v.get("generated_at"), "source": v["source"],
        "snapshot_url": "data/snapshot.json",
        "siteBase": v["site"].get("base_url", "").rstrip("/") + "/",
        "defaultDiagApp": diag0["slug"], "defaultDiagAmount": DIAG_DEFAULT_AMOUNT,
        "board": {"defaultApp": diag0["slug"], "defaultAmount": DIAG_DEFAULT_AMOUNT,
                  "conversionAmounts": [300000, 500000, 1000000],
                  "bestName": diag0["best_name"], "bestNet": cross["best_net"],
                  "questionUrl": q1["genrank_url"], "questionAnchor": q1["genrank_url"] + "#model-answers",
                  "weekLabel": v["week_label"]},
        "apps": {b["slug"]: _calc_app(b) for b in v["brands"]},
        "slot": {"total": slots["total"], "public": slots["public"], "private": slots["private"],
                 "per_q": [{"idx": p["idx"], "slug": p["slug"], "public": p["public"],
                            "answers": p["answers"]} for p in slots["per_q"]]},
        "receipt": {"answers": facts["answers"], "nAi": facts["n_ai"], "nQuestions": facts["n_questions"],
                    "publicFirst": facts["public_first"], "privateFirst": facts["private_first"],
                    "privateFirstFree": facts["private_first_free"], "freeMentioned": facts["free_mentioned"],
                    "firstBySlug": facts["first_by_slug"], "firstByApp": facts["first_by_app"]},
        "firstSeat": {"answers": fs["answers"], "nAi": fs["n_ai"], "nQuestions": fs["n_questions"],
                      "publicFirst": fs["public_first"], "privateFirst": fs["private_first"],
                      "rateTotal": fs["rate_total"], "publicFirstRate": fs["public_first_rate"],
                      "privateFirstRate": fs["private_first_rate"], "rateValues": fs["rate_values"],
                      "perQ": [{"idx": p["idx"], "slug": p["slug"], "public": p["public"], "private": p["private"],
                                "rate": p["rate"],
                                "seats": [{"app": s["app"], "pub": s["is_public"], "rate": s["rate"]}
                                          for s in p["seats"]],
                                "answers": p["answers"], "url": p["genrank_url"],
                                "anchor": p["anchor"]} for p in fs["per_q"]],
                      "seatCounts": [{"name": c["name"], "n": c["n"], "isPublic": c["is_public"],
                                      "slug": c["slug"], "url": c["genrank_url"]} for c in fs["seat_counts"]],
                      "rateAnswers": [{"qIdx": a["q_idx"], "model": a["model_name"], "app": a["app"],
                                       "isPublic": a["is_public"], "value": a["value"], "anchor": a["anchor"]}
                                      for a in fs["rate_answers"]],
                      "bySlug": {s: {"name": e["name"], "kind": e["kind"], "first": e["first"],
                                     "firstRate": e["first_rate"], "models": e["models"],
                                     "url": e["genrank_url"], "mentions": e["mentions"],
                                     "trials": e["trials"], "meanRank": e["mean_rank"],
                                     "tracked": e.get("tracked", True)}
                                 for s, e in fs["by_slug"].items()},
                      "extraSlugs": [e["slug"] for e in fs["extra"]]},
    }

    default_fee = default_brand.get("fee") or {}
    if default_is_public:
        d_fee_line = f"{public_basis_short(default_fee)} — 그대로 받습니다"
        d_net = "공공기관 공개 서비스입니다."
        d_basis_text = f"판단 범위: {default_fee.get('basis_scope') or ''}".strip()
        d_basis_attr = ""
    else:
        d_fee_line = "수수료율 확인 중 · 계산 보류"
        d_net = "공식 약관에서 요율을 확인하기 전까지는 금액을 계산하지 않습니다."
        d_basis_text = ""
        d_basis_attr = " hidden"
    hypo_hidden = " hidden" if default_is_public else ""
    d_q1 = default_brand.get("q1") or {}
    d_tag_core = "공공" if default_is_public else "민간"
    d_tag = f"{d_tag_core} · {d_q1['mention_label']}" if d_q1.get("mention_label") else d_tag_core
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

    # ---- 벤토 시뮬레이터 (graphite 밴드) ----
    form_html = f"""<form class="bento" id="calc-form" novalidate aria-label="환급액 계산기">
      <div class="bento-bar" data-reveal>
        <p class="notice-kicker">환급금 시뮬레이터</p>
        <p class="notice-no">제 {esc(v["week_label"])}호 · {esc(v["week"])} 측정</p>
      </div>
      <div class="bento-tile tile-amount" data-reveal style="--reveal-delay:70ms">
        <div class="field field-amount">
          <div class="tile-top">
            <label for="amount" class="tile-label">예상 환급액</label>
            <p class="help" id="amount-help">숫자를 넣거나 슬라이더를 움직이면 바로 계산됩니다.</p>
          </div>
          <div class="amount-box">
            <input id="amount" name="amount" type="text" inputmode="numeric" autocomplete="off" spellcheck="false" value="300,000" aria-describedby="amount-help">
            <span class="unit">원</span>
          </div>
          <input class="amount-slider" id="amount-range" type="range" min="0" max="2000000" step="10000" value="300000" aria-label="예상 환급액 조절">
          <div class="amount-quick" role="group" aria-label="금액 빠른 선택">{quick_btns}</div>
        </div>
      </div>
      <div class="bento-tile tile-app" data-reveal style="--reveal-delay:140ms">
        <div class="field field-app">
          <div class="app-pick-head">
            <label for="app-select" class="tile-label">내가 쓰려던 앱</label>
            <select id="app-select" name="app" aria-label="전체 앱 목록에서 고르기">{"".join(options)}</select>
          </div>
          <div class="app-pills">
            <div class="app-group" role="group" aria-label="공공 직접 서비스 앱">
              <span class="app-group-label">공공 직접 서비스</span>{"".join(pills.get("public", []))}
            </div>
            <div class="app-group" role="group" aria-label="민간 앱">
              <span class="app-group-label">민간 앱</span>{"".join(pills.get("private", []))}
            </div>
          </div>
          <p class="app-relation">토스 · 토스인컴: <strong>토스 앱 내 환급 서비스 — 운영: 토스인컴</strong> (별개 서비스가 아니라 브랜드·운영사 관계)</p>
        </div>
      </div>
      <div class="bento-tile tile-result" data-reveal style="--reveal-delay:180ms">
        <div class="sim-result" id="sim-result">
          <div class="result-primary">
            <p class="r-label">비교 기준 · <span class="r-sub">{esc(pub_top["name"]) if pub_top else "손택스 앱"}(공공) · {esc(pub_fee_basis_short)}</span></p>
            <p class="r-amount"><span id="result-whole">300,000</span><span class="won">원</span></p>
          </div>
          <hr class="rule">
          <div class="result-compare" aria-live="polite">
            <p class="r-label">선택한 앱으로 받으면 — <span id="result-app-name">{esc(default_brand["name"])}</span> <span class="tag tag-{d_kind}" id="result-app-tag">{esc(d_tag)}</span>{(' <a class="r-src" id="result-genrank" href="' + esc(default_brand.get("genrank_url")) + '" rel="noopener" target="_blank">' + esc(default_brand["name"]) + ' GenRank 원문 ↗</a>') if default_brand.get("genrank_url") else '<a class="r-src" id="result-genrank" href="#" hidden>GenRank 원문 ↗</a>'}</p>
            <p class="r-fee {d_fee_cls}" id="result-fee-line">{esc(d_fee_line)}</p>
            <p class="r-net" id="result-net">{esc(d_net)}</p>
            <p class="r-basis" id="result-basis"{d_basis_attr}>{esc(d_basis_text)}</p>
            <p class="r-warn" id="result-warn" hidden></p>
            <p class="r-caution" id="result-caution">{esc(ESTIMATION_NOTICE)}</p>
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
      <div class="bento-tile tile-foot" data-reveal style="--reveal-delay:230ms">
        <div class="notice-actions">
          <a class="btn btn-primary" href="{CLEAR_GOV_URL}" rel="noopener" target="_blank">국세청 홈택스(손택스)에서 받기</a>
          <a class="btn btn-quiet" href="c/software-finance-tax.html#apps">앱 10곳 비교하기 →</a>
          <a class="btn-mini" href="#verify-board">영수증으로 돌아가기 ↑</a>
        </div>
        {source_line(v, q1["genrank_url"])}
      </div>
    </form>"""

    simulator_band = f"""<section class="band-full band-soft simulator" id="simulator" aria-labelledby="sim-title">
  <div class="band-in">
    <div class="section-head section-head-center" data-reveal>
      <p class="sec-no">05 · 정밀 계산기</p>
      <h2 id="sim-title">정밀 계산기 — 환급액을 넣어 보세요.<br>차이가 숫자로 보입니다.</h2>
      <p class="sec-desc">금액을 바꾸거나 앱을 고르면 왼쪽 비교 기준(공공 앱, 입력한 예상 환급액 그대로)과 선택한 앱에서 받을 금액이 바로 다시 계산됩니다. 민간 앱은 공식 고객센터·약관에서 확인한 요율 범위로 최소~최대를 계산하고, 요율이 확인되지 않은 앱은 ‘확인 중’으로 둡니다. 삼쩜삼의 10~20%는 2022년 공식 게시물 참고 범위(현재 적용 여부 미확인 · 참고 시뮬레이션)이고, 토스인컴은 예상 환급액 100만 원 이상이면 고정 수수료 적용 가능으로 계산을 보류합니다. 공공 앱은 공식 문서가 무료를 명시하는 경우에만 ‘수수료 0원(공식 무료 안내)’으로 표기하고, 별도 이용료 안내만 확인하고 무료 명시 문서는 확인하지 못한 경우 ‘공공 직접 서비스 · 별도 이용료 안내 확인되지 않음’으로 표기합니다. 부가세 별도로 확인된 앱만 10%를 더하고, 부가세 포함 여부를 확인하지 못한 앱은 추가 가산 없이 ‘부가세 포함 여부 미확인’으로 표시합니다.</p>
    </div>
    <p class="sim-status-note">스냅샷 연결 상태(로딩 · 2.5초 지연 · 오류 · 빈 결과 · 오프라인 캐시 · 복구)는 첫 화면 영수증 아래 상태 안내 <code>#data-status</code> 에 실시간으로 표시됩니다.</p>
    {form_html}
  </div>
</section>"""

    # ---- 교차 진단 (스냅샷 JSON에서 빌드 시점에 계산한 수치) ----
    pq = cross["per_q"]
    # 1) 무료 공공 경로 미언급 답
    nf_bars = []
    max_ans = max((p["answers"] for p in pq), default=1) or 1
    for p in pq:
        sx = (p["no_free_answers"] / p["answers"]) if p["answers"] else 0
        nf_bars.append(
            f'<div class="cc-bar-row"><span class="cc-bar-label">질문 {p["idx"]}</span>'
            f'<span class="cc-bar-track" aria-hidden="true"><span class="cc-bar-fill" style="--sx:{sx:.3f}"></span></span>'
            f'<span class="cc-bar-val">{p["no_free_answers"]}/{p["answers"]}답</span></div>')
    nf_off = [p for p in pq if p["no_free_answers"] > 0]
    nf_clean = [p for p in pq if p["no_free_answers"] == 0]
    nf_off_txt = " · ".join(
        f'질문 {p["idx"]} «{esc(p["text"])}»에서 {p["no_free_answers"]}/{p["answers"]}답'
        f'({(100.0 * p["no_free_answers"] / p["answers"]):.1f}%)' for p in nf_off) if nf_off else ""
    nf_clean_txt = (f'질문 {", ".join(str(p["idx"]) for p in nf_clean)}은 모든 답에서 손택스 또는 홈택스를 언급했습니다.'
                    if nf_clean else "")
    def _q_links(p, cls="cc-src-link"):
        qq = qv_by_slug.get(p["slug"]) or {}
        u = qq.get("genrank_url") or q1_url
        return f'<a class="{cls}" href="{esc(u)}" rel="noopener" target="_blank">질문 {p["idx"]} 원문 ↗</a>'
    _cc_q_src = ' · '.join(_q_links(p) for p in pq)
    card_nofree = f"""<article class="cross-card" data-reveal>
      <p class="cc-kicker">01 · 빠진 무료 경로</p>
      <p class="cc-big">{cross['no_free_pct']:.1f}<span class="cc-unit">%</span></p>
      <p class="cc-text">{cross['answers']}답 중 {cross['no_free_answers']}답이 손택스·홈택스(무료 공공 경로)를 한 번도 언급하지 않았습니다. {esc(nf_off_txt)}{('. ' + esc(nf_clean_txt)) if nf_clean_txt else ''}</p>
      <div class="cc-bars">{''.join(nf_bars)}</div>
      <p class="cc-note">답변 원문에 ‘손택스’ 또는 ‘홈택스’ 문자열이 있는지만 셈 · 최근 4주 창이 아닌 이번 주 원문 {cross['answers']}답 기준.</p>
      <p class="cc-src">원문: {_cc_q_src}</p>
    </article>"""
    # 2) 질문별 1위 쏠림도 HHI
    hmax = max((p["hhi"] for p in pq), default=0) or 1
    hhi_bars = []
    for p in pq:
        sx = p["hhi"] / hmax
        hhi_bars.append(
            f'<div class="cc-bar-row"><span class="cc-bar-label">질문 {p["idx"]}</span>'
            f'<span class="cc-bar-track" aria-hidden="true"><span class="cc-bar-fill" style="--sx:{sx:.3f}"></span></span>'
            f'<span class="cc-bar-val">{p["hhi"]:.3f}</span></div>')
    hi_q, lo_q = cross["highest_share"], cross["lowest_share"]
    hi_names = "·".join(hi_q["top1_names"][:2]) if hi_q else ""
    card_hhi = f"""<article class="cross-card" data-reveal style="--reveal-delay:70ms">
      <p class="cc-kicker">02 · 1위 쏠림도 (HHI)</p>
      <p class="cc-big">{hi_q['hhi']:.3f}<span class="cc-unit">최고</span></p>
      <p class="cc-text">HHI는 질문별 앱 언급 점유율을 제곱해 더한 값입니다(0~1, 높을수록 한 곳에 집중). 가장 높은 질문은 질문 {hi_q['idx']} «{esc(hi_q['text'])}» HHI {hi_q['hhi']:.3f} · 1위 {esc(hi_names)} {hi_q['top1_mentions']}회 · 점유율 {hi_q['top1_share'] * 100:.1f}%. 가장 낮은 질문은 질문 {lo_q['idx']} HHI {lo_q['hhi']:.3f} · {lo_q['n_entities']}곳에 분산.</p>
      <div class="cc-bars">{''.join(hhi_bars)}</div>
      <p class="cc-note">질문별 언급 집계(cells_4w 합산) 점유율로 빌드 시점에 계산.</p>
      <p class="cc-src">원문: {_cc_q_src}</p>
    </article>"""
    # 3) 질문 간 추천 변동
    top1_txt = " · ".join(f'질문 {p["idx"]} {"·".join(p["top1_names"])}' for p in pq)
    common = cross["common_top3"]
    common_txt = (f"{cross['n_questions']}개 질문 모두에서 언급 상위 3위권(동률 포함)에 든 앱은 "
                  f"{', '.join(common)} {len(common)}곳뿐입니다." if common else "모든 질문에서 상위 3위권에 든 앱은 없습니다.")
    card_shift = f"""<article class="cross-card" data-reveal style="--reveal-delay:140ms">
      <p class="cc-kicker">03 · 질문 간 추천 변동</p>
      <p class="cc-big">{cross['distinct_top1']}<span class="cc-unit">/{cross['n_questions']} 서로 다른 1위</span></p>
      <p class="cc-text">질문마다 언급 1위(동률 포함)가 이렇게 바뀝니다: {esc(top1_txt)}. {esc(common_txt)}</p>
      <p class="cc-note">1위·상위 3위권은 질문별 최근 4주 언급 횟수 기준, 3위 동률은 모두 포함.</p>
      <p class="cc-src">원문: {_cc_q_src}</p>
    </article>"""
    # 4) 언급 순위 vs 실수령 순위 (30만 원)
    riser, faller = cross["riser"], cross["faller"]
    _riser_url = _entity_url(riser["slug"]) if riser and riser.get("slug") else None
    _faller_url = _entity_url(faller["slug"]) if faller and faller.get("slug") else None
    pend_txt = " · ".join(f"{x['name']}(언급 {x['tracked_rank']}위 · {x['q1_mentions']}/24회)"
                          for x in cross["pending_top"] if x["tracked_rank"] and x["tracked_rank"] <= 10)
    card_swap = ""
    if riser and faller:
        r_net = fmt_won(riser["net"]["min"]) if riser["net"]["min"] == riser["net"]["max"] else f"{fmt_won(riser['net']['min'])}~{fmt_won(riser['net']['max'])}"
        card_swap = f"""<article class="cross-card" data-reveal style="--reveal-delay:210ms">
      <p class="cc-kicker">04 · 언급 순위 vs 실수령 순위 ({fmt_won(cross['amount'])}원)</p>
      <div class="cc-swaps">
        <p class="cc-swap"><span class="cc-badge is-up">▲{riser['delta']}</span><span><strong>{esc(riser['name'])}</strong> · AI 언급 {riser['tracked_rank']}위 → 실수령 {riser['net_rank']}위 · {r_net}원</span></p>
        <p class="cc-swap"><span class="cc-badge is-down">▼{abs(faller['delta'])}</span><span><strong>{esc(faller['name'])}</strong> · AI 언급 {faller['tracked_rank']}위 → 실수령 {faller['net_rank']}위 · 수수료 {fee_range_text(faller['net']['fee_min'], faller['net']['fee_max'])}원 차감</span></p>
      </div>
      <p class="cc-text">추적 10곳 중 실수령을 계산할 수 있는 {cross['calculable_count']}곳을 보수적 최소 실수령으로 줄 세우면, AI가 가장 많이 추천한 민간 앱 {esc(faller['name'])}(언급 {faller['tracked_rank']}위)은 실수령 {faller['net_rank']}위로 내려앉습니다. {('요율이 공개되지 않아 계산할 수 없는 앱: ' + esc(pend_txt) + '.') if pend_txt else ''}</p>
      <p class="cc-note">질문 1 언급 순위(추적 10곳)와 수수료 차감 후 실수령 순위 비교 · 최고 실수령은 {esc(best_name(cross))}(공공) {fmt_won(cross['best_net'])}원.</p>
      <p class="cc-src">원문: {('<a class="cc-src-link" href="' + esc(_riser_url) + '" rel="noopener" target="_blank">' + esc(riser["name"]) + ' 원문 ↗</a>') if _riser_url else ''} · {('<a class="cc-src-link" href="' + esc(_faller_url) + '" rel="noopener" target="_blank">' + esc(faller["name"]) + ' 원문 ↗</a>') if _faller_url else ''} · <a class="cc-src-link" href="{esc(q1_url)}" rel="noopener" target="_blank">질문 1 원문 ↗</a></p>
    </article>"""
    # 질문×추적 앱 언급 행렬
    matrix_rows = []
    for mrow in sorted(cross["matrix"], key=lambda x: x["tracked_rank"]):
        cells = mrow["cells"]
        mx = max(cells) if cells else 0
        tds = "".join(
            f'<td class="xm-cell{" is-zero" if c == 0 else (" is-max" if c == mx and c > 0 else "")}">{c}</td>' for c in cells)
        total = sum(cells)
        tag = f'<span class="tag tag-{mrow["kind"]}">{TAG_TEXT.get(mrow["kind"], "")}</span>' if mrow["kind"] in TAG_TEXT else ""
        m_src = (f'<a class="xm-src" href="{esc(mrow["genrank_url"])}" rel="noopener" target="_blank">↗</a>'
                 if mrow.get("genrank_url") else "")
        matrix_rows.append(f'<tr><th scope="row">{mrow["tracked_rank"]}. {esc(mrow["name"])} {tag} {m_src}</th>{tds}<td class="xm-total">{total}</td></tr>')
    q_heads = "".join(
        f'<th scope="col"><a href="{esc(qv_by_slug.get(p["slug"], {}).get("genrank_url") or q1["genrank_url"])}" '
        f'rel="noopener" target="_blank">질문 {p["idx"]} 원문 ↗</a></th>' for p in pq)
    crossread_section = f"""<section class="section" id="crossread" aria-labelledby="cross-title">
  {bias_section}
  <div class="section-head" data-reveal>
    <p class="sec-no">06 · 교차 진단 — 질문·앱 교차 수치</p>
    <h2 id="cross-title">AI가 추천한 곳과, 돈이 남는 곳은 다릅니다.</h2>
    <p class="sec-desc">GenRank.com {esc(v["week_label"])}({esc(v["week"])}) 스냅샷 JSON에서 빌드 시점에 직접 계산한 값입니다. 질문 4개 · AI {n_ai}곳 · {cross['answers']}답과 언급 집계(cells_4w)에서만 나오며, 지어낸 수치는 없습니다.</p>
  </div>
  <div class="cross-grid">
    {card_nofree}
    {card_hhi}
    {card_shift}
    {card_swap}
  </div>
  <div class="xmatrix-wrap" data-reveal>
    <p class="xm-title">질문 4개 × 추적 앱 10곳 — 최근 4주 창 언급 횟수 (질문마다 24회 시도)</p>
    <div class="xmatrix-scroll" tabindex="0" role="region" aria-label="질문별 앱 언급 횟수 표 — 좌우로 스크롤할 수 있습니다">
      <table class="xmatrix">
        <thead><tr><th scope="col">앱 (질문 1 언급 순위)</th>{q_heads}<th scope="col">4질문 합</th></tr></thead>
        <tbody>{''.join(matrix_rows)}</tbody>
      </table>
    </div>
    <p class="cc-note">셀 값은 최근 4주 창 언급 횟수, 0은 이번 주 질문 답변에서 한 번도 언급되지 않음을 뜻합니다. · 출처: GenRank.com · 질문별 페이지: {' · '.join(f'<a href="q/{esc(p["slug"])}.html">질문 {p["idx"]}</a>' for p in pq)}</p>
  </div>
</section>"""

    # ---- 스토리 밴드 (왼쪽 제목 고정 + 오른쪽 카드) ----
    panel = v.get("panel") or []
    panel_lead = f'{panel[0]["name"]} {panel[0]["weight_percent"]}%' if panel else "패널 가중치"
    answers_per_q = dv.get("total") or 0
    per_model = answers_per_q // n_ai if n_ai and answers_per_q and answers_per_q % n_ai == 0 else 0
    window_trials = q1.get("window_trials") or 0
    pub_names = " · ".join(b["name"] for b in v["brands"] if b["kind"] == "public")
    priv_names = " · ".join(b["name"] for b in v["brands"] if b["kind"] == "private")
    priv_verified_bits = [f'{b["name"]} {fee_option_label(b.get("fee"))}' for b in v["brands"]
                          if b["kind"] == "private" and fee_status_of(b.get("fee")) in VERIFIED_STATUSES]
    priv_verified_txt = " · ".join(priv_verified_bits)
    priv_historical_bits = [f'{b["name"]} {fee_inline_label(b.get("fee"))}' for b in v["brands"]
                            if b["kind"] == "private" and fee_status_of(b.get("fee")) == REFERENCE_STATUS]
    priv_historical_txt = " · ".join(priv_historical_bits)
    priv_pending_names = " · ".join(b["name"] for b in v["brands"]
                                     if b["kind"] == "private" and fee_status_of(b.get("fee")) not in CALCULABLE_STATUSES)
    _priv_parts = []
    if priv_verified_txt:
        _priv_parts.append(f"{priv_verified_txt}: 각 사 공식 고객센터·약관에서 확인한 요율로 계산합니다")
    if priv_historical_txt:
        _priv_parts.append(f"{priv_historical_txt}: 2022년 공식 게시물의 참고 범위(현재 적용 여부 미확인 · 참고 시뮬레이션)로만 보여 줍니다")
    if priv_pending_names:
        _priv_parts.append(f"{priv_pending_names}: 공식 문서에 요율이 없어 ‘요율 확인 중’으로 둡니다")
    if _priv_parts:
        priv_fee_note = " ".join(_priv_parts) + "."
    else:
        priv_fee_note = "모두 각 사 공식 문서에서 확인한 요율로 계산합니다."
    tot = v["derived"].get("totals") or {}
    sample_caveat = (f"(이 측정 주 {tot.get('questions', 4)}질문 {tot.get('answers', 0)}답 소표본 · 정규식 집계)"
                     if tot else "(이 측정 주 소표본 · 정규식 집계)")
    totals_sentence = (f"질문 {tot.get('questions', 4)}개 {tot.get('answers', 0)}답 합계로는 {tot.get('fee_mentioned', 0)}답이 수수료를 말했습니다. {sample_caveat}"
                       if tot else "")
    cards = []
    cards.append(f"""<article class="story-card" data-reveal>
        <p class="story-step">01</p>
        <h3>AI {n_ai}곳이 {per_model}회씩, 질문마다 {answers_per_q}답</h3>
        <p class="story-text">GenRank.com 패널 {n_ai}곳이 질문마다 {per_model}번씩 답한 원문 {answers_per_q}개를 싣고, 점수는 최근 4주 창의 답 {window_trials}회에 패널 가중치를 곱해 냅니다. 가중치가 가장 큰 곳은 {esc(panel_lead)}입니다.</p>
        <p class="story-figure"><span data-count="{answers_per_q}">{answers_per_q}</span><span class="story-unit">답</span></p>
        <p class="story-src"><a href="{esc(q1_url)}" rel="noopener" target="_blank">질문 1 GenRank 원문 ↗</a></p>
      </article>""")
    cards.append(f"""<article class="story-card" data-reveal>
        <p class="story-step">02</p>
        <h3>{dv["fee_mentioned"]}답이 수수료를 말했습니다</h3>
        <p class="story-text">질문 「{esc(q1["text"])}」의 {esc(v["week_label"])} 답변 {dv["total"]}개에서 ‘수수료 · 성공보수 · 수수료율 · %’가 나온 답을 셌습니다. ‘수수료가 없습니다’처럼 수수료가 없다고 말한 표현은 빼고 셉니다. ‘무료 · 공짜 · 수수료 없 · 0원’을 말한 답은 {dv["free_mentioned"]}개(동시 {dv.get("both_mentioned", 0)} · 무료만 {dv.get("free_only", 0)})이고, 수수료를 말한 답 중 무료를 함께 말한 답은 {dv.get("both_mentioned", 0)}개, 수수료만 말한 답은 {dv.get("fee_only", 0)}개입니다. {seed_chip(seed)}</p>
        <p class="mention-head">4질문 {tot.get('answers', 0)}답 합계 — 핵심 수치</p>
        {mention_breakdown_html(tot) if tot else ''}
        <p class="story-text story-caveat">{esc(totals_sentence)}</p>
        <p class="story-figure"><span data-count="{dv["fee_mentioned"]}">{dv["fee_mentioned"]}</span><span class="story-unit"> / {dv["total"]}답</span></p>
        <p class="story-src"><a href="{esc(q1_url)}" rel="noopener" target="_blank">질문 1 GenRank 원문 ↗</a> · <a href="fees.html">수수료 근거표 →</a></p>
      </article>""")
    cards.append(f"""<article class="story-card" data-reveal>
        <p class="story-step">03</p>
        <h3>공공 {n_pub}곳과 민간 {n_priv}곳</h3>
        <p class="story-text">공공 앱 {n_pub}곳은 {esc(pub_names)} — 국세청과 행정안전부가 직접 운영합니다. 공식 문서가 무료를 명시한 경우에만 ‘수수료 0원(공식 무료 안내)’으로 표기하고, 별도 이용료 안내만 확인하고 무료 명시 문서는 확인하지 못한 경우 ‘공공 직접 서비스 · 별도 이용료 안내 확인되지 않음’으로 표기합니다. 민간 앱 {n_priv}곳은 {esc(priv_names)} — {esc(priv_fee_note)}</p>
        <p class="story-src"><a href="{esc(_entity_url('sontax-app'))}" rel="noopener" target="_blank">손택스 앱 원문 ↗</a> · <a href="{esc(_entity_url('samjjomsam'))}" rel="noopener" target="_blank">삼쩜삼 원문 ↗</a> · <a href="fees.html">수수료 근거표 →</a></p>
      </article>""")
    if st:
        cards.append(f"""<article class="story-card" data-reveal>
        <p class="story-step">04</p>
        <h3>{st["weeks"]}주 연속 같은 1·2·3위</h3>
        <p class="story-text">{esc(" · ".join(st["top3"]))}가 {esc(st["from_week"])}부터 {st["weeks"]}주 연속 같은 자리입니다.</p>
        <p class="story-figure"><span data-count="{st["weeks"]}">{st["weeks"]}</span><span class="story-unit">주</span></p>
        <p class="story-src"><a href="{esc(v["category"]["genrank_url"])}" rel="noopener" target="_blank">카테고리 순위 GenRank 원문 ↗</a></p>
      </article>""")
    story_band = f"""<section class="band-full band-story" id="story" aria-labelledby="story-title">
  <div class="band-in story-layout">
    <div class="story-head" data-reveal>
      <p class="sec-no">07 · 읽는 순서</p>
      <h2 id="story-title">왜 1위를<br>무료라고 했을까.</h2>
      <p class="sec-desc">AI {n_ai}곳이 답한 방식과, 그 안에서 수수료가 나온 횟수를 그대로 셌습니다.</p>
    </div>
    <div class="story-cards">
      {"".join(cards)}
    </div>
  </div>
</section>"""

    # ---- 순위 무대 (스크롤에 따라 자라는 가로 막대) ----
    strip = []
    for r in q1["rows"]:
        cls = "s-public" if r.get("kind") == "public" else ("s-private" if r.get("kind") == "private" else "s-none")
        strip.append(f'<span class="strip-cell {cls}">{r["rank"]}</span>')
    pub_ranks = "·".join(str(r["rank"]) for r in q1["rows"] if r.get("kind") == "public")
    priv_ranks = "·".join(str(r["rank"]) for r in q1["rows"] if r.get("kind") == "private")
    n_rows = len(q1["rows"])
    strip_label = f"정렬 자리 1번부터 {n_rows}번까지 — 공공 {pub_ranks}번, 민간 {priv_ranks}번" if q1["rows"] else "순위 없음"
    window_trials = q1.get("window_trials") or 0
    if q1.get("scores_missing"):
        ledger_caption = (f"공개 확인 점수가 없는 측정 주라 언급한 답의 수(cells_4w)가 많은 순서로 정렬했습니다. 언급 수가 같으면 공동 선두로 적고, 나열 자리 번호는 카테고리 순위 기준 정렬 위치입니다. "
                          f"‘n/{window_trials}회’는 최근 4주 창에서 AI {n_ai}곳이 답한 {window_trials}회 시도 중 그 앱을 언급한 횟수입니다. "
                          f"질문별 점수는 제공되지 않습니다.")
        rank_desc = (f'질문 「{q1["text"]}」의 {v["week_label"]} 최근 4주 언급 집계 순위입니다. '
                     + (tie_sentence + ' ' if tie_sentence else '')
                     + '공공·민간으로 걸러 볼 수 있습니다.')
    else:
        ledger_caption = (f"점수는 GenRank.com 점수(가중 합)이고 ±는 표준편차입니다. "
                          f"‘n/{window_trials}회’는 최근 4주 창에서 AI {n_ai}곳이 답한 {window_trials}회 시도 중 그 앱을 언급한 횟수입니다.")
        rank_desc = f'질문 「{q1["text"]}」의 {v["week_label"]} 순위입니다. 1위는 손택스 앱, 2위는 삼쩜삼입니다. 공공·민간으로 걸러 볼 수 있습니다.'

    ranking_section = f"""<section class="section" id="ranking" aria-labelledby="rank-title">
  <div class="rank-stage" data-reveal>{hero_stage}</div>
  <div class="ranking-wrap">
    <div class="rank-side">
      <div class="section-head" data-reveal>
        <p class="sec-no">08 · 순위</p>
        <h2 id="rank-title">AI {n_ai}곳이 언급한 환급 조회 앱 {n_rows}곳</h2>
        <p class="sec-desc">{esc(rank_desc)}</p>
      </div>
      <div class="strip-wrap" data-reveal style="--reveal-delay:70ms">
        <p class="strip-title">정렬 자리 1–{n_rows} · 운영 주체</p>
        <div class="strip" role="img" aria-label="{esc(strip_label)}">{"".join(strip)}</div>
        <p class="strip-legend"><span class="lg-dot lg-public" aria-hidden="true"></span>공공 — 별도 이용료 안내 확인되지 않음
          <span class="lg-dot lg-private" aria-hidden="true"></span>민간 — 요율은 공식 문서 기준</p>
      </div>
      <div class="filter" role="group" aria-label="운영 주체로 거르기" data-reveal style="--reveal-delay:130ms">
        <button type="button" class="chip is-on" data-filter="all" aria-pressed="true">전체 {n_rows}</button>
        <button type="button" class="chip" data-filter="public" aria-pressed="false">공공 직접 서비스 {sum(1 for r in q1["rows"] if r.get("kind") == "public")}</button>
        <button type="button" class="chip" data-filter="private" aria-pressed="false">민간 앱 {sum(1 for r in q1["rows"] if r.get("kind") == "private")}</button>
      </div>
      <div class="app-search" data-reveal style="--reveal-delay:170ms">
        <label for="app-search">앱 이름으로 찾기</label>
        <div class="app-search-row">
          <input id="app-search" type="search" placeholder="예: 손택스, 토스인컴" autocomplete="off" spellcheck="false" aria-controls="rank-ledger">
          <button type="button" class="btn-mini" id="app-search-clear">지우기</button>
        </div>
        <p class="search-empty" id="search-empty" role="status" aria-live="polite" hidden>해당하는 앱이 없습니다 — 검색어를 지우면 전체 {n_rows}곳이 다시 보입니다.</p>
      </div>
    </div>
    <div class="rank-main">
      {ledger_html(q1["rows"], "", "app/", id="rank-ledger")}
      <p class="ledger-caption">{esc(ledger_caption)}</p>
      {source_line(v, q1["genrank_url"], [' · <a href="c/software-finance-tax.html">카테고리 페이지</a>'])}
    </div>
  </div>
  <p class="week-rule-foot">{esc(v["week_label"])}는 {esc(v.get("week_range", ""))} (일요일 시작) GenRank 자체 주간 측정 라벨입니다. {esc(v.get("week_number_rule", ""))}</p>
</section>"""

    # ---- 질문 목록 ----
    q_items = []
    for i, q in enumerate(v["questions"], start=1):
        top3 = ", ".join(r["name"] for r in q["rows"][:3]) if q["rows"] else "순위 준비 중"
        extra = f'{q["derived"]["fee_mentioned"]}/{q["derived"]["total"]}답' if q["derived"]["total"] else "답변 준비 중"
        q_items.append(
            f'<li class="idx-item" data-reveal style="--reveal-delay:{min(i - 1, 6) * 55}ms"><a class="idx-link" href="q/{esc(q["slug"])}.html">'
            f'<span class="idx">{i:02d}</span>'
            f'<span class="idx-main"><strong>{esc(q["text"])}</strong>'
            f'<small>상위 3 · {esc(top3)} · 수수료 언급 {extra} {esc(sample_caveat)}{" " + seed_chip(seed) if seed else ""}</small></span>'
            f'<span class="idx-go" aria-hidden="true">→</span></a>'
            f'<p class="idx-src"><a href="{esc(q["genrank_url"])}" rel="noopener" target="_blank">GenRank 질문 {i} 원문 페이지 ↗</a></p></li>')
    questions_section = f"""<section class="section" id="questions" aria-labelledby="q-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">09 · 질문</p>
    <h2 id="q-title">GenRank 질문 {len(v["questions"])}개</h2>
    <p class="sec-desc">카테고리 「{esc(v["category"]["name_ko"])}」의 질문마다 AI {n_ai}곳이 {per_model}회씩 답한 {answers_per_q}답을 모았습니다. 질문 페이지에서 순위와 답변 원문을 함께 볼 수 있습니다. 수수료 언급 집계는 정규식으로 센 소표본 값입니다.</p>
  </div>
  <ol class="index-list">{"".join(q_items)}</ol>
</section>"""

    # ---- 수수료 요약 ----
    priv_fact_bits = []
    if priv_verified_txt:
        priv_fact_bits.append(priv_verified_txt)
    if priv_historical_txt:
        priv_fact_bits.append(priv_historical_txt + " (2022년 공식 게시물 · 현재 적용 여부 미확인 · 참고 시뮬레이션)")
    if priv_pending_names:
        priv_fact_bits.append(priv_pending_names + " 요율 확인 중")
    priv_fact = " · ".join(priv_fact_bits)
    n_pub_official_all = sum(1 for b in v["brands"] if b["kind"] == "public"
                              and public_basis_level(b.get("fee")) == PUBLIC_BASIS_OFFICIAL)
    n_pub_no_notice_all = n_pub - n_pub_official_all
    if n_pub_official_all == n_pub and n_pub:
        pub_basis_summary = "수수료 0원(공식 무료 안내)"
    elif n_pub_no_notice_all == n_pub and n_pub:
        pub_basis_summary = "공공 직접 서비스 · 별도 이용료 안내 확인되지 않음"
    else:
        pub_basis_summary = f"수수료 0원(공식 무료 안내) {n_pub_official_all}곳 · 공공 직접 서비스 · 별도 이용료 안내 확인되지 않음 {n_pub_no_notice_all}곳"
    fees_section = f"""<section class="section" id="fees" aria-labelledby="fees-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">10 · 수수료</p>
    <h2 id="fees-title">수수료는 어디까지 확인했나</h2>
    <p class="sec-desc">공공 앱 {n_pub}곳은 국세청·행정안전부가 직접 운영하는 공개 서비스입니다. 공식 문서가 무료를 명시한 경우에만 ‘수수료 0원(공식 무료 안내)’으로 표기하고, 별도 이용료 안내만 확인하고 무료 명시 문서는 확인하지 못한 경우 ‘공공 직접 서비스 · 별도 이용료 안내 확인되지 않음’으로 표기합니다. 민간 앱 {n_priv}곳은 {esc(priv_fee_note)}</p>
  </div>
  <dl class="fact-rows" data-reveal-group>
    <div class="fact-row" data-reveal><dt>공공 앱 {n_pub}곳</dt><dd>{esc(pub_basis_summary)} · {esc(pub_names)}</dd></div>
    <div class="fact-row" data-reveal style="--reveal-delay:70ms"><dt>민간 앱 {n_priv}곳</dt><dd>{esc(priv_fact)}</dd></div>
    <div class="fact-row" data-reveal style="--reveal-delay:140ms"><dt>부가세</dt><dd>부가세 별도로 공식 문서에 적힌 앱만 요율에 10%를 더하고, 부가세 포함 여부가 확인되지 않은 앱은 추가 가산 없이 ‘부가세 포함 여부 미확인’으로 표시합니다.</dd></div>
  </dl>
  <p class="more-link" data-reveal><a href="fees.html">수수료 근거표 전체 보기 →</a></p>
</section>"""

    print_sheet = f"""<section class="print-sheet" id="print-sheet" aria-label="인쇄용 환급 준비 체크리스트">
  <p class="ps-kicker">환급 그대로 · 환급금 사전 검수 영수증</p>
  <h2 class="ps-title">환급금 사전 검수 영수증</h2>
  <p class="ps-when">GenRank.com {esc(v["week_label"])} ({esc(v["week"])}) · 방법론 v{esc(v["methodology_version"])} · 지금 화면의 조건으로 계산</p>
  <table class="ps-table">
    <tbody>
      <tr><th scope="row">내가 받을 환급금</th><td id="ps-amount">300,000원</td></tr>
      <tr><th scope="row">쓰려던 앱</th><td id="ps-app">삼쩜삼</td></tr>
      <tr><th scope="row">AI 언급 순위 · 답변 평균 순번</th><td id="ps-obs">2위 · 3.7번째</td></tr>
      <tr><th scope="row">예상 수수료</th><td id="ps-fee">30,000~60,000원</td></tr>
      <tr><th scope="row">예상 실수령</th><td id="ps-net">240,000~270,000원</td></tr>
      <tr><th scope="row">공공 경로 전환 시 차액</th><td id="ps-gap">30,000~60,000원</td></tr>
      <tr><th scope="row">분기 판정</th><td id="ps-verdict">{esc(diag0['verdict'])} {esc(diag0['advice'])}</td></tr>
    </tbody>
  </table>
  <p class="ps-note">수수료·실수령은 각 사 공식 약관에서 확인한 요율(data/fees.json)로 계산했고, AI 언급 순위·답변 평균 순번과 1번 자리 의석(공공 {slots['public']}석 · 민간 {slots['private']}석)은 GenRank API 응답에서 빌드 시점에 계산했습니다. 이 문서는 세무 조언이 아니며 실제 금액은 결제 화면과 약관에서 확인하세요.</p>
  <h3 class="ps-h3">실행 체크리스트</h3>
  <ul class="ps-steps" id="ps-steps">
    <li>1. 준비물 확인 (약 3분) · 간편인증 또는 공동인증서, 환급받을 계좌, 소득·공제 자료</li>
    <li>2. 경로 이동 (약 5분) · 국세청 홈택스·손택스에서 환급 조회·신고 열기 (https://www.hometax.go.kr/)</li>
    <li>3. 알림·저장 (약 2분) · 5월 신고 시즌 알림(.ics)을 캘린더에 넣고 결과 저장</li>
  </ul>
  <p class="ps-src">출처: GenRank.com · 질문 1 <span id="ps-q1">{esc(q1["genrank_url"])}</span> · 조건 링크 <span id="ps-url"></span></p>
</section>"""

    body = (hero + switch_plan + fee_calc_section + slot_section + moves_section + insight_band + simulator_band
            + crossread_section + story_band + ranking_section + questions_section + fees_section + print_sheet)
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
    n_ai = len(v["models"])
    q_total = dv.get("total") or 0
    per_model = q_total // n_ai if n_ai and q_total and q_total % n_ai == 0 else 0
    window_trials = q.get("window_trials") or 0
    _tot = v["derived"].get("totals") or {}
    sample_caveat = (f"(이 측정 주 {_tot.get('questions', 4)}질문 {_tot.get('answers', 0)}답 소표본 · 정규식 집계)"
                     if _tot else "(이 측정 주 소표본 · 정규식 집계)")
    _rows = q.get("rows") or []
    _top_m = max((r.get("mentions") or 0 for r in _rows), default=0)
    _tied = [r for r in _rows if r.get("leader")]
    tie_line = ""
    if _tied:
        tie_line = f"{'·'.join(r['name'] for r in _tied[:4])} 각 {_top_m}/{window_trials}회 {_tied[0]['leader']}"
        if len(_tied) > 1:
            tie_line += (" — 나열 순서만 " + " · ".join(f"{r['name']} {r.get('sort_label', '')}".strip() for r in _tied[:4]))

    parts = []
    # breadcrumb
    parts.append(f'<nav class="crumbs" aria-label="위치"><a href="{rel}index.html">계산기</a>'
                 f'<span aria-hidden="true">›</span><a href="{rel}c/software-finance-tax.html">{esc(v["category"]["name_ko"])}</a>'
                 f'<span aria-hidden="true">›</span><span aria-current="page">질문</span></nav>')
    parts.append(f"""<header class="page-head">
  <p class="overline">GenRank 질문 · {esc(v["week_label"])}</p>
  <h1>{esc(q["text"])}</h1>
  <p class="page-meta">질문 <code>{esc(q["slug"])}</code> · 상태 {esc(status_ko)} · AI {n_ai}곳 × {per_model}회 = 최대 {q_total}답</p>
  {source_line(v, q["genrank_url"])}
</header>""")

    if status != "active":
        rb = q.get("replaced_by")
        rb_html = ""
        if rb:
            rb_html = f' 후속 질문: <a href="{rel}q/{esc(rb)}.html">{esc(rb)}</a>'
        parts.append(f'<div class="notice-box" role="note"><strong>종료된 질문입니다.</strong> '
                     f'이 질문은 측정이 끝났습니다.{rb_html} 아래 수치는 마지막 측정 주 기준입니다.</div>')

    # 요약 — 옵시디언 다크 밴드
    parts.append(f"""<section class="band-full band-dark q-facts" aria-label="질문 요약">
  <div class="band-in">
    <div class="dark-stats">
      <div class="dark-stat" data-reveal>
        <p class="dark-k">수수료를 말한 답</p>
        <p class="dark-big"><span data-count="{dv["fee_mentioned"]}">{dv["fee_mentioned"]}</span><span class="dark-of"> / {dv["total"]}답</span> {seed_chip(seed)}</p>
        <p class="dark-sub">무료를 함께 말한 답 {dv.get("both_mentioned", 0)}답 · 수수료만 말한 답 {dv.get("fee_only", 0)}답 · {esc(sample_caveat)}</p>
      </div>
      <div class="dark-stat" data-reveal style="--reveal-delay:100ms">
        <p class="dark-k">무료를 말한 답</p>
        <p class="dark-big"><span data-count="{dv["free_mentioned"]}">{dv["free_mentioned"]}</span><span class="dark-of"> / {dv["total"]}답</span> {seed_chip(seed)}</p>
        <p class="dark-sub">수수료와 동시 {dv.get("both_mentioned", 0)}답 · 무료만 {dv.get("free_only", 0)}답 · 부정 표현만 {dv.get("negated_only", 0)}답</p>
      </div>
      <div class="dark-stat" data-reveal style="--reveal-delay:200ms">
        <p class="dark-k">답하는 AI 서피스</p>
        <p class="dark-big">{n_ai}<span class="dark-of">곳 × {per_model}회</span></p>
      </div>
    </div>
    <div class="mention-breakdown mention-breakdown-dark">
      <p class="mention-head">이 질문 {dv["total"]}답 — 핵심 수치</p>
      {mention_breakdown_html(dv)}
    </div>
    <p class="fact-note fact-note-dark">플래그 정의: ‘수수료 언급’은 원문에서 ‘수수료가 없습니다 · 수수료 없이’처럼 수수료가 없다고 말한 표현(부정 표현)을 지운 뒤 ‘수수료 · 성공보수 · 수수료율 · %’가 남는 답, ‘무료 언급’은 ‘무료 · 공짜 · 수수료 없 · 0원’이 나온 답, ‘부정 표현만’은 부정 표현이어서 수수료 언급에서 빠진 답입니다. 세 플래그는 서로 독립이며 중복을 허용합니다. 동시·수수료만·무료만·둘 다 아님 네 집합은 상호 배타이고 합이 전체 답변 수와 같습니다. <a href="{rel}about.html#rules">집계 규칙과 예시</a></p>
  </div>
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
        rank_desc = f'{esc(v["week_label"])} · GenRank.com 점수 · ‘n/{window_trials}회’는 언급한 답의 수입니다.'
    elif q.get("scores_missing"):
        _cat_top = [c for c in v["category_ranking"][:2] if c.get("score") is not None]
        _cat_names = "·".join(c["name"] for c in _cat_top)
        _cat_scores = "과 ".join(f'{fmt1(c["score"])}점' for c in _cat_top)
        _cat_sentence = (f'{_cat_names}의 카테고리 점수 — {_cat_scores}은 질문별 점수가 아니라 카테고리 점수입니다.'
                         if _cat_top else "")
        rank_desc = (f'{esc(v["week_label"])} · 최근 4주 언급 집계(cells_4w) 기준 정렬입니다. '
                     + (f'{esc(tie_line)}. ' if tie_line else '')
                     + f'질문별 점수는 제공되지 않습니다 — {esc(_cat_sentence)} '
                     + f'‘n/{window_trials}회’는 최근 4주 창에서 그 앱을 언급한 횟수입니다. 언급 수가 같으면 공동 선두로 적고, 나열 자리 번호는 카테고리 순위 기준 정렬 위치입니다.')
    else:
        rank_desc = f'{esc(v["week_label"])} · 공개 페이지에서 확인한 상위 {len(q["rows"])}개 이름입니다. 점수·언급 수는 API 연결 후 표시합니다.'
    parts.append(f"""<section class="section" aria-labelledby="q-rank-title">
  <div class="section-head" data-reveal>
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
    q_anchor = q["genrank_url"] + "#model-answers"
    rows_html = "".join(
        f'<tr><th scope="row">{esc(m["name"])}</th><td>{fmt_weight(m.get("weight"))}</td>'
        f'<td>{m.get("answers", 0)}</td><td>{m.get("fee_mentioned", 0)}</td><td>{m.get("free_mentioned", 0)}</td>'
        f'<td><a class="src-mini" href="{esc(q_anchor)}" rel="noopener" target="_blank" '
        f'aria-label="GenRank 질문 원문 AI별 답변에서 {esc(m["name"])} 보기">원문 ↗</a></td></tr>'
        for m in bm)
    parts.append(f"""<section class="section" aria-labelledby="q-ai-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">02</p>
    <h2 id="q-ai-title">AI 서피스별 답변 {seed_chip(seed)}</h2>
    <p class="sec-desc">GenRank.com 패널 {n_ai}곳이 질문마다 {per_model}회씩 답합니다. 가중치는 GenRank.com {esc(v["week_label"])} 패널 값입니다.</p>
  </div>
  <div class="table-wrap" data-reveal>
  <table class="data-table">
    <thead><tr><th scope="col">AI 서피스</th><th scope="col">가중치</th><th scope="col">답변</th><th scope="col">수수료 언급</th><th scope="col">무료 언급</th><th scope="col">GenRank 원문</th></tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
  </div>
  <p class="table-note">답변·언급 수는 {('시드 답변에서 센 값입니다.' if seed else 'API 원문에서 정규식으로 센 값입니다.')} {esc(sample_caveat)} ‘수수료 언급’과 ‘무료 언급’은 독립 이진 플래그라 한 답이 두 열에 동시에 셀 수 있습니다(이 질문 동시 {dv.get('both_mentioned', 0)}답).</p>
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
        g_idx = 0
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
                if r.get("fee_negated_only"):
                    badges += '<span class="mark-tag mark-neg">부정 표현만 · 수수료 언급 제외</span>'
                text_html = highlight_text(r["text"], [r.get("fee_snippet"), r.get("free_snippet")])
                li.append(f'<li class="answer"><p class="a-meta">{esc(name_of.get(mid, mid))} · {j}번째 답 {badges}</p>'
                          f'<p class="a-text">{text_html}</p></li>')
            open_attr = " open" if first_open else ""
            first_open = False
            answers_html.append(
                f'<details class="answer-group" data-reveal style="--reveal-delay:{min(g_idx, 5) * 55}ms"{open_attr}><summary><span class="ag-name">{esc(name_of.get(mid, mid))}</span>'
                f'<span class="ag-meta">{len(rs)}답 · 수수료 언급 {k}</span></summary>'
                f'<ol class="answers">{"".join(li)}</ol></details>')
            g_idx += 1
    answer_note = ("시드 예시 답변입니다 — GENRANK_API_KEY 연결 빌드에서 실제 API 원문으로 대체됩니다."
                   if seed else "GenRank.com API의 responses[].response_text 원문을 그대로 싣고, 수수료·무료 문장에 표시를 했습니다.")
    parts.append(f"""<section class="section" aria-labelledby="q-ans-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">03</p>
    <h2 id="q-ans-title">{q_total}답 원문</h2>
    <p class="sec-desc">{answer_note}</p>
  </div>
  <div class="answer-groups">{"".join(answers_html)}</div>
</section>""")
    return "".join(parts)


# --------------------------------------------------------------------------- 앱(브랜드) 페이지
def brand_body(v, b) -> str:
    rel = "../"
    fee = b.get("fee") or {}
    cat_row = b.get("category_rank")
    kind = b["kind"]
    kind_label = fee_kind_label(b)

    meta_bits = []
    if b.get("operator"):
        meta_bits.append(esc(b["operator"]))
    meta_bits.append(kind_label)
    _q1_meta = b.get("q1") or {}
    if _q1_meta.get("mention_label"):
        meta_bits.append(f'최근 4주 언급 {_q1_meta["mention_label"]}')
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
        bits = []
        if a.get("mention_label"):
            bits.append(f'최근 4주 언급 {a["mention_label"]}')
        elif a.get("rank"):
            bits.append(f'정렬 {a["rank"]}번째')
        if a.get("leader") == "공동 선두" and a.get("sort_label"):
            bits.append(a["sort_label"])
        if a.get("score") is not None:
            s = f'점수 {fmt1(a["score"])}'
            if a.get("stdev") is not None:
                s += f' ±{fmt1(a["stdev"])}'
            bits.append(s)
        if not a.get("complete") and not any(x.startswith("최근 4주 언급") for x in bits):
            bits.append("이름만 확인")
        _gq = next((qq.get("genrank_url") for qq in v["questions"] if qq["slug"] == a["slug"]), None)
        _gq_html = (f' <a class="src-mini" href="{esc(_gq)}" rel="noopener" target="_blank" '
                    f'aria-label="{esc(a["text"])} GenRank 원문 페이지">원문 ↗</a>') if _gq else ""
        rows.append(f'<div class="fact-row"><dt><a href="{rel}q/{esc(a["slug"])}.html">「{esc(a["text"])}」</a>{_gq_html}</dt>'
                    f'<dd>{esc(" · ".join(bits))}</dd></div>')
    if rows:
        pos_html = f'<dl class="fact-rows" data-reveal>{"".join(rows)}</dl>'
    else:
        pos_html = '<p class="empty-note">확인된 질문 순위에 이 앱이 아직 없습니다.</p>'
    parts.append(f"""<section class="section" aria-labelledby="b-pos-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">01</p>
    <h2 id="b-pos-title">AI 추천에서의 자리</h2>
    <p class="sec-desc">이 앱이 나온 질문과 최근 4주 언급 수입니다. 언급 수가 같으면 공동 선두로 적고, 나열 순서는 카테고리 순위 기준 정렬입니다. 질문별 점수는 제공되지 않습니다.</p>
  </div>
  {pos_html}
  {source_line(v, q_first_url(v))}
</section>""")

    # 수수료 — 옵시디언 다크 밴드
    status = fee_status_of(fee)
    extra_html = ""
    rel_note = fee.get("relation_note")
    rel_html = (f'<p class="fee-evidence">서비스 관계: <strong>{esc(rel_note)}</strong> — 토스와 토스인컴은 별개 서비스가 아니라 토스 브랜드와 운영사(토스인컴)의 관계입니다.</p>'
                if rel_note else "")
    vat_line = ""
    if status != "public_free" and status != "needs_verification" and fee.get("vat_separate") is None:
        vat_line = '<p class="fee-evidence">부가세: 부가세 포함 여부 미확인(공식 문서에 표기 없음 · 추가 가산 없음)</p>'
    if status == "public_free":
        if public_basis_level(fee) == PUBLIC_BASIS_OFFICIAL:
            fee_big = "수수료 0원"
            fee_head = "공식 무료 안내"
        else:
            fee_big = "공공 직접 서비스"
            fee_head = "별도 이용료 안내 확인되지 않음"
        fee_sub = fee.get("basis") or (b.get("operator") or "") + " 공개 서비스"
        if fee.get("basis_scope"):
            extra_html = f'<p class="fee-evidence">판단 범위: {esc(fee.get("basis_scope"))}</p>'
        ev_link = (f'<p class="fee-evidence">공식 페이지: {fee_sources_html(fee)} · 확인일 {esc(fee.get("checked_at") or "확인 전")}</p>')
    elif status == REFERENCE_STATUS:
        fee_big = fee.get("fee_rate_display") or f'{fee.get("fee_rate_min_percent")}~{fee.get("fee_rate_max_percent")}%'
        fee_head = fee_reference_label(fee)
        fee_sub = fee.get("fee_rate_basis") or ""
        conds = fee.get("conditions") or []
        extra_html = '<ul class="rule-list fee-conditions">' + "".join(f'<li>{esc(c)}</li>' for c in conds) + '</ul>' if conds else ""
        if fee.get("discrepancies"):
            extra_html += ('<p class="fee-evidence">문서 간 차이: '
                           + esc(" · ".join(fee["discrepancies"])) + '</p>')
        pub = fee.get("published_or_effective_date") or "미확인"
        ev_link = (f'<p class="fee-evidence">출처: {fee_sources_html(fee)} · 확인일 {esc(fee.get("checked_at") or "확인 전")} '
                   f'· 원문 게시 시점 {esc(pub)}</p>')
    elif status in VERIFIED_STATUSES:
        if status == "verified_range":
            fee_big = fee.get("fee_rate_display") or f'{fee.get("fee_rate_min_percent")}~{fee.get("fee_rate_max_percent")}%'
            fee_head = '공식 문서 확인 요율'
            if fee.get("fixed_fee_threshold_krw"):
                fee_head += f' · 예상 환급액 {fmt_krw_short(fee.get("fixed_fee_threshold_krw"))} 이상 고정 수수료 적용 가능(정액 비공개) — 계산 보류'
        else:
            fee_big = f'{fee.get("fee_rate_percent")}%'
            if fee.get("vat_separate") is True:
                fee_head = f'부가세 별도 · 부가세 포함 {round(float(fee.get("fee_rate_percent")) * 1.1, 2):g}%'
            else:
                fee_head = '단일 요율'
        fee_sub = fee.get("fee_rate_basis") or fee.get("basis") or ""
        conds = fee.get("conditions") or []
        extra_html = '<ul class="rule-list fee-conditions">' + "".join(f'<li>{esc(c)}</li>' for c in conds) + '</ul>' if conds else ""
        if fee.get("discrepancies"):
            extra_html += ('<p class="fee-evidence">문서 간 차이: '
                           + esc(" · ".join(fee["discrepancies"])) + '</p>')
        ev_link = (f'<p class="fee-evidence">출처: {fee_sources_html(fee)} · 확인일 {esc(fee.get("checked_at") or "확인 전")}</p>')
    else:
        fee_big = "확인 중"
        fee_head = "수수료율 확인 중"
        fee_sub = "민간 앱 · 공식 문서에서 요율 미확인"
        ev_link = ""
        if fee.get("evidence_url"):
            ev_link = (f'<p class="fee-evidence">확인한 페이지: <a href="{esc(fee["evidence_url"])}" rel="noopener" target="_blank">'
                       f'{esc(fee.get("evidence_title") or fee["evidence_url"])}</a> · 확인일 {esc(fee.get("checked_at") or "확인 전")}</p>')
        lp = fee.get("linked_provider")
        if lp:
            extra_html = (f'<p class="fee-evidence">연결 서비스 {esc(lp.get("name"))} — {esc(lp.get("relation"))}. '
                           f'SAVETAX 약관 요율: {esc(lp.get("fee_rate_display"))}. {esc(lp.get("note"))} '
                           f'<a href="{esc(lp.get("evidence_url") or (lp.get("sources") or [{}])[0].get("url", ""))}" rel="noopener" target="_blank">{esc(lp.get("evidence_title") or "SAVETAX 이용약관")}</a>'
                           f' · 확인일 {esc(lp.get("checked_at") or "확인 전")}</p>')
    fee_line_sub = f"{fee_head} · {fee_sub}" if fee_sub else fee_head
    parts.append(f"""<section class="band-full band-dark fee-band" id="fee" aria-labelledby="b-fee-title">
  <div class="band-in fee-band-grid">
    <div class="fee-band-head" data-reveal>
      <p class="sec-no sec-no-dark">02 · 수수료</p>
      <h2 id="b-fee-title" class="fee-band-title">수수료</h2>
      <p class="fee-headline fee-headline-dark">{esc(fee_big)}<span class="fee-headline-sub">{esc(fee_line_sub)}</span></p>
    </div>
    <div class="fee-band-body" data-reveal style="--reveal-delay:120ms">
{rel_html}
      <p class="fee-note fee-note-dark">{esc(fee.get("verification_note", ""))}</p>
{extra_html}
{vat_line}
{ev_link}
      <p class="fee-evidence fee-estimate">{esc(ESTIMATION_NOTICE)}</p>
      <p class="more-link more-link-dark"><a href="{rel}fees.html">수수료 근거표에서 보기 →</a></p>
    </div>
  </div>
</section>""")

    # AI별 언급
    if b.get("per_model"):
        q1_anchor = q_first_url(v) + "#model-answers"
        pm_rows = "".join(
            f'<tr><th scope="row">{esc(m["name"])}</th><td>{m.get("trials")}</td><td>{m.get("mentions")}</td>'
            f'<td><a class="src-mini" href="{esc(q1_anchor)}" rel="noopener" target="_blank" '
            f'aria-label="GenRank 질문 1 원문 AI별 답변에서 {esc(m["name"])} 보기">원문 ↗</a></td></tr>'
            for m in b["per_model"])
        win = v.get("q1_window") or {}
        win_txt = (f'{win["from_week"]} ~ {win["to_week"]} 4주 창' if win.get("from_week") and win.get("to_week") else "4주 창")
        pm = f"""<section class="section" aria-labelledby="b-pm-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">03</p>
    <h2 id="b-pm-title">AI 서피스별 언급 {seed_chip(v["source"] == "seed")}</h2>
    <p class="sec-desc">질문 「{esc(next(q["text"] for q in v["questions"] if q["slug"] == v["primary_question_slug"]))}」의 {esc(win_txt)} 셀입니다.</p>
  </div>
  <div class="table-wrap" data-reveal>
  <table class="data-table data-table-narrow">
    <thead><tr><th scope="col">AI 서피스</th><th scope="col">시도</th><th scope="col">언급</th><th scope="col">GenRank 원문</th></tr></thead>
    <tbody>{pm_rows}</tbody>
  </table>
  </div>
  <p class="table-note">{('시드 셀 값입니다.' if v["source"] == "seed" else 'GenRank.com API cells_4w 값입니다(4주 창 4회 시도 × AI 6곳 = 24회).')}</p>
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
    parts = []
    parts.append(f'<nav class="crumbs" aria-label="위치"><a href="{rel}index.html">계산기</a>'
                 f'<span aria-hidden="true">›</span><span aria-current="page">{esc(c["name_ko"])}</span></nav>')
    parts.append(f"""<header class="page-head">
  <p class="overline">카테고리 · {esc(c["key"])}</p>
  <h1>{esc(c["name_ko"])}</h1>
  <p class="page-meta">질문 {c["questions"]}개 · 브랜드 {v["category_total"] or c["brands"]}곳 · {esc(v["week_label"])} · 방법론 v{esc(v["methodology_version"])}</p>
  {source_line(v, c["genrank_url"])}
</header>""")

    # 상위 3 + 연속 기록 — 옵시디언 다크 밴드
    st = v.get("streak")
    top3 = v["category_ranking"][:3]
    tiles = []
    for i, r in enumerate(top3):
        kind = r.get("kind")
        tag = f'<span class="tag tag-{kind}">{TAG_TEXT[kind]}</span>' if kind in TAG_TEXT else ""
        if r.get("score") is not None:
            num_html = f'<span data-count="{fmt1(r["score"])}" data-decimals="1">{fmt1(r["score"])}</span>'
        else:
            num_html = "—"
        tiles.append(
            f'<article class="stat-tile" data-reveal style="--reveal-delay:{i * 90}ms">'
            f'<p class="stat-label">{r["rank"]}위</p>'
            f'<p class="stat-name">{esc(r["name"])} {tag}</p>'
            f'<p class="stat-num">{num_html}</p>'
            f'<p class="stat-sub">카테고리 점수 · {esc(v["week_label"])} · 가중 합</p>'
            '</article>')
    streak_html = ""
    if st:
        streak_html = (f'<p class="streak streak-dark" data-reveal><span class="streak-k">연속 기록</span> '
                       f'{esc(" · ".join(st["top3"]))} 상위 3곳이 {esc(st["from_week"])}부터 '
                       f'{st["weeks"]}주 연속 같은 자리입니다.</p>')
    band_title = f'상위 3곳이<br>{st["weeks"]}주 연속 같은 자리입니다.' if st else '카테고리 상위 3곳'
    if tiles:
        parts.append(f"""<section class="band-full band-dark cat-band" aria-labelledby="cat-band-title">
  <div class="band-in">
    <div class="cat-band-head" data-reveal>
      <p class="sec-no sec-no-dark">카테고리 상위</p>
      <h2 id="cat-band-title">{band_title}</h2>
      {streak_html}
    </div>
    <div class="insight-stats">{''.join(tiles)}</div>
    {source_line(v, c["genrank_url"], dark=True)}
  </div>
</section>""")

    top_rows = v["category_ranking"][:10]
    parts.append(f"""<section class="section" id="rank" aria-labelledby="c-rank-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">01</p>
    <h2 id="c-rank-title">카테고리 순위 상위 {len(top_rows)}</h2>
    <p class="sec-desc">카테고리 「{esc(c["name_ko"])}」의 {esc(v["week_label"])} 카테고리 순위입니다. 점수는 카테고리 점수(가중 합)이며 질문별 점수와 다릅니다.</p>
  </div>
  {ledger_html(top_rows, rel, "app/")}
  {source_line(v, c["genrank_url"])}
</section>""")

    q_items = []
    for i, q in enumerate(v["questions"], start=1):
        top3_names = ", ".join(r["name"] for r in q["rows"][:3]) if q["rows"] else "순위 준비 중"
        q_items.append(
            f'<li data-reveal style="--reveal-delay:{min(i - 1, 6) * 55}ms"><a href="{rel}q/{esc(q["slug"])}.html"><span class="idx">{i:02d}</span>'
            f'<span class="idx-main"><strong>{esc(q["text"])}</strong>'
            f'<small>상위 3 · {esc(top3_names)}</small></span><span class="idx-go" aria-hidden="true">→</span></a></li>')
    parts.append(f"""<section class="section" id="questions" aria-labelledby="c-q-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">02</p>
    <h2 id="c-q-title">질문 {len(v["questions"])}개</h2>
  </div>
  <ol class="index-list">{"".join(q_items)}</ol>
</section>""")

    app_items = []
    for i, b in enumerate(sorted(v["brands"], key=lambda x: ((x.get("q1") or {}).get("rank") or 99))):
        q1r = b.get("q1") or {}
        rank = q1r.get("rank")
        kind = b["kind"]
        meta_bits = [fee_kind_label(b)]
        if b.get("operator"):
            meta_bits.insert(0, b["operator"])
        if q1r.get("mention_label"):
            meta_bits.append(q1r["mention_label"])
        app_items.append(
            f'<li data-reveal style="--reveal-delay:{min(i, 6) * 45}ms"><a href="{rel}app/{esc(b["slug"])}.html"><span class="idx">{rank if rank else "–"}</span>'
            f'<span class="idx-main"><strong>{esc(b["name"])} <span class="tag tag-{kind}">{TAG_TEXT[kind]}</span></strong>'
            f'<small>{esc(" · ".join(meta_bits))}</small></span><span class="idx-go" aria-hidden="true">→</span></a></li>')
    parts.append(f"""<section class="section" id="apps" aria-labelledby="c-apps-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">03</p>
    <h2 id="c-apps-title">앱 {len(v["brands"])}곳</h2>
    <p class="sec-desc">질문 「{esc(v["questions"][0]["text"])}」에 나온 앱 {len(v["brands"])}곳의 앱 페이지입니다. 질문 1 최근 4주 언급 수 기준 나열이며, 언급 수가 같으면 공동 선두로 적습니다 — 나열 자리 번호는 카테고리 순위 기준 정렬 위치입니다.</p>
  </div>
  <ol class="index-list index-apps">{"".join(app_items)}</ol>
</section>""")

    panel_rows = "".join(
        f'<tr><th scope="row">{esc(p["name"])}</th><td>{p["weight_percent"]}%</td></tr>' for p in v.get("panel", []))
    if panel_rows:
        parts.append(f"""<section class="section" id="panel" aria-labelledby="c-panel-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">04</p>
    <h2 id="c-panel-title">AI 패널 6곳과 가중치</h2>
    <p class="sec-desc">GenRank.com이 {esc(v["week_label"])} 점수에 적용한 패널입니다.</p>
  </div>
  <div class="table-wrap" data-reveal>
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
    n_pub = sum(1 for b in v["brands"] if b["kind"] == "public")
    n_priv = sum(1 for b in v["brands"] if b["kind"] == "private")
    n_verified = sum(1 for b in v["brands"]
                     if b["kind"] == "private" and fee_status_of(b.get("fee")) in VERIFIED_STATUSES)
    n_reference = sum(1 for b in v["brands"]
                      if b["kind"] == "private" and fee_status_of(b.get("fee")) == REFERENCE_STATUS)
    n_pending = n_priv - n_verified - n_reference
    notice = fees.get("estimation_notice") or ESTIMATION_NOTICE

    summary_rows = []
    items = []
    for i, b in enumerate(v["brands"]):
        fee = b.get("fee") or {}
        status = fee_status_of(fee)
        kind = b["kind"]
        slug = b["slug"]
        name = b["name"]
        tag = f'<span class="tag tag-{kind}">{TAG_TEXT[kind]}</span>'
        name_html = f'<a class="fee-name" href="app/{esc(slug)}.html">{esc(name)}</a> {tag}'
        if fee.get("relation_note"):
            name_html += f'<span class="cell-sub">{esc(fee["relation_note"])}</span>'

        rows = [f'<div><dt>운영</dt><dd>{esc(b.get("operator") or "민간")}</dd></div>']
        if status == "public_free":
            if public_basis_level(fee) == PUBLIC_BASIS_OFFICIAL:
                rate_txt = "수수료 0원"
                rate_sub = "공식 무료 안내"
                rate_html = '<strong>수수료 0원</strong> <span class="cell-sub">공식 무료 안내</span>'
            else:
                rate_txt = "공공 직접 서비스"
                rate_sub = "별도 이용료 안내 확인되지 않음"
                rate_html = '<strong>공공 직접 서비스</strong> <span class="cell-sub">별도 이용료 안내 확인되지 않음</span>'
            rows.append(f'<div><dt>근거</dt><dd>{esc(fee.get("basis") or "공공기관 공개 서비스")}</dd></div>')
            if fee.get("basis_scope"):
                rows.append(f'<div><dt>판단 범위</dt><dd>{esc(fee["basis_scope"])}</dd></div>')
            rows.append(f'<div><dt>공식 페이지</dt><dd>{fee_sources_html(fee)}</dd></div>')
        elif status == "verified_range":
            lo, hi = fee.get("fee_rate_min_percent"), fee.get("fee_rate_max_percent")
            rate_txt = fee.get("fee_rate_display") or f"{lo}~{hi}%"
            rate_sub = f"요율 범위 {lo}~{hi}%"
            if fee.get("fixed_fee_threshold_krw"):
                rate_sub += f' · {fmt_krw_short(fee["fixed_fee_threshold_krw"])} 이상 고정 수수료 적용 가능(정액 비공개)'
            rate_html = f'<strong>{esc(rate_txt)}</strong> <span class="cell-sub">요율 범위 {esc(lo)}~{esc(hi)}%</span>'
            rows.append(f'<div><dt>기준</dt><dd>{esc(fee.get("fee_rate_basis") or "")}</dd></div>')
            if fee.get("fixed_fee_rule"):
                rows.append(f'<div><dt>고정 수수료</dt><dd>{esc(fee["fixed_fee_rule"])}</dd></div>')
            if fee.get("min_payment_note"):
                rows.append(f'<div><dt>최소 결제</dt><dd>{esc(fee["min_payment_note"])}</dd></div>')
            if fee.get("low_amount_floor_note"):
                rows.append(f'<div><dt>저액 구간</dt><dd>{esc(fee["low_amount_floor_note"])}</dd></div>')
            if fee.get("conditions"):
                rows.append(f'<div><dt>조건</dt><dd>{esc(" · ".join(fee["conditions"]))}</dd></div>')
            if fee.get("discrepancies"):
                rows.append(f'<div><dt>문서 차이</dt><dd>{esc(" · ".join(fee["discrepancies"]))}</dd></div>')
            rows.append(f'<div><dt>부가세</dt><dd>{esc(vat_status_text(fee))}</dd></div>')
            rows.append(f'<div><dt>출처</dt><dd>{fee_sources_html(fee)}</dd></div>')
        elif status == REFERENCE_STATUS:
            rate_txt = fee.get("fee_rate_display") or f'{fee.get("fee_rate_min_percent")}~{fee.get("fee_rate_max_percent")}%'
            rate_sub = "2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인 · 참고 시뮬레이션"
            rate_html = f'<strong>{esc(rate_txt)}</strong> <span class="cell-sub">2022년 공식 게시물 · 현재 적용 여부 미확인 · 참고 시뮬레이션</span>'
            rows.append(f'<div><dt>기준</dt><dd>{esc(fee.get("fee_rate_basis") or "")}</dd></div>')
            if fee.get("conditions"):
                rows.append(f'<div><dt>조건</dt><dd>{esc(" · ".join(fee["conditions"]))}</dd></div>')
            if fee.get("discrepancies"):
                rows.append(f'<div><dt>문서 차이</dt><dd>{esc(" · ".join(fee["discrepancies"]))}</dd></div>')
            rows.append(f'<div><dt>부가세</dt><dd>{esc(vat_status_text(fee))}</dd></div>')
            pub = fee.get("published_or_effective_date") or "미확인"
            pub_note = fee.get("published_or_effective_date_note") or ""
            rows.append(f'<div><dt>게시 시점</dt><dd>{esc(pub)}{" · " + esc(pub_note) if pub_note else ""}</dd></div>')
            rows.append(f'<div><dt>출처</dt><dd>{fee_sources_html(fee)}</dd></div>')
        elif status == "verified_fixed":
            vat_txt = ("부가세 별도 · 포함 22%" if fee.get("vat_separate") is True
                       else ("부가세 포함 여부 미확인" if fee.get("vat_separate") is None else "부가세 별도 아님"))
            rate_txt = f'{fee.get("fee_rate_percent")}%'
            rate_sub = vat_txt
            rate_html = f'<strong>{esc(rate_txt)}</strong> <span class="cell-sub">{esc(vat_txt)}</span>'
            rows.append(f'<div><dt>기준</dt><dd>{esc(fee.get("fee_rate_basis") or "")}</dd></div>')
            if fee.get("conditions"):
                rows.append(f'<div><dt>조건</dt><dd>{esc(" · ".join(fee["conditions"]))}</dd></div>')
            if fee.get("discrepancies"):
                rows.append(f'<div><dt>문서 차이</dt><dd>{esc(" · ".join(fee["discrepancies"]))}</dd></div>')
            rows.append(f'<div><dt>부가세</dt><dd>{esc(vat_status_text(fee))}</dd></div>')
            rows.append(f'<div><dt>출처</dt><dd>{fee_sources_html(fee)}</dd></div>')
        else:
            rate_txt = "요율 확인 중"
            rate_sub = "요율 미확인"
            rate_html = '<strong class="cell-pending">확인 중</strong> <span class="cell-sub">요율 미확인</span>'
            rows.append('<div><dt>근거</dt><dd>공식 문서에 요율 표기 없음</dd></div>')
            if fee.get("discrepancies"):
                rows.append(f'<div><dt>문서 차이</dt><dd>{esc(" · ".join(fee["discrepancies"]))}</dd></div>')
            lp = fee.get("linked_provider")
            if lp:
                lp_src = (lp.get("sources") or [{}])[0]
                rows.append(
                    f'<div><dt>연결 서비스</dt><dd>{esc(lp.get("name"))} 약관 요율 {esc(lp.get("fee_rate_display"))} — '
                    f'{esc(lp.get("relation"))}. {esc(lp.get("note"))} '
                    f'<a href="{esc(lp_src.get("url", ""))}" rel="noopener" target="_blank">{esc(lp_src.get("title") or "약관")}</a>'
                    f' · 확인일 {esc(lp.get("checked_at") or "확인 전")}</dd></div>')
            rows.append(f'<div><dt>확인 페이지</dt><dd>{fee_sources_html(fee)}</dd></div>')
        if fee.get("relation_note"):
            rows.append(f'<div><dt>서비스 관계</dt><dd>{esc(fee["relation_note"])} — 토스와 토스인컴은 별개 서비스가 아니라 브랜드·운영사 관계</dd></div>')
        rows.append(f'<div><dt>확인일</dt><dd>{esc(fee.get("checked_at") or "확인 전")}</dd></div>')

        summary_rows.append(
            f'<tr><th scope="row">{name_html}</th>'
            f'<td class="txt"><strong>{esc(rate_txt)}</strong><span class="cell-sub">{esc(rate_sub)}</span></td>'
            f'<td class="txt">{esc(fee.get("basis_amount_label") or "—")}</td>'
            f'<td class="txt">{esc(fee.get("free_lookup_label") or "—")}</td>'
            f'<td class="txt">{esc(fee.get("payment_timing_label") or "—")}</td>'
            f'<td class="txt">{esc(vat_status_text(fee))}</td></tr>')
        items.append(
            f'<li class="fee-item" data-reveal style="--reveal-delay:{min(i, 6) * 45}ms">'
            f'<details class="fee-detail">'
            f'<summary class="fee-item-head">'
            f'<span class="fee-name">{esc(name)}</span> {tag}'
            f'<span class="fee-rate">{rate_html}</span></summary>'
            f'<dl class="fee-meta">{"".join(rows)}</dl></details></li>')

    body = f"""<nav class="crumbs" aria-label="위치"><a href="index.html">계산기</a><span aria-hidden="true">›</span><span aria-current="page">수수료 근거표</span></nav>
<header class="page-head">
  <p class="overline">수수료 근거</p>
  <h1>수수료 근거표</h1>
  <p class="lede">앱마다 수수료가 붙는지, 붙으면 얼마인지 적어 둔 표입니다. 공공 앱 5곳은 국세청·행정안전부가 직접 운영하는 공개 서비스로, 공식 문서가 무료를 명시한 경우에만 ‘수수료 0원(공식 무료 안내)’으로 표기하고 별도 이용료 안내만 확인하고 무료 명시 문서는 확인하지 못한 경우 ‘공공 직접 서비스 · 별도 이용료 안내 확인되지 않음’으로 표기합니다. 민간 앱은 각 사 공식 고객센터·약관에서 확인한 요율을 범위와 원문 링크·확인일·원문 게시 시점과 함께 표시합니다. 공식 문서에 요율 표기가 없는 앱은 ‘확인 중’으로 두고 금액을 계산하지 않습니다. 삼쩜삼의 10~20%는 2022년 공식 게시물 참고 범위(현재 적용 여부 미확인)로 참고 시뮬레이션에만 씁니다. 부가세 포함 여부가 확인되지 않은 앱은 추가 가산 없이 ‘부가세 포함 여부 미확인’으로 표시합니다.</p>
</header>
<section class="band-full band-dark fee-band" aria-labelledby="f-dark-title">
  <div class="band-in">
    <div class="cat-band-head" data-reveal>
      <p class="sec-no sec-no-dark">수수료 한 줄 요약</p>
      <h2 id="f-dark-title">공공 {n_pub}곳은 직접 운영,<br>민간 {n_priv}곳은 공식 원문 기준.</h2>
    </div>
    <div class="dark-stats dark-stats-4">
      <div class="dark-stat" data-reveal>
        <p class="dark-k">공공 앱</p>
        <p class="dark-big"><span data-count="{n_pub}">{n_pub}</span><span class="dark-of">곳</span></p>
        <p class="dark-sub">국세청·행정안전부 직접 운영 · 공공 직접 서비스 · 별도 이용료 안내 확인되지 않음</p>
      </div>
      <div class="dark-stat" data-reveal style="--reveal-delay:80ms">
        <p class="dark-k">민간 요율 확인</p>
        <p class="dark-big"><span data-count="{n_verified}">{n_verified}</span><span class="dark-of">곳</span></p>
        <p class="dark-sub">공식 문서에서 확인한 요율 · 범위로 계산</p>
      </div>
      <div class="dark-stat" data-reveal style="--reveal-delay:160ms">
        <p class="dark-k">민간 참고 범위</p>
        <p class="dark-big"><span data-count="{n_reference}">{n_reference}</span><span class="dark-of">곳</span></p>
        <p class="dark-sub">2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인 · 참고 시뮬레이션</p>
      </div>
      <div class="dark-stat" data-reveal style="--reveal-delay:240ms">
        <p class="dark-k">민간 요율 미확인</p>
        <p class="dark-big"><span data-count="{n_pending}">{n_pending}</span><span class="dark-of">곳</span></p>
        <p class="dark-sub">공식 문서에 요율 표기 없음 · 확인 중</p>
      </div>
    </div>
  </div>
</section>
<section class="section" aria-labelledby="f-compare-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">01</p>
    <h2 id="f-compare-title" class="h2-line">비교 요약</h2>
    <p class="sec-desc">요율·기준액·무료 조회·결제 시점·부가세 상태를 먼저 비교하고, 앱별 상세 근거는 아래 02에서 펼쳐 볼 수 있습니다.</p>
  </div>
  <p class="table-scroll-hint" aria-hidden="true">표를 좌우로 밀어 나머지 항목 보기 →</p>
  <div class="table-wrap" data-reveal>
  <table class="data-table fee-summary-table">
    <thead><tr><th scope="col">앱</th><th scope="col">요율</th><th scope="col">기준액</th><th scope="col">무료 조회</th><th scope="col">결제 시점</th><th scope="col">부가세 상태</th></tr></thead>
    <tbody>{"".join(summary_rows)}</tbody>
  </table>
  </div>
  <p class="table-note">{esc(notice)}</p>
</section>
<section class="section" aria-labelledby="f-table-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">02</p>
    <h2 id="f-table-title" class="h2-line">앱별 상세 근거</h2>
    <p class="sec-desc">공공 앱 {n_pub}곳은 ‘공공 직접 서비스 · 별도 이용료 안내 확인되지 않음’(공식 무료 명시 문서 미확인), 민간 앱 {n_priv}곳 중 {n_verified}곳은 공식 문서에서 확인한 요율로 계산하고 {n_reference}곳은 2022년 공개 게시물 참고 범위(참고 시뮬레이션), {n_pending}곳은 요율 확인 중입니다. 앱 이름을 누르면 상세 근거가 펼쳐집니다.</p>
  </div>
  <ol class="fee-list" data-reveal-group>{"".join(items)}</ol>
  <p class="table-note">‘확인일’은 이 사이트가 그 공식 문서를 확인한 날짜이고, 요율이 실린 원문의 게시·시행일과는 다릅니다. 요율이 범위면 최소~최대 범위로 계산하고, 부가세 별도(true)로 공식 확인된 앱만 요율에 부가세 10%를 더해 계산합니다. 부가세 포함 여부가 확인되지 않은 앱(null)은 추가 가산 없이 ‘부가세 포함 여부 미확인’으로 표시합니다.</p>
</section>
<section class="section" aria-labelledby="f-formula-title">
  <div class="section-head" data-reveal>
    <p class="sec-no">03</p>
    <h2 id="f-formula-title" class="h2-line">계산식</h2>
  </div>
  <p class="formula" data-reveal>수수료 = ceil(환급액 × 요율)</p>
  <p class="sec-desc" data-reveal>{esc(fees.get("formula", ""))}</p>
  <p class="note" data-reveal>{esc(notice)}</p>
  <ul class="rule-list" data-reveal>
    <li>공공 앱의 ‘수수료 0원(공식 무료 안내)’ 표기는 공식 문서가 무료를 명시한 경우에만 씁니다. 공식 홈페이지·서비스 화면에서 별도 이용료 안내만 확인하고 무료 명시 문서는 확인하지 못한 경우 ‘공공 직접 서비스 · 별도 이용료 안내 확인되지 않음’으로 표기합니다. 현재 공공 앱 5곳은 모두 후자이며, 계산기 비교 기준은 입력한 예상 환급액 그대로입니다. 증명서 발급 등 개별 수수료는 포함하지 않습니다.</li>
    <li>요율이 범위(예: 10~20%)로 확인된 앱은 최소 요율과 최대 요율 각각으로 수수료를 계산해 삭감액과 예상 실수령액을 범위로 보여 줍니다.</li>
    <li>부가세 별도(true)로 공식 확인된 앱만 요율에 부가세 10%를 더해 계산합니다(예: 20% → 22%). 부가세 포함 여부가 확인되지 않은 앱(null)은 추가 가산하지 않고 ‘부가세 포함 여부 미확인’을 표시합니다.</li>
    <li>삼쩜삼 10~20%는 2022년 공식 게시물에 적힌 참고 범위로 현재 적용 여부가 확인되지 않아 참고 시뮬레이션으로만 표시합니다. 현행 고객센터 FAQ의 산정 방식·소액 환급 무료·예상 환급액 조회 무료·최초 1회 결제를 함께 적습니다.</li>
    <li>토스인컴은 입력 예상 환급액이 100만 원 이상이면 15~20% 곱셈을 보류하고 ‘고정 수수료 적용 가능(정액 비공개) — 실제 금액은 결제 화면 확인’으로 표시합니다. 100만 원 미만에서도 최소 결제 금액이 FAQ 5771에는 100원, FAQ 5926에는 900원으로 다르게 적혀 있고 낮은 금액에서는 ceil(환급액×요율) 결과가 실제 결제액과 다를 수 있음을 함께 표시합니다.</li>
    <li>요율이 확인되지 않은 앱은 금액을 계산하지 않습니다. 계산기에서 요율을 직접 입력하면 가정 계산만 보여 줍니다.</li>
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
    n_q = v["category"]["questions"]
    n_ai = len(v["models"])
    answers_per_q = (v["questions"][0].get("derived") or {}).get("total", 0) if v["questions"] else 0
    per_model = answers_per_q // n_ai if n_ai and answers_per_q and answers_per_q % n_ai == 0 else 0
    limit_question = ("질문 2~4의 점수·언급 수는 공개 페이지에서 상위 3개 이름만 확인한 상태입니다. API 연결 빌드에서 채워집니다."
                      if seed else
                      "질문별 점수는 API /questions/{slug}/results 응답에 포함되지 않아, 질문 페이지 순위는 최근 4주 셀(cells_4w)의 언급 수 기준으로 정렬합니다. 언급 수가 같으면 공동 선두로 적고 나열 순서만 카테고리 순위 기준 정렬입니다. 카테고리 점수(예: 189.1점·171.4점)는 /categories/{key}/rankings 값이며 질문별 점수와 다릅니다.")
    api_paths = [
        ("GET /runs?language=ko", "가장 최근 완료된 측정 주(week_start) 확인"),
        ("GET /categories?language=ko&q=세금", "카테고리 key 확인"),
        ("GET /categories/software-finance-tax", "카테고리 이름·질문/브랜드 수"),
        ("GET /categories/software-finance-tax/rankings", "카테고리 순위"),
        ("GET /categories/software-finance-tax/questions", "질문 4개와 상태(active/retired)"),
        ("GET /categories/software-finance-tax/history", "최근 주 순위 추이"),
        ("GET /questions/{slug}/results?language=ko", "질문별 원문 답변·엔티티·4주 셀"),
        ("GET /entities/search?q={앱 이름}&language=ko", "앱의 엔티티 id 확인"),
        ("GET /entities/{id}/overview?language=ko", "앱의 카테고리 순위·질문별 언급"),
        ("GET /models?language=ko", "AI 패널 6곳과 가중치"),
        ("GET /methodology?language=ko", "방법론 버전"),
    ]
    api_rows = "".join(f'<li><code>{esc(p)}</code><span>{esc(d)}</span></li>' for p, d in api_paths)
    _fs = compute_first_seat_facts(v)
    _fs_pub_list = " · ".join(f'{c["name"]} {c["n"]}' for c in _fs["seat_counts"] if c["is_public"])
    _fs_priv_list = " · ".join(f'{c["name"]} {c["n"]}' for c in _fs["seat_counts"] if not c["is_public"])
    _fs_extra_txt = " · ".join(f'{e["name"]}({e["first"]}석)' for e in _fs["extra"])
    _fs_rate_txt = " · ".join(f'질문 {a["q_idx"]} {a["model_name"]} → {a["app"]}' for a in _fs["rate_answers"])
    fs_rules_section = f"""<section class="section" id="rules-first-seat" aria-labelledby="a-fs-title" data-reveal>
  <h2 id="a-fs-title" class="h2-line">8차 첫 화면 — 1번 자리와 환급 수수료율 검수 규칙</h2>
  <p class="body-p">첫 화면 「AI 1번 자리 사전 검수 영수증」의 숫자는 GenRank API 응답만으로 계산합니다. 질문 {len(v["questions"])}개 × AI {n_ai}곳 = 답변 {_fs["answers"]}개마다 <strong>1번 자리</strong>는 <code>responses[].entities[].rank</code> 최소값의 앱이고, <strong>환급 수수료율 명시</strong>는 답변 원문에서 URL을 먼저 지운 뒤 ‘환급액’ ±30자 안에 퍼센트 범위(예: 10~20%)가 있는 답변입니다. <code>data/fees.json</code>(약관 요율)은 이 계산에 쓰지 않습니다.</p>
  <pre class="formula formula-code">1번 자리          responses[].entities[].rank 최소값의 앱 이름
수수료율 명시      URL 제거 후 ‘환급액’ ±30자 안의 퍼센트 범위 (예: 10~20%)
제외              3.3% 원천징수 · 시중가 대비 30~40% · 건당 고정비(3만3천원)는 수수료율이 아니다</pre>
  <ul class="rule-list">
    <li><strong>제외 3종</strong> — 3.3% 원천징수(프리랜서 원천징수 세율), 시중가 대비 30~40%(세무사비 비교·홍보 문구), 건당 고정비(질문 2 SSEM 1번 답변의 3만3천원)는 환급 수수료율이 아니어서 세지 않습니다. 퍼센트 인코딩 URL(%EA%B0%80…)도 URL을 먼저 지워 제외합니다.</li>
    <li><strong>이번 주({esc(v["week_label"])}) 결과</strong> — 답변 {_fs["answers"]}개 중 1번 자리는 공공 앱 {_fs["public_first"]}석({esc(_fs_pub_list)}) · 민간 앱 {_fs["private_first"]}석({esc(_fs_priv_list)}). 수수료율 명시는 {_fs["rate_total"]}개이고 셋 다 1번 자리에 공공 앱을 놓았습니다({esc(_fs_rate_txt)}). 1번에 민간 앱을 놓고 수수료율을 말한 답변은 {_fs["private_first_rate"]} / {_fs["private_first"]}입니다.</li>
    <li><strong>선택할 수 있는 앱</strong> — 추적 10곳 외에 1번 자리에 오른 {esc(_fs_extra_txt)}도 고를 수 있습니다. 이 두 앱은 1번 자리 좌석과 수수료율 언급만 계산하고, 약관 요율과 질문 1 4주 창 값은 확인하지 않아 금액 영수증에는 ‘약관 요율 미확인’으로 표시합니다.</li>
    <li><strong>아래 ‘수수료를 말한 답 세는 규칙’과의 관계</strong> — 아래 절의 ‘수수료 언급(fee)’은 7차 참고 계산·질문·앱 페이지의 언급 집계에 쓰는 더 넓은 규칙입니다. 첫 화면의 0 / 13과 수수료율 {_fs["rate_total"]}답은 위 8차 규칙(‘환급액’ ±30자 안의 퍼센트 범위)으로만 계산한 값이며, 두 규칙은 서로 다른 집계입니다.</li>
  </ul>
</section>

"""

    body = f"""<nav class="crumbs" aria-label="위치"><a href="index.html">계산기</a><span aria-hidden="true">›</span><span aria-current="page">소개와 방법론</span></nav>
<header class="page-head">
  <p class="overline">소개와 방법론</p>
  <h1>환급 그대로</h1>
  <p class="lede">환급금, 수수료에 깎이지 않게. 첫 화면에서 쓰려던 앱 하나를 고르면 GenRank.com API에 공개된 AI 6곳 × 질문 4개 = 답변 24개의 1번 자리와 환급 수수료율 언급을 교차 검수하고, 예상 환급액을 넣으면 약관 요율 기준 금액 차이도 참고 섹션에서 계산해 주는 정적 웹사이트입니다.</p>
</header>

{fs_rules_section}

<section class="band-full band-dark" aria-labelledby="a-dark-title">
  <div class="band-in">
    <div class="cat-band-head" data-reveal>
      <p class="sec-no sec-no-dark">숫자로 보는 이 사이트</p>
      <h2 id="a-dark-title">질문 {n_q}개, AI {n_ai}곳,<br>질문마다 {answers_per_q}답.</h2>
    </div>
    <div class="dark-stats">
      <div class="dark-stat" data-reveal>
        <p class="dark-k">질문</p>
        <p class="dark-big"><span data-count="{n_q}">{n_q}</span><span class="dark-of">개</span></p>
      </div>
      <div class="dark-stat" data-reveal style="--reveal-delay:100ms">
        <p class="dark-k">AI 서피스</p>
        <p class="dark-big"><span data-count="{n_ai}">{n_ai}</span><span class="dark-of">곳</span></p>
      </div>
      <div class="dark-stat" data-reveal style="--reveal-delay:200ms">
        <p class="dark-k">질문마다 답변</p>
        <p class="dark-big"><span data-count="{answers_per_q}">{answers_per_q}</span><span class="dark-of">답</span></p>
      </div>
    </div>
  </div>
</section>

<section class="section" aria-labelledby="a-what-title" data-reveal>
  <h2 id="a-what-title" class="h2-line">무엇을 하나</h2>
  <p class="body-p">첫 화면은 AI가 1번에 놓은 앱이 환급 수수료율을 말했는지 검수하는 「AI 1번 자리 사전 검수 영수증」이고, 예상 환급액으로 공공 앱과 민간 앱의 금액 차이를 계산하는 금액 영수증은 참고 섹션(<code>#fee-calc</code>)에 있습니다. 1월은 연말정산 환급금을 조회하는 시즌입니다. AI에게 “세금 환급 조회해 주는 앱 뭐가 있어?”라고 물으면 상위에 국세청 손택스 앱과 민간 환급 앱이 함께 나옵니다. 이 사이트는 그 순위를 GenRank.com 데이터로 그대로 보여 주고, 환급액을 넣었을 때 공공 앱 기준 금액과 민간 앱에 맡길 때의 차이를 계산합니다. 공공 앱은 공식 문서가 무료를 명시한 경우에만 ‘수수료 0원(공식 무료 안내)’으로 표기하고, 별도 이용료 안내만 확인하고 무료 명시 문서는 확인하지 못한 경우 ‘공공 직접 서비스 · 별도 이용료 안내 확인되지 않음’으로 표기합니다. 민간 앱은 각 사 공식 고객센터·약관에서 요율을 확인한 앱만 그 범위로 계산하고, 요율이 확인되지 않은 앱은 ‘확인 중’으로 표시합니다.</p>
  <p class="body-p">순위는 두 종류를 따로 적습니다. 질문 1의 최근 4주 언급 집계(cells_4w)에서는 손택스 앱·삼쩜삼이 각각 24회 중 23회 언급되어 공동 선두(23/24회 · 공동 선두)이고, 나열 순서만 카테고리 순위 기준 정렬입니다 — 손택스 앱 카테고리 순위 기준 정렬 1번째 · 삼쩜삼 카테고리 순위 기준 정렬 2번째. 카테고리 점수(손택스 앱 189.1점·삼쩜삼 171.4점)는 질문별 점수가 아니라 세금 신고 소프트웨어 카테고리 점수입니다.</p>
  <p class="body-p">{esc(ESTIMATION_NOTICE)}</p>
</section>

<section class="section" aria-labelledby="a-data-title" data-reveal>
  <h2 id="a-data-title" class="h2-line">데이터</h2>
  <dl class="fact-rows">
    <div class="fact-row"><dt>측정 주</dt><dd>{esc(v["week"])} 주({esc(v["week_label"])} · {esc(v.get("week_range", ""))} (일요일 시작)) · 방법론 v{esc(v["methodology_version"])} · GenRank 자체 주간 측정 라벨</dd></div>
    <div class="fact-row"><dt>주차 번호 규칙</dt><dd>{esc(v.get("week_number_rule", ""))}</dd></div>
    <div class="fact-row"><dt>카테고리</dt><dd>software-finance-tax · {esc(v["category"]["name_ko"])} · 질문 {v["category"]["questions"]}개 · 브랜드 {v["category"]["brands"]}곳</dd></div>
    <div class="fact-row"><dt>패널</dt><dd>AI {n_ai}곳 × 질문당 {per_model}회 = {answers_per_q}답</dd></div>
    <div class="fact-row"><dt>현재 빌드</dt><dd>{"시드 미리보기 (2026-52주 공개 페이지 확인값 + 시드 합성값)" if seed else "라이브 수집 (GENRANK_API_KEY)"}</dd></div>
  </dl>
  <p class="body-p">모든 순위·점수·언급 수의 출처는 GenRank.com 입니다. 화면에 보이는 데이터 옆에는 측정 주와 그 데이터가 나온 GenRank 페이지 링크를 함께 둡니다. GenRank.com 약관 3조에 따라 출처로 GenRank.com을 밝히고, 지수를 그대로 다시 배포하지 않습니다.</p>
</section>

<section class="section" aria-labelledby="a-api-title" data-reveal>
  <h2 id="a-api-title" class="h2-line">쓰는 API 경로 (GenRank API v2)</h2>
  <ul class="api-list">{api_rows}</ul>
  <p class="table-note">키는 서버(Actions)의 환경변수 <code>GENRANK_API_KEY</code> 로만 읽고 저장소·화면에 남기지 않습니다.</p>
</section>

<section class="section" id="rules" aria-labelledby="a-rules-title" data-reveal>
  <h2 id="a-rules-title" class="h2-line">수수료를 말한 답 세는 규칙</h2>
  <p class="body-p">이 절의 ‘수수료 언급(fee)’은 7차 참고 계산과 질문·앱 페이지의 언급 집계에 쓰는 넓은 규칙입니다. 첫 화면 8차 영수증의 ‘환급 수수료율 명시’(‘환급액’ ±30자 안의 퍼센트 범위, 제외 3종)와는 다른 집계이며, 그 규칙은 위 <a href="#rules-first-seat">8차 검수 규칙</a>에 적었습니다. 질문마다 AI {n_ai}곳이 {per_model}회씩 답한 원문 {answers_per_q}개에서 아래 정규식으로 찾습니다. ‘수수료 언급’·‘무료 언급’·‘부정 표현만’ 세 플래그는 서로 독립인 이진 플래그이고 중복을 허용합니다 — 한 답이 ‘수수료 언급’과 ‘무료 언급’에 동시에 true가 될 수 있습니다.</p>
  <pre class="formula formula-code">수수료 언급(fee)      {esc(rules.get("fee_pattern", ""))}
무료 언급(free)        {esc(rules.get("free_pattern", ""))}
부정 표현 제외         {esc(rules.get("negation_pattern", ""))}</pre>
  <ul class="rule-list mention-rule-list">
    <li><strong>수수료 언급(fee)</strong> — 답변 원문에서 부정 표현(negation_pattern)을 지운 뒤 수수료 패턴이 한 번이라도 나오면 true. ‘수수료가 없습니다 · 수수료 없이’처럼 수수료가 없다고 말한 표현만 있으면 false입니다.</li>
    <li><strong>무료 언급(free)</strong> — 원문에 무료 패턴(‘무료 · 공짜 · 수수료 없 · 0원’)이 한 번이라도 나오면 true. 부정 표현이어도 무료 패턴에 걸리면 true입니다.</li>
    <li><strong>부정 표현만(fee_negated_only)</strong> — 원문에 수수료 패턴이 나오지만 모두 부정 표현이어서 fee=false로 빠진 답이면 true. 수수료 언급(fee)에는 산입하지 않는 보조 플래그입니다.</li>
    <li><strong>네 집합(상호 배타)</strong> — 동시(both_mentioned)=fee·free 둘 다 true, 수수료만(fee_only)=fee만 true, 무료만(free_only)=free만 true, 둘 다 아님(neither)=둘 다 false. 이 네 집합의 합은 전체 답변 수와 같습니다. 부정 표현만 답은 무료 패턴에도 걸리면 ‘무료만’에, 걸리지 않으면 ‘둘 다 아님’에 듭니다.</li>
  </ul>
  <div class="table-wrap">
  <table class="data-table mention-examples-table">
    <thead><tr><th scope="col">플래그</th><th scope="col">매치(참) 예시</th><th scope="col">비매치(거짓) 예시</th></tr></thead>
    <tbody>
      <tr><th scope="row">수수료 언급(fee)</th><td>환급 시 수수료가 붙습니다 · 성공보수 조건을 확인하세요 · 요율은 10%입니다</td><td>국세청 앱에서 조회하세요 · 수수료가 없습니다(부정 표현을 지우면 남는 수수료 패턴 없음)</td></tr>
      <tr><th scope="row">무료 언급(free)</th><td>무료로 제공됩니다 · 수수료가 없습니다 · 0원입니다</td><td>요금 안내를 확인하세요</td></tr>
      <tr><th scope="row">부정 표현 제외(지워지는 문장)</th><td>수수료가 없습니다 · 수수료는 없습니다 · 수수료 없이 무료로 조회 · 성공보수 없음 · 수수료율 0% · 수수료 부담이 없습니다</td><td>수수료가 3% 붙습니다(부정 표현이 아니라 지워지지 않고 수수료 언급으로 남음)</td></tr>
    </tbody>
  </table>
  </div>
  <p class="body-p">‘수수료를 말한 답’ 중 ‘무료를 말한 답’과 겹치는 답은 겹침(both_mentioned)으로, 겹치지 않는 답은 수수료만 말한 답(fee_only)으로 따로 셉니다. 부정 표현만 있던 답은 수수료 언급에서 빼고 ‘무료를 말한 답’으로만 셉니다.</p>
  <p class="body-p">수치가 낮거나 0이면 0으로 적습니다. “AI가 수수료를 말하지 않는다”는 식의 해석 없이, 센 개수와 규칙만 둡니다.</p>
</section>

<section class="section" aria-labelledby="a-update-title" data-reveal>
  <h2 id="a-update-title" class="h2-line">갱신과 안정성</h2>
  <ul class="rule-list">
    <li>주 1회, 월요일 07:00 KST 에 새 측정 주를 읽어 정적 페이지를 다시 만듭니다. 일요일은 API 한도가 낮아 피합니다.</li>
    <li>매 요청에 ETag 를 보내 바뀐 것만 다시 받고, 응답 JSON 은 data/{{측정 주}}/ 에 저장해 오프라인에서도 사이트를 재생성할 수 있습니다.</li>
    <li>수집이 실패하면(키 없음·401·429·503·응답 형식 불일치) 직전 저장본으로 사이트를 유지하고 화면 위에 ‘이번 주 자동 갱신 지연’을 표시합니다.</li>
    <li>질문이 종료(retired)되면 질문 페이지에 종료 안내와 후속 질문을 표시합니다. 답변이 비어 있으면 ‘저장된 답변이 아직 없습니다’를 표시합니다.</li>
    <li>화면에 보이는 스크립트는 계산기·필터·스크롤 모션용 자체 스크립트 하나뿐이며 외부 스크립트는 없습니다.</li>
  </ul>
</section>

<section class="section" aria-labelledby="a-limit-title" data-reveal>
  <h2 id="a-limit-title" class="h2-line">한계</h2>
  <ul class="rule-list">
    <li>공공 앱 5곳(손택스 앱·홈택스·위택스·정부24·스마트위택스)은 국세청·행정안전부가 직접 운영하는 공개 서비스입니다. 공식 문서가 무료를 명시한 경우에만 ‘수수료 0원(공식 무료 안내)’으로 표기합니다. 현재 5곳 모두 공식 홈페이지·서비스 화면에서 별도 이용료 안내가 없다는 점만 확인했고 무료를 명시한 공식 문서는 확인하지 못해 ‘공공 직접 서비스 · 별도 이용료 안내 확인되지 않음’으로 표기하며, 계산기 비교 기준은 입력한 예상 환급액 그대로입니다. 증명서 발급 등 개별 수수료는 포함하지 않습니다.</li>
    <li>민간 앱 5곳 중 토스인컴(15~20%)·덧셈(20%, 부가세 별도)은 각 사 공식 고객센터·약관 원문에서 현행 요율을 확인했습니다. 삼쩜삼의 10~20%는 2022년 공식 게시물에 적힌 참고 범위로 현재 적용 여부가 확인되지 않아 참고 시뮬레이션으로만 보여 주며, 현행 고객센터 FAQ의 산정 방식·소액 환급 무료·예상 환급액 조회 무료·최초 1회 결제를 함께 적습니다. 토스·카카오페이는 공식 문서에 자체 요율 표기가 없어 계산하지 않고 ‘확인 중’으로 둡니다. 카카오페이 안내에서 연결되는 SAVETAX 약관의 요율(프리랜서 10~30%, 부가세 별도)은 카카오페이 자체 요율이 아니므로 참고로만 적습니다.</li>
    <li>토스인컴은 입력 예상 환급액이 100만 원 이상이면 예상·실제 환급액이 모두 100만 원 이상일 때의 고정 수수료 조건을 확인할 수 없어 15~20% 곱셈을 보류하고 ‘고정 수수료 적용 가능(정액 비공개) — 실제 금액은 결제 화면 확인’으로 표시합니다. 100만 원 미만에서도 최소 결제 금액(FAQ 5771 100원 / FAQ 5926 900원 불일치)과 낮은 금액에서의 ceil(환급액×요율) 차이를 함께 표시합니다.</li>
    <li>부가세는 3상태로 저장합니다. 부가세 별도(true)로 공식 확인된 앱은 요율에 10%를 더해 계산하고, 부가세 포함 여부가 공식 문서에 표기되지 않은 앱(null)은 추가 가산 없이 ‘부가세 포함 여부 미확인’을 표시합니다.</li>
    <li>금액 구간별 정확한 요율표(삼쩜삼·SAVETAX)·100만 원 이상 고정 수수료 금액 등 공개되지 않았거나 문서가 엇갈리는 세부 기준은 반영하지 않았습니다.</li>
    <li>{esc(limit_question)}</li>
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
    _rf = build_site_facts = compute_receipt_facts(v)
    _fs = compute_first_seat_facts(v)
    home_desc = ("AI에게 세금 환급 앱을 물었을 때의 답변을 GenRank.com API 응답으로 검수합니다 — "
                 f"AI {_fs['n_ai']}곳 × 질문 {_fs['n_questions']}개 = 답변 {_fs['answers']}개의 1번 자리(공공 {_fs['public_first']}석·민간 {_fs['private_first']}석)와 "
                 f"환급 수수료율(%) 언급을 교차했습니다. 1번 자리에 민간 앱을 놓은 {_fs['private_first']}개 답변 중 수수료율을 말한 답변은 "
                 f"{_fs['private_first_rate']}개, 수수료율을 말한 {_fs['rate_total']}개 답변은 모두 1번 자리에 공공 앱을 놓았습니다. "
                 "환급·수수료·홈택스·영수증.")
    write_page("index.html", page_html(
        v, path="index.html", title="환급 그대로 — AI 1번 자리 사전 검수 영수증 (수수료율 말한 답변 0/13)", desc=home_desc,
        body=body, active="calc", extra_body_end=extra_end))

    # 질문
    for q in v["questions"]:
        top_name = q["rows"][0]["name"] if q["rows"] else "공공 앱"
        q_total = q["derived"]["total"]
        _qt = q["rows"][0].get("trials") if q["rows"] else None
        _top_ment = max((r.get("mentions") or 0 for r in q["rows"]), default=0)
        _tied_names = "·".join(r["name"] for r in q["rows"] if (r.get("mentions") or 0) == _top_ment and _top_ment > 0)
        _tie_word = q.get("leader_word") or ""
        desc = (f"GenRank.com 질문 「{q['text']}」의 {v['week_label']} 최근 4주 언급 집계와 AI {len(v['models'])}곳 {q_total}답 중 수수료를 말한 답 "
                f"{q['derived']['fee_mentioned']}개. 최근 4주 언급 최다는 {_tied_names or top_name}"
                + (f"({_top_ment}/{_qt}회 {_tie_word})." if _qt else "."))
        write_page(f"q/{q['slug']}.html", page_html(
            v, path=f"q/{q['slug']}.html", title=f"「{q['text']}」 — AI {q_total}답과 앱 순위 | 환급 그대로",
            desc=desc, body=question_body(v, q), active="questions"))

    # 앱 10
    for b in v["brands"]:
        q1r = b.get("q1")
        fee_status = fee_status_of(b.get("fee"))
        fee_txt = (f"공공 직접 서비스 — {public_basis_label(b.get('fee'))}" if fee_status == "public_free"
                   else (f"수수료율 {fee_option_label(b.get('fee'))}" if fee_status in CALCULABLE_STATUSES
                         else "수수료율 확인 중(민간)"))
        if q1r:
            score_txt = f" · 점수 {fmt1(q1r.get('score'))}" if q1r.get("score") is not None else ""
            _p = "최근 4주 언급 " if q1.get("scores_missing") else ""
            _ml = q1r.get("mention_label") or f"{q1r.get('mentions')}/{q1r.get('trials')}회"
            desc = (f"「{q1['text']}」 {_p}{b['name']} {_ml}{score_txt}. {fee_txt}.")
        else:
            desc = f"{b['name']} — 최근 4주 언급과 {fee_txt}. GenRank.com {v['week_label']} 데이터."
        write_page(f"app/{b['slug']}.html", page_html(
            v, path=f"app/{b['slug']}.html", title=f"{b['name']} — AI 추천 순위·수수료 | 환급 그대로",
            desc=desc, body=brand_body(v, b), active="apps"))

    # 카테고리
    c = v["category"]
    cat_desc = (f"GenRank.com {c['name_ko']} 카테고리 {v['week_label']} 순위. 질문 {c['questions']}개 · 브랜드 {c['brands']}곳. "
                f"1위 {v['category_ranking'][0]['name']} {fmt1(v['category_ranking'][0]['score'])}." if v["category_ranking"] else
                f"GenRank.com {c['name_ko']} 카테고리 {v['week_label']} 순위.")
    write_page(f"c/{c['key']}.html", page_html(
        v, path=f"c/{c['key']}.html", title=f"{c['name_ko']} — 카테고리 순위 | 환급 그대로",
        desc=cat_desc, body=category_body(v), active="questions"))

    # 수수료 근거 · 소개
    write_page("fees.html", page_html(
        v, path="fees.html", title="수수료 근거표 — 환급 그대로",
        desc="환급 앱별 수수료 근거표. 공공 앱은 공공 직접 서비스·별도 이용료 안내 확인되지 않음(공식 무료 명시 문서 확인 시 수수료 0원), 민간 앱은 공식 고객센터·약관에서 확인한 요율 범위와 출처·확인일, 삼쩜삼 2022년 참고 범위(참고 시뮬레이션), 요율이 확인되지 않은 앱은 확인 중, 부가세 포함 여부 미확인을 표시합니다.",
        body=fees_body(v), active="fees"))
    write_page("about.html", page_html(
        v, path="about.html", title="소개와 방법론 — 환급 그대로",
        desc="「환급 그대로」가 쓰는 GenRank.com API v2 경로, 수수료 언급 집계 규칙, 주간 갱신 방식, 출처 표기.",
        body=about_body(v), active="about"))

    # sitemap · robots
    (out_dir / "sitemap.xml").write_text(sitemap_xml(v, paths), encoding="utf-8")
    (out_dir / "robots.txt").write_text(robots_txt(v), encoding="utf-8")
    # 런타임 스냅샷(비동기 fetch용) · 5월 시즌 리마인더 .ics
    (out_dir / "data").mkdir(parents=True, exist_ok=True)
    (out_dir / "data" / "snapshot.json").write_text(
        json.dumps(snapshot_payload(v), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out_dir / "refund-season-reminder.ics").write_bytes(build_ics(v).encode("utf-8"))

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
    # GitHub Actions 빌드 단계에서 실행 1회를 data/refresh-run.json 에 기록한다(로컬은 GITHUB_RUN_ID 가 없어 건너뜀).
    if os.environ.get("GITHUB_RUN_ID", "").strip() and args.out is None:
        import record_run
        record_run.main()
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
