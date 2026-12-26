# 환급 그대로 — 환급금, 수수료에 깎이지 않게

> 예상 환급액 하나로, AI 6곳이 1위로 꼽은 무료 앱과 수수료가 붙는 민간 앱의 차이를 계산해 보여 주는 정적 웹사이트입니다.
> **출처: GenRank.com** (2026-52주 · 2026-12-20 측정 · 방법론 v7.2)

- 배포 주소: <https://junseongparkk.github.io/hwangup-geudaero/>
- 저장소: <https://github.com/junseongparkk/hwangup-geudaero>

**지금 상태 (2026-12-26)**: API 키 없이도 돌아가는 **결정적 시드 파이프라인**입니다.
2026-52주 공개 페이지에서 확인한 값과, API 키 연결 전 합성한 시드 값(답변 원문 24답·AI별 셀·질문 2~4 점수)을 화면에서 구분해 표시합니다.
`GENRANK_API_KEY` 를 연결해 `fetch_genrank.py` 를 한 번 돌리면 라이브 빌드로 바뀝니다.

| 모바일 390 | 데스크톱 1280 |
|---|---|
| ![모바일 홈](screenshots/mobile-home-390.png) | ![데스크톱 홈](screenshots/desktop-home-1280.png) |

---

## 1. 무엇을 하나

| | |
|---|---|
| **누가 / 언제** | 2026년 귀속 연말정산 환급금을 조회하려는 직장인. "삼쩜삼 쓸까? 홈택스가 낫나?"를 검색하는 밤, 환급 조회 앱을 고르는 순간 |
| **첫 화면** | 전체 뷰포트 히어로(`환급금, 수수료에 깎이지 않게.` + 핵심 숫자 3개) → 스크롤하면 옵시디언 다크 핵심 숫자 밴드 → 벤토 시뮬레이터(예상 환급액 1개(기본 300,000원) + 내가 쓰려던 앱 선택 1개 → **그대로 받는 금액**과 **선택한 앱으로 받으면**이 부드럽게 갱신) |
| **핵심 3가지** | ① 삭감액 계산기(홈) ② "24답 중 수수료를 말한 답 n개" 세기(질문 페이지) ③ 앱 추천 카드(앱 페이지 10곳) |
| **다음 행동** | "국세청 홈택스(손택스)에서 받기" 버튼 → 국세청 홈택스, "앱 10곳 비교하기" → 앱 디렉터리 |
| **AI 데이터** | GenRank.com 질문 4개 · 카테고리 `software-finance-tax`(세금 신고 소프트웨어) · AI 6곳 × 4회 = 질문당 24답 |

### 수수료 표시 원칙
- 공공 앱 5곳(손택스 앱·홈택스·위택스·정부24·스마트위택스)은 국세청·행정안전부가 직접 운영하는 공개 서비스 — **수수료 없음(0원)**.
- 민간 앱 5곳(삼쩜삼·토스·토스인컴·덧셈·카카오페이)의 요율은 **각 사 공식 약관·요금 페이지에서 원문을 확인하기 전까지 비워 두고 "확인 중"**으로 표시하며 금액을 계산하지 않습니다.
- 계산기에서 사용자가 요율을 직접 입력하면 **가정 계산**만 보여 주고 "직접 입력"이라고 표시합니다. 사이트가 확인한 값으로 오인되지 않게 합니다.
- 부정 형용사 없이 사실·숫자·링크만 적습니다.

---

## 2. 사이트 구조 (정적 18페이지)

| 경로 | 내용 |
|---|---|
| `index.html` | Apple 제품 페이지식 스크롤 스토리: 전체 뷰포트 히어로 → 옵시디언 다크 핵심 숫자 밴드(84.6 vs 68.3 vs 0원) → `#F5F5F7` 벤토 시뮬레이터(금액 입력·슬라이더·빠른 금액·공공/민간 앱 알약·다크 결과 타일) → 왼쪽 제목 고정 스토리 카드 4장 → 두 칸 순위 무대(순위 자리 띠, 가로 막대 순위표, 공공 무료/민간 유료 필터) → 질문 4개 인덱스 → 수수료 요약 |
| `q/{slug}.html` ×4 | 질문 원문, "수수료를 말한 답 n/24답"·"무료를 말한 답", 이 질문의 앱 순위, AI 서피스별 표, 24답 원문(수수료·무료 문장 강조) |
| `app/{slug}.html` ×10 | 앱이 나온 질문별 순위·언급 수·점수, 수수료 상태와 근거, AI 서피스별 언급(셀) |
| `c/software-finance-tax.html` | 카테고리 상위 10, 질문 4개, 앱 10곳 디렉터리, AI 패널 가중치, 9주 연속 기록 |
| `fees.html` | 수수료 근거표(앱·운영·구분·수수료율·근거·확인일), 계산식, 규칙 |
| `about.html` | 무엇을·데이터·쓰는 API 경로·수수료 언급 규칙·갱신과 안정성·한계 |
| `robots.txt` · `sitemap.xml` | 전체 Allow, 18개 URL |
| `og/*.png` ×18 | 1200×630 공유 이미지 (Pillow 로 직접 그림) |

모든 내부 링크는 **상대 경로**입니다(GitHub Pages 프로젝트 주소 `/{repo}/` 호환). 외부 스크립트 0 · 외부 폰트 요청 0(Noto Sans CJK KR 400/700 서브셋 woff2 2개, OFL 1.1 동봉).

---

## 3. 폴더 구조

```
.
├── index.html … about.html    빌드 산출물 (SSG)
├── style.css · app.js         손으로 쓴 스타일·계산기(외부 라이브러리 없음)
├── assets/                    favicon.svg · fonts/sans-subset.woff2 · fonts/sans-bold-subset.woff2 · OFL.txt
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
│   ├── derive_mentions.py     원문 24답 → 수수료/무료 언급 집계
│   ├── normalize.py           data → 화면용 view
│   ├── build_site.py          SSG (18페이지 + sitemap + robots + og)
│   ├── make_og.py             og PNG
│   ├── make_fonts.py          사용 글자만 폰트 서브셋
│   ├── qa_check.py            unittest 49개
│   └── visual_check.py        Playwright 폭 7종 매트릭스 · 겹침 검사 · 동작 13종 · 스크롤 모션 13종 · 스크린샷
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

# 2) QA (unittest 49개) · 시각 점검 (Playwright)
python3 scripts/qa_check.py
python3 scripts/visual_check.py                # → screenshots/visual_report.json · *.png
```

- `build_site.py` 는 `og/*.png`(Pillow) 와 폰트 서브셋(fontTools+brotli)을 다시 만들 수 있습니다. 원본 Noto CJK KR TTF 가 없으면 **기존 파일을 그대로 두고 건너뜁니다**.
  원본 위치는 환경변수 `HGD_FONT_SANS`(400) · `HGD_FONT_SANS_BOLD`(700) 로 지정합니다(기본: `/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.ttf` 등).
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
3. 질문마다 `/questions/{slug}/results?language=ko&week={week}` 로 원문 24답·`cells_4w`·엔티티를 저장합니다.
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

## 5. 데이터 — 무엇이 확인값이고 무엇이 시드인가

| 값 | 출처 | 상태 |
|---|---|---|
| 카테고리 `software-finance-tax` 이름·질문 4개·브랜드 98곳·상위 10 점수 | GenRank.com 공개 페이지(2026-12-26 확인) | **확인값** (`data/public-verified-2026-52.json`) |
| 질문 1 「세금 환급 조회해 주는 앱 뭐가 있어?」 순위 10곳 — 언급 수·점수·표준편차 | GenRank.com 공개 페이지 | **확인값** |
| 질문 2~4 상위 3개 이름 | GenRank.com 공개 페이지 | **확인값** (이름만. 점수·언급 수는 API 연결 후) |
| AI 패널 6곳 가중치(25/23/19/16/9/8%) | GenRank.com 공개 페이지 | **확인값** |
| 손택스 앱·삼쩜삼·홈택스 1·2·3위 9주 연속(2026-10-25~12-20) | GenRank.com 공개 페이지 | **확인값** |
| 응답 원문 24답, AI별 `cells_4w`, 질문 2~4 점수, 엔티티 slug | `seed_snapshot.py` 합성 | **시드** — 화면에 `시드` 칩·상단 안내 띠로 표시 |
| 민간 앱 수수료율 | `data/fees.json` | **확인 중**(null) — 공식 약관 원문 확인 전 |

- 확인값을 시드에 옮길 때: 질문 1의 언급 수(23/23/16/16/8/8/6/5/4/3)는 `responses[].entities` 등장 수와 `cells_4w` 합계에 **정확히** 반영되어 있고, QA 첫 묶음이 이를 검사합니다.
- 시드 답변은 `responses[].synthetic = true` 로 표시되고, `_meta.json` 의 `verified` 에서 `responses_24: false` 로 표시됩니다.
- 라이브 빌드가 되면 `_meta.json` 의 `source` 가 `live` 가 되고 화면의 "미리보기 시드" 띠·`시드` 칩이 사라집니다.

### 수수료 언급 집계 규칙 (`derived/mentions-fee.json`)
```
수수료 언급  수수료|성공보수|수수료율|\d+(?:\.\d+)?\s*%
무료 언급    무료|공짜|수수료\s*(?:가|는)?\s*없|0\s*원
```
답변 하나에 한 번이라도 나오면 그 답변을 언급으로 셉니다. 수치가 0이면 0 그대로 보여 주고, "AI가 수수료를 말하지 않는다"는 주장 없이 센 개수와 규칙만 표시합니다.
시드 2026-52주 집계: 질문 1 **8/24**, 질문 2 **4/24**, 질문 3 **4/24**, 질문 4 **8/24** (시드 답변 기준 · 라이브에서 실제 원문으로 대체).

### 수수료 근거표 (`data/fees.json`)

| 앱 | 운영 | 구분 | 수수료율 | 근거 | 확인일 |
|---|---|---|---|---|---|
| 손택스 앱 | 국세청 | 공공 | 0원 (수수료 없음) | 국세청 홈택스 | 확인 전 |
| 삼쩜삼 | 민간 | 민간 | **확인 중** | 공식 약관 확인 전 | — |
| 홈택스 | 국세청 | 공공 | 0원 (수수료 없음) | 국세청 홈택스 | 확인 전 |
| 토스 | 민간 | 민간 | **확인 중** | 공식 약관 확인 전 | — |
| 위택스 | 행정안전부 | 공공 | 0원 (수수료 없음) | 위택스 | 확인 전 |
| 정부24 | 행정안전부 | 공공 | 0원 (수수료 없음) | 정부24 | 확인 전 |
| 토스인컴 | 민간 | 민간 | **확인 중** | 공식 약관 확인 전 | — |
| 스마트위택스 | 행정안전부 | 공공 | 0원 (수수료 없음) | 스마트위택스 | 확인 전 |
| 덧셈 | 민간 | 민간 | **확인 중** | 공식 약관 확인 전 | — |
| 카카오페이 | 민간 | 민간 | **확인 중** | 공식 약관 확인 전 | — |

계산식: `수수료 = ceil(환급액 × 요율)` — 최소 수수료·구간별 규칙이 확인되면 그 규칙을 그대로 옮깁니다.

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
| `GET /questions/{slug}/results?language=ko&week={week}` | 질문별 원문 24답·엔티티·4주 셀 |
| `GET /entities/search?q={앱 이름}&language=ko` | 앱 엔티티 id 확인 |
| `GET /entities/{id}/overview?language=ko` | 앱의 카테고리 순위·질문별 언급 |
| `GET /models?language=ko` | AI 패널 6곳과 가중치 |
| `GET /methodology?language=ko` | 방법론 버전 |

출처 표기: 화면의 모든 데이터 옆에 `출처: GenRank.com · 2026-12-20 주(2026-52주) 측정 · GenRank에서 보기` — 질문은 `/ko-kr/q/{slug}`, 카테고리는 `/ko-kr/c/software-finance-tax`, 브랜드는 라이브 수집 후 엔티티 slug의 `/ko-kr/e/{slug}` 로 연결합니다(시드에서는 질문 페이지로 연결).

---

## 7. 디자인 결정 메모 (v3 — Apple 제품 페이지 스크롤 스토리텔링)

- **빛 ↔ 어둠 리듬**: 흰 히어로(`#FFFFFF`) → **옵시디언 다크 핵심 숫자 밴드**(`#000000` 배경, `#0A0A0C` 타일, 방사형 스포트라이트 비네트) → `#F5F5F7` 벤토 시뮬레이터 밴드 → 흰 스토리 밴드 → 순위 무대. 하위 페이지에는 질문 요약(수수료·무료 언급 수), 앱 수수료(`0원`/`확인 중`), 카테고리 연속 기록(상위 3곳 점수), 수수료 근거 요약, 소개 통계가 같은 다크 밴드로 들어간다.
- **팔레트**: 라이트는 `#FFFFFF`·`#F5F5F7`·잉크 `#1D1D1F`·보조 `#6E6E73`·헤어라인 `#E5E5EA`·Apple 블루 `#0071E3`·초록 `#16A34A`·빨강 `#D93025`. 다크 위 글자는 본문 `#F5F5F7`·보조 `#A1A1A6`·링크 `#66B2FF`·초록 `#30D158`·빨강 `#FF7B72`(타일 `#0A0A0C`·입력 `#141418`). 모던 산세리프 하나(Noto Sans CJK KR 400/700 서브셋, `font-variant-numeric: tabular-nums`), 제목 자간 `-0.045em`.
- **컴포넌트**: 반투명 고정 상단 바(`backdrop-filter: blur(20px)`)와 맨 위 2px 스크롤 진행선, 다크 밴드 위에서 어두워지는 내비게이션, 전체 뷰포트 히어로(스크롤 연동 이동·축소·페이드), 큰 카운트업 숫자 타일(`84.6`·`68.3`·`0원`), 12칼럼 벤토 그리드(금액 타일·앱 타일·다크 결과 타일·하단 행동 타일), 왼쪽 제목 `position: sticky` 스토리 카드, `IntersectionObserver` 순차 등장, 스크롤에 따라 `scaleX` 로 자라는 순위 막대와 점수 카운트업, 고무공 같은 알약 눌림(`:active`/`.is-on` 스프링), 직접 그린 범위 슬라이더.
- **시뮬레이터**: 금액·요율 숫자는 `requestAnimationFrame` + `easeOutCubic` 으로 340ms 트윈, 앱을 바꾸면 결과 타일이 살짝 튀어 오른다. DOM 글자는 트윈이 끝나면 최종값이며, 첫 HTML 에는 최종값이 그대로 들어 있다.
- **하지 않은 것**: 선형·원뿔 그라데이션, 글자 그라데이션, 글자 그림자, 이모지, 세리프, 종이 질감, 외부 스크립트, 외부 폰트 요청, 문구 "AI 기반/한눈에/인사이트/스마트한". 방사형 그라데이션은 다크 밴드·히어로의 스포트라이트 비네트에만 쓴다(QA 가 6회 이하로 검사).
- **접근성·복원력**: 건너뛰기 링크, `aria-current`, `aria-live="polite"`(계산 결과), `aria-pressed`(필터·앱 알약), `role="img"` + `aria-label`(순위 자리 띠), `:focus-visible` 블루 2px, 계약 라벨(`<label for>`), 표 머리글 `scope`. 등장 모션은 `html.js` 가 붙을 때만 켜져 JS 가 없으면 모든 내용이 처음부터 보이고, `prefers-reduced-motion: reduce` 에서는 등장·카운트업·패럴랙스·트윈이 모두 꺼진다. QA·Playwright 가 JS 꺼진 상태와 reduce 상태를 각각 검사한다.
- **대비비(WCAG, QA 검사)**: 잉크/흰 16.8 · 보조/흰 10.0 · 회색/흰 5.1 · 블루글자/흰 5.6 · 초록글자/흰 7.1 · 빨강글자/흰 5.8 · 흰/블루 4.7 · 회색/표면 4.7 · 초록글자/연초록 6.5 · 빨강글자/연빨강 5.2 — 그리고 다크: 흰/검정 21.0 · `#F5F5F7`/검정 19.3 · `#D2D2D7`/검정 13.9 · `#A1A1A6`/검정 8.2 · `#66B2FF`/검정 9.4 · `#30D158`/검정 10.4 · `#FF7B72`/검정 8.3 (타일 `#0A0A0C`·`#141418` 위에서도 모두 ≥ 4.5).

---

## 8. 출처·라이선스

- 데이터: GenRank.com API v2 — 약관 3조에 따라 출처를 `GenRank.com` 으로 밝히며, 지수 전체를 다시 배포하지 않습니다.
- 폰트: Noto Sans CJK KR 400/700 서브셋 — SIL Open Font License 1.1 (`assets/fonts/OFL.txt`).
- 이 사이트는 투자·세무 조언이 아닙니다. 환급금은 국세청 홈택스·손택스 안내를 기준으로 확인해 주세요.

만든 사람: Junseong Park
