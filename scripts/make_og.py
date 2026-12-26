#!/usr/bin/env python3
"""og/*.png — 환급 통지서 콘셉트의 1200×630 공유 이미지. Pillow + 시스템 Noto CJK 로 직접 그린다."""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PAPER = "#F6F2E9"
INK = "#1B1A17"
MUTED = "#5A564D"
GREEN = "#1F6B45"
RULE = "#C9C2B2"

FONT_SERIF_CANDIDATES = [
    os.environ.get("HGD_FONT_SERIF"),
    "/usr/share/fonts/opentype/noto/NotoSerifCJKkr-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifCJKkr-Regular.ttf",
    "/usr/share/fonts/noto-cjk/NotoSerifCJKkr-Regular.ttf",
]
FONT_SANS_CANDIDATES = [
    os.environ.get("HGD_FONT_SANS"),
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/noto-cjk/NotoSansCJKkr-Regular.ttf",
]

W, H = 1200, 630


def _pick(cands):
    for c in cands:
        if c and Path(c).exists():
            return c
    return None


def _font(path, size):
    if not path:
        return ImageFont.load_default()
    return ImageFont.truetype(path, size=size)


def _wrap(draw, text, font, max_width):
    """글자 단위로 줄바꿈 (한국어는 단어 경계가 없어 글자 단위가 안전)."""
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        trial = cur + ch
        if draw.textlength(trial, font=font) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def render_card(out_path, *, overline, title, sub=None, source="출처: GenRank.com · 2026-12-20 주", corner="환급 그대로"):
    serif = _pick(FONT_SERIF_CANDIDATES)
    sans = _pick(FONT_SANS_CANDIDATES)
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    d.rectangle([36, 36, W - 36, H - 36], outline=RULE, width=2)

    f_over = _font(sans, 26)
    d.text((80, 82), overline, font=f_over, fill=GREEN)
    d.text((W - 80, 82), corner, font=f_over, fill=MUTED, anchor="ra")

    # 제목: 3줄을 넘으면 글자를 줄인다
    title_size = 68
    while title_size > 40:
        f_title = _font(serif, title_size)
        lines = _wrap(d, title, f_title, W - 160)
        if len(lines) <= 3:
            break
        title_size -= 4
    line_h = int(title_size * 1.24)
    y = 176
    for ln in lines:
        d.text((80, y), ln, font=f_title, fill=INK)
        y += line_h

    if sub:
        f_sub = _font(sans, 27)
        sub_lines = _wrap(d, sub, f_sub, W - 160)
        ys = min(max(y + 22, 400), 470)
        for ln in sub_lines[:2]:
            d.text((80, ys), ln, font=f_sub, fill=MUTED)
            ys += 40

    d.line([(80, H - 138), (W - 80, H - 138)], fill=INK, width=2)
    f_small = _font(sans, 24)
    d.text((80, H - 112), source, font=f_small, fill=MUTED)
    d.text((W - 80, H - 112), "hwangup-geudaero", font=f_small, fill=INK, anchor="ra")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


def cards_from_view(view: dict):
    """화면 이름 → render_card 인자."""
    wl = view["week_label"]
    week = view["week"]
    corner = "환급 그대로 · 시드 미리보기" if view["source"] == "seed" else "환급 그대로"
    cards = {
        "home": dict(
            overline=f"GenRank.com {wl} · 세금 환급 조회",
            title="환급금, 수수료에 깎이지 않게.",
            sub="예상 환급액 하나로 무료 앱과 민간 앱의 차이를 계산합니다.",
        ),
        "fees": dict(overline="수수료 근거", title="수수료 근거표",
                     sub="공공 앱은 수수료 없음 · 민간 앱 요율은 확인 중"),
        "about": dict(overline="소개와 방법론", title="환급 그대로",
                      sub="GenRank.com API v2 · 2026-52주 데이터"),
    }
    for q in view["questions"]:
        cards[f"q-{q['slug']}"] = dict(
            overline=f"GenRank 질문 · {wl}",
            title=q["text"],
            sub=f"AI 6곳 × 4회 = 24답 · {wl}",
        )
    for b in view["brands"]:
        rank = b["q1"]["rank"] if b.get("q1") else None
        if b["fee"]["fee_status"] == "public_free":
            fee_txt = "수수료 없음"
        else:
            fee_txt = "수수료율 확인 중"
        sub = (f"AI {rank}위" if rank else "AI 추천 순위 확인 중") + f" · {fee_txt} · {wl}"
        cards[f"app-{b['slug']}"] = dict(overline="앱 · 세금 신고 소프트웨어", title=b["name"], sub=sub)
    c = view["category"]
    cards[f"c-{c['key']}"] = dict(
        overline=f"카테고리 · {c['key']}",
        title=c["name_ko"],
        sub=f"질문 {c['questions']}개 · 브랜드 {c['brands']}곳 · {wl} · v{view['methodology_version']}",
    )
    for name in cards:
        cards[name]["source"] = f"출처: GenRank.com · {week} 주"
        cards[name]["corner"] = corner
    return cards


def generate(view: dict, og_dir: Path) -> list:
    og_dir = Path(og_dir)
    if _pick(FONT_SERIF_CANDIDATES) is None or _pick(FONT_SANS_CANDIDATES) is None:
        # 원본 폰트가 없으면 기존 og 이미지를 그대로 둔다(빈 폰트로 덮어쓰지 않음).
        raise FileNotFoundError("Noto CJK KR font not found")
    og_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for name, kwargs in cards_from_view(view).items():
        out.append(render_card(og_dir / f"{name}.png", **kwargs))
    return out
