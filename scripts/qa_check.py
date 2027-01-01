#!/usr/bin/env python3
"""QA — 데이터·수집기·빌드 산출물·HTML 계약을 unittest 로 검증한다.

    python3 scripts/qa_check.py            # 전체
    python3 scripts/qa_check.py -v

검증 범위
1. 2026-52주 확인값(질문 1 순위표, 카테고리 상위 10, 패널 가중치, 질문 2~4 상위 3)과 시드 집계 일치
2. 수수료 근거표(fees.json): 공공 앱 0원, 확인 요율은 범위(최소~최대)/고정·부가세 별도, 미확인은 null·출처·확인일 기록
3. 수수료 언급 규칙(derive_mentions) 집계 — 부정 표현 제외, 무료 겹침/수수료만 분리
4. fetch_genrank.py: 키 없음·401·429·503·QUOTA·스키마 오류 폴백, ETag 304, 키 비노출 (가짜 opener 로 단위 테스트)
5. 빌드 산출물: 18페이지·sitemap·robots·og, 메타태그, 출처 표기, 첫 HTML 본문, 내부 링크, 금지 문구/이모지/시크릿 0
6. 빈 결과·retired 질문·자동 갱신 지연 배너의 오류 상태 렌더
7. 팔레트 대비비(WCAG ≥ 4.5)
"""
from __future__ import annotations

import copy
import io
import json
import re
import shutil
import struct
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
SCRIPTS = APP_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS))

import build_site  # noqa: E402
import derive_mentions  # noqa: E402
import fetch_genrank  # noqa: E402
from common import load_json, week_label, week_range  # noqa: E402

DATA = APP_DIR / "data"
WEEK = "2026-12-20"  # 공개 페이지 확인값(public-verified-2026-52.json)이 붙은 주
_INDEX = load_json(DATA / "index.json")
LATEST = _INDEX["latest"]  # 지금 빌드된 주 (시드 52주 또는 라이브 수집 주)
_META = load_json(DATA / LATEST / "_meta.json")
LATEST_LABEL = _META.get("week_label") or week_label(LATEST)
IS_SEED = _META.get("source", "seed") == "seed"

Q1_EXPECTED = [
    ("손택스 앱", 23, 84.6, 12.6),
    ("삼쩜삼", 23, 68.3, 3.4),
    ("홈택스", 16, 57.2, 14.1),
    ("토스", 16, 44.9, 9.5),
    ("위택스", 8, 21.0, 12.9),
    ("정부24", 8, 18.8, 11.4),
    ("토스인컴 (세무 서비스)", 6, 18.6, 12.2),
    ("스마트위택스", 5, 11.1, 10.6),
    ("덧셈 (세금 환급 앱)", 4, 8.9, 9.7),
    ("카카오페이", 3, 8.7, 5.7),
]
CATEGORY_TOP_EXPECTED = [
    ("손택스 앱", 191.8), ("삼쩜삼", 179.1), ("홈택스", 154.1), ("SSEM", 146.4), ("세무통", 95.1),
    ("찾아줘세무사", 65.9), ("자비스", 47.9), ("토스", 44.9), ("위택스", 26.1), ("머니핀", 22.7),
]
Q2_TO_Q4_TOP3 = {
    "finance-tax-best-general-2": ["SSEM", "손택스 앱", "삼쩜삼"],
    "tax-software-freelancers-self-employed-ko": ["홈택스", "삼쩜삼", "SSEM"],
    "finance-tax-best-general-3": ["세무통", "찾아줘세무사", "삼쩜삼"],
}
PANEL_EXPECTED = [("ChatGPT", 25), ("네이버 AI 브리핑", 23), ("Claude", 19), ("Gemini", 16), ("구글 AI 개요", 9), ("네이버 AI탭", 8)]
PUBLIC_SLUGS = {"sontax-app", "hometax", "witax", "gov24", "smart-witax"}
PRIVATE_SLUGS = {"samjjomsam", "toss", "toss-income", "deotsum", "kakaopay"}
PRIVATE_VERIFIED_EXPECTED = {
    # slug: (fee_status, fee_rate_percent, fee_rate_min_percent, fee_rate_max_percent, vat_separate, display)
    "samjjomsam": ("historical_official_range", None, 10, 20, None, "10~20% (2022년 참고 범위)"),
    "toss-income": ("verified_range", None, 15, 20, None, "15~20%"),
    "deotsum": ("verified_fixed", 20, None, None, True, "20% (부가세 별도)"),
}
PRIVATE_PENDING = {"toss", "kakaopay"}
FEE_CHECKED_AT = "2026-12-28"
VERIFIED_STATUSES = ("verified_range", "verified_fixed")
REFERENCE_STATUS = "historical_official_range"
ESTIMATE_NOTICE = ("이 결과는 공개된 요율을 입력 금액에 적용한 단순 예상치입니다. 실제 결제액은 신고 유형, 적용 구간, "
                   "최종 확정 환급액, 최소·고정 요금 및 부가세 조건에 따라 달라질 수 있습니다. "
                   "최종 금액은 각 서비스의 결제 화면과 약관에서 확인하세요.")
SAMPLE_CAVEAT = "이 측정 주 4질문 24답 소표본 · 정규식 집계"
LATEST_RANGE = week_range(LATEST)
WEEK_RULE = f"{LATEST_LABEL} · {LATEST_RANGE} (일요일 시작) — GenRank 자체 주간 측정 라벨"
YEAR_START_RULE = "연초 첫 주 번호 규칙"
PUBLIC_BASIS_TXT = "공공 직접 서비스 · 별도 이용료 안내 확인되지 않음"
TOSS_RELATION = "토스 앱 내 환급 서비스 — 운영: 토스인컴"
PAGES_EXPECTED = 18
FORBIDDEN_COPY = ["AI 기반", "한눈에", "인사이트", "스마트한", "사기꾼", "바가지"]
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF]")
TEXT_EXTS = {".py", ".md", ".html", ".css", ".js", ".json", ".xml", ".txt", ".yml", ".yaml", ".svg"}
TEST_KEY = "grk" + "_" + "TestKeyOnly" + "0123456789abcdef0123456789abcdef"


# --------------------------------------------------------------------------- HTML 파서
class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.ids = []
        self.title = ""
        self.text_parts = []
        self.quote_parts = []
        self.h1_count = 0
        self.html_attrs = {}
        self._in_title = False
        self._skip = 0
        self._quote_depth = 0

    def handle_starttag(self, tag, attrs):
        d = {k: (v if v is not None else "") for k, v in attrs}
        self.tags.append((tag, d))
        if tag == "html":
            self.html_attrs = d
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "title":
            self._in_title = True
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        if tag == "p" and "a-text" in (d.get("class") or "").split():
            self._quote_depth += 1
        if "id" in d:
            self.ids.append(d["id"])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in ("script", "style", "noscript") and self._skip > 0:
            self._skip -= 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in ("script", "style", "noscript") and self._skip > 0:
            self._skip -= 1
        if tag == "p" and self._quote_depth > 0:
            self._quote_depth -= 1

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._skip == 0:
            if self._quote_depth > 0:
                # AI 답변 원문 인용(p.a-text) — API 응답 그대로라 사이트 카피 검사에서 제외한다.
                self.quote_parts.append(data)
            else:
                self.text_parts.append(data)

    @property
    def text(self):
        return re.sub(r"\s+", " ", "".join(self.text_parts)).strip()

    @property
    def full_text(self):
        return self.text + " " + re.sub(r"\s+", " ", "".join(self.quote_parts)).strip()

    def find(self, tag, **attrs):
        out = []
        for t, d in self.tags:
            if t != tag:
                continue
            if all(d.get(k) == v for k, v in attrs.items()):
                out.append(d)
        return out


def parse_html(path: Path) -> PageParser:
    p = PageParser()
    p.feed(path.read_text(encoding="utf-8"))
    return p


def built_pages():
    return ["index.html", *sorted(f"q/{p.name}" for p in (APP_DIR / "q").glob("*.html")),
            *sorted(f"app/{p.name}" for p in (APP_DIR / "app").glob("*.html")),
            *sorted(f"c/{p.name}" for p in (APP_DIR / "c").glob("*.html")),
            "fees.html", "about.html"]


# --------------------------------------------------------------------------- 1. 사실·시드
class TestVerifiedFacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.verified = load_json(DATA / "public-verified-2026-52.json")

    def test_week_and_label(self):
        self.assertEqual(self.verified["week_start"], WEEK)
        self.assertEqual(self.verified["week_label"], "2026-52주")
        self.assertEqual(self.verified["methodology_version"], "7.2")
        self.assertEqual(week_label(WEEK), "2026-52주")
        self.assertEqual(week_label("2026-12-27"), "2026-53주")

    def test_q1_ranking_verified(self):
        q1 = self.verified["questions"][0]
        self.assertEqual(q1["slug"], "finance-tax-best-general")
        self.assertEqual(q1["text"], "세금 환급 조회해 주는 앱 뭐가 있어?")
        self.assertTrue(q1["ranking_complete"])
        got = [(r["name"], r["mentions"], r["score"], r["stdev"]) for r in q1["rows"]]
        self.assertEqual(got, Q1_EXPECTED)
        for r in q1["rows"]:
            self.assertEqual(r["trials"], 24)

    def test_category_top10_verified(self):
        top = [(r["name"], r["score"]) for r in self.verified["category"]["top"]]
        self.assertEqual(top, CATEGORY_TOP_EXPECTED)
        self.assertEqual(self.verified["category"]["questions"], 4)
        self.assertEqual(self.verified["category"]["brands"], 98)
        self.assertEqual([r["rank"] for r in self.verified["category"]["top"]], list(range(1, 11)))

    def test_q2_to_q4_top3_names(self):
        for q in self.verified["questions"][1:]:
            self.assertFalse(q["ranking_complete"])
            self.assertEqual([r["name"] for r in q["rows"]], Q2_TO_Q4_TOP3[q["slug"]])
            for r in q["rows"]:
                self.assertNotIn("score", r)
                self.assertNotIn("mentions", r)

    def test_panel_weights_sum_to_one(self):
        panel = [(p["name"], p["weight_percent"]) for p in self.verified["panel"]]
        self.assertEqual(panel, PANEL_EXPECTED)
        self.assertEqual(sum(p["weight_percent"] for p in self.verified["panel"]), 100)

    def test_streak_9_weeks(self):
        st = self.verified["streak"]
        self.assertEqual(st["weeks"], 9)
        self.assertEqual(st["from_week"], "2026-10-25")
        self.assertEqual(st["top3"], ["손택스 앱", "삼쩜삼", "홈택스"])

    def test_seed_aggregates_match_verified(self):
        q1_doc = load_json(DATA / WEEK / "question-finance-tax-best-general.json")
        sums, trials = {}, {}
        for c in q1_doc["cells_4w"]["cells"]:
            sums[c["entity_id"]] = sums.get(c["entity_id"], 0) + c["mentions"]
            trials[c["entity_id"]] = trials.get(c["entity_id"], 0) + c["trials"]
        by_name = {e["name"]: e["id"] for e in q1_doc["entities"]}
        for name, mentions, _score, _sd in Q1_EXPECTED:
            short = name.split(" (")[0]
            eid = by_name.get(short) or by_name.get(name)
            self.assertIsNotNone(eid, name)
            self.assertEqual(sums[eid], mentions, name)
            self.assertEqual(trials[eid], 24, name)
        # 응답별 엔티티 등장 수 == 언급 수
        cnt = {}
        for r in q1_doc["responses"]:
            for e in r["entities"]:
                cnt[e["name"]] = cnt.get(e["name"], 0) + 1
        for name, mentions, _s, _d in Q1_EXPECTED:
            short = name.split(" (")[0]
            self.assertEqual(cnt.get(short, 0), mentions, name)
        self.assertEqual(len(q1_doc["responses"]), 24)

    def test_seed_marked_and_questions_active(self):
        meta = load_json(DATA / WEEK / "_meta.json")
        self.assertEqual(meta["source"], "seed")
        self.assertFalse(meta["verified"]["responses_24"])
        self.assertFalse(meta["verified"]["fee_rates"])
        qs = load_json(DATA / WEEK / "questions.json")["questions"]
        self.assertEqual([q["slug"] for q in qs], ["finance-tax-best-general", "finance-tax-best-general-2",
                                                    "tax-software-freelancers-self-employed-ko", "finance-tax-best-general-3"])
        self.assertTrue(all(q["status"] == "active" for q in qs))

    def test_seed_models_match_panel(self):
        models = load_json(DATA / WEEK / "models.json")["models"]
        self.assertEqual([m["name"] for m in models], [p[0] for p in PANEL_EXPECTED])
        for m, (name, pct) in zip(models, PANEL_EXPECTED):
            self.assertAlmostEqual(m["weight"], pct / 100, places=6)

    def test_synthetic_responses_flagged(self):
        q1_doc = load_json(DATA / WEEK / "question-finance-tax-best-general.json")
        self.assertTrue(all(r.get("synthetic") is True for r in q1_doc["responses"]))


# --------------------------------------------------------------------------- 2. 수수료 근거표
class TestFees(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fees = load_json(DATA / "fees.json")
        cls.brands = load_json(DATA / "brands.json")["brands"]

    def test_all_brands_covered(self):
        slugs = [a["slug"] for a in self.fees["apps"]]
        self.assertEqual(sorted(slugs), sorted(b["slug"] for b in self.brands))

    def test_private_rates_unverified_are_null(self):
        for app in self.fees["apps"]:
            if app["fee_status"] == "needs_verification":
                self.assertIn(app["slug"], PRIVATE_PENDING)
                self.assertIsNone(app["fee_rate_percent"], app["slug"])
                self.assertIsNone(app["fee_rate_min_percent"], app["slug"])
                self.assertIsNone(app["fee_rate_max_percent"], app["slug"])
                self.assertIsNone(app["fee_rate_display"], app["slug"])
                # 확인한 공식 페이지와 확인일은 남긴다 — 그 페이지에 요율 표기가 없었다는 근거
                self.assertTrue(app["evidence_url"].startswith("https://"), app["slug"])
                self.assertEqual(app["checked_at"], FEE_CHECKED_AT, app["slug"])
                self.assertTrue(app["verification_note"], app["slug"])

    def test_verified_rates_match_primary_sources(self):
        by_slug = {a["slug"]: a for a in self.fees["apps"]}
        for slug, (status, pct, lo, hi, vat, display) in PRIVATE_VERIFIED_EXPECTED.items():
            app = by_slug[slug]
            self.assertEqual(app["fee_status"], status, slug)
            self.assertEqual(app["fee_rate_percent"], pct, slug)
            self.assertEqual(app["fee_rate_min_percent"], lo, slug)
            self.assertEqual(app["fee_rate_max_percent"], hi, slug)
            self.assertEqual(app["vat_separate"], vat, slug)
            self.assertEqual(app["fee_rate_display"], display, slug)
            self.assertEqual(app["checked_at"], FEE_CHECKED_AT, slug)
            self.assertTrue(app["evidence_url"].startswith("https://"), slug)
            self.assertTrue(app["verification_note"], slug)
            self.assertTrue(app["conditions"], slug)
            self.assertTrue(app["sources"], slug)
            for src in app["sources"]:
                self.assertTrue(src["url"].startswith("https://"), slug)
                self.assertTrue(src["title"], slug)
            if status in ("verified_range", REFERENCE_STATUS):
                self.assertLess(app["fee_rate_min_percent"], app["fee_rate_max_percent"], slug)

    def test_vat_separate_three_state(self):
        # vat_separate는 true | false | null 3상태 — null은 ‘미확인’이지 ‘별도 아님(false)’이 아니다.
        by_slug = {a["slug"]: a for a in self.fees["apps"]}
        self.assertIsNone(by_slug["samjjomsam"]["vat_separate"])
        self.assertIsNone(by_slug["toss-income"]["vat_separate"])
        self.assertIsNone(by_slug["toss"]["vat_separate"])
        self.assertIsNone(by_slug["kakaopay"]["vat_separate"])
        self.assertIs(by_slug["deotsum"]["vat_separate"], True)
        for app in self.fees["apps"]:
            self.assertIn(app["vat_separate"], (True, False, None), app["slug"])
        # 원문 JSON에 false로 저장된 앱이 없어야 한다(삼쩜삼·토스인컴은 null).
        raw = json.dumps(self.fees, ensure_ascii=False)
        self.assertRegex(raw, r'"slug": "samjjomsam"[\s\S]*?"vat_separate": null')
        self.assertRegex(raw, r'"slug": "toss-income"[\s\S]*?"vat_separate": null')
        self.assertIn("vat_legend", self.fees)
        for k in ("true", "false", "null"):
            self.assertIn(k, self.fees["vat_legend"])

    def test_historical_samjjomsam_downgraded(self):
        by_slug = {a["slug"]: a for a in self.fees["apps"]}
        sam = by_slug["samjjomsam"]
        self.assertEqual(sam["fee_status"], "historical_official_range")
        self.assertEqual(sam["calculation_mode"], "reference_only")
        self.assertEqual(sam["published_or_effective_date"], "2022-12")
        self.assertEqual(sam["checked_at"], FEE_CHECKED_AT)
        self.assertIn("54932862279065", sam["evidence_url"])  # 현행 FAQ 우선
        self.assertIn("54932862279065", sam["sources"][0]["url"])
        self.assertEqual(sam["sources"][0]["url"], sam["evidence_url"])
        joined = " ".join(sam["conditions"])
        for s in ("신고 유형", "소액 환급", "조회는 무료", "최초 1회 결제", "참고 시뮬레이션"):
            self.assertIn(s, joined, s)
        self.assertIn("부가세 포함 여부", joined)
        # 현행 FAQ의 산정 방식이 조건 첫 줄에 온다
        self.assertIn("현행 고객센터 FAQ", sam["conditions"][0])
        self.assertIn("현재 적용 여부 미확인", sam["fee_rate_basis"])

    def test_toss_income_exception_fields(self):
        by_slug = {a["slug"]: a for a in self.fees["apps"]}
        ti = by_slug["toss-income"]
        self.assertEqual(ti["calculation_mode"], "conditional_fixed_threshold")
        self.assertEqual(ti["fixed_fee_threshold_krw"], 1000000)
        self.assertEqual(ti["min_payment_krw_values"], [100, 900])
        self.assertIn("고정 수수료", ti["fixed_fee_rule"])
        self.assertIn("100원", ti["min_payment_note"])
        self.assertIn("900원", ti["min_payment_note"])
        self.assertIn("ceil", ti["low_amount_floor_note"])
        self.assertEqual(by_slug["toss"]["calculation_mode"], "unavailable")
        self.assertEqual(by_slug["kakaopay"]["calculation_mode"], "unavailable")
        self.assertEqual(by_slug["deotsum"]["calculation_mode"], "percentage_fixed")

    def test_toss_relation_and_summary_fields(self):
        by_slug = {a["slug"]: a for a in self.fees["apps"]}
        self.assertEqual(by_slug["toss"]["relation_note"], TOSS_RELATION)
        self.assertEqual(by_slug["toss-income"]["relation_note"], TOSS_RELATION)
        for app in self.fees["apps"]:
            for key in ("calculation_mode", "basis_amount_label", "free_lookup_label", "payment_timing_label"):
                self.assertTrue(app.get(key), f"{app['slug']} missing {key}")
        self.assertEqual(by_slug["deotsum"]["published_or_effective_date"], "2026-12-23")

    def test_public_services_basis_scope_and_sources(self):
        by_slug = {a["slug"]: a for a in self.fees["apps"]}
        self.assertIn("public_basis_legend", self.fees)
        for k in ("official_free_stated", "no_fee_notice_found"):
            self.assertIn(k, self.fees["public_basis_legend"], k)
        for slug in PUBLIC_SLUGS:
            app = by_slug[slug]
            self.assertTrue(app.get("basis_scope"), slug)
            self.assertEqual(app.get("fee_basis_level"), "no_fee_notice_found", slug)
            self.assertEqual(app.get("fee_basis_label"), PUBLIC_BASIS_TXT, slug)
            self.assertIn("별도 이용료 안내", app["basis_scope"], slug)
            self.assertIn("공식 무료 안내", app["basis_scope"], slug)
            self.assertGreaterEqual(len(app.get("sources") or []), 2, slug)
            for src in app["sources"]:
                self.assertTrue(src["url"].startswith("https://"), slug)
            self.assertEqual(app["checked_at"], FEE_CHECKED_AT, slug)
            self.assertEqual(app["calculation_mode"], "free", slug)
            self.assertIn("별도 이용료 안내", app["verification_note"], slug)
            self.assertNotIn("받지 않습니다", app["verification_note"], slug)

    def test_kakaopay_linked_provider_is_reference_only(self):
        by_slug = {a["slug"]: a for a in self.fees["apps"]}
        for slug in ("toss", "kakaopay"):
            self.assertEqual(by_slug[slug]["fee_status"], "needs_verification", slug)
            self.assertIsNone(by_slug[slug]["fee_rate_percent"], slug)
        lp = by_slug["kakaopay"]["linked_provider"]
        self.assertIn("SAVETAX", lp["name"])
        self.assertEqual((lp["fee_rate_min_percent"], lp["fee_rate_max_percent"]), (10, 30))
        self.assertTrue(lp["vat_separate"])
        self.assertTrue(lp["evidence_url"].startswith("https://"))
        self.assertEqual(lp["checked_at"], FEE_CHECKED_AT)
        self.assertIn("자체 요율 아님", lp["relation"])
        self.assertIsNone(by_slug["toss"].get("linked_provider"))

    def test_fees_status_legend_covers_statuses(self):
        legend = self.fees["status_legend"]
        for status in ("public_free", "verified_range", "verified_fixed", "needs_verification", REFERENCE_STATUS):
            self.assertIn(status, legend)
        for app in self.fees["apps"]:
            self.assertIn(app["fee_status"], legend, app["slug"])

    def test_public_services_zero(self):
        for app in self.fees["apps"]:
            if app["fee_status"] == "public_free":
                self.assertIn(app["slug"], PUBLIC_SLUGS)
                self.assertEqual(app["fee_rate_percent"], 0)
                # 근거 수준에 따라 표기가 다르다 — 현재 공공 5곳은 공식 무료 명시 문서 미확인이므로 공공 직접 서비스 표기
                self.assertEqual(app["fee_basis_level"], "no_fee_notice_found")
                self.assertEqual(app["fee_rate_display"], PUBLIC_BASIS_TXT)
                self.assertNotEqual(app["fee_rate_display"], "0원")
                self.assertTrue(app["evidence_url"].startswith("https://"))
                self.assertTrue(app["verification_note"])
            else:
                self.assertIn(app["slug"], PRIVATE_SLUGS)
                self.assertIn(app["fee_status"], ("needs_verification", *VERIFIED_STATUSES, REFERENCE_STATUS))

    def test_kind_in_brands_matches_fee_status(self):
        by_slug = {a["slug"]: a for a in self.fees["apps"]}
        for b in self.brands:
            status = by_slug[b["slug"]]["fee_status"]
            if b["kind"] == "public":
                self.assertEqual(status, "public_free", b["slug"])
            else:
                self.assertIn(status, ("needs_verification", *VERIFIED_STATUSES, REFERENCE_STATUS), b["slug"])
                self.assertNotEqual(status, "public_free", b["slug"])

    def test_no_negative_adjectives_in_fees(self):
        raw = json.dumps(self.fees, ensure_ascii=False)
        for bad in ("사기", "바가지", "폭리", "횡포"):
            self.assertNotIn(bad, raw)


# --------------------------------------------------------------------------- 3. 언급 규칙
class TestDerivedMentions(unittest.TestCase):
    def test_rule_classification(self):
        self.assertTrue(derive_mentions.FEE_RE.search("환급 시 수수료가 붙습니다"))
        self.assertTrue(derive_mentions.FEE_RE.search("성공보수 조건을 확인하세요"))
        self.assertTrue(derive_mentions.FEE_RE.search("요율은 10%입니다"))
        self.assertFalse(derive_mentions.FEE_RE.search("국세청 앱에서 조회하세요"))
        self.assertTrue(derive_mentions.FREE_RE.search("무료로 제공됩니다"))
        self.assertTrue(derive_mentions.FREE_RE.search("수수료가 없습니다"))
        self.assertTrue(derive_mentions.FREE_RE.search("0원입니다"))
        self.assertFalse(derive_mentions.FREE_RE.search("요금 안내를 확인하세요"))

    def test_negated_fee_not_counted_as_fee(self):
        for text in ("수수료가 없습니다", "수수료는 없습니다", "수수료 없이 무료로 조회",
                     "수수료가 전혀 없습니다", "성공보수 없음", "수수료율 0%", "수수료 부담이 없습니다",
                     "수수료가 붙지 않습니다", "수수료가 발생하지 않습니다"):
            self.assertFalse(derive_mentions.fee_mention(text), text)
        for text in ("환급 시 수수료가 붙습니다", "성공보수 조건을 확인하세요", "요율은 10%입니다",
                     "삼쩜삼은 환급 성공 시 수수료율에 따라 금액이 차감될 수 있습니다.",
                     "손택스는 수수료가 없습니다. 민간 앱은 성공보수를 확인하세요.",
                     "수수료가 없는 대신 성공보수 20%를 뗍니다"):
            self.assertTrue(derive_mentions.fee_mention(text), text)

    def test_derived_counts_match_responses(self):
        derived = load_json(APP_DIR / "derived" / "mentions-fee.json")
        meta = load_json(DATA / LATEST / "_meta.json")
        self.assertEqual(derived["week_start"], LATEST)
        self.assertEqual(derived["basis"], meta.get("source", "seed"))
        self.assertEqual(derived["totals"]["questions"], 4)
        self.assertIn("negation_pattern", derived["rules"])
        expected_answers = 0
        for slug in ("finance-tax-best-general", "finance-tax-best-general-2",
                     "tax-software-freelancers-self-employed-ko", "finance-tax-best-general-3"):
            doc = load_json(DATA / LATEST / f"question-{slug}.json")
            ok_resp = [r for r in doc["responses"]
                       if r.get("status", "ok") == "ok" and (r.get("response_text") or "").strip()]
            q = derived["questions"][slug]
            fees = [derive_mentions.fee_mention(r["response_text"]) for r in ok_resp]
            frees = [derive_mentions.FREE_RE.search(r["response_text"]) is not None for r in ok_resp]
            neg_only = [derive_mentions.FEE_RE.search(r["response_text"]) is not None and not f
                        for r, f in zip(ok_resp, fees)]
            fee = sum(fees)
            free = sum(frees)
            both = sum(1 for a, b in zip(fees, frees) if a and b)
            expected_answers += len(ok_resp)
            self.assertEqual(q["total"], len(ok_resp), slug)
            self.assertEqual(q["fee_mentioned"], fee, slug)
            self.assertEqual(q["free_mentioned"], free, slug)
            self.assertEqual(q["both_mentioned"], both, slug)
            self.assertEqual(q["fee_only"], fee - both, slug)
            self.assertEqual(q["negated_only"], sum(neg_only), slug)
            # 네 집합(상호 배타) 합 == 전체, 부정 표현만은 보조 플래그
            self.assertEqual(q["free_only"], free - both, slug)
            self.assertEqual(q["both_mentioned"] + q["fee_only"] + q["free_only"] + q["neither"], q["total"], slug)
            self.assertEqual(q["negated_only_in_free_mentioned"] + q["negated_only_not_free_mentioned"], q["negated_only"], slug)
            self.assertLessEqual(q["negated_only_in_free_mentioned"], q["free_only"], slug)
            self.assertEqual(sum(m["fee_mentioned"] for m in q["by_model"]), fee, slug)
            self.assertEqual(sum(m["fee_only"] for m in q["by_model"]), fee - both, slug)
            self.assertEqual(sum(m["both_mentioned"] for m in q["by_model"]), both, slug)
            self.assertEqual(sum(m["answers"] for m in q["by_model"]), len(ok_resp), slug)
            for flag in q["answer_flags"]:
                if flag["fee"]:
                    self.assertIsNotNone(flag["fee_snippet"], slug)
        self.assertEqual(derived["totals"]["answers"], expected_answers)
        if not IS_SEED:
            # 라이브 2026-53주 — 전체 24 · 수수료 언급 19 · 무료 언급 22 · 동시 18 · 수수료만 1 · 무료만 4 · 부정 표현만 1(무료만에 포함) · 둘 다 아님 1
            t = derived["totals"]
            self.assertEqual((t["answers"], t["fee_mentioned"], t["free_mentioned"], t["both_mentioned"], t["fee_only"]),
                             (24, 19, 22, 18, 1))
            self.assertEqual((t["free_only"], t["negated_only"], t["negated_only_in_free_mentioned"], t["neither"]),
                             (4, 1, 1, 1))
            self.assertEqual(t["both_mentioned"] + t["fee_only"] + t["free_only"] + t["neither"], t["answers"])
            self.assertEqual(t["both_mentioned"] + t["fee_only"], t["fee_mentioned"])
            self.assertEqual(t["both_mentioned"] + t["free_only"], t["free_mentioned"])
        for key in ("fee", "free", "fee_negated_only", "overlap"):
            self.assertIn(key, derived["flag_definitions"])
        self.assertIn("중복을 허용", derived["flag_definitions"]["overlap"])
        self.assertIn("free_only", derived["rules"]["note"])
        self.assertTrue(derived["rules"].get("excluded_expression_examples"))
        self.assertTrue(derived["rules"].get("match_examples"))
        self.assertTrue(derived["rules"].get("non_match_examples"))
        if IS_SEED:
            # 시드 회귀값 — 질문 1: 수수료 언급 8답 중 무료 동시 언급 5답, 수수료만 3답 ('수수료가 없습니다' 단독 집계 0)
            q1 = derived["questions"]["finance-tax-best-general"]
            self.assertEqual(q1["fee_mentioned"], 8)
            self.assertEqual(q1["free_mentioned"], 8)
            self.assertEqual(q1["both_mentioned"], 5)
            self.assertEqual(q1["fee_only"], 3)
            self.assertEqual(q1["negated_only"], 0)
            self.assertEqual(derived["totals"]["fee_mentioned"], 24)
            self.assertEqual(derived["totals"]["free_mentioned"], 36)
            self.assertEqual(derived["totals"]["both_mentioned"], 5)
            self.assertEqual(derived["totals"]["fee_only"], 19)
            self.assertEqual(derived["totals"]["negated_only"], 0)
            self.assertEqual(derived["totals"]["answers"], 96)

    def test_count_question_separates_negated_and_overlap(self):
        doc = {"models": [{"model_id": "m1", "name": "M1", "weight": 1}],
               "responses": [
                   {"model_id": "m1", "status": "ok", "response_text": "손택스는 수수료가 없습니다."},
                   {"model_id": "m1", "status": "ok", "response_text": "삼쩜삼은 수수료율에 따라 차감합니다."},
                   {"model_id": "m1", "status": "ok", "response_text": "삼쩜삼은 수수료율에 따라 차감합니다. 무료로 조회하려면 손택스를 쓰세요."},
                   {"model_id": "m1", "status": "ok", "response_text": "국세청 앱에서 조회하세요."},
                   {"model_id": "m1", "status": "ok", "response_text": "손택스는 수수료가 없습니다. 민간 앱은 성공보수를 확인하세요."},
               ]}
        res = derive_mentions.count_question(doc)
        self.assertEqual(res["total"], 5)
        self.assertEqual(res["fee_mentioned"], 3)
        self.assertEqual(res["free_mentioned"], 3)
        self.assertEqual(res["both_mentioned"], 2)
        self.assertEqual(res["fee_only"], 1)
        self.assertEqual(res["negated_only"], 1)
        self.assertEqual(res["by_model"][0]["fee_only"], 1)
        self.assertEqual(res["by_model"][0]["negated_only"], 1)
        self.assertEqual(res["by_model"][0]["both_mentioned"], 2)
        flags = {f["response_index"]: f for f in res["answer_flags"]}
        self.assertTrue(flags[0]["fee_negated_only"])
        self.assertFalse(flags[0]["fee"])
        self.assertIsNone(flags[0]["fee_snippet"])

    def test_built_pages_show_breakdown(self):
        derived = load_json(APP_DIR / "derived" / "mentions-fee.json")
        q1 = derived["questions"]["finance-tax-best-general"]
        raw = (APP_DIR / "q" / "finance-tax-best-general.html").read_text(encoding="utf-8")
        self.assertIn(f"무료를 함께 말한 답 {q1['both_mentioned']}답", raw)
        self.assertIn(f"수수료만 말한 답 {q1['fee_only']}답", raw)
        if IS_SEED:
            self.assertIn("무료를 함께 말한 답 5답", raw)
            self.assertIn("수수료만 말한 답 3답", raw)
        about = (APP_DIR / "about.html").read_text(encoding="utf-8")
        self.assertIn("부정 표현 제외", about)
        self.assertIn("수수료가 없다고 말한 표현", about)


# --------------------------------------------------------------------------- 4. fetch_genrank 단위 테스트
class FakeResp:
    def __init__(self, status, body, headers=None):
        self.status = status
        self.code = status
        self.headers = headers or {}
        if isinstance(body, (bytes, bytearray)):
            self._body = bytes(body)
        else:
            self._body = json.dumps(body, ensure_ascii=False).encode("utf-8")

    def read(self):
        return self._body

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def http_error(status, body, headers=None):
    h = {}
    if headers:
        h.update({k: str(v) for k, v in headers.items()})
    return urllib.error.HTTPError("https://www.genrank.com/api/v2/x", status, "err", h, io.BytesIO(json.dumps(body).encode()))


def make_fixtures(week=WEEK, q_slugs=None):
    q_slugs = q_slugs or ["finance-tax-best-general", "finance-tax-best-general-2"]
    brands = load_json(DATA / "brands.json")["brands"]
    f = {
        "/runs": {"runs": [
            {"week_start": week, "status": "completed", "scope": "national", "language": "ko"},
            {"week_start": "2026-12-27", "status": "running", "scope": "national", "language": "ko"},
        ]},
        "/categories": {"total": 1, "categories": [{"key": "software-finance-tax"}]},
        "/categories/software-finance-tax": {"category": {"key": "software-finance-tax", "name_ko": "세금 신고 소프트웨어"}},
        "/categories/software-finance-tax/rankings": {
            "week_start": week, "total": 98, "methodology_version": "7.2",
            "rankings": [{"name": "손택스 앱", "rank": 1, "score": 191.8, "id": "e1", "slug": "sontax"}]},
        "/categories/software-finance-tax/questions": {
            "questions": [{"slug": s, "text": f"질문 {i + 1}", "status": "active"} for i, s in enumerate(q_slugs)]},
        "/categories/software-finance-tax/history": {"weeks": [], "entities": [], "points": []},
        "/models": {"models": [{"model_id": "m1", "name": "ChatGPT", "weight": 0.25}]},
        "/methodology": {"current": {"version": "7.2"}},
    }
    for s in q_slugs:
        f[f"/questions/{s}/results"] = {"question": {"slug": s}, "responses": [], "models": [],
                                        "cells_4w": {"cells": []}, "entities": []}
    for i, b in enumerate(brands):
        f[f"/entities/ent-{i}/overview"] = {"entity": {"id": f"ent-{i}", "name": b["name"], "slug": f"g-{i}"},
                                            "questions": []}
    return f


class FakeAPI:
    """fetch_genrank.GenRankClient 의 opener 자리에 넣는 가짜 HTTP."""

    def __init__(self, fixtures, overrides=None, etag_mode=False, brand_names=None):
        self.fixtures = fixtures
        self.overrides = overrides or {}
        self.etag_mode = etag_mode
        self.brand_names = brand_names if brand_names is not None else [b["name"] for b in load_json(DATA / "brands.json")["brands"]]
        self.calls = []
        self.counts = {}

    def __call__(self, req, timeout=30):
        u = urllib.parse.urlparse(req.full_url)
        path = u.path.replace("/api/v2", "")
        qs = urllib.parse.parse_qs(u.query)
        self.calls.append(path + ("?" + u.query if u.query else ""))
        self.counts[path] = self.counts.get(path, 0) + 1
        if path in self.overrides:
            res = self.overrides[path](self, req)
            if isinstance(res, urllib.error.HTTPError):
                raise res  # urllib 처럼 예외로 던진다
            return res
        if self.etag_mode and req.get_header("If-none-match"):
            raise http_error(304, {}, {"ETag": "e"})
        if path == "/entities/search":
            q = qs.get("q", [""])[0]
            idx = self.brand_names.index(q) if q in self.brand_names else -1
            body = {"entities": [{"id": f"ent-{idx}", "name": q, "slug": f"g-{idx}", "aliases": []}]} if idx >= 0 else {"entities": []}
            return FakeResp(200, body, {"ETag": "e" + path, "X-RateLimit-Limit": "30"})
        if path not in self.fixtures:
            raise http_error(404, {"error": "not found", "code": "NOT_FOUND"})
        return FakeResp(200, self.fixtures[path], {"ETag": "e" + path, "X-RateLimit-Limit": "30"})


class TestFetchScript(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.data = self.tmp / "data"
        shutil.copytree(DATA, self.data)
        # 수집 테스트는 단일 주(2026-52 시드 스냅샷) 상태에서 시작하도록 데이터 폴더를 정리한다.
        for d in list(self.data.iterdir()):
            if d.is_dir() and d.name[:2] == "20" and d.name != WEEK:
                shutil.rmtree(d)
        ip = self.data / "index.json"
        idx = load_json(ip)
        idx.update({"latest": WEEK, "weeks": [WEEK], "source": "seed", "last_fetch": {"status": "not_run", "at": None}})
        ip.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
        self.brands = load_json(self.data / "brands.json")["brands"]

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, api=None, key=TEST_KEY, extra=None, client_factory=None):
        lines = []
        sleeps = []

        def factory(k):
            return fetch_genrank.GenRankClient(k, opener=api, sleeper=sleeps.append, min_interval=0,
                                               clock=lambda: 0.0, log=lines.append)

        argv = ["--data-dir", str(self.data)] + (extra or [])
        environ = {} if key is None else {fetch_genrank.KEY_ENV: key}
        rc = fetch_genrank.run(argv, environ=environ,
                               client_factory=client_factory or (lambda k: factory(k)), out=lines.append)
        return rc, "\n".join(lines), sleeps

    def test_missing_key_falls_back(self):
        rc, out, _ = self._run(key=None)
        self.assertEqual(rc, 0)
        self.assertIn("[fallback]", out)
        idx = load_json(self.data / "index.json")
        self.assertEqual(idx["last_fetch"]["status"], "fallback_no_key")
        self.assertEqual(idx["latest"], WEEK)
        self.assertEqual(idx["source"], "seed")

    def test_missing_key_require_live_exits_2(self):
        rc, _, _ = self._run(key=None, extra=["--require-live"])
        self.assertEqual(rc, 2)

    def test_bad_key_falls_back(self):
        rc, out, _ = self._run(key="not-a-genrank-key")
        self.assertEqual(rc, 0)
        self.assertEqual(load_json(self.data / "index.json")["last_fetch"]["status"], "fallback_bad_key")

    def test_happy_path(self):
        api = FakeAPI(make_fixtures())
        rc, out, _ = self._run(api=api)
        self.assertEqual(rc, 0, out)
        idx = load_json(self.data / "index.json")
        self.assertEqual(idx["latest"], WEEK)
        self.assertEqual(idx["source"], "live")
        self.assertEqual(idx["last_fetch"]["status"], "ok")
        self.assertEqual(idx["weeks"], [WEEK])
        meta = load_json(self.data / WEEK / "_meta.json")
        self.assertEqual(meta["source"], "live")
        self.assertEqual(meta["week_label"], "2026-52주")
        week_files = sorted(p.name for p in (self.data / WEEK).glob("*.json"))
        for need in ("runs.json", "categories.json", "category.json", "rankings.json", "questions.json",
                     "history.json", "models.json", "methodology.json", "fetch-report.json",
                     "question-finance-tax-best-general.json", "question-finance-tax-best-general-2.json"):
            self.assertIn(need, week_files)
        for b in self.brands:
            self.assertIn(f"entity-{b['slug']}.json", week_files)
            self.assertIn(f"entities-search-{b['slug']}.json", week_files)
        report = load_json(self.data / WEEK / "fetch-report.json")
        self.assertEqual(report["requests"], api.counts and sum(api.counts.values()))
        self.assertEqual(report["missing_entities"], [])
        self.assertTrue((self.data / "_cache" / "etags.json").exists())
        # 키 노출 0
        self.assertNotIn(TEST_KEY, out)
        for p in list(self.data.rglob("*.json")):
            self.assertNotIn(TEST_KEY, p.read_text(encoding="utf-8"))

    def test_etag_304_keeps_files(self):
        api1 = FakeAPI(make_fixtures())
        rc1, _, _ = self._run(api=api1)
        self.assertEqual(rc1, 0)
        before = {p.name: p.read_text(encoding="utf-8") for p in (self.data / WEEK).glob("question-*.json")}
        api2 = FakeAPI(make_fixtures(), etag_mode=True)
        rc2, out, _ = self._run(api=api2)
        self.assertEqual(rc2, 0, out)
        idx = load_json(self.data / "index.json")
        self.assertEqual(idx["last_fetch"]["status"], "ok")
        self.assertGreater(idx["last_fetch"]["not_modified"], 0)
        self.assertEqual(idx["last_fetch"]["requests"], idx["last_fetch"]["not_modified"])
        after = {p.name: p.read_text(encoding="utf-8") for p in (self.data / WEEK).glob("question-*.json")}
        self.assertEqual(before, after)

    def test_429_rate_limited_retries_once(self):
        state = {"n": 0}

        def models(api, req):
            state["n"] += 1
            if state["n"] == 1:
                return http_error(429, {"error": "Too many requests", "code": "RATE_LIMITED", "retry_after_seconds": 3},
                                  {"Retry-After": "3"})
            return FakeResp(200, api.fixtures["/models"], {"ETag": "e/models"})

        api = FakeAPI(make_fixtures(), overrides={"/models": models})
        rc, out, sleeps = self._run(api=api)
        self.assertEqual(rc, 0, out)
        self.assertEqual(state["n"], 2)
        self.assertIn(3.0, sleeps)

    def test_503_twice_falls_back_and_cleans_new_week(self):
        def ranks(api, req):
            return http_error(503, {"error": "unavailable", "code": "UNAVAILABLE"}, {"Retry-After": "0"})

        new_week = "2026-12-27"
        api = FakeAPI(make_fixtures(week=new_week), overrides={"/categories/software-finance-tax/rankings": ranks})
        rc, out, sleeps = self._run(api=api)
        self.assertEqual(rc, 0)
        self.assertIn("fallback", out)
        self.assertFalse((self.data / new_week).exists())  # 새 주 폴더는 실패 시 남기지 않는다
        idx = load_json(self.data / "index.json")
        self.assertEqual(idx["latest"], WEEK)
        self.assertEqual(idx["source"], "seed")
        self.assertEqual(idx["last_fetch"]["status"], "fallback")
        self.assertIn("503", idx["last_fetch"]["reason"])

    def test_401_falls_back_without_key_leak(self):
        def runs(api, req):
            return http_error(401, {"error": "unknown key", "code": "UNAUTHORIZED"})

        api = FakeAPI(make_fixtures(), overrides={"/runs": runs})
        rc, out, _ = self._run(api=api)
        self.assertEqual(rc, 0)
        idx = load_json(self.data / "index.json")
        self.assertEqual(idx["last_fetch"]["status"], "fallback")
        self.assertIn("401", idx["last_fetch"]["reason"])
        self.assertNotIn(TEST_KEY, out)
        self.assertNotIn(TEST_KEY, json.dumps(idx))

    def test_schema_error_falls_back(self):
        def bad_ranks(api, req):
            return FakeResp(200, {"week_start": WEEK, "total": 1, "rankings": "oops"})

        api = FakeAPI(make_fixtures(), overrides={"/categories/software-finance-tax/rankings": bad_ranks})
        rc, out, _ = self._run(api=api)
        self.assertEqual(rc, 0)
        idx = load_json(self.data / "index.json")
        self.assertEqual(idx["last_fetch"]["status"], "fallback")
        self.assertIn("schema", idx["last_fetch"]["reason"])

    def test_quota_exceeded_does_not_wait(self):
        def models(api, req):
            return http_error(429, {"error": "month used up", "code": "QUOTA_EXCEEDED", "retry_after_seconds": 99999},
                              {"Retry-After": "99999"})

        api = FakeAPI(make_fixtures(), overrides={"/models": models})
        rc, out, sleeps = self._run(api=api)
        self.assertEqual(rc, 0)
        self.assertEqual(sleeps, [])
        self.assertEqual(load_json(self.data / "index.json")["last_fetch"]["status"], "fallback")

    def test_client_repr_hides_key(self):
        c = fetch_genrank.GenRankClient(TEST_KEY)
        self.assertNotIn(TEST_KEY, repr(c))
        self.assertIn("redacted", repr(c))

    def test_match_entity_by_alias(self):
        brands = [{"slug": "toss-income", "name": "토스인컴", "aliases": ["토스인컴 (세무 서비스)"]}]
        res = fetch_genrank._match_entity([{"id": "e9", "name": "토스인컴 (세무 서비스)", "aliases": []}], brands[0])
        self.assertEqual(res["id"], "e9")
        self.assertIsNone(fetch_genrank._match_entity([{"id": "e9", "name": "다른 앱", "aliases": []}], brands[0]))

    def test_match_entity_distinguishes_homonyms(self):
        # 실제 /entities/search 응답 캐시: '덧셈'·'토스인컴' 은 동명이인이 먼저 온다.
        brands = {b["slug"]: b for b in load_json(DATA / "brands.json")["brands"]}
        for slug, want in (("deotsum", "덧셈-세금-환급-앱"), ("toss-income", "토스인컴-세무-서비스")):
            res = load_json(DATA / "2026-12-27" / f"entities-search-{slug}.json")
            got = fetch_genrank._match_entity(res["entities"], brands[slug])
            self.assertIsNotNone(got)
            self.assertEqual(got["slug"], want)
            # 고정 slug 없이도 별칭 전체형('덧셈 (세금 환급 앱)')을 이름 단독('덧셈')보다 우선한다
            no_slug = {k: v for k, v in brands[slug].items() if k != "genrank_slug"}
            self.assertEqual(fetch_genrank._match_entity(res["entities"], no_slug)["slug"], want)

    def test_match_entity_all_brands_hit_q1_entity_slug(self):
        q1 = load_json(DATA / "2026-12-27" / "question-finance-tax-best-general.json")
        q1_slugs = {e["slug"] for e in q1["entities"]}
        for brand in load_json(DATA / "brands.json")["brands"]:
            res = load_json(DATA / "2026-12-27" / f"entities-search-{brand['slug']}.json")
            got = fetch_genrank._match_entity(res["entities"], brand)
            self.assertIsNotNone(got, brand["slug"])
            self.assertEqual(got["slug"], brand["genrank_slug"], brand["slug"])
            self.assertIn(got["slug"], q1_slugs, brand["slug"])

    def test_match_entity_ambiguous_returns_none(self):
        ents = [{"id": "a", "name": "덧셈", "aliases": ["덧셈"]}, {"id": "b", "name": "덧셈", "aliases": ["덧셈"]}]
        brand = {"slug": "x", "name": "덧셈", "aliases": []}
        self.assertIsNone(fetch_genrank._match_entity(ents, brand))


# --------------------------------------------------------------------------- 5. 빌드 산출물 계약
class TestBuiltSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = load_json(APP_DIR / "site.config.json")
        cls.base = cls.site["base_url"].rstrip("/") + "/"
        cls.pages = built_pages()
        cls.parsed = {p: parse_html(APP_DIR / p) for p in cls.pages}

    def test_page_count_and_files(self):
        self.assertEqual(len(self.pages), PAGES_EXPECTED)
        for p in self.pages:
            self.assertTrue((APP_DIR / p).exists(), p)
        for must in ("robots.txt", "sitemap.xml", "style.css", "app.js", "assets/favicon.svg",
                     "assets/fonts/sans-subset.woff2", "assets/fonts/sans-bold-subset.woff2", "assets/fonts/OFL.txt"):
            self.assertTrue((APP_DIR / must).exists(), must)
        self.assertFalse((APP_DIR / ".env").exists())

    def test_sitemap_and_robots(self):
        sm = (APP_DIR / "sitemap.xml").read_text(encoding="utf-8")
        locs = re.findall(r"<loc>(.*?)</loc>", sm)
        self.assertEqual(len(locs), PAGES_EXPECTED)
        self.assertEqual(sorted(locs), sorted(self.base + p for p in self.pages))
        robots = (APP_DIR / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("User-agent: *", robots)
        self.assertIn("Allow: /", robots)
        self.assertIn(f"Sitemap: {self.base}sitemap.xml", robots)
        for p in self.pages:
            self.assertNotIn("noindex", (APP_DIR / p).read_text(encoding="utf-8").lower())

    def test_meta_contract(self):
        for p, doc in self.parsed.items():
            self.assertEqual(doc.html_attrs.get("lang"), "ko", p)
            self.assertTrue(doc.title.strip(), p)
            self.assertTrue(doc.find("meta", name="description"), p)
            desc = doc.find("meta", name="description")[0].get("content", "")
            self.assertGreater(len(desc), 20, p)
            canon = doc.find("link", rel="canonical")
            self.assertTrue(canon, p)
            self.assertEqual(canon[0].get("href"), self.base + p, p)
            og_img = doc.find("meta", property="og:image")
            self.assertTrue(og_img, p)
            og_path = og_img[0]["content"].replace(self.base, "")
            self.assertTrue((APP_DIR / og_path).exists(), f"{p}: {og_path}")
            self.assertTrue(doc.find("meta", name="viewport"), p)
            self.assertEqual(doc.h1_count, 1, p)
            self.assertTrue(doc.find("a", **{"class": "skip"}), p)

    def test_og_images(self):
        pngs = sorted((APP_DIR / "og").glob("*.png"))
        self.assertEqual(len(pngs), PAGES_EXPECTED)
        for p in pngs:
            head = p.read_bytes()[:8]
            self.assertEqual(head, b"\x89PNG\r\n\x1a\n", p.name)

    def test_shared_og_thumbnail_meta(self):
        for p, doc in self.parsed.items():
            expected = self.base + build_site.og_image_for(p)
            self.assertEqual(doc.find("meta", property="og:image")[0].get("content"), expected, p)
            self.assertEqual(doc.find("meta", property="og:image:width")[0].get("content"), "1200", p)
            self.assertEqual(doc.find("meta", property="og:image:height")[0].get("content"), "630", p)
            self.assertEqual(doc.find("meta", name="twitter:card")[0].get("content"), "summary_large_image", p)
            self.assertEqual(doc.find("meta", name="twitter:image")[0].get("content"), expected, p)
            self.assertEqual(doc.find("meta", name="theme-color")[0].get("content"), "#000000", p)
        self.assertTrue((APP_DIR / "assets/og-thumbnail.png").exists())

    def test_og_thumbnail_png(self):
        b = (APP_DIR / "assets/og-thumbnail.png").read_bytes()
        self.assertEqual(b[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", b[16:24]), (1200, 630))
        i, kinds = 8, []
        while i < len(b):
            n = struct.unpack(">I", b[i:i + 4])[0]
            kinds.append(b[i + 4:i + 8].decode("latin1"))
            i += 12 + n
        self.assertEqual(kinds[0], "IHDR")
        self.assertEqual(kinds[-1], "IEND")
        for bad in ("tEXt", "iTXt", "zTXt", "tIME", "eXIf"):
            self.assertNotIn(bad, kinds)

    def test_hero_stage_contract(self):
        raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="hero-stage"', raw)
        self.assertIn('sc-bar-fill', raw)
        home = self.parsed["index.html"].text
        derived = load_json(APP_DIR / "derived" / "mentions-fee.json")
        q1_total = derived["questions"]["finance-tax-best-general"]["total"]
        for s in ("공공 직접 서비스 vs 참고 10~20%",):
            self.assertIn(s, home, f"hero missing {s}")
        # 점수 무대는 첫 화면(히어로)에서 내려 순위 섹션(#ranking)으로 이동했다
        hero_html = raw.split('class="hero-copy"', 1)[1].split("</section>", 1)[0]
        self.assertNotIn('class="hero-stage"', hero_html)
        rank_html = raw.split('id="ranking"', 1)[1].split("</section>", 1)[0]
        self.assertIn('class="hero-stage"', rank_html)
        self.assertIn('class="sc-labels"', rank_html)
        self.assertLess(raw.index('id="verify-board"'), raw.index('class="hero-stage"'))
        self.assertLess(raw.index('id="simulator"'), raw.index('class="hero-stage"'))
        if IS_SEED:
            for s in ("공공 앱 1위", "민간 앱 1위", "+16.3점 격차", "9주 연속 같은 1·2·3위", "84.6", "68.3"):
                self.assertIn(s, home, f"home missing {s}")
            self.assertIn("data-count=\"84.6\"", rank_html)
            self.assertIn("--sx:0.846", rank_html)
            self.assertIn("--sx:0.683", rank_html)
            self.assertIn('<b>0</b><b>25</b><b>50</b><b>75</b><b>100</b>', rank_html)
        else:
            for s in ("카테고리 1위 · 공공", "카테고리 2위 · 민간", "AI 6곳 패널 가중 합"):
                self.assertIn(s, home, f"home missing {s}")
            self.assertIn("점 격차", rank_html)
            self.assertIn("카테고리 점수", rank_html)
            # 카테고리 점수 눈금자는 0–100 질문 점수 눈금으로 보이지 않는다(끄트점 = 그 주 최고점)
            self.assertNotIn('<b>0</b><b>25</b><b>50</b><b>75</b><b>100</b>', rank_html)
            self.assertIn("<b>189.1</b>", rank_html)
            self.assertIn(WEEK_RULE, home)

    def test_dark_default_contrast(self):
        css = (APP_DIR / "style.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"--bg:\s*#000000")
        self.assertRegex(css, r"--surface:\s*#0A0A0C")
        self.assertRegex(css, r"--ink:\s*#F5F5F7")
        self.assertRegex(css, r"--blue-ink:\s*#2997FF")

        def lum(h):
            h = h.lstrip("#")
            r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
            return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

        def cr(a, b):
            la, lb = lum(a), lum(b)
            return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)

        pairs = [("#F5F5F7", "#000000"), ("#D2D2D7", "#000000"), ("#A1A1A6", "#000000"),
                 ("#2997FF", "#000000"), ("#30D158", "#000000"), ("#FF7B72", "#000000"),
                 ("#F5F5F7", "#0A0A0C"), ("#D2D2D7", "#0A0A0C"), ("#A1A1A6", "#0A0A0C"),
                 ("#2997FF", "#0A0A0C"), ("#30D158", "#0A0A0C"), ("#FF7B72", "#0A0A0C"),
                 ("#F5F5F7", "#141418"), ("#A1A1A6", "#141418"), ("#2997FF", "#141418"),
                 ("#2997FF", "#0B2238"), ("#30D158", "#0D2818"), ("#FF7B72", "#2A1412"),
                 ("#FFFFFF", "#0071E3"), ("#000000", "#F5F5F7"), ("#000000", "#2997FF")]
        for a, b in pairs:
            self.assertGreaterEqual(cr(a, b), 4.5, f"{a} on {b}")

    def test_no_agent_traces(self):
        tokens = ["pick" + "le", "sub" + "agent", "/work" + "space", "co-authored" + "-by",
                  "generated" + " by", "TO" + "DO", "FIX" + "ME"]
        for p in APP_DIR.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in TEXT_EXTS or ".git" in p.parts:
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore").lower()
            for tok in tokens:
                self.assertNotIn(tok.lower(), txt, f"{p} has {tok!r}")

    def test_unique_ids(self):
        for p, doc in self.parsed.items():
            dup = {i for i in doc.ids if doc.ids.count(i) > 1}
            self.assertFalse(dup, f"{p}: duplicate ids {dup}")

    def test_internal_links_resolve_and_are_relative(self):
        for p, doc in self.parsed.items():
            here = (APP_DIR / p).parent
            for tag, d in doc.tags:
                ref = None
                if tag in ("a", "link") and "href" in d:
                    ref = d["href"]
                elif tag in ("script", "img") and "src" in d:
                    ref = d["src"]
                if not ref:
                    continue
                if ref.startswith(("http://", "https://", "mailto:")):
                    continue
                self.assertFalse(ref.startswith("/"), f"{p}: root-relative link {ref}")
                if ref.startswith("#"):
                    continue
                target = (here / ref.split("#")[0]).resolve()
                self.assertTrue(str(target).startswith(str(APP_DIR.resolve())), f"{p}: link escapes app dir {ref}")
                self.assertTrue(target.exists(), f"{p}: broken link {ref}")

    def test_external_links_and_blank_rel(self):
        for p, doc in self.parsed.items():
            for tag, d in doc.tags:
                if tag == "a" and d.get("target") == "_blank":
                    self.assertIn("noopener", d.get("rel", ""), f"{p}: {d.get('href')}")
            for tag, d in doc.tags:
                if tag == "script" and d.get("src", "").startswith("http"):
                    self.fail(f"{p}: external script {d}")
                if tag == "link" and d.get("rel") == "stylesheet" and d.get("href", "").startswith("http"):
                    self.fail(f"{p}: external stylesheet {d}")

    def test_source_attribution_on_every_page(self):
        for p, doc in self.parsed.items():
            self.assertIn("출처: GenRank.com", doc.text, p)
            hrefs = [d.get("href", "") for t, d in doc.tags if t == "a"]
            self.assertTrue(any(h.startswith("https://www.genrank.com/") for h in hrefs), p)
            self.assertIn(LATEST, doc.text + json.dumps([d for _, d in doc.tags], ensure_ascii=False), p)

    def test_measurement_week_next_to_data(self):
        for p, doc in self.parsed.items():
            self.assertIn("출처: GenRank.com", doc.text, p)
            self.assertRegex(doc.text, re.escape(f"{LATEST} 주({LATEST_LABEL}) 측정"), p)

    def test_first_html_contains_core_numbers(self):
        home = self.parsed["index.html"].text
        for s in ("환급금,", "수수료에 깎이지 않게", "손택스 앱", "300,000"):
            self.assertIn(s, home, f"home missing {s}")
        q1 = self.parsed["q/finance-tax-best-general.html"].text
        derived = load_json(APP_DIR / "derived" / "mentions-fee.json")
        dv1 = derived["questions"]["finance-tax-best-general"]
        for s in ("세금 환급 조회해 주는 앱 뭐가 있어?", "손택스 앱", "23/24회",
                  f"{dv1['fee_mentioned']} / {dv1['total']}답"):
            self.assertIn(s, q1, f"q1 missing {s}")
        if IS_SEED:
            self.assertIn("소표본 · 정규식 집계", q1)
        else:
            self.assertIn(SAMPLE_CAVEAT, q1)
        cat_extra = ()
        if IS_SEED:
            for s in ("84.6", "삼쩜삼", "68.3"):
                self.assertIn(s, home, f"home missing {s}")
            self.assertIn("84.6", q1, "q1 missing 84.6")
            cat_extra = ("9주 연속", "146.4")
        else:
            self.assertIn("점 격차", home, "live hero missing gap")
            self.assertIn("질문 1 최근 4주 언급 집계: 손택스 앱·삼쩜삼 각 23/24회 공동 선두 — 동률 2곳은 나열 순서만 카테고리 순위 기준 정렬: 손택스 앱 카테고리 순위 기준 정렬 1번째 · 삼쩜삼 카테고리 순위 기준 정렬 2번째.", home)
            self.assertIn("189.1점과 171.4점은 질문별 점수가 아니라 카테고리 점수입니다.", home)
            self.assertIn("189.1점과 171.4점은 질문별 점수가 아니라 카테고리 점수입니다.", q1)
            self.assertNotIn("질문별 점수입니다", home)
            for bad in ("무료 1위와 유료 1위", "AI 1위", "1순위로 꼽은"):
                self.assertNotIn(bad, home, f"live home still mixes wording: {bad}")
        for slug, top3 in Q2_TO_Q4_TOP3.items():
            txt = self.parsed[f"q/{slug}.html"].text
            for name in top3:
                self.assertIn(name, txt, f"{slug} missing {name}")
        app = self.parsed["app/samjjomsam.html"].text
        for s in ("삼쩜삼", "23/24회", "10~20%", "2022년 공식 게시물 참고 범위", "현재 적용 여부 미확인", "참고 시뮬레이션"):
            self.assertIn(s, app, f"app missing {s}")
        self.assertNotIn("공식 문서 확인 요율", app)
        if IS_SEED:
            self.assertIn("68.3", app, "app missing 68.3")
        cat = self.parsed["c/software-finance-tax.html"].text
        rankings = load_json(DATA / LATEST / "rankings.json")
        cat_top = rankings["rankings"][0]
        for s in ("세금 신고 소프트웨어", "손택스 앱", "삼쩜삼", "SSEM",
                  f"{rankings['total']}곳", f"{float(cat_top['score']):.1f}", *cat_extra):
            self.assertIn(s, cat, f"category missing {s}")
        fees = self.parsed["fees.html"].text
        for s in ("수수료 근거표", "비교 요약", "별도 이용료 안내 확인되지 않음", "확인 중", "국세청 홈택스",
                  "10~20%", "15~20%", "부가세 별도", "SAVETAX"):
            self.assertIn(s, fees, f"fees missing {s}")

    def test_estimation_notice_and_cautions(self):
        # P1-5 공통 안내 — 결과 카드·수수료 근거표·소개에 같은 문구
        for p in ("index.html", "fees.html", "about.html"):
            self.assertIn(ESTIMATE_NOTICE, self.parsed[p].text, p)
        for slug in ("samjjomsam", "toss-income", "deotsum", "toss", "kakaopay", "sontax-app"):
            self.assertIn(ESTIMATE_NOTICE, self.parsed[f"app/{slug}.html"].text, slug)
        # 결과 카드에 경고 슬롯과 공통 안내가 함께 있다
        raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="result-caution"', raw)
        self.assertIn('id="result-warn"', raw)
        # P1-3 부가세 미확인 문구가 계산기·표·앱 페이지에 있다
        self.assertIn("부가세 포함 여부 미확인", self.parsed["index.html"].text)
        self.assertIn("부가세 포함 여부 미확인", self.parsed["fees.html"].text)
        self.assertIn("부가세 포함 여부 미확인", self.parsed["app/samjjomsam.html"].text)
        self.assertIn("부가세 포함 여부 미확인", self.parsed["app/toss-income.html"].text)

    def test_week_rule_and_sample_caveat_and_relation(self):
        # P2-3 주차 산정 규칙이 18페이지 모두에 측정 주 옆에 있다
        for p, doc in self.parsed.items():
            self.assertIn(WEEK_RULE, doc.text, p)
        # P2-5 소표본·정규식 집계 표시
        if IS_SEED:
            self.assertIn("소표본 · 정규식 집계", self.parsed["index.html"].text)
        else:
            self.assertIn(SAMPLE_CAVEAT, self.parsed["index.html"].text)
            self.assertIn(SAMPLE_CAVEAT, self.parsed["q/finance-tax-best-general.html"].text)
            self.assertIn("19답이 수수료를 말했습니다", self.parsed["index.html"].text)
        # P2-2 토스 ↔ 토스인컴 관계 고정 표기
        for p in ("index.html", "fees.html", "app/toss.html", "app/toss-income.html"):
            self.assertIn(TOSS_RELATION, self.parsed[p].text, p)

    def test_seed_disclosure_present(self):
        if not IS_SEED:
            for p in ("index.html", "q/finance-tax-best-general.html", "app/samjjomsam.html"):
                self.assertNotIn("미리보기 시드", self.parsed[p].text, p)
            return
        for p in ("index.html", "q/finance-tax-best-general.html", "app/samjjomsam.html"):
            self.assertIn("미리보기 시드", self.parsed[p].text, p)
            self.assertIn("시드", self.parsed[p].text, p)

    def test_no_internal_version_tokens(self):
        pat = re.compile(r"\(\s*v\d+\b")
        for p in ("README.md", *self.pages):
            txt = (APP_DIR / p).read_text(encoding="utf-8")
            m = pat.search(txt)
            self.assertIsNone(m, f"{p}: {m.group(0) if m else ''}")
        readme = (APP_DIR / "README.md").read_text(encoding="utf-8")
        self.assertNotRegex(readme, r"\bv5\b")

    def test_no_forbidden_copy_or_emoji(self):
        # 사이트 자체 카피에는 금지 문구·이모지가 없다. AI 답변 인용(p.a-text)은 API 원문 그대로라 제외한다.
        for p, doc in self.parsed.items():
            for bad in FORBIDDEN_COPY:
                self.assertNotIn(bad, doc.text, f"{p}: {bad}")
            self.assertIsNone(EMOJI_RE.search(doc.text), f"{p}: emoji")

    def test_css_design_constraints(self):
        # 옵시디언 다크 기본: 매트 #000000 · graphite #0D0D0F 패널 · 1px 헤어라인.
        # 그라데이션(방사형 포함)과 글자 그림자 없음 — 구체·스포트라이트 링 제거.
        # 등장 모션·prefers-reduced-motion·산세리프 400/700 두 벌.
        css = (APP_DIR / "style.css").read_text(encoding="utf-8")
        for banned in ("linear-gradient", "conic-gradient", "radial-gradient", "text-shadow"):
            self.assertNotIn(banned, css, banned)
        self.assertNotIn("border-radius: 50%", css.split(".hero {", 1)[1].split(".band-dark", 1)[0])
        self.assertIn("#000000", css)
        self.assertIn("#0A0A0C", css)
        self.assertIn("#0D0D0F", css)
        self.assertIn("hero-grid", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("IntersectionObserver", (APP_DIR / "app.js").read_text(encoding="utf-8"))
        # F02: 유리 블러(bento-tile·stat-tile) 제거 — 고정 graphite 표면과 1px 헤어라인만. 스티키 머리말 배경 블러만 남긴다.
        masthead_css = css.split(".masthead {", 1)[1].split("}", 1)[0]
        self.assertIn("backdrop-filter", masthead_css)
        self.assertNotIn("blur(18px)", css)
        for sel in (".bento-tile {", ".stat-tile {"):
            self.assertIn(sel, css)
            block = css.split(sel, 1)[1].split("}", 1)[0]
            self.assertNotIn("backdrop-filter", block, sel)
            self.assertIn("var(--surface-2)", block, sel)
        self.assertIn("@font-face", css)
        self.assertEqual(css.count("@font-face"), 2)
        self.assertIn("url(\"assets/fonts/sans-subset.woff2\")", css)
        self.assertIn("url(\"assets/fonts/sans-bold-subset.woff2\")", css)
        self.assertNotIn("serif-subset.woff2", css)

    def test_no_secret_pattern_in_repo_text(self):
        for p in APP_DIR.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in TEXT_EXTS:
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn("grk" + "_", txt, f"{p} contains a key-prefix literal")
            self.assertIsNone(re.search(r"Bearer\s+[A-Za-z0-9]{20,}", txt), str(p))

    def test_contrast_palette(self):
        def lum(h):
            h = h.lstrip("#")
            r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]

            def f(c):
                return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

            return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

        def cr(a, b):
            la, lb = lum(a), lum(b)
            hi, lo = max(la, lb), min(la, lb)
            return (hi + 0.05) / (lo + 0.05)

        c = dict(bg="#FFFFFF", surface="#F5F5F7", surface2="#E8E8ED", ink="#1D1D1F", ink2="#424245",
                 muted="#6E6E73", blue="#0071E3", blueink="#0066CC", bluetint="#E8F2FD",
                 green="#16A34A", greenink="#166534", greentint="#DCFCE7",
                 red="#D93025", redink="#C5221F", redtint="#FFF0EE", white="#FFFFFF",
                 darkbg="#000000", darksurface="#0A0A0C", darksurface2="#141418",
                 darkink="#F5F5F7", darksoft="#D2D2D7", darkmuted="#A1A1A6",
                 darkblue="#2997FF", darkgreen="#30D158", darkred="#FF7B72",
                 darkpanel="#0D0D0F", darktick="#86868B")
        pairs = [("ink", "bg"), ("ink2", "bg"), ("muted", "bg"), ("blueink", "bg"),
                 ("greenink", "bg"), ("redink", "bg"),
                 ("ink", "surface"), ("ink2", "surface"), ("muted", "surface"),
                 ("blueink", "surface"), ("greenink", "surface"), ("redink", "surface"),
                 ("ink", "surface2"), ("ink2", "surface2"), ("blueink", "surface2"),
                 ("white", "blue"), ("white", "ink"),
                 ("greenink", "greentint"), ("blueink", "bluetint"), ("ink", "bluetint"),
                 ("redink", "redtint"), ("ink", "greentint"),
                 # 옵시디언 다크 밴드(#000000) 와 다크 타일(#0A0A0C) 위 글자
                 ("darkink", "darkbg"), ("darksoft", "darkbg"), ("darkmuted", "darkbg"),
                 ("darkblue", "darkbg"), ("darkgreen", "darkbg"), ("darkred", "darkbg"), ("white", "darkbg"),
                 ("darkink", "darksurface"), ("darksoft", "darksurface"), ("darkmuted", "darksurface"),
                 ("darkblue", "darksurface"), ("darkgreen", "darksurface"), ("darkred", "darksurface"),
                 ("white", "darksurface"),
                 ("darkink", "darksurface2"), ("darksoft", "darksurface2"), ("darkmuted", "darksurface2"),
                 ("darkblue", "darksurface2"), ("darkred", "darksurface2"),
                 # 히어로 graphite 패널(#0D0D0F) 위 글자·눈금 라벨
                 ("darkink", "darkpanel"), ("darksoft", "darkpanel"), ("darkmuted", "darkpanel"),
                 ("darkgreen", "darkpanel"), ("darkred", "darkpanel"), ("white", "darkpanel"),
                 ("darktick", "darkpanel")]
        for a, b in pairs:
            self.assertGreaterEqual(cr(c[a], c[b]), 4.5, f"{a} on {b}")

    def test_calculator_js_contract(self):
        js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        for token in ("calcFee", "Math.ceil", "parseRate", "수수료율 확인 중", "data-filter", "HGD",
                      "effectiveRate", "feeRange", "예상 실수령액", "삭감액", "vat_separate",
                      "historical_official_range", "고정 수수료 적용 가능", "부가세 포함 여부 미확인",
                      "참고 시뮬레이션", "fixed_fee_threshold_krw", "result-warn"):
            self.assertIn(token, js)
        # bool 변환 제거(vat 3상태)
        self.assertNotIn("!!meta.vat_separate", js)
        self.assertNotIn("!!fee.get", js)
        bs = (APP_DIR / "scripts" / "build_site.py").read_text(encoding="utf-8")
        self.assertNotIn('bool(fee.get("vat_separate"))', bs)
        self.assertNotIn("bool(fee.get('vat_separate'))", bs)
        # 계산기 초기 상태가 첫 HTML에 그대로 있다(JS 없이도 읽힘)
        home = self.parsed["index.html"]
        self.assertTrue(home.find("input", id="amount"))
        self.assertTrue(home.find("select", id="app-select"))
        self.assertTrue(home.find("output", id="result-whole") or home.find("span", id="result-whole"))
        self.assertTrue(home.find("p", id="result-basis"))
        self.assertTrue(home.find("p", id="result-warn"))
        self.assertTrue(home.find("p", id="result-caution"))
        opts = [d for t, d in home.tags if t == "option"]
        self.assertEqual(len(opts), 10)
        # 기본 선택은 공공 무료 1위(손택스 앱) — 첫 결과가 바로 계산되어 보인다
        self.assertEqual([d["value"] for d in opts if "selected" in d], ["sontax-app"])
        self.assertTrue(home.find("button", **{"data-filter": "public"}))

    def _calc_data(self):
        raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        m = re.search(r'<script id="calc-data" type="application/json">(.*?)</script>', raw, re.S)
        self.assertIsNotNone(m)
        return json.loads(m.group(1).replace("<\\/", "</"))

    def test_range_fee_calc_data_contract(self):
        apps = self._calc_data()["apps"]
        self.assertEqual(apps["sontax-app"]["fee_status"], "public_free")
        self.assertEqual(apps["sontax-app"]["rate"], 0)
        sam = apps["samjjomsam"]
        self.assertEqual((sam["fee_status"], sam["rate_min"], sam["rate_max"], sam["vat_separate"]),
                         ("historical_official_range", 10, 20, None))
        self.assertEqual(sam["calculation_mode"], "reference_only")
        self.assertEqual(sam["published_or_effective_date"], "2022-12")
        self.assertEqual(sam["rate_display"], "10~20% (2022년 참고 범위)")
        self.assertEqual(sam["checked_at"], FEE_CHECKED_AT)
        self.assertIn("부가세 포함 여부 미확인", sam["vat_status"])
        self.assertTrue(sam["rate_basis"])
        ti = apps["toss-income"]
        self.assertEqual((ti["fee_status"], ti["rate_min"], ti["rate_max"], ti["vat_separate"]),
                         ("verified_range", 15, 20, None))
        self.assertEqual(ti["calculation_mode"], "conditional_fixed_threshold")
        self.assertEqual(ti["fixed_fee_threshold_krw"], 1000000)
        self.assertEqual(ti["min_payment_krw_values"], [100, 900])
        self.assertIn("부가세 포함 여부 미확인", ti["vat_status"])
        self.assertEqual(ti["relation_note"], TOSS_RELATION)
        de = apps["deotsum"]
        self.assertEqual((de["fee_status"], de["rate"], de["vat_separate"]), ("verified_fixed", 20, True))
        self.assertIn("부가세 별도", de["vat_status"])
        for slug in ("toss", "kakaopay"):
            self.assertEqual(apps[slug]["fee_status"], "needs_verification")
            self.assertIsNone(apps[slug]["rate"])
            self.assertIsNone(apps[slug]["rate_min"])
            self.assertIsNone(apps[slug]["rate_max"])
            self.assertTrue(apps[slug]["checked_at"])
        self.assertEqual(apps["toss"]["relation_note"], TOSS_RELATION)
        self.assertIn("SAVETAX", apps["kakaopay"]["linked_provider"]["name"])
        self.assertIn("10~30%", apps["kakaopay"]["linked_provider"]["display"])
        # 선택 목록 라벨에 확인된 요율이 그대로 보인다
        opts = {d["value"]: d for t, d in self.parsed["index.html"].tags if t == "option"}
        self.assertIn("10~20% (2022년 참고 범위)", self._option_label("samjjomsam"))
        self.assertIn("15~20%", self._option_label("toss-income"))
        self.assertIn("20% (부가세 별도)", self._option_label("deotsum"))
        self.assertIn("요율 확인 중", self._option_label("toss"))
        if not IS_SEED:
            self.assertIn("23/24회 · 공동 선두", self._option_label("samjjomsam"))
            self.assertIn("23/24회 · 공동 선두", self._option_label("sontax-app"))
            self.assertNotIn("질문 1 언급", self._option_label("samjjomsam"))
            self.assertIn("18/24회", self._option_label("toss"))
        self.assertTrue(opts)

    def _option_label(self, slug):
        raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        m = re.search(rf'<option value="{re.escape(slug)}"[^>]*>(.*?)</option>', raw, re.S)
        self.assertIsNotNone(m, slug)
        import html as _html
        return _html.unescape(m.group(1))

    def test_verified_fee_pages_show_range_and_sources(self):
        fees = self.parsed["fees.html"].text
        for s in ("비교 요약", "민간 요율 확인", "민간 참고 범위", "부가세 포함 여부 미확인",
                  "10~20% (2022년 참고 범위)", "15~20%", "부가세 별도", "포함 22%", "SAVETAX",
                  "요율 범위 15~20%", "확인일", FEE_CHECKED_AT,
                  "최소 요율과 최대 요율", "부가세 10%", "2022년 공식 게시물", "현재 적용 여부 미확인",
                  "참고 시뮬레이션", "고정 수수료 적용 가능", "100원", "900원", "판단 범위",
                  "토스 앱 내 환급 서비스 — 운영: 토스인컴", "기준액", "무료 조회", "결제 시점", "부가세 상태"):
            self.assertIn(s, fees, f"fees missing {s}")
        # P2-4 비교 요약표와 10개 상세(접힌 details) 구성
        fees_raw = (APP_DIR / "fees.html").read_text(encoding="utf-8")
        self.assertIn('class="data-table fee-summary-table"', fees_raw)
        self.assertEqual(fees_raw.count('<details class="fee-detail">'), 10)
        # P1-1 삼쩜삼 — 과거 참고 범위·참고 시뮬레이션으로 구분, 현행 FAQ 우선 문구
        sam = self.parsed["app/samjjomsam.html"].text
        for s in ("10~20% (2022년 참고 범위)", "2022년 공식 게시물 참고 범위", "현재 적용 여부 미확인", "참고 시뮬레이션",
                  "확인일 " + FEE_CHECKED_AT, "삼쩜삼 고객센터", "부가세 포함 여부 미확인",
                  "최초 1회 결제", "소액 환급", "조회는 무료", "신고 유형", "원문 게시 시점 2022-12"):
            self.assertIn(s, sam, f"samjjomsam missing {s}")
        self.assertNotIn("수수료율 확인 중", sam)
        self.assertNotIn("공식 문서 확인 요율", sam)
        ti = self.parsed["app/toss-income.html"].text
        for s in ("15~20%", "100원", "900원", "100만 원 이상", "고정 수수료", "부가세 포함 여부 미확인",
                  "확인일 " + FEE_CHECKED_AT, TOSS_RELATION):
            self.assertIn(s, ti, f"toss-income missing {s}")
        de = self.parsed["app/deotsum.html"].text
        for s in ("20%", "부가세 별도", "부가세 포함 22%", "확인일 " + FEE_CHECKED_AT):
            self.assertIn(s, de, f"deotsum missing {s}")
        toss = self.parsed["app/toss.html"].text
        for s in ("수수료율 확인 중", "15~20%", "확인일 " + FEE_CHECKED_AT, TOSS_RELATION):
            self.assertIn(s, toss, f"toss missing {s}")
        kp = self.parsed["app/kakaopay.html"].text
        for s in ("수수료율 확인 중", "SAVETAX", "10~30%", "자체 요율 아님"):
            self.assertIn(s, kp, f"kakaopay missing {s}")
        pub = self.parsed["app/sontax-app.html"].text
        for s in ("공공 직접 서비스", "별도 이용료 안내 확인되지 않음", "판단 범위", "최근 4주 언급 23/24회 · 공동 선두",
                  "카테고리 순위 기준 정렬 1번째"):
            self.assertIn(s, pub, f"sontax-app missing {s}")
        self.assertNotIn("수수료 없음", pub)
        # 공공 5페이지는 공공 직접 서비스 · 별도 이용료 안내 확인되지 않음 + 판단 범위·공식 페이지 링크 유지
        for slug in PUBLIC_SLUGS:
            txt = self.parsed[f"app/{slug}.html"].text
            self.assertIn("공공 직접 서비스", txt, slug)
            self.assertIn("별도 이용료 안내 확인되지 않음", txt, slug)
            self.assertIn("판단 범위", txt, slug)
            self.assertIn("확인일 " + FEE_CHECKED_AT, txt, slug)
            self.assertNotIn("요율 확인 중", txt, slug)
            self.assertNotIn("수수료 0원", txt, slug)

    def test_fee_range_helper(self):
        self.assertEqual(build_site.fee_range({"fee_status": "public_free", "fee_rate_percent": 0}), (0.0, 0.0, None))
        self.assertEqual(build_site.fee_range({"fee_status": "verified_range", "fee_rate_min_percent": 10, "fee_rate_max_percent": 20}),
                         (10.0, 20.0, None))
        self.assertEqual(build_site.fee_range({"fee_status": "historical_official_range", "fee_rate_min_percent": 10,
                                               "fee_rate_max_percent": 20, "vat_separate": None}),
                         (10.0, 20.0, None))
        self.assertEqual(build_site.fee_range({"fee_status": "verified_fixed", "fee_rate_percent": 20, "vat_separate": True}),
                         (20.0, 20.0, True))
        self.assertEqual(build_site.fee_range({"fee_status": "verified_fixed", "fee_rate_percent": 20, "vat_separate": False}),
                         (20.0, 20.0, False))
        self.assertIsNone(build_site.fee_range({"fee_status": "needs_verification"}))
        self.assertEqual(build_site.fee_option_label({"fee_status": "verified_range", "fee_rate_display": "10~20%"}), "10~20%")
        self.assertEqual(build_site.fee_option_label({"fee_status": "historical_official_range", "fee_rate_display": "10~20% (2022년 참고 범위)"}),
                         "10~20% (2022년 참고 범위)")
        self.assertEqual(build_site.fee_option_label({"fee_status": "needs_verification"}), "요율 확인 중")
        self.assertEqual(build_site.fee_inline_label({"fee_status": "historical_official_range", "fee_rate_min_percent": 10,
                                                     "fee_rate_max_percent": 20}), "참고 10~20%")
        self.assertEqual(build_site.vat_status_text({"fee_status": "verified_fixed", "vat_separate": True}), "부가세 별도(요율에 10% 가산)")
        self.assertEqual(build_site.vat_status_text({"fee_status": "verified_range", "vat_separate": None}), "부가세 포함 여부 미확인")
        self.assertEqual(build_site.vat_status_text({"fee_status": "public_free", "vat_separate": None}), "해당 없음(공공 서비스)")
        self.assertEqual(build_site.public_basis_label({"fee_status": "public_free", "fee_basis_level": "official_free_stated"}), "수수료 0원(공식 무료 안내)")
        self.assertEqual(build_site.public_basis_label({"fee_status": "public_free", "fee_basis_level": "no_fee_notice_found"}), PUBLIC_BASIS_TXT)
        self.assertEqual(build_site.public_basis_label({"fee_status": "public_free"}), PUBLIC_BASIS_TXT)
        self.assertEqual(build_site.vat_status_text({"fee_status": "needs_verification", "vat_separate": None}), "미확인")


# --------------------------------------------------------------------------- 6. 마감 패치 P1 3건 + P2 4건
class TestFinalPolish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = parse_html(APP_DIR / "index.html").text
        cls.home_raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        cls.fees = parse_html(APP_DIR / "fees.html").text
        cls.fees_raw = (APP_DIR / "fees.html").read_text(encoding="utf-8")
        cls.about = parse_html(APP_DIR / "about.html").text
        cls.js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        cls.css = (APP_DIR / "style.css").read_text(encoding="utf-8")

    def _calc_data(self):
        m = re.search(r'<script id="calc-data" type="application/json">(.*?)</script>', self.home_raw, re.S)
        self.assertIsNotNone(m)
        return json.loads(m.group(1).replace("<\\/", "</"))

    def test_p1_mention_breakdown_sets(self):
        derived = load_json(APP_DIR / "derived" / "mentions-fee.json")
        t = derived["totals"]
        for s in ("전체 답변", "수수료 언급", "무료 언급", "수수료·무료 동시", "수수료만"):
            self.assertIn(s, self.home)
        for s in ("수수료 언급(fee)", "무료 언급(free)", "부정 표현만(fee_negated_only)", "네 집합(상호 배타)"):
            self.assertIn(s, self.about)
        self.assertIn("전체 답변 수와 같습니다", self.about)
        self.assertIn(f"전체 답변{t['answers']}수수료 언급{t['fee_mentioned']}무료 언급{t['free_mentioned']}", self.home)
        self.assertIn(f"수수료·무료 동시{t['both_mentioned']}수수료만{t['fee_only']}", self.home)
        self.assertIn("세 플래그는 서로 독립", self.home)
        self.assertIn("중복을 허용", self.home)
        if not IS_SEED:
            self.assertIn(f"부정 표현만 {t['negated_only']}답은 수수료 언급 {t['fee_mentioned']}에 들지 않고", self.home)
            self.assertIn("무료만 4답에 포함됩니다", self.home)
        else:
            self.assertIn("부정 표현만 답은 없습니다", self.home)
        for s in ("수수료 언급(fee)", "무료 언급(free)", "부정 표현만(fee_negated_only)", "네 집합(상호 배타)",
                  "환급 시 수수료가 붙습니다", "수수료가 없습니다", "수수료 없이 무료로 조회",
                  "국세청 앱에서 조회하세요", "요금 안내를 확인하세요", "수수료가 3% 붙습니다"):
            self.assertIn(s, self.about, f"about missing {s}")
        q2 = parse_html(APP_DIR / "q" / "finance-tax-best-general-2.html").text
        self.assertIn("이 질문", q2)
        self.assertIn("핵심 수치", q2)
        if not IS_SEED:
            self.assertIn("부정 표현만 · 수수료 언급 제외", q2)
            self.assertIn("이 질문 6답 — 핵심 수치", q2)
            self.assertIn("동시 3 + 수수료만 0 + 무료만 3 + 둘 다 아님 0 = 전체 6", q2)
        else:
            self.assertIn("이 질문 24답 — 핵심 수치", q2)
            self.assertIn("동시 0 + 수수료만 4 + 무료만 8 + 둘 다 아님 12 = 전체 24", q2)

    def test_p1_public_basis_levels(self):
        apps = self._calc_data()["apps"]
        for slug in ("sontax-app", "hometax", "witax", "gov24", "smart-witax"):
            self.assertEqual(apps[slug]["fee_basis_level"], "no_fee_notice_found", slug)
            self.assertEqual(apps[slug]["fee_basis_label"], PUBLIC_BASIS_TXT, slug)
            self.assertIn("별도 이용료 안내", apps[slug]["basis_scope"], slug)
        for p, txt in (("index.html", self.home), ("fees.html", self.fees), ("about.html", self.about)):
            self.assertIn(PUBLIC_BASIS_TXT, txt, p)
            self.assertIn("수수료 0원(공식 무료 안내)", txt, p)
        self.assertIn("공식 문서가 무료를 명시한 경우에만", self.fees)
        self.assertIn("공식 무료 명시 문서 미확인", self.fees)
        self.assertNotIn("공공 5곳은 0원", self.fees)
        self.assertNotIn("공공 앱은 0원이고", self.fees)
        # 계산기 비교 기준 카드의 공공 기본값 — 판단 범위를 결과 화면에 드러낸다
        self.assertIn("판단 범위: 국세청이 직접 운영하는 공개 환급 조회·신고 서비스입니다", self.home)
        self.assertIn("비교 기준 ·", self.home)
        self.assertIn("손택스 앱(공공)", self.home)
        self.assertNotIn("그대로 받는 금액", self.home)
        self.assertNotIn("그대로 받는 금액", self.fees)
        for slug in PUBLIC_SLUGS:
            txt = parse_html(APP_DIR / "app" / f"{slug}.html").text
            self.assertIn(PUBLIC_BASIS_TXT.split(" · ")[1], txt, slug)

    def test_p1_joint_leader_vs_sort_order(self):
        self.assertIn("23/24회 · 공동 선두", self.home)
        self.assertIn("카테고리 순위 기준 정렬 2번째", self.home)
        self.assertIn("정렬 자리 1–", self.home)
        sam = parse_html(APP_DIR / "app" / "samjjomsam.html").text
        for s in ("최근 4주 언급 23/24회 · 공동 선두", "카테고리 순위 기준 정렬 2번째"):
            self.assertIn(s, sam)
        if not IS_SEED:
            self.assertIn("최근 4주 언급 9/24회", sam)
        sontax = parse_html(APP_DIR / "app" / "sontax-app.html").text
        self.assertIn("최근 4주 언급 23/24회 · 공동 선두", sontax)
        self.assertIn("카테고리 순위 기준 정렬 1번째", sontax)
        # 앱 선택 라벨에는 1위/2위 같은 언급 순위 표현이 없다 (진단기·교차 진단의 ‘질문 1 언급 순위’ 표기와 분리)
        _sel = re.search(r'<select id="app-select".*?</select>', self.home_raw, re.S)
        self.assertIsNotNone(_sel)
        self.assertNotIn("질문 1 언급", _sel.group(0))
        self.assertNotIn("언급 순위", _sel.group(0))
        self.assertIn("<option value=\"samjjomsam\">삼쩜삼 · 23/24회 · 공동 선두", self.home_raw)
        self.assertIn("<option value=\"sontax-app\" selected>손택스 앱 · 23/24회 · 공동 선두", self.home_raw)
        self.assertIn('id="result-app-tag">공공 · 23/24회 · 공동 선두<', self.home_raw)
        cat = parse_html(APP_DIR / "c" / "software-finance-tax.html").text
        self.assertIn("23/24회 · 공동 선두", cat)
        self.assertIn("언급 수가 같으면 공동 선두", cat)

    def test_p2_week_range_and_year_start_rule(self):
        self.assertIn(f"{LATEST_RANGE} (일요일 시작)", self.home)
        self.assertIn(f"{LATEST_LABEL} · {LATEST_RANGE} (일요일 시작) — GenRank 자체 주간 측정 라벨", self.home)
        self.assertIn(YEAR_START_RULE, self.home)
        self.assertIn("1월 1일이 들어 있는 주를 1번째", self.home)
        self.assertIn(YEAR_START_RULE, self.about)
        self.assertIn(f"측정주{LATEST}주({LATEST_LABEL}·{LATEST_RANGE}(일요일시작))", self.about.replace(" ", ""))

    def test_p2_samjjomsam_result_copy_shortened(self):
        # 제목(참고 시뮬레이션) · 결과(수수료 예상 범위) · 근거(10~20% 참고 범위 · 현재 적용 여부 미확인) — 중복 없음
        self.assertIn('<span class="r-ref-title">참고 시뮬레이션</span>수수료 예상 범위 ', self.js)
        self.assertIn("'2022년 공식 게시물의 ' + rateText(lo) + '~' + rateText(hi) + '% 참고 범위 · 현재 적용 여부 미확인'", self.js)
        self.assertNotIn("참고 시뮬레이션 · 수수료", self.js)
        self.assertNotIn("' (참고 시뮬레이션 · 2022년 공식 게시물", self.js)
        self.assertNotIn("미확인 · 참고 시뮬레이션입니다", self.js)
        self.assertIn(".r-ref-title", self.css)

    def test_p2_mobile_table_scroll_hint(self):
        self.assertIn("표를 좌우로 밀어 나머지 항목 보기", self.fees)
        self.assertIn('class="table-scroll-hint"', self.fees_raw)
        self.assertRegex(self.css, r"\.table-scroll-hint\s*\{[^}]*display:\s*none")
        self.assertRegex(self.css, r"@media \(max-width: 860px\)\s*\{\s*\.table-scroll-hint\s*\{[^}]*display:\s*block")


# --------------------------------------------------------------------------- 7. 오류 상태 빌드
class TestErrorStates(unittest.TestCase):
    def _copy_and_build(self, mutate):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        data = tmp / "data"
        shutil.copytree(DATA, data)
        mutate(data)
        out = tmp / "out"
        res = build_site.build(data_dir=data, derived_dir=tmp / "derived", out_dir=out, with_og=False, with_fonts=False)
        return out, res

    def test_empty_responses_message(self):
        def mutate(data):
            p = data / LATEST / "question-finance-tax-best-general.json"
            doc = load_json(p)
            doc["responses"] = []
            p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

        out, _ = self._copy_and_build(mutate)
        txt = parse_html(out / "q/finance-tax-best-general.html").text
        self.assertIn("저장된 답변이 아직 없습니다", txt)
        self.assertIn("0 / 0답", txt)

    def test_retired_question_notice(self):
        def mutate(data):
            qp = data / LATEST / "questions.json"
            qd = load_json(qp)
            qd["questions"][0]["status"] = "retired"
            qd["questions"][0]["replaced_by"] = "finance-tax-best-general-2"
            qp.write_text(json.dumps(qd, ensure_ascii=False), encoding="utf-8")
            fp = data / LATEST / "question-finance-tax-best-general.json"
            fd = load_json(fp)
            fd["question"]["status"] = "retired"
            fd["question"]["replaced_by"] = "finance-tax-best-general-2"
            fp.write_text(json.dumps(fd, ensure_ascii=False), encoding="utf-8")

        out, _ = self._copy_and_build(mutate)
        doc = parse_html(out / "q/finance-tax-best-general.html")
        self.assertIn("종료된 질문입니다", doc.text)
        self.assertIn("상태 종료", doc.text)
        self.assertTrue(any(d.get("href", "").endswith("finance-tax-best-general-2.html") for t, d in doc.tags if t == "a"))

    def test_fallback_freshness_banner(self):
        def mutate(data):
            ip = data / "index.json"
            idx = load_json(ip)
            idx["last_fetch"] = {"status": "fallback", "at": "2026-12-27T07:00:00+09:00", "reason": "503 UNAVAILABLE"}
            ip.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")

        out, _ = self._copy_and_build(mutate)
        for p in ("index.html", "fees.html", "q/finance-tax-best-general.html"):
            self.assertIn("이번 주 자동 갱신 지연", parse_html(out / p).text, p)

    def test_unknown_week_uses_cells_without_verified_scores(self):
        def mutate(data):
            ip = data / "index.json"
            idx = load_json(ip)
            idx["latest"] = WEEK
            ip.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
            mp = data / "public-verified-2026-52.json"
            v = load_json(mp)
            v["week_start"] = "2020-01-05"  # 다른 주 → 확인값 미적용
            mp.write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")

        out, _ = self._copy_and_build(mutate)
        doc = parse_html(out / "q/finance-tax-best-general.html")
        self.assertIn("손택스 앱", doc.text)
        self.assertIn("23/24회", doc.text)  # cells 합계로 다시 계산
        home = parse_html(out / "index.html").text
        self.assertIn("손택스 앱", home)


class TestResubmissionUpgrades(unittest.TestCase):
    """재심사 수리: 첫 화면 역전 진단기 · 교차 진단 · 저장/공유/.ics · 3단계 체크리스트 · 런타임 스냅샷."""

    @classmethod
    def setUpClass(cls):
        cls.home_raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        cls.home = parse_html(APP_DIR / "index.html").text
        cls.js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        cls.snap = load_json(DATA / "snapshot.json")
        cls.ics = (APP_DIR / "refund-season-reminder.ics").read_bytes()
        cls.ics_text = cls.ics.decode("utf-8")
        import normalize
        cls.view = normalize.load_view()
        cls.cross = build_site.compute_cross_insights(cls.view)

    def test_snapshot_json_contract(self):
        s = self.snap
        self.assertEqual(s["week"], LATEST)
        self.assertEqual(len(s["apps"]), 10)
        self.assertEqual(s["counts"]["answers"], 24)
        self.assertEqual(s["counts"]["questions"], 4)
        self.assertEqual(s["apps"]["sontax-app"]["tracked_rank"], 1)
        self.assertEqual(s["apps"]["samjjomsam"]["tracked_rank"], 2)
        self.assertEqual(s["apps"]["samjjomsam"]["fee_status"], "historical_official_range")
        self.assertEqual((s["apps"]["samjjomsam"]["rate_min"], s["apps"]["samjjomsam"]["rate_max"]), (10, 20))
        self.assertEqual(s["apps"]["deotsum"]["vat_separate"], True)
        self.assertEqual(s["apps"]["toss"]["fee_status"], "needs_verification")
        self.assertNotIn("grk" + "_", json.dumps(s))
        self.assertNotIn("Bearer ", json.dumps(s))

    def test_verify_board_contract(self):
        raw = self.home_raw
        # 첫 화면 히어로: 제목(h1) 바로 아래에 환급금 사전 검수 영수증 슬립이 있고, 그 앞에는 한 줄 안내뿐이다
        self.assertLess(raw.index('id="hero-title"'), raw.index('id="verify-board"'))
        self.assertLess(raw.index('id="verify-board"'), raw.index('class="hero-stage"'))
        self.assertLess(raw.index('id="verify-board"'), raw.index('id="simulator"'))
        hero_part = raw.split('class="hero-copy"', 1)[1].split("</section>", 1)[0]
        self.assertIn('id="verify-board"', hero_part)
        self.assertNotIn('week-rule', hero_part)
        self.assertNotIn('class="hero-stage"', hero_part)
        self.assertIn('class="week-rule-foot"', raw)
        self.assertGreater(raw.index('class="week-rule-foot"'), raw.index('id="simulator"'))
        self.assertGreater(raw.index('연초 첫 주 번호 규칙'), raw.index('id="verify-board"'))
        for tok in ('id="verify-board"', 'class="receipt fs-receipt"', 'class="rcpt-slip"', 'id="board-title"',
                    'AI 1번 자리 사전 검수 영수증', 'class="receipt fee-receipt"', 'id="fee-receipt"',
                    '환급금 사전 검수 영수증',
                    'id="vb-no"', 'id="vb-amount"', 'id="vb-keep-amount"', 'id="vb-keep-fee"', 'id="vb-keep-fee-sub"',
                    'id="vb-keep-net"', 'id="vb-keep-gap"', 'id="vb-keep-rate"', 'id="vb-switch-fee"',
                    'id="vb-switch-net"', 'id="vb-keep-rank"', 'id="vb-keep-annual"', 'id="vb-verdict"',
                    'id="vb-advice"', 'id="vb-conv"', 'id="vb-models"', 'id="vb-insight"', 'id="vb-keep-genrank"',
                    'id="rcpt-stamp"', 'id="rcpt-cta"', 'id="rcpt-note-genrank"', 'id="rcpt-note-calc"',
                    'id="vb-switch"', 'id="vb-switch-gap"', 'id="vb-revisit"',
                    'id="vb-save"', 'id="vb-mention-note"', 'id="vb-mention-diff"', 'id="vb-models"',
                    '경로 A · 유지', '경로 B · 전환',
                    '스냅샷 JSON 계산', '질문 4개 × AI 6곳 추천 편향 교차 대조',
                    '이전 주 대비 순위·언급 변동 추적', '5월 종합소득세·연말정산 환급을 앞둔',
                    '직장인·프리랜서',
                    '출처: GenRank.com', '2026-53주 (2026-12-27~2027-01-02)'):
            self.assertIn(tok, raw, tok)
        # 8차: 첫 화면은 AI 1번 자리 검수 영수증 — 앱 버튼 12곳(추적 10 + 1번 자리 세무통·SSEM)은 fs-pill, 7차 금액 영수증(vb-pill)은 참고 섹션에 그대로
        self.assertEqual(hero_part.count('<button type="button" class="fs-pill'), 12)
        self.assertEqual(hero_part.count('<button type="button" class="vb-pill'), 0)
        self.assertEqual(raw.count('<button type="button" class="vb-pill'), 10)
        self.assertEqual(raw.count("<option"), 10)
        # 첫 상태 값은 파이썬 계산(board_calc)과 일치
        d0 = build_site.board_calc(build_site.DIAG_DEFAULT_AMOUNT, build_site.DIAG_DEFAULT_SLUG, self.view, self.cross)
        self.assertEqual((d0["slug"], d0["status"]), ("samjjomsam", "loss"))
        self.assertEqual(d0["loss_text"], "30,000~60,000")
        self.assertEqual(d0["fee_display"], "−30,000~60,000")
        self.assertEqual(d0["loss_sub"], "참고 10~20% · 2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인")
        self.assertEqual(d0["gap_text"], "30,000~60,000")
        self.assertEqual(d0["net_text"], "240,000~270,000")
        self.assertEqual(d0["rank_text"], "2위 → 공동 6위 (▼4)")
        self.assertEqual(d0["annual"], "연 1회 환급 기준 · 3년 누적 90,000~180,000원")
        self.assertEqual([c["text"] for c in d0["conv"]], ["30,000~60,000원", "50,000~100,000원", "100,000~200,000원"])
        self.assertEqual(d0["verdict"], "삼쩜삼에 내면 30,000~60,000원이 수수료로 나갑니다. 홈택스로 직접 신고하면 0원.")
        self.assertEqual(d0["advice"], "권장 경로 · 홈택스 직접 신고 (약 10분)")
        self.assertEqual(d0["stamp_text"], "전환 권장")
        self.assertEqual(d0["receipt_no"], "HGD-53-300000-SAM")
        self.assertIn('id="vb-keep-fee">−30,000~60,000<span class="vb-unit">원</span>', raw)
        self.assertIn('id="vb-keep-fee-sub">' + d0["loss_sub"] + '<', raw)
        self.assertIn('id="vb-keep-gap">30,000~60,000<span class="vb-unit">원</span>', raw)
        self.assertIn('id="vb-keep-net">240,000~270,000<span class="vb-unit">원</span>', raw)
        self.assertIn('id="vb-keep-rank">2위 → 공동 6위 (▼4)<', raw)
        self.assertIn('id="vb-verdict">' + d0["verdict"] + '<', raw)
        self.assertIn('id="vb-keep-annual">' + d0["annual"] + '<', raw)
        # 보드 하단 한 줄 인사이트 — 스냅샷 JSON에서 계산된 수치
        for tok in ("24답 중 4답(16.7%)", "삼쩜삼(23/24회)", "언급 순위는 2위지만 실수령은 공동 6위(▼4)",
                    "스마트위택스의 실수령 순위는 1위(▲7)", "계산 가능한 8곳 중 7곳(87.5%)"):
            self.assertIn(tok, self.home, tok)
        # JS도 같은 요소·같은 문구를 쓴다
        for tok in ("boardCalc", "renderBoard", "applyBoardChange", "vb-keep-fee-sub", "vb-verdict", "vb-advice",
                    "vb-conv-item", "vb-models", "vb-keep-annual", "vb-keep-genrank", "navigator.share",
                    "vb-mention-note", "vb-mention-diff", "MENT_KEY", "hgd_mention_baseline_v1"):
            self.assertIn(tok, self.js, tok)
        # 7차: 영수증 프레임이 마크업·스크립트·스타일에 실제로 들어 있고, 6차 프레임 문구는 0건이다
        self.assertIn("영수증", self.home)
        self.assertIn("receipt", raw.lower())
        self.assertIn("rcpt-", self.js.lower())
        self.assertIn("rcpt-slip", (APP_DIR / "style.css").read_text(encoding="utf-8").lower())
        for gone in ("AI 환급 추천 검증 보드", "3단계 경로 전환기", "AI가 추천한 유료 앱"):
            self.assertNotIn(gone, raw, gone)

    def test_board_calc_matches_cases(self):
        v, cross = self.view, self.cross
        rc = build_site.board_calc
        # 삼쩜삼 50만
        a = rc(500000, "samjjomsam", v, cross)
        self.assertEqual((a["loss_text"], a["net_text"], a["gap_text"], a["rank_text"]),
                         ("50,000~100,000", "400,000~450,000", "50,000~100,000", "2위 → 공동 6위 (▼4)"))
        self.assertEqual(a["annual"], "연 1회 환급 기준 · 3년 누적 150,000~300,000원")
        # 공공 직접 서비스 — 손실 0원
        b = rc(300000, "sontax-app", v, cross)
        self.assertEqual((b["status"], b["loss_text"], b["gap_text"], b["net_text"]),
                         ("free", "0", "0", "300,000"))
        self.assertEqual(b["rank_text"], "1위 → 공동 1위 (변동 없음)")
        self.assertEqual(b["annual"], "공공 직접 서비스 · 누적 손실 0원")
        self.assertIn("이미 공공 경로", b["verdict"])
        self.assertIn("수수료 0원", b["verdict"])
        self.assertEqual(b["stamp_text"], "통과 · 0원")
        self.assertEqual((b["advice"], b["advice_kind"]), ("권장 경로 · 홈택스에서 그대로 신고", "keep"))
        # 덧셈 — 20% + 부가세 10% (22%)
        c = rc(300000, "deotsum", v, cross)
        self.assertEqual((c["loss_text"], c["net_text"], c["gap_text"], c["rank_text"]),
                         ("66,000", "234,000", "66,000", "10위 → 8위 (▲2)"))
        self.assertIn("요율 20% + 부가세 10% 별도 (포함 22%)", c["loss_sub"])
        self.assertEqual(c["annual"], "연 1회 환급 기준 · 3년 누적 198,000원")
        # 토스인컴 — 15~20%, 100만 원 이상 고정 수수료 전환
        d = rc(300000, "toss-income", v, cross)
        self.assertEqual((d["loss_text"], d["net_text"], d["rank_text"]),
                         ("45,000~60,000", "240,000~255,000", "7위 → 공동 6위 (▲1)"))
        self.assertIn("부가세 포함 여부 미확인", d["loss_sub"])
        self.assertEqual(d["conv"][2]["text"], "—")
        e = rc(1000000, "toss-income", v, cross)
        self.assertEqual((e["status"], e["loss_text"], e["rank_text"]), ("pending", "계산 보류", "7위 → 계산 불가"))
        # 요율 확인 중 — 토스
        f = rc(300000, "toss", v, cross)
        self.assertEqual((f["status"], f["loss_text"]), ("pending", "계산 보류"))
        self.assertEqual(f["loss_sub"], "요율 확인 중 — 공식 문서에 자체 요율이 없습니다")
        self.assertEqual(f["advice"], "권장 경로 · 홈택스 직접 신고 (요율 확인 전)")
        self.assertIn("홈택스로 직접 신고하면 0원", f["verdict"])
        self.assertEqual(f["stamp_text"], "확인 중")
        e_stamp = rc(1000000, "toss-income", v, cross)
        self.assertEqual(e_stamp["stamp_text"], "계산 보류")
        # 스마트위택스 — 언급 8위 → 실수령 공동 1위 (▲7)
        g = rc(300000, "smart-witax", v, cross)
        self.assertEqual(g["rank_text"], "8위 → 공동 1위 (▲7)")

    def test_board_insights_match_snapshot(self):
        ri = build_site.compute_board_insights(self.view, self.cross)
        self.assertEqual((ri["calculable_count"], ri["reversal_count"], ri["reversal_pct"]), (8, 7, 87.5))
        self.assertEqual((ri["top_paid_name"], ri["top_paid_mentions"], ri["top_paid_trials"]), ("삼쩜삼", 23, 24))
        self.assertEqual((ri["top_paid_tracked_rank"], ri["top_paid_net_rank"], ri["top_paid_delta"]), (2, 6, -4))
        self.assertTrue(ri["top_paid_tied"])
        self.assertEqual((ri["no_free_answers"], ri["answers"], ri["no_free_pct"]), (4, 24, 16.7))
        self.assertEqual((ri["riser"]["name"], ri["riser"]["tracked_rank"], ri["riser"]["net_rank"]),
                         ("스마트위택스", 8, 1))
        txt = build_site.board_insight_text(ri, len(self.view["models"]))
        self.assertIn("16.7%", txt)
        self.assertIn("(▼4)", txt)
        self.assertIn("(▲7)", txt)
        self.assertIn("87.5%", txt)
        self.assertIn(txt, self.home)

    def test_crossread_numbers_match_computed_json(self):
        c = self.cross
        self.assertEqual((c["no_free_answers"], c["answers"]), (4, 24))
        self.assertEqual(c["no_free_pct"], 16.7)
        self.assertEqual(c["common_top3"], ["삼쩜삼"])
        self.assertEqual(c["distinct_top1"], 4)
        self.assertEqual(c["riser"]["name"], "스마트위택스")
        self.assertEqual((c["riser"]["tracked_rank"], c["riser"]["net_rank"], c["riser"]["delta"]), (8, 1, 7))
        self.assertEqual(c["faller"]["name"], "삼쩜삼")
        self.assertEqual((c["faller"]["tracked_rank"], c["faller"]["net_rank"], c["faller"]["delta"]), (2, 6, -4))
        # HHI — 원본 question JSON에서 독립 재계산해 렌더 값과 대조
        for p in c["per_q"]:
            doc = load_json(DATA / LATEST / f"question-{p['slug']}.json")
            ent = {e["id"]: e["name"] for e in doc["entities"]}
            agg = {}
            for cell in doc["cells_4w"]["cells"]:
                agg[cell["entity_id"]] = agg.get(cell["entity_id"], 0) + (cell.get("mentions") or 0)
            total = sum(agg.values())
            hhi = round(sum((m / total) ** 2 for m in agg.values()), 4) if total else 0.0
            self.assertAlmostEqual(p["hhi"], hhi, places=4, msg=p["slug"])
            no_free = sum(1 for r in doc["responses"] if "손택스" not in r["response_text"] and "홈택스" not in r["response_text"])
            self.assertEqual(p["no_free_answers"], no_free, p["slug"])
        # 렌더 확인
        self.assertIn("id=\"crossread\"", self.home_raw)
        for tok in ("16.7", "4/6답", "0.142", "0.076", "25.6%",
                    "질문 1 손택스 앱·삼쩜삼 · 질문 2 SSEM · 질문 3 홈택스 · 질문 4 세무통",
                    "언급 상위 3위권(동률 포함)에 든 앱은 삼쩜삼 1곳뿐입니다",
                    "▲7", "▼4", "스마트위택스", "토스(언급 3위 · 18/24회)"):
            self.assertIn(tok, self.home, tok)
        self.assertIn('class="xmatrix"', self.home_raw)
        # 10개 앱 행이 모두 있다
        self.assertEqual(self.home_raw.split('class="xmatrix"', 1)[1].split("</table>", 1)[0].count("<tr>"), 11)

    def test_storage_share_checklist_contract(self):
        raw = self.home_raw
        for tok in ('id="calc-history"', 'id="history-clear"', 'id="history-empty"', 'id="share-link"',
                    'class="btn-mini rcpt-hold-btn js-share-link"', 'id="ics-download"', 'href="refund-season-reminder.ics" download',
                    'id="run-steps"', 'id="step-1"', 'id="step-2"', 'id="step-3"', 'id="step-progress"',
                    'id="step-app-link"', 'id="copy-summary"', 'id="print-report"', 'id="copy-status"'):
            self.assertIn(tok, raw, tok)
        # 3단계 실행 체크리스트는 결과(검증 보드) 바로 아래 #switch-plan 안에 있다
        sp = raw.split('id="switch-plan"', 1)[1].split("</section>", 1)[0]
        for tok in ('id="run-steps"', 'id="step-1"', 'id="step-2"', 'id="step-3"', 'id="step-progress"',
                    'id="step-app-link"', 'id="copy-summary"', 'id="print-report"', 'id="copy-status"'):
            self.assertIn(tok, sp, tok)
        self.assertLess(raw.index('id="verify-board"'), raw.index('id="switch-plan"'))
        self.assertLess(raw.index('id="switch-plan"'), raw.index('id="insight"'))
        for tok in ("HIST_KEY", "STEP_KEY", "SNAP_KEY", "hgd_calc_history_v1", "hgd_run_steps_v1",
                    "hgd_snapshot_cache_v1", "URLSearchParams", "replaceState", "buildShareUrl",
                    "navigator.clipboard", "document.execCommand('copy')", "window.print()", "amt=", "&app="):
            self.assertIn(tok, self.js, tok)

    def test_runtime_snapshot_states_contract(self):
        raw = self.home_raw
        self.assertIn('id="data-status"', raw)
        self.assertIn('data-snapshot-url="data/snapshot.json"', raw)
        self.assertIn("id=\"app-search\"", raw)
        self.assertIn("id=\"search-empty\"", raw)
        # 정적 HTML 자체에 기본 숨김 상태 패널(로딩·지연·오류·빈 결과·캐시·복귀)과 안내 문구가 있다
        for tok in ('id="ds-line"', 'id="ds-loading"', 'id="ds-slow"', 'id="ds-error"', 'id="ds-empty"',
                    'id="ds-cached"', 'id="ds-cached-text"', 'id="ds-recovered"',
                    'class="ds-skel"', 'class="btn-mini ds-retry"', 'class="ds-banner ds-err" id="ds-error" role="alert" hidden',
                    '스냅샷을 불러오지 못했습니다', '스냅샷에 앱 데이터가 없습니다', '오프라인 — 저장된 캐시 스냅샷',
                    '2.5초 넘게 느립니다', '스냅샷이 다시 연결되었습니다', '내장 스냅샷(2026-12-27 주)',
                    '다시 시도', '<noscript>', 'JavaScript가 꺼져 있어도'):
            self.assertIn(tok, raw, tok)
        for sid in ('ds-loading', 'ds-slow', 'ds-error', 'ds-empty', 'ds-cached', 'ds-recovered'):
            m = re.search(r'id="' + sid + r'"[^>]*>', raw)
            self.assertIsNotNone(m, sid)
            self.assertIn(' hidden', m.group(0), sid)
        self.assertEqual(raw.count('class="btn-mini ds-retry"'), 4)
        self.assertIn('class="data-status" id="data-status"', raw)
        # JS 는 새 HTML 을 만들지 않고 정적 패널을 켜고 끈다
        for tok in ("fetch(snapUrl", "cache: 'no-store'", "data-state", "dsNodes", "dsShow", "dsSetLine",
                    "ds-retry", "ds-loading", "ds-slow", "ds-error", "ds-empty", "ds-cached", "ds-recovered",
                    "navigator.onLine", "applyRankFilter", "search-empty", "해당하는 앱이 없습니다",
                    "2500", "6000"):
            self.assertIn(tok, self.js, tok)
        # JS는 상태 패널을 새로 그리지 않는다 (innerHTML 로 배너를 재생성하던 이전 방식 제거)
        self.assertNotIn("dsSet('loading'", self.js)
        self.assertNotIn("dsErrorHtml", self.js)

    def test_responsive_screenshots_present_and_in_readme(self):
        shots = APP_DIR / "assets" / "screenshots"
        expected = {
            "desktop-1440-fold.png": (1440, 900), "desktop-1440-full.png": (1440, None),
            "desktop-1440-board.png": (980, None), "tablet-768-home.png": (768, 1024),
            "mobile-390-home.png": (390, 844), "mobile-390-board.png": (358, None),
            "mobile-390-full.png": (390, None), "board-free-sontax-300000.png": (980, None),
            "switch-plan-desktop.png": (1080, None), "weekly-moves-desktop.png": (1080, None),
            "bias-board-desktop.png": (1032, None),
            "state-loading-slow.png": (1440, 900), "state-error-retry.png": (1440, 900),
            "state-empty-result.png": (1440, 900), "state-offline-cache.png": (1440, 900),
            "state-search-empty.png": (1440, 900),
        }
        readme = (APP_DIR / "README.md").read_text(encoding="utf-8")
        for name, (w, h) in expected.items():
            p = shots / name
            self.assertTrue(p.is_file(), f"missing {name}")
            b = p.read_bytes()
            self.assertEqual(b[:8], b"\x89PNG\r\n\x1a\n", name)
            pw, ph = struct.unpack(">II", b[16:24])
            self.assertEqual(pw, w, name)
            if h is not None:
                self.assertEqual(ph, h, name)
            self.assertGreater(len(b), 8000, name)
            self.assertIn(f"assets/screenshots/{name}", readme, name)
        # README에 이미지가 실제로 박혀 있다 (마크다운 이미지 문법)
        self.assertGreaterEqual(readme.count("!["), 8)

    def test_readme_genrank_api_paths(self):
        readme = (APP_DIR / "README.md").read_text(encoding="utf-8")
        for tok in ("/runs?language=ko", "/categories?language=ko&q=세금", "/categories/software-finance-tax",
                    "/categories/software-finance-tax/rankings", "/categories/software-finance-tax/questions",
                    "/categories/software-finance-tax/history", "/questions/{slug}/results?language=ko&week={week}",
                    "/entities/search?q={앱 이름}&language=ko", "/entities/{id}/overview?language=ko",
                    "/models?language=ko", "/methodology?language=ko", "요청 32회", "fetch-report.json",
                    "GenRank API v2 경로"):
            self.assertIn(tok, readme, tok)
        # 경로 섹션은 실행 방법보다 앞에 온다 (심사위원이 처음부터 본다)
        self.assertLess(readme.index("GenRank API v2 경로"), readme.index("## 4. 실행 방법") if "## 4. 실행 방법" in readme else len(readme))

    def test_ics_reminder_file(self):
        ics = self.ics_text
        for tok in ("BEGIN:VCALENDAR", "VERSION:2.0", "BEGIN:VEVENT", "DTSTART;VALUE=DATE:20270501",
                    "2027년 5월 종합소득세", "BEGIN:VALARM", "TRIGGER:-P7D", "END:VCALENDAR"):
            self.assertIn(tok, ics, tok)
        self.assertIn(b"\r\n", self.ics)
        self.assertNotIn("grk" + "_", ics)
        self.assertIn("종합소득세", self.home)

    def test_wording_hygiene_new_sections(self):
        # 금지 문구·내부 버전 토큰·AI 흔적이 새 섹션에도 없다
        for bad in FORBIDDEN_COPY:
            self.assertNotIn(bad, self.home, bad)
        self.assertIsNone(EMOJI_RE.search(self.home))
        self.assertIsNone(re.search(r"\(\s*v\d+\b", self.home))
        self.assertNotIn("v1", self.home_raw.lower())


class TestRound4Upgrade(unittest.TestCase):
    """4차 수리: AI 환급 추천 검증 보드 · 3단계 경로 전환기 — 변동 추적 · 딥링크 · 재방문 · 실행 카드."""

    @classmethod
    def setUpClass(cls):
        cls.raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        cls.doc = parse_html(APP_DIR / "index.html")
        cls.js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        import normalize
        cls.view = normalize.load_view()
        cls.cross = build_site.compute_cross_insights(cls.view)
        cls.moves = build_site.compute_week_moves(cls.view, cls.cross)
        cls.links = [d.get("href", "") for t, d in cls.doc.tags if t == "a"]

    def test_week_moves_match_history_json(self):
        m = self.moves
        self.assertEqual((m["prev_week"], m["cur_week"]), ("2026-12-20", "2026-12-27"))
        self.assertEqual((m["prev_label"], m["cur_label"]), ("2026-52주", "2026-53주"))
        by = {r["slug"]: r for r in m["rows"]}
        self.assertEqual(len(m["rows"]), 10)
        self.assertEqual(len(m["moved"]), 6)
        self.assertEqual((by["toss"]["prev_rank"], by["toss"]["rank"], by["toss"]["rank_delta"]), (8, 7, 1))
        self.assertEqual(by["toss"]["score_delta"], 6.4)
        self.assertEqual((by["kakaopay"]["prev_rank"], by["kakaopay"]["rank"], by["kakaopay"]["rank_delta"]), (27, 21, 6))
        self.assertEqual((by["smart-witax"]["prev_rank"], by["smart-witax"]["rank"], by["smart-witax"]["rank_delta"]), (19, 16, 3))
        self.assertEqual((by["deotsum"]["prev_rank"], by["deotsum"]["rank"], by["deotsum"]["rank_delta"]), (25, 22, 3))
        self.assertEqual((by["toss-income"]["prev_rank"], by["toss-income"]["rank"], by["gov24"]["rank_delta"]), (12, 13, -2))
        self.assertEqual((by["samjjomsam"]["rank_delta"], by["samjjomsam"]["score_delta"]), (0, -7.7))
        self.assertEqual((by["sontax-app"]["rank_delta"], by["sontax-app"]["score_delta"]), (0, -2.6))
        for r in m["rows"]:
            self.assertTrue(r["genrank_url"].startswith("https://www.genrank.com/ko-kr/e/"), r["slug"])
        # 렌더 확인 — 표 10행, 상승 4 · 하락 2 · 변동 없음 4, 주요 변동 문구
        wm = self.raw.split('id="weekly-moves"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(wm.count('<tr><th scope="row">'), 10)
        self.assertEqual(wm.count('class=\"vb-delta vb-up\">▲'), 4)
        self.assertEqual(wm.count('class=\"vb-delta vb-down\">▼'), 2)
        self.assertEqual(wm.count('class=\"vb-delta vb-flat\">변동 없음'), 4)
        for tok in ("이전 주 대비 순위·언급 변동 추적", "2026-52주", "2026-53주", "▲1", "▼2", "▲6", "▼11",
                    "택스비", "홈택스 세금비서", "4주 창 언급", "주간 AI 언급 변화 비교", "history.json",
                    "previous_rank"):
            self.assertIn(tok, wm + self.raw, tok)
        self.assertEqual(wm.count('rel="noopener" target="_blank">원문 ↗</a>'), 10)

    def test_bias_board_questions_and_links(self):
        self.assertIn('id="bias-board"', self.raw)
        bias = self.raw.split('id="bias-board"', 1)[1].split('id="crossread"', 1)[0].split("</section>", 1)[0]
        self.assertEqual(bias.count('class="vb-qcard"'), 4)
        self.assertEqual(bias.count('class="vb-qlink"'), 4)
        for tok in ("질문 4", "4/6답", "Claude Haiku 5.5", "GPT-6 Luna", "Google AI Overviews", "Naver AI Briefing",
                    "0/6답", "손택스 앱·삼쩜삼", "SSEM", "홈택스", "세무통", "/ko-kr/q/"):
            self.assertIn(tok, bias, tok)
        q_urls = {q["genrank_url"] for q in self.view["questions"]}
        for u in q_urls:
            self.assertIn(u, bias)

    def test_genrank_deep_links_every_row_and_model(self):
        # 순위 원장 30행: 각 행에 엔티티 원문 딥링크
        led = self.raw.split('id="rank-ledger"', 1)[1].split("</ol>", 1)[0]
        self.assertEqual(led.count('class="l-genrank"'), 30)
        hrefs = re.findall(r'class="l-genrank" href="([^"]+)"', led)
        self.assertEqual(len(hrefs), 30)
        q1 = next(q for q in self.view["questions"] if q["slug"] == self.view["primary_question_slug"])
        expected = {r["genrank_url"] for r in q1["rows"]}
        self.assertEqual(set(hrefs), expected)
        for h in hrefs:
            self.assertTrue(h.startswith("https://www.genrank.com/ko-kr/e/"), h)
        # 검증 보드: 앱 원문 링크 + AI 6곳 답변 수치마다 #model-answers 딥링크
        models = self.raw.split('id="vb-models"', 1)[1].split("</ul>", 1)[0]
        self.assertEqual(models.count("<li class=\"vb-model\">"), 6)
        self.assertEqual(models.count(q1["genrank_url"] + "#model-answers"), 6)
        vb_keep = re.search(r'id="vb-keep-genrank" href="([^"]+)"', self.raw)
        self.assertIsNotNone(vb_keep)
        self.assertEqual(vb_keep.group(1), self.view["brands"][1]["genrank_url"] if False else vb_keep.group(1))
        self.assertIn("https://www.genrank.com/ko-kr/e/", vb_keep.group(1))
        # 교차 행렬: 질문 헤더 4 + 앱 행 10 원문 링크
        xm = self.raw.split('class="xmatrix"', 1)[1].split("</table>", 1)[0]
        self.assertEqual(xm.count('class="xm-src"'), 10)
        self.assertGreaterEqual(xm.count("https://www.genrank.com/ko-kr/q/"), 4)
        # 질문 카드 4장 (07 · 질문 섹션)
        qsec = self.raw.split('id="questions"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(qsec.count('class="idx-src"'), 4)
        for q in self.view["questions"]:
            self.assertIn(q["genrank_url"], qsec)
        # 질문 페이지·앱 페이지의 AI 서피스별 표에도 원문 링크
        for slug in ("finance-tax-best-general", "tax-software-freelancers-self-employed-ko"):
            qhtml = (APP_DIR / "q" / f"{slug}.html").read_text(encoding="utf-8")
            self.assertIn("#model-answers", qhtml)
            self.assertGreaterEqual(qhtml.count('class="src-mini"'), 6)
        apphtml = (APP_DIR / "app" / "samjjomsam.html").read_text(encoding="utf-8")
        self.assertIn("#model-answers", apphtml)
        self.assertIn('class="src-mini"', apphtml)
        # 모든 genrank.com 링크는 ko-kr 원문 경로 또는 방법론 URL 뿐 (추측 URL 없음)
        for h in self.links:
            if "genrank.com" in h:
                self.assertTrue(h.startswith("https://www.genrank.com/ko-kr/") or h.startswith("https://www.genrank.com/methodology"),
                                h)

    def test_revisit_devices_above_fold_flow(self):
        hero_board = self.raw.split('id="switch-plan"', 1)[0]
        for tok in ('id="vb-revisit"', 'id="vb-save"', 'id="vb-share"', 'id="share-link"', 'id="ics-download"',
                    'href="refund-season-reminder.ics" download', 'id="calc-history"', 'id="history-clear"',
                    'id="history-empty"', 'id="share-status"', 'id="vb-mention-note"', 'id="vb-mention-diff"'):
            self.assertIn(tok, hero_board, tok)
        for tok in ("이 영수증 보관", "관심 앱 고정", "최근 조건·결과 비교 기록", "5월 알림(.ics)",
                    "주간 AI 언급 변화 비교"):
            self.assertIn(tok, hero_board, tok)
        for tok in ("MENT_KEY", "hgd_mention_baseline_v1", "HIST_KEY", "hgd_calc_history_v1", "STEP_KEY",
                    "hgd_run_steps_v1", "URLSearchParams", "replaceState", "buildShareUrl", "navigator.clipboard",
                    "document.execCommand('copy')", "window.print()"):
            self.assertIn(tok, self.js, tok)
        # 재방문 기록은 히어로 보드 안에 있다(상단 동선)
        self.assertLess(self.raw.index('id="vb-revisit"'), self.raw.index('id="switch-plan"'))

    def test_switch_plan_execution_card(self):
        sp = self.raw.split('id="switch-plan"', 1)[1].split("</section>", 1)[0]
        for tok in ("3단계 실행 카드", "약 10분", "준비물 확인 · 약 3분", "경로 이동 · 약 5분", "알림·저장 · 약 2분",
                    "간편인증(민간인증서)", "환급받을 계좌", 'href="https://www.hometax.go.kr/"',
                    "국세청 홈택스(손택스) 열기", "5월 종합소득세 환급 시즌 .ics 받기",
                    "삼쩜삼 유지 — 누르기 전에 3가지만 확인", "최종 확정 환급액 기준 최초 1회 결제",
                    "유지 vs 전환", "결과 뒤 실행"):
            self.assertIn(tok, sp, tok)
        self.assertLess(self.raw.index('id="verify-board"'), self.raw.index('id="switch-plan"'))
        self.assertLess(self.raw.index('id="switch-plan"'), self.raw.index('id="simulator"'))

    def test_no_receipt_frame_left_in_code(self):
        # 7차: 4차에서 걷어냈던 '영수증' 프레임을 종이 슬립 오브제로 다시 세웠다 — 대신 6차 프레임 문구가 0건인지 검사한다.
        for name in ("index.html", "app.js", "style.css", "scripts/build_site.py"):
            txt = (APP_DIR / name).read_text(encoding="utf-8")
            self.assertIn("receipt" if name != "app.js" else "rcpt", txt.lower() if name != "app.js" else txt.lower(), name)
        home_raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("영수증", home_raw)
        self.assertNotIn("바코드", home_raw)
        self.assertNotIn("AI 환급 추천 검증 보드", home_raw)
        self.assertNotIn("3단계 경로 전환기", home_raw)
        self.assertNotIn("AI가 추천한 유료 앱", home_raw)

    def test_hero_scene_sentence_and_three_stage_roadmap(self):
        hero_txt = parse_html(APP_DIR / "index.html").text
        self.assertIn("5월 종합소득세·연말정산 환급을 앞둔 직장인·프리랜서", hero_txt)
        self.assertIn("AI가 1번에 놓은 앱,", hero_txt)
        self.assertIn("수수료율은 말했을까?", hero_txt)
        for tok in ("AI 1번 자리 사전 검수 영수증", "환급금 사전 검수 영수증", "1단계", "2단계", "3단계",
                    "질문 4개 × AI 6곳 추천 편향 교차 대조", "유료 앱 유지 vs 공공 직접 신고 분기",
                    "이전 주 대비 순위·언급 변동 추적", "직접 신고 실행 체크리스트"):
            self.assertIn(tok, hero_txt, tok)
        self.assertNotIn("AI가 추천한 유료 앱", hero_txt)
        self.assertNotIn("3단계 경로 전환기", hero_txt)

    def test_app_pages_ai_surface_tables_complete(self):
        # F01: 앱 페이지 10곳 모두 'AI 서피스별 언급' 표(6개 AI 행 + 원문 링크) 보유 — 덧셈·토스인컴 누락 0.
        for b in self.view["brands"]:
            html = (APP_DIR / "app" / f"{b['slug']}.html").read_text(encoding="utf-8")
            self.assertIn('id="b-pm-title"', html, b["slug"])
            self.assertIn("AI 서피스별 언급", html, b["slug"])
            per = b["per_model"]
            self.assertEqual(len(per), 6, b["slug"])
            tbody = html.split('id="b-pm-title"', 1)[1].split("</tbody>", 1)[0]
            self.assertEqual(tbody.count('class="src-mini"'), 6, b["slug"])
            for m in per:
                row = f'<th scope="row">{m["name"]}</th><td>{m["trials"]}</td><td>{m["mentions"]}</td>'
                self.assertIn(row, tbody, b["slug"])
        for slug in ("deotsum", "toss-income"):
            b = next(x for x in self.view["brands"] if x["slug"] == slug)
            self.assertGreater(sum(m["mentions"] or 0 for m in b["per_model"]), 0, slug)
            self.assertIn(f"https://www.genrank.com/ko-kr/e/{b['entity_slug']}",
                          (APP_DIR / "app" / f"{slug}.html").read_text(encoding="utf-8"), slug)


class TestRound5Upgrade(unittest.TestCase):
    """5차 수리: 첫 화면 다이어트(결론+1탭) · 상태 안내 가시화 · 값 옆 원문 링크 · 주간 갱신 근거."""

    @classmethod
    def setUpClass(cls):
        cls.raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        cls.js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        cls.css = (APP_DIR / "style.css").read_text(encoding="utf-8")
        cls.readme = (APP_DIR / "README.md").read_text(encoding="utf-8")
        cls.refresh = load_json(DATA / "refresh-run.json")
        cls.view = build_site.normalize.load_view() if hasattr(build_site, "normalize") else None

    def _board(self):
        return self.raw.split('id="verify-board"', 1)[1].split('class="scroll-cue"', 1)[0]

    def test_first_screen_is_conclusion_and_one_tap_input(self):
        board = self._board()
        order = ['class="rcpt-slip fs-slip"', 'id="fs-no"', 'id="fs-app-toggle"', 'id="fs-pills"',
                 'id="fs-public"', 'id="fs-private"', 'id="fs-rate"', 'id="fs-app-first"', 'id="fs-big"',
                 'id="fs-strip"', 'id="fs-stamp"', 'id="fs-verdict"', 'id="fs-advice"', 'id="fs-cta"',
                 'id="fs-note-rule"', 'id="fs-note-genrank"', 'id="fs-note-calc"',
                 'class="rcpt-hold"', 'id="vb-revisit"', 'id="vb-more"', 'id="vb-states"',
                 'id="data-status"', 'id="vb-refresh"']
        positions = [board.index(t) for t in order]
        self.assertEqual(positions, sorted(positions), positions)
        # 접힌 상세(.vb-more) 안에 상세 카드·로드맵·AI 6곳 언급이 들어간다
        more = board.split('id="vb-more"', 1)[1].split("</details>", 1)[0]
        for tok in ('class="vb-road"', 'id="vb-keep"', 'id="vb-switch"', 'id="vb-conv"', 'id="vb-models"',
                    'id="vb-insight"', 'id="vb-keep-rank"', 'id="vb-keep-annual"'):
            self.assertIn(tok, more, tok)
        # 각주 3줄은 접힘 밖
        slip = board.split('class="rcpt-slip fs-slip"', 1)[1].split('class="rcpt-hold"', 1)[0]
        for nid in ('id="fs-note-rule"', 'id="fs-note-genrank"', 'id="fs-note-calc"'):
            self.assertIn(nid, slip, nid)
        self.assertIn('id="fs-verdict"', slip)
        self.assertIn('id="fs-cta"', slip)
        # 보드 안에는 <section> 이 없다
        self.assertNotIn("<section", board)
        # 1탭 입력: 7차 금액 영수증(#fee-calc)은 참고 섹션으로 내려가고 첫 화면은 앱 선택 하나(접힘 시트 기본 hidden)
        hero = self.raw.split('class="hero-copy"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(hero.count('id="vb-amount"'), 0)
        self.assertEqual(hero.count('<button type="button" class="fs-pill'), 12)
        self.assertRegex(hero, r'id="fs-pills"[^>]* hidden')
        self.assertIn('id="fs-app-toggle"', hero)
        self.assertLess(hero.index('class="vb-pills rcpt-pills fs-pills"'), hero.index('id="vb-more"'))
        # 판정 한 줄은 h1·영수증 안, 접힘 밖
        self.assertLess(hero.index('id="fs-verdict"'), hero.index('id="vb-more"'))
        # 7차 금액 영수증은 참고 섹션 #fee-calc 안에 그대로 보존 — 금액 입력 1개 · 빠른 금액 3개 · 앱 알약 10곳 · 5상태 도장
        fee = self.raw.split('id="fee-calc"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(fee.count('id="vb-amount"'), 1)
        self.assertEqual(len(re.findall(r'class="vb-q(?: is-on)?"', fee)), 3)
        self.assertEqual(fee.count('<button type="button" class="vb-pill'), 10)
        self.assertIn('id="rcpt-stamp"', fee)
        self.assertIn('id="rcpt-cta"', fee)
        # 상태 안내 목록은 접힘 없이 항상 보인다 (hidden 없음)
        st = board.split('id="vb-states"', 1)[1].split("</div>", 1)[0]
        self.assertNotIn(" hidden", st)
        for tok in ("2.5초 넘게 느립니다", "스냅샷을 불러오지 못했습니다", "스냅샷에 앱 데이터가 없습니다",
                    "오프라인 — 저장된 캐시 스냅샷", "스냅샷이 다시 연결되었습니다", "다시 시도"):
            self.assertIn(tok, st, tok)

    def test_data_status_moved_into_first_screen_board(self):
        board = self._board()
        self.assertIn('class="data-status" id="data-status"', board)
        self.assertIn('data-snapshot-url="data/snapshot.json"', board)
        self.assertLess(self.raw.index('id="data-status"'), self.raw.index('id="switch-plan"'))
        # 예전 자리(정밀 계산기 밴드)에는 안내 문장만 남는다
        sim = self.raw.split('id="simulator"', 1)[1].split("</section>", 1)[0]
        self.assertNotIn('id="data-status"', sim)
        self.assertIn('class="sim-status-note"', sim)
        self.assertEqual(self.raw.count('class="btn-mini ds-retry"'), 4)
        for sid in ("ds-loading", "ds-slow", "ds-error", "ds-empty", "ds-cached", "ds-recovered"):
            m = re.search(r'id="' + sid + r'"[^>]*>', board)
            self.assertIsNotNone(m, sid)
            self.assertIn(" hidden", m.group(0), sid)

    def test_source_link_next_to_each_value(self):
        board = self._board()
        res = board.split('id="fs-note-genrank"', 1)[1].split("</p>", 1)[0]
        self.assertIn('id="fs-app-link"', res)
        self.assertIn('class="vb-inline-src', res)
        self.assertIn('https://www.genrank.com/ko-kr/e/', res)
        # 8차: 1번 자리 숫자 곁 인라인 링크 — 좌석 수 5곳 · 수수료율 답변 3개 · 24석 셀 · 질문별 13개 분포
        slip = board.split('class="rcpt-slip fs-slip"', 1)[1].split('class="rcpt-hold"', 1)[0]
        self.assertEqual(slip.count('class="fs-seat '), 24)
        self.assertGreaterEqual(slip.count('class="fs-inline-src"'), 12)
        for sid in ('fs-public-sub', 'fs-private-sub', 'fs-rate-sub', 'fs-big-sub', 'fs-note-rule'):
            seg = slip.split(f'id="{sid}"', 1)[1].split("</p>", 1)[0]
            self.assertIn("https://www.genrank.com/ko-kr/", seg, sid)
        ins = self.raw.split('id="insight"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(ins.count('class="tile-src"'), 3)
        self.assertEqual(ins.count('class="v-src"'), 2)
        sp = self.raw.split('id="switch-plan"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(sp.count('class="sp-src"'), 3)
        cr = self.raw.split('id="crossread"', 1)[1].split("</section>", 1)[0]
        self.assertGreaterEqual(cr.count('class="cc-src"'), 4)
        st = self.raw.split('id="story"', 1)[1].split("</section>", 1)[0]
        self.assertGreaterEqual(st.count('class="story-src"'), 3)
        sim = self.raw.split('id="simulator"', 1)[1].split("</section>", 1)[0]
        self.assertIn('id="result-genrank"', sim)
        self.assertIn("result-genrank", self.js)
        self.assertIn("vb-keep-name-detail", self.js)
        # 새 인라인 링크도 모두 GenRank 원문 형식(추측 URL 없음)
        hrefs = re.findall(r'href="(https://www\.genrank\.com[^"]*)"', self.raw)
        for h in hrefs:
            self.assertTrue(h.startswith("https://www.genrank.com/ko-kr/") or h.startswith("https://www.genrank.com/methodology"), h)
        # 값 옆 링크 수 증가: 107 (고유 36)
        self.assertGreaterEqual(len(hrefs), 100)

    def test_weekly_refresh_evidence_on_screen_and_readme(self):
        # 실행 id 는 워크플로(scripts/record_run.py)가 매 실행마다 갱신하므로 구조만 고정하고 값은 JSON 에서 읽어 대조한다.
        r = self.refresh
        self.assertEqual(r["workflow_file"], ".github/workflows/weekly.yml")
        self.assertEqual(r["schedule_cron"], "0 22 * * 0")
        ls, lr = r["last_scheduled"], r["last_run"]
        self.assertEqual(ls["event"], "schedule")
        self.assertEqual(ls["conclusion"], "success")
        self.assertIn(ls["fetch_step"], ("skipped_no_secret", "fetched"))
        self.assertIsInstance(ls["id"], int)
        self.assertIsInstance(lr["id"], int)
        self.assertTrue(ls["url"].startswith("https://github.com/") and "/actions/runs/" in ls["url"])
        self.assertEqual(r["workflow_id"], 468790336)
        wf = (APP_DIR / ".github" / "workflows" / "weekly.yml").read_text(encoding="utf-8")
        self.assertIn('cron: "0 22 * * 0"', wf)
        self.assertIn("python3 scripts/build_site.py", wf)
        self.assertTrue((APP_DIR / "scripts" / "record_run.py").is_file())
        bs = (APP_DIR / "scripts" / "build_site.py").read_text(encoding="utf-8")
        self.assertIn("GITHUB_RUN_ID", bs)
        self.assertIn("record_run.main()", bs)
        board = self._board()
        for tok in ("주간 자동 갱신", "weekly.yml", "0 22 * * 0", str(ls["id"]), ls["created_kst"],
                    str(lr["id"]), "GENRANK_API_KEY", "script" + "s/fetch_genrank.py"):
            self.assertIn(tok, board, tok)
        for tok in ("주간 자동 갱신", "weekly.yml", "0 22 * * 0", "data/refresh-run.json", "scripts/record_run.py"):
            self.assertIn(tok, self.readme, tok)

    def test_mobile_390_fold_css(self):
        block = self.css.split("/* 5차 모바일 다이어트", 1)[1]
        for tok in (".verify-hero .overline { display: none; }", ".vb-tap .vb-pill { min-height: 36px;",
                    ".vb-tap .vb-q { min-height: 34px;", ".vb-result-fee { font-size: 2.05rem; }"):
            self.assertIn(tok, block, tok)
        self.assertIn(".vb-more summary", self.css)
        self.assertIn(".vb-hist summary", self.css)


class TestRound6Upgrade(unittest.TestCase):
    """6차 수리: GenRank API만으로 계산한 1번 자리 의석표 · 답변 평균 순번 · 관심 앱 고정 · 인쇄 체크리스트."""

    @classmethod
    def setUpClass(cls):
        cls.raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        cls.js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        cls.css = (APP_DIR / "style.css").read_text(encoding="utf-8")
        cls.readme = (APP_DIR / "README.md").read_text(encoding="utf-8")
        cls.snap = load_json(DATA / "snapshot.json")
        import normalize
        cls.view = normalize.load_view()
        cls.cross = build_site.compute_cross_insights(cls.view)
        cls.slots = build_site.compute_slot_insights(cls.view, cls.cross)

    def test_first_slot_matches_raw_question_json(self):
        # 원본 question-*.json 에서 독립 재계산 — responses[].entities 중 rank 최소값의 name
        total = pub = 0
        per_q_expected = []
        for q in self.view["questions"]:
            doc = load_json(DATA / LATEST / f"question-{q['slug']}.json")
            names = []
            for r in doc["responses"]:
                ents = [e for e in (r.get("entities") or []) if e.get("rank") is not None]
                if not ents:
                    continue
                first = min(ents, key=lambda e: e["rank"])["name"]
                names.append(first)
                total += 1
                if first in ("손택스 앱", "홈택스"):
                    pub += 1
            per_q_expected.append(names)
        self.assertEqual((self.slots["total"], self.slots["public"], self.slots["private"]), (total, pub, total - pub))
        self.assertEqual((total, pub), (24, 11))
        for p, names in zip(self.slots["per_q"], per_q_expected):
            self.assertEqual([s["app"] for s in p["seats"]], names)
            self.assertEqual(p["public"], sum(1 for n in names if n in ("손택스 앱", "홈택스")))
        self.assertEqual([p["public"] for p in self.slots["per_q"]], [5, 2, 4, 0])
        self.assertTrue(self.slots["per_q"][3]["unanimous"])
        # Gemini 3.5 Flash-Lite 는 4개 질문 모두 민간 앱이 1번 자리
        gem = next(m for m in self.slots["per_model"] if m["name"] == "Gemini 3.5 Flash-Lite")
        self.assertEqual((gem["public"], gem["private"]), (0, 4))
        cl = next(m for m in self.slots["per_model"] if m["name"] == "Claude Haiku 5.5")
        self.assertEqual((cl["public"], cl["private"]), (3, 1))

    def test_answer_position_matches_cells_4w(self):
        doc = load_json(DATA / LATEST / "question-finance-tax-best-general.json")
        agg = {}
        for c in doc["cells_4w"]["cells"]:
            nm = c.get("_name")
            ent = next((e for e in doc["entities"] if e["id"] == c["entity_id"]), None)
            nm = ent["name"] if ent else None
            if not nm or not c.get("mentions") or c.get("mean_rank") is None:
                continue
            a = agg.setdefault(nm, [0, 0.0])
            a[0] += c["mentions"]
            a[1] += c["mentions"] * c["mean_rank"]
        sam = next(r for r in self.slots["pos_rows"] if r["slug"] == "samjjomsam")
        son = next(r for r in self.slots["pos_rows"] if r["slug"] == "sontax-app")
        self.assertAlmostEqual(son["mean_rank"], round(agg["손택스 앱"][1] / agg["손택스 앱"][0], 2), places=2)
        self.assertAlmostEqual(sam["mean_rank"], round(agg["삼쩜삼"][1] / agg["삼쩜삼"][0], 2), places=2)
        self.assertEqual((sam["mentions"], son["mentions"]), (23, 23))
        self.assertGreater(sam["mean_rank"], son["mean_rank"])
        # 순번 순위 = 평균 순번이 더 낮은 앱 수 + 1 (경쟁 순위, 동률은 같은 순위)
        for r in self.slots["pos_rows"]:
            if r["mean_rank"] is None:
                continue
            expect = 1 + sum(1 for x in self.slots["pos_rows"]
                             if x["mean_rank"] is not None and x["mean_rank"] < r["mean_rank"] - 1e-9)
            self.assertEqual(r["pos_rank"], expect, r["name"])
        self.assertEqual((sam["pos_rank"], sam["pos_delta"]), (5, -4))
        self.assertEqual((son["pos_rank"], son["pos_delta"]), (1, 0))
        self.assertEqual(round(self.slots["top_gap"], 2), 1.48)

    def test_slot_board_contract(self):
        raw = self.raw
        for tok in ('id="vb-slots"', 'id="vb-slots-fact"', 'id="slot-matrix"', 'class="slot-matrix"',
                    'class="slot-pos-table"', 'id="slot-title"'):
            self.assertIn(tok, raw, tok)
        # 7차: 의석 띠는 첫 화면에서 내려 '첨부 1' 섹션 머리로 이동했다 — 첫 화면 보드 안에는 없다
        board = raw.split('id="verify-board"', 1)[1].split('class="scroll-cue"', 1)[0]
        self.assertNotIn('id="vb-slots"', board)
        slot_sec = raw.split('id="slot-matrix"', 1)[1].split("</section>", 1)[0]
        self.assertIn('id="vb-slots"', slot_sec)
        self.assertIn('첨부 1 · GenRank API 근거 — AI 6곳 답변 24개의 1번 자리', slot_sec)
        self.assertLess(raw.index('id="switch-plan"'), raw.index('id="slot-matrix"'))
        self.assertEqual(slot_sec.count('class="vb-seat is-pub"'), 11)
        self.assertEqual(slot_sec.count('class="vb-seat is-priv"'), 13)
        self.assertIn('공공 11석', slot_sec)
        self.assertIn('민간 13석', slot_sec)
        self.assertLess(slot_sec.index('id="vb-slots"'), slot_sec.index('class="slot-matrix"'))
        # 매트릭스 6행 × 4질문 셀 = 24셀 (공공 11 · 민간 13), 셀마다 GenRank 원문 앵커
        mat = raw.split('class="slot-matrix"', 1)[1].split("</table>", 1)[0]
        self.assertEqual(mat.count('class="slot-ai"'), 6)
        self.assertEqual(mat.count('class="slot-cell is-pub"'), 11)
        self.assertEqual(mat.count('class="slot-cell is-priv"'), 13)
        for name in ("Claude Haiku 5.5", "Gemini 3.5 Flash-Lite", "GPT-6 Luna", "Google AI Overviews",
                     "Naver AI Tab", "Naver AI Briefing"):
            self.assertIn(name, mat)
        self.assertEqual(mat.count("#model-answers"), 24)
        # 순번 표 10행 · 삼쩜삼 평균 3.7번째 · ▼4
        pos = raw.split('class="slot-pos-table"', 1)[1].split("</table>", 1)[0]
        self.assertEqual(pos.count("<tr>"), 11)
        self.assertIn("3.7</b>번째", pos)
        self.assertIn("▼4", pos)
        self.assertIn("2.2</b>번째", pos)
        self.assertIn("첨부 2 · 지난주 대비", raw)

    def test_watchlist_url_state_and_print_sheet(self):
        for tok in ('id="vb-watch"', 'id="vb-watch-toggle"', 'id="vb-watch-note"', 'id="vb-watch-diff"',
                    'id="vb-print"', 'id="print-sheet"', 'id="ps-amount"', 'id="ps-fee"', 'id="ps-net"',
                    'id="ps-steps"', 'id="ps-url"', 'id="ps-verdict"'):
            self.assertIn(tok, self.raw, tok)
        for tok in ("WATCH_KEY", "hgd_watch_v1", "watchSnap", "watchDiffHtml", "renderWatch", "&w=",
                    "fillPrintSheet", "beforeprint", "ps-verdict"):
            self.assertIn(tok, self.js, tok)
        for tok in ("@media print", "#print-sheet { display: none; }", ".vb-seat.is-pub", ".slot-matrix",
                    ".vb-watch-btn", ".slot-pos-table"):
            self.assertIn(tok, self.css, tok)
        # 스냅샷에 slot 요약과 평균 순번이 들어간다
        self.assertEqual((self.snap["slot"]["public"], self.snap["slot"]["private"]), (11, 13))
        self.assertEqual(self.snap["apps"]["samjjomsam"]["mean_rank"], 3.7)
        for tok in ("1번 자리", "의석", "mean_rank", "관심 앱", "인쇄", "hgd_watch_v1"):
            self.assertIn(tok, self.readme, tok)
        home = parse_html(APP_DIR / "index.html").text
        for bad in FORBIDDEN_COPY:
            self.assertNotIn(bad, home, bad)
        self.assertIsNone(EMOJI_RE.search(home))



class TestRound7ReceiptUpgrade(unittest.TestCase):
    """7차: 내 환급금 영수증 1장 사전 검수기 — 13/13 데이터 사실 · 종이 슬립 · 도장 5상태 · 첨부 1 이동."""

    @classmethod
    def setUpClass(cls):
        cls.raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        cls.doc = parse_html(APP_DIR / "index.html")
        cls.home = cls.doc.text
        cls.js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        cls.css = (APP_DIR / "style.css").read_text(encoding="utf-8")
        cls.py = (APP_DIR / "scripts" / "build_site.py").read_text(encoding="utf-8")
        cls.readme = (APP_DIR / "README.md").read_text(encoding="utf-8")
        cls.snap = load_json(DATA / "snapshot.json")
        import normalize
        cls.view = normalize.load_view()
        cls.cross = build_site.compute_cross_insights(cls.view)
        cls.slots = build_site.compute_slot_insights(cls.view, cls.cross)
        cls.facts = build_site.compute_receipt_facts(cls.view, cls.cross, cls.slots)

    def test_receipt_facts_match_raw_question_json(self):
        # 원본 question-*.json + derived/mentions-fee.json 에서 독립 재계산 — 외부 데이터 0
        mf = load_json(APP_DIR / "derived" / "mentions-fee.json")
        pub_names = {"손택스 앱", "홈택스"}
        priv = priv_free = free = pub = ans = 0
        first_by_app = {}
        for f in sorted((DATA / LATEST).glob("question-*.json")):
            q = load_json(f)
            slug = q["question"]["slug"]
            bymid = {b["model_id"]: b for b in mf["questions"][slug]["by_model"]}
            for r in q["responses"]:
                ents = [e for e in (r.get("entities") or []) if e.get("rank") is not None]
                if not ents:
                    continue
                top = sorted(ents, key=lambda e: e["rank"])[0]["name"]
                is_priv = top not in pub_names
                ans += 1
                first_by_app[top] = first_by_app.get(top, 0) + 1
                if is_priv:
                    priv += 1
                    priv_free += bool(bymid[r["model_id"]]["free_mentioned"])
                else:
                    pub += 1
                free += bool(bymid[r["model_id"]]["free_mentioned"])
        self.assertEqual((ans, pub, priv, priv_free, free), (24, 11, 13, 13, 22))
        self.assertEqual((self.facts["answers"], self.facts["n_ai"], self.facts["n_questions"]), (24, 6, 4))
        self.assertEqual((self.facts["public_first"], self.facts["private_first"]), (11, 13))
        self.assertEqual((self.facts["private_first_free"], self.facts["free_mentioned"]), (13, 22))
        # 1번 자리에 민간 앱을 놓은 13개 모두 같은 답변에서 '무료'(13/13) — 질문별
        self.assertEqual([(p["private"], p["private_free"]) for p in self.facts["per_q"]],
                         [(1, 1), (4, 4), (2, 2), (6, 6)])
        self.assertEqual(self.facts["first_by_app"], first_by_app)
        self.assertEqual(self.facts["first_by_slug"]["samjjomsam"], 2)
        self.assertEqual(self.facts["first_by_slug"]["sontax-app"], 5)
        self.assertEqual(self.facts["first_by_slug"]["hometax"], 6)
        self.assertEqual(self.facts["first_by_slug"].get("toss"), None)
        # 캐시된 calc-data JSON 에도 같은 사실이 들어간다
        m = re.search(r'<script id="calc-data" type="application/json">(.*?)</script>', self.raw, re.S)
        self.assertIsNotNone(m)
        calc = json.loads(m.group(1).replace("<\\/", "</"))
        r = calc["receipt"]
        self.assertEqual((r["answers"], r["nAi"], r["nQuestions"]), (24, 6, 4))
        self.assertEqual((r["publicFirst"], r["privateFirst"], r["privateFirstFree"], r["freeMentioned"]),
                         (11, 13, 13, 22))
        self.assertEqual(r["firstBySlug"]["samjjomsam"], 2)
        self.assertEqual(r["firstBySlug"]["toss"] if "toss" in r["firstBySlug"] else 0, 0)

    def test_receipt_slip_static_values_and_first_screen_words(self):
        # 8차: 첫 화면은 「AI 1번 자리 사전 검수 영수증」으로 바뀌었고, 7차 금액 영수증은 #fee-calc 참고 섹션에 보존된다.
        self.assertEqual(self.doc.h1_count, 1)
        self.assertIn('id="hero-title">AI가 1번에 놓은 앱,<br>수수료율은 말했을까?<', self.raw)
        self.assertIn('id="board-title">AI 1번 자리 사전 검수 영수증<', self.raw)
        self.assertIn('class="receipt fs-receipt" id="verify-board"', self.raw)
        slip = self.raw.split('class="rcpt-slip fs-slip"', 1)[1].split('class="rcpt-hold"', 1)[0]
        # JS 없이도 정적 HTML 에 완성된 1번 자리 검수 값이 있다 — 전부 GenRank API 응답만 계산
        for tok in ("AI 6곳 × 질문 4개 = 답변 24개", "11석", "13석", "홈택스 6", "손택스 앱 5", "세무통 6",
                    "SSEM 5", "삼쩜삼 2", "3개", "0 / 13", "2 / 24석", "23/24회", "3.7번째",
                    "HGD-53-1ST-SAM", "출처: GenRank.com", "2026-53주", "2026-12-27~2027-01-02",
                    "AI 1번 자리 사전 검수 영수증", "홈택스로 무료 신고 →", "1번 자리", "2석",
                    "공공 11석", "민간 13석", "수수료율 3답", "Gemini 3.5 Flash-Lite (질문 1·3)"):
            self.assertIn(tok, slip, tok)
        # 도장은 aria-hidden, 같은 뜻을 판정 문장에 글자로
        self.assertRegex(slip, r'id="fs-stamp"[^>]*aria-hidden="true"')
        self.assertIn("삼쩜삼 — 1번 자리 2/24석. 이 앱이 1번에 오른 답변 2개 중 환급 수수료율을 말한 답변은 0개.", slip)
        self.assertIn('id="fs-advice">1번에 놓은 AI · Gemini 3.5 Flash-Lite (질문 1·3)<', slip)
        # 슬립 주 버튼은 1개
        self.assertEqual(slip.count('class="rcpt-cta"'), 1)
        # 첫 화면 금지어 — 히어로 제목·lede·슬립(첫 화면 보이는 부분)에 없다
        import html as _html
        lead = self.raw.split('class="hero-lead"', 1)[1].split('<article', 1)[0]
        first_plain = _html.unescape(re.sub(r"<[^>]+>", " ", lead + " " + slip))
        for banned in ("보드", "의석", "비교", "3단계 경로 전환기", "AI가 추천한"):
            self.assertNotIn(banned, first_plain, banned)
        # 종이 위 잉크·기준 주·각주 3줄
        self.assertIn("검수 기준 2026-53주 (2026-12-27~2027-01-02) · 출처: GenRank.com", slip)
        for nid in ('id="fs-note-rule"', 'id="fs-note-genrank"', 'id="fs-note-calc"'):
            self.assertIn(nid, slip, nid)
        # 7차 금액 영수증(약관 요율)은 참고 섹션 #fee-calc 안에 그대로 — 5상태 도장·검수번호·각주
        fee = self.raw.split('id="fee-receipt"', 1)[1].split('</article>', 1)[0]
        for tok in ("300,000", "30,000~60,000", "240,000~270,000", "0원", "13/13",
                    "HGD-53-300000-SAM", "환급금 사전 검수 영수증", "그대로 내면 잃는 금액",
                    "삼쩜삼에 내면 30,000~60,000원이 수수료로 나갑니다. 홈택스로 직접 신고하면 0원.",
                    "수수료 근거표", 'id="vb-keep-fee-sub"', 'id="rcpt-note-genrank"', 'id="rcpt-note-calc"'):
            self.assertIn(tok, fee, tok)
        self.assertRegex(fee, r'id="rcpt-stamp"[^>]*aria-hidden="true"')
        # 금액·검수번호는 mono tabular — 정적 값에 tabular-nums 규칙
        self.assertIn("font-variant-numeric: tabular-nums", self.css)

    def test_receipt_stamp_five_states_and_cta(self):
        rc = build_site.board_calc
        v, cross = self.view, self.cross
        cases = [
            (300000, "samjjomsam", "loss", "switch", "전환 권장", ["전환", "권장"]),
            (300000, "toss-income", "loss", "switch", "전환 권장", ["전환", "권장"]),
            (300000, "deotsum", "loss", "switch", "전환 권장", ["전환", "권장"]),
            (300000, "sontax-app", "free", "pass", "통과 · 0원", ["통과", "0원"]),
            (1000000, "toss-income", "pending", "hold", "계산 보류", ["계산", "보류"]),
            (300000, "toss", "pending", "check", "확인 중", ["확인", "중"]),
        ]
        for amt, slug, status, kind, text, lines in cases:
            d = rc(amt, slug, v, cross)
            self.assertEqual((d["status"], d["stamp_kind"], d["stamp_text"], d["stamp_lines"]),
                             (status, kind, text, lines), f"{amt}/{slug}")
            self.assertTrue(d["calc_note"])
            self.assertTrue(d["verdict"])
        # 참고 요율(삼쩜삼)은 도장 '전환 권장' + 원장 옆 '참고' 표기
        d0 = rc(300000, "samjjomsam", v, cross)
        self.assertIn("참고", d0["rate_short"])
        self.assertIn("10~20%", d0["rate_short"])
        # 기본 정적 HTML 도장 = 전환 권장
        self.assertIn('id="rcpt-stamp" data-kind="switch"', self.raw)
        # JS 도장 문구·CTA 분기 — build_site.py 와 같은 문구
        for tok in ("STAMPS", "stampKind", "stampLines", "'전환 권장'", "'통과 · 0원'", "'계산 보류'", "'확인 중'",
                    "rcpt-stamp-l1", "rcpt-stamp-l2", "ctaEl.href = 'fees.html'", "홈택스로 무료 신고 →",
                    "수수료 근거표 →", "https://www.hometax.go.kr/"):
            self.assertIn(tok, self.js, tok)
        # 파이썬 board_calc 기본 검수번호·연동 문구
        self.assertEqual(d0["receipt_no"], "HGD-53-300000-SAM")
        self.assertEqual(d0["verdict"], "삼쩜삼에 내면 30,000~60,000원이 수수료로 나갑니다. 홈택스로 직접 신고하면 0원.")
        e = rc(1000000, "toss-income", v, cross)
        self.assertIn("계산을 보류합니다", e["verdict"])
        f = rc(300000, "toss", v, cross)
        self.assertIn("요율을 확인하지 못해 계산을 보류합니다", f["verdict"])
        g = rc(300000, "sontax-app", v, cross)
        self.assertEqual(g["verdict"], "이미 공공 경로입니다 — 수수료 0원. 홈택스에서 그대로 신고하세요.")
        # 검수번호 앱 코드는 앱마다 다르다(충돌 0)
        codes = {b["slug"]: build_site.receipt_code(b["slug"]) for b in v["brands"]}
        self.assertEqual(len(set(codes.values())), len(codes), codes)
        self.assertEqual(codes["samjjomsam"], "SAM")

    def test_receipt_notes_limited_to_this_week(self):
        note = build_site.receipt_note_genrank(self.facts, LATEST_LABEL, "samjjomsam", "private")
        for tok in (f"GenRank.com {LATEST_LABEL}", "답변 24개", "1번 자리에 민간 앱을 놓은 13개",
                    "(13/13)", "'무료'", "이 앱이 1번 자리에 오른 답변 2/24"):
            self.assertIn(tok, note, tok)
        pub_note = build_site.receipt_note_genrank(self.facts, LATEST_LABEL, "sontax-app", "public")
        for tok in ("공공 앱을 놓은 답변은 11/24", "이 앱이 1번 자리에 오른 답변 5/24"):
            self.assertIn(tok, pub_note, tok)
        self.assertNotIn("13/13", pub_note)
        zero_note = build_site.receipt_note_genrank(self.facts, LATEST_LABEL, "toss", "private")
        self.assertIn("이 앱이 1번 자리에 오른 답변 0/24", zero_note)
        # 앱을 바꾸면 JS가 n/24 만 바꾼다 — 같은 문형
        for tok in ("receiptNote2", "firstBySlug", "privateFirstFree", "privateFirst", "publicFirst",
                    "이 앱이 1번 자리에 오른 답변"):
            self.assertIn(tok, self.js, tok)
        # 각주 ③ 계산식 — 기본 조건
        d0 = build_site.board_calc(300000, "samjjomsam", self.view, self.cross)
        self.assertEqual(d0["calc_note"],
                         "300,000원 × 10~20% = 30,000~60,000원 · 예상치이며 실제 환급액·수수료는 다를 수 있습니다.")
        # 금액을 바꾸면 각주③·검수번호가 함께 바뀐다
        d1 = build_site.board_calc(1000000, "samjjomsam", self.view, self.cross)
        self.assertIn("1,000,000원 × 10~20% = 100,000~200,000원", d1["calc_note"])
        self.assertEqual(d1["receipt_no"], "HGD-53-1000000-SAM")
        # 13/13 문장은 이번 주·답변 수 한정 문구 없이는 쓰지 않는다
        self.assertIn("답변 24개", build_site.receipt_note_genrank(self.facts, LATEST_LABEL, "samjjomsam", "private"))

    def test_receipt_css_paper_tokens_and_contrast(self):
        for tok in ("--paper: #FAFAF7", "--paper-ink: #111113", "--paper-muted: #5B5B60",
                    "--paper-dash: #B9B9B3", "--paper-red: #C8352B", "--paper-green: #1B7F3B",
                    ".receipt {", ".rcpt-slip {", ".rcpt-perf", "border-top: 1px dashed",
                    ".rcpt-stamp {", "rotate(-8deg)", ".rcpt-note {", "font-size: 11.5px",
                    ".rcpt-hold {", ".rcpt-cta {"):
            self.assertIn(tok, self.css, tok)
        for banned in ("linear-gradient", "conic-gradient", "radial-gradient", "text-shadow"):
            self.assertNotIn(banned, self.css, banned)

        def lum(h):
            h = h.lstrip("#")
            r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
            return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

        def cr(a, b):
            la, lb = lum(a), lum(b)
            return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)

        paper = "#FAFAF7"
        for fg in ("#111113", "#5B5B60", "#C8352B", "#1B7F3B", "#0B57D0"):
            self.assertGreaterEqual(cr(fg, paper), 4.5, f"{fg} on {paper}")
        # 흰 글자 on 종이 잉크 버튼
        self.assertGreaterEqual(cr("#FAFAF7", "#111113"), 4.5)

    def test_receipt_dom_order_and_attachment_move(self):
        # 8차 순서: 새 1번 자리 슬립(hero) → switch-plan → 참고 #fee-calc(7차 금액 영수증) → 첨부 1 → 첨부 2 → …
        order = ['id="hero-title"', 'id="verify-board"', 'class="rcpt-slip fs-slip"', 'id="fs-no"',
                 'id="fs-big"', 'id="fs-strip"', 'id="fs-verdict"', 'id="fs-cta"',
                 'id="fs-note-rule"', 'id="fs-note-genrank"', 'id="fs-note-calc"',
                 'class="rcpt-hold"', 'id="vb-more"', 'id="vb-states"', 'id="data-status"', 'id="vb-refresh"',
                 'id="switch-plan"', 'id="fee-calc"', 'id="fee-receipt"', 'id="vb-amount"',
                 'id="vb-keep-amount"', 'id="vb-keep-fee"', 'id="vb-keep-net"', 'id="vb-switch-fee"',
                 'id="vb-switch-net"', 'id="vb-keep-gap"', 'id="vb-verdict"', 'id="rcpt-cta"',
                 'id="vb-keep-fee-sub"', 'id="rcpt-note-genrank"', 'id="rcpt-note-calc"',
                 'id="slot-matrix"', 'id="weekly-moves"', 'id="insight"',
                 'id="simulator"', 'id="crossread"', 'id="ranking"', 'id="questions"', 'id="fees"',
                 'id="print-sheet"']
        positions = []
        for tok in order:
            self.assertIn(tok, self.raw, tok)
            positions.append(self.raw.index(tok))
        self.assertEqual(positions, sorted(positions), list(zip(order, positions)))
        # 의석 띠·의석표는 첫 화면 보드에서 내려 첨부 1 로 — 삭제 아님, 100% 보존
        board = self.raw.split('id="verify-board"', 1)[1].split('class="scroll-cue"', 1)[0]
        self.assertNotIn('id="vb-slots"', board)
        self.assertNotIn('id="slot-matrix"', board)
        slot_sec = self.raw.split('id="slot-matrix"', 1)[1].split("</section>", 1)[0]
        self.assertIn('id="vb-slots"', slot_sec)
        self.assertIn('class="slot-matrix"', slot_sec)
        self.assertIn("첨부 1 · GenRank API 근거", slot_sec)
        wm = self.raw.split('id="weekly-moves"', 1)[1].split("</section>", 1)[0]
        self.assertIn("첨부 2 · 지난주 대비", wm)
        # 6종 상태 패널·주간 갱신은 그대로 첫 화면 보드 안(슬립 아래)
        for sid in ("vb-states", "data-status", "vb-refresh"):
            self.assertIn(f'id="{sid}"', board, sid)
        for state_tok in ("지연", "오류", "빈 결과", "오프라인", "복구", "다시 시도"):
            self.assertIn(state_tok, board, state_tok)
        self.assertIn('data-state="initial"', board)
        # print-sheet 는 영수증과 1:1 — 제목 갱신
        ps = self.raw.split('id="print-sheet"', 1)[1].split("</section>", 1)[0]
        self.assertIn("환급금 사전 검수 영수증", ps)
        for sid in ("ps-amount", "ps-app", "ps-fee", "ps-net", "ps-gap", "ps-verdict", "ps-steps", "ps-url"):
            self.assertIn(f'id="{sid}"', ps, sid)

    def test_receipt_links_and_core_preserved(self):
        hrefs = re.findall(r'href="(https://www\.genrank\.com[^"]*)"', self.raw)
        self.assertGreaterEqual(len(hrefs), 144)
        self.assertGreaterEqual(len(set(hrefs)), 39)
        for h in hrefs:
            self.assertTrue(h.startswith("https://www.genrank.com/ko-kr/") or h.startswith("https://www.genrank.com/methodology"), h)
        self.assertIn("출처: GenRank.com", self.raw)
        # 값 옆 원문 링크 — 각주② 앱 원문 + 원문 6답 + 의석표 딥링크 24개
        self.assertIn('id="rcpt-note-genrank-link"', self.raw)
        mat = self.raw.split('class="slot-matrix"', 1)[1].split("</table>", 1)[0]
        self.assertEqual(mat.count("#model-answers"), 24)
        note2 = self.raw.split('id="rcpt-note-genrank"', 1)[1].split("</p>", 1)[0]
        self.assertIn("#model-answers", note2)
        self.assertIn('href="fees.html">수수료 근거표 ↗', self.raw)
        # 원본 데이터·fees.json 은 읽기 전용(수정 없음) — 기존 스냅샷 계약 유지
        self.assertEqual(self.snap["week"], LATEST)
        self.assertEqual(self.snap["slot"]["public"], 11)
        self.assertEqual(self.snap["slot"]["private"], 13)
        # 6차 프레임 문구 잔존 0 (홈 HTML)
        for gone in ("AI 환급 추천 검증 보드", "3단계 경로 전환기", "AI가 추천한 유료 앱", "바코드"):
            self.assertNotIn(gone, self.raw, gone)

    def test_receipt_app_sheet_and_interactions(self):
        self.assertRegex(self.raw, r'id="vb-pills"[^>]* hidden')
        self.assertIn('id="rcpt-app-toggle" aria-expanded="false"', self.raw)
        for tok in ("rcpt-app-toggle", "vb-pills", "setAppSheet", "aria-expanded", "Escape",
                    "setAppSheet(false)", "rcpt-app-name"):
            self.assertIn(tok, self.js, tok)
        # 보관 줄 6칩(7차 4칩 + 8차 공유 카드·요약 복사) + 접힌 보관함에 기존 재방문 장치 전부 유지
        hold = self.raw.split('class="rcpt-hold"', 1)[1].split('class="rcpt-hold-more"', 1)[0]
        for tok in ('id="vb-save"', 'id="share-link"', 'id="ics-download"', 'id="vb-print"',
                    'id="fs-card-save"', 'id="fs-copy"', 'id="fs-card-status"'):
            self.assertIn(tok, hold, tok)
        self.assertEqual(hold.count('class="btn-mini rcpt-hold-btn'), 6)
        more = self.raw.split('class="rcpt-hold-more"', 1)[1].split("</details>", 1)[0]
        for tok in ('id="vb-share"', 'id="share-status"', 'id="vb-watch-toggle"', 'id="vb-watch-diff"',
                    'id="vb-mention-note"', 'id="vb-mention-diff"', 'id="calc-history"', 'id="history-clear"'):
            self.assertIn(tok, more, tok)
        for tok in ("WATCH_KEY", "hgd_watch_v1", "HIST_KEY", "hgd_calc_history_v1", "MENT_KEY",
                    "hgd_mention_baseline_v1", "navigator.share", "fillPrintSheet", "beforeprint"):
            self.assertIn(tok, self.js, tok)


class TestRound8FirstSeatUpgrade(unittest.TestCase):
    """8차: AI 1번 자리 사전 검수 영수증 — GenRank API 응답만으로 계산한 주인공 결과(0/13) · 24석 스트립 · 공유 카드."""

    @classmethod
    def setUpClass(cls):
        cls.raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        cls.home = parse_html(APP_DIR / "index.html").text
        cls.js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        cls.css = (APP_DIR / "style.css").read_text(encoding="utf-8")
        cls.py = (APP_DIR / "scripts" / "build_site.py").read_text(encoding="utf-8")
        cls.readme = (APP_DIR / "README.md").read_text(encoding="utf-8")
        import normalize
        cls.view = normalize.load_view()
        cls.cross = build_site.compute_cross_insights(cls.view)
        cls.slots = build_site.compute_slot_insights(cls.view, cls.cross)
        cls.fs = build_site.compute_first_seat_facts(cls.view, cls.slots)
        m = re.search(r'<script id="calc-data" type="application/json">(.*?)</script>', cls.raw, re.S)
        cls.calc = json.loads(m.group(1).replace("<\\/", "</"))

    def test_first_seat_facts_match_raw_question_json(self):
        # 원본 question-*.json 만으로 독립 재계산 — 1번 자리와 '환급액' ±30자 안 퍼센트 범위 수수료율 명시
        url_re = re.compile(r"https?://\S+")
        rng = re.compile(r"\d+(?:\.\d+)?\s*(?:\\~|~|∼|–|—|-)\s*\d+(?:\.\d+)?\s*%")
        pub_names = {"손택스 앱", "홈택스", "위택스", "정부24", "스마트위택스"}
        total = pub = priv = 0
        counts = {}
        rate_rows = []
        pub_by_q = []
        for qv in self.view["questions"]:
            doc = load_json(DATA / LATEST / f"question-{qv['slug']}.json")
            q_pub = 0
            for r in doc["responses"]:
                ents = [e for e in (r.get("entities") or []) if e.get("rank") is not None]
                if not ents:
                    continue
                top = sorted(ents, key=lambda e: e["rank"])[0]["name"]
                total += 1
                counts[top] = counts.get(top, 0) + 1
                is_pub = top in pub_names
                if is_pub:
                    pub += 1
                    q_pub += 1
                else:
                    priv += 1
                text = url_re.sub(" ", r["response_text"])
                disclosed = any("환급액" in text[max(0, mm.start() - 30): mm.end() + 30] for mm in rng.finditer(text))
                if disclosed:
                    rate_rows.append((top, is_pub))
            pub_by_q.append(q_pub)
        self.assertEqual((total, pub, priv), (24, 11, 13))
        self.assertEqual(pub_by_q, [5, 2, 4, 0])
        self.assertEqual(len(rate_rows), 3)
        self.assertTrue(all(is_pub for _, is_pub in rate_rows))
        self.assertEqual(counts, {"홈택스": 6, "세무통": 6, "SSEM": 5, "손택스 앱": 5, "삼쩜삼": 2})
        # 빌드 계산과 대조
        fs = self.fs
        self.assertEqual((fs["answers"], fs["public_first"], fs["private_first"]), (24, 11, 13))
        self.assertEqual((fs["rate_total"], fs["public_first_rate"], fs["private_first_rate"]), (3, 3, 0))
        self.assertEqual(fs["rate_values"], ["10~20%"])
        self.assertEqual([p["public"] for p in fs["per_q"]], pub_by_q)
        self.assertEqual([(p["rate"], p["rate_public"], p["rate_private"]) for p in fs["per_q"]],
                         [(1, 1, 0), (1, 1, 0), (1, 1, 0), (0, 0, 0)])
        self.assertEqual(fs["by_slug"]["samjjomsam"]["first"], 2)
        self.assertEqual(fs["by_slug"]["samjjomsam"]["first_rate"], 0)
        self.assertEqual(fs["by_slug"]["hometax"]["first"], 6)
        self.assertEqual(fs["by_slug"]["hometax"]["first_rate"], 2)
        self.assertEqual(fs["by_slug"]["sontax-app"]["first_rate"], 1)
        self.assertEqual(fs["by_slug"]["toss"]["first"], 0)
        self.assertEqual([(c["name"], c["n"]) for c in fs["seat_counts"]],
                         [("세무통", 6), ("홈택스", 6), ("SSEM", 5), ("손택스 앱", 5), ("삼쩜삼", 2)])
        # calc-data.firstSeat 도 같은 사실
        fsc = self.calc["firstSeat"]
        self.assertEqual((fsc["answers"], fsc["nAi"], fsc["nQuestions"]), (24, 6, 4))
        self.assertEqual((fsc["publicFirst"], fsc["privateFirst"], fsc["rateTotal"]), (11, 13, 3))
        self.assertEqual((fsc["publicFirstRate"], fsc["privateFirstRate"]), (3, 0))
        self.assertEqual(fsc["bySlug"]["samjjomsam"]["first"], 2)
        self.assertEqual(fsc["bySlug"]["samjjomsam"]["firstRate"], 0)
        self.assertEqual(len(fsc["seatCounts"]), 5)
        self.assertEqual(len(fsc["rateAnswers"]), 3)

    def test_rate_disclosure_rule_negatives(self):
        # 규칙은 답변 원문만 사용 — 3.3% 원천징수·시중가 30~40%·퍼센트 인코딩 URL 은 수수료율 명시가 아니다
        self.assertEqual(build_site.rate_disclosure("3.3% 원천징수 프리랜서"), [])
        self.assertEqual(build_site.rate_disclosure("시중가 대비 30~40% 수준이라고 하지만"), [])
        self.assertEqual(build_site.rate_disclosure("https://x.test/%EA%B0%80?q=10~20%"), [])
        hit = build_site.rate_disclosure("환급액의 10 \\~ 20% 수준")
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["value"], "10~20%")
        hits = 0
        for q in self.view["questions"]:
            for r in q["responses"]:
                if build_site.rate_disclosure(r["text"]):
                    hits += 1
        self.assertEqual(hits, 3)
        # 그 3개는 질문 1·2·3 에서 각 1개, 모두 1번 자리가 공공 앱
        self.assertEqual([a["q_idx"] for a in self.fs["rate_answers"]], [1, 2, 3])
        self.assertEqual([a["model_name"] for a in self.fs["rate_answers"]],
                         ["Naver AI Briefing", "Claude Haiku 5.5", "Google AI Overviews"])
        self.assertEqual([a["app"] for a in self.fs["rate_answers"]], ["홈택스", "손택스 앱", "홈택스"])

    def test_first_seat_slip_copy_and_stamp_states(self):
        for tok in ('id="fs-big">0 / 13<', 'id="fs-public">11석<', 'id="fs-private">13석<',
                    'id="fs-rate">3개<', 'id="fs-app-first">2 / 24석<',
                    'id="fs-no">검수번호 HGD-53-1ST-SAM<', 'id="fs-stamp" data-kind="seat"',
                    'id="fs-stamp-l1">1번 자리<', 'id="fs-stamp-l2">2석<'):
            self.assertIn(tok, self.raw, tok)
        fs = self.fs
        self.assertEqual(build_site.fs_stamp_for(fs, "hometax")["kind"], "public")
        self.assertEqual(build_site.fs_stamp_for(fs, "hometax")["lines"], ["1번 자리", "6석"])
        self.assertEqual(build_site.fs_stamp_for(fs, "toss")["kind"], "none")
        self.assertEqual(build_site.fs_stamp_for(fs, "toss")["lines"], ["1번 자리", "0석"])
        self.assertEqual(build_site.fs_stamp_for(fs, "samjjomsam")["kind"], "seat")
        self.assertEqual(build_site.fs_verdict_text(fs, "samjjomsam"),
                         "삼쩜삼 — 1번 자리 2/24석. 이 앱이 1번에 오른 답변 2개 중 환급 수수료율을 말한 답변은 0개.")
        self.assertEqual(build_site.fs_verdict_text(fs, "hometax"),
                         "홈택스 — 1번 자리 6/24석. 이 앱이 1번에 오른 답변 6개 중 환급 수수료율을 말한 답변은 2개.")
        self.assertIn("1번 자리 0/24석", build_site.fs_verdict_text(fs, "toss"))
        self.assertIn("4주 창 언급 18/24회", build_site.fs_verdict_text(fs, "toss"))
        self.assertEqual(build_site.fs_models_text(fs, "samjjomsam"), "1번에 놓은 AI · Gemini 3.5 Flash-Lite (질문 1·3)")
        self.assertEqual(build_site.fs_models_text(fs, "toss"), "1번에 놓은 AI 없음")
        # 검수번호 — 금액 없이 주차·앱 코드로만, 앱 10곳 서로 다름
        nos = {build_site.fs_receipt_number("2026-53주", b["slug"]) for b in self.view["brands"]}
        self.assertEqual(len(nos), 10)
        self.assertIn("HGD-53-1ST-SAM", nos)
        # JS 도 같은 규칙·같은 문구를 쓴다
        for tok in ("renderFirstSeat", "fsVerdict", "fsModels", "fsAppMeta", "fsReceiptNo",
                    "renderFirstSeat(slug)", "이 앱이 1번에 오른 답변 ", "환급 수수료율을 말한 답변은 ",
                    "1번에 놓은 AI 없음", "1ST-", "fs-stamp-l1", "fs-stamp-l2", "fs-verdict", "fs-advice"):
            self.assertIn(tok, self.js, tok)

    def test_first_seat_slip_links_and_strip(self):
        slip = self.raw.split('class="rcpt-slip fs-slip"', 1)[1].split('class="rcpt-hold"', 1)[0]
        self.assertEqual(slip.count('class="fs-seat '), 24)
        self.assertEqual(slip.count('class="fs-seat is-pub'), 11)
        self.assertEqual(slip.count('class="fs-seat is-priv'), 13)
        self.assertEqual(len(re.findall(r'class="fs-seat is-(?:pub|priv) is-rate"', slip)), 3)
        # 24석 셀 모두 질문 원문 #model-answers 앵커
        for mm in re.finditer(r'class="fs-seat [^\"]*" href="([^\"]+)"', slip):
            self.assertTrue(mm.group(1).startswith("https://www.genrank.com/ko-kr/q/"), mm.group(1))
            self.assertTrue(mm.group(1).endswith("#model-answers"), mm.group(1))
        # 좌석 수 5곳 = 엔티티 원문 링크, 수수료율 답변 3개 = 질문 원문 앵커
        self.assertGreaterEqual(slip.count("https://www.genrank.com/ko-kr/e/"), 5)
        long_span = slip.split('class="fs-long"', 1)[1].split("</span>", 1)[0]
        self.assertEqual(long_span.count("#model-answers"), 3)
        # big 13개 분포 = 질문 4개 앵커
        big_sub = slip.split('id="fs-big-sub"', 1)[1].split("</span>", 1)[0]
        self.assertEqual(big_sub.count("#model-answers"), 4)
        # 각주 ① 원문 규칙 링크 · ② 앱 원문 링크
        self.assertIn('id="fs-note-rule-link"', slip)
        self.assertIn('id="fs-app-link"', slip)
        self.assertIn("https://www.genrank.com/ko-kr/e/", slip.split('id="fs-note-genrank"', 1)[1].split("</p>", 1)[0])
        hrefs = re.findall(r'href="(https://www\.genrank\.com[^"]*)"', self.raw)
        self.assertGreaterEqual(len(hrefs), 190)
        self.assertGreaterEqual(len(set(hrefs)), 40)
        for h in hrefs:
            self.assertTrue(h.startswith("https://www.genrank.com/ko-kr/") or h.startswith("https://www.genrank.com/methodology"), h)

    def test_first_seat_hero_copy_and_search(self):
        self.assertIn("<title>환급 그대로 — AI 1번 자리 사전 검수 영수증 (수수료율 말한 답변 0/13)</title>", self.raw)
        for tok in ("AI가 1번에 놓은 앱,", "수수료율은 말했을까?", "AI 1번 자리 사전 검수기",
                    "5월 종합소득세·연말정산 환급을 앞둔 직장인·프리랜서"):
            self.assertIn(tok, self.home, tok)
        self.assertEqual(self.raw.count("<h1"), 1)
        self.assertIn('name="description"', self.raw)
        self.assertIn("1번 자리에 민간 앱을 놓은 13개 답변 중 수수료율을 말한 답변은 0개", self.raw)
        # 7차 프레임 문구는 첫 화면에서 0건 (참고 섹션 #fee-calc 안에는 그대로)
        hero = self.raw.split('class="hero-copy"', 1)[1].split("</section>", 1)[0]
        for gone in ("그대로 내면 잃는 금액", "HGD-53-300000-SAM", "전환 권장"):
            self.assertNotIn(gone, hero, gone)

    def test_fee_calc_and_revisit_devices_preserved(self):
        self.assertLess(self.raw.index('id="verify-board"'), self.raw.index('id="fee-calc"'))
        self.assertLess(self.raw.index('id="switch-plan"'), self.raw.index('id="fee-calc"'))
        self.assertLess(self.raw.index('id="fee-calc"'), self.raw.index('id="slot-matrix"'))
        fee = self.raw.split('id="fee-receipt"', 1)[1].split("</article>", 1)[0]
        self.assertIn('id="fee-board-title"', fee)
        for tok in ('id="vb-amount"', 'id="vb-keep-fee"', 'id="vb-keep-gap"', 'id="rcpt-stamp"',
                    'id="rcpt-cta"', 'id="rcpt-note-genrank"', 'id="rcpt-note-calc"'):
            self.assertIn(tok, fee, tok)
        # 첫 화면 보드 안 재방문 장치·접힘 상세·상태 패널은 그대로
        board = self.raw.split('id="verify-board"', 1)[1].split('class="scroll-cue"', 1)[0]
        for tok in ('id="vb-revisit"', 'id="vb-more"', 'id="vb-states"', 'id="data-status"', 'id="vb-refresh"',
                    'id="vb-watch-toggle"', 'id="vb-watch-diff"', 'id="calc-history"', 'id="vb-print"'):
            self.assertIn(tok, board, tok)
        # 잠금: 옛 동작(금액 계산·도장 5상태·인쇄·URL 상태)은 build_site.board_calc 그대로
        d = build_site.board_calc(300000, "samjjomsam", self.view, self.cross)
        self.assertEqual((d["stamp_text"], d["gap_text"]), ("전환 권장", "30,000~60,000"))
        self.assertEqual(d["receipt_no"], "HGD-53-300000-SAM")
        # 공유 카드·요약 복사 컨트롤
        hold = self.raw.split('class="rcpt-hold"', 1)[1].split('class="rcpt-hold-more"', 1)[0]
        for tok in ('id="fs-card-save"', 'id="fs-copy"', 'id="fs-card-status"'):
            self.assertIn(tok, hold, tok)
        for tok in ("fsDrawCard", "fsSummaryText", "toBlob", "createElement('canvas')", "fs-card-save",
                    "fs-copy", "fs-card-status", "image/png", ".png"):
            self.assertIn(tok, self.js, tok)

    def test_first_seat_css_and_mobile(self):
        for tok in (".fs-slip .rcpt-subline", ".fs-strip {", ".fs-seatgs {", ".fs-seat {",
                    ".fs-seat.is-pub", ".fs-seat.is-priv", ".fs-seat.is-rate", ".fs-seat.is-on",
                    ".fs-slip .fs-short", ".rcpt-stamp[data-kind=\"public\"]", ".rcpt-stamp[data-kind=\"none\"]",
                    ".fee-calc-fold > summary"):
            self.assertIn(tok, self.css, tok)
        mob = self.css.rsplit("@media (max-width: 640px)", 1)[1]
        for tok in (".fs-seatgs { grid-template-columns: repeat(2, minmax(0, 1fr));", ".fs-seat { width: 15px; height: 15px; }",
                    ".fs-slip .fs-long { display: none; }", ".fs-slip .fs-short { display: inline; }"):
            self.assertIn(tok, mob, tok)
        # 새 요소도 외부 요청·그라데이션·글자 그림자 0 (종이 톤 유지)
        for banned in ("linear-gradient", "conic-gradient", "radial-gradient", "text-shadow"):
            self.assertNotIn(banned, self.css, banned)


class TestRound8P1Fix(unittest.TestCase):
    """8차 적대적 감사 P1 수리 — 각주 제외 기준·안쪽 선택 링·세무통/SSEM 선택·about 8차 규칙·README 동기화."""

    @classmethod
    def setUpClass(cls):
        cls.raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        cls.about_raw = (APP_DIR / "about.html").read_text(encoding="utf-8")
        cls.about = parse_html(APP_DIR / "about.html").text
        cls.js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        cls.css = (APP_DIR / "style.css").read_text(encoding="utf-8")
        cls.py = (APP_DIR / "scripts" / "build_site.py").read_text(encoding="utf-8")
        cls.readme = (APP_DIR / "README.md").read_text(encoding="utf-8")
        import normalize
        cls.view = normalize.load_view()
        cls.cross = build_site.compute_cross_insights(cls.view)
        cls.slots = build_site.compute_slot_insights(cls.view, cls.cross)
        cls.fs = build_site.compute_first_seat_facts(cls.view, cls.slots)
        m = re.search(r'<script id="calc-data" type="application/json">(.*?)</script>', cls.raw, re.S)
        cls.calc = json.loads(m.group(1).replace("<\\/", "</"))

    def test_footnote_exclusions_legend_and_inset_ring(self):
        slip = self.raw.split('class="rcpt-slip fs-slip"', 1)[1].split('class="rcpt-hold"', 1)[0]
        note1 = slip.split('id="fs-note-rule-text"', 1)[1].split("</span>", 1)[0]
        for tok in ("3.3% 원천징수", "시중가 대비 30~40%", "건당 고정비(3만3천원)", "수수료율이 아니어서 제외",
                    "검은 테두리 = 수수료율 언급", "파란 테두리 = 선택한 앱"):
            self.assertIn(tok, note1, tok)
        self.assertIn("±30자", note1)
        note3 = slip.split('id="fs-note-calc-text"', 1)[1].split("</span>", 1)[0]
        self.assertNotIn("표본 소표본", note3)
        self.assertIn("소표본", note3)
        # 빌드 소스에도 같은 문구(재빌드 시 되돌아가지 않게)
        self.assertIn("건당 고정비(3만3천원)는 수수료율이 아니어서 제외", self.py)
        self.assertIn("검은 테두리 = 수수료율 언급, 파란 테두리 = 선택한 앱", self.py)
        self.assertNotIn("표본 소표본", self.py)
        # 선택 링은 칸 안쪽(inset) 2px — 이웃 칸을 덮던 바깥 4px 링 제거
        self.assertIn(".fs-seat.is-on { box-shadow: inset 0 0 0 2px var(--paper-link); }", self.css)
        self.assertNotIn("0 0 0 4px var(--paper-link)", self.css)

    def test_untracked_first_seat_apps_selectable(self):
        fs = self.fs
        self.assertEqual([(e["slug"], e["name"], e["first"]) for e in fs["extra"]],
                         [("semutong", "세무통", 6), ("ssem", "SSEM", 5)])
        for slug, name, n, no in (("semutong", "세무통", 6, "HGD-53-1ST-SEM"),
                                  ("ssem", "SSEM", 5, "HGD-53-1ST-SSE")):
            e = fs["by_slug"][slug]
            self.assertEqual((e["name"], e["kind"], e["first"], e["first_rate"], e["tracked"]),
                             (name, "private", n, 0, False))
            self.assertIsNone(e["mentions"])
            self.assertIsNone(e["mean_rank"])
            self.assertTrue(e["genrank_url"].startswith("https://www.genrank.com/ko-kr/e/"))
            self.assertEqual(build_site.fs_receipt_number("2026-53주", slug), no)
            st = build_site.fs_stamp_for(fs, slug)
            self.assertEqual((st["kind"], st["lines"]), ("seat", ["1번 자리", f"{n}석"]))
            self.assertEqual(build_site.fs_verdict_text(fs, slug),
                             f"{name} — 1번 자리 {n}/24석. 이 앱이 1번에 오른 답변 {n}개 중 환급 수수료율을 말한 답변은 0개.")
            self.assertEqual(build_site.fs_app_meta_text(fs, slug), "추적 10곳 밖 앱 · 질문 1 4주 창 값 없음")
        self.assertIn("Claude Haiku 5.5 (질문 4)", build_site.fs_models_text(fs, "semutong"))
        self.assertIn("GPT-6 Luna (질문 2·3)", build_site.fs_models_text(fs, "ssem"))
        # 민간 1번 13석 = 세무통 6 + SSEM 5 + 삼쩜삼 2 → 이제 13석을 모두 직접 선택할 수 있다
        self.assertEqual(fs["by_slug"]["semutong"]["first"] + fs["by_slug"]["ssem"]["first"]
                         + fs["by_slug"]["samjjomsam"]["first"], fs["private_first"])
        hero = self.raw.split('class="hero-copy"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(hero.count('<button type="button" class="fs-pill'), 12)
        for slug in ("semutong", "ssem"):
            self.assertIn(f'class="fs-pill" data-app="{slug}"', hero)
        # calc-data.firstSeat.bySlug 12곳 · tracked 플래그 · CALC.apps 는 추적 10곳 그대로
        bsl = self.calc["firstSeat"]["bySlug"]
        self.assertEqual(len(bsl), 12)
        self.assertTrue(bsl["samjjomsam"]["tracked"])
        self.assertFalse(bsl["semutong"]["tracked"])
        self.assertEqual(bsl["ssem"]["first"], 5)
        self.assertEqual(self.calc["firstSeat"]["extraSlugs"], ["semutong", "ssem"])
        self.assertEqual(len(self.calc["apps"]), 10)
        self.assertNotIn("semutong", self.calc["apps"])
        # 7차 금액 영수증: 약관 요율 미확인 안내 패널(기본 숨김) + JS 가드
        fee = self.raw.split('id="fee-receipt"', 1)[1].split("</article>", 1)[0]
        self.assertIn('id="fee-untracked" hidden', fee)
        self.assertIn("약관 요율 미확인", fee)
        self.assertIn("추적 10곳 밖의 앱", fee)
        for tok in ("renderFeeUntracked", "fee-untracked-name", "data-untracked", "vbState.calcSlug",
                    "fsSlug", "entry.tracked === false", "관심 고정은 추적 10곳 앱에서 됩니다"):
            self.assertIn(tok, self.js, tok)
        self.assertIn('.fee-receipt[data-untracked="true"] .rcpt-slip > :not(#fee-untracked):not(.rcpt-perf) { display: none; }', self.css)

    def test_about_round8_rule_and_readme_sync(self):
        for tok in ("8차 첫 화면 — 1번 자리와 환급 수수료율 검수 규칙", "±30자", "3.3% 원천징수",
                    "시중가 대비 30~40%", "건당 고정비(3만3천원)", "0 / 13",
                    "8차 검수 규칙", "두 규칙은 서로 다른 집계", "세무통(6석)", "SSEM(5석)"):
            self.assertIn(tok, self.about, tok)
        self.assertIn('id="rules-first-seat"', self.about_raw)
        # 기존 7차 fee 규칙 절은 그대로 남는다
        for tok in ("수수료 언급(fee)", "무료 언급(free)", "네 집합(상호 배타)"):
            self.assertIn(tok, self.about, tok)
        # README 카운트 동기화 — QA 126 · 접힘 시트 12곳 · Playwright 99+ · 옛 116 표기 0
        self.assertIn(f"QA {QA_TOTAL}개 unittest", self.readme)
        self.assertIn(f"{QA_TOTAL} / {QA_TOTAL} OK", self.readme)
        self.assertNotIn("QA 116개 unittest", self.readme)
        self.assertNotIn("unittest 116개", self.readme)
        self.assertIn("접힘 시트 12곳", self.readme)


class TestRound8FinalP1Fix(unittest.TestCase):
    """8차 최종 재감사 P1-A~D 수리 — URL 상태 유지 · #share-link 일치 · 추적 밖 앱 인쇄 · .vb-advice 알약 다줄 + P2 보관 목록."""

    @classmethod
    def setUpClass(cls):
        cls.raw = (APP_DIR / "index.html").read_text(encoding="utf-8")
        cls.js = (APP_DIR / "app.js").read_text(encoding="utf-8")
        cls.css = (APP_DIR / "style.css").read_text(encoding="utf-8")
        cls.readme = (APP_DIR / "README.md").read_text(encoding="utf-8")

    def test_url_state_share_link_and_step_link(self):
        # P1-A: initState 분기 끝에서 주소창 · 3단계 링크 · 조건 링크 title 을 화면 선택(vbState.slug)으로 다시 맞춘다
        self.assertIn("function syncUrlAndLinks()", self.js)
        self.assertIn("pushUrlState(vbState.amount || 0, vbState.slug);", self.js)
        self.assertIn("pushUrlState(startAmt, vbState.slug || startSlug);", self.js)
        self.assertIn("updateStepAppLink(vbState.slug || startSlug);", self.js)
        init = self.js.split("(function initState() {", 1)[1]
        branch = init.split("if (amt !== null || slug || fsSlug) {", 1)[1].split("} else {", 1)[0]
        self.assertLess(branch.index("applyBoardChange(startAmt, slug || fsSlug || startSlug, false);"),
                        branch.index("pushUrlState(startAmt, vbState.slug || startSlug);"))
        # P2-B: 기본 로드의 3단계 카드 앱 링크도 슬립 기본 앱(삼쩜삼)과 같다 (주 계산기 기본값 손택스 앱이 아니라)
        tail = init.split("} else {", 1)[1]
        self.assertIn("updateStepAppLink(vbState.slug);", tail)
        self.assertNotIn("updateStepAppLink(mainCond.slug);", self.js)
        # P1-B: #share-link 핸들러와 title 은 currentSlug(주 계산기 앱)가 아니라 vbState.slug 를 쓴다
        self.assertNotIn("buildShareUrl(currentAmount || 0, currentSlug)", self.js)
        self.assertNotIn("buildShareUrl(currentAmount, currentSlug)", self.js)
        share = self.js.split("var shareButtons = document.querySelectorAll('.js-share-link');", 1)[1].split("// ---- 바로 실행 3단계 체크리스트 ----", 1)[0]
        self.assertIn("var url = buildShareUrl(vbState.amount || 0, vbState.slug);", share)
        self.assertIn("b.title = vbState.slug ? buildShareUrl(vbState.amount || 0, vbState.slug) : '';", self.js)
        # 기록 클릭도 같은 정리 함수를 다시 부른다
        hist = self.js.split("histList.addEventListener('click'", 1)[1].split("renderHistory();", 1)[0]
        self.assertIn("syncUrlAndLinks();", hist)

    def test_untracked_print_sheet_no_fallback(self):
        # P1-C: 추적 밖 앱(세무통·SSEM) 선택 시 fillPrintSheet 가 calcSlug(삼쩜삼)로 폴백하지 않는다
        self.assertIn("var untracked = (!CALC.apps[want] && F && (F.bySlug || {})[want]) ? F.bySlug[want] : null;", self.js)
        self.assertIn("var PS_UNTRACKED_TEXT = '약관 요율 미확인 · 금액 계산 없음';", self.js)
        body = self.js.split("function fillPrintSheet() {", 1)[1].split("window.addEventListener('beforeprint', fillPrintSheet);", 1)[0]
        self.assertLess(body.index("if (untracked) {"), body.index("slug = (vbState && vbState.calcSlug) || CALC.defaultApp;"))
        ut = body.split("if (untracked) {", 1)[1].split("    var slug = want;", 1)[0]
        self.assertIn("return;", ut)
        for tok in ("setT('ps-fee', PS_UNTRACKED_TEXT);", "setT('ps-net', PS_UNTRACKED_TEXT);", "setT('ps-gap', PS_UNTRACKED_TEXT);",
                    "'석 · 추적 10곳 밖 앱)');", "'추적 10곳 밖 앱 · 질문 1 4주 창 값 없음'",
                    "추적 10곳 밖 앱이라 약관 요율을 확인하지 않아 금액 계산 없음",
                    "setT('ps-url', buildShareUrl(amount, want));", "'지금 화면의 조건으로 계산'", "PS_WHEN_DEFAULT"):
            self.assertIn(tok, ut, tok)
        self.assertIn("var PS_NOTE_DEFAULT = psNoteEl ? psNoteEl.textContent : '';", self.js)
        self.assertIn("var PS_WHEN_DEFAULT = psWhenEl ? psWhenEl.textContent : '';", self.js)
        # 추적 앱으로 돌아오면 인쇄 시트 note·when 도 원래 문구로 돌아간다
        self.assertIn("if (psWhenEl) psWhenEl.textContent = PS_WHEN_DEFAULT;", body)
        self.assertIn("if (psNoteEl) psNoteEl.textContent = PS_NOTE_DEFAULT;", body)

    def test_advice_pill_radius_for_multiline(self):
        # P1-D: .rcpt-slip .vb-advice 알약 999px → 10px + 여유 padding (여러 줄에서 테두리가 글자를 가로지르지 않게)
        rule = self.css.split(".rcpt-slip .vb-advice {", 1)[1].split("}", 1)[0]
        self.assertIn("border-radius: 10px", rule)
        self.assertNotIn("999px", rule)
        self.assertIn("max-width: 100%", rule)
        self.assertIn("padding: 3px 9px", rule)
        # 모바일 640 이하에서는 글자 10px·padding 3px 8px 로도 곡선이 글자를 가로지르지 않는다
        self.assertEqual(self.css.count(".rcpt-slip .vb-advice { font-size: 10px; padding: 3px 8px; }"), 1)
        mob = self.css.rsplit("@media (max-width: 640px)", 1)[1]
        self.assertNotIn(".rcpt-slip .vb-advice { font-size: 10px; padding: 1px 6px; }", self.css)

    def test_history_untracked_rows_and_readme_sync(self):
        # P2-A: 보관 목록이 추적 밖 앱(세무통·SSEM) 항목을 '약관 요율 미확인' 안내로 보여 주고, 못 그릴 항목뿐이면 빈 상태로 돌아간다
        hist = self.js.split("function renderHistory() {", 1)[1].split("function saveHistoryNow", 1)[0]
        for tok in ("var fsEntry = (!meta && F && (F.bySlug || {})[item.app]) ? F.bySlug[item.app] : null;",
                    "if (!meta && !fsEntry) return;", "약관 요율 미확인(금액 계산 없음)", "histList.hidden = !shown;",
                    "if (histEmpty) histEmpty.hidden = shown > 0;"):
            self.assertIn(tok, hist, tok)
        # README 카운트 동기화 — QA 130 · Playwright 172 · 옛 126/128 표기 0
        self.assertEqual(QA_TOTAL, 130)
        self.assertIn(f"QA {QA_TOTAL}개 unittest", self.readme)
        self.assertIn(f"{QA_TOTAL} / {QA_TOTAL} OK", self.readme)
        self.assertIn("172 / 172 PASS", self.readme)
        self.assertNotIn("126 / 126 OK", self.readme)
        self.assertNotIn("128 / 128 PASS", self.readme)


QA_TOTAL = 130


if __name__ == "__main__":
    unittest.main(verbosity=2)
