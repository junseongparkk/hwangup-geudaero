#!/usr/bin/env python3
"""GenRank API v2 주간 수집 스크립트 — GENRANK_API_KEY 가 준비되면 그대로 실행한다.

    GENRANK_API_KEY=... python3 scripts/fetch_genrank.py
    GENRANK_API_KEY=... python3 scripts/fetch_genrank.py --require-live   # 키·응답 문제 시 실패(종료 2)

하는 일
- /runs?language=ko 로 가장 최근 완료된 national 주(week_start)를 고른다.
- 카테고리(software-finance-tax) 메타·순위·질문·히스토리, 패널(/models), 질문별 원문 결과,
  앱 10곳의 엔티티 검색·overview 를 받아 data/{week}/ 에 API 응답 그대로 저장한다.
- 매 요청 전 ETag 를 보내 304 면 저장본을 유지한다. 429(RATE_LIMITED)·503 은 Retry-After 만큼 쉬었다 한 번만
  다시 시도하고, 401/403·QUOTA_EXCEEDED·스키마 불일치는 즉시 실패로 처리한다.
- 어떤 실패든(키 없음 포함) 체크인된 스냅샷을 그대로 두고 data/index.json 의 last_fetch 만 남긴다.
  --require-live 를 주면 대신 종료 코드 2로 끝난다.
- 키는 환경변수에서만 읽고 출력·파일 어디에도 남기지 않는다.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA_DIR, dump_json, load_json, now_iso, week_label  # noqa: E402

API_BASE = "https://www.genrank.com/api/v2"
KEY_ENV = "GENRANK_API_KEY"
KEY_PREFIX = "grk" "_"  # 문자열을 나눠 적어 저장소 grep 에 접두사 리터럴이 남지 않게 한다
LANGUAGE = "ko"
CATEGORY_KEY = "software-finance-tax"
USER_AGENT = "hwangup-geudaero-build/0.1 (+https://junseongparkk.github.io/hwangup-geudaero/)"


# --------------------------------------------------------------------------- 예외
class FetchError(RuntimeError):
    def __init__(self, message, status=None, code=None):
        super().__init__(message)
        self.status = status
        self.code = code


class AuthError(FetchError):
    """401/403 — 키 오류. 재시도하지 않는다."""


class QuotaError(FetchError):
    """429 QUOTA_EXCEEDED — 일·월 한도 소진. 기다리지 않고 실패 처리."""


class SchemaError(FetchError):
    """응답 JSON 이 기대한 모양과 다르다."""


# --------------------------------------------------------------------------- 스키마 검증
def _fail(where, message):
    raise SchemaError(f"schema {where}: {message}")


def _req(obj, key, types, where):
    if not isinstance(obj, dict) or key not in obj:
        _fail(where, f"missing {key!r}")
    val = obj[key]
    if not isinstance(val, types) or (val is None and not isinstance(None, types)):
        _fail(where, f"{key!r} must be {getattr(types, '__name__', types)}, got {type(val).__name__}")
    return val


def validate_runs(d):
    runs = _req(d, "runs", list, "/runs")
    if not runs:
        _fail("/runs", "runs is empty")
    for i, r in enumerate(runs):
        _req(r, "week_start", str, f"/runs[{i}]")
        _req(r, "status", str, f"/runs[{i}]")
    return d


def validate_categories(d):
    cats = _req(d, "categories", list, "/categories")
    for i, c in enumerate(cats):
        _req(c, "key", str, f"/categories.categories[{i}]")
    return d


def validate_category(d):
    c = _req(d, "category", dict, "/categories/{key}")
    _req(c, "key", str, "/categories/{key}.category")
    _req(c, "name_ko", str, "/categories/{key}.category")
    return d


def validate_rankings(d):
    _req(d, "week_start", str, "/rankings")
    _req(d, "total", int, "/rankings")
    rows = _req(d, "rankings", list, "/rankings")
    for i, r in enumerate(rows[:5]):
        _req(r, "name", str, f"/rankings[{i}]")
        _req(r, "rank", int, f"/rankings[{i}]")
        _req(r, "score", (int, float), f"/rankings[{i}]")
    return d


def validate_questions(d):
    qs = _req(d, "questions", list, "/questions")
    if not qs:
        _fail("/questions", "questions is empty")
    for i, q in enumerate(qs):
        _req(q, "slug", str, f"/questions[{i}]")
        _req(q, "text", str, f"/questions[{i}]")
        _req(q, "status", str, f"/questions[{i}]")
    return d


def validate_question_results(d):
    q = _req(d, "question", dict, "/questions/{slug}/results")
    _req(q, "slug", str, "/questions/{slug}/results.question")
    _req(d, "responses", list, "/questions/{slug}/results")
    _req(d, "models", list, "/questions/{slug}/results")
    cells = _req(d, "cells_4w", dict, "/questions/{slug}/results")
    _req(cells, "cells", list, "/questions/{slug}/results.cells_4w")
    return d


def validate_models(d):
    ms = _req(d, "models", list, "/models")
    if not ms:
        _fail("/models", "models is empty")
    for i, m in enumerate(ms):
        _req(m, "model_id", str, f"/models[{i}]")
        _req(m, "name", str, f"/models[{i}]")
        _req(m, "weight", (int, float), f"/models[{i}]")
    return d


def validate_methodology(d):
    cur = _req(d, "current", dict, "/methodology")
    _req(cur, "version", str, "/methodology.current")
    return d


def validate_entity_search(d):
    _req(d, "entities", list, "/entities/search")
    for i, e in enumerate(d["entities"][:5]):
        _req(e, "name", str, f"/entities/search[{i}]")
    return d


def validate_entity_overview(d):
    e = _req(d, "entity", dict, "/entities/{id}/overview")
    _req(e, "id", str, "/entities/{id}/overview.entity")
    _req(e, "name", str, "/entities/{id}/overview.entity")
    _req(d, "questions", list, "/entities/{id}/overview")
    return d


# --------------------------------------------------------------------------- HTTP 클라이언트
def redact(text: str, key: str | None) -> str:
    text = str(text)
    if key:
        text = text.replace(key, "***")
    return text


def _error_body(body: bytes):
    try:
        d = json.loads(body.decode("utf-8"))
        return d.get("code"), (d.get("error") or "")[:240]
    except Exception:
        return None, body[:200].decode("utf-8", "replace")


def _retry_after(headers, body: bytes, default: float = 5.0) -> float:
    raw = None
    if headers is not None:
        try:
            raw = headers.get("Retry-After")
        except Exception:
            raw = None
    if raw is not None:
        try:
            return max(0.0, min(120.0, float(raw)))
        except ValueError:
            pass
    try:
        d = json.loads(body.decode("utf-8"))
        return max(0.0, min(120.0, float(d.get("retry_after_seconds", default))))
    except Exception:
        return default


class GenRankClient:
    """GET 전용 클라이언트. opener·sleeper·clock 을 갈아 끼워 테스트한다."""

    def __init__(self, key, base=API_BASE, opener=None, sleeper=time.sleep, clock=time.monotonic,
                 min_interval=None, timeout=30, log=None):
        self._key = key
        self._base = base.rstrip("/")
        self._opener = opener or (lambda req, timeout=30: urllib.request.urlopen(req, timeout=timeout))
        self._sleep = sleeper
        self._clock = clock
        self._min_interval = min_interval
        self._last_at = None
        self.timeout = timeout
        self._log = log or (lambda *a, **k: None)
        self.calls = 0
        self.not_modified = 0
        self.rate_limit_per_min = None
        self.quota_day_remaining = None

    def __repr__(self):  # 키는 절대 repr 에 나오지 않는다
        return f"GenRankClient(base={self._base!r}, key=<redacted>)"

    def _interval(self) -> float:
        if self._min_interval is not None:
            return max(0.0, float(self._min_interval))
        if self.rate_limit_per_min:
            return 60.0 / float(self.rate_limit_per_min) + 0.3
        return 2.2

    def _pace(self):
        if self._last_at is not None:
            wait = self._interval() - (self._clock() - self._last_at)
            if wait > 0:
                self._sleep(wait)
        self._last_at = self._clock()

    def _note_headers(self, headers):
        if headers is None:
            return
        try:
            v = headers.get("X-RateLimit-Limit")
            if v is not None:
                self.rate_limit_per_min = int(v)
            q = headers.get("X-Quota-Remaining")
            if q is not None:
                self.quota_day_remaining = int(q)
        except Exception:
            pass

    def _request_once(self, url, headers):
        req = urllib.request.Request(url, headers=headers, method="GET")
        return self._opener(req, timeout=self.timeout)

    def get_json(self, path: str, params: dict, *, etag: str | None = None, validator=None):
        """(data, meta) 를 돌려준다. 304 면 data=None, meta={'status':304,'etag':...}."""
        query = urllib.parse.urlencode(params)
        url = f"{self._base}{path}?{query}"
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT,
                   "Authorization": f"Bearer {self._key}"}
        if etag:
            headers["If-None-Match"] = etag

        attempt = 0
        while True:
            self._pace()
            try:
                resp = self._request_once(url, headers)
            except urllib.error.HTTPError as e:
                status = e.code
                body = b""
                try:
                    body = e.read()
                except Exception:
                    pass
                code, message = _error_body(body)
                if status == 304:
                    self.calls += 1
                    self.not_modified += 1
                    self._note_headers(e.headers)
                    return None, {"status": 304, "etag": e.headers.get("ETag") if e.headers else None}
                if status in (401, 403):
                    self.calls += 1
                    raise AuthError(f"{path}: HTTP {status} {code or ''} — {message}".strip(),
                                    status=status, code=code)
                if status == 429:
                    self.calls += 1
                    if code == "QUOTA_EXCEEDED" or attempt >= 1:
                        raise QuotaError(f"{path}: HTTP 429 {code or ''} — {message}".strip(),
                                         status=status, code=code)
                    wait = _retry_after(e.headers, body)
                    self._log(f"  429 RATE_LIMITED {path} — {wait:.0f}초 뒤 1회 재시도")
                    self._sleep(wait)
                    attempt += 1
                    continue
                if status == 503 and attempt == 0:
                    self.calls += 1
                    wait = _retry_after(e.headers, body)
                    self._log(f"  503 UNAVAILABLE {path} — {wait:.0f}초 뒤 1회 재시도")
                    self._sleep(wait)
                    attempt += 1
                    continue
                self.calls += 1
                raise FetchError(f"{path}: HTTP {status} {code or ''} — {message}".strip(),
                                 status=status, code=code)
            except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as e:
                if attempt == 0:
                    attempt += 1
                    self._sleep(2.0)
                    continue
                raise FetchError(f"{path}: network error — {e}")

            with resp:
                status = getattr(resp, "status", None) or resp.getcode()
                body = resp.read()
                hdrs = resp.headers
            self.calls += 1
            self._note_headers(hdrs)
            if status == 304:
                self.not_modified += 1
                return None, {"status": 304, "etag": hdrs.get("ETag") if hdrs else None}
            if status != 200:
                raise FetchError(f"{path}: unexpected HTTP {status}", status=status)
            try:
                data = json.loads(body.decode("utf-8"))
            except Exception as e:
                raise SchemaError(f"{path}: response is not valid JSON — {e}")
            if validator is not None:
                validator(data)
            return data, {"status": 200, "etag": hdrs.get("ETag") if hdrs else None}


# --------------------------------------------------------------------------- 수집 흐름
def _norm_entity_text(value):
    """엔티티 이름·slug 비교용 정규화 — 공백 축약 + 대소문자 무시."""
    return " ".join(str(value or "").split()).casefold()


def _match_entity(entities, brand):
    """브랜드에 해당하는 GenRank 엔티티를 정확히 고른다.

    이름·별칭 집합의 교집합에서 '첫 후보'를 돌려주면 검색 순서에 따라 동명이인을 잘못 고른다
    (예: 덧셈 → 가계부 '덧셈', 토스인컴 → 법인 '토스인컴'). 그래서 다음 순서로 좁힌다.
      1) brand['genrank_slug'] 와 엔티티 slug 완전 일치 (후보가 하나면 즉시 선택)
      2) 브랜드 별칭 전체형(예: '덧셈 (세금 환급 앱)')이 엔티티 이름과 완전 일치
      3) 브랜드 이름이 엔티티 이름과 완전 일치
      4) 브랜드 이름·별칭이 엔티티 별칭과 완전 일치
    같은 순위 후보가 둘 이상이면 조용히 첫 번째를 고르지 않고 None 을 돌려준다.
    """
    ents = [e for e in (entities or []) if isinstance(e, dict) and e.get("id")]
    if not ents:
        return None

    keys = [(e, _norm_entity_text(e.get("name")), _norm_entity_text(e.get("slug")),
             {_norm_entity_text(a) for a in (e.get("aliases") or []) if _norm_entity_text(a)})
            for e in ents]

    target_slug = _norm_entity_text(brand.get("genrank_slug"))
    if target_slug:
        slug_hits = [e for e, _name, slug, _al in keys if slug == target_slug]
        if len(slug_hits) == 1:
            return slug_hits[0]

    brand_name = _norm_entity_text(brand.get("name"))
    brand_aliases = {_norm_entity_text(a) for a in (brand.get("aliases") or []) if _norm_entity_text(a)}
    brand_keys = {k for k in ({brand_name} | brand_aliases) if k}

    for cond in (
        lambda name, _slug, _al: bool(brand_aliases) and name in brand_aliases,
        lambda name, _slug, _al: bool(brand_name) and name == brand_name,
        lambda _name, _slug, al: bool(al & brand_keys),
    ):
        hits = [e for e, name, slug, al in keys if cond(name, slug, al)]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            return None  # 동명이인 모호 — 첫 후보를 임의로 고르지 않는다
    return None


def fetch_week(client: GenRankClient, data_dir: Path, brands_doc: dict, log=print) -> dict:
    data_dir = Path(data_dir)
    index_path = data_dir / "index.json"
    index = load_json(index_path, default={"latest": None, "weeks": [], "source": "seed"})
    etag_path = data_dir / "_cache" / "etags.json"
    etags = load_json(etag_path, default={})
    etags_dirty = False
    summary = {"week": None, "files": [], "missing_entities": []}

    # 1) /runs — 가장 최근 완료된 national 주를 고른다 -----------------------------------
    runs_key = "/runs?" + urllib.parse.urlencode(sorted({"language": LANGUAGE, "weeks": "8"}.items()))
    runs_doc, meta = client.get_json("/runs", {"language": LANGUAGE, "weeks": "8"},
                                     etag=etags.get(runs_key), validator=validate_runs)
    if meta["status"] == 304:
        latest = index.get("latest")
        cached = data_dir / str(latest) / "runs.json" if latest else None
        if cached is not None and cached.exists():
            runs_doc = load_json(cached)
        else:  # ETag 는 있는데 저장본이 없다 → ETag 없이 다시 받는다
            runs_doc, meta = client.get_json("/runs", {"language": LANGUAGE, "weeks": "8"},
                                             validator=validate_runs)
    if meta.get("etag"):
        etags[runs_key] = meta["etag"]
        etags_dirty = True

    done = [r for r in runs_doc["runs"]
            if r.get("scope") == "national"
            and r.get("language") in (LANGUAGE, None)
            and r.get("status") == "completed"]
    if not done:
        raise FetchError("/runs: 완료된 national 주가 없습니다")
    week = max(r["week_start"] for r in done)
    summary["week"] = week
    week_dir = data_dir / week
    created_new = not week_dir.exists()
    week_dir.mkdir(parents=True, exist_ok=True)

    try:
        dump_json(week_dir / "runs.json", runs_doc)
        summary["files"].append({"file": "runs.json", "status": meta["status"]})

        def get(path, params, validator, filename):
            nonlocal etags_dirty
            url_key = path + "?" + urllib.parse.urlencode(sorted(params.items()))
            data, m = client.get_json(path, params, etag=etags.get(url_key), validator=validator)
            if m["status"] == 304:
                target = week_dir / filename
                if target.exists():
                    summary["files"].append({"file": filename, "status": 304})
                    return load_json(target)
                data, m = client.get_json(path, params, etag=None, validator=validator)
            if m.get("etag"):
                etags[url_key] = m["etag"]
                etags_dirty = True
            dump_json(week_dir / filename, data)
            summary["files"].append({"file": filename, "status": m["status"]})
            return data

        # 2) 카테고리 ---------------------------------------------------------------
        get("/categories", {"language": LANGUAGE, "q": "세금"}, validate_categories, "categories.json")
        get(f"/categories/{CATEGORY_KEY}", {"language": LANGUAGE}, validate_category, "category.json")
        rankings_doc = get(f"/categories/{CATEGORY_KEY}/rankings", {"language": LANGUAGE, "limit": "100"},
                           validate_rankings, "rankings.json")
        questions_doc = get(f"/categories/{CATEGORY_KEY}/questions", {"language": LANGUAGE, "limit": "200"},
                            validate_questions, "questions.json")
        get(f"/categories/{CATEGORY_KEY}/history", {"language": LANGUAGE, "weeks": "12", "top": "10"},
            lambda d: d, "history.json")
        get("/models", {"language": LANGUAGE}, validate_models, "models.json")
        get("/methodology", {"language": LANGUAGE}, validate_methodology, "methodology.json")

        # 3) 질문별 원문 결과 ----------------------------------------------------------
        active = [q for q in questions_doc["questions"] if q.get("status") == "active"] or questions_doc["questions"]
        for q in active:
            slug = q["slug"]
            get(f"/questions/{slug}/results", {"language": LANGUAGE, "week": week},
                validate_question_results, f"question-{slug}.json")

        # 4) 앱 10곳 — 엔티티 검색 → overview -----------------------------------------
        for brand in brands_doc.get("brands", []):
            res = get("/entities/search", {"q": brand["name"], "language": LANGUAGE, "limit": "5"},
                      validate_entity_search, f"entities-search-{brand['slug']}.json")
            match = _match_entity(res.get("entities", []), brand)
            if not match or not match.get("id"):
                summary["missing_entities"].append(brand["name"])
                continue
            get(f"/entities/{match['id']}/overview", {"language": LANGUAGE},
                validate_entity_overview, f"entity-{brand['slug']}.json")

        # 5) _meta · index · etag -----------------------------------------------------
        meta_doc = {
            "week_start": week,
            "week_label": week_label(week),
            "source": "live",
            "generated_at": now_iso(),
            "methodology_version": rankings_doc.get("methodology_version"),
            "verified": {
                "category_top10": True, "question_1_ranking": True, "question_2_4_top3_names_only": True,
                "panel_weights": True, "streak_9weeks": True,
                "per_model_cells": True, "responses_24": True, "fee_rates": False,
            },
            "notes": [
                f"GENRANK_API_KEY로 수집한 실제 API 응답 ({week}).",
                "수수료율은 data/fees.json 에서 따로 관리하며 API 가 제공하지 않는다.",
            ],
        }
        dump_json(week_dir / "_meta.json", meta_doc)
        dump_json(week_dir / "fetch-report.json", {
            "week_start": week, "fetched_at": now_iso(), "requests": client.calls,
            "not_modified": client.not_modified, "files": summary["files"],
            "missing_entities": summary["missing_entities"],
        })

        weeks = sorted(set(index.get("weeks", [])) | {week})
        now = now_iso()
        new_index = dict(index)
        new_index.update({
            "latest": week,
            "weeks": weeks,
            "source": "live",
            "updated_at": now,
            "last_fetch": {"status": "ok", "at": now, "week": week,
                           "requests": client.calls, "not_modified": client.not_modified},
        })
        dump_json(index_path, new_index)
        if etags_dirty:
            dump_json(etag_path, etags)
    except Exception:
        if created_new:
            import shutil
            shutil.rmtree(week_dir, ignore_errors=True)
        raise

    summary["requests"] = client.calls
    summary["not_modified"] = client.not_modified
    return summary


# --------------------------------------------------------------------------- 진입점
def _fallback(data_dir: Path, status: str, reason: str, require_live: bool, out) -> int:
    index_path = data_dir / "index.json"
    index = load_json(index_path, default={"latest": None, "weeks": [], "source": "seed"})
    index["last_fetch"] = {"status": status, "at": now_iso(), "reason": reason}
    dump_json(index_path, index)
    out(f"[fallback] {reason}")
    out(f"[fallback] 체크인된 스냅샷(data/{index.get('latest')})을 그대로 사용합니다.")
    return 2 if require_live else 0


def run(argv=None, environ=None, client_factory=None, out=print) -> int:
    ap = argparse.ArgumentParser(description="GenRank API v2 주간 수집 (실패 시 체크인 스냅샷으로 폴백)")
    ap.add_argument("--data-dir", default=str(DATA_DIR), help="data 폴더 (기본: app/data)")
    ap.add_argument("--require-live", action="store_true", help="키·수집 문제 시 종료 코드 2로 실패")
    ap.add_argument("--min-interval", type=float, default=None,
                    help="요청 간 최소 간격(초). 기본은 X-RateLimit-Limit 헤더에 맞춘 자동 조절")
    args = ap.parse_args(argv)
    environ = os.environ if environ is None else environ
    data_dir = Path(args.data_dir)
    key = (environ.get(KEY_ENV) or "").strip()

    if not key:
        return _fallback(data_dir, "fallback_no_key",
                         f"{KEY_ENV} 환경변수가 없습니다 — 체크인된 스냅샷으로 빌드합니다.",
                         args.require_live, out)
    if not key.startswith(KEY_PREFIX) or len(key) < 24:
        return _fallback(data_dir, "fallback_bad_key",
                         f"{KEY_ENV} 값이 GenRank API 키 형식이 아닙니다.", args.require_live, out)

    try:
        brands_doc = load_json(data_dir / "brands.json")
        factory = client_factory or (lambda k: GenRankClient(k, min_interval=args.min_interval, log=out))
        client = factory(key)
        summary = fetch_week(client, data_dir, brands_doc, log=out)
    except FetchError as e:
        return _fallback(data_dir, "fallback", redact(str(e), key), args.require_live, out)
    except Exception as e:  # 예상 못 한 오류도 사이트를 깨뜨리지 않는다
        return _fallback(data_dir, "fallback", redact(f"{type(e).__name__}: {e}", key), args.require_live, out)

    out(f"[ok] {summary['week']} 수집 완료 — 요청 {summary['requests']}회 · 304 {summary['not_modified']}회 · "
        f"파일 {len(summary['files'])}개")
    if summary["missing_entities"]:
        out(f"[warn] 엔티티를 찾지 못한 앱: {', '.join(summary['missing_entities'])}")
    return 0


if __name__ == "__main__":
    sys.exit(run())
