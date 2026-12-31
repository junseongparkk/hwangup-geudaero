#!/usr/bin/env python3
"""data/{week}/*.json + data/fees.json + data/verified 를 화면용 view 로 합친다.

build_site.py 와 QA(qa_check.py)가 같은 view 를 쓴다. 여기서는 파일을 쓰지 않는다.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import APP_DIR, DATA_DIR, DERIVED_DIR, WEEK_NUMBER_RULE, load_json, week_range  # noqa: E402
import derive_mentions  # noqa: E402


def brand_for_name(brands, name):
    if not name:
        return None
    for b in brands:
        if name == b["name"] or name in b.get("aliases", []):
            return b
    return None


def _round2(x):
    return None if x is None else round(float(x), 1)


def load_view(week: str | None = None, data_dir=None, derived_dir=None, derive: bool = True) -> dict:
    data_dir = Path(data_dir) if data_dir else DATA_DIR
    derived_dir = Path(derived_dir) if derived_dir else DERIVED_DIR

    site = load_json(APP_DIR / "site.config.json")
    index = load_json(data_dir / "index.json")
    week = week or index["latest"]
    week_dir = data_dir / week
    meta = load_json(week_dir / "_meta.json")
    origin = site.get("genrank_origin", "https://www.genrank.com").rstrip("/")

    verified_all = load_json(data_dir / "public-verified-2026-52.json", default={})
    verified = verified_all if verified_all.get("week_start") == week else None

    brands_doc = load_json(data_dir / "brands.json")
    brands = brands_doc["brands"]
    fees = load_json(data_dir / "fees.json")

    questions_doc = load_json(week_dir / "questions.json")
    rankings_doc = load_json(week_dir / "rankings.json")
    history_doc = load_json(week_dir / "history.json", default={}) or {}
    methodology_doc = load_json(week_dir / "methodology.json", default={}) or {}
    cat_rank_by_name = {r["name"]: r["rank"] for r in rankings_doc.get("rankings", []) if r.get("rank") is not None}
    # 이번 주 결과 문서가 있는 질문과 active 질문만 싣는다 — 결과 문서 없이 retired 인 질문(이미 종료된 옛 질문)은 목록에서 뺀다.
    q_meta = [q for q in questions_doc["questions"]
              if q.get("status") == "active" or (week_dir / f"question-{q['slug']}.json").exists()]
    models_doc = load_json(week_dir / "models.json")
    models = [{"model_id": m["model_id"], "name": m["name"], "weight": m.get("weight")}
              for m in models_doc.get("models", [])]

    if derive:
        derived = derive_mentions.derive(week, data_dir, derived_dir)
    else:
        derived = load_json(derived_dir / "mentions-fee.json")

    v_q = {q["slug"]: q for q in (verified or {}).get("questions", [])}

    qdocs = {}
    for q in q_meta:
        p = week_dir / f"question-{q['slug']}.json"
        qdocs[q["slug"]] = load_json(p) if p.exists() else None

    # ---------------- 질문 ----------------
    question_views = []
    for q in q_meta:
        slug = q["slug"]
        doc = qdocs.get(slug) or {}
        vq = v_q.get(slug)
        doc_models = doc.get("models") or models
        model_names = {m["model_id"]: m["name"] for m in doc_models}

        responses = []
        for i, r in enumerate(doc.get("responses", [])):
            mid = r.get("model_id")
            # 응답별 엔티티에 GenRank 가 매긴 순번(rank)을 보존한다 — '1번 자리' 계산의 원자료.
            ent_ranks = sorted(
                [{"name": e.get("name"), "slug": e.get("slug"), "rank": e.get("rank"), "role": e.get("role")}
                 for e in (r.get("entities") or []) if e.get("name")],
                key=lambda e: (e["rank"] if e.get("rank") is not None else 9999))
            responses.append({
                "index": i, "model_id": mid, "model_name": model_names.get(mid, mid or "AI"),
                "text": (r.get("response_text") or "").strip(),
                "status": r.get("status", "ok"), "synthetic": bool(r.get("synthetic")),
                "entities": [e.get("name") for e in (r.get("entities") or [])],
                "entity_ranks": ent_ranks,
                "first_entity": ent_ranks[0] if ent_ranks else None,
            })
        dv = derived["questions"].get(slug, {"total": 0, "fee_mentioned": 0, "free_mentioned": 0,
                                             "by_model": [], "answer_flags": []})
        flags = {f["response_index"]: f for f in dv.get("answer_flags", [])}
        for r in responses:
            f = flags.get(r["index"], {})
            r["fee"] = bool(f.get("fee"))
            r["free"] = bool(f.get("free"))
            r["fee_negated_only"] = bool(f.get("fee_negated_only"))
            r["fee_snippet"] = f.get("fee_snippet")
            r["free_snippet"] = f.get("free_snippet")

        rows = []
        ranking_complete = True
        ranking_note = None
        scores_missing = False
        if vq:
            ranking_complete = bool(vq.get("ranking_complete"))
            ranking_note = vq.get("note")
            for vr in vq.get("rows", []):
                b = brand_for_name(brands, vr["name"])
                rows.append({
                    "rank": vr["rank"], "name": vr["name"],
                    "local_slug": b["slug"] if b else None,
                    "kind": b["kind"] if b else None, "operator": b["operator"] if b else None,
                    "mentions": vr.get("mentions"), "trials": vr.get("trials"),
                    "score": vr.get("score"), "stdev": vr.get("stdev"),
                })
        else:
            ent_by_id = {e["id"]: e for e in doc.get("entities", [])}
            agg = {}
            for c in (doc.get("cells_4w") or {}).get("cells", []):
                e = ent_by_id.get(c.get("entity_id"))
                if not e:
                    continue
                a = agg.setdefault(e["id"], {"name": e["name"], "mentions": 0, "trials": 0})
                a["mentions"] += c.get("mentions") or 0
                a["trials"] += c.get("trials") or 0
            ordered = sorted(agg.values(), key=lambda a: (-a["mentions"], cat_rank_by_name.get(a["name"], 9999), a["name"]))
            for i, a in enumerate(ordered, start=1):
                b = brand_for_name(brands, a["name"])
                rows.append({
                    "rank": i, "name": a["name"],
                    "local_slug": b["slug"] if b else None,
                    "kind": b["kind"] if b else None, "operator": b["operator"] if b else None,
                    "mentions": a["mentions"], "trials": a["trials"], "score": None, "stdev": None,
                })
            scores_missing = any(r.get("score") is None for r in rows)
            ranking_complete = bool(rows) and not scores_missing
            ranking_note = (
                "최근 4주 언급 수(cells_4w)가 많은 순서입니다. 언급 수가 같으면 공동 선두로 적고, 나열 순서는 카테고리 순위 기준 정렬입니다. 질문별 점수는 제공되지 않습니다."
                if rows else "이 질문의 순위 데이터가 아직 없습니다.")

        # 질문 원문 JSON의 entities[].slug 로 만든 GenRank 엔티티 원문 주소(행마다 1:1)
        ent_slug_by_name = {e.get("name"): e.get("slug") for e in (doc.get("entities") or [])
                            if e.get("name") and e.get("slug")}
        for r in rows:
            gs = ent_slug_by_name.get(r["name"])
            r["entity_slug"] = gs
            r["genrank_url"] = f"{origin}/ko-kr/e/{gs}" if gs else None

        window_trials = max((r.get("trials") or 0 for r in rows), default=0)
        # 공동 선두와 정렬 위치를 구분한다 — 언급 수가 같으면 둘 다 '공동 선두'이고, 나열 순서(정렬 위치)는 별도로 적는다.
        top_ment = max((r.get("mentions") or 0 for r in rows), default=0)
        tied = [r for r in rows if top_ment > 0 and (r.get("mentions") or 0) == top_ment]
        leader_word = "공동 선두" if len(tied) > 1 else "선두"
        for i, r in enumerate(rows, start=1):
            r["position"] = i
            ment, tri = r.get("mentions"), r.get("trials")
            r["leader"] = leader_word if (top_ment > 0 and ment == top_ment) else None
            if ment is not None and tri:
                r["mention_label"] = f"{ment}/{tri}회" + (f" · {r['leader']}" if r["leader"] else "")
            else:
                r["mention_label"] = None
            r["sort_label"] = f"카테고리 순위 기준 정렬 {i}번째"
        question_views.append({
            "slug": slug,
            "text": q["text"],
            "status": q.get("status", "active"),
            "replaced_by": q.get("replaced_by"),
            "genrank_url": f"{origin}/ko-kr/q/{slug}",
            "rows": rows,
            "ranking_complete": ranking_complete,
            "ranking_note": ranking_note,
            "scores_missing": scores_missing,
            "window_trials": window_trials,
            "top_mentions": top_ment,
            "leader_word": leader_word if tied else None,
            "tied_names": "·".join(r["name"] for r in tied[:4]),
            "derived": dv,
            "responses": responses,
            "has_responses": any(r["text"] and r["status"] == "ok" for r in responses),
            "total_answers": dv.get("total", 0),
            "seed": meta.get("source") == "seed",
        })

    # ---------------- 카테고리 순위 ----------------
    category_ranking = []
    for r in rankings_doc.get("rankings", []):
        b = brand_for_name(brands, r["name"])
        seed_row = str(r.get("id") or "").startswith("seed:") or not r.get("slug")
        category_ranking.append({
            "rank": r["rank"], "name": r["name"], "score": r.get("score"),
            "previous_rank": r.get("previous_rank"),
            "local_slug": b["slug"] if b else None,
            "kind": b["kind"] if b else None,
            "genrank_slug": None if seed_row else r.get("slug"),
            "genrank_url": None if seed_row else f"{origin}/ko-kr/e/{r['slug']}",
        })
    category_ranking.sort(key=lambda r: r["rank"])

    # ---------------- 브랜드 10 ----------------
    q1_slug = brands_doc.get("question_slug", "finance-tax-best-general")
    q1_doc = qdocs.get(q1_slug) or {}
    q1_cells = (q1_doc.get("cells_4w") or {}).get("cells", [])
    q1_window = {"from_week": (q1_doc.get("cells_4w") or {}).get("from_week"),
                 "to_week": (q1_doc.get("cells_4w") or {}).get("to_week")}
    q1_models = {m["model_id"]: m["name"] for m in (q1_doc.get("models") or models)}

    brands_out = []
    for b in brands:
        fee = next((x for x in fees.get("apps", []) if x["slug"] == b["slug"]), None)
        ent_doc = load_json(week_dir / f"entity-{b['slug']}.json", default=None)
        ent = (ent_doc or {}).get("entity") or {}

        appearances = []
        for qv in question_views:
            row = next((r for r in qv["rows"] if r["local_slug"] == b["slug"]), None)
            if row:
                appearances.append({
                    "slug": qv["slug"], "text": qv["text"], "rank": row["rank"],
                    "mentions": row.get("mentions"), "trials": row.get("trials"),
                    "score": row.get("score"), "stdev": row.get("stdev"),
                    "complete": qv["ranking_complete"],
                    "position": row.get("position"), "leader": row.get("leader"),
                    "mention_label": row.get("mention_label"), "sort_label": row.get("sort_label"),
                    "top_mentions": qv.get("top_mentions"), "leader_word": qv.get("leader_word"),
                    "tied_names": qv.get("tied_names"),
                })
        q1row = next((a for a in appearances if a["slug"] == q1_slug), None)
        cat_row = next((r for r in category_ranking if r.get("local_slug") == b["slug"]), None)

        # 이번 주 질문 1 원문의 엔티티 목록에서 이 브랜드의 정확한 엔티티를 먼저 고른다.
        # /entities/search 첫 후보는 동명이인(가계부 '덧셈'·법인 '토스인컴')일 수 있어
        # overview 파일(entity-{slug}.json)의 id 를 그대로 믿지 않는다.
        q1_ents = q1_doc.get("entities") or []
        q1_ent = None
        if b.get("genrank_slug"):
            q1_ent = next((x for x in q1_ents if x.get("slug") == b["genrank_slug"]), None)
        if q1_ent is None:
            q1_ent = next((x for x in q1_ents
                           if x.get("name") == b["name"] or x.get("name") in b.get("aliases", [])), None)
        ent_id = (q1_ent or {}).get("id") or ent.get("id")
        by_ent = [c for c in q1_cells if ent_id and c.get("entity_id") == ent_id]
        # overview 파일이 다른 동명 엔티티(예: 가계부 '덧셈')를 가리키면 그 설명·웹사이트는 쓰지 않는다.
        ent_same = ent if (ent.get("id") and ent.get("id") == ent_id) else {}
        per_model = [{
            "model_id": c["model_id"],
            "name": q1_models.get(c["model_id"], c["model_id"]),
            "trials": c.get("trials"), "mentions": c.get("mentions"),
            "mean_rank": c.get("mean_rank"),
        } for c in by_ent]
        # 답변 안 평균 순번 — AI별 mean_rank(4주 창)를 언급 횟수로 가중 평균한 값(GenRank cells_4w 만 사용).
        _mr_w = sum((c.get("mentions") or 0) * c.get("mean_rank") for c in by_ent
                    if (c.get("mentions") or 0) and c.get("mean_rank") is not None)
        _mr_m = sum((c.get("mentions") or 0) for c in by_ent if c.get("mean_rank") is not None)
        q1_mean_rank = round(_mr_w / _mr_m, 2) if _mr_m else None

        # 카테고리 순위표(rankings.json)의 slug 가 실제 순위가 붙은 원문 엔티티다.
        # 엔티티 overview 의 slug 가 다른 동명 엔티티를 가리키는 경우(예: 덧셈·토스인컴)가 있어
        # 순위 slug → 질문 1 원문 엔티티 slug → brands.json genrank_slug 순으로 고른다.
        rank_slug = None
        if cat_row and cat_row.get("genrank_url"):
            rank_slug = cat_row["genrank_url"].rsplit("/", 1)[-1]
        gslug = (rank_slug or (q1_ent or {}).get("slug") or b.get("genrank_slug") or ent.get("slug")
                 or None)  # 시드에서는 null — 라이브에서만 GenRank 엔티티 주소가 생긴다
        brands_out.append({
            "slug": b["slug"], "name": b["name"], "aliases": b.get("aliases", []),
            "kind": b["kind"], "operator": b.get("operator"), "official_url": b.get("official_url"),
            "fee": fee,
            "entity_slug": gslug,
            "genrank_url": f"{origin}/ko-kr/e/{gslug}" if gslug else None,
            "q1": q1row,
            "appearances": appearances,
            "category_rank": cat_row,
            "per_model": per_model,
            "q1_mean_rank": q1_mean_rank,
            "website": ent_same.get("website"),
            "description": ent_same.get("description"),
        })

    cat = load_json(week_dir / "category.json").get("category", {})
    category = {
        "key": cat.get("key", site["category_key"]),
        "name_ko": cat.get("name_ko", "세금 신고 소프트웨어"),
        "questions": cat.get("questions"),
        "brands": cat.get("brands"),
        "genrank_url": f"{origin}/ko-kr/c/{site['category_key']}",
    }

    return {
        "site": site,
        "week": week,
        "week_range": week_range(week),
        "week_number_rule": WEEK_NUMBER_RULE,
        "week_label": meta.get("week_label") or week,
        "week_label_short": meta.get("week_label") or week,
        "source": meta.get("source", "seed"),
        "generated_at": meta.get("generated_at"),
        "methodology_version": meta.get("methodology_version"),
        "verification": meta.get("verified", {}),
        "notes": meta.get("notes", []),
        "index": index,
        "freshness": index.get("last_fetch") or {},
        "refresh_run": load_json(data_dir / "refresh-run.json", default=None),
        "category": category,
        "category_ranking": category_ranking,
        "category_total": rankings_doc.get("total"),
        "primary_question_slug": q1_slug,
        "q1_window": q1_window,
        "questions": question_views,
        "models": models,
        "derived": derived,
        "brands": brands_out,
        "fees": fees,
        "verified": verified,
        "streak": (verified or {}).get("streak"),
        "history": {
            "weeks": [w.get("week_start") for w in history_doc.get("weeks", [])],
            "entities": {e.get("id"): {"slug": e.get("slug"), "name": e.get("name"),
                                        "current_rank": e.get("current_rank")}
                         for e in history_doc.get("entities", [])},
            "points": history_doc.get("points", []),
        },
        "methodology_url": methodology_doc.get("url") or f"{origin}/methodology",
        # 공개 페이지 확인값(panel)이 없는 주(라이브 수집 주)는 API /models 가중치로 같은 표를 만든다.
        "panel": (verified or {}).get("panel") or [
            {"model_id": m.get("model_id"), "name": m.get("name"),
             "weight_percent": round(float(m.get("weight") or 0) * 100, 1)}
            for m in models
        ],
        "counts": {
            "public": sum(1 for b in brands if b["kind"] == "public"),
            "private": sum(1 for b in brands if b["kind"] == "private"),
            "brands": len(brands),
            "questions": len(question_views),
        },
    }
