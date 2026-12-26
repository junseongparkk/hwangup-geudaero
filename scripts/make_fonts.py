#!/usr/bin/env python3
"""빌드된 HTML·app.js 에 실제로 쓰인 글자만 골라 Noto Serif/Sans CJK KR 서브셋 woff2 를 만든다.

외부 폰트 요청 0 — 폰트 파일 두 개(각 수십 KB)를 저장소에 함께 둔다. 원본은 OFL 1.1 (OFL.txt 동봉).
원본 TTF 가 없거나 fontTools/brotli 가 없으면 조용히 건너뛰고 저장소에 이미 들어 있는 서브셋을 그대로 쓴다.

원본 TTF 위치는 환경변수 HGD_FONT_SERIF · HGD_FONT_SANS 로 지정할 수 있다.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent


def _first_existing(*candidates):
    for c in candidates:
        if c and Path(c).is_file():
            return c
    return None


SERIF_SRC = _first_existing(
    os.environ.get("HGD_FONT_SERIF"),
    "/usr/share/fonts/opentype/noto/NotoSerifCJKkr-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifCJKkr-Regular.ttf",
    "/usr/share/fonts/noto-cjk/NotoSerifCJKkr-Regular.ttf",
)
SANS_SRC = _first_existing(
    os.environ.get("HGD_FONT_SANS"),
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/noto-cjk/NotoSansCJKkr-Regular.ttf",
)

BASIC = (" 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
         ".,:;'\"-–—()[]{}<>/\\+×·%±→›…©&_=#@!?~*|^$")


def collect_chars(out_dir: Path) -> str:
    chars = set(BASIC)
    for p in list(Path(out_dir).glob("*.html")) + list(Path(out_dir).glob("*/*.html")):
        chars |= set(p.read_text(encoding="utf-8"))
    js = Path(out_dir) / "app.js"
    if js.exists():
        chars |= set(js.read_text(encoding="utf-8"))
    # 제어문자 제외
    return "".join(sorted(c for c in chars if ord(c) >= 32))


def _subset(src, dst, text):
    from fontTools import subset
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.name_IDs = ["*"]
    opts.name_languages = ["*"]
    opts.notdef_outline = True
    if hasattr(opts, "recalc_timestamp"):
        opts.recalc_timestamp = False
    font = subset.load_font(src, opts)
    sub = subset.Subsetter(options=opts)
    sub.populate(text=text)
    sub.subset(font)
    subset.save_font(font, str(dst), opts)
    try:
        subset.close_font(font)
    except Exception:
        pass


def build_fonts(out_dir=None) -> dict:
    out_dir = Path(out_dir or APP_DIR)
    fonts_dir = out_dir / "assets" / "fonts"
    text = collect_chars(out_dir)
    if not SERIF_SRC or not SANS_SRC:
        return {"ok": False, "reason": "Noto CJK KR source font not found — keeping committed subset files"}
    result = {}
    try:
        fonts_dir.mkdir(parents=True, exist_ok=True)
        for name, src in (("serif-subset.woff2", SERIF_SRC), ("sans-subset.woff2", SANS_SRC)):
            dst = fonts_dir / name
            _subset(src, dst, text)
            result[name] = dst.stat().st_size
        result["ok"] = True
        result["chars"] = len(text)
    except Exception as e:  # fontTools 없음 등 — 폰트 없이도 사이트는 동작
        result = {"ok": False, "reason": f"{type(e).__name__}: {e}"}
    return result


if __name__ == "__main__":
    r = build_fonts()
    if r.get("ok"):
        print(f"fonts: {r['chars']} chars → serif {r['serif-subset.woff2']:,} B · sans {r['sans-subset.woff2']:,} B")
    else:
        print("fonts skipped:", r.get("reason"))
