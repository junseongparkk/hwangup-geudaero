#!/usr/bin/env python3
"""원문 24답에서 '수수료를 말한 답' · '무료를 말한 답'을 규칙으로 센다.

- 입력: data/{week}/question-{slug}.json 의 responses[].response_text
- 출력: derived/mentions-fee.json
- 규칙은 이 파일 상단의 정규식 세 개(수수료 · 무료 · 부정 표현 제외)뿐이며, 바뀌면 derived 파일의 rules 도 함께 바뀐다.
- '수수료가 없습니다 · 수수료 없이'처럼 수수료가 없다고 말한 표현은 부정 표현 제외 패턴으로 먼저 지운 뒤
  수수료 패턴이 남는 답만 '수수료를 말한 답'으로 센다. 무료와 수수료를 함께 말한 답(both_mentioned)과
  수수료만 말한 답(fee_only)을 따로 센다.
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
NEGATED_FEE_PATTERN = (
    r"(?:수수료율|성공보수|수수료)\s*(?:부담|비용)?\s*(?:은|는|이|가|을|를|의|도)?\s*"
    r"(?:전혀\s*|따로\s*|별도로\s*|일절\s*|아예\s*)?"
    r"(?:없|붙지\s*않|들지\s*않|발생하지\s*않|부과되지\s*않|받지\s*않|내지\s*않|청구되지\s*않|들어가지\s*않)[가-힣]*"
    r"|(?:수수료율|성공보수|수수료)\s*(?:은|는|이|가|도)?\s*0\s*(?:원|%)"
)
SNIPPET_MAX = 120

FEE_RE = re.compile(FEE_PATTERN)
FREE_RE = re.compile(FREE_PATTERN)
NEGATED_FEE_RE = re.compile(NEGATED_FEE_PATTERN)
SENTENCE_RE = re.compile(r"[^.!?\n]+[.!?]?")


def split_sentences(text: str):
    return [s.strip() for s in SENTENCE_RE.findall(text or "") if s.strip()]


def first_snippet(text: str, pattern: re.Pattern) -> str | None:
    for s in split_sentences(text):
        if pattern.search(s):
            s = " ".join(s.split())
            return s if len(s) <= SNIPPET_MAX else s[: SNIPPET_MAX - 1].rstrip() + "…"
    return None


def strip_negated_fee(text: str) -> str:
    """'수수료가 없습니다 · 수수료 없이' 등 수수료가 없다는 표현을 지운다."""
    return NEGATED_FEE_RE.sub(" ", text or "")


def fee_mention(text: str) -> bool:
    """부정 표현을 지운 뒤에도 수수료 패턴이 남을 때만 True."""
    return FEE_RE.search(strip_negated_fee(text)) is not None


def first_fee_snippet(text: str) -> str | None:
    for s in split_sentences(text):
        if FEE_RE.search(strip_negated_fee(s)):
            s = " ".join(s.split())
            return s if len(s) <= SNIPPET_MAX else s[: SNIPPET_MAX - 1].rstrip() + "…"
    return None


def _slot(model_id, name, weight=None):
    return {"model_id": model_id, "name": name, "weight": weight, "answers": 0, "fee_mentioned": 0,
            "free_mentioned": 0, "fee_only": 0, "both_mentioned": 0, "negated_only": 0}


FLAG_DEFINITIONS = {
    "fee": "'수수료 언급'(fee) — 독립 이진 플래그. 답변 원문에서 부정 표현(negation_pattern)을 지운 뒤 "
           "수수료 패턴(fee_pattern)이 한 번이라도 나오면 true.",
    "free": "'무료 언급'(free) — 독립 이진 플래그. 답변 원문에 무료 패턴(free_pattern)이 한 번이라도 나오면 true. "
            "'수수료 없이·수수료가 없습니다'처럼 부정 표현이어도 무료 패턴에 걸리면 true.",
    "fee_negated_only": "'부정 표현만'(fee_negated_only) — 독립 이진 플래그. 원문에 수수료 패턴이 나오지만 모두 "
                       "부정 표현이어서 fee=false로 빠진 답이면 true. 수수료 언급(fee)에는 산입하지 않는다.",
    "overlap": "세 플래그는 서로 독립이며 중복을 허용한다(한 답이 fee=true와 free=true를 동시에 가질 수 있다). "
               "'동시 언급'(both_mentioned)=fee·free 둘 다 true, '수수료만'(fee_only)=fee만 true, "
               "'무료만'(free_only)=free만 true, '둘 다 아님'(neither)=둘 다 false. 이 네 집합은 상호 배타이고 "
               "합이 전체 답변 수와 같다. '부정 표현만'은 위 네 집합과 별개로 겹쳐 셀 수 있는 보조 플래그이며, "
               "무료 패턴에도 걸리면 '무료만'에 포함되고 걸리지 않으면 '둘 다 아님'에 든다.",
}


def count_question(doc: dict) -> dict:
    models = doc.get("models", [])
    model_names = {m["model_id"]: m.get("name") or m["model_id"] for m in models}
    by_model = {m["model_id"]: _slot(m["model_id"], model_names[m["model_id"]], m.get("weight"))
                for m in models}
    answers = fee_mentioned = free_mentioned = 0
    fee_only = both_mentioned = free_only = neither = negated_only = 0
    negated_only_in_free = negated_only_not_free = 0
    snippets = []
    for idx, r in enumerate(doc.get("responses", [])):
        text = (r.get("response_text") or "").strip()
        if r.get("status", "ok") != "ok" or not text:
            continue
        answers += 1
        mid = r.get("model_id")
        slot = by_model.setdefault(mid, _slot(mid, model_names.get(mid, mid)))
        slot["answers"] += 1
        fee_hit = fee_mention(text)
        free_hit = FREE_RE.search(text) is not None
        negated_only_hit = (FEE_RE.search(text) is not None) and not fee_hit
        if fee_hit:
            fee_mentioned += 1
            slot["fee_mentioned"] += 1
        if free_hit:
            free_mentioned += 1
            slot["free_mentioned"] += 1
        if fee_hit and free_hit:
            both_mentioned += 1
            slot["both_mentioned"] += 1
        elif fee_hit:
            fee_only += 1
            slot["fee_only"] += 1
        elif free_hit:
            free_only += 1
        else:
            neither += 1
        if negated_only_hit:
            negated_only += 1
            slot["negated_only"] += 1
            if free_hit:
                negated_only_in_free += 1
            else:
                negated_only_not_free += 1
        snippets.append({
            "response_index": idx,
            "model_id": mid,
            "model_name": slot["name"],
            "fee": fee_hit,
            "free": free_hit,
            "fee_negated_only": negated_only_hit,
            "fee_snippet": first_fee_snippet(text) if fee_hit else None,
            "free_snippet": first_snippet(text, FREE_RE) if free_hit else None,
        })
    return {
        "total": answers,
        "fee_mentioned": fee_mentioned,
        "free_mentioned": free_mentioned,
        "fee_only": fee_only,
        "both_mentioned": both_mentioned,
        "free_only": free_only,
        "neither": neither,
        "negated_only": negated_only,
        "negated_only_in_free_mentioned": negated_only_in_free,
        "negated_only_not_free_mentioned": negated_only_not_free,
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
        "version": 2,
        "week_start": week,
        "basis": meta.get("source", "seed"),
        "rules": {
            "fee_pattern": FEE_PATTERN,
            "free_pattern": FREE_PATTERN,
            "negation_pattern": NEGATED_FEE_PATTERN,
            "snippet_max_chars": SNIPPET_MAX,
            "sentence_split": SENTENCE_RE.pattern,
            "note": "답변 원문에서 부정 표현(negation_pattern — '수수료가 없습니다·수수료 없이' 등)을 지운 뒤 fee_pattern이 남는 답만 '수수료를 말한 답'(fee=true)으로 센다. free_pattern이 나오면 '무료를 말한 답'(free=true)이다. fee·free·fee_negated_only 세 플래그는 서로 독립이며 중복을 허용한다. 둘 다 나온 답은 both_mentioned, 수수료만 말한 답은 fee_only, 무료만 말한 답은 free_only, 둘 다 아닌 답은 neither이며 이 네 집합은 상호 배타다. counts는 API가 발행하는 실제 개수다.",
            "excluded_expression_examples": ["수수료가 없습니다", "수수료 없이", "성공보수 없음", "수수료율 0%", "수수료 부담이 없습니다"],
            "match_examples": ["환급 시 수수료가 붙습니다", "성공보수 조건을 확인하세요", "요율은 10%입니다"],
            "non_match_examples": ["국세청 앱에서 조회하세요", "요금 안내를 확인하세요"],
        },
        "flag_definitions": FLAG_DEFINITIONS,
        "questions": {},
    }
    totals = {"questions": 0, "answers": 0, "fee_mentioned": 0, "free_mentioned": 0,
              "fee_only": 0, "both_mentioned": 0, "free_only": 0, "neither": 0, "negated_only": 0,
              "negated_only_in_free_mentioned": 0, "negated_only_not_free_mentioned": 0}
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
        totals["fee_only"] += res["fee_only"]
        totals["both_mentioned"] += res["both_mentioned"]
        totals["free_only"] += res["free_only"]
        totals["neither"] += res["neither"]
        totals["negated_only"] += res["negated_only"]
        totals["negated_only_in_free_mentioned"] += res["negated_only_in_free_mentioned"]
        totals["negated_only_not_free_mentioned"] += res["negated_only_not_free_mentioned"]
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
    print(f"mentions-fee: week {out['week_start']} ({out['basis']}) — 질문 {t['questions']} · 전체 {t['answers']}답 · "
          f"수수료 언급 {t['fee_mentioned']} (동시 {t['both_mentioned']} · 수수료만 {t['fee_only']}) · "
          f"무료 언급 {t['free_mentioned']} (동시 {t['both_mentioned']} · 무료만 {t['free_only']}) · "
          f"부정 표현만 {t['negated_only']} (그중 무료 언급 {t['negated_only_in_free_mentioned']}) · 둘 다 아님 {t['neither']}")
    for slug, r in out["questions"].items():
        print(f"  {slug}: 전체 {r['total']} · fee {r['fee_mentioned']} (both {r['both_mentioned']} · only {r['fee_only']}) · "
              f"free {r['free_mentioned']} (only {r['free_only']}) · negated-only {r['negated_only']} · neither {r['neither']}")


if __name__ == "__main__":
    main()
