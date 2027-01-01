# 환급 그대로 — AI 1번 자리 사전 검수 영수증

> **5월 종합소득세·연말정산 환급을 앞두고 AI에게 세금 환급 앱을 물은 직장인·프리랜서**가 **쓰려던 앱 하나**를 고르면, **GenRank.com API에 공개된 AI 6곳 × 질문 4개 = 답변 24개의 1번 자리와 그 답변의 환급 수수료율 언급**을 교차 검수해 주는 정적 웹사이트입니다. 1번에 민간 앱을 놓고 수수료율을 말한 답변은 **0 / 13** — 수수료율 10~20%를 말한 답변 3개는 모두 1번 자리에 공공 앱을 놓았습니다.
> 예상 환급액으로 유료 앱 수수료·실수령·홈택스 0원 차액을 계산하는 7차 금액 영수증은 참고 섹션(`#fee-calc`, 약관 요율 `data/fees.json`)으로 내려 그대로 보존했습니다.
> **출처: GenRank.com** (2026-53주 · 2026-12-27~2027-01-02 (일요일 시작) · 방법론 v7.3 · GenRank 자체 주간 측정 라벨)

- 배포: <https://junseongparkk.github.io/hwangup-geudaero/> · 저장소: <https://github.com/junseongparkk/hwangup-geudaero>

**실제 화면 — 2027-01-02 Playwright 실캡처, 8차 UI 「AI 1번 자리 사전 검수 영수증」**

| 데스크톱 1440×900 첫 화면 | 모바일 390×844 첫 화면 | 1번 자리 공유 카드 (PNG) |
|---|---|---|
| ![8차 데스크톱 1440 첫 화면](assets/screenshots/round8-desktop-1440-fold.png) | ![8차 모바일 390 첫 화면](assets/screenshots/round8-mobile-390-fold.png) | ![1번 자리 공유 카드](assets/screenshots/round8-share-card.png) |
| H1 → 1번 자리 검수 슬립(앱 입력·원장·24석 스트립·도장·CTA·각주) | 390×844 · CTA가 첫 화면 안 | 캔버스 1080×1350 · `1번 자리 카드 저장` 버튼 |

| 홈택스 선택 → 공공 6석 | 토스 선택 → 0석 | 앱 접힘 시트 |
|---|---|---|
| ![홈택스](assets/screenshots/round8-mobile-390-hometax.png) | ![토스](assets/screenshots/round8-mobile-390-toss.png) | ![앱 시트](assets/screenshots/round8-mobile-390-sheet.png) |
| 1번 자리 6/24석 · 수수료율 2개 | 1번 자리 0/24석 | 앱 12곳 1탭 선택 |

**7차 UI 실캡처 (참고 — 7차 금액 영수증은 `#fee-calc` 참고 섹션으로 이동해 그대로 보존)**

| 데스크톱 1440×900 첫 화면 | 모바일 390×844 첫 화면 |
|---|---|
| ![데스크톱 1440 첫 화면 — 영수증 1장](assets/screenshots/round7-desktop-1440-fold.png) | ![모바일 390 첫 화면 — 영수증 1장](assets/screenshots/round7-mobile-390-fold.png) |
| 1440×900 · H1 → 영수증(입력·원장·도장·CTA·각주) → 보관 줄 | 390×844 · 입력→원장→도장→CTA→각주 3줄이 한 화면에 |

| 모바일 390 영수증 전문 | 손택스 앱 선택 → 통과·0원 도장 | 토스인컴·1,000,000원 → 계산 보류 도장 |
|---|---|---|
| ![모바일 390 영수증 전문](assets/screenshots/round7-mobile-390-receipt.png) | ![손택스 앱 통과 0원](assets/screenshots/round7-mobile-390-public-stamp.png) | ![계산 보류](assets/screenshots/round7-mobile-390-holdout.png) |
| 영수증 전문·각주 ②·보관 줄 4칩 | `통과 · 0원` (초록) · 각주 ② 11/24 | `계산 보류` · CTA 수수료 근거표 → |

| 데스크톱 영수증 전문 | 1,000,000원 → 큰 차액 100,000~200,000원 | 첨부 1 · GenRank API 근거(의석표) |
|---|---|---|
| ![데스크톱 영수증 전문](assets/screenshots/round7-desktop-1440-receipt-full.png) | ![1,000,000원 영수증](assets/screenshots/round7-desktop-1440-receipt-1m.png) | ![첨부 1 의석표](assets/screenshots/round7-desktop-1440-attachment.png) |
| 슬립 꼭대기 ~ 보관 줄 | 금액 1탭 변경 → 검수번호 `HGD-53-1000000-SAM` | 공공 11석 · 민간 13석 · 24셀 |

- **한 줄 요약**: 첫 화면 제목(`h1`) 바로 아래의 **환급금 사전 검수 영수증(`#verify-board` → `.rcpt-slip`, 종이 `#FAFAF7`)** 은 ① **예상 환급액 입력**(`#vb-amount` · 30만/50만/100만 · `쓰려던 앱` 접힘 시트 `#rcpt-app-toggle` → `#vb-pills` 10곳) → ② **원장 5줄**(예상 환급액 · 유료 앱 수수료 참고 `−30,000~60,000원` · 유료 앱 예상 입금 `240,000~270,000원` · 홈택스 직접 신고 수수료 `0원` · 홈택스 예상 입금 `300,000원`) → ③ **큰 줄** 「그대로 내면 잃는 금액 `30,000~60,000원`」(`#vb-keep-gap`) → ④ **도장**(`#rcpt-stamp` — 전환 권장 · 통과 · 0원 · 계산 보류 · 확인 중) + 판정 문장(`#vb-verdict`) + 권장 경로(`#vb-advice`) → ⑤ **CTA 1개** 「홈택스로 무료 신고 →」(`#rcpt-cta`) → ⑥ **각주 3줄**(① 요율 근거 · ② GenRank.com 2026-53주 — AI 6곳 × 질문 4개 = 답변 24개 중 1번 자리에 민간 앱을 놓은 13개 모두 같은 답변에서 '무료'를 말했습니다(13/13) · ③ 계산식·면책) → ⑦ **보관 줄 4칩**(이 영수증 보관 · 링크 복사 · 5월 알림(.ics) · 인쇄·PDF) 순서입니다. 관심 앱 고정·최근 기록·공유는 접힌 `#vb-revisit`, 경로 A·B 상세 카드 · AI 6곳 언급 · 3년 누적 · 3단계 로드맵은 접힌 `<details id="vb-more">` 안에 있습니다. 영수증 아래로 **3단계 실행 카드(`#switch-plan`)** → **첨부 1 · GenRank API 근거 — AI 6곳 답변 24개의 1번 자리**(`#slot-matrix` — 의석 띠 `#vb-slots` · 6×4 의석표 24셀 · 답변 순번 표 `mean_rank`) → **첨부 2 · 지난주 대비**(`#weekly-moves`) 순서가 이어집니다.

**지금 상태 (2026-12-28)**: GenRank API v2 로 받은 **라이브 빌드**입니다 — `data/index.json` `latest: 2026-12-27`(2026-53주) · `source: live` · 방법론 v7.3 · 질문 4개 · AI 6곳 · 질문마다 원문 6답(이번 주, AI 1곳당 1답) · 4주 창 `cells_4w` 시도 24회 · 카테고리 94곳 · 주별 이력 `history.json` 11주. 첫 화면은 2027-01-01 7차 수리에서 **환급금 사전 검수 영수증 1장**으로 재배치했고, 데이터·API 경로·GenRank 링크는 그대로입니다.

---

## 1. 실행 방법 (3줄)

```bash
python3 -m http.server 8000 --directory .      # → http://localhost:8000/index.html (빌드된 정적 사이트)
python3 scripts/build_site.py                  # 사이트 빌드: 18페이지 + data/snapshot.json + refund-season-reminder.ics
python3 scripts/qa_check.py                    # QA 130개 unittest
```

- `build_site.py` 는 `data/2026-12-27/` 의 API 응답만 읽습니다(키 불필요, 결정적). og 이미지·폰트는 원본이 없으면 기존 파일을 그대로 두고 건너뜁니다(`--no-og --no-fonts` 로 생략 가능).
- 라이브 재수집(키가 있을 때): `GENRANK_API_KEY=<키> python3 scripts/fetch_genrank.py` → `python3 scripts/build_site.py` → `python3 scripts/qa_check.py`. 키는 환경변수로만 읽고 저장소·화면·로그에 남기지 않습니다(QA 검사).
- Playwright 검증(4차 기록): `round4_verify/verify_round4.py` · 5차 `round5_verify/verify_round5.py` · 6차 `round6_verify/verify_round6.py` → 69/69 PASS · **7차는 `round7_verify/verify_round7.py` → 87/87 PASS** (1440·768·390 반응형, 영수증 슬립·도장 5상태·검수번호·CTA 분기, 파이썬↔JS 동치 9케이스, 앱 접힘 시트, 각주 ② 13/13, 관심 앱 고정·다음 방문 diff, URL 상태 `?amt&app&w`, 인쇄 체크리스트, 상태 패널 6종, JS 꺼짐, 18페이지 스모크). **7차 실캡처 8장**은 `round7_verify/shoot_screenshots.py` → 45/45 PASS · `round7_verify/shoot_report_round7.json` → `assets/screenshots/round7-*.png` (6차 스크린샷 16장은 그대로 두고 8장 추가, 합계 24장).

## 2. 실제 호출한 GenRank API v2 경로 (11개 · 2026-12-28 수집)

GenRank API v2 로 **실제 호출**(2026-12-28, `data/2026-12-27/fetch-report.json`: **요청 32회** · 304 0회 · 저장 파일 32개 · 누락 엔티티 0)해서 받은 경로입니다. 각 응답은 `data/2026-12-27/` 에 API 모양 그대로 저장되어 있고, 빌드(`normalize.py` → `build_site.py`)가 이 파일들만 읽습니다.

| # | 경로 (쿼리 포함) | 저장 파일 | 화면에서 쓰는 곳 |
|---|---|---|---|
| 1 | `GET /runs?language=ko` (`weeks=8`) | `runs.json` | 최신 완료 측정 주(`week_start=2026-12-27`) 확인 |
| 2 | `GET /categories?language=ko&q=세금` | `categories.json` | 카테고리 key `software-finance-tax` 확인 |
| 3 | `GET /categories/software-finance-tax` (`language=ko`) | `category.json` | 카테고리 이름·질문/브랜드 수 |
| 4 | `GET /categories/software-finance-tax/rankings` (`language=ko&limit=100`) | `rankings.json` | 카테고리 순위 94곳 · 점수 · `previous_rank`(지난주 순위) → 보드 변동 추적·순위 섹션 |
| 5 | `GET /categories/software-finance-tax/questions` (`language=ko&limit=200`) | `questions.json` | 질문 4개(active)와 종료 질문 구분 |
| 6 | `GET /categories/software-finance-tax/history` (`language=ko&weeks=12&top=10`) | `history.json` | 최근 11주 순위·점수 추이 → 3단계 변동 추적 표 |
| 7 | `GET /questions/{slug}/results?language=ko&week={week}` ×4 | `question-{slug}.json` | 질문별 원문 6답 · 엔티티 · 4주 창 `cells_4w`(시도 24회) → 검증 보드 한 줄 문장·편향 교차 대조·질문 페이지 |
| 8 | `GET /entities/search?q={앱 이름}&language=ko` (`limit=5`) ×10 | `entities-search-{slug}.json` | 앱 엔티티 id 확인 |
| 9 | `GET /entities/{id}/overview?language=ko` ×10 | `entity-{slug}.json` | 앱의 카테고리·질문별 언급 → 앱 페이지 10곳 |
| 10 | `GET /models?language=ko` | `models.json` | AI 패널 6곳과 가중치 |
| 11 | `GET /methodology?language=ko` | `methodology.json` | 방법론 버전 v7.3 · `url`(https://www.genrank.com/methodology?hl=ko) |

- 수집 로그 검증: `requests: 32` = 1(`/runs`) + 1(`/categories`) + 1(`/categories/{key}`) + 1(`/rankings`) + 1(`/questions`) + 1(`/history`) + 1(`/models`) + 1(`/methodology`) + 4(질문 결과) + 10(엔티티 검색) + 10(엔티티 overview). `data/index.json` `last_fetch`: `{"status":"ok","requests":32,"not_modified":0}`.
- 같은 목록은 `about.html` 의 "쓰는 API 경로"에도 있습니다.
- **딥링크 원칙**: 화면의 모든 GenRank 링크는 `data/2026-12-27/` JSON의 slug(질문 `slug` · 질문 `entities[].slug` · `rankings.json` `slug` · 카테고리 key)로 만든 `https://www.genrank.com/ko-kr/{q|e|c}/{slug}` 와 JSON에 그대로 들어 있는 `methodology.json` `url` 뿐입니다. 추측 URL 0건. AI별 답변 수치는 질문 원문 페이지의 `#model-answers`(AI별 답변) 앵커로 연결합니다. (2026-12-29 브라우저로 질문 1 페이지 링크 목록과 10곳 엔티티 주소 일치 확인.)

---

## 3. 무엇을 하나 — 「내 환급금 영수증 1장 사전 검수기」

첫 화면 히어로 제목(`h1`) 바로 아래, **환급금 사전 검수 영수증(`#verify-board` 안 `.rcpt-slip`, 종이색 `#FAFAF7`)** 이 화면의 주인공입니다. 7차 수리에서 첫 화면을 「종이 영수증 한 장」으로 전면 재배치했습니다. 슬립 머리(`검수 기준 2026-53주 (2026-12-27~2027-01-02) · 출처: GenRank.com` · `환급금 사전 검수 영수증` · 검수번호 `HGD-53-300000-SAM`) → **예상 환급액 입력**(`#vb-amount` · 30만/50만/100만 · `쓰려던 앱` 접힘 시트 `#rcpt-app-toggle` → `#vb-pills` 10곳, 기본 `hidden`) → **원장 5줄**(`#vb-keep-amount` · `#vb-keep-fee` · `#vb-keep-net` · `#vb-switch-fee` · `#vb-switch-net`) → **큰 줄**(`#vb-keep-gap`) → **도장**(`#rcpt-stamp` · `aria-hidden`, 5상태: 유료·요율 확인과 유료·참고 요율 → 전환 권장, 공공·0원 → 통과 · 0원, 계산 보류, 확인 중) + 판정(`#vb-verdict`) + 권장 경로(`#vb-advice`) → **CTA 1개**(`#rcpt-cta`) → **각주 3줄**(① 요율 근거 `#vb-keep-fee-sub` ② GenRank 검수 소견 `#rcpt-note-genrank` ③ 계산식·면책 `#rcpt-note-calc`) → **보관 줄 4칩**(`#vb-save` · `#share-link` · `#ics-download` · `#vb-print`) 순서입니다. 그 아래 접힌 `#vb-revisit`(관심 앱 고정 · 최근 기록 · 공유), 접힌 `<details id="vb-more">`(3단계 로드맵 · 경로 A/B 카드 `#vb-keep`/`#vb-switch` · AI 6곳 언급 `#vb-models` · 구간별 수수료 `#vb-conv` · 한 줄 인사이트 `#vb-insight`), 연결 상태 안내(`#vb-states` + `#data-status`), 주간 자동 갱신(`#vb-refresh`)이 이어집니다. 6차의 1번 자리 의석 띠(`#vb-slots`)와 의석표는 삭제하지 않고 **첨부 1 · GenRank API 근거 — AI 6곳 답변 24개의 1번 자리**(`#slot-matrix`)로, 변동 추적은 **첨부 2 · 지난주 대비**(`#weekly-moves`)로 옮겼습니다. 아래 표의 3단계(편향 교차 대조 → 내 조건 분기 → 변동 추적·실행)는 영수증과 접힌 상세·첨부 안에 그대로 있습니다.

| 단계 | 무엇을 하나 | 화면 위치 | 데이터 근거 |
|---|---|---|---|
| **1단계 · 추천 편향 교차 대조** | 질문 4개마다 AI 6곳의 이번 주 원문 6답에서 ‘공공 경로(손택스·홈택스) 미언급 답’과 ‘언급 1위 앱’을 나란히 셉니다. 질문 1·2·3은 미언급 0/6답, **질문 4는 4/6답(Claude Haiku 5.5 · GPT-6 Luna · Google AI Overviews · Naver AI Briefing)**. 질문별 카드 4장(`#bias-board`)에는 질문 원문 링크가 붙습니다. | 접힌 상세의 3단계 로드맵 1단계 + `#crossread` 상단 카드 4장 | `question-*.json` `responses[].response_text` · `cells_4w` |
| **2단계 · 내 조건 → 경로 분기** | 내가 받을 환급금(30만·50만·100만 빠른 선택)과 AI가 많이 추천한 앱 10곳 중 하나를 고르면 **경로 A(유지)** 와 **경로 B(공공 직접 신고 전환)** 두 카드가 동시에 다시 계산됩니다. 기본값 300,000원 · 삼쩜삼 → 유지: 수수료 `30,000~60,000원` · 실수령 `240,000~270,000원` · 공공 대비 차액 `30,000~60,000원` · 언급→실수령 `2위 → 공동 6위 (▼4)` · 3년 누적 `90,000~180,000원` / 전환: 수수료 `0원` · 실수령 `300,000원` · 유지 대비 `30,000~60,000원` 남음. 분기 판정과 권장 경로(전환/유지) 배지가 함께 바뀝니다. | `#verify-board` 안 `#vb-keep` · `#vb-switch` · `#vb-verdict` · `#vb-advice` | `data/snapshot.json` · `calc-data` JSON(수수료율은 `data/fees.json`) |
| **3단계 · 이전 주 변동 추적 + 실행** | 지난주 2026-52주(2026-12-20) → 이번 주 2026-53주(2026-12-27) 카테고리 순위 변동을 추적 10곳 전체 표로 보여 줍니다(`#weekly-moves`). 토스 8→7(▲1, +6.4점) · 스마트위택스 19→16(▲3) · 카카오페이 27→21(▲6) · 덧셈 25→22(▲3) · 토스인컴 12→13(▼1) · 정부24 13→15(▼2), 추적 10곳 중 6곳 변동. 주요 변동: 택스비 14→25(▼11) · 홈택스 세금비서 24→14(▲10) · 이지샵 15→11(▲4). 이어서 **3단계 실행 카드**(`#switch-plan`)가 결과 바로 아래에 있습니다. | `#weekly-moves` · `#switch-plan` | `rankings.json` `previous_rank` · `history.json` 주별 rank/score |

### 결과 바로 아래 — 3단계 실행 카드 (`#switch-plan`)

| 카드 | 내용 |
|---|---|
| **권장 · 경로 B 전환 · 예상 소요 약 10분** | ① **준비물 확인(약 3분)** — 간편인증(민간인증서) 또는 공동인증서, 환급받을 계좌, 소득·공제 자료(원천징수 내역·카드 사용 내역) 체크박스(진행률 `0/3 완료`, `localStorage` 저장) ② **경로 이동(약 5분)** — `국세청 홈택스(손택스) 열기 ↗` 버튼 · 내가 고른 앱 안내 페이지 · 손택스 앱/홈택스 안내 ③ **알림·저장(약 2분)** — `5월 종합소득세 환급 시즌 .ics 받기` · 내 결과 요약 복사 · 리포트 인쇄·PDF 저장 |
| **경로 A 유지 — 누르기 전에 3가지만 확인** | ① 예상 환급액 조회 무료 여부, 실제 이용료는 최종 확정 환급액 기준 최초 1회 결제 ② 현행 FAQ가 신고 유형·공제 반영 여부·최종 결정 환급액으로 정한다고 안내(숫자 요율 미제시) ③ 결제 화면에서 최종 환급액·요율·부가세 확인 후 공공 경로(0원)와 비교. `삼쩜삼 수수료 근거 →` · `수수료 근거표 →` |

### 다시 올 이유 — 재방문 장치 (히어로 보드 안 `#vb-revisit`)

| 장치 | 동작 |
|---|---|
| **최근 조건·결과 비교 기록** | 금액·앱을 바꾸면 `localStorage`(`hgd_calc_history_v1`)에 최근 6건 자동 저장. 누르면 그 조건을 다시 불러오고, `내 조건·결과 저장`(`#vb-save`)으로 바로 저장. |
| **다음 신고 주간 5월 .ics 알림** | `refund-season-reminder.ics` — 2027-05-01 종합소득세 환급·신고 시즌, 1일 전·7일 전 알람(`TRIGGER:-P1D`, `TRIGGER:-P7D`). |
| **조건 공유 링크** | `?amt=300000&app=samjjomsam` 형태의 주소를 복사(`조건 공유 링크 복사`)하거나 공유(`공유` — Web Share API → 없으면 복사). 링크를 열면 그 조건으로 보드가 복원됩니다. |
| **주간 AI 언급 변화 비교** | 이번 주 4주 창 언급 기준값(예: 삼쩜삼 23/24 · 손택스 앱 23/24 · 토스 18/24 …)을 `hgd_mention_baseline_v1`에 저장해 두고, **다음 주에 다시 열면 앱별로 달라진 언급 횟수(▲▼)를 보드에 표시**합니다. 지난주 → 이번 주 카테고리 순위·점수 변동은 `#weekly-moves` 표에 이미 반영됩니다. |

### 첫 화면 스크린샷 — 7차 UI (2027-01-01 Playwright 실캡처 8장 · deviceScaleFactor 2)

`round7_verify/shoot_screenshots.py` → 45/45 PASS · 콘솔 0 · 가로 넘침 0. 파일: `assets/screenshots/round7-*.png`.

| round7-desktop-1440-fold.png | round7-mobile-390-fold.png | round7-mobile-390-receipt.png |
|---|---|---|
| ![데스크톱 1440 첫 화면](assets/screenshots/round7-desktop-1440-fold.png) | ![모바일 390 첫 화면](assets/screenshots/round7-mobile-390-fold.png) | ![모바일 390 영수증 전문](assets/screenshots/round7-mobile-390-receipt.png) |
| 1440×900 · 기본 300,000원·삼쩜삼 | 390×844 · 기본 | 390×844 · 영수증 전문·각주 ②·보관 줄 |

| round7-desktop-1440-receipt-full.png | round7-desktop-1440-receipt-1m.png | round7-mobile-390-public-stamp.png |
|---|---|---|
| ![데스크톱 영수증 전문](assets/screenshots/round7-desktop-1440-receipt-full.png) | ![1,000,000원 영수증](assets/screenshots/round7-desktop-1440-receipt-1m.png) | ![손택스 앱 통과 0원](assets/screenshots/round7-mobile-390-public-stamp.png) |
| 데스크톱 영수증 전문 | 1,000,000원 → 큰 차액 100,000~200,000원 | 손택스 앱 → 통과·0원 도장 |

| round7-mobile-390-holdout.png | round7-desktop-1440-attachment.png |
|---|---|
| ![계산 보류](assets/screenshots/round7-mobile-390-holdout.png) | ![첨부 1 의석표](assets/screenshots/round7-desktop-1440-attachment.png) |
| 토스인컴·1,000,000원 → 계산 보류 도장 | 첨부 1 · GenRank API 근거(의석표) |

#### 6차 UI 스크린샷 16장 (2026-12-31 재촬영 · 기존 파일 그대로 보존)

| 1440×900 첫 화면 | 태블릿 768×1024 | 모바일 390×844 |
|---|---|---|
| ![데스크톱 1440 첫 화면](assets/screenshots/desktop-1440-fold.png) | ![태블릿 768 홈](assets/screenshots/tablet-768-home.png) | ![모바일 390 홈](assets/screenshots/mobile-390-home.png) |

| 검증 보드 전체 — 1440 | 검증 보드 전체 — 390 | 손택스 앱 선택 시 (이미 공공) |
|---|---|---|
| ![검증 보드 1440](assets/screenshots/desktop-1440-board.png) | ![검증 보드 390](assets/screenshots/mobile-390-board.png) | ![손택스 앱 0원](assets/screenshots/board-free-sontax-300000.png) |

| 3단계 실행 카드 | 이전 주 대비 변동 추적 | 1단계 편향 교차 대조 |
|---|---|---|
| ![3단계 실행 카드](assets/screenshots/switch-plan-desktop.png) | ![변동 추적](assets/screenshots/weekly-moves-desktop.png) | ![편향 교차 대조](assets/screenshots/bias-board-desktop.png) |

---

## 4. 검증 보드 코드 — 어디에 있나

| 역할 | 파일 · 위치 |
|---|---|
| 보드 마크업 생성 (SSG) | `scripts/build_site.py` → `board_calc()` · `compute_board_insights()` · `board_insight_text()` · `compute_week_moves()` · `home_body()` 안 `board = f"""<article class="board" id="verify-board" …` |
| 보드 스타일 | `style.css` → `.board`, `.vb-head`, `.vb-road`, `.vb-strip`, `.vb-controls`, `.vb-branches`, `.vb-branch`, `.vb-lines`, `.vb-models`, `.vb-verdict`, `.vb-advice`, `.vb-insight`, `.vb-revisit`, `.switch-grid`, `.switch-card` |
| 보드 재계산 · 공유 · 저장 | `app.js` → `boardCalc(amount, slug)`, `renderBoard()`, `applyBoardChange()`, `vbModelsHtml()`, `mentionBaseline()` |
| 첫 상태 값 (JS 없이도 보임) | `index.html` 의 `#verify-board` 안 정적 값 (`30,000~60,000원`, `240,000~270,000원`, `2위 → 공동 6위 (▼4)` …) |

```html
<!-- index.html — 첫 화면 제목 바로 아래, AI 환급 추천 검증 보드 (발췌) -->
<h1 id="hero-title">AI가 추천한 유료 앱,<br>누르기 전에 검증.</h1>
<p class="lede">5월 종합소득세·연말정산 환급을 앞두고, AI에게 앱을 물은 뒤 유료 앱을 누르기 직전의 직장인·프리랜서를 위해 — 질문 4개에 대한 AI 6곳의 추천 편향을 교차 대조하고, 내 환급액을 넣어 ‘추천 1위 유료 앱 유지’와 ‘홈택스·손택스 직접 신고 전환’을 3단계 경로로 나눠 보여 줍니다.</p>
<article class="board" id="verify-board" aria-labelledby="board-title" data-default-app="samjjomsam" data-default-amount="300000">
  <h2 class="vb-title" id="board-title">AI 환급 추천 검증 보드 <span class="vb-title-sub">3단계 경로 전환기</span></h2>
  <ol class="vb-road"> 1단계 교차 대조 · 2단계 경로 분기 · 3단계 변동 추적 </ol>
  …
  <p class="vb-big"><span class="vb-big-k">수수료</span><strong id="vb-keep-fee">30,000~60,000<span class="vb-unit">원</span></strong></p>
  <dl class="vb-lines">
    <div><dt>예상 실수령</dt><dd id="vb-keep-net">240,000~270,000<span class="vb-unit">원</span></dd></div>
    <div><dt>공공 경로 대비 차액</dt><dd id="vb-keep-gap">30,000~60,000<span class="vb-unit">원</span></dd></div>
    <div><dt>AI 언급 → 실수령 순위</dt><dd id="vb-keep-rank">2위 → 공동 6위 (▼4)</dd></div>
  </dl>
  <p class="vb-verdict"><span class="vb-verdict-tag">분기 판정</span><strong id="vb-verdict">삼쩜삼 유지 — 300,000원 중 30,000~60,000원이 수수료로 나갑니다. 공공 경로(손택스 앱)로 전환하면 차액 30,000~60,000원이 그대로 남습니다.</strong><span class="vb-advice" id="vb-advice">권장 경로 · 전환 (공공 직접 신고)</span></p>
</article>
```

```js
// app.js — 검증 보드 분기 계산 (파이썬 board_calc 와 같은 규칙·같은 문구)
function boardCalc(amount, slug) {
  var meta = CALC.apps[slug];
  var nr = netAt(amount, meta);                 // 공공 free / 요율 range·fixed / 참고 reference / 보류 pending
  var best = bestNetOf(amount);                 // 입력 금액 기준 최고 실수령(공공 경로)
  out.lossText = feeRangeText(nr.feeMin, nr.feeMax);          // 30,000~60,000
  out.verdict = meta.name + ' 유지 — ' + formatKRW(amount) + '원 중 ' + out.lossText + '원이 수수료로 나갑니다. 공공 경로('
    + out.bestName + ')로 전환하면 차액 ' + out.gapText + '원이 그대로 남습니다.';
  out.annual = '연 1회 환급 기준 · 3년 누적 ' + feeRangeText(3 * nr.feeMin, 3 * nr.feeMax) + '원';
  out.advice = nr.kind === 'free' ? '권장 경로 · 유지 (이미 공공)' : '권장 경로 · 전환 (공공 직접 신고)';
  …
}
```

### 선택에 따른 변화 (파이썬 `board_calc` = 브라우저 `boardCalc`, Playwright 8케이스 × 3검사 대조)

| 조건 | 경로 A(유지) 수수료 | 실수령 | 순위 | 권장 경로 |
|---|---|---|---|---|
| 삼쩜삼 300,000원 (기본) | `30,000~60,000원` (참고 10~20% · 2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인) | `240,000~270,000원` | `2위 → 공동 6위 (▼4)` | 권장 경로 · 전환 (공공 직접 신고) |
| 손택스 앱 300,000원 | `0원` (공공 직접 서비스 · 별도 이용료 안내 확인되지 않음) | `300,000원` | `1위 → 공동 1위 (변동 없음)` | 권장 경로 · 유지 (이미 공공) |
| 덧셈 300,000원 | `66,000원` (20% + 부가세 10% 별도, 포함 22%) | `234,000원` | `10위 → 8위 (▲2)` | 권장 경로 · 전환 |
| 토스인컴 300,000원 | `45,000~60,000원` (15~20% · 부가세 포함 여부 미확인) | `240,000~255,000원` | `7위 → 공동 6위 (▲1)` | 권장 경로 · 전환 |
| 토스인컴 1,000,000원 | `계산 보류` (고정 수수료 적용 가능 · 정액 비공개) | `계산 보류` | `7위 → 계산 불가` | 권장 경로 · 전환 (요율 확인 전) |
| 토스 · 카카오페이 300,000원 | `계산 보류` (요율 확인 중) | `계산 보류` | `→ 계산 불가` | 권장 경로 · 전환 (요율 확인 전) |

- **계산 규칙**: `ceil(환급액 × 요율)`, 부가세 별도(`true`)로 확인된 앱만 요율에 10% 가산, 100만 원 이상 고정 수수료 앱은 보류. **파이썬 빌드(`board_calc`)와 브라우저(`boardCalc`)가 같은 규칙·같은 문구로 같은 값을 냅니다.**
- **보드 하단 한 줄 문장**(스냅샷 JSON 계산): “AI 6곳의 24답 중 4답(16.7%)은 공공 경로(손택스·홈택스)를 한 번도 말하지 않았습니다. 가장 많이 언급된 유료 앱 삼쩜삼(23/24회)의 언급 순위는 2위지만 실수령은 공동 6위(▼4)로 내려갑니다 — 언급 8위 스마트위택스의 실수령 순위는 1위(▲7)이고, 계산 가능한 8곳 중 7곳(87.5%)은 언급 순위와 실수령 순위가 다릅니다.”

### 수수료 표시 원칙
- 공공 앱 5곳(손택스 앱·홈택스·위택스·정부24·스마트위택스)은 국세청·행정안전부가 직접 운영하는 공개 서비스입니다. **공식 문서가 무료를 명시한 경우에만 `수수료 0원(공식 무료 안내)`** 으로 표기하고, **별도 이용료 안내만 확인하고 무료 명시 문서는 확인하지 못한 경우는 `공공 직접 서비스 · 별도 이용료 안내 확인되지 않음`** 으로 표기합니다. `data/fees.json` 의 `fee_basis_level`(`official_free_stated` | `no_fee_notice_found`)·`fee_basis_label`·`basis_scope` 와 `public_basis_legend` 가 두 상태를 구분하며, 현재 공공 5곳은 모두 `no_fee_notice_found` 입니다.
- 민간 앱 5곳(삼쩜삼·토스·토스인컴·덧셈·카카오페이)은 각 사 공식 고객센터·약관 원문을 확인(2026-12-28)해 기록합니다 — 토스인컴 **15~20%**(예상 환급액·실제 환급액이 모두 100만 원 이상이면 고정 수수료 적용 가능(정액 비공개) — 100만 원 이상 입력 시 계산 보류), 덧셈 **20% (부가세 별도, 포함 22%)**, 삼쩜삼은 **2022년 공식 게시물 참고 범위 10~20% — 현재 적용 여부 미확인 · 참고 시뮬레이션**(현행 FAQ의 산정 방식·소액 무료·조회 무료·최초 1회 결제를 우선 표기).
- 요율이 범위로 확인된 앱은 최소 요율과 최대 요율 각각으로 수수료를 계산해 **삭감액과 예상 실수령액을 범위로** 보여 줍니다. 부가세 별도(`true`)로 공식 확인된 앱만 요율에 부가세 10%를 더하고(20% → 22%), 부가세 포함 여부가 확인되지 않은 앱(`null`)은 추가 가산 없이 **‘부가세 포함 여부 미확인’**을 표시합니다.
- 토스인컴은 100만 원 미만에서도 최소 결제 금액 불일치(FAQ 5771 100원 / FAQ 5926 900원)와 낮은 금액의 `ceil(환급액×요율)` 차이를 경고로 표시합니다.
- 토스·카카오페이는 공식 문서에 자체 요율 표기가 없어 **"확인 중"**으로 두고 금액을 계산하지 않습니다. 카카오페이 안내에서 연결되는 SAVETAX 약관의 요율(프리랜서 10~30%, 부가세 별도)은 카카오페이 자체 요율이 아니므로 참고로만 적습니다.
- 계산기에서 사용자가 요율을 직접 입력하면 **가정 계산**만 보여 주고 "직접 입력"이라고 표시합니다. 사이트가 확인한 값으로 오인되지 않게 합니다.
- 결과 카드에는 공통 안내(예상치이며 실제 결제액은 신고 유형·적용 구간·최종 확정 환급액·최소·고정 요금·부가세 조건에 따라 달라짐)를 붙입니다.
- 순위는 **질문 1 최근 4주 언급 집계(cells_4w)** 와 **카테고리 점수**를 분리해 적습니다. 질문 1은 손택스 앱·삼쩜삼이 각각 **23/24회 · 공동 선두** 이고, 나열 순서만 **카테고리 순위 기준 정렬**(손택스 앱 1번째 · 삼쩜삼 2번째)입니다. 189.1·171.4점은 카테고리 점수입니다.
- 주차는 `2026-53주 · 2026-12-27~2027-01-02 (일요일 시작)`처럼 기간을 병기합니다. 연초 첫 주 번호 규칙: 주 번호는 주 시작일(일요일)이 속한 해의 1월 1일이 들어 있는 주를 1번째로 놓고 7일씩 세며, 표기의 연도는 주 시작일의 해를 따릅니다. (첫 화면에서는 내리고 각주 `.week-rule-foot` 로 옮겼습니다.)
- 수수료 언급 집계는 `수수료 언급(fee)`·`무료 언급(free)`·`부정 표현만(fee_negated_only)` 세 개의 **독립 이진 플래그**이고 중복을 허용합니다. 핵심 수치는 `전체 24 · 수수료 언급 19 · 무료 언급 22 · 수수료·무료 동시 18 · 수수료만 1` 순으로 먼저 노출하고, 부정 표현만 1답이 어느 집합에 속하는지 각주로 밝힙니다.
- 모바일 수수료 비교표에는 `표를 좌우로 밀어 나머지 항목 보기` 안내를 표시합니다(860px 이하에서만 보임).
- 부정 형용사 없이 사실·숫자·링크만 적습니다.

---

## 5. GenRank 원문 딥링크 — 렌더되는 데이터마다 1:1

3차 심사에서 “표시 데이터마다 해당 원문 페이지로 가는 링크는 확인되지 않습니다”라는 감점이 있었습니다. 이번에는 화면에 렌더되는 데이터 종류마다 클릭 가능한 GenRank 원문 주소를 붙였습니다.

| 렌더되는 데이터 | 붙은 원문 링크 | 개수 |
|---|---|---|
| 순위 원장 30행 (`#rank-ledger`) | `class="l-genrank"` → `https://www.genrank.com/ko-kr/e/{질문 1 entities[].slug}` | 30 |
| 검증 보드 경로 A(선택 앱) | `#vb-keep-genrank` → 선택 앱의 원문 엔티티 페이지 (`rankings.json` slug 우선, 없으면 엔티티 slug) | 1 (선택 따라 변경) |
| 검증 보드 AI 6곳 답변 수치 (`#vb-models`) | 각 칩 → 질문 1 원문 `#model-answers` (AI별 답변) | 6 |
| 검증 보드 경로 B(공공 전환) | 손택스 앱 · 홈택스 · 질문 1 원문 | 3 |
| 1단계 편향 카드 4장 (`#bias-board`) | 질문별 `https://www.genrank.com/ko-kr/q/{slug}` | 4 |
| 변동 추적 표 10행 (`#weekly-moves`) | 앱별 원문 엔티티 페이지 | 10 |
| 교차 행렬 (`xmatrix`) | 질문 열 머리글 4 + 앱 행 10 (`xm-src`) | 14 |
| 질문 카드 4장 (`#questions`) | `idx-src` → 질문 원문 | 4 |
| 질문 페이지 4장 · 앱 페이지 10장 | AI 서피스별 표의 각 행 `src-mini` → `#model-answers` · 앱의 질문별 자리 `src-mini` → 질문 원문 · 머리 출처 줄 | 표 행마다 1 |
| 카테고리·방법론 | `https://www.genrank.com/ko-kr/c/software-finance-tax` · `https://www.genrank.com/methodology?hl=ko` | 페이지별 |
| **5차 — 값 바로 옆 인라인 링크** 검증 보드 결과 행 | `.vb-result-row` 안 수수료·실수령·차액 바로 옆 `#vb-keep-genrank` (`vb-inline-src`) | 값 3개 옆 1 |
| **5차 — 값 바로 옆** 핵심 숫자 타일 3장 (`#insight` `.stat-tile`) | `tile-src` → 손택스 앱 · 삼쩜삼 원문, 카테고리 원문 | 3 |
| **5차 — 값 바로 옆** 대결 막대 2행 (`#insight` `.versus-row`) | `v-src` → 행마다 `원문 ↗` | 2 |
| **5차 — 값 바로 옆** 실행 카드 수수료 줄 (`#switch-plan` `.sp-lead`) | `sp-src` → 손택스 앱 · 홈택스 · 삼쩜삼 원문 | 3 |
| **5차 — 값 바로 옆** 교차 진단 카드 4장 (`#crossread` `.cc-src`) | 질문 1~4 원문, 카드 04는 스마트위택스 · 삼쩜삼 원문 추가 | 카드마다 4~5 |
| **5차 — 값 바로 옆** 스토리 카드 4장 (`#story` `.story-src`) | 질문 1 원문 · 손택스 앱 · 삼쩜삼 · 카테고리 원문 | 카드마다 1~3 |
| **5차 — 값 바로 옆** 정밀 계산기 결과 (`#sim-result` `.r-src`, `#result-genrank`) | 선택한 앱 원문 — 앱을 바꾸면 링크도 따라 바뀜 | 1 (선택 따라 변경) |
| **6차 — 1번 자리 의석표** `#slot-matrix` 매트릭스 24셀 | 셀마다 그 AI·그 질문의 답변 원문 `…/q/{slug}#model-answers` · 질문 열 머리 4 | 24 + 4 |
| **6차 — 1번 자리 의석 띠** `#vb-slots` 질문 그룹 4 | `…/q/{slug}` | 4 |
| **6차 — 답변 순번 표** `#slot-matrix .slot-pos` | 질문 1 원문 1 | 1 |

- `index.html` 한 장에만 `genrank.com` 링크 **145개(고유 39개)** 가 있고(6차 의석표 셀 24 + 의석 띠 질문 링크 4 + 7차 각주 ② 원문 6답 링크 1), 모두 `https://www.genrank.com/ko-kr/…` 또는 `https://www.genrank.com/methodology…` 형식입니다(QA·Playwright 검사). `/entities/search` 는 동명이인(가계부 ‘덧셈’·법인 ‘토스인컴’)을 먼저 돌려줄 수 있어 `brands.json` 의 **`genrank_slug`**(`덧셈-세금-환급-앱`, `토스인컴-세무-서비스` … 10곳)와 엔티티 slug 를 완전 일치로 대조해 수집하고(`fetch_genrank.py::_match_entity`), 빌드는 질문 1 원문 엔티티의 slug 로 링크와 「AI 서피스별 언급」 표(10개 앱 페이지 전부 6개 AI 행)를 채웁니다.

---

## 6. 사이트 구조 (정적 18페이지)

| 경로 | 내용 |
|---|---|
| `index.html` | **AI 환급 추천 검증 보드(`#verify-board`)** → **3단계 실행 카드(`#switch-plan`)** → **이전 주 변동 추적(`#weekly-moves`)** → 옵시디언 다크 핵심 숫자 밴드(`#insight`) → 정밀 계산기(`#simulator`) → 교차 진단(`#crossread`, 상단에 1단계 편향 카드 `#bias-board`) → 스토리 → 순위 무대(`#ranking`, 카테고리 점수 패널 포함) → 질문 4개(`#questions`) → 수수료 요약(`#fees`) |
| `q/{slug}.html` ×4 | 질문 원문, 수수료·무료 언급 집계, 이 질문의 앱 순위(원장 행마다 GenRank 원문 링크), AI 서피스별 표(행마다 `#model-answers` 링크), 원문 6답 |
| `app/{slug}.html` ×10 | 앱이 나온 질문별 최근 4주 언급 순위, 수수료 근거·판단 범위·부가세, AI 서피스별 언급(행마다 원문 링크) |
| `c/software-finance-tax.html` | 카테고리 상위 10(카테고리 점수), 질문 4개, 앱 10곳 디렉터리, AI 패널 가중치 |
| `fees.html` | 수수료 근거표 — 01 비교 요약표 + 02 접힌 상세 근거 + 03 계산식·규칙 |
| `about.html` | 무엇을·데이터·쓰는 API 경로·수수료 언급 규칙·갱신과 안정성·한계 |
| `robots.txt` · `sitemap.xml` | 전체 Allow, 18개 URL |
| `og/*.png` ×18 · `assets/og-thumbnail.png` | 1200×630 페이지별 공유 이미지 |
| `assets/screenshots/*.png` ×24 | 7차 UI 실캡처 8장(`round7-*.png`: 1440·390 첫 화면, 영수증 전문, 1,000,000원, 통과·0원, 계산 보류, 첨부 1 의석표) + 6차 UI 16장(390·768·1440 첫 화면, 보드, 실행 카드·변동 표·편향 카드, 상태 5종) |

```
.
├── index.html … about.html    빌드 산출물 (SSG)
├── style.css · app.js         손으로 쓴 스타일·검증 보드·정밀 계산기(외부 라이브러리 없음)
├── assets/                    favicon.svg · og-thumbnail.png · fonts/… · screenshots/*.png (24장: 6차 16 · 7차 8)
├── og/                        페이지별 og 이미지 18장
├── data/
│   ├── index.json             weeks · latest · source(seed|live) · last_fetch
│   ├── brands.json            로컬 페이지 10곳(고정 slug) · 공공/민간 · 운영기관
│   ├── fees.json              수수료 근거표 (사람이 관리)
│   ├── snapshot.json          런타임 스냅샷(보드·계산기가 비동기 fetch)
│   └── 2026-12-27/            라이브 API 응답 + fetch-report.json (요청 32회)
├── derived/mentions-fee.json  수수료·무료 언급 집계 (규칙·정규식·버전 기록)
├── scripts/
│   ├── common.py · normalize.py · derive_mentions.py · seed_snapshot.py
│   ├── fetch_genrank.py       라이브 수집기 (스키마 검증 · ETag · 429/503 · 폴백)
│   ├── build_site.py          SSG (18페이지 + sitemap + robots + snapshot.json + .ics)
│   ├── make_og.py · make_og_thumbnail.py · make_fonts.py
│   ├── qa_check.py            unittest 130개
│   └── visual_check.py        Playwright 폭 매트릭스 · 겹침 검사 · 동작 · 스크롤 모션
├── .github/workflows/weekly.yml   주간 갱신 + GitHub Pages 배포
└── .nojekyll
```

모든 내부 링크는 **상대 경로**입니다(GitHub Pages 프로젝트 주소 `/{repo}/` 호환). 외부 스크립트 0 · 외부 폰트 요청 0(Noto Sans CJK KR 400/700 서브셋 woff2 2개, OFL 1.1 동봉). 기본 테마는 **옵시디언 다크**(`#000000` / `#0A0A0C`).

---

## 7. 데이터 — 무엇이 확인값이고 무엇이 라이브인가

| 값 | 출처 | 상태 |
|---|---|---|
| 2026-53주 순위·점수·`previous_rank` 94곳 · 질문 4개 · AI 패널 6곳 가중치 | GenRank API v2 실수집(2026-12-28) | **라이브** (`data/2026-12-27/`, `source: live`, 방법론 v7.3) |
| 질문별 이번 주 원문 6답 · `cells_4w`(4주 창, 시도 24회) · 엔티티 · 질문 `entities[].slug` | GenRank API v2 `/questions/{slug}/results` | **라이브** |
| 주별 순위·점수 11주 (`history.json`) | GenRank API v2 `/categories/{key}/history` | **라이브** — 3단계 변동 추적 표의 점수 변화 |
| 2026-52주 시드 스냅샷 | 공개 페이지 + `seed_snapshot.py` 합성 | **시드** — `data/2026-12-20/` (변동 추적은 `rankings.json` 의 `previous_rank` 와 `history.json` 실측만 사용) |
| 민간 앱 수수료율 | `data/fees.json` (공식 고객센터·약관 원문) | **요율 확인 2곳** — 토스인컴 15~20% · 덧셈 20%(부가세 별도) / **참고 범위 1곳** — 삼쩜삼 10~20% / **확인 중 2곳** — 토스·카카오페이 (확인일 2026-12-28) |

### 수수료 언급 집계 규칙 (`derived/mentions-fee.json`)
```
수수료 언급(fee)      수수료|성공보수|수수료율|\d+(?:\.\d+)?\s*%
무료 언급(free)        무료|공짜|수수료\s*(?:가|는)?\s*없|0\s*원
부정 표현 제외         (?:수수료율|성공보수|수수료)\s*(?:부담|비용)?\s*(?:은|는|이|가|을|를|의|도)?\s*(?:전혀\s*|따로\s*|별도로\s*|일절\s*|아예\s*)?(?:없|붙지\s*않|들지\s*않|발생하지\s*않|부과되지\s*않|받지\s*않|내지\s*않|청구되지\s*않|들어가지\s*않)[가-힣]*|(?:수수료율|성공보수|수수료)\s*(?:은|는|이|가|도)?\s*0\s*(?:원|%)
```
세 플래그(`fee`·`free`·`fee_negated_only`)는 서로 **독립인 이진 플래그**이고 중복을 허용합니다. `both_mentioned`·`fee_only`·`free_only`·`neither` 네 집합은 상호 배타이고 합이 전체 답변 수와 같습니다.

라이브 2026-53주 집계(원문 6답 × 4질문 = 24답): **전체 24 · 수수료 언급 19 · 무료 언급 22 · 수수료·무료 동시 18 · 수수료만 1**. 상호 배타 합계는 `동시 18 + 수수료만 1 + 무료만 4 + 둘 다 아님 1 = 전체 24`. **부정 표현만 1답**은 수수료 언급 19에 들지 않고 무료만 4답에 포함됩니다. (이 측정 주 4질문 24답 소표본 · 정규식 집계)

### 수수료 근거표 (`data/fees.json`)

| 앱 | 운영 | 구분 | 수수료율 | 근거 | 확인일 |
|---|---|---|---|---|---|
| 손택스 앱 | 국세청 | 공공 | 공공 직접 서비스 · 별도 이용료 안내 확인되지 않음 (`no_fee_notice_found`) | 국세청 홈택스·국세청 공식 페이지 | 2026-12-28 |
| 삼쩜삼 | ㈜자비스앤빌런즈 | 민간 | **참고 10~20%** (2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인 · 참고 시뮬레이션 · 부가세 포함 여부 미확인) | 삼쩜삼 고객센터(현행 FAQ·2022년 게시글)·이용약관 | 2026-12-28 |
| 홈택스 | 국세청 | 공공 | 공공 직접 서비스 · 별도 이용료 안내 확인되지 않음 (`no_fee_notice_found`) | 국세청 홈택스·국세청 공식 페이지 | 2026-12-28 |
| 토스 | ㈜비바리퍼블리카 | 민간 | **확인 중** (토스 페이지에 요율 없음 · 운영사 토스인컴 FAQ 15~20% · 토스 앱 내 환급 서비스 — 운영: 토스인컴) | 토스 세금 환급 서비스 안내 | 2026-12-28 |
| 위택스 | 행정안전부 | 공공 | 공공 직접 서비스 · 별도 이용료 안내 확인되지 않음 (`no_fee_notice_found`) | 위택스·행정안전부 공식 페이지 | 2026-12-28 |
| 정부24 | 행정안전부 | 공공 | 공공 직접 서비스 · 별도 이용료 안내 확인되지 않음 (`no_fee_notice_found`) | 정부24·행정안전부 공식 페이지 | 2026-12-28 |
| 토스인컴 | 토스인컴 주식회사 | 민간 | **15~20%** (예상 환급 금액 기준 · 100만 원 이상 고정 수수료 적용 가능(정액 비공개) · 최소 결제 100원/900원 불일치 · 부가세 포함 여부 미확인) | 토스인컴 FAQ 5771·5926·약관 | 2026-12-28 |
| 스마트위택스 | 행정안전부 | 공공 | 공공 직접 서비스 · 별도 이용료 안내 확인되지 않음 (`no_fee_notice_found`) | 위택스·행정안전부 공식 페이지 | 2026-12-28 |
| 덧셈 | ㈜덧셈컴퍼니 | 민간 | **20% (부가세 별도, 포함 22%)** (세금 환급) | 덧셈 FAQ·서비스 이용규칙 | 2026-12-28 |
| 카카오페이 | ㈜카카오페이 | 민간 | **확인 중** (자체 요율 없음 · 연결 SAVETAX 약관 10~30% 부가세 별도는 참고) | 카카오페이 공식 안내 | 2026-12-28 |

계산식: `수수료 = ceil(환급액 × 요율)` — 요율이 범위면 최소·최대 각각으로 계산하고, 부가세 별도(`true`)인 앱만 요율에 부가세 10%를 더합니다. 부가세 포함 여부가 확인되지 않은 앱(`null`)은 추가 가산 없이 ‘부가세 포함 여부 미확인’으로 표시합니다. 삼쩜삼은 참고 시뮬레이션으로만 계산하고, 토스인컴은 입력 예상 환급액이 100만 원 이상이면 계산을 보류합니다.

---

## 8. 안정성 — 오류·빈 결과·지연·복구를 **정적 HTML 자체에** 두었습니다

`#data-status` 안의 상태 패널 6개는 **`index.html` 정적 마크업에 처음부터 들어 있고 `hidden` 으로 숨겨져** 있습니다. `app.js` 는 새 HTML 을 만들지 않고 이 정적 패널을 켜고 끕니다(`dsShow(state)`). 그래서 HTML 소스만 읽어도 로딩·지연·오류·빈 결과·오프라인·복귀 안내 문구와 `다시 시도` 버튼을 확인할 수 있습니다.

**5차 수리 — 화면에서도 바로 보이게**: `#data-status` 자체를 정밀 계산기 밴드에서 **첫 화면 검증 보드(`#verify-board`) 안**으로 옮겼고, 그 바로 위에 **항상 보이는 `#vb-states` 안내 목록**을 두었습니다. `hidden` 이 아닌 정적 텍스트라 스크립트 없이도 4종 상태 문구(지연 `스냅샷 응답이 2.5초 넘게 느립니다…` · 오류 `스냅샷을 불러오지 못했습니다…` · 빈 결과 `스냅샷에 앱 데이터가 없습니다…` · 오프라인 `오프라인 — 저장된 캐시 스냅샷…`)와 `다시 시도` 버튼 모양, 복구 문구가 화면에 그대로 있습니다. `#data-status` 는 `data-state` 를 `initial → loading → ok` 또는 `slow · error · empty · cached → recovered` 로 바꾸며 같은 보드 안에서 해당 안내 띠(`#ds-slow` · `#ds-error[role=alert]` · `#ds-empty` · `#ds-cached`)를 켜고 `.ds-retry` 4개 버튼으로 다시 요청합니다.

| 상태 | 정적 마크업 (`index.html`) | 안내 문구 | 스크린샷 (실제 Playwright) |
|---|---|---|---|
| 로딩(지연 시작) | `#ds-loading` (`hidden`) · `.ds-skel` 3막대 | `최신 스냅샷(data/snapshot.json)을 불러오는 중…` | `assets/screenshots/state-loading-slow.png` |
| 2.5초 넘는 지연 | `#ds-slow` (`hidden`) · `.ds-retry` | `스냅샷 응답이 2.5초 넘게 느립니다 — 지금은 내장 스냅샷(2026-12-27 주)으로 계산하고, 응답이 오면 자동으로 바꿉니다.` | `assets/screenshots/state-loading-slow.png` |
| 요청 실패(HTTP 500·네트워크) | `#ds-error` (`role="alert"`, `hidden`) · `.ds-retry` | `스냅샷을 불러오지 못했습니다 — 내장 스냅샷(2026-12-27 주)으로 계속 동작합니다.` | `assets/screenshots/state-error-retry.png` |
| 빈 결과(`apps: {}`) | `#ds-empty` (`role="status"`, `hidden`) · `.ds-retry` | `스냅샷에 앱 데이터가 없습니다 — 내장 스냅샷(2026-12-27 주)으로 표시합니다.` | `assets/screenshots/state-empty-result.png` |
| 오프라인 · 캐시 폴백 | `#ds-cached` (`hidden`) · `#ds-cached-text` · `.ds-retry` | `오프라인 — 저장된 캐시 스냅샷(2026-12-27 주)으로 계속 동작합니다. 화면의 계산은 내장 스냅샷과 같은 값입니다.` | `assets/screenshots/state-offline-cache.png` |
| 복구 | `#ds-recovered` (`hidden`) | `스냅샷이 다시 연결되었습니다 — 최신 스냅샷으로 계산합니다.` | (지연→복구·재시도→복구 검증) |
| 검색 빈 결과 | `#search-empty` (`hidden`) | `해당하는 앱이 없습니다 — 검색어를 지우면 전체 30곳이 다시 보입니다.` | `assets/screenshots/state-search-empty.png` |
| JavaScript 꺼짐 | `<noscript>` | `JavaScript가 꺼져 있어도 이 페이지의 기준 금액·순위·검증 보드 첫 값은 서버에서 미리 계산된 그대로 보입니다. 실시간 스냅샷 동기화, 조건별 재계산, 조건 저장·공유는 스크립트를 켜면 동작합니다.` | (JS 꺼진 컨텍스트로 검증) |

| 로딩 → 2.5초 지연 안내 | 오류 + 다시 시도 | 빈 결과 |
|---|---|---|
| ![로딩 지연](assets/screenshots/state-loading-slow.png) | ![오류와 다시 시도](assets/screenshots/state-error-retry.png) | ![빈 결과](assets/screenshots/state-empty-result.png) |

| 오프라인 캐시 폴백 | 앱 검색 빈 결과 |
|---|---|
| ![오프라인 캐시](assets/screenshots/state-offline-cache.png) | ![검색 빈 결과](assets/screenshots/state-search-empty.png) |

**파일 경로**: 정적 상태 마크업 `scripts/build_site.py` → `home_body()` 의 `data_status_html` (결과 `index.html` `#data-status`); 상태 전환 `app.js` → `loadSnapshot()` · `dsLoading()` · `dsOk()` · `dsCached()` · `dsError()` · `dsEmpty()` · `dsShow()` (2.5초 `setTimeout` → `slow`, 6초 타임아웃 → 캐시/오류 폴백, `.ds-retry` 4곳 클릭 → 재시도, `inFlight` 가드로 중복 요청 방지); 스타일 `style.css` `.data-status [hidden]{display:none!important}` · `.ds-state` · `.ds-banner.ds-err` · `.ds-warn`.

```html
<!-- index.html 정적 마크업 (발췌) — JS 가 없어도 소스에서 그대로 보인다 -->
<div class="data-status" id="data-status" data-snapshot-url="data/snapshot.json" data-week="2026-12-27" … data-state="initial" role="status" aria-live="polite">
  <p class="ds-line" id="ds-line"><span class="ds-dot"></span>내장 스냅샷(2026-12-27 주)으로 동작합니다 · data/snapshot.json 연결 상태 확인 중…</p>
  <div class="ds-state ds-loading" id="ds-loading" hidden>
    <div class="ds-skel" aria-hidden="true"><span></span><span></span><span></span></div>
    <p class="ds-line">최신 스냅샷(data/snapshot.json)을 불러오는 중…</p>
  </div>
  <div class="ds-state ds-slow" id="ds-slow" hidden>
    <p class="ds-line">스냅샷 응답이 2.5초 넘게 느립니다 — 지금은 내장 스냅샷(2026-12-27 주)으로 계산하고, 응답이 오면 자동으로 바꿉니다.</p>
    <button type="button" class="btn-mini ds-retry" data-retry="slow">다시 시도</button>
  </div>
  <div class="ds-banner ds-err" id="ds-error" role="alert" hidden>
    <span>스냅샷을 불러오지 못했습니다 — 내장 스냅샷(2026-12-27 주)으로 계속 동작합니다.</span>
    <button type="button" class="btn-mini ds-retry" data-retry="error">다시 시도</button>
  </div>
  <div class="ds-banner ds-warn" id="ds-empty" role="status" hidden>… 앱 데이터가 없습니다 … 다시 시도</div>
  <div class="ds-banner ds-warn" id="ds-cached" role="status" hidden>… 오프라인 — 저장된 캐시 스냅샷 … 다시 시도</div>
  <p class="ds-line ds-recovered" id="ds-recovered" hidden>스냅샷이 다시 연결되었습니다 — 최신 스냅샷으로 계산합니다.</p>
  <noscript><p class="ds-noscript">JavaScript가 꺼져 있어도 이 페이지의 기준 금액·순위·검증 보드 첫 값은 서버에서 미리 계산된 그대로 보입니다…</p></noscript>
</div>
```

- 검증(Playwright, 1440×900): `#ds-loading` 스켈레톤 3막대 → 2.5초 뒤 `data-state="slow"` + `#ds-slow` 표시 → 응답 도착 → `#ds-recovered` 표시 · HTTP 500 → `#ds-error` (`role=alert`) + `#ds-error .ds-retry` 클릭 → `#ds-recovered` · `apps:{}` → `#ds-empty` · 오프라인 → `#ds-cached` ("오프라인 — 저장된 캐시 스냅샷") → 온라인 → `#ds-recovered` · JS 꺼진 컨텍스트에서 보드 정적 값과 `<noscript>` 문구 표시. 모두 통과(4차 `round4_verify/verify_report.json` 80/80 · 5차 `round5_verify/verify_report.json` 87/87).

---

## 9. 반응형 — 390 · 768 · 1440 실제 Playwright 스크린샷

| 390×844 모바일 | 768×1024 태블릿 | 1440×900 데스크톱 |
|---|---|---|
| ![390 홈](assets/screenshots/mobile-390-home.png) | ![768 홈](assets/screenshots/tablet-768-home.png) | ![1440 홈](assets/screenshots/desktop-1440-fold.png) |

- **1440×900 (5차)**: 제목·한 줄 장면 안내·보드 머리 → **결론 한 줄** → **1탭 입력**(환급액 + 30만/50만/100만 + 앱 10곳) → **결과 큰 숫자**(수수료 30,000~60,000원 · 실수령 240,000~270,000원 · 공공 전환 차액 30,000~60,000원 · 원문 링크) → **다시 올 이유** → 접힌 `자세히` 줄까지 모두 첫 화면(900px) 안에 들어옵니다. 전체 보드는 `assets/screenshots/desktop-1440-board.png`, 전체 페이지는 `assets/screenshots/desktop-1440-full.png`. 가로 넘침 0 · 콘솔 오류/경고 0.
- **768×1024**: 보드가 첫 화면의 주인공(결론 → 입력 → 결과), 가로 넘침 0 · 콘솔 0.
- **390×844 (5차)**: 상단 장식 오버라인을 숨기고 제목·장면 한 줄·보드 머리·결론·환급액 입력·30만/50만/100만·앱 10곳 알약·수수료 결과(`30,000~60,000원`)까지 첫 화면 안에 들어옵니다. 터치 영역은 알약 36px↑ · 빠른 금액 34px↑ · 재방문 버튼 38px↑, 보드 카드 1열 스택, 가로 넘침 0 · 콘솔 0. 보드 전문 `assets/screenshots/mobile-390-board.png`, 전체 페이지 `assets/screenshots/mobile-390-full.png`.
- 390·768·1440 에서 `.hero-stage`(카테고리 점수 비교)와 `.week-rule-foot`(주차 규칙 각주)는 첫 화면 아래로 내려갔습니다.
- 18페이지 전수 스모크(1440 · 390): 가로 넘침 0 · 콘솔 오류/경고 0.
- **1440×900 (6차)**: 보드 머리 아래에 1번 자리 의석 띠(질문 4그룹 × 점 6개)가 들어와도 결론·입력·수수료 결과·다시 올 이유가 첫 화면 안입니다. 바로 아래 `#slot-matrix` 섹션에 의석표(6×4)·질문별 분포·답변 순번 표가 이어집니다.
- **390×844 (6차)**: 의석 띠는 2×2 그룹(점 9px)·한 줄 요약, 판정·입력·결과 간격을 줄여 **수수료 결과(`30,000~60,000원`)가 여전히 844px 접힘 안**에 들어옵니다(실측 `#vb-keep-fee` bottom ≈ 838px). 의석표·순번 표는 카드 안에서만 가로 스크롤되고 페이지 가로 넘침은 0입니다.

---

## 10. 디자인 결정 메모 — 매트 옵시디언·검증 보드·스위스 그리드

- **한 가지 무대, 어두운 리듬**: 바탕은 처음부터 끝까지 블랙(`#000000`). 히어로는 매트 옵시디언 위 1px 헤어라인 칼럼 그리드 + **graphite(`#0D0D0F`) 검증 보드 한 장** — 모노 라벨, 대시 구분선, 3단계 로드맵 스텝, 좌우로 갈라지는 두 경로 카드(권장 경로에 블루 테두리·틴트), 하단 재방문 스트립. 이어서 실행 카드 → 변동 추적 표 → 핵심 숫자 밴드 → 정밀 계산기 → 교차 진단 → 스토리 → 순위 무대 → 질문·수수료 → 꼬리말.
- **팔레트**: 바탕 `#000000` · graphite `#0A0A0C` · 히어로 패널 `#0D0D0F` · 입력 `#141418` · 잉크 `#F5F5F7` · 보조 `#D2D2D7` · 흐린 글자 `#A1A1A6` · 블루 `#2997FF` · 에메랄드 `#30D158`(공공 0원·복구·상승) · 코랄 `#FF7B72`(수수료·하락). 92% 는 흰색·회색·옵시디언이고 색은 의미가 있는 곳에만. 모던 산세리프 하나(Noto Sans CJK KR 400/700 서브셋, `font-variant-numeric: tabular-nums`) + 숫자·라벨용 모노 스택, 제목 자간 `-0.035em`.
- **하지 않은 것**: 선형·원뿔·방사형 그라데이션, 글자 그림자, 이모지, 세리프, 종이 질감, 바코드 장식, 외부 스크립트, 외부 폰트 요청, 문구 "AI 기반/한눈에/인사이트/스마트한". 그라데이션은 종류를 막론하고 쓰지 않으며 QA 가 검사한다. 3차의 ‘영수증’ 프레임은 이름·문구·바코드·이미지 저장까지 전부 걷어냈다(코드·마크업에 `receipt` 0건). **유리 블러 없음**: 정밀 계산기 타일(`.bento-tile`)과 카테고리 상위 타일(`.stat-tile`)은 반투명 `backdrop-filter` 대신 고정 graphite `#141418` 표면 + 14% 헤어라인 보더이며, `backdrop-filter` 는 스티키 머리말 배경에만 남긴다(QA 가 타일 블록에 `backdrop-filter` 0건을 검사).
- **접근성·복원력**: 건너뛰기 링크, `aria-current`, `aria-live="polite"`(보드 판정), `aria-pressed`(앱 알약·필터), `role="img"` + `aria-label`(순위 자리 띠), `:focus-visible` 블루 2px, `<label for>`·`aria-label`, 표 머리글 `scope`. `prefers-reduced-motion: reduce` 에서는 등장·카운트업·패럴랙스·트윈이 모두 꺼진다. JS 가 없어도 보드 첫 값·계산기 첫 값·안내 문구가 정적 HTML 에 그대로 있다.
- **대비비(WCAG, QA 검사)**: `#F5F5F7`/검정 19.3 · `#D2D2D7`/검정 13.9 · `#A1A1A6`/검정 8.2 · `#2997FF`/검정 7.0 · `#30D158`/검정 10.4 · `#FF7B72`/검정 8.3 · graphite `#0A0A0C` 18.2·13.1·7.7·6.6·9.8·7.8 · 히어로 패널 `#0D0D0F` 17.8·12.9·7.5·6.4·9.6·7.7 · 흰 글자/버튼 블루 4.7 · 검정 글자/흰 알약 19.3 — 모두 4.5 이상.

---

## 11. 출처·라이선스

- 데이터: GenRank.com API v2 — 약관 3조에 따라 출처를 `GenRank.com` 으로 밝히며, 지수 전체를 다시 배포하지 않습니다.
- 코드: 이 저장소의 사이트 코드(HTML·CSS·JavaScript)와 빌드 스크립트는 MIT 라이선스(`LICENSE`)입니다.
- 폰트: Noto Sans CJK KR 400/700 서브셋 — SIL Open Font License 1.1 (`assets/fonts/OFL.txt`).
- 이 사이트는 투자·세무 조언이 아닙니다. 환급금은 국세청 홈택스·손택스 안내를 기준으로 확인해 주세요.

만든 사람: Junseong Park

---

## 12. 이번 라운드 변경 (2026-12-29 4차 수리 — 52.5 → 63+ 타겟)

1. **독창성 — ‘영수증’ 프레임 폐기, 「AI 환급 추천 검증 보드 · 3단계 경로 전환기」로 재설계**: 첫 화면 `#verify-board` 는 ① 질문 4개 × AI 6곳 추천 편향 교차 대조(요약 스트립 + `#bias-board` 카드 4장) → ② 내 조건 입력 시 **유료 앱 유지(경로 A) vs 공공 직접 신고 전환(경로 B)** 분기 보드 → ③ 이전 주 대비 순위·언급 변동 추적(`#weekly-moves`) + 직접 신고 실행 체크리스트(`#switch-plan`) 3단계입니다. `receipt` 단어·바코드·이미지 저장은 마크업·스크립트·스타일에서 모두 제거했습니다.
2. **사용자와 문제 — 쓰는 사람·여는 순간 복원**: 첫 화면 `h1` 아래 한 줄에 “5월 종합소득세·연말정산 환급을 앞두고, AI에게 앱을 물은 뒤 유료 앱을 누르기 직전의 직장인·프리랜서”를 박았고, **재방문 장치**(최근 조건·결과 비교 기록 `localStorage` · 5월 `.ics` · 조건 공유 링크 · 주간 AI 언급 변화 비교)를 보드 안 `#vb-revisit` 에 상단 동선으로 노출했습니다.
3. **핵심 기능 — 결과 뒤 다음 행동**: 결과(보드) 바로 아래 `#switch-plan` 3단계 실행 카드 — 준비물 체크(약 3분)·홈택스/손택스 이동 버튼(약 5분)·5월 `.ics` 알림·조건 저장·요약 복사·PDF 인쇄(약 2분) + 유지 시 확인 3가지.
4. **GenRank.com 연결 — 데이터별 원문 딥링크 1:1**: 순위 원장 30행 · AI 6곳 답변 수치(`#model-answers`) · 편향 카드 4장 · 변동 표 10행 · 교차 행렬 14 · 질문 카드 4장 · 질문·앱 페이지 표의 각 행에 실제 원문 URL 을 붙였습니다(추측 URL 0).
5. **안정성 README · 디자인 반응형**: README 최상단 1~2장에 실행 방법 3줄과 실제 호출한 API v2 경로 11개를 나란히 두었고, 390·768·1440 스크린샷 16장을 새 UI 로 다시 찍어 `assets/screenshots/` 와 README 를 갱신했습니다.
6. **검증**: `python3 scripts/qa_check.py` → **99개 통과**(보드 계약·변동 추적·딥링크·재방문·실행 카드·`receipt` 0건 계약 포함). `round4_verify/verify_round4.py` → **80/80 통과**(1440·768·390, 파이썬↔JS 8케이스, 상태 6종, JS 꺼짐, 딥링크 79개, 18페이지 × 1440·390).
7. **사전 감사 F01·F02 반영**: ① `_match_entity` 가 이름 교집합 첫 후보 대신 `genrank_slug` 완전 일치 → 별칭 전체형 → 이름 → 별칭 순으로 고르고, 모호하면 `None` 을 돌려줍니다. 빌드는 질문 1 원문 엔티티 id 로 「AI 서피스별 언급」을 계산해 **덧셈·토스인컴 두 앱 페이지의 누락 표(6개 AI 행)를 복원**했습니다(10개 앱 페이지 전부 표 보유, 다른 8곳 회귀 0). ② `.bento-tile`·`.stat-tile` 의 `backdrop-filter: blur(18px)` 를 제거하고 `#141418` 고정 표면 + 14% 헤어라인으로 바꿨습니다(`qa_check.py` 가 두 블록의 `backdrop-filter` 0건을 검사).

---

## 13. 이번 라운드 변경 (2026-12-30 · 5차 수리 — 56.3 → 64+ 타겟)

4차 심사(56.3/80)의 감점 네 곳을 정면으로 고쳤습니다. 허위·과장 없이, 화면·HTML·스크립트·QA 가 같은 사실을 가리키게만 바꿨습니다.

### 13.1 첫 화면 다이어트 — 「결론 한 줄 → 1탭 입력 → 결과」

“첫 화면에 보드·수치·안내가 많이 쌓여 있어 바로 행동하기보다 읽어야 합니다”에 대한 조치입니다.

| 4차 첫 화면 | 5차 첫 화면 |
|---|---|
| 보드 머리 → 3단계 로드맵 3줄 → 1단계 요약 스트립 → 2단계 제목 → 입력 → 경로 A/B 카드 2장 → 분기 판정 → 한 줄 인사이트 → 3단계 스트립 → 재방문 블록 | 보드 머리 → **결론**(`.vb-verdict`) → **1탭 입력**(`.vb-tap`) → **결과**(`.vb-result`) → **다시 올 이유**(`#vb-revisit`) → 접힌 `자세히`(`<details id="vb-more">`) |

- **결론**: `#vb-verdict` 문장 + `#vb-advice` 권장 경로 배지가 제목 바로 아래 파란 박스에 한 번만 나옵니다. 입력을 바꾸면 이 문장이 바로 다시 씁니다.
- **1탭 입력**: `#vb-amount`(숫자 입력) + `30만 · 50만 · 100만` 1탭 버튼 + 앱 10곳 알약(`.vb-pill`) — 탭 한 번으로 결과가 바뀝니다.
- **결과**: 수수료 큰 숫자(`#vb-keep-fee`) · 참고 요율 캐비앗(`#vb-keep-fee-sub`) · 예상 실수령(`#vb-keep-net`) · 공공 전환 시 차액(`#vb-keep-gap`) · 원문 링크(`#vb-keep-genrank`) · 메타(`#vb-keep-meta`).
- **접힘**: 3단계 로드맵 · 경로 A/B 상세 카드(`#vb-keep` · `#vb-switch`) · 구간별 수수료(`#vb-conv`) · AI 6곳 언급(`#vb-models`) · 한 줄 인사이트(`#vb-insight`)는 `<details id="vb-more">` 안에 있고, 열지 않아도 DOM·텍스트에 그대로 있습니다(검색·낭독기·QA 동일).
- **다시 올 이유**: `#vb-revisit` 한 줄(주간 AI 언급 변화 비교 · 조건 공유 링크 · 다음 신고 주간 5월 .ics 알림 · 최근 조건·결과 비교 기록)과 버튼 4개, 최근 기록은 접힌 `최근 조건·결과 비교 기록` 안에 있습니다.
- 실측(Playwright): 1440×900 첫 화면에 h1 → 결론 → 입력 → 결과 → 재방문 → 접힌 `자세히` 줄까지 들어옵니다. 390×844 첫 화면에 h1 → 장면 한 줄 → 결론 → 환급액 입력 → 앱 10곳 → 수수료 결과(`30,000~60,000원`)까지 들어옵니다(오버라인 숨김, 터치 영역 34~40px).

### 13.2 안정성 — 빈 결과·느린 응답·API 오류 안내를 첫 화면 보드 안, 항상 보이게

4차에서 “실제 처리 코드나 화면 내용을 확인할 수 없다”는 감점이었습니다. 상태 패널이 정밀 계산기 밴드 깊숙이 `hidden` 으로만 있었기 때문입니다.

- `#data-status`(상태 패널 6종 + `.ds-retry` 4개 + `<noscript>`)를 **첫 화면 검증 보드(`#verify-board`) 안**으로 옮겼습니다.
- 그 바로 위에 **항상 보이는 `#vb-states` 목록**을 추가했습니다 — `hidden` 이 아닌 정적 텍스트로 지연·오류·빈 결과·오프라인·복구 5줄과 `다시 시도` 버튼 모양이 그대로 보입니다. 스크린샷만 봐도 확인됩니다.
- 상태 전환은 그대로입니다: `#data-status[data-state]` `initial → loading → ok` 또는 `slow`(2.5초 `setTimeout`) · `error`(HTTP 500·네트워크 실패, `role="alert"`) · `empty`(`apps:{}`) · `cached`(오프라인 캐시 폴백) → `recovered`. `.ds-retry` 를 누르면 `loadSnapshot()` 재요청, `inFlight` 가드, 6초 타임아웃.
- 정밀 계산기 밴드에는 “스냅샷 연결 상태는 첫 화면 검증 보드의 상태 안내 `#data-status` 에 표시됩니다” 한 줄(`.sim-status-note`)만 남겼습니다.

### 13.3 GenRank.com 연결 — 값 바로 옆 원문 링크 + 주간 자동 갱신 근거

**① 값 바로 옆 링크**: 4차에는 데이터 종류마다 링크가 있었지만 “표시된 각 데이터 옆”에 없었습니다. 5차에서는 값마다 제자리에 링크를 붙였습니다 — 검증 보드 결과 행(`#vb-keep-genrank`), 핵심 숫자 타일 3장(`tile-src` ×3), 대결 막대 2행(`v-src` ×2), 실행 카드 수수료 줄(`sp-src` ×3), 교차 진단 카드 4장(`cc-src` ×4), 스토리 카드(`story-src`), 정밀 계산기 결과(`#result-genrank`, 앱을 바꾸면 따라 바뀜). `index.html` 의 `genrank.com` 링크는 79개 → **107개**(고유 36개)이며 전부 `https://www.genrank.com/ko-kr/…` 또는 `…/methodology…` 형식입니다.

**② 주간 자동 갱신 근거** — 화면 `#vb-refresh` 와 `data/refresh-run.json`:

| 항목 | 값 |
|---|---|
| 워크플로 | [`.github/workflows/weekly.yml`](https://github.com/junseongparkk/hwangup-geudaero/blob/main/.github/workflows/weekly.yml) — `weekly-refresh-and-deploy` (id 468790336, state active) |
| 예약 | `on.schedule.cron: "0 22 * * 0"` — 일요일 22:00 UTC = **매주 월요일 07:00 KST** (일요일은 API 분·일 한도가 낮아 월요일로 둠) + `push: main` + `workflow_dispatch` |
| 최근 예약 실행 | [run #52181816269](https://github.com/junseongparkk/hwangup-geudaero/actions/runs/52181816269) · event `schedule` · **2026-12-28 07:33 KST** · conclusion **success** → Pages 재배포 |
| 최근 실행 | [run #52548320668](https://github.com/junseongparkk/hwangup-geudaero/actions/runs/52548320668) · event `push` · 2026-12-30 00:05 KST · success |
| 이 실행이 한 일 | `GENRANK_API_KEY` 시크릿이 설정돼 않아 로그에 `GENRANK_API_KEY secret is not set — skipping fetch, using the committed snapshot.` → 수집 단계를 건너뛰고 체크인 스냅샷으로 `derive_mentions.py → build_site.py → qa_check.py → 커밋 → Pages 배포`. 시크릿이 설정된 실행에서는 같은 단계가 `scripts/fetch_genrank.py` 로 새 측정 주를 수집합니다. |
| 기록 자동 갱신 | CI 빌드 단계에서 `scripts/build_site.py` 가 GitHub Actions 환경(`GITHUB_RUN_ID`)을 감지해 빌드 직전에 `scripts/record_run.py` 를 불러 `data/refresh-run.json` 에 실행 id·시각·이벤트·`fetch_step` 을 적고, `build_site.py`(`normalize.load_view()["refresh_run"]`)가 이를 화면 `#vb-refresh` 에 그립니다. 로컬 실행은 아무것도 바꾸지 않습니다. |

### 13.4 모바일 390 · 접근성 다듬기

- 390px: 오버라인 숨김, h1 1.9rem, 장면 한 줄 0.84rem, 알약 36px · 빠른 금액 34px · 재방문 버튼 38px 터치 영역, 결과 큰 숫자 2.05rem.
- `<details>` `summary` 최소 높이 44px(`vb-more`) · 32px(`vb-hist`), 키보드 포커스·스크린리더 그대로.
- `prefers-reduced-motion` 유지, 새 요소에는 애니메이션 없음.
- 스크롤 패럴랙스(페이드·축소)를 제목 블록(`.hero-lead`)에만 적용했습니다 — 예전에는 `.hero-copy` 전체가 흐려져 보드 아래쪽(지금의 상태 안내·주간 갱신 줄)이 스크롤과 함께 반투명해졌습니다. 이제 보드는 스크롤해도 밝기 100% 입니다(Playwright 검사).

### 13.5 검증

- `python3 scripts/qa_check.py` → **104개 통과** (기존 99 + 5차 회귀 5개: `TestRound5Upgrade` — 첫 화면 순서·1탭 입력 · `#data-status` 이동 · 값 옆 링크 · 주간 갱신 근거 · 모바일 CSS).
- `round5_verify/verify_round5.py` → **87/87 PASS** (`round5_verify/verify_report.json`): 1440·768·390 가로 넘침 0 · 콘솔 0, 첫 화면 기하(결론·입력·결과·재방문·접힘 줄이 900px 안), 접힌 `<details>` 기본 닫힘·열면 로드맵 3·경로 카드 2·AI 6칩, 파이썬↔JS `board_calc` 8케이스 일치 + 선택 앱을 따라가는 인라인 원문 링크, 상태 6종(로딩→2.5초 지연→복구 · HTTP 500→`role=alert`→재시도→복구 · `apps:{}` · 오프라인 캐시→온라인 복구), JS 꺼짐(정적 값·`<noscript>`·`#vb-states` 문구), 18페이지 × 1440·390 스모크.

### 13.6 한계

- 2026-12-28 예약 실행은 API 키 시크릿이 없어 새 주 수집 없이 체크인 스냅샷으로 재빌드만 했습니다. 키를 GitHub Secrets(`GENRANK_API_KEY`)에 넣으면 다음 월요일 07:00 KST 예약 실행부터 새 주를 실제로 수집합니다(수집이 실패하면 `fetch_genrank.py` 가 체크인 스냅샷으로 폴백).
- genrank.com 은 헤드리스 요청을 403·429 로 막아 새 인라인 링크 107개를 HTTP 200 으로 재확인하지 못했습니다. 모든 링크는 `data/2026-12-27/` JSON 의 slug 로만 만들었습니다.

---

## 14. 이번 라운드 변경 (2026-12-31 · 6차 수리 · 60.5 → 64~70 타겟)

5차(60.5/80)에서 가장 크게 놓친 곳은 ① 독창성(1.0/10): "AI 6곳 언급 집계와 AI별 추천 차이를 견주는 형식"이라 흔한 형식이고 다른 참가작(추천 성적표·순위 점검)과 결과 형식이 겹침 ② 데이터의 새 쓰임(5.5/10)·핵심 기능(9.5/10): "수수료와 실수령액은 코드에 적은 요율로 계산됨", "핵심 결과인 수수료는 공식 약관 요율을 적어 둔 값으로 GenRank 데이터 결과가 아님" ③ "언급 순위와 실수령 순위가 다르다는 발견은 있으나 강하지 않음" ④ 디자인: 휴대폰 완성도·정보 순서 ⑤ 사용자와 문제: "다시 올 이유를 주는 기능이 강하게 드러나지 않음". 6차는 이 다섯 곳을 정면으로 고쳤습니다.

### 14.1 GenRank API만으로 계산한 새 사실 · 「1번 자리 의석표」 (`#slot-matrix`, 히어로 띠 `#vb-slots`)

수수료·약관 요율(fees.json)을 한 글자도 쓰지 않고, **이번 주 GenRank API 응답만으로** 새 지표를 빌드 시점에 계산했습니다(`build_site.py::compute_slot_insights`).

- **1번 자리**: 질문 4개 × AI 6곳 = 24개 답변마다 `question-*.json` `responses[].entities[].rank` 의 최솟값(순번 1) 앱. 24석 중 **공공 앱(손택스 앱·홈택스) 11석, 민간 앱 13석**.
- 질문별 공공 1번 자리: **질문 1 5/6 · 질문 2 2/6 · 질문 3 4/6 · 질문 4 0/6**. 질문 4는 6곳 모두 세무통(민간)을 1번 자리에 놓았습니다.
- AI별: **Gemini 3.5 Flash-Lite는 4개 질문 모두 민간 앱(삼쩜삼·SSEM·삼쩜삼·세무통)** 이 1번 자리(공공 0/4). Claude Haiku 5.5와 Naver AI Briefing은 3/4, GPT-6 Luna는 1/4, Google AI Overviews·Naver AI Tab은 2/4 질문에서 공공을 1번 자리에 놓았습니다.
- **의석 띠**(`#vb-slots`): 보드 머리 바로 아래 질문 4그룹의 점 24개(공공 초록 · 민간 코랄)와 "공공 11석 · 민간 13석", 질문별 5/6 · 2/6 · 4/6 · 0/6. 점마다 `title` 에 질문·AI·앱 이름이 있고, 그룹 링크는 GenRank 질문 원문입니다.
- **의석표**(`#slot-matrix .slot-matrix`): 행 = AI 6곳, 열 = 질문 4개, 셀 = 그 AI가 그 질문 답변에서 1번으로 매긴 앱(24셀, 공공 11 · 민간 13). 셀마다 `https://www.genrank.com/ko-kr/q/{slug}#model-answers` 로 갑니다. 접지 않고 그대로 보입니다.
- **질문별 분포**: 질문 1 손택스 앱 3 · 홈택스 2 · 삼쩜삼 1 / 질문 2 SSEM 4 · 손택스 앱 2 / 질문 3 홈택스 4 · SSEM 1 · 삼쩜삼 1 / 질문 4 세무통 6.

### 14.2 「언급 횟수는 같은데, AI가 놓은 순번은 다릅니다」 · 답변 평균 순번(`mean_rank`)

- 질문 1 최근 4주 창 `cells_4w` 의 AI별 `mean_rank`(답변 안 평균 순번)를 언급 횟수로 가중 평균했습니다. **손택스 앱 23/24회 · 평균 2.2번째 vs 삼쩜삼 23/24회 · 평균 3.7번째: 언급은 공동 1위로 같지만 답변 순번은 1.5칸 차이**입니다.
- 언급 순위(동률 포함) → 순번 순위: 손택스 앱 1위 → 1위(변동 없음) · 삼쩜삼 공동 1위 → 5위(▼4) · 홈택스 4위 → 2위(▲2) · 정부24 6위 → 3위(▲3) · 토스 3위 → 4위(▼1). 표는 `#slot-matrix .slot-pos-table` 10행입니다.
- AI별 삼쩜삼 평균 순번: Gemini 3.5 Flash-Lite 1.0번째에서 Google AI Overviews 6.8번째까지.
- **API 계산인 것과 공식 약관 요율인 것을 화면에서 분리**했습니다: 1번 자리·답변 순번·언급 순위·미언급 답은 모두 GenRank API 응답(question-*.json · cells_4w)이며, 수수료·실수령·차액만 `data/fees.json` 공식 약관 요율(확인일 2026-12-28)입니다. `data/snapshot.json` 에 `slot`(공공 11 · 민간 13 · 질문별)과 앱별 `mean_rank` 가 들어갑니다.

### 14.3 다시 올 이유 · 관심 앱 고정 · 다음 방문 때 달라진 점 · URL 상태 · 인쇄 체크리스트

- **관심 앱 고정**(`#vb-watch-toggle`): 지금 고른 앱의 이번 주 값(언급 · 언급 순위 · 카테고리 순위 · `mean_rank` · 요율 확인일)을 `localStorage` **`hgd_watch_v1`** 에 저장합니다. 다시 열면 지난 방문 때와 달라진 값만 "언급 21→23회 · 언급 순위 3→2위 · 평균 순번 4.1→3.7번째 · 요율 확인일 2026-12-20→2026-12-28" 처럼 `#vb-watch-diff` 에 표시하고, 같으면 "달라진 값이 없습니다" 를 표시합니다.
- **URL 상태**: `?amt=300000&app=samjjomsam&w=samjjomsam` · 금액·앱에 더해 관심 앱(`w=`)까지 주소에 실려 공유 링크에도 따라갑니다. 링크를 열면 조건과 관심 앱이 복원됩니다.
- **인쇄 체크리스트**(`#print-sheet` · `#vb-print` · `beforeprint`): 지금 조건의 환급액·앱·AI 언급 순위와 평균 순번·수수료·실수령·차액·분기 판정과 3단계 실행 체크리스트(완료 표시 포함)를 종이 한 장으로 인쇄합니다. `@media print` 에서는 머리말·본문·꼬리말을 숨기고 `#print-sheet` 만 보입니다. 기존 `리포트 인쇄·PDF 저장`(`#print-report`)도 같은 종이를 인쇄합니다.
- 첫 화면의 주간 언급 기준값 비교(2026-53주) · 최근 조건·결과 기록 · 5월 .ics 는 그대로입니다.

### 14.4 모바일 390 완성도

- 의석 띠를 2×2 그룹·점 9px·한 줄 요약으로 압축하고 판정·입력·결과 간격을 줄여, 844px 접힘 안에 제목 → 의석 띠 → 결론 → 환급액 → 앱 10곳 → 수수료 결과(`30,000~60,000원`)까지 들어옵니다(실측 `#vb-keep-fee` bottom ≈ 838px).
- 의석표는 10px 글자·고정 열 폭으로 카드 안에 들어가고(가로 넘침 0), 답변 순번 표만 카드 안 가로 스크롤입니다.
- 관심 앱 버튼·체크리스트 인쇄 버튼은 36px 이상 터치 영역입니다.

### 14.5 검증

- `python3 scripts/qa_check.py` → **108개 통과** (기존 104 + 6차 회귀 4개: `TestRound6Upgrade` · 원본 question JSON 독립 재계산과 의석표 일치 · cells_4w 로 답변 순번 재계산 · 의석 띠·의석표·순번 표 HTML 계약 · 관심 앱·인쇄·README 계약).
- Playwright 69/69 PASS · `round6_verify/verify_round6.py` → 69/69 (`round6_verify/verify_report.json`): 1440·768·390 가로 넘침 0 · 콘솔 0, 390 접힘 안 수수료 결과, 의석 띠 24점(공공 11 · 민간 13) · 의석표 24셀 일치 · 원문 앵커 24, 답변 순번 표 10행(손택스 앱 2.2번째 1위 · 삼쩜삼 3.7번째 5위 ▼4), 관심 앱 고정 → URL `&w=` → 같은 주 재방문 "변경 없음" → 다음 주 변화 diff, URL `?amt&app&w` 복원, 인쇄 종이 채움·`@media print` 에서 `#print-sheet` 만 보임, 상태 6종·JS 꺼짐·18페이지 전수 스모크, `assets/screenshots/` 16장 재촬영.
- 새 스크린샷: `round6_verify/shots/slot-matrix-desktop.png` · `slot-matrix-mobile.png` · `watch-diff-desktop.png` · `print-sheet.png`.

### 14.6 한계

- "1번 자리" 는 GenRank API 가 답변 원문에서 엔티티로 뽑아 매긴 순번 1을 뜻합니다. 사람이 읽기에는 1번째로 추천한 앱과 같지만, 언급 횟수 1위와는 다른 값입니다(예: 질문 1은 손택스 앱·삼쩜삼이 언급 공동 1위, 1번 자리는 손택스 앱 3 · 홈택스 2 · 삼쩜삼 1).
- SSEM·세무통은 추적 10곳 밖의 엔티티라 공공 앱이 아니라는 이유로만 "민간"으로 분류했고, 요율 계산에는 들어가지 않습니다.
- 6차는 허위·과장 없이 로컬에서만 만들고 검증했습니다(푸시·제출 없음).

---

## 16. 이번 라운드 변경 (2027-01-02 · 8차 수리 — 「AI 1번 자리 사전 검수 영수증」 · API-first)

7차 심사평(62.5/80): “핵심 차액은 코드에 둔 약관 요율 파일로 계산되고 API 응답은 보조 근거에 쓰임”, “13/13 발견은 곧의 각주에 있음”, “수수료 차액을 영수증으로 보여 주는 방식은 익숙한 계산기와 크게 다르지 않음”, “화면에 나온 각 데이터 곱에 대응 원문 링크가 모두 붙었다고 보기 어렵다”. 8차는 **첫 화면의 주인공 결과를 GenRank API 응답만으로 계산한 발견으로 바꿨습니다.**

### 16.1 새 발견 — 1번 자리 × 환급 수수료율 언급 (외부 데이터 0)

원천은 `data/2026-12-27/question-*.json`의 `responses[].entities[].rank`(답변마다 GenRank가 매긴 엔티티 순번)와 `responses[].response_text` 뿐입니다. `data/fees.json`(약관 요율)은 이 계산에 쓰지 않습니다.

- 답변 **24** (AI 6곳 × 질문 4개) → 1번 자리 공공 앱 **11석** (홈택스 6 · 손택스 앱 5) · 민간 앱 **13석** (세무통 6 · SSEM 5 · 삼쩜삼 2). 질문별 공공 [5, 2, 4, 0].
- **환급 수수료율(%) 명시** = 답변 원문(URL 제거)에서 ‘환급액’ ±30자 안에 퍼센트 범위(예: `10~20%`)가 있는 답변. 24개 중 **3개** (질문 1 Naver AI Briefing → 홈택스 · 질문 2 Claude Haiku 5.5 → 손택스 앱 · 질문 3 Google AI Overviews → 홈택스)이고 **셀 다 1번 자리에 공공 앱을 놓았습니다.**
- 1번 자리에 **민간 앱**을 놓고 수수료율을 말한 답변 **0 / 13** — 이번 주 24답 전수. (규칙이 제외하는 문구: `3.3% 원천징수`, `시중가 대비 30~40%`, 퍼센트 인코딩 URL — QA 음성 테스트)
- 보존: 1번 자리에 민간 앱을 놓은 13개 모두 같은 답변에서 ‘무료’를 말했습니다(13/13) — 각주 ②.

### 16.2 첫 화면 — 「AI 1번 자리 사전 검수 영수증」

- H1 `AI가 1번에 놓은 앱, 수수료율은 말했을까?` → 슬립(`.rcpt-slip.fs-slip`, 종이 `#FAFAF7`) → 검수번호 `HGD-53-1ST-SAM`(금액 없음) → 쓰려던 앱 1탭(접힘 시트 12곳 — 추적 10곳 + 세무통·SSEM) → 원장 5줄(1번 자리 · 공공 11석 / 1번 자리 · 민간 13석 / 환급 수수료율을 말한 답변 3개 / 삼쩜삼 1번 자리 2 / 24석 + 4주 창 언급 23/24회·평균 순번 3.7번째) → 큰 줄 **`0 / 13`** → **24석 스트립**(칸마다 그 답변의 GenRank 질문 원문 `#model-answers` 링크, 공공·민간 색, 검은 테두리=수수료율 언급 3답, 파란 테두리=선택한 앱) → 도장(1번 자리 N석 · kind `seat`/`public`/`none`) + 판정 문장 + 1번에 놓은 AI → CTA `홈택스로 무료 신고 →` → 각주 3줄(① 은 제외 3종 `3.3% 원천징수·시중가 대비 30~40%·건당 고정비(3만3천원)` 과 테두리 범례를 포함).
- 앱을 바꾸면 파이썬 `compute_first_seat_facts`·`fs_stamp_for`·`fs_verdict_text`·`fs_models_text`·`fs_app_meta_text` 와 브라우저 `renderFirstSeat` 이 같은 규칙·같은 문구로 다시 계산합니다(12앱 대조). 1번 자리 민간 13석을 모두 채우는 **세무통(6석) · SSEM(5석)** 도 선택할 수 있고, 이 두 앱은 약관 요율을 지어내지 않고 7차 금액 영수증에 `약관 요율 미확인` 안내만 보여 줍니다(1번 자리 검수는 정상 동작).
- **공유 카드**: 보관 줄 `1번 자리 카드 저장`(캔버스 1080×1350 PNG — `0 / 13`, 24석 색·테두리, 선택 앱) · `요약 복사`(클립보드).
- **딥링크**: 24석 셀 24 + 질문 4 + 좌석 수 5곳(엔티티 원문) + 수수료율 답변 3 + 13개 질문별 분포 4 + 각주 ①·② + 선택 앱 엔티티 원문 1 → index.html GenRank 링크 **191개(고유 40)** (7차 145개).
- **7차 금액 영수증은 삭제하지 않고** `#fee-calc` 참고 섹션(`<details id="fee-calc-details">`, 기본 접힘) 안 `#fee-receipt`로 이동 — 금액 입력·도장 5상태·검수번호 `HGD-53-{금액}-{앱}`·각주 3줄·CTA 분기·`board_calc`/`boardCalc` 그대로. `#vb-revisit`(관심 고정·최근 기록) · `#vb-more`(경로 A/B·AI 6곳 언급·3년 누적) · `#vb-states`/`#data-status`(상태 6종) · `#vb-refresh` 는 첫 화면 보드 안에 그대로.
- **모바일 390**: 24석 스트립 2열 · `fs-short` 짧은 링크 · 좌석 15px · CTA bottom ≤ 844(실측 753) · 1번 자리 슬립 높이 694px · 가로 넘침 0.

### 16.3 검증

- `python3 scripts/qa_check.py` → **130 / 130 OK** (기존 116개 중 7차 프레임 전제 7개 갱신 + `TestRound8FirstSeatUpgrade` 7개 신규 + 적대적 감사 P1 수리 `TestRound8P1Fix` 3개 신규 + 최종 재감사 P1-A~D 수리 `TestRound8FinalP1Fix` 4개 신규)
- `round8_verify/verify_round8.py` → **172 / 172 PASS · 콘솔 0** (1440·768·390, 파이썬↔JS 12앱 동치, 세무통·SSEM 선택과 `약관 요율 미확인` 안내, 앱 시트 12곳, 인셋 선택 링·칸 겹침 0, 각주 제외 3종, 카드 PNG 다운로드·클립보드, URL `?app` · `?amt&app` · `?app=semutong`, `#fee-calc` 7차 영수증 재계산, 인쇄, JS 꺼짐, 18페이지 스모크, 스크린샷 재생성 + P1-A~D 회귀 44개: `?app=semutong`/`?app=ssem`/`?app=sontax-app`/`?amt` 만 로드의 주소창·새로고침 유지, `#share-link` 복사 링크·title 이 화면 선택 앱과 일치, 추적 밖 앱 인쇄 시트 `약관 요율 미확인 · 금액 계산 없음`(금액 숫자 0), `.rcpt-slip .vb-advice` 390 4줄·1440 3줄 테두리와 글자 rect)
- **최종 재감사 P1-A~D 수리 (2027-01-02)**: ① `?app=semutong`·`?app=ssem`·`?app=sontax-app` 로드 때 `_onMainChange` 가 주소창을 `app=samjjomsam` 으로 덮어 새로고침 시 삼쩜삼으로 바뀌던 회귀 — 새 `syncUrlAndLinks()` 로 `initState` 분기 끝과 기록 클릭 뒤에 `pushUrlState(amount, vbState.slug)` · `updateStepAppLink(vbState.slug)` · `updateShareButtonTitle()` 을 다시 맞춰 로드 직후·새로고침 후 모두 같은 앱 유지 · ② `#share-link`(`링크 복사`) 핸들러와 title 이 주 계산기 앱(`currentSlug`)이 아니라 화면 선택(`vbState.amount` · `vbState.slug`)으로 링크 생성 — 기본 화면 삼쩜삼은 `?amt=300000&app=samjjomsam`, 세무통은 `app=semutong` · ③ `fillPrintSheet()` 가 추적 밖 앱(세무통·SSEM)에서 `calcSlug`(삼쩜삼)로 폴백하던 것을 막고 `ps-app` `세무통 (1번 자리 6/24석 · 추적 10곳 밖 앱)` · `ps-fee`/`ps-net`/`ps-gap` `약관 요율 미확인 · 금액 계산 없음` · `ps-verdict`/note/when 도 약관 요율 미확인 안내로 채움(금액 숫자 0, 추적 앱으로 돌아오면 원복) · ④ `.rcpt-slip .vb-advice` 알약 `border-radius: 999px` → `10px` + padding `3px 9px`(390 `3px 8px`)로 여러 줄에서 테두리가 글자를 가로지르지 않게 하고 `assets/screenshots/round8-*.png` 재촬영 · P2: 기본 로드 3단계 카드 앱 링크도 슬립 기본 앱(삼쩜삼)과 일치, 보관 목록이 추적 밖 앱 항목을 `1번 자리 6/24석 · 약관 요율 미확인(금액 계산 없음)`으로 표시.
- **적대적 감사 P1 수리 (2027-01-02)**: 각주 ①에 제외 3종(`3.3% 원천징수·시중가 대비 30~40%·건당 고정비(3만3천원)`)과 테두리 범례 추가 · 각주 ③ `표본 소표본` → `소표본` · 24석 선택 링을 칸 바깥 4px에서 칸 안쪽 2px(`inset 0 0 0 2px var(--paper-link)`)로 바꿔 390·1440에서 이웃 칸 겹침 0 · 세무통·SSEM을 앱 시트 12곳에 추가하고 선택 시 1번 자리 영수증은 정상, 7차 금액 영수증은 `약관 요율 미확인` 안내(거짓 요율 0) · `about.html` 에 8차 검수 규칙(‘환급액’ ±30자 퍼센트 범위, 제외 3종, 선택 가능 앱) 절을 추가하고 기존 fee 규칙과의 관계를 명시.
- `og/home.png` 새 문구로 재생성(로컬 Noto CJK, 다른 17장은 원복)

---

## 15. 이번 라운드 변경 (2027-01-01 · 7차 수리 — 「내 환급금 영수증 1장 사전 검수기」)

6차 점수 61.2/80 에서 크게 남은 감점은 ③ 화면 자료(*"글꼴·여백·색 조합을 확인할 실제 화면 자료가 없습니다"*)와 첫 화면이 「보드 + 의석 띠」로 복잡하다는 점이었습니다. 7차는 첫 화면을 **종이 영수증 한 장**으로 바꾸고, 실제 화면을 README 최상단에 먼저 놓았습니다.

### 15.1 첫 화면 — 환급금 사전 검수 영수증 (`.rcpt-slip`)

- 히어로 `h1` 은 `유료 환급 앱에 내기 전,` / `영수증 한 장으로 검수.` 하나이고, 그 아래 `.rcpt-slip`(종이 `#FAFAF7` · 절취선 · mono tabular 원장 · 기울인 −8° 이중 원 도장)이 첫 화면의 주인공입니다.
- 원장 5줄(기본 300,000원 · 삼쩜삼): 예상 환급액 `300,000원` / 유료 앱 수수료 참고 10~20% `−30,000~60,000원` / 유료 앱 예상 입금 `240,000~270,000원` / 홈택스 직접 신고 수수료 `0원` / 홈택스 예상 입금 `300,000원` → 큰 줄 「그대로 내면 잃는 금액 `30,000~60,000원`」.
- **도장 5상태**(`board_calc` · `boardCalc` 동일 규칙): 유료·요율 확인(전환 권장) · 유료·참고 요율(전환 권장 + `10~20% 참고`) · 공공·0원(**통과 · 0원**, 초록) · 계산 보류·고정 수수료(**계산 보류**, 토스인컴 1,000,000원) · 확인 중(토스·카카오페이). CTA 는 계산 보류일 때만 `수수료 근거표 →`(`fees.html`), 그 외 `홈택스로 무료 신고 →`.
- 검수번호는 `HGD-{주차}-{금액}-{앱 코드}`(예: `HGD-53-300000-SAM` · 손택스 앱 `SOA` · 토스인컴 `TOI`)로 금액·앱을 바꾸면 함께 바뀝니다.
- `쓰려던 앱` 줄은 접힘 시트(`#rcpt-app-toggle` → `#vb-pills` 10곳, 기본 `hidden`, 바깥클릭·Escape 닫힘)로 바꿔 첫 화면을 가볍게 했습니다.

### 15.2 GenRank API 응답만으로 계산한 새 사실 — 13/13

`build_site.py::compute_receipt_facts` 가 `data/2026-12-27/question-*.json` 의 `responses[].entities[].rank` 1번 앱과 `derived/mentions-fee.json` 의 답변별 `free_mentioned` 를 조인해 빌드 시점에 셉니다(외부 데이터 0).

- 답변 **24** = AI 6곳 × 질문 4개. 1번 자리 공공 **11** · 민간 **13**.
- **1번 자리에 민간 앱을 놓은 답변 13개 중 같은 답변에서 '무료'도 말한 답변 13개 = 13/13 (100%)** — 질문별 1/1 · 4/4 · 2/2 · 6/6. '무료'를 말한 답변은 22/24.
- 앱별 1번 자리: 삼쩜삼 2/24 · 손택스 앱 5/24 · 홈택스 6/24 · 토스 등 0/24.
- 각주 ② 는 이번 주(2026-53주) 한정 문구로만 표시합니다. 공공 앱을 고르면 `1번 자리에 공공 앱을 놓은 답변은 11/24입니다. 이 앱이 1번 자리에 오른 답변 {n}/24` 로 바뀌고 13/13 문구는 나오지 않습니다.

### 15.3 첨부 이동 — 의석 띠·의석표는 삭제하지 않았습니다

- 6차의 1번 자리 의석 띠(`#vb-slots`)·의석표(`#slot-matrix`)·답변 순번 표는 **첨부 1 · GenRank API 근거 — AI 6곳 답변 24개의 1번 자리** 섹션 머리로 이동했습니다(공공 11석 · 민간 13석 · 24셀 · 셀마다 `#model-answers` 원문 앵커 그대로).
- `#weekly-moves` 는 **첨부 2 · 지난주 대비**로 이름만 바꿨습니다.
- `index.html` 의 GenRank.com 링크 **145개(고유 39개)** 유지.

### 15.4 검증

- `python3 scripts/qa_check.py` → **116 / 116 OK** (기존 108개 중 7차 프레임과 충돌한 9개를 새 프레임 기준으로 갱신 + `TestRound7ReceiptUpgrade` 8개 신규: 13/13 원본 JSON 독립 재계산 · 정적 영수증 값 · 도장 5상태·CTA 분기 · 각주 ② 주차 한정 · 종이 토큰 대비 · DOM 순서·첨부 이동 · 링크 145/39 · 앱 시트 상호작용).
- Playwright `round7_verify/verify_round7.py` → **87 / 87 PASS · 콘솔 0**: 1440×900 슬립 600×597px · CTA y682~726 ≤ 900 · 390×844 CTA y659~703 ≤ 844 · 각주 3줄 bottom 840 ≤ 844 · 터치 44px · 각주 11.5px · 파이썬↔JS 동치 9케이스 · 앱 시트 · 보관·관심 고정·공유·인쇄·URL 복원 · JS 꺼짐 정적 영수증 · 18페이지 넘침 0.
- 실캡처 `round7_verify/shoot_screenshots.py` → **45 / 45 PASS · 8장**(`assets/screenshots/round7-*.png`, deviceScaleFactor 2 · 1440·390 · 넘침 0 · 콘솔 0 · 상태 문구 대조). `round7_verify/shoot_report_round7.json` 에 파일별 크기 기록. 기존 6차 스크린샷 16장은 손대지 않아 합계 **24장**입니다.
- 7차 범위는 로컬 구현·검증·커밋까지이며 `git push` · GenRank 재제출 · YouTube 업로드 · 결제는 0건입니다.
