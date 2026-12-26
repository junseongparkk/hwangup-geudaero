#!/usr/bin/env python3
"""원문 24답에서 '수수료를 말한 답' · '무료를 말한 답'을 규칙으로 센다.

- 입력: data/{week}/question-{slug}.json 의 responses[].response_text
- 출력: derived/mentions-fee.json
- 규칙은 이 파일 상단의 정규식 세 개뿐이며, 바뀌면 derived 파일의 rules 도 함께 바뀐다.
시드 스냅샷에서는 합성 답변을 세고 basis="seed" 로 표시한다. 라이브 빌드에서는 basis="live".
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
DERIVED_DIR = APP_DIR / "derived"

FEE_PATTERN = r"수수료|성공보수|수수료율|\d+(?:\.\d+)?\s*%"
FREE_PATTERN = r"무료|공짜|수수료\s*(?:가|는)?\s*없|0\s*원"
SNIPPET_MAX = 120

FEE_RE = re.compile(FEE_PATTERN)
FREE_RE = re.compile(FREE_PATTERN)
SENTENCE_RE = re.compile(r"[^.!?\n]+[.!?]?")


def split_sentences(text: str):
    return [s.strip() for s in SENTENCE_RE.findall(text or "") if s.strip()]


def first_snippet(text: str, pattern: re.Pattern) -> str | None:
    for s in split_sentences(text):
        if pattern.search(s):
            s = " ".join(s.split())
            return s if len(s) <= SNIPPET_MAX else s[: SNIPPET_MAX - 1].rstrip() + "…"
    return None


def count_question(doc: dict) -> dict:
    models = doc.get("models", [])
    model_names = {m["model_id"]: m.get("name") or m["model_id"] for m in models}
    by_model = {m["model_id"]: {"model_id": m["model_id"], "name": model_names[m["model_id"]],
                                "weight": m.get("weight"), "answers": 0, "fee_mentioned": 0, "free_mentioned": 0}
                for m in models}
    answers = fee_mentioned = free_mentioned = 0
    snippets = []
    for idx, r in enumerate(doc.get("responses", [])):
        text = (r.get("response_text") or "").strip()
        if r.get("status", "ok") != "ok" or not text:
            continue
        answers += 1
        mid = r.get("model_id")
        slot = by_model.setdefault(mid, {"model_id": mid, "name": model_names.get(mid, mid), "weight": None,
                                         "answers": 0, "fee_mentioned": 0, "free_mentioned": 0})
        slot["answers"] += 1
        fee_hit = FEE_RE.search(text) is not None
        free_hit = FREE_RE.search(text) is not None
        if fee_hit:
            fee_mentioned += 1
            slot["fee_mentioned"] += 1
        if free_hit:
            free_mentioned += 1
            slot["free_mentioned"] += 1
        snippets.append({
            "response_index": idx,
            "model_id": mid,
            "model_name": slot["name"],
            "fee": fee_hit,
            "free": free_hit,
            "fee_snippet": first_snippet(text, FEE_RE) if fee_hit else None,
            "free_snippet": first_snippet(text, FREE_RE) if free_hit else None,
        })
    return {
        "total": answers,
        "fee_mentioned": fee_mentioned,
        "free_mentioned": free_mentioned,
        "by_model": list(by_model.values()),
        "answer_flags": snippets,
    }


def derive(week: str | None = None, data_dir: Path | None = None, derived_dir: Path | None = None) -> dict:
    data_dir = Path(data_dir) if data_dir else DATA_DIR
    derived_dir = Path(derived_dir) if derived_dir else DERIVED_DIR
    index = json.loads((data_dir / "index.json").read_text(encoding="utf-8"))
    week = week or index["latest"]
    week_dir = data_dir / week
    meta = json.loads((week_dir / "_meta.json").read_text(encoding="utf-8"))
    questions = json.loads((week_dir / "questions.json").read_text(encoding="utf-8"))
    out = {
        "version": 1,
        "week_start": week,
        "basis": meta.get("source", "seed"),
        "rules": {
            "fee_pattern": FEE_PATTERN,
            "free_pattern": FREE_PATTERN,
            "snippet_max_chars": SNIPPET_MAX,
            "sentence_split": SENTENCE_RE.pattern,
            "note": "답변 1개에 패턴이 한 번이라도 나오면 그 답변을 '언급'으로 센다. counts는 API가 발행하는 실제 개수다.",
        },
        "questions": {},
    }
    totals = {"questions": 0, "answers": 0, "fee_mentioned": 0, "free_mentioned": 0}
    for q in questions["questions"]:
        slug = q["slug"]
        p = week_dir / f"question-{slug}.json"
        if not p.exists():
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        res = count_question(doc)
        out["questions"][slug] = res
        totals["questions"] += 1
        totals["answers"] += res["total"]
        totals["fee_mentioned"] += res["fee_mentioned"]
        totals["free_mentioned"] += res["free_mentioned"]
    out["totals"] = totals
    derived_dir.mkdir(parents=True, exist_ok=True)
    (derived_dir / "mentions-fee.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description="원문 24답의 수수료·무료 언급 집계")
    ap.add_argument("--week", default=None, help="YYYY-MM-DD (기본: data/index.json latest)")
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--derived-dir", default=None)
    args = ap.parse_args()
    out = derive(args.week, args.data_dir, args.derived_dir)
    t = out["totals"]
    print(f"mentions-fee: week {out['week_start']} ({out['basis']}) — 질문 {t['questions']} · 답변 {t['answers']} · "
          f"수수료 언급 {t['fee_mentioned']} · 무료 언급 {t['free_mentioned']}")
    for slug, r in out["questions"].items():
        print(f"  {slug}: fee {r['fee_mentioned']}/{r['total']} · free {r['free_mentioned']}/{r['total']}")


if __name__ == "__main__":
    main()
