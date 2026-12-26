#!/usr/bin/env python3
"""공유 썸네일(assets/og-thumbnail.png, 1200×630)을 HTML/CSS 로 그려 스크린샷으로 저장한다.

    python3 scripts/make_og_thumbnail.py            # → assets/og-thumbnail.png

저장소의 폰트 서브셋(assets/fonts/*.woff2)을 그대로 써서 글자가 선명하다.
만들어진 PNG 는 Pillow 로 한 번 더 저장해 메타데이터(tEXt/iTXt 등)를 남기지 않는다.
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

MARK = ('<svg viewBox="0 0 32 32" width="34" height="34" aria-hidden="true">'
        '<rect width="32" height="32" rx="8" fill="#2997FF"/>'
        '<rect x="8" y="17" width="4" height="8" rx="1.5" fill="#FFFFFF"/>'
        '<rect x="14" y="13" width="4" height="12" rx="1.5" fill="#FFFFFF"/>'
        '<rect x="20" y="8" width="4" height="17" rx="1.5" fill="#FFFFFF"/></svg>')

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1200px; height: 630px; background: #000000; overflow: hidden; }
body { font-family: "HGD", -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
  color: #F5F5F7; word-break: keep-all; -webkit-font-smoothing: antialiased; }
.thumb { position: relative; width: 1200px; height: 630px; padding: 44px 56px 38px;
  display: flex; flex-direction: column; overflow: hidden;
  background: radial-gradient(56% 60% at 50% 6%, rgba(41,151,255,.22), rgba(41,151,255,0) 70%), #000000; }
.thumb::before { content: ""; position: absolute; left: 50%; top: 4%; width: 720px; height: 720px;
  transform: translate(-50%, -50%); border-radius: 50%; pointer-events: none;
  border: 1px solid rgba(41,151,255,.16);
  box-shadow: 0 0 140px 30px rgba(41,151,255,.12), inset 0 0 110px rgba(41,151,255,.05); }
.top, .headline, .stage, .bottom { position: relative; z-index: 1; }
.top { display: flex; align-items: center; justify-content: space-between; }
.brand { display: flex; align-items: center; gap: 12px; }
.brand svg { display: block; }
.wm { font-size: 25px; font-weight: 700; letter-spacing: -0.02em; color: #FFFFFF; }
.meta { font-size: 17px; font-weight: 400; color: #A1A1A6; letter-spacing: -0.01em; }
.headline { margin-top: 22px; font-size: 47px; font-weight: 700; line-height: 1.17;
  letter-spacing: -0.04em; color: #FFFFFF; }
.stage { margin-top: 28px; display: grid; grid-template-columns: minmax(0,1fr) auto minmax(0,1fr);
  gap: 14px; align-items: stretch; }
.card { display: flex; flex-direction: column; padding: 26px 28px 24px; border-radius: 28px;
  background: rgba(255,255,255,.045); border: 1px solid rgba(255,255,255,.14);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.14), 0 30px 70px -34px rgba(41,151,255,.4); }
.card.pub { border-color: rgba(48,209,88,.34); background: rgba(48,209,88,.055); }
.card.priv { border-color: rgba(255,123,114,.3); background: rgba(255,123,114,.05); }
.label { font-size: 16px; font-weight: 700; letter-spacing: .01em; }
.pub .label { color: #30D158; }
.priv .label { color: #FF7B72; }
.row { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-top: 4px; }
.name { font-size: 28px; font-weight: 700; letter-spacing: -0.03em; color: #FFFFFF; line-height: 1.25; }
.score { font-size: 88px; font-weight: 700; letter-spacing: -0.055em; line-height: 1;
  color: #FFFFFF; font-variant-numeric: tabular-nums; white-space: nowrap; }
.score span { font-size: 22px; font-weight: 600; letter-spacing: 0; color: #A1A1A6; margin-left: 4px; }
.bar { display: block; height: 10px; margin-top: 18px; border-radius: 999px; background: rgba(255,255,255,.12); overflow: hidden; }
.bar i { display: block; height: 100%; border-radius: 999px; }
.pub .bar i { width: 100%; background: #30D158; }
.priv .bar i { width: 80.7%; background: #FF7B72; }
.fee { display: flex; align-items: baseline; justify-content: space-between; margin-top: 18px;
  font-size: 19px; color: #A1A1A6; letter-spacing: -0.01em; }
.fee strong { font-size: 26px; font-weight: 700; letter-spacing: -0.02em; }
.pub .fee strong { color: #30D158; }
.priv .fee strong { color: #FF7B72; }
.gap { align-self: center; display: flex; align-items: center; justify-content: center; }
.gap span { display: inline-block; white-space: nowrap; font-size: 18px; font-weight: 700; letter-spacing: -0.01em;
  color: #30D158; background: rgba(48,209,88,.12); border: 1px solid rgba(48,209,88,.36);
  padding: 9px 15px; border-radius: 999px; font-variant-numeric: tabular-nums; }
.bottom { margin-top: auto; display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.badge { display: inline-flex; align-items: center; gap: 9px; font-size: 19px; font-weight: 700;
  letter-spacing: -0.01em; color: #2997FF; background: rgba(41,151,255,.12);
  border: 1px solid rgba(41,151,255,.36); padding: 8px 17px; border-radius: 999px; white-space: nowrap; }
.badge::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: #2997FF; }
.src { font-size: 15.5px; color: #A1A1A6; letter-spacing: -0.01em; white-space: nowrap; }
"""

BODY = f"""
<div class="thumb">
  <div class="top">
    <div class="brand">{MARK}<span class="wm">환급 그대로</span></div>
    <div class="meta">GenRank.com · 2026-52주 · 2026-12-20 측정</div>
  </div>
  <h1 class="headline">환급 그대로 — AI가 먼저 추천하는<br>세금 환급 앱, 진짜 이득일까?</h1>
  <div class="stage">
    <div class="card pub">
      <div class="label">공공 무료 1위</div>
      <div class="row"><span class="name">손택스 앱</span><span class="score">84.6<span>점</span></span></div>
      <span class="bar"><i></i></span>
      <div class="fee"><span>수수료</span><strong>0원</strong></div>
    </div>
    <div class="gap"><span>+16.3점 격차</span></div>
    <div class="card priv">
      <div class="label">민간 유료 1위</div>
      <div class="row"><span class="name">삼쩜삼</span><span class="score">68.3<span>점</span></span></div>
      <span class="bar"><i></i></span>
      <div class="fee"><span>수수료</span><strong>확인 중</strong></div>
    </div>
  </div>
  <div class="bottom">
    <span class="badge">24개 AI 답변 실측</span>
    <span class="src">출처: GenRank.com · 2026-12-20 주(2026-52주) 측정</span>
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
