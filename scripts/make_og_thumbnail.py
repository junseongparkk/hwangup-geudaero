#!/usr/bin/env python3
"""공유 썸네일(assets/og-thumbnail.png, 1200×630)을 HTML/CSS 로 그려 스크린샷으로 저장한다.

    python3 scripts/make_og_thumbnail.py            # → assets/og-thumbnail.png

저장소의 폰트 서브셋(assets/fonts/*.woff2)을 그대로 써서 글자가 선명하다.
만들어진 PNG 는 Pillow 로 한 번 더 저장해 메타데이터(tEXt/iTXt 등)를 남기지 않는다.

디자인: 매트 옵시디언 #000000 · graphite 패널 #0D0D0F · 1px 헤어라인 스위스 그리드.
색은 의미가 있는 곳에만 — 에메랄드 #30D158(공공 0원) · 코랄 #FF7B72(확인 중·격차).
"""
from __future__ import annotations

import argparse
import base64
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

APP_DIR = Path(__file__).resolve().parent.parent
FONTS = APP_DIR / "assets" / "fonts"
DEFAULT_OUT = APP_DIR / "assets" / "og-thumbnail.png"

# 흰 잉크 헤어라인 마크 — 사각 프레임 안의 세 기둥(차트).
MARK = ('<svg viewBox="0 0 28 28" width="28" height="28" aria-hidden="true">'
        '<rect x="0.5" y="0.5" width="27" height="27" rx="7" fill="none" stroke="rgba(255,255,255,.24)"/>'
        '<rect x="6.5" y="14" width="3.2" height="7.5" rx="1" fill="#F5F5F7"/>'
        '<rect x="12.4" y="10.5" width="3.2" height="11" rx="1" fill="#F5F5F7"/>'
        '<rect x="18.3" y="6.5" width="3.2" height="15" rx="1" fill="#F5F5F7"/></svg>')

MONO = ('ui-monospace, "SFMono-Regular", Menlo, Consolas, "Noto Sans Mono CJK KR", '
        '"Liberation Mono", monospace')


def ruler_ticks() -> str:
    """0–100 눈금자용 마이크로 틱(5% 간격 21개) · 25% 마다 긴 눈금."""
    out = []
    for i in range(21):
        cls = ' class="maj"' if i % 5 == 0 else ""
        out.append(f'<i{cls} style="left:{i * 5}%"></i>')
    return "".join(out)


def ruler(fill_pct: float, tone: str, labels: list[str]) -> str:
    """수평 비교 눈금자: 1px 베이스라인 · 4px 얇은 규칙선 · 마이크로 틱 · 라벨(질문 점수 0–100 또는 카테고리 최고점 눈금)."""
    spans = "".join(f"<span>{x}</span>" for x in labels[:5])
    return (f'<div class="ruler">'
            f'<div class="track"><span class="fill {tone}" style="width:{fill_pct:.1f}%"></span>'
            f'<span class="needle {tone}" style="left:{fill_pct:.1f}%"></span></div>'
            f'<div class="ticks">{ruler_ticks()}</div>'
            f'<div class="labels">{spans}</div></div>')

WEEK_LABEL = "2026-53주"
WEEK_DATE = "2026-12-27~2027-01-02"
PUB_SCORE = 189.1
PRIV_SCORE = 171.4
SCALE_MAX = 189.1
RULER_LABELS = ["0", "47.3", "94.6", "141.9", "189.1"]


CSS = f"""
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: 1200px; height: 630px; background: #000000; overflow: hidden; }}
body {{ font-family: "HGD", -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
  color: #F5F5F7; word-break: keep-all; -webkit-font-smoothing: antialiased; }}
.mono {{ font-family: {MONO}; font-variant-numeric: tabular-nums; }}
.thumb {{ position: relative; width: 1200px; height: 630px; padding: 36px 56px 30px;
  display: flex; flex-direction: column; overflow: hidden; background: #000000; }}
.colgrid {{ position: absolute; left: 56px; right: 56px; top: 0; bottom: 0;
  display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); pointer-events: none; }}
.colgrid i {{ border-left: 1px solid rgba(255,255,255,.05); }}
.colgrid i:last-child {{ border-right: 1px solid rgba(255,255,255,.05); }}
.top, .headline, .stage, .foot {{ position: relative; z-index: 1; }}
.top {{ display: flex; align-items: center; justify-content: space-between;
  padding-bottom: 14px; border-bottom: 1px solid rgba(255,255,255,.14); }}
.brand {{ display: flex; align-items: center; gap: 10px; }}
.brand svg {{ display: block; }}
.wm {{ font-size: 21px; font-weight: 700; letter-spacing: -0.02em; color: #FFFFFF; }}
.meta {{ font-size: 13.5px; letter-spacing: .08em; color: #A1A1A6; }}
.meta b {{ font-weight: 400; color: rgba(255,255,255,.30); margin: 0 6px; }}
.headline {{ margin-top: 20px; font-size: 46px; font-weight: 700; line-height: 1.16;
  letter-spacing: -0.035em; color: #FFFFFF; }}
.stage {{ margin-top: 22px; display: grid; grid-template-columns: minmax(0,1fr) 100px minmax(0,1fr); }}
.card {{ display: flex; flex-direction: column; padding: 18px 26px 18px; border-radius: 16px;
  background: #0D0D0F; border: 1px solid rgba(255,255,255,.13); }}
.chead {{ display: flex; align-items: center; gap: 10px; line-height: 1.2;
  font-size: 14px; font-weight: 600; letter-spacing: .10em; color: #A1A1A6; }}
.idx {{ font-size: 12.5px; font-weight: 700; letter-spacing: .06em; color: #F5F5F7;
  padding-right: 10px; border-right: 1px solid rgba(255,255,255,.18); }}
.dot {{ display: inline-block; width: 7px; height: 7px; margin-right: 7px; vertical-align: 1px; }}
.dot.pub {{ background: #30D158; }}
.dot.priv {{ background: #8E8E93; }}
.name {{ margin-top: 7px; font-size: 29px; font-weight: 700; letter-spacing: -0.03em;
  color: #FFFFFF; line-height: 1.2; }}
.score-row {{ display: flex; align-items: baseline; gap: 6px; margin-top: 2px; }}
.score {{ font-size: 84px; font-weight: 700; letter-spacing: -0.055em; line-height: 1;
  color: #FFFFFF; font-variant-numeric: tabular-nums; }}
.unit {{ font-size: 19px; font-weight: 600; color: #A1A1A6; }}
.ruler {{ margin-top: 14px; }}
.track {{ position: relative; height: 1px; background: rgba(255,255,255,.20); }}
.fill {{ position: absolute; left: 0; top: -1.5px; height: 4px; --c: #8E8E93; background: var(--c); }}
.fill.pub {{ --c: #30D158; }}
.needle {{ position: absolute; top: -5px; width: 1px; height: 12px; margin-left: -1px;
  --c: #8E8E93; background: var(--c); }}
.needle.pub {{ --c: #30D158; }}
.ticks {{ position: relative; height: 7px; margin-top: 1px; }}
.ticks i {{ position: absolute; top: 0; width: 1px; height: 3px; background: rgba(255,255,255,.22); }}
.ticks i.maj {{ height: 7px; background: rgba(255,255,255,.44); }}
.labels {{ position: relative; height: 15px; margin-top: 2px; font-size: 11.5px;
  color: #86868B; letter-spacing: .02em; font-family: {MONO}; font-variant-numeric: tabular-nums; }}
.labels span {{ position: absolute; top: 0; transform: translateX(-50%); }}
.labels span:nth-child(1) {{ left: 0; transform: none; }}
.labels span:nth-child(2) {{ left: 25%; }}
.labels span:nth-child(3) {{ left: 50%; }}
.labels span:nth-child(4) {{ left: 75%; }}
.labels span:nth-child(5) {{ left: 100%; transform: translateX(-100%); }}
.fee {{ display: flex; align-items: baseline; justify-content: space-between; margin-top: 12px;
  padding-top: 11px; border-top: 1px solid rgba(255,255,255,.10); font-size: 15px;
  color: #A1A1A6; letter-spacing: .02em; }}
.fee strong {{ font-size: 25px; font-weight: 700; letter-spacing: -0.02em; }}
.fee .is-basis {{ font-size: 18px; line-height: 1.25; text-align: right; }}
.fee .is-free {{ color: #30D158; }}
.fee .is-pending {{ color: #FF7B72; }}
.fee .is-ref {{ color: #F5F5F7; }}
.gap {{ display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; }}
.gap i {{ width: 1px; height: 30px; background: rgba(255,255,255,.16); }}
.gap .gnum {{ font-size: 19px; font-weight: 700; letter-spacing: -0.01em; color: #FF7B72;
  font-family: {MONO}; font-variant-numeric: tabular-nums; }}
.gap .glab {{ font-size: 12px; color: #A1A1A6; letter-spacing: .04em; }}
.foot {{ margin-top: auto; display: flex; align-items: center; justify-content: space-between;
  gap: 16px; padding-top: 13px; border-top: 1px solid rgba(255,255,255,.12); }}
.foot-l {{ display: flex; align-items: center; gap: 10px; font-size: 15.5px; color: #A1A1A6; }}
.foot-l strong {{ color: #F5F5F7; font-weight: 700; letter-spacing: -0.01em; }}
.foot-l i {{ width: 1px; height: 13px; background: rgba(255,255,255,.22); }}
.foot-r {{ font-size: 14px; color: #86868B; letter-spacing: -0.005em; white-space: nowrap; }}
"""

BODY = f"""
<div class="thumb">
  <div class="colgrid" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
  <div class="top">
    <div class="brand">{MARK}<span class="wm">환급 그대로</span></div>
    <div class="meta mono">GENRANK.COM <b>·</b> {WEEK_LABEL} <b>·</b> {WEEK_DATE} 측정</div>
  </div>
  <h1 class="headline">환급 그대로 — AI가 먼저 추천하는<br>세금 환급 앱, 진짜 이득일까?</h1>
  <div class="stage">
    <div class="card">
      <div class="chead"><span class="idx mono">01</span><span><i class="dot pub"></i>카테고리 1위 · 공공</span></div>
      <div class="name">손택스 앱</div>
      <div class="score-row"><span class="score">{PUB_SCORE}</span><span class="unit">점</span></div>
      {ruler(PUB_SCORE / SCALE_MAX * 100, "pub", RULER_LABELS)}
      <div class="fee"><span>수수료</span><strong class="is-free is-basis">별도 이용료 안내 확인되지 않음</strong></div>
    </div>
    <div class="gap"><i></i><span class="gnum">+17.8</span><span class="glab">점 격차</span><i></i></div>
    <div class="card">
      <div class="chead"><span class="idx mono">02</span><span><i class="dot priv"></i>카테고리 2위 · 민간</span></div>
      <div class="name">삼쩜삼</div>
      <div class="score-row"><span class="score">{PRIV_SCORE}</span><span class="unit">점</span></div>
      {ruler(PRIV_SCORE / SCALE_MAX * 100, "priv", RULER_LABELS)}
      <div class="fee"><span>수수료</span><strong class="is-ref">참고 10~20%</strong></div>
    </div>
  </div>
  <div class="foot">
    <div class="foot-l"><strong>이번 주 AI 6곳 6답</strong><i></i><span>질문 1 최근 4주 언급 23/24 공동 선두</span></div>
    <div class="foot-r">출처: GenRank.com · {WEEK_DATE} 주({WEEK_LABEL}) 측정 · 카테고리 점수</div>
  </div>
</div>
"""


def _font_face(name: str, path: Path, weight: int) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return (f'@font-face{{font-family:"{name}";font-weight:{weight};font-style:normal;'
            f'src:url(data:font/woff2;base64,{b64}) format("woff2");}}')


def render_html() -> str:
    faces = (_font_face("HGD", FONTS / "sans-subset.woff2", 400)
             + _font_face("HGD", FONTS / "sans-bold-subset.woff2", 700))
    return (f'<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            f'<style>{faces}{CSS}</style></head><body>{BODY}</body></html>')


def build(out_path: Path = DEFAULT_OUT) -> Path:
    from PIL import Image

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        page.set_content(render_html(), wait_until="load")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(120)
        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "thumb.png"
            page.screenshot(path=str(raw), clip={"x": 0, "y": 0, "width": 1200, "height": 630})
            img = Image.open(raw).convert("RGB")
        browser.close()
    if img.size != (1200, 630):
        raise SystemExit(f"unexpected size {img.size}")
    img.save(out_path, "PNG", optimize=True)
    return out_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="공유 썸네일 1200×630 생성")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    path = build(Path(args.out))
    print(f"og thumbnail → {path} ({path.stat().st_size:,} B)")
