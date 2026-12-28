# 환급 그대로 — 환급금, 수수료에 깎이지 않게

> AI가 많이 추천한 앱에서 받으면 내 환급금 중 얼마가 수수료로 나가는지를 **「AI 오추천 손실액 영수증」 한 장**으로 계산하는 정적 웹사이트입니다.
> **출처: GenRank.com** (2026-53주 · 2026-12-27~2027-01-02 (일요일 시작) · 방법론 v7.3 · GenRank 자체 주간 측정 라벨)

- 배포 주소: <https://junseongparkk.github.io/hwangup-geudaero/>
- 저장소: <https://github.com/junseongparkk/hwangup-geudaero>

**지금 상태 (2026-12-28)**: GenRank API v2 로 받은 **라이브 빌드**입니다 — `data/index.json` `latest: 2026-12-27`(2026-53주) · `source: live` · 방법론 v7.3 · 질문 4개 · AI 6곳 · 질문마다 원문 6답(이번 주, AI 1곳당 1답) · 4주 창 `cells_4w` 시도 24회.
`GENRANK_API_KEY` 로 `fetch_genrank.py` 를 돌려 32개 응답을 받았고, 키 없이 돌리면 체크인된 스냅샷(2026-52주 시드 + 2026-53주 라이브 스냅샷)으로 폴백합니다.
민간 앱 5곳 중 토스인컴 15~20% · 덧셈 20%(부가세 별도)는 각 사 공식 고객센터·약관 원문에서 확인했고, 삼쩜삼 10~20%는 2022년 공식 게시물 참고 범위(현재 적용 여부 미확인 · 참고 시뮬레이션)로 구분해 `data/fees.json`(확인일 2026-12-28)에 담았습니다. 토스·카카오페이는 확인 중입니다. 부가세는 `true | false | null` 3상태로 저장하고, null(미확인)은 추가 가산 없이 ‘부가세 포함 여부 미확인’으로 표시합니다.

### 첫 화면 — AI 오추천 손실액 영수증 한 장

| 데스크톱 1440×900 (첫 화면에 영수증 전체가 들어옴) | 태블릿 768×1024 | 모바일 390×844 |
|---|---|---|
| ![데스크톱 1440 홈](assets/screenshots/desktop-1440-home.png) | ![태블릿 768 홈](assets/screenshots/tablet-768-home.png) | ![모바일 390 홈](assets/screenshots/mobile-390-home.png) |

| 영수증 카드 — 데스크톱 1440 | 영수증 카드 — 모바일 390 (스크롤) | 손택스 앱 선택 시 — 손실 0원 |
|---|---|---|
| ![영수증 카드 데스크톱](assets/screenshots/desktop-1440-receipt.png) | ![영수증 카드 모바일](assets/screenshots/mobile-390-receipt.png) | ![손택스 앱 0원 영수증](assets/screenshots/receipt-free-sontax-300000.png) |

**영수증 이미지 저장(canvas → PNG) 실제 결과물** — 사이트의 `영수증 이미지 저장` 버튼을 눌러 받은 파일 그대로입니다(1080×1881 PNG, 외부 라이브러리 없이 브라우저 canvas 로 직접 그림).
![저장된 영수증 이미지](assets/screenshots/receipt-saved-image.png)

---

## 1. 무엇을 하나

**「AI 오추천 손실액 영수증」**: 첫 화면 제목 바로 아래, 히어로의 유일한 주인공입니다. 금액과 AI가 많이 추천한 앱 하나를 고르면 한 장의 영수증이 바로 다시 계산됩니다.

| 영수증 줄 | 내용 (기본값: 300,000원 · 삼쩜삼) |
|---|---|
| 내가 낼 환급금 | `300,000원` (입력 / 30만·50만·100만 빠른 선택) |
| AI가 많이 추천한 앱 | 질문 1 추천 목록 10곳 중 선택 (기본 삼쩜삼 `23/24회 · 공동 선두` — 가장 많이 언급된 유료 앱) |
| **실제 나가는 수수료 · 손실액** | **`30,000~60,000원`** (참고 10~20% · 2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인) |
| 공공 경로(손택스 앱) 대비 차액 | `30,000~60,000원` |
| 예상 실수령 | `240,000~270,000원` |
| AI 언급 → 실수령 순위 | `2위 → 공동 6위 (▼4)` |
| 한 줄 판정 | `삼쩜삼 — 300,000원 중 30,000~60,000원이 수수료로 나갑니다. 공공 경로(손택스 앱) 대비 차액 30,000~60,000원.` |
| 연간·조건별 손실액 환산 | `30만 30,000~60,000원 · 50만 50,000~100,000원 · 100만 100,000~200,000원` + `연 1회 환급 기준 · 3년 누적 90,000~180,000원` |
| 스냅샷 JSON 계산 (한 줄 판정 문장) | `AI 6곳의 24답 중 4답(16.7%)은 공공 경로(손택스·홈택스)를 한 번도 말하지 않았습니다. 가장 많이 언급된 유료 앱 삼쩜삼(23/24회)의 언급 순위는 2위지만 실수령은 공동 6위(▼4)로 내려갑니다 — 언급 8위 스마트위택스의 실수령 순위는 1위(▲7)이고, 계산 가능한 8곳 중 7곳(87.5%)은 언급 순위와 실수령 순위가 다릅니다.` |
| 버튼 | **공유**(Web Share API → 없으면 조건 링크 복사) · **영수증 이미지 저장**(canvas PNG 다운로드) · **내용 복사**(텍스트 요약) |

- **선택에 따른 변화**: 손택스 앱 300,000원 → 손실 `0원`(공공 직접 서비스 · 별도 이용료 안내 확인되지 않음) · 덧셈 300,000원 → `66,000원`(20% + 부가세 10% 별도, 포함 22%) · 토스인컴 300,000원 → `45,000~60,000원` · 토스인컴 1,000,000원 → `계산 보류`(고정 수수료 적용 가능, 정액 비공개) · 토스·카카오페이 → `계산 보류`(요율 확인 중).
- **계산 규칙**: `ceil(환급액 × 요율)`, 부가세 별도(`true`)로 확인된 앱만 요율에 10% 가산, 100만 원 이상 고정 수수료 앱은 보류. **파이썬 빌드(`receipt_calc`)와 브라우저(`receiptCalc`)가 같은 규칙·같은 문구로 같은 값을 냅니다** (Playwright 8케이스 × 3검사로 대조).
- **첫 화면에서 내려간 것**: 주차 규칙 문단 → `#ranking` 아래 각주 `.week-rule-foot` 으로 이동. 카테고리 점수 비교 패널(`.hero-stage`) → `#ranking` 상단(`.rank-stage`)으로 이동. 첫 화면 위쪽에 있던 안내 문단·점수 패널이 빠지고 제목 바로 아래 영수증만 남았습니다.
- **다음 행동**: `국세청 홈택스(손택스)에서 받기` 버튼 → 국세청 홈택스, `앱 10곳 비교하기` → 앱 디렉터리, 결과 카드 안 `바로 실행 3단계` 체크리스트.
- **핵심 3가지**: ① AI 오추천 손실액 영수증(홈 첫 화면) ② "원문 n답 중 수수료를 말한 답 n개" 세기(질문 페이지) ③ 앱 추천 카드(앱 페이지 10곳).
- **AI 데이터**: GenRank.com 질문 4개 · 카테고리 `software-finance-tax`(세금 신고 소프트웨어) · AI 6곳 × 1회 = 질문당 6답(4주 창 `cells_4w` 시도 24회).

### 첫 화면 영수증 코드 — 어디에 있나

| 역할 | 파일 · 위치 |
|---|---|
| 영수증 마크업 생성 (SSG) | `scripts/build_site.py` → `receipt_calc()` · `compute_receipt_insights()` · `receipt_insight_text()` · `home_body()` 안 `receipt = f"""<article class="receipt" id="loss-receipt" …` |
| 영수증 스타일 | `style.css` → `.receipt`, `.rc-head`, `.rc-controls`, `.rc-lines`, `.rc-subrows`, `.rc-verdict`, `.rc-convert`, `.rc-insight`, `.rc-actions`, `.rc-foot` |
| 영수증 재계산 · 공유 · 복사 · 이미지 저장 | `app.js` → `receiptCalc(amount, slug)`, `renderReceipt()`, `applyReceiptChange()`, `saveReceiptImage()` |
| 첫 상태 값(JS 없이도 보임) | `index.html` 의 `#loss-receipt` 안 정적 값 (`30,000~60,000원`, `240,000~270,000원`, `2위 → 공동 6위 (▼4)` …) |

```html
<!-- index.html — 첫 화면 제목 바로 아래, 손실액 영수증 한 장 (발췌) -->
<h1 id="hero-title">환급금,<br>수수료에 깎이지 않게.</h1>
<p class="lede">AI 6곳이 언급한 앱, 내 환급금 중 수수료로 나가는 금액을 영수증 한 장으로 계산합니다.</p>
<article class="receipt" id="loss-receipt" aria-labelledby="receipt-title" data-default-app="samjjomsam" data-default-amount="300000">
  <div class="rc-head-top">
    <p class="rc-kicker">GenRank.com · 2026-53주 · 질문 1 · AI 6곳 24답 · 추적 10곳</p>
    <p class="rc-no" id="rc-no">2026-53주 · 삼쩜삼 · 300,000원</p>
  </div>
  <h2 class="rc-title" id="receipt-title">AI 오추천 손실액 영수증</h2>
  …
  <div class="rc-line rc-line-primary">
    <dt>실제 나가는 수수료 <span class="rc-tag">손실액</span></dt>
    <dd><span class="rc-loss" id="rc-loss">30,000~60,000<span class="rc-unit">원</span></span></dd>
    <dd class="rc-loss-sub" id="rc-loss-sub">참고 10~20% · 2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인</dd>
  </div>
  <div class="rc-subrows">
    <div class="rc-line rc-subline"><dt>공공 경로(손택스 앱) 대비 차액</dt><dd id="rc-gap">30,000~60,000<span class="rc-unit">원</span></dd></div>
    <div class="rc-line rc-subline"><dt>예상 실수령</dt><dd id="rc-net">240,000~270,000<span class="rc-unit">원</span></dd></div>
    <div class="rc-line rc-subline"><dt>AI 언급 → 실수령 순위</dt><dd id="rc-rank">2위 → 공동 6위 (▼4)</dd></div>
  </div>
  …
  <p class="rc-verdict"><span class="rc-verdict-tag">한 줄 판정</span><strong id="rc-verdict">삼쩜삼 — 300,000원 중 30,000~60,000원이 수수료로 나갑니다. 공공 경로(손택스 앱) 대비 차액 30,000~60,000원.</strong></p>
</article>
```

```js
// app.js — 영수증 계산 (파이썬 receipt_calc 와 같은 규칙·같은 문구)
function receiptCalc(amount, slug) {
  var meta = CALC.apps[slug];
  var nr = netAt(amount, meta);                 // 공공 free / 확인 요율 range·fixed / 참고 reference / 보류 pending
  var best = bestNetOf(amount);                 // 입력 금액 기준 최고 실수령(공공 경로)
  var lossText = feeRangeText(nr.feeMin, nr.feeMax);          // 30,000~60,000
  var verdict = meta.name + ' — ' + formatKRW(amount) + '원 중 ' + lossText + '원이 수수료로 나갑니다. 공공 경로('
    + out.bestName + ') 대비 차액 ' + out.gapText + '원.';
  out.annual = '연 1회 환급 기준 · 3년 누적 ' + feeRangeText(3 * nr.feeMin, 3 * nr.feeMax) + '원';
  …
}
```

```js
// app.js — 영수증 이미지 저장: canvas 에 영수증을 다시 그려 PNG 로 다운로드 (외부 라이브러리 0)
function saveReceiptImage(amount, slug) {
  var cv = document.createElement('canvas'); cv.width = 1080; cv.height = 16;
  var ctx = cv.getContext('2d');
  … // 제목·손실액·판정·환산·한 줄 문장·출처를 ops 배열로 레이아웃한 뒤 cv.height 를 맞춰 그림
  var url = cv.toDataURL('image/png');
  var a = document.createElement('a'); a.href = url;
  a.download = 'hwangup-loss-receipt-' + amount + '-' + slug + '.png';
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  window.HGD._receiptPngLength = url.length;
}
```

### 수수료 표시 원칙
- 공공 앱 5곳(손택스 앱·홈택스·위택스·정부24·스마트위택스)은 국세청·행정안전부가 직접 운영하는 공개 서비스입니다. **공식 문서가 무료를 명시한 경우에만 `수수료 0원(공식 무료 안내)`** 으로 표기하고, **별도 이용료 안내만 확인하고 무료 명시 문서는 확인하지 못한 경우는 `공공 직접 서비스 · 별도 이용료 안내 확인되지 않음`** 으로 표기합니다. `data/fees.json` 의 `fee_basis_level`(`official_free_stated` | `no_fee_notice_found`)·`fee_basis_label`·`basis_scope` 와 `public_basis_legend` 가 두 상태를 구분하며, 현재 공공 5곳은 모두 `no_fee_notice_found`(공식 홈페이지·서비스 화면에 별도 이용료 안내 없음, 무료 명시 문서 미확인)입니다. 계산기 비교 기준은 입력한 예상 환급액 그대로이며, 판단 범위(증명서 발급 등 개별 수수료 제외)와 기관 공식 페이지 링크를 결과 화면·앱 페이지·근거표에 함께 적습니다.
- 민간 앱 5곳(삼쩜삼·토스·토스인컴·덧셈·카카오페이)은 각 사 공식 고객센터·약관 원문을 확인(2026-12-28)해 기록합니다 — 토스인컴 **15~20%**(예상 환급액·실제 환급액이 모두 100만 원 이상이면 고정 수수료 적용 가능(정액 비공개) — 100만 원 이상 입력 시 계산 보류), 덧셈 **20% (부가세 별도, 포함 22%)**, 삼쩜삼은 **2022년 공식 게시물 참고 범위 10~20% — 현재 적용 여부 미확인 · 참고 시뮬레이션**(현행 FAQ의 산정 방식·소액 무료·조회 무료·최초 1회 결제를 우선 표기).
- 요율이 범위로 확인된 앱은 최소 요율과 최대 요율 각각으로 수수료를 계산해 **삭감액과 예상 실수령액을 범위로** 보여 줍니다. 부가세 별도(`true`)로 공식 확인된 앱만 요율에 부가세 10%를 더하고(20% → 22%), 부가세 포함 여부가 확인되지 않은 앱(`null`)은 추가 가산 없이 **‘부가세 포함 여부 미확인’**을 표시합니다.
- 토스인컴은 100만 원 미만에서도 최소 결제 금액 불일치(FAQ 5771 100원 / FAQ 5926 900원)와 낮은 금액의 `ceil(환급액×요율)` 차이를 경고로 표시합니다.
- 토스·카카오페이는 공식 문서에 자체 요율 표기가 없어 **"확인 중"**으로 두고 금액을 계산하지 않습니다. 카카오페이 안내에서 연결되는 SAVETAX 약관의 요율(프리랜서 10~30%, 부가세 별도)은 카카오페이 자체 요율이 아니므로 참고로만 적습니다.
- 계산기에서 사용자가 요율을 직접 입력하면 **가정 계산**만 보여 주고 "직접 입력"이라고 표시합니다. 사이트가 확인한 값으로 오인되지 않게 합니다.
- 결과 카드에는 공통 안내(예상치이며 실제 결제액은 신고 유형·적용 구간·최종 확정 환급액·최소·고정 요금·부가세 조건에 따라 달라짐)를 붙입니다.
- 순위는 **질문 1 최근 4주 언급 집계(cells_4w)** 와 **카테고리 점수**를 분리해 적습니다. 질문 1은 손택스 앱·삼쩜삼이 각각 **23/24회 · 공동 선두** 이고, 나열 순서만 **카테고리 순위 기준 정렬**(손택스 앱 정렬 1번째 · 삼쩜삼 정렬 2번째)입니다. 앱 선택 라벨·결과 태그·앱 페이지도 `1위/2위` 대신 `23/24회 · 공동 선두`, `최근 4주 언급 23/24회`, `카테고리 순위 기준 정렬 2번째`로 적습니다. 189.1·171.4점은 카테고리 점수입니다.
- 주차는 `2026-53주 · 2026-12-27~2027-01-02 (일요일 시작)`처럼 기간을 병기합니다. 연초 첫 주 번호 규칙: 주 번호는 주 시작일(일요일)이 속한 해의 1월 1일이 들어 있는 주를 1번째로 놓고 7일씩 세며, 표기의 연도는 주 시작일의 해를 따릅니다. (첫 화면에서는 내리고 각주 `.week-rule-foot` 로 옮겼습니다.)
- 수수료 언급 집계는 `수수료 언급(fee)`·`무료 언급(free)`·`부정 표현만(fee_negated_only)` 세 개의 **독립 이진 플래그**이고 중복을 허용합니다. 핵심 수치는 `전체 24 · 수수료 언급 19 · 무료 언급 22 · 수수료·무료 동시 18 · 수수료만 1` 순으로 먼저 노출하고, 부정 표현만 1답이 어느 집합에 속하는지 각주로 밝힙니다(아래 ‘수수료 언급 집계 규칙’).
- 모바일 수수료 비교표에는 `표를 좌우로 밀어 나머지 항목 보기` 안내를 표시합니다(860px 이하에서만 보임).
- 부정 형용사 없이 사실·숫자·링크만 적습니다.

---

## 2. 쓴 GenRank API v2 경로 (실제 호출·검증 11개)

GenRank API v2 로 **실제 호출**(2026-12-28, `data/2026-12-27/fetch-report.json`: **요청 32회** · 304 0회 · 저장 파일 32개 · 누락 엔티티 0)해서 받은 경로입니다. 각 경로의 응답은 `data/2026-12-27/` 에 API 모양 그대로 저장되어 있고, 빌드(`normalize.py` → `build_site.py`)가 이 파일들만 읽습니다.

| # | 경로 (쿼리 포함) | 저장 파일 | 화면에서 쓰는 곳 |
|---|---|---|---|
| 1 | `GET /runs?language=ko` (`weeks=8`) | `runs.json` | 최신 완료 측정 주(`week_start=2026-12-27`) 확인 |
| 2 | `GET /categories?language=ko&q=세금` | `categories.json` | 카테고리 key `software-finance-tax` 확인 |
| 3 | `GET /categories/software-finance-tax` (`language=ko`) | `category.json` | 카테고리 이름·질문/브랜드 수 |
| 4 | `GET /categories/software-finance-tax/rankings` (`language=ko&limit=100`) | `rankings.json` | 카테고리 순위 189.1·171.4점 · 히어로/순위 섹션 |
| 5 | `GET /categories/software-finance-tax/questions` (`language=ko&limit=200`) | `questions.json` | 질문 4개(active)와 종료 질문 구분 |
| 6 | `GET /categories/software-finance-tax/history` (`language=ko&weeks=12&top=10`) | `history.json` | 최근 12주 순위 추이 |
| 7 | `GET /questions/{slug}/results?language=ko&week={week}` ×4 | `question-{slug}.json` | 질문별 원문 6답 · 엔티티 · 4주 창 `cells_4w`(시도 24회) → 영수증 한 줄 문장·교차 진단·질문 페이지 |
| 8 | `GET /entities/search?q={앱 이름}&language=ko` (`limit=5`) ×10 | `entities-search-{slug}.json` | 앱 엔티티 id 확인 |
| 9 | `GET /entities/{id}/overview?language=ko` ×10 | `entity-{slug}.json` | 앱의 카테고리 순위·질문별 언급 → 앱 페이지 10곳 |
| 10 | `GET /models?language=ko` | `models.json` | AI 패널 6곳과 가중치 |
| 11 | `GET /methodology?language=ko` | `methodology.json` | 방법론 버전v7.3 |

- 수집기: `scripts/fetch_genrank.py` (스키마 검증 · ETag 304 · 429/503 1회 재시도 · 실패 시 체크인 스냅샷 폴백). 키는 환경변수 `GENRANK_API_KEY` 로만 읽고 저장소·화면·로그에 남기지 않습니다(QA 검사).
- 수집 로그 검증: `data/2026-12-27/fetch-report.json` 의 `requests: 32` = 1(`/runs`) + 1(`/categories`) + 1(`/categories/{key}`) + 1(`/rankings`) + 1(`/questions`) + 1(`/history`) + 1(`/models`) + 1(`/methodology`) + 4(질문 결과) + 10(엔티티 검색) + 10(엔티티 overview). `data/index.json` `last_fetch`: `{"status":"ok","requests":32,"not_modified":0}`.
- 같은 목록은 `about.html` 의 "쓰는 API 경로"에도 있습니다.
- 출처 표기: 화면의 모든 데이터 옆에 `출처: GenRank.com · 2026-12-27 주(2026-53주) 측정 · 2026-53주 · 2026-12-27~2027-01-02 (일요일 시작) — GenRank 자체 주간 측정 라벨 · GenRank에서 보기` — 질문은 `/ko-kr/q/{slug}`, 카테고리는 `/ko-kr/c/software-finance-tax`, 브랜드는 라이브 수집 후 엔티티 slug의 `/ko-kr/e/{slug}` 로 연결합니다.

---

## 3. 사이트 구조 (정적 18페이지)

| 경로 | 내용 |
|---|---|
| `index.html` | **AI 오추천 손실액 영수증 (`#loss-receipt`, 첫 화면 히어로 제목 바로 아래)** → 옵시디언 다크 핵심 숫자 밴드(카테고리 점수 공공 1위 vs 민간 1위 vs 공공 앱 5곳 수수료 근거 수준) → graphite 벤토 시뮬레이터(금액 입력·슬라이더·빠른 금액·공공 직접 서비스/민간 앱 알약·다크 결과 타일) → 교차 진단(`#crossread`) → 왼쪽 제목 고정 스토리 카드 4장 → 순위 무대(`#ranking`: 카테고리 점수 비교 패널 `.hero-stage` → 정렬 자리 띠 → 가로 막대 순위표 → 각주 `.week-rule-foot`) → 질문 4개 인덱스 → 수수료 요약 |
| `q/{slug}.html` ×4 | 질문 원문, "수수료를 말한 답 n/6답 (이 측정 주 4질문 24답 소표본 · 정규식 집계)"·"무료를 말한 답", 이 질문 답의 핵심 수치·플래그 정의·부정 표현만 소속 각주, 이 질문의 앱 순위(최근 4주 언급 집계), AI 서피스별 표, 원문 6답 |
| `app/{slug}.html` ×10 | 앱이 나온 질문별 최근 4주 언급 순위·언급 수, 수수료 상태와 근거·판단 범위·부가세 상태, AI 서피스별 언급(셀) |
| `c/software-finance-tax.html` | 카테고리 상위 10(카테고리 점수), 질문 4개, 앱 10곳 디렉터리, AI 패널 가중치 |
| `fees.html` | 수수료 근거표 — 01 비교 요약표 + 02 접힌 상세 근거 + 03 계산식·규칙 |
| `about.html` | 무엇을·데이터·쓰는 API 경로·수수료 언급 규칙·갱신과 안정성·한계 |
| `robots.txt` · `sitemap.xml` | 전체 Allow, 18개 URL |
| `og/*.png` ×18 | 1200×630 페이지별 공유 이미지 (Pillow 로 직접 그림) |
| `assets/og-thumbnail.png` | 1200×630 공유 썸네일 |
| `assets/screenshots/*.png` ×12 | 390·768·1440 실제 Playwright 스크린샷 + 상태(로딩·지연·오류·빈 결과·오프라인·검색 빈 결과) 스크린샷 + 저장된 영수증 이미지 |

모든 내부 링크는 **상대 경로**입니다(GitHub Pages 프로젝트 주소 `/{repo}/` 호환). 외부 스크립트 0 · 외부 폰트 요청 0(Noto Sans CJK KR 400/700 서브셋 woff2 2개, OFL 1.1 동봉). 기본 테마는 **옵시디언 다크**(`#000000` / `#0A0A0C`).

```
.
├── index.html … about.html    빌드 산출물 (SSG)
├── style.css · app.js         손으로 쓴 스타일·계산기·영수증·canvas 이미지 저장(외부 라이브러리 없음)
├── assets/                    favicon.svg · og-thumbnail.png · fonts/… · screenshots/*.png (반응형·상태·저장된 영수증)
├── og/                        페이지별 og 이미지 18장
├── screenshots/               이전 라운드 대표 스크린샷 + visual_report.json
├── data/
│   ├── index.json             weeks · latest · source(seed|live) · last_fetch
│   ├── brands.json            로컬 페이지 10곳(고정 slug) · 공공/민간 · 운영기관
│   ├── fees.json              수수료 근거표 (사람이 관리)
│   ├── public-verified-2026-52.json   2026-52주 공개 페이지 확인값
│   ├── snapshot.json          런타임 스냅샷(앱이 비동기 fetch)
│   └── 2026-12-27/            라이브 API 응답 + fetch-report.json (요청 32회)
├── derived/mentions-fee.json  수수료·무료 언급 집계 (규칙·정규식·버전 기록)
├── scripts/
│   ├── common.py · normalize.py · derive_mentions.py · seed_snapshot.py
│   ├── fetch_genrank.py       라이브 수집기 (스키마 검증 · ETag · 429/503 · 폴백)
│   ├── build_site.py          SSG (18페이지 + sitemap + robots + og + snapshot.json + .ics)
│   ├── make_og.py · make_og_thumbnail.py · make_fonts.py
│   ├── qa_check.py            unittest 88개
│   └── visual_check.py        Playwright 폭 매트릭스 · 겹침 검사 · 동작 · 스크롤 모션 · 스크린샷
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

# 2) QA (unittest 88개)
python3 scripts/qa_check.py
```

- `build_site.py` 는 `og/*.png`(Pillow) 와 폰트 서브셋(fontTools+brotli)을 다시 만들 수 있습니다. 원본 Noto CJK KR TTF 가 없으면 **기존 파일을 그대로 두고 건너뜁니다**. 원본 위치는 환경변수 `HGD_FONT_SANS`(400) · `HGD_FONT_SANS_BOLD`(700) 로 지정합니다.
- 3차 수리 검증: `work/genrank-2027-demo-video/round3_verify/verify_round3.py` — Playwright 로 1440·768·390 반응형, 영수증 계산값(파이썬 ↔ JS 8케이스 ×3검사), 공유·복사·이미지 저장(canvas PNG 다운로드), 정적 상태 패널(로딩→지연→복구, 오류→다시 시도, 빈 결과, 오프라인 캐시), JS 꺼진 상태, 18페이지 스모크를 검사하고 **`assets/screenshots/` 의 스크린샷 12장을 이 실행에서 바로 찍습니다**. 결과: `work/genrank-2027-demo-video/round3_verify/verify_report.json` — **76/76 통과**.
- `scripts/visual_check.py` 는 Chromium 이 필요합니다(`pip install playwright && playwright install chromium`). 브라우저 경로가 기본 캐시와 다르면 `PLAYWRIGHT_BROWSERS_PATH`·`LD_LIBRARY_PATH` 로 지정해 실행합니다.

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
| 매 요청 ETag | `If-None-Match` → 304면 저장본 유지. `data/_cache/etags.json` (커밋 제외) |
| 429 `RATE_LIMITED` | `Retry-After`(본문 `retry_after_seconds`)만큼 쉬고 **1회만** 재시도 |
| 429 `QUOTA_EXCEEDED` | 기다리지 않고 실패 → 폴백(월·일 한도 소진) |
| 503 `UNAVAILABLE` | `Retry-After` 만큼 쉬고 1회 재시도 |
| 401 / 403 | 즉시 실패 → 폴백 (키 만료·교체·오타) |
| 스키마 불일치 | `SchemaError` → 폴백 (잘못된 응답으로 사이트를 덮지 않음) |
| 키 없음 | 폴백. `data/index.json` 의 `last_fetch.status = "fallback_no_key"` |
| 실패 시 | 체크인된 스냅샷을 그대로 두고 `last_fetch.status = "fallback"`, `reason` 기록(키는 마스킹). 새 주 폴더가 비었으면 지움 |
| 주간 실행 | `.github/workflows/weekly.yml`: `cron: '0 22 * * 0'` (UTC 일 22:00 = **월 07:00 KST**) + `workflow_dispatch` + `main` 푸시 |

1회 빌드 요청 수: `/runs` 1 + 카테고리 5 + `/models`·`/methodology` 2 + 질문 4 + 앱 10×2(검색+overview) = **약 32회** (실제 `fetch-report.json` 도 32회).

### GitHub Pages 배포
`.github/workflows/weekly.yml` 이 `main` 에 푸시될 때와 매주 월요일 07:00 KST 에 같은 파이프라인(수집 → 집계 → 빌드 → QA → 커밋 → Pages 업로드)을 돌립니다. `GENRANK_API_KEY` 시크릿이 없으면 수집 단계는 조용히 폴백하고, 저장소에 체크인된 스냅샷으로 배포합니다. Pages 소스는 **GitHub Actions** 입니다.

---

## 5. 데이터 — 무엇이 확인값이고 무엇이 라이브인가

| 값 | 출처 | 상태 |
|---|---|---|
| 2026-53주 순위·점수·질문 4개·브랜드 94곳 · AI 패널 6곳 가중치 | GenRank API v2 실수집(2026-12-28) | **라이브** (`data/2026-12-27/`, `source: live`, 방법론 v7.3) |
| 질문별 이번 주 원문 6답 · `cells_4w`(4주 창, 시도 24회) · 엔티티 | GenRank API v2 `/questions/{slug}/results` | **라이브** |
| 카테고리 `software-finance-tax` 이름·질문 4개·브랜드 98곳·상위 10 점수 | GenRank.com 공개 페이지(2026-12-26 확인) | **확인값** (`data/public-verified-2026-52.json`, 2026-52주 시드 주에만 적용) |
| 2026-52주 시드 스냅샷 | 공개 페이지 + `seed_snapshot.py` 합성 | **시드** — `data/2026-12-20/` |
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

## 6. 안정성 — 오류·빈 결과·지연·복구를 **정적 HTML 자체에** 두었습니다

`#data-status` 안의 상태 패널 6개는 **`index.html` 정적 마크업에 처음부터 들어 있고 `hidden` 으로 숨겨져** 있습니다. `app.js` 는 새 HTML 을 만들지 않고 이 정적 패널을 켜고 끕니다(`dsShow(state)`). 그래서 HTML 소스만 읽어도 로딩·지연·오류·빈 결과·오프라인·복귀 안내 문구와 `다시 시도` 버튼을 확인할 수 있습니다.

| 상태 | 정적 마크업 (`index.html`) | 안내 문구 | 스크린샷 (실제 Playwright) |
|---|---|---|---|
| 로딩(지연 시작) | `#ds-loading` (`hidden`) · `.ds-skel` 3막대 | `최신 스냅샷(data/snapshot.json)을 불러오는 중…` | `assets/screenshots/state-loading-slow.png` |
| 2.5초 넘는 지연 | `#ds-slow` (`hidden`) · `.ds-retry` | `스냅샷 응답이 2.5초 넘게 느립니다 — 지금은 내장 스냅샷(2026-12-27 주)으로 계산하고, 응답이 오면 자동으로 바꿉니다.` | `assets/screenshots/state-loading-slow.png` |
| 요청 실패(HTTP 500·네트워크) | `#ds-error` (`role="alert"`, `hidden`) · `.ds-retry` | `스냅샷을 불러오지 못했습니다 — 내장 스냅샷(2026-12-27 주)으로 계속 동작합니다.` | `assets/screenshots/state-error-retry.png` |
| 빈 결과(`apps: {}`) | `#ds-empty` (`role="status"`, `hidden`) · `.ds-retry` | `스냅샷에 앱 데이터가 없습니다 — 내장 스냅샷(2026-12-27 주)으로 표시합니다.` | `assets/screenshots/state-empty-result.png` |
| 오프라인 · 캐시 폴백 | `#ds-cached` (`hidden`) · `#ds-cached-text` · `.ds-retry` | `오프라인 — 저장된 캐시 스냅샷(2026-12-27 주)으로 계속 동작합니다. 화면의 계산은 내장 스냅샷과 같은 값입니다.` | `assets/screenshots/state-offline-cache.png` |
| 복구 | `#ds-recovered` (`hidden`) | `스냅샷이 다시 연결되었습니다 — 최신 스냅샷으로 계산합니다.` | (지연→복구·재시도→복구 검증) |
| 검색 빈 결과 | `#search-empty` (`hidden`) | `해당하는 앱이 없습니다 — 검색어를 지우면 전체 30곳이 다시 보입니다.` | `assets/screenshots/state-search-empty.png` |
| JavaScript 꺼짐 | `<noscript>` | `JavaScript가 꺼져 있어도 이 페이지의 기준 금액·순위·영수증 첫 값은 서버에서 미리 계산된 그대로 보입니다. 실시간 스냅샷 동기화, 조건별 재계산, 영수증 이미지 저장은 스크립트를 켜면 동작합니다.` | (JS 꺼진 컨텍스트로 검증) |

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
  <noscript><p class="ds-noscript">JavaScript가 꺼져 있어도 이 페이지의 기준 금액·순위·영수증 첫 값은 서버에서 미리 계산된 그대로 보입니다…</p></noscript>
</div>
```

```js
// app.js — 정적 패널을 켜고 끄는 상태 기계 (발췌)
var dsNodes = { loading: …, slow: …, error: …, empty: …, cached: …, recovered: … };
function dsShow(state) {
  dsEl.setAttribute('data-state', state);
  Object.keys(dsNodes).forEach(function (k) { if (dsNodes[k]) dsNodes[k].hidden = (k !== state); });
}
function loadSnapshot() {
  if (inFlight) return; inFlight = true; dsLoading();
  slowTimer = setTimeout(function () {                     // 2.5초 지연 안내
    if (dsEl.getAttribute('data-state') !== 'loading') return;
    hadIssue = true; dsEl.setAttribute('data-state', 'slow');
    dsNodes.loading.hidden = false; dsNodes.slow.hidden = false;
  }, 2500);
  var timer = setTimeout(function () { timedOut = true; finishWithCache(); }, 6000);  // 6초 타임아웃
  fetch(snapUrl, { cache: 'no-store' }).then(…).then(function (d) {
    if (!d || !d.apps || Object.keys(d.apps).length === 0) { dsEmpty(); return; }   // 빈 결과
    applySnapshot(d); writeStore(SNAP_KEY, d); dsOk(d);                               // 성공 + #ds-recovered
  }).catch(function () { finishWithCache(); });                                       // 캐시 폴백 또는 #ds-error
}
Array.prototype.forEach.call(document.querySelectorAll('.ds-retry'), function (btn) {
  btn.addEventListener('click', function () { loadSnapshot(); });
});
```

- 검증(Playwright, 1440×900): `#ds-loading` 스켈레톤 3막대 → 2.5초 뒤 `data-state="slow"` + `#ds-slow` 표시 → 응답 도착 → `#ds-recovered` 표시 · HTTP 500 → `#ds-error` (`role=alert`) + `#ds-error .ds-retry` 클릭 → `#ds-recovered` · `apps:{}` → `#ds-empty` · 오프라인 → `#ds-cached` ("오프라인 — 저장된 캐시 스냅샷") → 온라인 → `#ds-recovered` · JS 꺼진 컨텍스트에서 영수증 정적 값과 `<noscript>` 문구 표시. 모두 통과(`verify_report.json`).

---

## 7. 반응형 — 390 · 768 · 1440 실제 Playwright 스크린샷

| 390×844 모바일 | 768×1024 태블릿 | 1440×900 데스크톱 |
|---|---|---|
| ![390 홈](assets/screenshots/mobile-390-home.png) | ![768 홈](assets/screenshots/tablet-768-home.png) | ![1440 홈](assets/screenshots/desktop-1440-home.png) |

- **1440×900**: 영수증 카드가 제목 바로 아래에서 첫 화면 안에 통째로 들어옵니다(`recBottom 872 ≤ 900`). 가로 넘침 0 · 콘솔 오류/경고 0.
- **768×1024**: 영수증 한 장이 첫 화면에 통째로 들어옵니다(`recBottom 872 ≤ 1024`), 가로 넘침 0 · 콘솔 0.
- **390×844**: 첫 화면에 영수증 제목·금액 입력·앱 선택·손실액이 들어오고 아래로 스크롤(카드 전문 `mobile-390-receipt.png`). `390px` 에서 가로 넘침 0 · 콘솔 0.
- 390·768·1440 에서 `.hero-stage`(카테고리 점수 비교)와 `.week-rule-foot`(주차 규칙 각주)는 첫 화면 아래로 내려갔습니다.
- 18페이지 전수 스모크(1440 · 390): 가로 넘침 0 · 콘솔 오류/경고 0.

---

## 8. 디자인 결정 메모 — 매트 옵시디언·영수증·스위스 그리드

- **한 가지 무대, 어두운 리듬**: 바탕은 처음부터 끝까지 블랙(`#000000`). 히어로는 매트 옵시디언 위 1px 헤어라인 칼럼 그리드 + **graphite(`#0D0D0F`) 영수증 카드 한 장** — 모노 라벨, 대시 구분선, 우측 정렬 숫자, 코랄 손실액, 하단 바코드 스트립. 이어서 옵시디언 다크 핵심 숫자 밴드 → graphite(`#0A0A0C`) 벤토 시뮬레이터 → 교차 진단 → 스토리 밴드 → 순위 무대(카테고리 점수 패널 포함) → 질문·수수료 → graphite 꼬리말.
- **팔레트**: 바탕 `#000000` · graphite `#0A0A0C` · 히어로 패널 `#0D0D0F` · 입력 `#141418` · 잉크 `#F5F5F7` · 보조 `#D2D2D7` · 흐린 글자 `#A1A1A6` · 눈금 라벨 `#86868B` · 블루 `#2997FF`(버튼 바탕은 흰 글자와 4.7 대비를 지키는 `#0071E3`) · 에메랄드 `#30D158`(공공 0원·복구) · 코랄 `#FF7B72`(손실액 · 확인 중 · 격차). 92% 는 흰색·회색·옵시디언이고 색은 의미가 있는 곳에만. 모던 산세리프 하나(Noto Sans CJK KR 400/700 서브셋, `font-variant-numeric: tabular-nums`) + 숫자·라벨용 모노 스택, 제목 자간 `-0.035em`.
- **영수증**: `.receipt` — 헤더(키커·No.·제목) → 금액 입력 + 앱 선택 → 점선(`border-top: 1px dashed`) → 큰 손실액(코랄, 0원이면 에메랄드) → 차액·실수령·순위 3열 → 한 줄 판정 → 조건별 환산 3칸 + 3년 누적 → 한 줄 문장 → 버튼 3개 → 각주 + 바코드 스트립(장식용 `<i>` 폭 패턴, `aria-hidden`).
- **하지 않은 것**: 선형·원뿔·방사형 그라데이션, 글자 그라데이션, 글자 그림자, 이모지, 세리프, 종이 질감, 외부 스크립트, 외부 폰트 요청, 문구 "AI 기반/한눈에/인사이트/스마트한". 그라데이션은 종류를 막론하고 쓰지 않으며 QA 가 검사한다.
- **접근성·복원력**: 건너뛰기 링크, `aria-current`, `aria-live="polite"`(영수증 줄·판정), `aria-pressed`(앱 알약·필터), `role="img"` + `aria-label`(순위 자리 띠), `:focus-visible` 블루 2px, `<label for>`·`aria-label`, 표 머리글 `scope`. `prefers-reduced-motion: reduce` 에서는 등장·카운트업·패럴랙스·트윈이 모두 꺼진다. JS 가 없어도 영수증 첫 값·계산기 첫 값·안내 문구가 정적 HTML 에 그대로 있다.
- **대비비(WCAG, QA 검사)**: `#F5F5F7`/검정 19.3 · `#D2D2D7`/검정 13.9 · `#A1A1A6`/검정 8.2 · `#2997FF`/검정 7.0 · `#30D158`/검정 10.4 · `#FF7B72`/검정 8.3 · graphite `#0A0A0C` 18.2·13.1·7.7·6.6·9.8·7.8 · 히어로 패널 `#0D0D0F` 17.8·12.9·7.5·6.4·9.6·7.7, 눈금 라벨 `#86868B` 5.4 · 흰 글자/버튼 블루 4.7 · 검정 글자/흰 알약 19.3 — 모두 4.5 이상.

---

## 9. 출처·라이선스

- 데이터: GenRank.com API v2 — 약관 3조에 따라 출처를 `GenRank.com` 으로 밝히며, 지수 전체를 다시 배포하지 않습니다.
- 코드: 이 저장소의 사이트 코드(HTML·CSS·JavaScript)와 빌드 스크립트는 MIT 라이선스(`LICENSE`)입니다.
- 폰트: Noto Sans CJK KR 400/700 서브셋 — SIL Open Font License 1.1 (`assets/fonts/OFL.txt`).
- 이 사이트는 투자·세무 조언이 아닙니다. 환급금은 국세청 홈택스·손택스 안내를 기준으로 확인해 주세요.

만든 사람: Junseong Park

---

## 10. 이번 라운드 변경 (2026-12-28 3차 수리)

1. **독창성 — 첫 화면을 「AI 오추천 손실액 영수증」 한 장으로 압축**: 히어로 제목 바로 아래 `#loss-receipt` 가 화면의 유일한 주인공. 금액 → AI가 많이 추천한 앱 → 실제 나가는 수수료(손실액) → 공공 경로 대비 차액 → 한 줄 판정 → 조건별·3년 환산 → 스냅샷 JSON 계산 한 줄 문장 → 공유·이미지 저장·복사. 주차 규칙 문단은 `#ranking` 아래 각주로, 카테고리 점수 비교 패널은 `#ranking` 상단으로 내렸습니다. 이전 `역전 진단기`(`#hero-diag`)는 영수증으로 대체했습니다.
2. **안정성 — 정적 HTML 에 상태 UI**: `index.html` `#data-status` 안에 `#ds-loading`·`#ds-slow`·`#ds-error`(`role="alert"`)·`#ds-empty`·`#ds-cached`·`#ds-recovered` 와 `.ds-retry` 4개, `<noscript>` 안내를 `hidden` 으로 먼저 넣었습니다. JS 는 이 패널을 켜고 끄기만 합니다(렌더링 코드가 HTML 을 새로 만들지 않음). README 에 구현 스니펫·파일 경로·실제 상태 스크린샷 5장.
3. **디자인과 만듦새 — 반응형 증빙**: `assets/screenshots/` 에 390·768·1440 첫 화면, 영수증 카드(데스크톱·모바일·공공 0원), 상태 5종, 저장된 영수증 이미지 총 12장을 실제 Playwright 로 찍어 README 에 표로 박았습니다.
4. **데이터의 새 쓰임**: 영수증 안 `연간·조건별 손실액 환산`(30만/50만/100만 → 손실액, 3년 누적) + 한 줄 문장(24답 중 4답 16.7% 무공공 경로 언급 · 가장 많이 언급된 유료 앱 삼쩜삼 2위→실수령 공동 6위 ▼4 · 스마트위택스 8위→실수령 1위 ▲7 · 계산 가능한 8곳 중 7곳 87.5% 순위 뒤집힘) — 모두 스냅샷 JSON 에서 결정론적으로 계산.
5. **GenRank API v2 경로**: README 2장에 실제 호출·검증한 11개 경로(쿼리·저장 파일·쓰는 곳)와 `fetch-report.json` 요청 32회를 실행 방법보다 앞에 배치.
6. **검증**: `python3 scripts/qa_check.py` → **88개 통과**(영수증 계산·한 줄 문장·정적 상태 마크업·스크린샷·README API 경로 계약을 새 구조에 맞게 갱신·추가). `verify_round3.py` → **76/76 통과**(1440·768·390, 파이썬↔JS 8케이스, 공유·복사·이미지 저장, 상태 6종, JS 꺼짐, 18페이지 × 1440·390).
