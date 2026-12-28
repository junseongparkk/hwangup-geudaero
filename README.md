# 환급 그대로 — 환급금, 수수료에 깎이지 않게

> 예상 환급액 하나로, AI 6곳이 1위로 꼽은 무료 앱과 수수료가 붙는 민간 앱의 차이를 계산해 보여 주는 정적 웹사이트입니다.
> **출처: GenRank.com** (2026-52주 · 2026-12-20 측정 · 방법론 v7.2)

- 배포 주소: <https://junseongparkk.github.io/hwangup-geudaero/>
- 저장소: <https://github.com/junseongparkk/hwangup-geudaero>

**지금 상태 (2026-12-28)**: GenRank API v2 로 받은 **라이브 빌드**입니다 — `data/index.json` `latest: 2026-12-27`(2026-53주) · `source: live` · 방법론 v7.3 · 질문 4개 · AI 6곳 · 질문마다 원문 6답(이번 주, AI 1곳당 1답) · 4주 창 `cells_4w` 시도 24회.
`GENRANK_API_KEY` 로 `fetch_genrank.py` 를 돌려 32개 응답을 받았고, 키 없이 돌리면 체크인된 스냅샷(2026-52주 시드 + 2026-53주 라이브 스냅샷)으로 폴백합니다.
민간 앱 5곳의 수수료율은 각 사 공식 고객센터·약관 원문에서 확인한 범위(삼쩜삼 10~20% · 토스인컴 15~20% · 덧셈 20% 부가세 별도)를 `data/fees.json`(확인일 2026-12-28)에 담았습니다.

| 모바일 390 | 데스크톱 1280 |
|---|---|
| ![모바일 홈](screenshots/mobile-home-390.png) | ![데스크톱 홈](screenshots/desktop-home-1280.png) |

---

## 1. 무엇을 하나

| | |
|---|---|
| **누가 / 언제** | 2026년 귀속 연말정산 환급금을 조회하려는 직장인. "삼쩜삼 쓸까? 홈택스가 낫나?"를 검색하는 밤, 환급 조회 앱을 고르는 순간 |
| **첫 화면** | 전체 뷰포트 히어로(`환급금, 수수료에 깎이지 않게.` + 매트 옵시디언 graphite 비교 패널 — 0–100 눈금자 막대: 손택스 앱 84.6 · 0원 vs 삼쩜삼 68.3 · 10~20%, +16.3점 격차) → 스크롤하면 옵시디언 다크 핵심 숫자 밴드 → graphite 벤토 시뮬레이터(예상 환급액 1개(기본 300,000원) + 내가 쓰려던 앱 선택 1개 → **그대로 받는 금액**과 **선택한 앱에서 받을 삭감액·예상 실수령액**이 부드럽게 갱신) |
| **핵심 3가지** | ① 삭감액 계산기(홈) ② "원문 n답 중 수수료를 말한 답 n개" 세기(질문 페이지) ③ 앱 추천 카드(앱 페이지 10곳) |
| **다음 행동** | "국세청 홈택스(손택스)에서 받기" 버튼 → 국세청 홈택스, "앱 10곳 비교하기" → 앱 디렉터리 |
| **AI 데이터** | GenRank.com 질문 4개 · 카테고리 `software-finance-tax`(세금 신고 소프트웨어) · AI 6곳 × 1회 = 질문당 6답(4주 창 `cells_4w` 시도 24회) |

### 수수료 표시 원칙
- 공공 앱 5곳(손택스 앱·홈택스·위택스·정부24·스마트위택스)은 국세청·행정안전부가 직접 운영하는 공개 서비스 — **수수료 없음(0원)**.
- 민간 앱 5곳(삼쩜삼·토스·토스인컴·덧셈·카카오페이)은 각 사 공식 고객센터·약관 원문을 확인해(2026-12-28) 확인된 요율만 적습니다 — 삼쩜삼 **10~20%**(금액 구간별, 구간표 비공개) · 토스인컴 **15~20%** · 덧셈 **20% (부가세 별도, 포함 22%)**.
- 요율이 범위로 확인된 앱은 최소 요율과 최대 요율 각각으로 수수료를 계산해 **삭감액과 예상 실수령액을 범위로** 보여 줍니다. 부가세 별도로 적힌 앱은 요율에 부가세 10%를 더해 계산합니다(20% → 22%).
- 토스·카카오페이는 공식 문서에 자체 요율 표기가 없어 **"확인 중"**으로 두고 금액을 계산하지 않습니다. 카카오페이 안내에서 연결되는 SAVETAX 약관의 요율(프리랜서 10~30%, 부가세 별도)은 카카오페이 자체 요율이 아니므로 참고로만 적습니다.
- 계산기에서 사용자가 요율을 직접 입력하면 **가정 계산**만 보여 주고 "직접 입력"이라고 표시합니다. 사이트가 확인한 값으로 오인되지 않게 합니다.
- 부정 형용사 없이 사실·숫자·링크만 적습니다.

---

## 2. 사이트 구조 (정적 18페이지)

| 경로 | 내용 |
|---|---|
| `index.html` | 스크롤 스토리: 전체 뷰포트 히어로(매트 옵시디언·헤어라인 그리드·0–100 눈금자 비교 패널) → 옵시디언 다크 핵심 숫자 밴드(카테고리 점수 공공 1위 vs 민간 1위 vs 0원) → graphite 벤토 시뮬레이터(금액 입력·슬라이더·빠른 금액·공공/민간 앱 알약·다크 결과 타일) → 왼쪽 제목 고정 스토리 카드 4장 → 두 칸 순위 무대(순위 자리 띠, 가로 막대 순위표, 공공 무료/민간 유료 필터) → 질문 4개 인덱스 → 수수료 요약 |
| `q/{slug}.html` ×4 | 질문 원문, "수수료를 말한 답 n/6답"·"무료를 말한 답", 이 질문의 앱 순위(cells_4w 언급 순), AI 서피스별 표, 원문 6답(수수료·무료 문장 강조) |
| `app/{slug}.html` ×10 | 앱이 나온 질문별 순위·언급 수·점수, 수수료 상태와 근거, AI 서피스별 언급(셀) |
| `c/software-finance-tax.html` | 카테고리 상위 10, 질문 4개, 앱 10곳 디렉터리, AI 패널 가중치, 9주 연속 기록 |
| `fees.html` | 수수료 근거표(앱·운영·구분·수수료율·근거·확인일), 계산식, 규칙 |
| `about.html` | 무엇을·데이터·쓰는 API 경로·수수료 언급 규칙·갱신과 안정성·한계 |
| `robots.txt` · `sitemap.xml` | 전체 Allow, 18개 URL |
| `og/*.png` ×18 | 1200×630 페이지별 공유 이미지 (Pillow 로 직접 그림) |
| `assets/og-thumbnail.png` | 1200×630 공유 썸네일(HTML/CSS → Playwright 스크린샷). 18페이지 `og:image`·`twitter:image` 모두 이 파일을 가리킨다 |

모든 내부 링크는 **상대 경로**입니다(GitHub Pages 프로젝트 주소 `/{repo}/` 호환). 외부 스크립트 0 · 외부 폰트 요청 0(Noto Sans CJK KR 400/700 서브셋 woff2 2개, OFL 1.1 동봉). 기본 테마는 **옵시디언 다크**(`#000000` / `#0A0A0C`).

---

## 3. 폴더 구조

```
.
├── index.html … about.html    빌드 산출물 (SSG)
├── style.css · app.js         손으로 쓴 스타일·계산기(외부 라이브러리 없음)
├── assets/                    favicon.svg · og-thumbnail.png · fonts/sans-subset.woff2 · fonts/sans-bold-subset.woff2 · OFL.txt
├── og/                        페이지별 og 이미지 18장
├── screenshots/               대표 스크린샷 2장 + visual_report.json
├── data/
│   ├── index.json             weeks · latest · source(seed|live) · last_fetch
│   ├── brands.json            로컬 페이지 10곳(고정 slug) · 공공/민간 · 운영기관
│   ├── fees.json              수수료 근거표 (사람이 관리)
│   ├── public-verified-2026-52.json   2026-52주 공개 페이지 확인값
│   └── 2026-12-20/            API 응답 모양의 주별 스냅샷 (_meta.json, runs/category/rankings/questions/…)
├── derived/mentions-fee.json  수수료·무료 언급 집계 (규칙·정규식·버전 기록)
├── scripts/
│   ├── common.py              주 표기·JSON 도우미
│   ├── seed_snapshot.py       결정적 시드 스냅샷 생성 (seed=20261220)
│   ├── fetch_genrank.py       라이브 수집기 (스키마 검증 · ETag · 429/503 · 폴백)
│   ├── derive_mentions.py     원문 답변 → 수수료/무료 언급 집계
│   ├── normalize.py           data → 화면용 view
│   ├── build_site.py          SSG (18페이지 + sitemap + robots + og)
│   ├── make_og.py             og PNG
│   ├── make_og_thumbnail.py   공유 썸네일 assets/og-thumbnail.png (Playwright 스크린샷)
│   ├── make_fonts.py          사용 글자만 폰트 서브셋
│   ├── qa_check.py            unittest 64개
│   └── visual_check.py        Playwright 폭 7종 매트릭스 · 겹침 검사 · 동작 20종 · 스크롤 모션 13종 · 스크린샷
├── .github/workflows/weekly.yml   주간 갱신 + GitHub Pages 배포
└── .nojekyll
```

---

## 4. 실행 방법

```bash
# 0) 로컬에서 보기 (상대 경로·폰트 로딩을 실제와 같게)
python3 -m http.server 8000 --directory .      # → http://localhost:8000/index.html

# 1) 시드 스냅샷 재생성 → 언급 집계 → 사이트 빌드 (키 불필요, 결정적)
python3 scripts/seed_snapshot.py
python3 scripts/derive_mentions.py
python3 scripts/build_site.py

# 2) QA (unittest 64개) · 시각 점검 (Playwright)
python3 scripts/qa_check.py
python3 scripts/visual_check.py                # → screenshots/visual_report.json · *.png

# 3) 공유 썸네일 다시 그리기(선택, Playwright 필요)
python3 scripts/make_og_thumbnail.py           # → assets/og-thumbnail.png
```

- `build_site.py` 는 `og/*.png`(Pillow) 와 폰트 서브셋(fontTools+brotli)을 다시 만들 수 있습니다. 원본 Noto CJK KR TTF 가 없으면 **기존 파일을 그대로 두고 건너뜁니다**.
  원본 위치는 환경변수 `HGD_FONT_SANS`(400) · `HGD_FONT_SANS_BOLD`(700) 로 지정합니다(기본: `/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.ttf` 등).
- `make_og_thumbnail.py` 는 저장소의 woff2 서브셋을 HTML 에 인라인해 1200×630 스크린샷을 찍고, Pillow 로 다시 저장해 PNG 메타데이터를 남기지 않습니다.
- `visual_check.py` 는 Chromium 이 필요합니다(`pip install playwright && playwright install chromium`).
- 결과 요약(`screenshots/visual_report.json`): 18페이지 × 폭 7종(320·360·390·430·768·900·1280) 가로 넘침 0 · 글자 겹침 0 · 콘솔/페이지 오류 0 · 계산기·필터·앱 알약·슬라이더 동작 13종 통과 · 스크롤 모션 13종 통과(등장·카운트업·진행선·스크롤 연동 히어로·sticky 제목·다크 내비·`prefers-reduced-motion`·JS 꺼진 HTML).
- `visual_check.py` 는 Playwright 브라우저 경로가 기본 캐시와 다르면 `PLAYWRIGHT_BROWSERS_PATH`·`LD_LIBRARY_PATH` 로 지정해 실행한다. 스크린샷은 페이지를 끝까지 훑어 등장 모션·카운트업·막대 성장이 끝난 상태에서 찍는다.

### 라이브 수집 (키를 받은 다음)

```bash
GENRANK_API_KEY=<발급받은 키> python3 scripts/fetch_genrank.py
python3 scripts/derive_mentions.py && python3 scripts/build_site.py && python3 scripts/qa_check.py
```

- 키는 환경변수 `GENRANK_API_KEY` 로만 읽습니다. 저장소·화면·로그 어디에도 남기지 않으며, 코드에는 키 접두사 리터럴조차 없습니다(QA가 검사).
- `--require-live` 를 붙이면 키·수집 문제 시 종료 코드 2로 실패합니다. 기본은 폴백(종료 0).
- `--min-interval` 기본값은 응답 헤더 `X-RateLimit-Limit` 에 맞춰 자동 조절(30/분 → 약 2.3초 간격, 일요일 10/분 → 약 6.3초 간격).

### 수집기가 하는 일
1. `GET /runs?language=ko` → `scope=national`·`status=completed` 중 가장 최근 `week_start`를 고릅니다.
2. 카테고리 메타·순위·질문·히스토리·패널(`/models`)·방법론을 받습니다.
3. 질문마다 `/questions/{slug}/results?language=ko&week={week}` 로 이번 주 원문 답변(6답)·`cells_4w`(4주 창, 시도 24회)·엔티티를 저장합니다.
4. 앱 10곳은 `/entities/search?q={이름}` → 이름(또는 별칭) 정확 일치 → `/entities/{id}/overview` 를 저장합니다.
5. 응답은 `data/{week}/` 에 API 모양 그대로 저장하고, `_meta.json` 에 `source: "live"` 를 적습니다. `data/index.json` 의 `latest`·`weeks`·`last_fetch` 도 갱신합니다.

| 처리 | 동작 |
|---|---|
| 매 요청 ETag | `If-None-Match` → 304면 저장본 유지(재다운로드 없음). `data/_cache/etags.json` (커밋 제외) |
| 429 `RATE_LIMITED` | `Retry-After`(본문 `retry_after_seconds`)만큼 쉬고 **1회만** 재시도 |
| 429 `QUOTA_EXCEEDED` | 기다리지 않고 실패 → 폴백(월·일 한도 소진) |
| 503 `UNAVAILABLE` | `Retry-After` 만큼 쉬고 1회 재시도 |
| 401 / 403 | 즉시 실패 → 폴백 (키 만료·교체·오타) |
| 스키마 불일치 | `SchemaError` → 폴백 (잘못된 응답으로 사이트를 덮지 않음) |
| 키 없음 | 폴백. `data/index.json` 의 `last_fetch.status = "fallback_no_key"` |
| 실패 시 | 체크인된 스냅샷을 그대로 두고 `last_fetch.status = "fallback"`, `reason` 기록(키는 마스킹). 새 주 폴더가 비었으면 지움 |
| 주간 실행 | `.github/workflows/weekly.yml`: `cron: '0 22 * * 0'` (UTC 일 22:00 = **월 07:00 KST**) + `workflow_dispatch` + `main` 푸시. 일요일(측정일)의 낮은 한도를 피함 |

1회 빌드 요청 수: `/runs` 1 + 카테고리 5 + `/models`·`/methodology` 2 + 질문 4 + 앱 10×2(검색+overview) = **약 32회**.

### GitHub Pages 배포
`.github/workflows/weekly.yml` 이 `main` 에 푸시될 때와 매주 월요일 07:00 KST 에 같은 파이프라인(수집 → 집계 → 빌드 → QA → 커밋 → Pages 업로드)을 돌립니다.
`GENRANK_API_KEY` 시크릿이 없으면 수집 단계는 조용히 폴백하고, 저장소에 체크인된 스냅샷으로 배포합니다.
Pages 소스는 **GitHub Actions** 입니다.

---

## 5. 데이터 — 무엇이 확인값이고 무엇이 라이브인가

| 값 | 출처 | 상태 |
|---|---|---|
| 2026-53주 순위·점수·질문 4개·브랜드 94곳 · AI 패널 6곳 가중치 | GenRank API v2 실수집(2026-12-28) | **라이브** (`data/2026-12-27/`, `source: live`, 방법론 v7.3) |
| 질문별 이번 주 원문 6답 · `cells_4w`(4주 창, 시도 24회) · 엔티티 | GenRank API v2 `/questions/{slug}/results` | **라이브** |
| 카테고리 `software-finance-tax` 이름·질문 4개·브랜드 98곳·상위 10 점수 | GenRank.com 공개 페이지(2026-12-26 확인) | **확인값** (`data/public-verified-2026-52.json`, 2026-52주 시드 주에만 적용) |
| 2026-52주 시드 스냅샷(질문 1 순위표·공개 확인값 + 합성 24답) | 공개 페이지 + `seed_snapshot.py` 합성 | **시드** — `data/2026-12-20/`, 화면에 `시드` 칩·상단 안내 띠로 표시 |
| 민간 앱 수수료율 | `data/fees.json` (공식 고객센터·약관 원문) | **확인 3곳** — 삼쩜삼 10~20% · 토스인컴 15~20% · 덧셈 20%(부가세 별도) / **확인 중 2곳** — 토스·카카오페이 (2026-12-28 확인) |

- 라이브 2026-53주는 API 가 준 값을 그대로 씁니다. `questions.json` 에는 종료(retired)된 옛 질문 2개도 들어 있어, 결과 문서가 없고 retired 인 질문은 페이지를 만들지 않습니다(활성 질문 4개만).
- 질문별 점수는 `/questions/{slug}/results` 응답에 없어, 질문 페이지 순위는 4주 창 `cells_4w` 언급 수 기준으로 정렬합니다(동점은 카테고리 순위 순). 카테고리 점수는 `/categories/{key}/rankings` 값을 그대로 씁니다.
- 2026-52주 시드 주는 그대로 남아 있어(`data/index.json` 의 `latest` 를 2026-12-20 으로 바꾸면) 키 없이도 같은 화면을 재생성할 수 있습니다.

### 수수료 언급 집계 규칙 (`derived/mentions-fee.json`)
```
수수료 언급  수수료|성공보수|수수료율|\d+(?:\.\d+)?\s*%
무료 언급    무료|공짜|수수료\s*(?:가|는)?\s*없|0\s*원
```
답변 하나에 한 번이라도 나오면 그 답변을 언급으로 셉니다. 수치가 0이면 0 그대로 보여 주고, "AI가 수수료를 말하지 않는다"는 주장 없이 센 개수와 규칙만 표시합니다.
시드 2026-52주 집계: 질문 1 **8/24**, 질문 2 **4/24**, 질문 3 **4/24**, 질문 4 **8/24** (시드 답변 96개 기준).
라이브 2026-53주 집계(원문 6답 × 4질문 = 24답): 수수료 언급 **19/24** — 무료와 겹침 18 · 수수료만 1 · 부정 표현만 1 · 무료 언급 22. 질문 1은 수수료 언급 **6/6** (무료와 함께 5 · 수수료만 1).

### 수수료 근거표 (`data/fees.json`)

| 앱 | 운영 | 구분 | 수수료율 | 근거 | 확인일 |
|---|---|---|---|---|---|
| 손택스 앱 | 국세청 | 공공 | 0원 (수수료 없음) | 국세청 홈택스 | 확인 전 |
| 삼쩜삼 | ㈜자비스앤빌런즈 | 민간 | **10~20%** (금액 구간별, 구간표 비공개) | 삼쩜삼 고객센터·이용약관 | 2026-12-28 |
| 홈택스 | 국세청 | 공공 | 0원 (수수료 없음) | 국세청 홈택스 | 확인 전 |
| 토스 | ㈜비바리퍼블리카 | 민간 | **확인 중** (토스 페이지에 요율 없음 · 운영사 토스인컴 FAQ 15~20%) | 토스 세금 환급 서비스 안내 | 2026-12-28 |
| 위택스 | 행정안전부 | 공공 | 0원 (수수료 없음) | 위택스 | 확인 전 |
| 정부24 | 행정안전부 | 공공 | 0원 (수수료 없음) | 정부24 | 확인 전 |
| 토스인컴 | 토스인컴 주식회사 | 민간 | **15~20%** (예상 환급 금액 기준 · 최소 결제 100원/900원 불일치) | 토스인컴 FAQ 5771·5926·약관 | 2026-12-28 |
| 스마트위택스 | 행정안전부 | 공공 | 0원 (수수료 없음) | 스마트위택스 | 확인 전 |
| 덧셈 | ㈜덧셈컴퍼니 | 민간 | **20% (부가세 별도, 포함 22%)** (세금 환급) | 덧셈 FAQ·서비스 이용규칙 | 2026-12-28 |
| 카카오페이 | ㈜카카오페이 | 민간 | **확인 중** (자체 요율 없음 · 연결 SAVETAX 약관 10~30% 부가세 별도는 참고) | 카카오페이 공식 안내 | 2026-12-28 |

계산식: `수수료 = ceil(환급액 × 요율)` — 요율이 범위면 최소·최대 각각으로 계산하고, 부가세 별도인 앱은 요율에 부가세 10%를 더합니다. 최소 수수료·구간별 규칙이 확인되면 그 규칙을 그대로 옮깁니다.

---

## 6. 쓴 GenRank API v2 경로 (수집기 기준 11개)

| 경로 | 용도 |
|---|---|
| `GET /runs?language=ko` | 최신 완료 측정 주(`week_start`) 확인 |
| `GET /categories?language=ko&q=세금` | 카테고리 key 확인 |
| `GET /categories/software-finance-tax` | 카테고리 이름·질문/브랜드 수 |
| `GET /categories/software-finance-tax/rankings` | 카테고리 순위 |
| `GET /categories/software-finance-tax/questions` | 질문 4개와 상태(active/retired) |
| `GET /categories/software-finance-tax/history` | 최근 12주 순위 추이 |
| `GET /questions/{slug}/results?language=ko&week={week}` | 질문별 원문 답변·엔티티·4주 셀 |
| `GET /entities/search?q={앱 이름}&language=ko` | 앱 엔티티 id 확인 |
| `GET /entities/{id}/overview?language=ko` | 앱의 카테고리 순위·질문별 언급 |
| `GET /models?language=ko` | AI 패널 6곳과 가중치 |
| `GET /methodology?language=ko` | 방법론 버전 |

출처 표기: 화면의 모든 데이터 옆에 `출처: GenRank.com · 2026-12-27 주(2026-53주) 측정 · GenRank에서 보기` — 질문은 `/ko-kr/q/{slug}`, 카테고리는 `/ko-kr/c/software-finance-tax`, 브랜드는 라이브 수집 후 엔티티 slug의 `/ko-kr/e/{slug}` 로 연결합니다(시드에서는 질문 페이지로 연결).

---

## 7. 디자인 결정 메모 — 매트 옵시디언·스위스 그리드

- **한 가지 무대, 어두운 리듬**: 바탕은 처음부터 끝까지 블랙(`#000000`). 히어로는 매트 옵시디언 위 1px 헤어라인 칼럼 그리드와 graphite(`#0D0D0F`) 비교 패널(`손택스 앱 84.6 · 0원` vs `삼쩜삼 68.3 · 10~20%`, `+16.3점 격차`, `24개 AI 답변 실측`) — 두 점수를 같은 0–100 눈금자(마이크로 틱 + 0·25·50·75·100 라벨)로 재고, 이어서 옵시디언 다크 핵심 숫자 밴드 → graphite(`#0A0A0C`) 벤토 시뮬레이터 → 블랙 스토리 밴드(짝수 카드는 화이트-글래스 하이라이트) → 순위 무대 → 질문·수수료 → graphite 꼬리말 순으로 이어진다. 하위 페이지도 같은 팔레트를 쓴다.
- **팔레트**: 바탕 `#000000` · graphite `#0A0A0C` · 히어로 패널 `#0D0D0F` · 입력 `#141418` · 잉크 `#F5F5F7` · 보조 `#D2D2D7` · 흐린 글자 `#A1A1A6` · 눈금 라벨 `#86868B` · 블루 `#2997FF`(버튼 바탕은 흰 글자와 4.7 대비를 지키는 `#0071E3`) · 에메랄드 `#30D158`(공공 무료 `0원` 점·규칙선) · 코랄 `#FF7B72`(확인 중 · 격차). 92% 는 흰색·회색·옵시디언이고 색은 의미가 있는 곳에만. 유리 카드는 `rgba(255,255,255,.045~.06)` + 헤어라인 `rgba(255,255,255,.10~.14)`. 모던 산세리프 하나(Noto Sans CJK KR 400/700 서브셋, `font-variant-numeric: tabular-nums`) + 숫자·인덱스용 모노 스택, 제목 자간 `-0.035em`.
- **컴포넌트**: 반투명 고정 상단 바(`backdrop-filter: blur(20px)`)와 맨 위 2px 스크롤 진행선, 전체 뷰포트 히어로(스크롤 연동 이동·축소·페이드), 스위스 그리드 위 graphite 비교 패널(01·02 인덱스, 0–100 눈금자 막대의 `scaleX` 성장, 헤어라인 구분 행), 큰 카운트업 숫자 타일(`84.6`·`68.3`·`0원`), 12칼럼 벤토 그리드(금액 타일·앱 타일·블랙 결과 타일·하단 행동 타일), 왼쪽 제목 `position: sticky` 스토리 카드, `IntersectionObserver` 순차 등장, 스크롤에 따라 `scaleX` 로 자라는 순위 막대와 점수 카운트업, 알약 눌림(`:active`/`.is-on` 스프링), 직접 그린 범위 슬라이더.
- **공유 썸네일**: `assets/og-thumbnail.png`(1200×630) — HTML/CSS 를 Playwright 로 스크린샷한 뒤 Pillow 로 메타데이터 없이 저장. 매트 옵시디언 · 12칼럼 헤어라인 그리드 · graphite 두 카드 · 0–100 눈금자(공공 84.6% 에메랄드 / 민간 68.3% 실버) · 가운데 `+16.3점 격차` 코랄. 18페이지 `og:image`·`og:image:width`·`og:image:height`·`twitter:card`·`twitter:image` 가 같은 파일을 가리킨다.
- **시뮬레이터**: 금액·요율 숫자는 `requestAnimationFrame` + `easeOutCubic` 으로 340ms 트윈, 앱을 바꾸면 결과 타일이 살짝 튀어 오른다. DOM 글자는 트윈이 끝나면 최종값이며, 첫 HTML 에는 최종값이 그대로 들어 있다.
- **하지 않은 것**: 선형·원뿔·방사형 그라데이션(구체·스포트라이트 링 없음), 글자 그라데이션, 글자 그림자, 이모지, 세리프, 종이 질감, 외부 스크립트, 외부 폰트 요청, 문구 "AI 기반/한눈에/인사이트/스마트한". 그라데이션은 종류를 막론하고 쓰지 않으며 QA 가 검사한다.
- **접근성·복원력**: 건너뛰기 링크, `aria-current`, `aria-live="polite"`(계산 결과), `aria-pressed`(필터·앱 알약), `role="img"` + `aria-label`(순위 자리 띠), `:focus-visible` 블루 2px, 계약 라벨(`<label for>`), 표 머리글 `scope`. 등장 모션은 `html.js` 가 붙을 때만 켜져 JS 가 없으면 모든 내용이 처음부터 보이고, `prefers-reduced-motion: reduce` 에서는 등장·카운트업·패럴랙스·트윈이 모두 꺼진다. QA·Playwright 가 JS 꺼진 상태와 reduce 상태를 각각 검사한다.
- **대비비(WCAG, QA 검사)**: `#F5F5F7`/검정 19.3 · `#D2D2D7`/검정 13.9 · `#A1A1A6`/검정 8.2 · `#2997FF`/검정 7.0 · `#30D158`/검정 10.4 · `#FF7B72`/검정 8.3 · 같은 값/graphite `#0A0A0C` 18.2·13.1·7.7·6.6·9.8·7.8 · 히어로 패널 `#0D0D0F` 17.8·12.9·7.5·6.4·9.6·7.7, 눈금 라벨 `#86868B` 5.4 · `#2997FF`/블루칩 5.4 · `#30D158`/그린칩 7.8 · `#FF7B72`/코랄칩 6.9 · 흰 글자/버튼 블루 4.7 · 검정 글자/흰 알약 19.3 — 모두 4.5 이상.

---

## 8. 출처·라이선스

- 데이터: GenRank.com API v2 — 약관 3조에 따라 출처를 `GenRank.com` 으로 밝히며, 지수 전체를 다시 배포하지 않습니다.
- 코드: 이 저장소의 사이트 코드(HTML·CSS·JavaScript)와 빌드 스크립트는 MIT 라이선스(`LICENSE`)입니다.
- 폰트: Noto Sans CJK KR 400/700 서브셋 — SIL Open Font License 1.1 (`assets/fonts/OFL.txt`).
- 이 사이트는 투자·세무 조언이 아닙니다. 환급금은 국세청 홈택스·손택스 안내를 기준으로 확인해 주세요.

만든 사람: Junseong Park
