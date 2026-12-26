#!/usr/bin/env python3
"""결정적 시드 스냅샷 생성기 — GENRANK_API_KEY 없이 빌드·QA를 돌리기 위한 체크인 데이터.

- 2026-52주 공개 페이지에서 확인한 값(data/public-verified-2026-52.json)은 그대로 옮긴다.
- API 응답 형태를 그대로 흉내 내되, 원문 24답·AI별 셀은 합성(시드)이고
  _meta.json 에서 source="seed", verified 구역을 명시한다.
- 같은 시드(20261220)로 언제 돌려도 같은 파일이 나온다.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
SEED = 20261220
WEEK = "2026-12-20"
WEEK_LABEL = "2026-52주"
SEED_TS = "2026-12-26T14:00:00+09:00"

CATEGORY = {
    "key": "software-finance-tax",
    "name_ko": "세금 신고 소프트웨어",
    "name_en": None,
    "name_ja": None,
    "level": None,
    "geo_mode": "country",
}


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def dump(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


MODELS = [
    {"model_id": "seed:chatgpt", "name": "ChatGPT", "provider": "OpenAI", "weight": 0.25},
    {"model_id": "seed:naver-ai-briefing", "name": "네이버 AI 브리핑", "provider": "네이버", "weight": 0.23},
    {"model_id": "seed:claude", "name": "Claude", "provider": "Anthropic", "weight": 0.19},
    {"model_id": "seed:gemini", "name": "Gemini", "provider": "Google", "weight": 0.16},
    {"model_id": "seed:google-ai-overview", "name": "구글 AI 개요", "provider": "Google", "weight": 0.09},
    {"model_id": "seed:naver-ai-tab", "name": "네이버 AI탭", "provider": "네이버", "weight": 0.08},
]

# 질문별 시드 답변 템플릿. 수수료/무료 언급은 derive_mentions.py 정규식이 판정한다.
TEMPLATES = {
    "finance-tax-best-general": [
        "환급 조회는 국세청 손택스 앱에서 바로 할 수 있고, 상세 내역은 홈택스에서 확인할 수 있습니다. 두 곳 모두 무료로 제공됩니다.",
        "손택스 앱이 가장 먼저 언급됩니다. 예상 환급액을 확인한 뒤 홈택스에서 신청 내역을 확인해 보세요.",
        "삼쩜삼은 예상 환급액을 미리 보여 주는 서비스입니다. 실제 환급이 확정될 때 수수료가 붙는 구조이므로 요금 안내를 먼저 확인하세요.",
        "손택스 앱과 홈택스는 국세청이 운영하며 수수료가 없습니다. 민간 앱을 쓸 때는 성공보수 조건을 확인하는 것이 좋습니다.",
        "모바일에서는 손택스 앱, PC에서는 홈택스가 편합니다. 지방세는 위택스나 스마트위택스에서 확인하세요.",
        "토스나 카카오페이에서도 환급 조회 서비스를 찾을 수 있습니다. 손택스 앱 결과와 비교해 보세요.",
        "삼쩜삼은 환급 성공 시 수수료율에 따라 금액이 차감될 수 있습니다. 무료로 조회만 하려면 손택스 앱을 쓰면 됩니다.",
        "환급 조회 앱으로 손택스 앱, 삼쩜삼, 홈택스가 자주 비교됩니다. 환급금을 그대로 받으려면 국세청 앱을 권합니다.",
        "덧셈이나 토스인컴처럼 환급금을 미리 확인해 주는 서비스도 있습니다. 손택스 앱 결과와 비교해 보세요.",
        "정부24와 위택스에서도 세금 관련 조회가 가능합니다. 환급금 조회는 손택스 앱이 가장 간단합니다.",
    ],
    "finance-tax-best-general-2": [
        "개인사업자 부가세 신고는 홈택스나 손택스 앱에서 무료로 할 수 있습니다. 간편하게 도와주는 앱으로는 SSEM이 자주 언급됩니다.",
        "SSEM은 개인사업자 부가세 신고를 간편하게 처리할 수 있도록 돕는 서비스입니다. 손택스 앱과 함께 비교해 보세요.",
        "삼쩜삼은 부가세 신고 지원 기능도 안내하고 있습니다. 유료 상담이나 수수료가 붙는지 이용 전에 확인하세요.",
        "부가세 신고는 홈택스에서 전자신고로 무료 처리할 수 있고, 모바일은 손택스 앱이 편리합니다.",
        "SSEM, 손택스 앱, 삼쩜삼 순으로 자주 추천됩니다. 매출 규모가 작으면 홈택스만으로도 충분합니다.",
        "세무통이나 찾아줘세무사처럼 세무사 연결을 도와주는 앱도 있습니다. 비용 조건을 비교해 보세요.",
    ],
    "tax-software-freelancers-self-employed-ko": [
        "프리랜서라면 홈택스와 손택스 앱으로 종합소득세 신고를 무료로 처리할 수 있습니다.",
        "홈택스가 가장 먼저 꼽히고, 삼쩜삼과 SSEM이 뒤를 잇습니다. 삼쩜삼은 환급·신고 대행 시 수수료 조건을 확인하세요.",
        "SSEM은 자영업자의 장부·부가세 신고를 돕는 소프트웨어입니다. 홈택스와 병행해 쓰기 좋습니다.",
        "무료로 직접 신고하려면 홈택스, 복잡한 신고를 맡기려면 세무사 비교 앱을 함께 보세요.",
        "삼쩜삼은 프리랜서 환급 조회에도 자주 쓰입니다. 무료 조회와 유료 신고 대행의 차이를 확인하세요.",
        "자영업자는 홈택스, 손택스 앱, 위택스에서 세목별로 신고할 수 있습니다.",
    ],
    "finance-tax-best-general-3": [
        "세무사 비교·매칭 앱으로는 세무통, 찾아줘세무사, 삼쩜삼이 자주 언급됩니다.",
        "세무통은 세무사와 상담을 연결해 주는 서비스입니다. 상담 비용은 세무사마다 다르니 먼저 확인하세요.",
        "찾아줘세무사에서 지역 세무사를 찾아 비교할 수 있습니다. 삼쩜삼은 수수료를 먼저 안내받고 진행할 수 있습니다.",
        "세무사에게 맡기기 전에 홈택스에서 무료로 직접 신고할 수 있는지도 확인해 보세요.",
        "삼쩜삼, 세무통, 찾아줘세무사 모두 상담 전에 견적을 확인하는 것이 좋습니다. 성공보수 조건을 비교해 보세요.",
        "간단한 신고는 홈택스에서 무료로 끝낼 수 있고, 복잡한 사안만 세무사 비교 앱을 쓰는 방법도 있습니다.",
    ],
}


def brand_index(brands):
    """name/alias → brand 엔트리."""
    idx = {}
    for b in brands:
        idx[b["name"]] = b
        for a in b.get("aliases", []):
            idx[a] = b
    return idx


def make_cells_for_q1(verified_rows, brands_by_name):
    """질문 1: 확인된 언급 수(mentions)를 6개 모델 × trials 4 로 정확히 나눠 cells_4w 를 만든다."""
    cells = []
    entities = []
    for row in verified_rows:
        b = brands_by_name[row["name"]]
        entities.append({"id": f"seed:{b['slug']}", "slug": b["slug"], "name": b["name"]})
        mentions = row["mentions"]
        base, rem = divmod(mentions, len(MODELS))
        for i, m in enumerate(MODELS):
            n = base + (1 if i < rem else 0)
            cells.append({
                "model_id": m["model_id"],
                "trials": 4,
                "mentions": n,
                "mean_rank": None,
                "cited": None,
                "entity_id": f"seed:{b['slug']}",
            })
    return entities, cells


def make_responses(slug, rng, models, verified=None, brands_by_name=None):
    templates = TEMPLATES[slug]
    order = []
    # 템플릿을 고르게 쓰도록 사이클을 만든 뒤 시드로 섞는다.
    rounds = (24 + len(templates) - 1) // len(templates)
    cycle = (list(range(len(templates))) * rounds)[:24]
    rng.shuffle(cycle)
    order = cycle

    # 질문 1: 확인된 언급 수와 정확히 일치하도록 답변별 엔티티 집합을 고른다.
    membership = None
    if verified is not None and brands_by_name is not None:
        membership = {}
        for row in verified["rows"]:
            b = brands_by_name[row["name"]]
            picked = set(rng.sample(range(24), row["mentions"]))
            membership[b["slug"]] = picked

    responses = []
    for i in range(24):
        model = models[i % len(models)]
        text = templates[order[i]]
        ents = []
        if membership is not None:
            entries = [b for b in brands_by_name["_order"] if i in membership[b["slug"]]]
            for r, b in enumerate(entries, start=1):
                ents.append({"id": f"seed:{b['slug']}", "slug": b["slug"], "name": b["name"], "rank": r, "role": "answer"})
        responses.append({
            "model_id": model["model_id"],
            "measured_at": None,
            "week_start": WEEK,
            "route": "seed",
            "search_location": None,
            "response_text": text,
            "entities": ents,
            "citations": [],
            "status": "ok",
            "synthetic": True,
        })
    return responses


def main():
    verified = load_json(DATA_DIR / "public-verified-2026-52.json")
    brands_doc = load_json(DATA_DIR / "brands.json")
    fees_doc = load_json(DATA_DIR / "fees.json")
    brands = brands_doc["brands"]
    by_name = brand_index(brands)
    by_name["_order"] = brands

    week_dir = DATA_DIR / WEEK
    week_dir.mkdir(parents=True, exist_ok=True)

    q_verified = {q["slug"]: q for q in verified["questions"]}
    q_order = [q["slug"] for q in verified["questions"]]

    # --- runs / categories / category -------------------------------------------------
    dump(week_dir / "runs.json", {
        "meta": {"generated_at": SEED_TS, "methodology_version": verified["methodology_version"]},
        "runs": [{
            "id": f"seed-run-{WEEK}",
            "week_start": WEEK,
            "scope": "national",
            "language": "ko",
            "trigger_type": "seed",
            "status": "completed",
            "questions_total": None,
            "questions_completed": None,
            "started_at": None,
            "completed_at": None,
            "routes": None,
        }],
    })

    leaders = [{"id": f"seed:{by_name[r['name']]['slug']}" if r["name"] in by_name and isinstance(by_name[r["name"]], dict) else None,
                "slug": by_name[r["name"]]["slug"] if r["name"] in by_name and isinstance(by_name[r["name"]], dict) else None,
                "name": r["name"], "score": r["score"]} for r in verified["category"]["top"][:3]]

    cat_obj = dict(CATEGORY)
    cat_obj.update({"questions": verified["category"]["questions"], "brands": verified["category"]["brands"],
                    "leaders": leaders})

    dump(week_dir / "categories.json", {
        "meta": {"generated_at": SEED_TS, "methodology_version": verified["methodology_version"]},
        "total": 1,
        "categories": [cat_obj],
    })

    dump(week_dir / "category.json", {
        "meta": {"generated_at": SEED_TS, "methodology_version": verified["methodology_version"]},
        "category": cat_obj,
        "ancestors": [],
        "children": [],
        "rollup": {"weeks_measured": verified["streak"]["weeks"], "latest_week": WEEK,
                   "methodology_version": verified["methodology_version"]},
    })

    # --- rankings (카테고리 상위 10 — 확인값) --------------------------------------------
    ranking_rows = []
    for r in verified["category"]["top"]:
        b = by_name.get(r["name"])
        local = b if isinstance(b, dict) else None
        ranking_rows.append({
            "id": f"seed:{local['slug']}" if local else None,
            "slug": local["slug"] if local else None,
            "name": r["name"],
            "rank": r["rank"],
            "score": r["score"],
            "previous_rank": r["rank"] if r["name"] in verified["streak"]["top3"] else None,
        })
    dump(week_dir / "rankings.json", {
        "meta": {"generated_at": SEED_TS, "methodology_version": verified["methodology_version"]},
        "category": {"key": CATEGORY["key"], "name_ko": CATEGORY["name_ko"]},
        "week_start": WEEK,
        "previous_week": "2026-12-13",
        "methodology_version": verified["methodology_version"],
        "total": verified["category"]["brands"],
        "offset": 0,
        "rankings": ranking_rows,
    })

    # --- questions --------------------------------------------------------------------
    q_list = []
    for slug in q_order:
        q = q_verified[slug]
        q_list.append({
            "id": f"seed-{slug}",
            "slug": slug,
            "text": q["text"],
            "intent": None,
            "topic": None,
            "region_id": None,
            "status": "active",
            "retired_at": None,
            "replaced_by": None,
            "first_measured_week": verified["streak"]["from_week"],
            "weeks_measured": verified["streak"]["weeks"],
            "gate": None,
            "rank": None,
            "signals": None,
            "estimates": None,
        })
    dump(week_dir / "questions.json", {
        "meta": {"generated_at": SEED_TS, "methodology_version": verified["methodology_version"]},
        "category": {"key": CATEGORY["key"], "name_ko": CATEGORY["name_ko"]},
        "questions": q_list,
        "total": len(q_list),
    })

    # --- history (상위 3의 9주 연속 고정만 확인됨) ------------------------------------------
    weeks = []
    y, m, d = 2026, 10, 25
    from datetime import date, timedelta
    cur = date(2026, 10, 25)
    for i in range(verified["streak"]["weeks"]):
        weeks.append({"week_start": cur.isoformat(), "methodology_version": None})
        cur += timedelta(days=7)
    points = []
    for i, name in enumerate(verified["streak"]["top3"], start=1):
        b = by_name.get(name)
        eid = f"seed:{b['slug']}" if isinstance(b, dict) else f"seed:{name}"
        for w in weeks:
            points.append({"week_start": w["week_start"], "entity_id": eid, "rank": i, "score": None})
    dump(week_dir / "history.json", {
        "meta": {"generated_at": SEED_TS, "methodology_version": verified["methodology_version"]},
        "category": {"key": CATEGORY["key"], "name_ko": CATEGORY["name_ko"]},
        "weeks": weeks,
        "entities": [{"id": f"seed:{by_name[n]['slug']}", "slug": by_name[n]["slug"], "name": n,
                      "current_rank": i} for i, n in enumerate(verified["streak"]["top3"], start=1)],
        "points": points,
    })

    # --- models / methodology ---------------------------------------------------------
    dump(week_dir / "models.json", {
        "meta": {"generated_at": SEED_TS},
        "models": [{"model_id": m["model_id"], "name": m["name"], "provider": m["provider"], "weight": m["weight"],
                    "effective_from": None, "web_search": None, "collection": None} for m in MODELS],
        "retired": [],
    })
    dump(week_dir / "methodology.json", {
        "meta": {"generated_at": SEED_TS},
        "current": {"version": verified["methodology_version"], "effective_from": None},
        "next": None,
        "url": "https://www.genrank.com/methodology",
    })

    # --- question-{slug}.json ---------------------------------------------------------
    cells_entities, q1_cells = make_cells_for_q1(q_verified[q_order[0]]["rows"], by_name)

    for idx, slug in enumerate(q_order):
        rng = random.Random(SEED + 101 * (idx + 1))
        q = q_verified[slug]
        if slug == q_order[0]:
            responses = make_responses(slug, rng, MODELS, verified=q, brands_by_name=by_name)
            cells = {"from_week": "2026-11-29", "to_week": WEEK, "cells": q1_cells}
            entities = cells_entities
        else:
            responses = make_responses(slug, rng, MODELS)
            cells = {"from_week": "2026-11-29", "to_week": WEEK, "cells": []}
            entities = []
        dump(week_dir / f"question-{slug}.json", {
            "question": {
                "id": f"seed-{slug}", "slug": slug, "text": q["text"], "status": "active", "replaced_by": None,
                "region_id": None, "intent": None, "topic": None, "categories": [CATEGORY["key"]],
            },
            "week_start": WEEK,
            "methodology_version": verified["methodology_version"],
            "models": [{"model_id": m["model_id"], "name": m["name"], "provider": m["provider"], "weight": m["weight"],
                        "web_search": None, "collection": None} for m in MODELS],
            "responses": responses,
            "cells_4w": cells,
            "entities": entities,
            "meta": {"generated_at": SEED_TS, "seed": True},
        })

    # --- entity-{slug}.json (10개 앱) ---------------------------------------------------
    q1_rows = {r["name"]: r for r in q_verified[q_order[0]]["rows"]}
    cat_rows = {r["name"]: r for r in verified["category"]["top"]}
    for b in brands:
        row = q1_rows.get(b["name"])
        cat_row = cat_rows.get(b["name"])
        cells_for_entity = [c for c in q1_cells if c["entity_id"] == f"seed:{b['slug']}"] if row else []
        dump(week_dir / f"entity-{b['slug']}.json", {
            "meta": {"generated_at": SEED_TS, "methodology_version": verified["methodology_version"], "language": "ko", "seed": True},
            "entity": {
                "id": f"seed:{b['slug']}", "slug": None, "name": b["name"], "type": None,
                "aliases": b.get("aliases", []),
                "website": (b.get("official_url") or None) and b["official_url"].split("/")[2],
                "region_id": None, "parent_entity_id": None,
                "categories": [{"key": CATEGORY["key"], "name_ko": CATEGORY["name_ko"]}],
                "description": None, "region": None, "parent": None,
                "score_summary": ({"inclusion_rate_4w": round(row["mentions"] / row["trials"], 4),
                                   "trials_4w": row["trials"], "mentions_4w": row["mentions"], "questions": None} if row else None),
                "site": None,
            },
            "categories": ([{"key": CATEGORY["key"], "name_ko": CATEGORY["name_ko"], "rank": cat_row["rank"],
                             "total": verified["category"]["brands"], "score": cat_row["score"],
                             "mentions_4w": None, "questions": None}] if cat_row else []),
            "questions": ([{"slug": q_order[0], "text": q_verified[q_order[0]]["text"], "status": "active",
                            "from_week": "2026-11-29", "to_week": WEEK,
                            "inclusion_rate_4w": round(row["mentions"] / row["trials"], 4),
                            "mean_rank": None,
                            "models": [{"model_id": m["model_id"], "trials": 4, "mentions": c["mentions"],
                                        "mean_rank": None, "cited": None} for m, c in zip(MODELS, cells_for_entity)]}] if row else []),
            "co_mentions": [], "sources": [], "regions": [], "trend": [], "runs": [], "partial": [],
        })

    # --- _meta ------------------------------------------------------------------------
    dump(week_dir / "_meta.json", {
        "week_start": WEEK,
        "week_label": WEEK_LABEL,
        "source": "seed",
        "seed": SEED,
        "generated_at": SEED_TS,
        "methodology_version": verified["methodology_version"],
        "verified": {
            "category_top10": True,
            "question_1_ranking": True,
            "question_2_4_top3_names_only": True,
            "panel_weights": True,
            "streak_9weeks": True,
            "per_model_cells": False,
            "responses_24": False,
            "fee_rates": False,
        },
        "notes": [
            "2026-52주 공개 페이지(비로그인)에서 확인한 값: 카테고리 상위 10, 질문 1 순위표(언급·점수·표준편차), 질문 2~4 상위 3개 이름, 패널 가중치, 9주 연속 상위 3 고정.",
            "응답 원문 24답·AI별 cells_4w·질문 2~4 점수는 시드 합성값이다. GENRANK_API_KEY 연결 빌드에서 실제 API 응답으로 대체한다.",
            "수수료율은 data/fees.json 에서 관리하며, 확인 전 요율은 null 로 둔다.",
        ],
    })

    dump(DATA_DIR / "index.json", {
        "latest": WEEK,
        "weeks": [WEEK],
        "source": "seed",
        "updated_at": SEED_TS,
        "last_fetch": {"status": "not_run", "at": None,
                       "note": "GENRANK_API_KEY 미설정 — 체크인된 시드 스냅샷 사용 중"},
    })

    print(f"seed snapshot written → {week_dir} (week {WEEK})")


if __name__ == "__main__":
    main()
