#!/usr/bin/env python3
"""og/*.png — 1200×630 페이지별 공유 카드. Pillow + Noto Sans CJK KR.

검정 바탕 · 흰 제목 · 블루 포인트 · graphite 하단 띠. 원본 글꼴 위치는
HGD_FONT_SANS(400) · HGD_FONT_SANS_BOLD(700) 환경변수로 지정한다.
"""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WHITE = "#FFFFFF"
BG = "#000000"
SURFACE = "#0A0A0C"
INK = "#F5F5F7"
MUTED = "#A1A1A6"
BLUE = "#2997FF"
BLUE_INK = "#2997FF"
LINE = "#1C1C1F"

W, H = 1200, 630
BAND_Y = H - 104

FONT_SANS_CANDIDATES = [
    os.environ.get("HGD_FONT_SANS"),
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/noto-cjk/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
]
FONT_SANS_BOLD_CANDIDATES = [
    os.environ.get("HGD_FONT_SANS_BOLD"),
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJKkr-Bold.ttf",
    "/usr/share/fonts/noto-cjk/NotoSansCJKkr-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
]


def _face_index(path) -> int:
    s = str(path)
    if not s.lower().endswith((".ttc", ".otc")):
        return 0
    try:
        from fontTools.ttLib import TTCollection
        coll = TTCollection(s)
        for i, font in enumerate(coll.fonts):
            names = []
            for rec in font["name"].names:
                if rec.nameID in (1, 4, 6):
                    try:
                        names.append(str(rec.toUnicode()))
                    except Exception:
                        pass
            joined = " ".join(names)
            if "KR" in joined or "Korean" in joined:
                return i
    except Exception:
        return 0
    return 0


def _pick(cands):
    for c in cands:
        if c and Path(c).exists():
            return (str(c), _face_index(c))
    return None


def _font(spec, size):
    if not spec:
        return ImageFont.load_default()
    path, idx = spec
    try:
        return ImageFont.truetype(path, size=size, index=idx)
    except Exception:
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
    regular = _pick(FONT_SANS_CANDIDATES)
    bold = _pick(FONT_SANS_BOLD_CANDIDATES) or regular
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # 상단: 브랜드 마크 + 이름, 오른쪽 오버라인
    d.rounded_rectangle([72, 58, 108, 94], radius=9, fill=BLUE)
    d.rounded_rectangle([80, 78, 85, 86], radius=2, fill=WHITE)
    d.rounded_rectangle([88, 72, 93, 86], radius=2, fill=WHITE)
    d.rounded_rectangle([96, 66, 101, 86], radius=2, fill=WHITE)
    f_brand = _font(bold, 25)
    d.text((120, 76), corner, font=f_brand, fill=INK, anchor="lm")
    brand_w = d.textlength(corner, font=f_brand)
    over_size = 23
    right_max = W - 72 - (120 + brand_w) - 40
    while over_size > 15:
        f_over = _font(regular, over_size)
        if d.textlength(overline, font=f_over) <= right_max:
            break
        over_size -= 1
    f_over = _font(regular, over_size)
    d.text((W - 72, 76), overline, font=f_over, fill=BLUE_INK, anchor="rm")

    # 블루 포인트 바 + 굵은 제목
    d.rounded_rectangle([72, 134, 124, 140], radius=3, fill=BLUE)
    title_size = 80
    max_title_w = W - 144
    while title_size > 40:
        f_title = _font(bold, title_size)
        lines = _wrap(d, title, f_title, max_title_w)
        if len(lines) <= 3 and (len(lines) * int(title_size * 1.2)) <= 270:
            break
        title_size -= 2
    line_h = int(title_size * 1.2)
    y = 168
    for ln in lines:
        d.text((72, y), ln, font=f_title, fill=INK)
        y += line_h

    if sub:
        sub_size = 27
        f_sub = _font(regular, sub_size)
        sub_lines = _wrap(d, sub, f_sub, max_title_w)
        ys = y + 28
        if ys + len(sub_lines[:2]) * 38 > BAND_Y - 16:
            sub_size = 22
            f_sub = _font(regular, sub_size)
            sub_lines = _wrap(d, sub, f_sub, max_title_w)
            ys = min(ys, BAND_Y - 16 - len(sub_lines[:2]) * 32)
        step = 38 if sub_size == 27 else 32
        for ln in sub_lines[:2]:
            d.text((72, ys), ln, font=f_sub, fill=MUTED)
            ys += step

    # 하단 소프트 그레이 띠
    d.rectangle([0, BAND_Y, W, H], fill=SURFACE)
    d.line([(0, BAND_Y), (W, BAND_Y)], fill=LINE, width=1)
    f_small = _font(regular, 21)
    d.text((72, BAND_Y + 52), source, font=f_small, fill=MUTED, anchor="lm")
    d.text((W - 72, BAND_Y + 52), "hwangup-geudaero", font=f_small, fill=MUTED, anchor="rm")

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
            overline=f"GenRank.com · {wl} · AI 1번 자리 사전 검수기",
            title="AI가 1번에 놓은 앱, 수수료율은 말했을까?",
            sub="1번에 민간 앱을 놓고 환급 수수료율을 말한 답변 0/13 · AI 6곳 × 질문 4개 = 답변 24개의 1번 자리.",
        ),
        "fees": dict(overline="수수료 근거", title="수수료 근거표",
                     sub="공공 앱은 별도 이용료 안내 미확인 · 민간 앱은 공식 문서 기준 · 부가세 미확인 구분"),
        "about": dict(overline="소개와 방법론", title="환급 그대로",
                      sub=f"GenRank.com API v2 · {wl} 데이터"),
    }
    for q in view["questions"]:
        cards[f"q-{q['slug']}"] = dict(
            overline=f"GenRank 질문 · {wl}",
            title=q["text"],
            sub=f"이번 주 AI {len(view['models'])}곳 {q['derived']['total']}답 · 4주 창 {q.get('window_trials') or 24}회 시도 · {wl}",
        )
    for b in view["brands"]:
        q1r = b.get("q1") or {}
        rank = q1r.get("rank")
        st = b["fee"].get("fee_status")
        if st == "public_free":
            fee_txt = ("수수료 0원(공식 무료 안내)" if b["fee"].get("fee_basis_level") == "official_free_stated"
                       else "별도 이용료 안내 확인되지 않음")
        elif st == "historical_official_range":
            fee_txt = "참고 " + (b["fee"].get("fee_rate_display") or "") + " · 참고 시뮬레이션"
        elif st in ("verified_range", "verified_fixed"):
            fee_txt = "수수료율 " + (b["fee"].get("fee_rate_display") or "")
        else:
            fee_txt = "수수료율 확인 중"
        ml = q1r.get("mention_label") or (f"질문 1 언급 {rank}위" if rank else "질문 1 언급 순위 확인 중")
        sub = f"질문 1 {ml} · {fee_txt} · {wl}"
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
    if _pick(FONT_SANS_CANDIDATES) is None:
        # 원본 폰트가 없으면 기존 og 이미지를 그대로 둔다(빈 폰트로 덮어쓰지 않음).
        raise FileNotFoundError("Noto Sans CJK KR font not found")
    og_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for name, kwargs in cards_from_view(view).items():
        out.append(render_card(og_dir / f"{name}.png", **kwargs))
    return out
