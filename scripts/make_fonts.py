#!/usr/bin/env python3
"""빌드된 HTML·app.js 에 쓰인 글자만 골라 Noto Sans CJK KR 400/700 서브셋 woff2 를 만든다.

원본은 OFL 1.1 (OFL.txt 동봉). 원본 TTF/TTC 가 없거나 fontTools/brotli 가 없으면 저장소에 들어 있는 서브셋을 그대로 쓴다.
원본 위치: HGD_FONT_SANS(400) · HGD_FONT_SANS_BOLD(700).
"""
from __future__ import annotations

import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent


def _first_existing(*candidates):
    for c in candidates:
        if c and Path(c).is_file():
            return c
    return None


SANS_SRC = _first_existing(
    os.environ.get("HGD_FONT_SANS"),
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/noto-cjk/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
)
SANS_BOLD_SRC = _first_existing(
    os.environ.get("HGD_FONT_SANS_BOLD"),
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJKkr-Bold.ttf",
    "/usr/share/fonts/noto-cjk/NotoSansCJKkr-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
)

BASIC = (" 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
         ".,:;'\"-–—()[]{}<>/\\+×·%±→›…©&_=#@!?~*|^$−")

# 공유 썸네일(assets/og-thumbnail.png)에 쓰는 글자도 서브셋에 포함한다.
OG_COPY = ("환급 그대로 — AI가 먼저 추천하는 세금 환급 앱, 진짜 이득일까? "
           "공공 무료 1위 손택스 앱 84.6 · 0원 민간 유료 1위 삼쩜삼 68.3 · 수수료 확인 중 "
           "24개 AI 답변 실측 +16.3점 격차 9주 연속 같은 1·2·3위 0원 vs 확인 중 "
           "GenRank.com 2026-52주 · 2026-12-20 측정출처 "
           "별도 이용료 안내 확인되지 않음 공공 직접 서비스 2026-53주 2026-12-27~2027-01-02 23/24회 공동 선두")


def collect_chars(out_dir: Path) -> str:
    chars = set(BASIC) | set(OG_COPY)
    for p in list(Path(out_dir).glob("*.html")) + list(Path(out_dir).glob("*/*.html")):
        chars |= set(p.read_text(encoding="utf-8"))
    js = Path(out_dir) / "app.js"
    if js.exists():
        chars |= set(js.read_text(encoding="utf-8"))
    return "".join(sorted(c for c in chars if ord(c) >= 32))


def _face_index(src) -> int:
    """TTC(모음 컬렉션)면 한국어(KR) 글꼴 번호를 찾는다. TTF/OTF 는 0."""
    s = str(src)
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


def _subset(src, dst, text, font_number: int = 0):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.name_IDs = ["*"]
    opts.name_languages = ["*"]
    opts.notdef_outline = True
    if hasattr(opts, "recalc_timestamp"):
        opts.recalc_timestamp = False
    font = TTFont(str(src), fontNumber=font_number, lazy=True)
    sub = subset.Subsetter(options=opts)
    sub.populate(text=text)
    sub.subset(font)
    subset.save_font(font, str(dst), opts)
    font.close()


def build_fonts(out_dir=None) -> dict:
    out_dir = Path(out_dir or APP_DIR)
    fonts_dir = out_dir / "assets" / "fonts"
    text = collect_chars(out_dir)
    if not SANS_SRC or not SANS_BOLD_SRC:
        return {"ok": False, "reason": "Noto Sans CJK KR source font not found — keeping committed subset files"}
    result = {}
    try:
        fonts_dir.mkdir(parents=True, exist_ok=True)
        for name, src in (("sans-subset.woff2", SANS_SRC), ("sans-bold-subset.woff2", SANS_BOLD_SRC)):
            dst = fonts_dir / name
            _subset(src, dst, text, _face_index(src))
            result[name] = dst.stat().st_size
        result["ok"] = True
        result["chars"] = len(text)
    except Exception as e:  # fontTools 없음 등 — 폰트 없이도 사이트는 동작
        result = {"ok": False, "reason": f"{type(e).__name__}: {e}"}
    return result


if __name__ == "__main__":
    r = build_fonts()
    if r.get("ok"):
        print(f"fonts: {r['chars']} chars → sans {r['sans-subset.woff2']:,} B · bold {r['sans-bold-subset.woff2']:,} B")
    else:
        print("fonts skipped:", r.get("reason"))
