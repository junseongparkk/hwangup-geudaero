#!/usr/bin/env python3
"""빌드·수집 스크립트가 함께 쓰는 작은 도우미들."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
DERIVED_DIR = APP_DIR / "derived"
KST = timezone(timedelta(hours=9))


def load_json(path, default=None):
    p = Path(path)
    if not p.exists():
        if default is not None:
            return default
        raise FileNotFoundError(p)
    return json.loads(p.read_text(encoding="utf-8"))


def dump_json(path, obj) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def week_label(week_start: str) -> str:
    """GenRank 주 표기: 일요일 시작 주를 1월 1일 직전 일요일부터 센다 (2026-12-20 → 2026-52주)."""
    d = date.fromisoformat(week_start)
    anchor = date(d.year, 1, 1)
    anchor -= timedelta(days=(anchor.weekday() + 1) % 7)  # 1월 1일이 속한 주의 일요일
    n = (d - anchor).days // 7 + 1
    return f"{d.year}-{n}주"


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone(KST).strftime("%Y-%m-%dT%H:%M:%S+09:00")
