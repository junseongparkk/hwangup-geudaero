/* 환급 그대로 — 계산기·순위 필터·스크롤 모션. 외부 라이브러리 없음. */
(function () {
  'use strict';

  var docEl = document.documentElement;
  docEl.classList.add('js');

  var REDUCE = false;
  try {
    REDUCE = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  } catch (e) { REDUCE = false; }

  function toDigits(str) {
    return String(str || '').replace(/[^0-9]/g, '').slice(0, 12);
  }

  function parseAmount(str) {
    var d = toDigits(str);
    return d ? parseInt(d, 10) : 0;
  }

  function formatKRW(n) {
    return Math.round(n).toLocaleString('ko-KR');
  }

  function parseRate(str) {
    var clean = String(str || '').replace(',', '.').replace(/[^0-9.]/g, '');
    if (!clean) return null;
    var v = parseFloat(clean);
    if (isNaN(v) || v < 0) return null;
    return Math.min(v, 100);
  }

  function calcFee(amount, ratePercent) {
    return Math.ceil(amount * ratePercent / 100);
  }

  // 부가세 3상태(true | false | null): true(별도 확인)일 때만 요율에 10%를 더한다.
  // false는 ‘별도 아님 확인’, null은 ‘미확인’ — 추가 가산하지 않고 결과에 미확인을 표시한다.
  function effectiveRate(ratePercent, vatSeparate) {
    if (vatSeparate !== true) return ratePercent;
    return Math.round(ratePercent * 1.1 * 100) / 100;
  }

  function feeRange(amount, minRate, maxRate, vatSeparate) {
    var lo = calcFee(amount, effectiveRate(minRate, vatSeparate));
    var hi = calcFee(amount, effectiveRate(maxRate, vatSeparate));
    return { min: lo, max: hi };
  }

  function rateText(r) {
    return String(Math.round(r * 100) / 100);
  }

  function easeOutCubic(t) { return 1 - Math.pow(1 - t, 3); }

  // 테스트·디버그용
  window.HGD = { toDigits: toDigits, parseAmount: parseAmount, formatKRW: formatKRW, parseRate: parseRate,
                 calcFee: calcFee, effectiveRate: effectiveRate, feeRange: feeRange };

  // ------------------------------------------------------------------ 계산기
  var form = document.getElementById('calc-form');
  if (form) {
    var dataEl = document.getElementById('calc-data');
    var data = dataEl ? JSON.parse(dataEl.textContent) : { apps: {} };
    var amountInput = document.getElementById('amount');
    var amountRange = document.getElementById('amount-range');
    var quickButtons = document.querySelectorAll('.amount-quick .q-amt');
    var appSelect = document.getElementById('app-select');
    var appPills = document.querySelectorAll('.app-pill');
    var wholeEl = document.getElementById('result-whole');
    var appNameEl = document.getElementById('result-app-name');
    var appTagEl = document.getElementById('result-app-tag');
    var feeLineEl = document.getElementById('result-fee-line');
    var netEl = document.getElementById('result-net');
    var basisEl = document.getElementById('result-basis');
    var warnEl = document.getElementById('result-warn');
    var hypoBox = document.getElementById('hypo-box');
    var hypoInput = document.getElementById('hypo-rate');
    var hypoClear = document.getElementById('hypo-clear');
    var resultBox = document.getElementById('sim-result');

    var rangeMax = amountRange ? (parseInt(amountRange.max, 10) || 2000000) : 2000000;

    var appMeta = function (slug) {
      return data.apps[slug] || { name: '', kind: 'private', fee_status: 'needs_verification', rank: null };
    };

    var wholeCurrent = 300000;
    var wholeRaf = 0;

    function setWhole(target, hasAmount) {
      if (wholeRaf) { cancelAnimationFrame(wholeRaf); wholeRaf = 0; }
      var from = wholeCurrent;
      if (REDUCE || from === target) {
        wholeCurrent = target;
        wholeEl.textContent = hasAmount ? formatKRW(target) : '0';
        return;
      }
      var t0 = null, dur = 340;
      var step = function (ts) {
        if (t0 === null) t0 = ts;
        var p = Math.min(1, (ts - t0) / dur);
        var val = Math.round(from + (target - from) * easeOutCubic(p));
        wholeCurrent = val;
        wholeEl.textContent = hasAmount ? formatKRW(val) : '0';
        if (p < 1) {
          wholeRaf = requestAnimationFrame(step);
        } else {
          wholeCurrent = target;
          wholeEl.textContent = hasAmount ? formatKRW(target) : '0';
          wholeRaf = 0;
        }
      };
      wholeRaf = requestAnimationFrame(step);
    }

    var feeCurrent = 0;
    var feeRaf = 0;

    // 공공 무료 또는 직접 입력 요율의 숫자를 부드럽게 굴린다.
    function renderFeeNumber(cls, head, target, tail) {
      if (feeRaf) { cancelAnimationFrame(feeRaf); feeRaf = 0; }
      feeLineEl.className = 'r-fee ' + cls;
      if (REDUCE || feeCurrent === target) {
        feeCurrent = target;
        feeLineEl.innerHTML = head + '<span class="num" id="result-fee-num">' + formatKRW(target) + '</span>' + tail;
        return;
      }
      var from = feeCurrent;
      feeLineEl.innerHTML = head + '<span class="num" id="result-fee-num">' + formatKRW(from) + '</span>' + tail;
      var numEl = document.getElementById('result-fee-num');
      var t0 = null, dur = 340;
      var step = function (ts) {
        if (t0 === null) t0 = ts;
        var p = Math.min(1, (ts - t0) / dur);
        var val = Math.round(from + (target - from) * easeOutCubic(p));
        feeCurrent = val;
        if (numEl) numEl.textContent = formatKRW(val);
        if (p < 1) {
          feeRaf = requestAnimationFrame(step);
        } else {
          feeCurrent = target;
          if (numEl) numEl.textContent = formatKRW(target);
          feeRaf = 0;
        }
      };
      feeRaf = requestAnimationFrame(step);
    }

    function stopFeeNumber() {
      if (feeRaf) { cancelAnimationFrame(feeRaf); feeRaf = 0; }
      feeCurrent = 0;
    }

    var syncPills = function (slug) {
      Array.prototype.forEach.call(appPills, function (btn) {
        var on = btn.getAttribute('data-app') === slug;
        btn.classList.toggle('is-on', on);
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
    };

    var syncRange = function (amount) {
      if (amountRange) {
        amountRange.value = String(Math.max(0, Math.min(rangeMax, amount)));
      }
    };

    var pulseTimer = 0;
    var pulseResult = function () {
      if (!resultBox || REDUCE) return;
      resultBox.classList.remove('is-swap');
      void resultBox.offsetWidth;
      resultBox.classList.add('is-swap');
      clearTimeout(pulseTimer);
      pulseTimer = setTimeout(function () { resultBox.classList.remove('is-swap'); }, 520);
    };

    var update = function () {
      var digits = toDigits(amountInput.value);
      var hasAmount = digits !== '';
      var amount = hasAmount ? parseInt(digits, 10) : 0;
      setWhole(hasAmount ? amount : 0, hasAmount);
      syncRange(amount);

      var meta = appMeta(appSelect.value);
      appNameEl.textContent = meta.name;
      appTagEl.textContent = (meta.kind === 'public' ? '공공' : '민간')
        + (meta.mention_label ? ' · ' + meta.mention_label
          : (meta.rank ? ' · 질문 1 ' + meta.rank + '번째' : ''));
      appTagEl.className = 'tag tag-' + meta.kind;
      var rSrc = document.getElementById('result-genrank');
      if (rSrc) {
        if (meta.genrank_url) {
          rSrc.href = meta.genrank_url;
          rSrc.textContent = meta.name + ' GenRank 원문 ↗';
          rSrc.hidden = false;
        } else {
          rSrc.hidden = true;
        }
      }
      syncPills(appSelect.value);
      if (warnEl) { warnEl.hidden = true; warnEl.textContent = ''; }

      if (meta.fee_status === 'public_free') {
        hypoBox.hidden = true;
        var pubBasis = meta.fee_basis_label || '공공 직접 서비스 · 별도 이용료 안내 확인되지 않음';
        var pubShort = pubBasis.replace('공공 직접 서비스 · ', '');
        if (hasAmount) {
          renderFeeNumber('is-free', pubShort + ' — 그대로 ', amount, '원');
        } else {
          stopFeeNumber();
          feeLineEl.className = 'r-fee is-free';
          feeLineEl.textContent = pubShort + ' — 그대로 받습니다';
        }
        netEl.textContent = (meta.operator ? meta.operator + ' ' : '') + '공개 서비스입니다. 그대로 받는 금액과 차이가 없습니다.';
        if (basisEl) {
          basisEl.textContent = meta.basis_scope ? '판단 범위: ' + meta.basis_scope : pubBasis;
          basisEl.hidden = false;
        }
        return;
      }

      hypoBox.hidden = false;
      var rate = parseRate(hypoInput.value);
      if (rate !== null) {
        var fee = calcFee(amount, rate);
        renderFeeNumber('is-hypo', '수수료 ', fee, '원 (요율 ' + rate + '%, 직접 입력)');
        netEl.textContent = '받는 금액 ' + formatKRW(amount - fee) + '원 · 그대로 받을 때와의 차이 ' + formatKRW(fee) + '원';
        if (basisEl) {
          basisEl.textContent = '직접 입력한 요율은 이 사이트가 확인한 값이 아닙니다.';
          basisEl.hidden = false;
        }
        return;
      }

      var verified = (meta.fee_status === 'verified_range' || meta.fee_status === 'verified_fixed'
                      || meta.fee_status === 'historical_official_range');
      if (verified) {
        var isRef = meta.fee_status === 'historical_official_range';
        var threshold = meta.fixed_fee_threshold_krw || 0;
        if (threshold && amount >= threshold) {
          // 예상 환급액이 100만 원 이상이면 실제 환급액도 100만 원 이상인지 알 수 없어 곱셈 계산을 보류한다.
          stopFeeNumber();
          feeLineEl.className = 'r-fee is-pending';
          feeLineEl.textContent = '고정 수수료 적용 가능(정액 비공개) — 실제 금액은 결제 화면 확인';
          netEl.textContent = '예상 환급액·실제 환급액이 모두 ' + formatKRW(threshold) + '원 이상이면 금액 크기와 관계없이 고정 수수료가 적용됩니다(정액 비공개). 15~20% 단순 곱셈으로 계산하지 않습니다.';
          if (basisEl) {
            var hh = [];
            if (meta.rate_basis) hh.push(meta.rate_basis);
            if (meta.checked_at) hh.push('확인일 ' + meta.checked_at);
            if (meta.vat_separate === null) hh.push('부가세 포함 여부 미확인');
            if (meta.relation_note) hh.push(meta.relation_note);
            basisEl.textContent = hh.join(' · ');
            basisEl.hidden = !hh.length;
          }
          if (warnEl) {
            var minVals = meta.min_payment_krw_values || [100, 900];
            warnEl.textContent = '최소 결제 금액이 FAQ 5771에는 ' + formatKRW(minVals[0]) + '원, FAQ 5926에는 '
              + formatKRW(minVals[1]) + '원으로 다르게 적혀 있습니다. 예상 환급액이 100만 원 이상이어도 실제 환급액이 100만 원 미만이면 15~20%가 적용될 수 있습니다. 실제 금액은 결제 화면과 약관에서 확인하세요 · 부가세 포함 여부 미확인.';
            warnEl.hidden = false;
          }
          return;
        }
        var lo = meta.fee_status === 'verified_fixed' ? meta.rate : meta.rate_min;
        var hi = meta.fee_status === 'verified_fixed' ? meta.rate : meta.rate_max;
        if (lo != null && hi != null) {
          var fees = feeRange(amount, lo, hi, meta.vat_separate === true);
          var feeText = (fees.min === fees.max)
            ? formatKRW(fees.min)
            : formatKRW(fees.min) + '~' + formatKRW(fees.max);
          var rateNote;
          if (meta.vat_separate === true) {
            rateNote = ' (요율 ' + rateText(lo) + '% + 부가세 10%)';
          } else if (isRef) {
            rateNote = '';
          } else if (meta.fee_status === 'verified_range') {
            rateNote = ' (요율 ' + rateText(lo) + '~' + rateText(hi) + '%)';
          } else {
            rateNote = ' (요율 ' + rateText(lo) + '%)';
          }
          stopFeeNumber();
          feeLineEl.className = 'r-fee ' + (isRef ? 'is-ref' : (fees.min === fees.max ? 'is-fixed' : 'is-range'));
          if (isRef) {
            // 제목: 참고 시뮬레이션 / 결과: 수수료 예상 범위 30,000~60,000원 / 근거: 아래 r-basis 줄
            feeLineEl.innerHTML = '<span class="r-ref-title">참고 시뮬레이션</span>수수료 예상 범위 '
              + '<span class="num" id="result-fee-num">' + feeText + '</span>원';
          } else {
            feeLineEl.innerHTML = '수수료 '
              + '<span class="num" id="result-fee-num">' + feeText + '</span>원' + rateNote;
          }
          if (fees.min === fees.max) {
            netEl.textContent = (isRef ? '참고: ' : '') + '삭감액 ' + formatKRW(fees.min) + '원 · 예상 실수령액 ' + formatKRW(amount - fees.min) + '원';
          } else {
            netEl.textContent = (isRef ? '참고: ' : '') + '삭감액 ' + formatKRW(fees.min) + '~' + formatKRW(fees.max) + '원 · 예상 실수령액 '
              + formatKRW(amount - fees.max) + '~' + formatKRW(amount - fees.min) + '원';
          }
          if (basisEl) {
            var hits = [];
            if (isRef) {
              hits.push('2022년 공식 게시물의 ' + rateText(lo) + '~' + rateText(hi) + '% 참고 범위 · 현재 적용 여부 미확인');
            } else if (meta.rate_basis) {
              hits.push(meta.rate_basis);
            }
            if (meta.checked_at) hits.push('확인일 ' + meta.checked_at);
            if (meta.vat_separate === null) hits.push('부가세 포함 여부 미확인');
            if (meta.relation_note) hits.push(meta.relation_note);
            basisEl.textContent = hits.join(' · ');
            basisEl.hidden = !hits.length;
          }
          if (warnEl) {
            if (isRef) {
              warnEl.textContent = '2022년 공식 게시물 참고 범위로 현재 적용 여부가 확인되지 않았습니다. 현행 고객센터 FAQ는 신고 유형·공제 반영 여부·최종 결정 환급액 등을 종합해 이용료를 정한다고 안내하며 구체 숫자 요율을 제시하지 않습니다. 예상 환급액 조회·소액 환급은 무료, 실제 이용료는 최종 확정 환급액 기준 최초 1회 결제 · 부가세 포함 여부 미확인.';
              warnEl.hidden = false;
            } else if (threshold) {
              warnEl.textContent = '예상 환급액·실제 환급액이 모두 100만 원 이상이면 고정 수수료가 적용됩니다(정액 비공개). 최소 결제 금액이 FAQ 5771에는 100원, FAQ 5926에는 900원으로 다르게 적혀 있고, 낮은 금액에서는 ceil(환급액×요율) 결과가 실제 결제액과 다를 수 있습니다. 신고 유형·결제 방식에 따라 달라질 수 있습니다 · 부가세 포함 여부 미확인.';
              warnEl.hidden = false;
            }
          }
          return;
        }
      }

      stopFeeNumber();
      feeLineEl.className = 'r-fee is-pending';
      feeLineEl.textContent = '수수료율 확인 중 · 계산 보류';
      netEl.textContent = meta.note || '공식 약관에서 요율을 확인하기 전까지는 금액을 계산하지 않습니다.';
      if (basisEl) {
        var bits = [];
        if (meta.relation_note) bits.push(meta.relation_note);
        if (meta.linked_provider) {
          bits.push('연결 서비스 ' + meta.linked_provider.name + ' 약관: ' + meta.linked_provider.display
            + ' — ' + meta.linked_provider.relation);
        }
        if (meta.evidence_title) {
          bits.push('근거 페이지: ' + meta.evidence_title + (meta.checked_at ? ' (확인일 ' + meta.checked_at + ')' : ''));
        }
        basisEl.textContent = bits.join(' · ');
        basisEl.hidden = !bits.length;
      }
    };

    var applyAmount = function (digits) {
      amountInput.value = digits ? parseInt(digits, 10).toLocaleString('ko-KR') : '';
      update();
    };

    amountInput.addEventListener('input', function () {
      applyAmount(toDigits(amountInput.value));
    });
    if (amountRange) {
      amountRange.addEventListener('input', function () {
        applyAmount(toDigits(amountRange.value));
      });
    }
    Array.prototype.forEach.call(quickButtons, function (btn) {
      btn.addEventListener('click', function () {
        applyAmount(toDigits(btn.getAttribute('data-amount')));
      });
    });
    appSelect.addEventListener('change', function () {
      hypoInput.value = '';
      update();
      pulseResult();
    });
    Array.prototype.forEach.call(appPills, function (btn) {
      btn.addEventListener('click', function () {
        var slug = btn.getAttribute('data-app');
        if (appSelect.value !== slug) {
          appSelect.value = slug;
          hypoInput.value = '';
          update();
          pulseResult();
        }
      });
    });
    hypoInput.addEventListener('input', update);
    if (hypoClear) {
      hypoClear.addEventListener('click', function () {
        hypoInput.value = '';
        update();
        hypoInput.focus();
      });
    }
    var updateRaw = update;
    update = function () {
      updateRaw();
      if (window.HGD._onMainChange) {
        window.HGD._onMainChange(appSelect.value, parseAmount(amountInput.value));
      }
    };
    window.HGD.applyCondition = function (amountDigits, slug) {
      amountInput.value = amountDigits ? parseInt(amountDigits, 10).toLocaleString('ko-KR') : '';
      if (slug && appMeta(slug).name) appSelect.value = slug;
      hypoInput.value = '';
      update();
    };
    window.HGD.getCondition = function () {
      return { amount: parseAmount(amountInput.value), slug: appSelect.value };
    };
    update();
  }

  // ------------------------------------------------------------------ 런타임 상태 · 진단기 · 저장 · 공유
  var CALC = null;
  var calcDataEl = document.getElementById('calc-data');
  if (calcDataEl) {
    try { CALC = JSON.parse(calcDataEl.textContent); } catch (e) { CALC = null; }
  }
  window.HGD.CALC = CALC;

  function escHtml(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
    });
  }

  // 수수료·실수령 — 빌드(파이썬)와 같은 규칙: ceil(금액×요율), 부가세 별도(true)만 10% 가산, 고정수수료 보류
  function netAt(amount, meta) {
    if (!meta) return { pending: true, kind: 'unverified' };
    if (meta.fee_status === 'public_free') {
      return { pending: false, kind: 'free', min: amount, max: amount, feeMin: 0, feeMax: 0 };
    }
    var verified = (meta.fee_status === 'verified_range' || meta.fee_status === 'verified_fixed'
                    || meta.fee_status === 'historical_official_range');
    if (verified) {
      var thr = meta.fixed_fee_threshold_krw || 0;
      if (thr && amount >= thr) return { pending: true, kind: 'fixed_threshold', threshold: thr };
      var lo = meta.fee_status === 'verified_fixed' ? meta.rate : meta.rate_min;
      var hi = meta.fee_status === 'verified_fixed' ? meta.rate : meta.rate_max;
      if (lo != null && hi != null) {
        var rlo = effectiveRate(lo, meta.vat_separate === true);
        var rhi = effectiveRate(hi, meta.vat_separate === true);
        var fmin = calcFee(amount, rlo);
        var fmax = calcFee(amount, rhi);
        var kind = meta.fee_status === 'historical_official_range' ? 'reference'
          : (meta.fee_status === 'verified_fixed' ? 'fixed' : 'range');
        return { pending: false, kind: kind, min: amount - fmax, max: amount - fmin,
                 feeMin: fmin, feeMax: fmax, rateLo: rlo, rateHi: rhi };
      }
    }
    return { pending: true, kind: 'unverified' };
  }

  function bestNetOf(amount) {
    var best = 0, bestSlug = null;
    var slugs = Object.keys(CALC.apps);
    slugs.sort(function (a, b) { return (CALC.apps[a].tracked_rank || 99) - (CALC.apps[b].tracked_rank || 99); });
    slugs.forEach(function (slug) {
      var n = netAt(amount, CALC.apps[slug]);
      if (!n.pending && n.max > best) { best = n.max; bestSlug = slug; }
    });
    return { net: best, slug: bestSlug, name: bestSlug ? CALC.apps[bestSlug].name : '' };
  }

  function feeRangeText(lo, hi) {
    return lo === hi ? formatKRW(lo) : formatKRW(lo) + '~' + formatKRW(hi);
  }

  // 영수증 검수번호·요율 짧은 표기 — build_site.py receipt_number / fee_rate_short 와 같은 규칙
  function receiptCode(slug) {
    var parts = String(slug || '').split('-').filter(function (x) { return x; });
    if (!parts.length) return 'APP';
    if (parts.length === 1) return parts[0].slice(0, 3).toUpperCase();
    return (parts[0].slice(0, 2) + parts[1].slice(0, 1)).toUpperCase();
  }
  function receiptNumber(weekLabel, amount, slug) {
    var wk = String(weekLabel || '').split('-').pop().replace(/[^0-9]/g, '') || '00';
    return 'HGD-' + wk + '-' + (parseInt(amount, 10) || 0) + '-' + receiptCode(slug);
  }
  function rateShortOf(meta) {
    if (!meta) return '요율 확인 중';
    if (meta.fee_status === 'public_free') return '0원';
    if (meta.fee_status === 'historical_official_range') {
      if (meta.rate_min != null && meta.rate_max != null) return rateText(meta.rate_min) + '~' + rateText(meta.rate_max) + '% 참고';
      return '참고 요율';
    }
    if (meta.fee_status === 'verified_fixed') {
      if (meta.rate == null) return '요율 확인 중';
      return meta.vat_separate === true ? rateText(meta.rate) + '% + 부가세' : rateText(meta.rate) + '%';
    }
    if (meta.fee_status === 'verified_range') {
      if (meta.rate_min != null && meta.rate_max != null) return rateText(meta.rate_min) + '~' + rateText(meta.rate_max) + '%';
      return '요율 확인 중';
    }
    return '요율 확인 중';
  }
  var STAMPS = {
    switch: { kind: 'switch', lines: ['전환', '권장'], text: '전환 권장' },
    pass: { kind: 'pass', lines: ['통과', '0원'], text: '통과 · 0원' },
    hold: { kind: 'hold', lines: ['계산', '보류'], text: '계산 보류' },
    check: { kind: 'check', lines: ['확인', '중'], text: '확인 중' }
  };

  // 영수증 분기 계산 — build_site.py board_calc 와 같은 규칙·같은 문구 (스냅샷 JSON 결정론 계산)
  function boardCalc(amount, slug) {
    var meta = CALC.apps[slug];
    if (!meta) return null;
    var nr = netAt(amount, meta);
    var best = bestNetOf(amount);
    var tr = meta.tracked_rank;
    var rawLo = meta.fee_status === 'verified_fixed' ? meta.rate : meta.rate_min;
    var rawHi = meta.fee_status === 'verified_fixed' ? meta.rate : meta.rate_max;
    var convAmts = [300000, 500000, 1000000];
    var convLabels = ['30만', '50만', '100만'];
    var wl = (CALC.board && CALC.board.weekLabel) || CALC.week_label || CALC.week || '';
    var rcpNo = receiptNumber(wl, amount, slug);
    var out = {
      meta: meta, slug: slug, amount: amount, trackedRank: tr,
      weekLabel: wl,
      mentionMeta: meta.name + ' · ' + (meta.mention_label || '') + ' · ' + (meta.kind === 'public' ? '공공' : '민간'),
      noLine: '검수번호 ' + rcpNo, receiptNo: rcpNo,
      rateShort: rateShortOf(meta),
      bestName: best.name || '손택스 앱', conv: []
    };
    convAmts.forEach(function (a, i) {
      var n = netAt(a, meta);
      var txt, pend = false;
      if (n.pending) { txt = '—'; pend = true; }
      else if (n.kind === 'free') { txt = '0원'; }
      else { txt = feeRangeText(n.feeMin, n.feeMax) + '원'; }
      out.conv.push({ amt: a, label: convLabels[i], text: txt, pending: pend, on: a === amount });
    });
    if (nr.pending) {
      var lossSubP, verdictP, stP;
      if (nr.kind === 'unverified') {
        lossSubP = '요율 확인 중 — 공식 문서에 자체 요율이 없습니다';
        verdictP = meta.name + ' — 공식 문서에서 요율을 확인하지 못해 계산을 보류합니다. 홈택스로 직접 신고하면 0원.';
        stP = STAMPS.check;
      } else {
        var thrTxt = formatKRW(nr.threshold || 1000000);
        lossSubP = '고정 수수료 적용 가능 — 정액 비공개(' + thrTxt + '원 이상)';
        verdictP = '예상 환급액 ' + thrTxt + '원 이상은 ' + meta.name + ' 고정 수수료 적용 가능(정액 비공개)으로 계산을 보류합니다.';
        stP = STAMPS.hold;
      }
      out.status = 'pending';
      out.lossText = '계산 보류';
      out.feeDisplay = '계산 보류';
      out.lossSub = lossSubP;
      out.gapText = '계산 보류'; out.netText = '계산 보류'; out.rankText = tr + '위 → 계산 불가';
      out.verdict = verdictP;
      out.calcNote = '금액을 계산하지 않았습니다 — ' + lossSubP + '. 예상치이며 실제 환급액·수수료는 다를 수 있습니다.';
      out.stampKind = stP.kind; out.stampLines = stP.lines; out.stampText = stP.text;
      out.annual = '—';
      out.advice = '권장 경로 · 홈택스 직접 신고 (요율 확인 전)';
      out.adviceKind = 'switch';
      return out;
    }
    var cal = [];
    Object.keys(CALC.apps).forEach(function (s) {
      var n = netAt(amount, CALC.apps[s]);
      if (!n.pending) cal.push({ slug: s, min: n.min });
    });
    var netRank = 1 + cal.filter(function (y) { return y.min > nr.min; }).length;
    var tied = cal.filter(function (y) { return y.min === nr.min; }).length > 1;
    var delta = netRank - tr;
    var arrow = delta > 0 ? '▼' + delta : (delta < 0 ? '▲' + (-delta) : '변동 없음');
    out.netRank = netRank; out.delta = delta;
    out.rankText = tr + '위 → ' + (tied ? '공동 ' : '') + netRank + '위 (' + arrow + ')';
    var loGap = best.net - nr.max, hiGap = best.net - nr.min;
    out.gapText = (loGap === 0 && hiGap === 0) ? '0' : (loGap === hiGap ? formatKRW(loGap) : formatKRW(loGap) + '~' + formatKRW(hiGap));
    if (nr.kind === 'free') {
      out.status = 'free';
      out.lossText = '0';
      out.feeDisplay = '0';
      out.lossSub = '공공 직접 서비스 · 별도 이용료 안내 확인되지 않음';
      out.netText = formatKRW(amount);
      out.verdict = '이미 공공 경로입니다 — 수수료 0원. 홈택스에서 그대로 신고하세요.';
      out.calcNote = formatKRW(amount) + '원 전액 입금 예상 · 수수료 0원. 예상치이며 실제 환급액은 다를 수 있습니다.';
      out.stampKind = STAMPS.pass.kind; out.stampLines = STAMPS.pass.lines; out.stampText = STAMPS.pass.text;
      out.annual = '공공 직접 서비스 · 누적 손실 0원';
      out.advice = '권장 경로 · 홈택스에서 그대로 신고';
      out.adviceKind = 'keep';
      return out;
    }
    out.status = 'loss';
    out.lossText = feeRangeText(nr.feeMin, nr.feeMax);
    out.feeDisplay = '−' + out.lossText;
    out.netText = nr.min === nr.max ? formatKRW(nr.min) : formatKRW(nr.min) + '~' + formatKRW(nr.max);
    if (nr.kind === 'reference') {
      out.lossSub = '참고 ' + rateText(rawLo) + '~' + rateText(rawHi) + '% · 2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인';
      out.calcNote = formatKRW(amount) + '원 × ' + rateText(rawLo) + '~' + rateText(rawHi) + '% = ' + out.lossText + '원 · 예상치이며 실제 환급액·수수료는 다를 수 있습니다.';
    } else if (nr.kind === 'fixed') {
      out.lossSub = '요율 ' + rateText(rawLo) + '% + 부가세 10% 별도 (포함 ' + rateText(nr.rateHi) + '%) · 공식 고객센터·약관 확인';
      out.calcNote = formatKRW(amount) + '원 × ' + rateText(rawLo) + '% + 부가세 10% = ' + out.lossText + '원 · 예상치이며 실제 환급액·수수료는 다를 수 있습니다.';
    } else {
      var bits = ['요율 ' + rateText(rawLo) + '~' + rateText(rawHi) + '% · 공식 고객센터·약관 확인'];
      if (meta.vat_separate === null || meta.vat_separate === undefined) bits.push('부가세 포함 여부 미확인');
      if (meta.fixed_fee_threshold_krw) bits.push(formatKRW(meta.fixed_fee_threshold_krw) + '원 이상 고정 수수료 전환');
      out.lossSub = bits.join(' · ');
      out.calcNote = formatKRW(amount) + '원 × ' + rateText(rawLo) + '~' + rateText(rawHi) + '% = ' + out.lossText + '원 · 예상치이며 실제 환급액·수수료는 다를 수 있습니다.';
    }
    out.verdict = meta.name + '에 내면 ' + out.lossText + '원이 수수료로 나갑니다. 홈택스로 직접 신고하면 0원.';
    out.stampKind = STAMPS.switch.kind; out.stampLines = STAMPS.switch.lines; out.stampText = STAMPS.switch.text;
    out.annual = '연 1회 환급 기준 · 3년 누적 ' + feeRangeText(3 * nr.feeMin, 3 * nr.feeMax) + '원';
    out.advice = '권장 경로 · 홈택스 직접 신고 (약 10분)';
    out.adviceKind = 'switch';
    return out;
  }

  function receiptNote2(slug, meta) {
    var r = (CALC && CALC.receipt) || null;
    if (!r || !meta) return '';
    var wl = (CALC.board && CALC.board.weekLabel) || CALC.week_label || CALC.week || '';
    var appN = (r.firstBySlug && r.firstBySlug[slug]) || 0;
    if (meta.kind === 'public') {
      return 'GenRank.com ' + wl + ' — AI ' + r.nAi + '곳 × 질문 ' + r.nQuestions + '개 = 답변 ' + r.answers
        + '개 중 1번 자리에 공공 앱을 놓은 답변은 ' + r.publicFirst + '/' + r.answers
        + '입니다. 이 앱이 1번 자리에 오른 답변 ' + appN + '/' + r.answers;
    }
    return 'GenRank.com ' + wl + ' — AI ' + r.nAi + '곳 × 질문 ' + r.nQuestions + '개 = 답변 ' + r.answers
      + '개 중 1번 자리에 민간 앱을 놓은 ' + r.privateFirst + '개 모두 같은 답변에서 \'무료\'를 말했습니다('
      + r.privateFirstFree + '/' + r.privateFirst + '). 이 앱이 1번 자리에 오른 답변 ' + appN + '/' + r.answers;
  }

  // ---- 공유 URL 쿼리 (?amt=&app=) · localStorage 기록 ----
  var HIST_KEY = 'hgd_calc_history_v1';
  var STEP_KEY = 'hgd_run_steps_v1';
  var SNAP_KEY = 'hgd_snapshot_cache_v1';
  var WATCH_KEY = 'hgd_watch_v1';
  var currentSlug = null, currentAmount = null;

  function readStore(key, fallback) {
    try {
      var raw = window.localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (e) { return fallback; }
  }
  function writeStore(key, val) {
    try { window.localStorage.setItem(key, JSON.stringify(val)); } catch (e) { /* 저장 불가 환경 무시 */ }
  }
  function buildShareUrl(amount, slug) {
    var base = location.href.split('#')[0].split('?')[0];
    var url = base + '?amt=' + encodeURIComponent(String(amount)) + '&app=' + encodeURIComponent(String(slug));
    var ws = [];
    try {
      var w = readStore(WATCH_KEY, null);
      if (w && w.apps && typeof w.apps === 'object') ws = Object.keys(w.apps);
    } catch (e) { ws = []; }
    if (ws.length) url += '&w=' + encodeURIComponent(ws.join(','));
    return url;
  }
  function pushUrlState(amount, slug) {
    if (!window.history || !window.history.replaceState) return;
    var url = buildShareUrl(amount, slug);
    try { window.history.replaceState(null, '', url); } catch (e) { /* 무시 */ }
  }
  function copyText(text, statusEl, okMsg) {
    function done(ok) {
      if (!statusEl) return;
      statusEl.textContent = ok ? okMsg : '복사에 실패했습니다 — 주소창의 링크를 직접 복사해 주세요.';
      clearTimeout(statusEl._t);
      statusEl._t = setTimeout(function () { statusEl.textContent = ''; }, 2800);
    }
    function fallback() {
      try {
        var ta = document.createElement('textarea');
        ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.left = '-9999px';
        document.body.appendChild(ta); ta.select();
        var ok = document.execCommand('copy');
        document.body.removeChild(ta); return ok;
      } catch (e) { return false; }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(fallback()); });
    } else { done(fallback()); }
  }

  // ---- 히어로: 내 환급금 영수증 1장 사전 검수기 ----
  var boardRoot = document.getElementById('verify-board');
  var vbAmountInput = document.getElementById('vb-amount');
  var vbPills = document.querySelectorAll('.vb-pill');
  var vbQuick = document.querySelectorAll('.vb-quick .vb-q');
  var vbState = {
    slug: (CALC && CALC.board && CALC.board.defaultApp) || 'samjjomsam',
    calcSlug: (CALC && CALC.board && CALC.board.defaultApp) || 'samjjomsam',
    mainSlug: (CALC && CALC.defaultApp) || 'sontax-app',
    amount: (CALC && CALC.board && CALC.board.defaultAmount) || 300000
  };
  var vbUserTouched = false;

  function vbMoneyHtml(txt) {
    var t = String(txt == null ? '' : txt);
    if (t === '계산 보류' || t === '—') return escHtml(t);
    return escHtml(t) + '<span class="vb-unit">원</span>';
  }

  function vbModelsHtml(meta) {
    var anchor = (CALC.board && CALC.board.questionAnchor) || '';
    var pm = (meta.per_model || []).slice().sort(function (a, b) {
      return (b.mentions || 0) - (a.mentions || 0) || (String(a.name) < String(b.name) ? -1 : (String(a.name) > String(b.name) ? 1 : 0));
    });
    if (!pm.length) {
      return '<li class="vb-model vb-model-none">질문 1 4주 창 셀에 이 앱의 AI별 값이 없습니다 — '
        + '<a href="' + escHtml(anchor) + '" rel="noopener" target="_blank">GenRank 질문 원문에서 보기 ↗</a></li>';
    }
    return pm.map(function (m) {
      return '<li class="vb-model"><a href="' + escHtml(anchor) + '" rel="noopener" target="_blank" '
        + 'title="GenRank 질문 1 원문 — AI별 답변에서 ' + escHtml(m.name) + ' 확인">'
        + '<span class="vbm-name">' + escHtml(m.name) + '</span>'
        + '<span class="vbm-val">' + m.mentions + '/' + m.trials + '</span></a></li>';
    }).join('');
  }

  function renderBoard(amount, slug) {
    if (!boardRoot || !CALC) return;
    // 추적 10곳 밖의 앱(세무통·SSEM)을 첫 화면에서 골라도 7차 금액 영수증은 마지막 추적 앱(calcSlug)을 그대로 계산하고,
    // 아래 renderFeeUntracked 가 그 금액 영수증을 '약관 요율 미확인' 안내로 덮는다.
    if (!CALC.apps[slug]) slug = vbState.calcSlug || (CALC.board && CALC.board.defaultApp);
    if (!CALC.apps[slug]) return;
    var d = boardCalc(amount, slug);
    if (!d) return;
    var meta = d.meta;
    var noEl = document.getElementById('vb-no');
    if (noEl) noEl.textContent = d.noLine;
    var setText = function (id, val) { var el = document.getElementById(id); if (el) el.textContent = val; };
    var setHtml = function (id, val) { var el = document.getElementById(id); if (el) el.innerHTML = val; };
    setText('vb-keep-name', meta.name);
    setText('vb-keep-name-detail', meta.name);
    setText('vb-keep-meta', d.mentionMeta);
    setText('rcpt-app-name', meta.name);
    setText('rcpt-fee-label', meta.kind === 'public' ? '공공 앱 수수료' : '유료 앱 수수료');
    setText('rcpt-net-label', meta.kind === 'public' ? '공공 앱 예상 입금' : '유료 앱 예상 입금');
    setText('vb-keep-rate', d.rateShort);
    setHtml('vb-keep-amount', vbMoneyHtml(formatKRW(amount || 0)));
    var feeEl = document.getElementById('vb-keep-fee');
    if (feeEl) {
      feeEl.innerHTML = vbMoneyHtml(d.feeDisplay);
      feeEl.classList.toggle('is-zero', d.status === 'free');
      feeEl.classList.toggle('is-pending', d.status === 'pending');
    }
    setText('vb-keep-fee-sub', d.lossSub);
    setHtml('vb-keep-net', vbMoneyHtml(d.netText));
    setText('vb-switch-fee', '0원');
    setHtml('vb-switch-net', vbMoneyHtml(formatKRW(amount || 0)));
    var gapEl = document.getElementById('vb-keep-gap');
    if (gapEl) {
      gapEl.innerHTML = vbMoneyHtml(d.gapText);
      gapEl.classList.toggle('is-zero', d.status === 'free');
      gapEl.classList.toggle('is-pending', d.status === 'pending');
    }
    setText('vb-keep-rank', d.rankText);
    setText('vb-keep-annual', d.annual);
    var convEls = document.querySelectorAll('#vb-conv .vb-conv-item');
    Array.prototype.forEach.call(convEls, function (li, i) {
      var c = d.conv[i];
      if (!c) return;
      var strong = li.querySelector('strong');
      if (strong) strong.textContent = c.text;
      li.classList.toggle('is-on', c.on);
      li.classList.toggle('is-pending', c.pending);
    });
    setHtml('vb-models', vbModelsHtml(meta));
    var keepLink = document.getElementById('vb-keep-genrank');
    if (keepLink && meta.genrank_url) {
      keepLink.href = meta.genrank_url;
      keepLink.textContent = meta.name + ' GenRank 원문 ↗';
    }
    setHtml('vb-switch-gap', vbMoneyHtml(d.gapText));
    setText('vb-verdict', d.verdict);
    var advEl = document.getElementById('vb-advice');
    if (advEl) {
      advEl.textContent = d.advice;
      advEl.classList.toggle('is-keep', d.adviceKind === 'keep');
    }
    // 도장 — 색·문구는 판정 문장과 같은 뜻(aria-hidden). JS 꺼짐 정적 값과 같은 구조.
    var stampEl = document.getElementById('rcpt-stamp');
    if (stampEl) stampEl.setAttribute('data-kind', d.stampKind);
    setText('rcpt-stamp-l1', d.stampLines[0]);
    setText('rcpt-stamp-l2', d.stampLines[1]);
    // 주 버튼 1개 — 계산 보류면 수수료 근거표로, 그 외에는 홈택스 무료 신고로
    var ctaEl = document.getElementById('rcpt-cta');
    if (ctaEl) {
      if (d.status === 'pending') {
        ctaEl.href = 'fees.html';
        ctaEl.textContent = '수수료 근거표 →';
        ctaEl.removeAttribute('target');
        ctaEl.removeAttribute('rel');
      } else {
        ctaEl.href = 'https://www.hometax.go.kr/';
        ctaEl.textContent = '홈택스로 무료 신고 →';
        ctaEl.setAttribute('target', '_blank');
        ctaEl.setAttribute('rel', 'noopener');
      }
    }
    setText('rcpt-note-genrank-text', receiptNote2(slug, meta));
    setText('rcpt-note-calc-text', d.calcNote);
    var keepCard = document.getElementById('vb-keep');
    var swCard = document.getElementById('vb-switch');
    if (keepCard) keepCard.classList.toggle('is-recommended', d.adviceKind === 'keep');
    if (swCard) swCard.classList.toggle('is-recommended', d.adviceKind !== 'keep');
    Array.prototype.forEach.call(vbPills, function (btn) {
      var on = btn.getAttribute('data-app') === slug;
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    Array.prototype.forEach.call(vbQuick, function (btn) {
      btn.classList.toggle('is-on', parseInt(btn.getAttribute('data-amount'), 10) === amount);
    });
    try { window.HGD._boardLast = d; } catch (e) {}
    renderFirstSeat(vbState.slug || slug);
    renderFeeUntracked(vbState.slug || slug);
    renderWatch();
  }

  // ---- 8차: AI 1번 자리 사전 검수 영수증 — GenRank API 응답만으로 계산한 주인공 결과 ----
  function fsReceiptNo(slug) {
    var wl = (CALC && CALC.board && CALC.board.weekLabel) || CALC.week_label || '';
    var wk = String(wl).split('-').pop().replace(/[^0-9]/g, '') || '00';
    return 'HGD-' + wk + '-1ST-' + receiptCode(slug);
  }
  function fsModels(entry) {
    var ms = entry.models || [];
    if (!ms.length) return '1번에 놓은 AI 없음';
    return '1번에 놓은 AI · ' + ms.map(function (m) {
      return m.name + ' (질문 ' + (m.qs || []).join('·') + ')';
    }).join(' · ');
  }
  function fsAppMeta(entry) {
    var bits = [];
    if (entry.mentions != null && entry.trials) bits.push('4주 창 언급 ' + entry.mentions + '/' + entry.trials + '회');
    if (entry.meanRank != null) bits.push('답변 평균 순번 ' + Number(entry.meanRank).toFixed(1) + '번째');
    if (bits.length) return bits.join(' · ');
    if (entry.tracked === false) return '추적 10곳 밖 앱 · 질문 1 4주 창 값 없음';
    return '질문 1 4주 창 값 없음';
  }
  function fsVerdict(entry, answers) {
    var n = entry.first || 0, k = entry.firstRate || 0;
    if (n <= 0) {
      var bits = [];
      if (entry.mentions != null && entry.trials) bits.push('4주 창 언급 ' + entry.mentions + '/' + entry.trials + '회');
      if (entry.meanRank != null) bits.push('답변 평균 순번 ' + Number(entry.meanRank).toFixed(1) + '번째');
      return (entry.name + ' — 1번 자리 0/' + answers + '석. ' + (bits.length ? bits.join(' · ') + '.' : '')).trim();
    }
    return entry.name + ' — 1번 자리 ' + n + '/' + answers + '석. 이 앱이 1번에 오른 답변 ' + n + '개 중 환급 수수료율을 말한 답변은 ' + k + '개.';
  }
  function renderFirstSeat(slug) {
    var F = CALC && CALC.firstSeat;
    if (!F) return;
    var entry = (F.bySlug || {})[slug];
    if (!entry) return;
    var setText = function (id, v) { var el = document.getElementById(id); if (el) el.textContent = v; };
    setText('fs-no', '검수번호 ' + fsReceiptNo(slug));
    setText('fs-app-name', entry.name);
    setText('fs-app-first-k', entry.name);
    setText('fs-app-first', (entry.first || 0) + ' / ' + F.answers + '석');
    setText('fs-app-meta', fsAppMeta(entry));
    setText('fs-verdict', fsVerdict(entry, F.answers));
    setText('fs-advice', fsModels(entry));
    var n = entry.first || 0;
    var kind = n <= 0 ? 'none' : (entry.kind === 'public' ? 'public' : 'seat');
    var stampEl = document.getElementById('fs-stamp');
    if (stampEl) stampEl.setAttribute('data-kind', kind);
    setText('fs-stamp-l1', '1번 자리');
    setText('fs-stamp-l2', n + '석');
    var link = document.getElementById('fs-app-link');
    if (link && entry.url) {
      link.href = entry.url;
      link.textContent = entry.name + ' GenRank 원문 ↗';
    }
    var seats = document.querySelectorAll('.fs-seat');
    Array.prototype.forEach.call(seats, function (a) {
      a.classList.toggle('is-on', a.getAttribute('data-app') === entry.name);
    });
    var pills = document.querySelectorAll('.fs-pill');
    Array.prototype.forEach.call(pills, function (b) {
      var on = b.getAttribute('data-app') === slug;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    try { window.HGD._fsLast = entry; } catch (e) {}
  }

  // 추적 10곳 밖의 앱(세무통·SSEM)을 고르면 7차 금액 영수증은 숫자를 지어내지 않고 '약관 요율 미확인' 안내만 보여 준다.
  function renderFeeUntracked(slug) {
    var el = document.getElementById('fee-receipt');
    var box = document.getElementById('fee-untracked');
    if (!el || !box || !CALC) return;
    var F = CALC.firstSeat;
    var entry = (!CALC.apps[slug] && F && (F.bySlug || {})[slug]) || null;
    if (!entry) {
      el.removeAttribute('data-untracked');
      box.hidden = true;
      return;
    }
    el.setAttribute('data-untracked', 'true');
    box.hidden = false;
    var nmEl = document.getElementById('fee-untracked-name');
    if (nmEl) nmEl.textContent = entry.name;
  }

  function fsSummaryText(slug) {
    var F = CALC && CALC.firstSeat;
    if (!F) return '';
    var entry = (F.bySlug || {})[slug] || {};
    var base = location.href.split('#')[0].split('?')[0];
    return '[환급 그대로] AI 1번 자리 검수 — GenRank.com ' + (CALC.week_label || '') + ' (' + (CALC.week_range || '') + ') · '
      + 'AI ' + F.nAi + '곳 × 질문 ' + F.nQuestions + '개 = 답변 ' + F.answers + '개의 1번 자리: 공공 ' + F.publicFirst + '석 · 민간 ' + F.privateFirst + '석. '
      + '1번에 민간 앱을 놓고 환급 수수료율(%)을 말한 답변 ' + F.privateFirstRate + '/' + F.privateFirst + ', '
      + '수수료율을 말한 답변 ' + F.rateTotal + '개는 모두 1번 자리가 공공 앱. '
      + entry.name + ' 1번 자리 ' + (entry.first || 0) + '/' + F.answers + '석. '
      + '출처 GenRank.com · ' + base + '?app=' + encodeURIComponent(slug);
  }

  function fsDrawCard(slug) {
    var F = CALC && CALC.firstSeat;
    if (!F || !document.createElement) return null;
    var entry = (F.bySlug || {})[slug] || {};
    var W = 1080, H = 1350;
    var c = document.createElement('canvas'); c.width = W; c.height = H;
    var g = c.getContext('2d');
    if (!g) return null;
    var SANS = '"Apple SD Gothic Neo", "Malgun Gothic", "Noto Sans CJK KR", "Noto Sans KR", Roboto, Arial, sans-serif';
    var INK = '#111113', MUTED = '#5B5B60', RED = '#C8352B', GREEN = '#1B7F3B', LINK = '#0B57D0';
    function fit(text, maxW) {
      if (g.measureText(text).width <= maxW) return text;
      var t = text;
      while (t.length > 2 && g.measureText(t + '…').width > maxW) t = t.slice(0, -1);
      return t + '…';
    }
    g.fillStyle = '#FAFAF7'; g.fillRect(0, 0, W, H);
    g.strokeStyle = '#D9D9D4'; g.lineWidth = 2; g.strokeRect(24, 24, W - 48, H - 48);
    g.textBaseline = 'alphabetic';
    g.fillStyle = MUTED; g.font = '500 30px ' + SANS;
    g.fillText('GenRank.com · ' + (CALC.week_label || '') + ' (' + (CALC.week_range || '') + ')', 72, 104);
    g.fillStyle = INK; g.font = '800 66px ' + SANS;
    g.fillText('AI가 1번에 놓은 앱,', 72, 206);
    g.fillText('수수료율은 말했을까?', 72, 290);
    g.fillStyle = MUTED; g.font = '500 30px ' + SANS;
    g.fillText('1번 자리에 민간 앱을 놓은 답변 ' + F.privateFirst + '개 중,', 72, 366);
    g.fillText('환급 수수료율(%)을 숫자로 말한 답변', 72, 410);
    g.fillStyle = RED; g.font = '700 236px ' + SANS;
    g.fillText(F.privateFirstRate + ' / ' + F.privateFirst, 72, 640);
    g.fillStyle = INK; g.font = '700 33px ' + SANS;
    g.fillText(fit('수수료율 ' + ((F.rateValues || [])[0] || '') + '을 말한 답변 ' + F.rateTotal + '개는 모두 1번 자리가 공공 앱', W - 144), 72, 712);
    g.strokeStyle = '#111113'; g.lineWidth = 3; g.beginPath(); g.moveTo(72, 760); g.lineTo(W - 72, 760); g.stroke();
    // 24석 — 질문 4줄 × 6칸. 칸마다 실제 응답 순서대로 공공/민간 색, 검은 테두리 = 수수료율 언급, 파란 테두리 = 선택한 앱
    var perQ = F.perQ || [];
    var cell = 58, gap = 10, x0 = 230, y0 = 812, rowH = 78;
    perQ.forEach(function (p, i) {
      var y = y0 + i * rowH;
      g.fillStyle = LINK; g.font = '700 28px ' + SANS;
      g.fillText('질문 ' + p.idx, 72, y + 38);
      var seats = p.seats || [];
      for (var j = 0; j < (seats.length || p.answers); j++) {
        var sea = seats[j] || { pub: j < p.public, rate: false, app: '' };
        var sx = x0 + j * (cell + gap);
        g.fillStyle = sea.pub ? GREEN : RED;
        g.fillRect(sx, y, cell, cell);
        if (sea.rate) { g.strokeStyle = INK; g.lineWidth = 4; g.strokeRect(sx - 4, y - 4, cell + 8, cell + 8); }
        if (sea.app && sea.app === entry.name) { g.strokeStyle = LINK; g.lineWidth = 5; g.strokeRect(sx - 6, y - 6, cell + 12, cell + 12); }
      }
      g.fillStyle = MUTED; g.font = '600 26px ' + SANS;
      g.fillText(p.public + '/' + p.answers, x0 + 6 * (cell + gap) + 10, y + 40);
    });
    g.fillStyle = MUTED; g.font = '500 25px ' + SANS;
    g.fillText(fit('초록 공공 ' + F.publicFirst + ' · 빨강 민간 ' + F.privateFirst + ' · 검은 테두리 = 수수료율 언급 · 파란 테두리 = ' + (entry.name || ''), W - 144), 72, 1150);
    g.strokeStyle = '#B9B9B3'; g.lineWidth = 2; g.setLineDash([8, 8]); g.beginPath(); g.moveTo(72, 1178); g.lineTo(W - 72, 1178); g.stroke(); g.setLineDash([]);
    g.fillStyle = INK; g.font = '700 36px ' + SANS;
    g.fillText(fit((entry.name || '') + ' — 1번 자리 ' + (entry.first || 0) + '/' + F.answers + '석', W - 144), 72, 1228);
    g.fillStyle = MUTED; g.font = '500 25px ' + SANS;
    g.fillText(fit(fsModels(entry), W - 144), 72, 1268);
    g.fillStyle = MUTED; g.font = '500 24px ' + SANS;
    g.fillText('환급 그대로 · junseongparkk.github.io/hwangup-geudaero · 출처 GenRank.com', 72, 1308);
    return c;
  }

  function applyBoardChange(amount, slug, fromUser) {
    if (!CALC) return;
    var isCalc = !!CALC.apps[slug];
    var F = CALC.firstSeat;
    var isFs = !!(F && F.bySlug && F.bySlug[slug]);
    if (!isCalc && !isFs) return;
    vbState.amount = amount;
    if (isCalc) {
      vbState.slug = slug; vbState.calcSlug = slug; vbState.mainSlug = slug;
    } else {
      vbState.slug = slug;
    }
    if (fromUser) vbUserTouched = true;
    if (vbAmountInput && fromUser) vbAmountInput.value = amount ? parseInt(amount, 10).toLocaleString('ko-KR') : '';
    renderBoard(amount, vbState.calcSlug);
    // 추적 밖의 앱이면 주 계산기의 앱 선택은 그대로 두고 금액만 맞춘다.
    if (fromUser && window.HGD.applyCondition) window.HGD.applyCondition(amount ? String(amount) : '', isCalc ? slug : '');
  }

  // 주소창(?amt=&app=) · 3단계 앱 링크 · 조건 링크 버튼 title 을 지금 화면 선택(vbState)과 맞춘다.
  // _onMainChange 는 주 계산기 앱이 그대로면 vbState.slug 를 따라오지 않으므로(추적 밖 앱 세무통·SSEM,
  // 기본 주 계산기 앱 손택스 앱), URL 로 들어온 로드와 기록 클릭 뒤에는 여기서 한 번 더 맞춘다.
  function syncUrlAndLinks() {
    if (!vbState || !vbState.slug) return;
    pushUrlState(vbState.amount || 0, vbState.slug);
    updateStepAppLink(vbState.slug);
    updateShareButtonTitle();
  }

  var rcptAppBtn = document.getElementById('rcpt-app-toggle');
  var rcptPills = document.getElementById('vb-pills');
  function setAppSheet(open) {
    if (!rcptPills || !rcptAppBtn) return;
    rcptPills.hidden = !open;
    rcptAppBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  if (rcptAppBtn && rcptPills) {
    rcptAppBtn.addEventListener('click', function () { setAppSheet(rcptPills.hidden); });
    document.addEventListener('click', function (ev) {
      if (rcptPills.hidden) return;
      if (rcptPills.contains(ev.target) || rcptAppBtn.contains(ev.target)) return;
      setAppSheet(false);
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && !rcptPills.hidden) { setAppSheet(false); rcptAppBtn.focus(); }
    });
  }

  // 8차 1번 자리 슬립의 앱 시트
  var fsAppBtn = document.getElementById('fs-app-toggle');
  var fsPills = document.getElementById('fs-pills');
  function setFsSheet(open) {
    if (!fsPills || !fsAppBtn) return;
    fsPills.hidden = !open;
    fsAppBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  if (fsAppBtn && fsPills) {
    fsAppBtn.addEventListener('click', function () { setFsSheet(fsPills.hidden); });
    document.addEventListener('click', function (ev) {
      if (fsPills.hidden) return;
      if (fsPills.contains(ev.target) || fsAppBtn.contains(ev.target)) return;
      setFsSheet(false);
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && !fsPills.hidden) { setFsSheet(false); fsAppBtn.focus(); }
    });
    Array.prototype.forEach.call(document.querySelectorAll('.fs-pill'), function (btn) {
      btn.addEventListener('click', function () {
        applyBoardChange(vbState.amount, btn.getAttribute('data-app'), true);
        setFsSheet(false);
      });
    });
  }

  var fsCardSave = document.getElementById('fs-card-save');
  if (fsCardSave) {
    fsCardSave.addEventListener('click', function () {
      var st = document.getElementById('fs-card-status');
      var c = fsDrawCard(vbState.slug);
      if (!c) { if (st) st.textContent = '공유 카드를 만들 수 없습니다'; return; }
      var name = 'hwangup-geudaero-ai-1st-seat-' + (CALC.week || '') + '.png';
      function done() { if (st) { st.textContent = '1번 자리 카드 PNG를 저장했습니다'; clearTimeout(st._t); st._t = setTimeout(function () { st.textContent = ''; }, 2800); } }
      try {
        if (c.toBlob) {
          c.toBlob(function (blob) {
            if (!blob) { done(); return; }
            var url = URL.createObjectURL(blob);
            var a = document.createElement('a'); a.href = url; a.download = name;
            document.body.appendChild(a); a.click(); document.body.removeChild(a);
            setTimeout(function () { URL.revokeObjectURL(url); }, 1000); done();
          }, 'image/png');
        } else { done(); }
      } catch (e) { if (st) st.textContent = '카드 저장에 실패했습니다'; }
    });
  }
  var fsCopy = document.getElementById('fs-copy');
  if (fsCopy) {
    fsCopy.addEventListener('click', function () {
      copyText(fsSummaryText(vbState.slug), document.getElementById('fs-card-status'), '요약을 복사했습니다');
    });
  }

  if (boardRoot && CALC) {
    if (vbAmountInput) {
      vbAmountInput.addEventListener('input', function () {
        var digits = toDigits(vbAmountInput.value);
        if (vbAmountInput.value !== digits && digits !== '') vbAmountInput.value = parseInt(digits, 10).toLocaleString('ko-KR');
        applyBoardChange(digits ? parseInt(digits, 10) : 0, vbState.slug, true);
      });
    }
    Array.prototype.forEach.call(vbQuick, function (btn) {
      btn.addEventListener('click', function () {
        var amt = parseInt(btn.getAttribute('data-amount'), 10) || 0;
        if (vbAmountInput) vbAmountInput.value = formatKRW(amt);
        applyBoardChange(amt, vbState.slug, true);
      });
    });
    Array.prototype.forEach.call(vbPills, function (btn) {
      btn.addEventListener('click', function () {
        applyBoardChange(vbState.amount, btn.getAttribute('data-app'), true);
        setAppSheet(false);
      });
    });
    var vbShare = document.getElementById('vb-share');
    if (vbShare) {
      vbShare.addEventListener('click', function () {
        var url = buildShareUrl(vbState.amount || 0, vbState.slug);
        var st = document.getElementById('share-status');
        if (navigator.share) {
          navigator.share({ title: '환급금 사전 검수 영수증 — 환급 그대로', url: url }).then(function () {
            if (st) { st.textContent = '공유 창을 열었습니다'; setTimeout(function () { st.textContent = ''; }, 2800); }
          }, function () { copyText(url, st, '조건 링크를 복사했습니다'); });
        } else {
          copyText(url, st, '조건 링크를 복사했습니다');
        }
      });
    }
    var vbSave = document.getElementById('vb-save');
    if (vbSave) {
      vbSave.addEventListener('click', function () {
        saveHistoryNow(vbState.amount || 0, vbState.slug);
        var st = document.getElementById('share-status');
        if (st) {
          st.textContent = '영수증을 보관했습니다 — 최근 조건·결과 비교 기록에 추가';
          clearTimeout(st._t);
          st._t = setTimeout(function () { st.textContent = ''; }, 2800);
        }
      });
    }
    renderBoard(vbState.amount, vbState.slug);
  }

  window.HGD._onMainChange = function (slug, amount) {
    currentSlug = slug; currentAmount = amount;
    if (CALC && CALC.apps[slug]) {
      vbState.amount = amount;
      vbState.calcSlug = slug;
      if (slug !== vbState.mainSlug) {
        // 주 계산기에서 앱을 직접 바꿨다 — 첫 화면 1번 자리 선택도 같은 앱으로 맞춘다.
        vbState.slug = slug;
        vbState.mainSlug = slug;
      }
      if (vbAmountInput) vbAmountInput.value = amount ? formatKRW(amount) : '';
      renderBoard(amount, slug);
      pushUrlState(amount, vbState.slug || slug);
      if (amount > 0) scheduleHistory(amount, slug);
      updateStepAppLink(vbState.slug || slug);
      updateShareButtonTitle();
    }
  };

  // ---- 주간 AI 언급 변화 비교 — 이번 주 4주 창 언급 기준값을 브라우저에 저장하고 다음 주에 비교 ----
  var MENT_KEY = 'hgd_mention_baseline_v1';
  (function mentionBaseline() {
    if (!CALC || !CALC.apps) return;
    var note = document.getElementById('vb-mention-note');
    var diffBox = document.getElementById('vb-mention-diff');
    function snap() {
      var apps = {};
      Object.keys(CALC.apps).forEach(function (s) {
        var m = CALC.apps[s];
        var pm = {};
        (m.per_model || []).forEach(function (x) { pm[x.name] = x.mentions; });
        apps[s] = { name: m.name, mentions: m.mentions, trials: m.trials, per_model: pm };
      });
      return { week: CALC.week, label: CALC.week_label, apps: apps };
    }
    var cur = snap();
    var prev = readStore(MENT_KEY, null);
    if (prev && prev.week && prev.week !== cur.week && prev.apps) {
      var rows = [];
      Object.keys(cur.apps).forEach(function (s) {
        var a = cur.apps[s], b = prev.apps[s];
        if (!b) return;
        if (a.mentions !== b.mentions) rows.push(a.name + ' ' + b.mentions + '→' + a.mentions + '회');
      });
      if (diffBox) {
        diffBox.hidden = false;
        diffBox.textContent = prev.week + ' 주 저장값 → ' + cur.week + ' 주: '
          + (rows.length ? rows.join(' · ') : '언급 횟수 변동 없음');
      }
      if (note) note.textContent = '지난 방문(' + prev.week + ' 주) 기준값과 비교했습니다.';
    } else if (note) {
      note.textContent = cur.week + ' 주 기준값을 이 브라우저에 저장했습니다 — 다음 주에 다시 열면 달라진 언급 칸을 여기에 표시합니다.';
    }
    if (!prev || prev.week !== cur.week) writeStore(MENT_KEY, cur);
  })();

  // ---- 관심 앱 고정 — 이번 주 값을 저장해 두고 다음 방문 때 달라진 점을 보여 준다 ----
  var watchBtn = document.getElementById('vb-watch-toggle');
  var watchNote = document.getElementById('vb-watch-note');
  var watchDiff = document.getElementById('vb-watch-diff');
  var WATCH_NOTE_DEFAULT = watchNote ? watchNote.textContent : '';

  function watchSnap(slug) {
    var m = CALC && CALC.apps ? CALC.apps[slug] : null;
    if (!m) return null;
    return {
      name: m.name, mentions: m.mentions, trials: m.trials, tracked_rank: m.tracked_rank,
      cat_rank: (m.cat_rank === undefined ? null : m.cat_rank),
      mean_rank: (m.mean_rank === undefined ? null : m.mean_rank),
      fee_status: m.fee_status, checked_at: m.checked_at || null
    };
  }
  function readWatch() {
    var w = readStore(WATCH_KEY, null);
    if (!w || !w.apps || typeof w.apps !== 'object') return { at: 0, week: '', label: '', apps: {} };
    return w;
  }
  function fmtWatchWhen(ts) {
    var d = new Date(ts);
    if (isNaN(d.getTime())) return '';
    function p(n) { return (n < 10 ? '0' : '') + n; }
    return (d.getMonth() + 1) + '.' + d.getDate() + '. ' + p(d.getHours()) + ':' + p(d.getMinutes());
  }
  function watchDiffHtml() {
    var w = readWatch();
    var keys = Object.keys(w.apps);
    if (!keys.length) return '';
    var parts = [];
    keys.forEach(function (slug) {
      var old = w.apps[slug] || {};
      var cur = watchSnap(slug);
      if (!cur) return;
      var bits = [];
      if (old.mentions !== cur.mentions) bits.push('언급 ' + old.mentions + '→' + cur.mentions + '회');
      if (old.tracked_rank !== cur.tracked_rank) bits.push('언급 순위 ' + old.tracked_rank + '→' + cur.tracked_rank + '위');
      if (old.cat_rank != null && cur.cat_rank != null && old.cat_rank !== cur.cat_rank) bits.push('카테고리 순위 ' + old.cat_rank + '→' + cur.cat_rank + '위');
      if (old.mean_rank != null && cur.mean_rank != null && Math.abs(old.mean_rank - cur.mean_rank) >= 0.05) {
        bits.push('평균 순번 ' + Number(old.mean_rank).toFixed(1) + '→' + Number(cur.mean_rank).toFixed(1) + '번째');
      }
      if ((old.checked_at || '') !== (cur.checked_at || '')) bits.push('요율 확인일 ' + (old.checked_at || '없음') + '→' + (cur.checked_at || '없음'));
      if (bits.length) parts.push('<strong>' + escHtml(cur.name) + '</strong> <span class="w-down">' + escHtml(bits.join(' · ')) + '</span>');
    });
    var when = fmtWatchWhen(w.at);
    var weekBit = (w.week && CALC.week && w.week !== CALC.week)
      ? ('새 측정 주 ' + escHtml(CALC.week_label || CALC.week) + ' · ') : '';
    var who = '지난 방문' + (when ? '(' + when + ')' : '');
    if (!parts.length) {
      return weekBit + who + '에 저장한 관심 앱 ' + keys.length + '곳은 그대로입니다 — 달라진 값이 없습니다.';
    }
    return weekBit + who + ' 이후 달라진 값: ' + parts.join(' / ') + ' — 관심 앱을 다시 고정하면 지금 값으로 새로 저장합니다.';
  }
  function renderWatch() {
    if (!watchBtn || !CALC || !CALC.apps) return;
    var w = readWatch();
    var slug = (vbState && vbState.slug) || (CALC.board && CALC.board.defaultApp) || CALC.defaultApp;
    var meta = CALC.apps[slug];
    if (!meta) {
      // 추적 10곳 밖 앱(세무통·SSEM) — 관심 고정은 추적 앱에서만 된다.
      watchBtn.textContent = '관심 고정은 추적 10곳 앱에서 됩니다';
      watchBtn.classList.remove('is-on');
      watchBtn.setAttribute('aria-pressed', 'false');
      watchBtn.disabled = true;
    } else {
      var on = !!w.apps[slug];
      watchBtn.disabled = false;
      watchBtn.textContent = on ? (meta.name || '이 앱') + ' 관심 고정됨 (해제)' : '이 앱 관심 고정' + (meta.name ? ': ' + meta.name : '');
      watchBtn.classList.toggle('is-on', on);
      watchBtn.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    var keys = Object.keys(w.apps);
    if (watchNote) {
      watchNote.textContent = keys.length
        ? '관심 앱 ' + keys.length + '곳 고정됨 — 이 브라우저에만 저장되고, 다음 방문 때 달라진 값을 아래에 표시합니다.'
        : WATCH_NOTE_DEFAULT;
    }
    if (watchDiff) {
      var txt = watchDiffHtml();
      if (txt) { watchDiff.hidden = false; watchDiff.innerHTML = txt; }
      else { watchDiff.hidden = true; watchDiff.textContent = ''; }
    }
  }
  if (watchBtn) {
    watchBtn.addEventListener('click', function () {
      if (!CALC || !CALC.apps) return;
      var slug = (vbState && vbState.slug) || CALC.defaultApp;
      if (!CALC.apps[slug]) return;
      var w = readWatch();
      var st = document.getElementById('share-status');
      if (w.apps[slug]) {
        delete w.apps[slug];
        if (st) { st.textContent = CALC.apps[slug].name + ' 관심 고정을 해제했습니다'; clearTimeout(st._t); st._t = setTimeout(function () { st.textContent = ''; }, 2800); }
      } else {
        w.apps[slug] = watchSnap(slug);
        w.at = Date.now();
        w.week = CALC.week;
        w.label = CALC.week_label || '';
        if (st) { st.textContent = CALC.apps[slug].name + '을(를) 관심 앱으로 고정했습니다 — 다음 방문 때 달라진 값을 표시합니다'; clearTimeout(st._t); st._t = setTimeout(function () { st.textContent = ''; }, 2800); }
      }
      if (!Object.keys(w.apps).length) { w.at = 0; w.week = ''; w.label = ''; }
      writeStore(WATCH_KEY, w);
      renderWatch();
      pushUrlState((vbState && vbState.amount) || 0, slug);
    });
  }
  renderWatch();

  // ---- 인쇄 전용 체크리스트(#print-sheet) — 지금 조건과 체크 상태를 채운다 ----
  var psNoteEl = document.querySelector('#print-sheet .ps-note');
  var psWhenEl = document.querySelector('#print-sheet .ps-when');
  var PS_NOTE_DEFAULT = psNoteEl ? psNoteEl.textContent : '';
  var PS_WHEN_DEFAULT = psWhenEl ? psWhenEl.textContent : '';
  var PS_UNTRACKED_TEXT = '약관 요율 미확인 · 금액 계산 없음';
  function fillPrintSheet() {
    if (!CALC || !CALC.apps) return;
    var F = CALC.firstSeat || null;
    var want = (vbState && vbState.slug) || currentSlug || CALC.defaultApp;
    var amount = (vbState && vbState.amount) || currentAmount || 300000;
    var setT = function (id, v) { var el = document.getElementById(id); if (el) el.textContent = v; };
    var fillSteps = function () {
      var s = readSteps();
      var labels = ['1. 준비물 확인 (약 3분) · 간편인증 또는 공동인증서, 환급받을 계좌, 소득·공제 자료',
                    '2. 경로 이동 (약 5분) · 국세청 홈택스·손택스에서 환급 조회·신고 열기 (https://www.hometax.go.kr/)',
                    '3. 알림·저장 (약 2분) · 5월 신고 시즌 알림(.ics)을 캘린더에 넣고 결과 저장'];
      var box = document.getElementById('ps-steps');
      if (box) {
        box.innerHTML = labels.map(function (t, i) {
          var done = !!s[String(i + 1)];
          return '<li' + (done ? ' class="is-done"' : '') + '>' + (done ? '[완료] ' : '[ ] ') + escHtml(t) + '</li>';
        }).join('');
      }
    };
    // 추적 10곳 밖 앱(세무통·SSEM): 마지막 추적 앱 금액으로 폴백하지 않고 인쇄 시트도 '약관 요율 미확인'만 적는다.
    var untracked = (!CALC.apps[want] && F && (F.bySlug || {})[want]) ? F.bySlug[want] : null;
    if (untracked) {
      setT('ps-amount', formatKRW(amount) + '원');
      setT('ps-app', untracked.name + ' (1번 자리 ' + (untracked.first || 0) + '/' + F.answers + '석 · 추적 10곳 밖 앱)');
      setT('ps-obs', '추적 10곳 밖 앱 · 질문 1 4주 창 값 없음');
      setT('ps-fee', PS_UNTRACKED_TEXT);
      setT('ps-net', PS_UNTRACKED_TEXT);
      setT('ps-gap', PS_UNTRACKED_TEXT);
      setT('ps-verdict', untracked.name + '은(는) 추적 10곳 밖 앱이라 약관 요율을 확인하지 않아 금액 계산 없음. '
        + '수수료·실수령을 계산하지 않고, 1번 자리 검수 결과는 화면의 「AI 1번 자리 사전 검수 영수증」에 그대로 있습니다.');
      setT('ps-url', buildShareUrl(amount, want));
      if (psWhenEl) psWhenEl.textContent = PS_WHEN_DEFAULT.replace('지금 화면의 조건으로 계산',
        '지금 화면 선택: ' + untracked.name + ' (추적 10곳 밖 앱 · 약관 요율 미확인 · 금액 계산 없음)');
      if (psNoteEl) psNoteEl.textContent = '추적 10곳 밖 앱(' + untracked.name + ')은 공식 약관에서 요율을 확인한 추적 10곳에 없어 수수료·실수령 금액을 계산하지 않았습니다(약관 요율 미확인 · 금액 계산 없음). '
        + '1번 자리 검수 결과는 화면의 「AI 1번 자리 사전 검수 영수증」에 있습니다. 이 문서는 세무 조언이 아니며 실제 금액은 결제 화면과 약관에서 확인하세요.';
      fillSteps();
      return;
    }
    var slug = want;
    if (!CALC.apps[slug]) slug = (vbState && vbState.calcSlug) || CALC.defaultApp;
    var meta = CALC.apps[slug];
    if (!meta) return;
    var d = boardCalc(amount, slug);
    if (!d) return;
    var won = function (t) { return (t === '계산 보류' || t === '—') ? '' : '원'; };
    setT('ps-amount', formatKRW(amount) + '원');
    setT('ps-app', meta.name + ' (' + (meta.kind === 'public' ? '공공' : '민간') + ')');
    setT('ps-obs', '언급 ' + (meta.mention_label || (meta.mentions != null ? meta.mentions + '/' + meta.trials + '회' : '—'))
      + (meta.mean_rank != null ? ' · 답변 평균 순번 ' + Number(meta.mean_rank).toFixed(1) + '번째' : ''));
    setT('ps-fee', d.lossText + won(d.lossText));
    setT('ps-net', d.netText + won(d.netText));
    setT('ps-gap', d.gapText + won(d.gapText));
    setT('ps-verdict', d.verdict + ' ' + d.advice);
    setT('ps-url', buildShareUrl(amount, slug));
    if (psWhenEl) psWhenEl.textContent = PS_WHEN_DEFAULT;
    if (psNoteEl) psNoteEl.textContent = PS_NOTE_DEFAULT;
    fillSteps();
  }
  window.addEventListener('beforeprint', fillPrintSheet);

  // ---- 최근 계산 기록 (localStorage) ----
  var histList = document.getElementById('calc-history');
  var histEmpty = document.getElementById('history-empty');
  var histClear = document.getElementById('history-clear');
  var histTimer = 0;

  function readHistory() {
    var arr = readStore(HIST_KEY, []);
    return Array.isArray(arr) ? arr.filter(function (x) { return x && typeof x.amt === 'number' && x.app; }) : [];
  }
  function fmtWhen(ts) {
    var d = new Date(ts);
    if (isNaN(d.getTime())) return '';
    function p(n) { return (n < 10 ? '0' : '') + n; }
    return (d.getMonth() + 1) + '.' + d.getDate() + '. ' + p(d.getHours()) + ':' + p(d.getMinutes());
  }
  function renderHistory() {
    if (!histList || !CALC) return;
    var list = readHistory();
    var F = CALC.firstSeat || null;
    histList.innerHTML = '';
    var shown = 0;
    list.forEach(function (item) {
      var meta = CALC.apps[item.app];
      // 추적 10곳 밖 앱(세무통·SSEM)도 보관 목록에 남긴다 — 금액을 지어내지 않고 1번 자리 결과·안내만 적는다.
      var fsEntry = (!meta && F && (F.bySlug || {})[item.app]) ? F.bySlug[item.app] : null;
      if (!meta && !fsEntry) return;
      var li = document.createElement('li'); li.className = 'history-item';
      var btn = document.createElement('button');
      btn.type = 'button'; btn.className = 'history-btn';
      btn.setAttribute('data-amt', String(item.amt)); btn.setAttribute('data-app', item.app);
      var main = document.createElement('span'); main.className = 'history-main';
      var sub = document.createElement('span'); sub.className = 'history-sub';
      if (meta) {
        var n = netAt(item.amt, meta);
        main.textContent = formatKRW(item.amt) + '원 · ' + meta.name;
        var netTxt = n.pending ? '계산 보류 — 요율 확인 중'
          : ('예상 실수령 ' + (n.min === n.max ? formatKRW(n.min) : formatKRW(n.min) + '~' + formatKRW(n.max)) + '원');
        sub.textContent = netTxt + (item.at ? ' · ' + fmtWhen(item.at) : '');
      } else {
        main.textContent = formatKRW(item.amt) + '원 · ' + fsEntry.name;
        sub.textContent = '1번 자리 ' + (fsEntry.first || 0) + '/' + F.answers + '석 · 약관 요율 미확인(금액 계산 없음)'
          + (item.at ? ' · ' + fmtWhen(item.at) : '');
      }
      btn.appendChild(main); btn.appendChild(sub); li.appendChild(btn); histList.appendChild(li);
      shown += 1;
    });
    histList.hidden = !shown;
    if (histEmpty) histEmpty.hidden = shown > 0;
  }
  function saveHistoryNow(amount, slug) {
    var list = readHistory().filter(function (x) { return !(x.amt === amount && x.app === slug); });
    list.unshift({ amt: amount, app: slug, at: Date.now() });
    writeStore(HIST_KEY, list.slice(0, 6));
    renderHistory();
  }
  function scheduleHistory(amount, slug) {
    clearTimeout(histTimer);
    histTimer = setTimeout(function () { saveHistoryNow(amount, slug); }, 550);
  }
  if (histList) {
    histList.addEventListener('click', function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest('.history-btn') : null;
      if (!btn) return;
      var amt = parseInt(btn.getAttribute('data-amt'), 10) || 0;
      var slug = btn.getAttribute('data-app');
      if (window.HGD.applyCondition) window.HGD.applyCondition(String(amt), slug);
      applyBoardChange(amt, slug, false);
      if (vbAmountInput) vbAmountInput.value = formatKRW(amt);
      syncUrlAndLinks();
      var board = document.getElementById('verify-board');
      if (board && board.scrollIntoView) board.scrollIntoView({ behavior: REDUCE ? 'auto' : 'smooth', block: 'start' });
    });
    renderHistory();
  }
  if (histClear) {
    histClear.addEventListener('click', function () {
      writeStore(HIST_KEY, []);
      renderHistory();
      if (histClear) { histClear.textContent = '기록을 지웠습니다'; setTimeout(function () { histClear.textContent = '기록 전체 삭제'; }, 1600); }
    });
  }

  // ---- 조건 공유 링크 복사 — 화면에 보이는 선택(vbState.slug · vbState.amount)과 같은 앱 링크를 만든다 ----
  function updateShareButtonTitle() {
    var btns = document.querySelectorAll('.js-share-link');
    Array.prototype.forEach.call(btns, function (b) {
      b.title = vbState.slug ? buildShareUrl(vbState.amount || 0, vbState.slug) : '';
    });
  }
  var shareButtons = document.querySelectorAll('.js-share-link');
  Array.prototype.forEach.call(shareButtons, function (btn) {
    btn.addEventListener('click', function () {
      if (!vbState.slug) return;
      var url = buildShareUrl(vbState.amount || 0, vbState.slug);
      var statusId = btn.id === 'share-link' ? 'share-status' : 'rc-status';
      copyText(url, document.getElementById(statusId), '조건 링크를 복사했습니다');
    });
  });

  // ---- 바로 실행 3단계 체크리스트 ----
  var stepBoxes = document.querySelectorAll('#run-steps input[type="checkbox"]');
  var stepProgress = document.getElementById('step-progress');
  var stepAppLink = document.getElementById('step-app-link');
  function readSteps() {
    var s = readStore(STEP_KEY, {});
    return (s && typeof s === 'object') ? s : {};
  }
  function renderSteps() {
    var s = readSteps();
    var done = 0;
    Array.prototype.forEach.call(stepBoxes, function (cb) {
      var k = cb.getAttribute('data-step');
      cb.checked = !!s[k];
      if (cb.checked) done += 1;
      var item = cb.closest ? cb.closest('.rs-item') : null;
      if (item) item.classList.toggle('is-done', cb.checked);
    });
    if (stepProgress) stepProgress.textContent = done + '/3 완료';
  }
  Array.prototype.forEach.call(stepBoxes, function (cb) {
    cb.addEventListener('change', function () {
      var s = readSteps();
      s[cb.getAttribute('data-step')] = cb.checked;
      writeStore(STEP_KEY, s);
      renderSteps();
    });
  });
  function updateStepAppLink(slug) {
    if (!stepAppLink || !CALC) return;
    var F = CALC.firstSeat;
    var entry = (!CALC.apps[slug] && F && (F.bySlug || {})[slug]) || null;
    if (entry) {
      stepAppLink.href = entry.url || 'fees.html';
      stepAppLink.textContent = entry.name + ' GenRank 원문 보기 ↗';
      stepAppLink.setAttribute('target', '_blank');
      stepAppLink.setAttribute('rel', 'noopener');
      return;
    }
    if (!CALC.apps[slug]) return;
    stepAppLink.removeAttribute('target');
    stepAppLink.removeAttribute('rel');
    stepAppLink.href = 'app/' + slug + '.html';
    stepAppLink.textContent = '선택한 앱(' + CALC.apps[slug].name + ') 페이지 보기';
  }
  function buildSummaryText() {
    if (!CALC) return '';
    var slug = currentSlug || (window.HGD.getCondition ? window.HGD.getCondition().slug : null);
    var amount = currentAmount || (window.HGD.getCondition ? window.HGD.getCondition().amount : 0);
    var meta = CALC.apps[slug];
    if (!meta) return '';
    var d = boardCalc(amount, slug);
    var won = function (t) { return (t === '계산 보류' || t === '—') ? '' : '원'; };
    var lines = [
      '[환급 그대로] ' + (CALC.week_label || CALC.week || '') + ' GenRank.com 스냅샷 기준 — 환급금 사전 검수 영수증',
      '예상 환급액: ' + formatKRW(amount) + '원 · 선택한 앱: ' + meta.name + ' (' + (meta.kind === 'public' ? '공공' : '민간') + ')',
      'AI 언급 순위: 추적 10곳 중 ' + d.trackedRank + '위 (' + (meta.mention_label || '') + ')',
      '실제 나가는 수수료(손실액): ' + d.lossText + won(d.lossText),
      '예상 실수령: ' + d.netText + won(d.netText),
      '공공 경로(' + d.bestName + ') 대비 차액: ' + d.gapText + won(d.gapText),
      '분기 판정: ' + d.verdict + ' / ' + d.advice,
      '조건 링크: ' + buildShareUrl(amount, slug),
      '출처: GenRank.com · 세무 조언이 아니며 실제 금액은 결제 화면과 약관에서 확인하세요.'
    ];
    return lines.join('\n');
  }
  var copySummaryBtn = document.getElementById('copy-summary');
  if (copySummaryBtn) {
    copySummaryBtn.addEventListener('click', function () {
      copyText(buildSummaryText(), document.getElementById('copy-status'), '내 결과 요약을 복사했습니다');
    });
  }
  var printBtn = document.getElementById('print-report');
  if (printBtn) {
    printBtn.addEventListener('click', function () { fillPrintSheet(); window.print(); });
  }
  var vbPrintBtn = document.getElementById('vb-print');
  if (vbPrintBtn) {
    vbPrintBtn.addEventListener('click', function () { fillPrintSheet(); window.print(); });
  }
  renderSteps();

  // ---- 초기 상태: URL 쿼리 (?amt=&app=&w=) 우선, 없으면 기본값 ----
  (function initState() {
    if (!CALC) return;
    var qs = '';
    try { qs = new URLSearchParams(location.search); } catch (e) { qs = null; }
    var qAmt = qs ? toDigits(qs.get('amt') || '') : '';
    var qApp = qs ? (qs.get('app') || '') : '';
    var qWatch = qs ? (qs.get('w') || '') : '';
    if (qWatch) {
      var wNow = readWatch();
      if (!Object.keys(wNow.apps).length) {
        var seeded = { at: Date.now(), week: CALC.week, label: CALC.week_label || '', apps: {} };
        qWatch.split(',').forEach(function (s) { var sn = watchSnap(s); if (sn) seeded.apps[s] = sn; });
        if (Object.keys(seeded.apps).length) writeStore(WATCH_KEY, seeded);
      }
    }
    var amt = qAmt ? parseInt(qAmt, 10) : null;
    var slug = (qApp && CALC.apps[qApp]) ? qApp : null;
    var fsSlug = (!slug && qApp && CALC.firstSeat && CALC.firstSeat.bySlug && CALC.firstSeat.bySlug[qApp]) ? qApp : null;
    if (amt !== null || slug || fsSlug) {
      var startAmt = amt !== null ? amt : 300000;
      var startSlug = slug || (CALC.defaultApp || 'sontax-app');
      if (window.HGD.applyCondition) window.HGD.applyCondition(String(startAmt), startSlug);
      applyBoardChange(startAmt, slug || fsSlug || startSlug, false);
      if (vbAmountInput) vbAmountInput.value = formatKRW(startAmt);
      // 주소창 · 3단계 앱 링크 · 조건 링크 title 을 실제로 화면에 뜬 앱(vbState.slug)으로 마지막에 한 번 더 맞춘다
      // (?app=semutong · ?app=ssem · ?app=sontax-app 처럼 주 계산기 앱이 그대로인 경우 _onMainChange 가 URL 을 기본 앱으로 덮었다).
      pushUrlState(startAmt, vbState.slug || startSlug);
      updateStepAppLink(vbState.slug || startSlug);
      updateShareButtonTitle();
    } else {
      var mainCond = window.HGD.getCondition ? window.HGD.getCondition() : { slug: CALC.defaultApp, amount: 300000 };
      currentSlug = mainCond.slug; currentAmount = mainCond.amount;
      renderBoard(vbState.amount, vbState.slug);
      // 3단계 카드 앱 링크도 첫 화면 슬립의 기본 앱(삼쩜삼)과 맞춘다 — 주 계산기 기본값(손택스 앱)이 아니라
      updateStepAppLink(vbState.slug);
      updateShareButtonTitle();
    }
    renderWatch();
    fillPrintSheet();
  })();

  // ---- 런타임 스냅샷 비동기 fetch — 정적 HTML 상태 패널(#ds-loading · #ds-slow · #ds-error · #ds-empty · #ds-cached · #ds-recovered)을 켜고 끈다 ----
  var dsEl = document.getElementById('data-status');
  if (dsEl) {
    var snapUrl = dsEl.getAttribute('data-snapshot-url') || 'data/snapshot.json';
    var snapWeek = dsEl.getAttribute('data-week') || '';
    var dsLine = document.getElementById('ds-line');
    var dsCachedText = document.getElementById('ds-cached-text');
    var dsNodes = {
      loading: document.getElementById('ds-loading'),
      slow: document.getElementById('ds-slow'),
      error: document.getElementById('ds-error'),
      empty: document.getElementById('ds-empty'),
      cached: document.getElementById('ds-cached'),
      recovered: document.getElementById('ds-recovered')
    };
    var snapLoaded = false;
    var slowTimer = 0;
    var hadIssue = false;
    var inFlight = false;

    function dsSetLine(html) { if (dsLine) dsLine.innerHTML = html; }
    function dsShow(state) {
      dsEl.setAttribute('data-state', state);
      Object.keys(dsNodes).forEach(function (k) { if (dsNodes[k]) dsNodes[k].hidden = (k !== state); });
    }
    function dsLoading() {
      clearTimeout(slowTimer);
      dsShow('loading');
      dsSetLine('<span class="ds-dot" aria-hidden="true"></span>내장 스냅샷(' + escHtml(snapWeek) + ' 주)으로 동작합니다 · data/snapshot.json 불러오는 중…');
      slowTimer = setTimeout(function () {
        if (dsEl.getAttribute('data-state') !== 'loading') return;
        hadIssue = true;
        dsEl.setAttribute('data-state', 'slow');
        if (dsNodes.loading) dsNodes.loading.hidden = false;
        if (dsNodes.slow) dsNodes.slow.hidden = false;
      }, 2500);
    }
    function dsOk(d) {
      clearTimeout(slowTimer);
      inFlight = false;
      var when = d.generated_at ? String(d.generated_at).replace('T', ' ').slice(0, 16) : '';
      dsShow('ok');
      if (dsNodes.recovered) dsNodes.recovered.hidden = !hadIssue;
      hadIssue = false;
      dsSetLine('<span class="ds-dot ds-ok" aria-hidden="true"></span><span id="ds-ok-text">스냅샷 동기화됨 · '
        + escHtml(d.week) + ' 주(' + escHtml(d.week_label || '') + ') · 앱 ' + Object.keys(d.apps || {}).length
        + '곳 · 스냅샷 생성 ' + escHtml(when) + ' · <a href="data/snapshot.json">data/snapshot.json</a></span>');
    }
    function dsCached(d, why) {
      clearTimeout(slowTimer);
      inFlight = false;
      hadIssue = true;
      if (dsCachedText) {
        dsCachedText.textContent = (why === 'offline' ? '오프라인' : '네트워크 오류') + ' — 저장된 캐시 스냅샷('
          + (d.week || snapWeek) + ' 주)으로 계속 동작합니다. 화면의 계산은 내장 스냅샷과 같은 값입니다.';
      }
      dsShow('cached');
      dsSetLine('<span class="ds-dot" aria-hidden="true"></span>내장 스냅샷(' + escHtml(snapWeek) + ' 주)과 저장된 캐시 스냅샷으로 동작합니다 · data/snapshot.json 연결 끊김');
    }
    function dsError() {
      clearTimeout(slowTimer);
      inFlight = false;
      hadIssue = true;
      dsShow('error');
      dsSetLine('<span class="ds-dot" aria-hidden="true"></span>내장 스냅샷(' + escHtml(snapWeek) + ' 주)으로 계속 동작합니다 · data/snapshot.json 연결 실패');
    }
    function dsEmpty() {
      clearTimeout(slowTimer);
      inFlight = false;
      hadIssue = true;
      dsShow('empty');
      dsSetLine('<span class="ds-dot" aria-hidden="true"></span>내장 스냅샷(' + escHtml(snapWeek) + ' 주)으로 표시합니다 · data/snapshot.json에 앱 데이터 없음');
    }
    function applySnapshot(d) {
      snapLoaded = true;
      window.HGD.snapshot = d;
      dsEl.setAttribute('data-snapshot-week', d.week || '');
    }
    function readSnapCache() {
      var c = readStore(SNAP_KEY, null);
      return (c && c.apps && Object.keys(c.apps).length) ? c : null;
    }
    function finishWithCache() {
      var c = readSnapCache();
      if (c) { applySnapshot(c); dsCached(c, navigator.onLine === false ? 'offline' : 'error'); }
      else { dsError(); }
    }
    function loadSnapshot() {
      if (inFlight) return;
      inFlight = true;
      dsLoading();
      if (navigator.onLine === false) {
        var c0 = readSnapCache();
        if (c0) { applySnapshot(c0); dsCached(c0, 'offline'); }
        else { dsError(); }
        return;
      }
      if (!window.fetch) { finishWithCache(); return; }
      var timedOut = false;
      var timer = setTimeout(function () { timedOut = true; finishWithCache(); }, 6000);
      fetch(snapUrl, { cache: 'no-store' }).then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      }).then(function (d) {
        if (timedOut) { inFlight = false; return; }
        clearTimeout(timer);
        if (!d || !d.apps || Object.keys(d.apps).length === 0) { dsEmpty(); return; }
        applySnapshot(d);
        writeStore(SNAP_KEY, d);
        dsOk(d);
      }).catch(function () {
        if (timedOut) { inFlight = false; return; }
        clearTimeout(timer);
        finishWithCache();
      });
    }
    Array.prototype.forEach.call(document.querySelectorAll('.ds-retry'), function (btn) {
      btn.addEventListener('click', function () { loadSnapshot(); });
    });
    loadSnapshot();
    window.addEventListener('offline', function () {
      if (snapLoaded && dsEl.getAttribute('data-state') === 'ok') {
        dsCached(window.HGD.snapshot || {}, 'offline');
      }
    });
    window.addEventListener('online', function () {
      if (dsEl.getAttribute('data-state') !== 'ok') loadSnapshot();
    });
  }

  // ------------------------------------------------------------------ 순위 필터 + 앱 이름 검색
  var filterButtons = document.querySelectorAll('.filter .chip');
  var ledger = document.getElementById('rank-ledger') || document.querySelector('.ledger');
  var searchInput = document.getElementById('app-search');
  var searchClear = document.getElementById('app-search-clear');
  var searchEmpty = document.getElementById('search-empty');
  var rankKind = 'all';

  function applyRankFilter() {
    if (!ledger) return;
    var q = searchInput ? String(searchInput.value || '').trim().toLowerCase() : '';
    var shown = 0;
    Array.prototype.forEach.call(ledger.querySelectorAll('.ledger-row'), function (row) {
      var kindOk = rankKind === 'all' || row.getAttribute('data-kind') === rankKind;
      var nameEl = row.querySelector('.l-name');
      var nameTxt = nameEl ? nameEl.textContent.toLowerCase() : '';
      var qOk = !q || nameTxt.indexOf(q) !== -1;
      var show = kindOk && qOk;
      row.hidden = !show;
      if (show) shown += 1;
    });
    if (searchEmpty) {
      if (shown === 0 && q) {
        searchEmpty.hidden = false;
        searchEmpty.textContent = '‘' + searchInput.value.trim() + '’에 해당하는 앱이 없습니다 — 검색어를 지우면 전체 목록이 다시 보입니다.';
      } else if (shown === 0) {
        searchEmpty.hidden = false;
        searchEmpty.textContent = '이 분류에 해당하는 앱이 없습니다 — 전체를 눌러 보세요.';
      } else {
        searchEmpty.hidden = true;
      }
    }
  }

  if (filterButtons.length) {
    Array.prototype.forEach.call(filterButtons, function (btn) {
      btn.addEventListener('click', function () {
        rankKind = btn.getAttribute('data-filter');
        Array.prototype.forEach.call(filterButtons, function (b) {
          var on = b === btn;
          b.classList.toggle('is-on', on);
          b.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
        applyRankFilter();
      });
    });
  }
  if (searchInput) {
    searchInput.addEventListener('input', applyRankFilter);
  }
  if (searchClear) {
    searchClear.addEventListener('click', function () {
      if (searchInput) { searchInput.value = ''; searchInput.focus(); }
      applyRankFilter();
    });
  }

  // ------------------------------------------------------------------ 스크롤 모션
  var progressEl = document.querySelector('.scroll-progress');
  var masthead = document.querySelector('.masthead');
  var darkBands = Array.prototype.slice.call(document.querySelectorAll('.band-dark'));
  var hero = document.querySelector('.hero');
  var heroCopy = document.querySelector('[data-hero-copy]');
  var scrollCue = document.querySelector('.scroll-cue');

  var revealTargets = Array.prototype.slice.call(document.querySelectorAll('[data-reveal]'));
  var groupEls = Array.prototype.slice.call(document.querySelectorAll('[data-reveal-group]'));
  var countEls = Array.prototype.slice.call(document.querySelectorAll('[data-count]'));

  function markIn(el) { el.classList.add('is-in'); }

  function revealAll() {
    revealTargets.forEach(markIn);
    groupEls.forEach(function (g) {
      Array.prototype.forEach.call(g.querySelectorAll('[data-reveal]'), markIn);
    });
  }

  function formatCount(val, decimals) {
    var n = decimals > 0 ? val.toFixed(decimals) : String(Math.round(val));
    var parts = n.split('.');
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return parts.join('.');
  }

  function runCount(el) {
    if (el.getAttribute('data-counted') === '1') return;
    el.setAttribute('data-counted', '1');
    var target = parseFloat(el.getAttribute('data-count'));
    if (isNaN(target)) return;
    var dec = parseInt(el.getAttribute('data-decimals') || '0', 10);
    if (REDUCE) { el.textContent = formatCount(target, dec); return; }
    var dur = parseInt(el.getAttribute('data-dur') || '1250', 10);
    var t0 = null;
    var step = function (ts) {
      if (t0 === null) t0 = ts;
      var p = Math.min(1, (ts - t0) / dur);
      el.textContent = formatCount(target * easeOutCubic(p), dec);
      if (p < 1) requestAnimationFrame(step);
      else el.textContent = formatCount(target, dec);
    };
    el.textContent = formatCount(0, dec);
    requestAnimationFrame(step);
  }

  if (REDUCE || !('IntersectionObserver' in window)) {
    revealAll();
    if (!REDUCE && !('IntersectionObserver' in window)) countEls.forEach(runCount);
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        var t = en.target;
        if (t.hasAttribute('data-reveal-group')) {
          Array.prototype.forEach.call(t.querySelectorAll('[data-reveal]'), markIn);
        } else {
          markIn(t);
        }
        io.unobserve(t);
      });
    }, { rootMargin: '0px 0px -6% 0px', threshold: 0.01 });

    revealTargets.forEach(function (el) {
      if (el.closest && el.closest('[data-reveal-group]')) return;
      io.observe(el);
    });
    groupEls.forEach(function (g) { io.observe(g); });

    var cio = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        runCount(en.target);
        cio.unobserve(en.target);
      });
    }, { rootMargin: '0px 0px -4% 0px', threshold: 0.01 });
    countEls.forEach(function (el) { cio.observe(el); });
  }

  var ticking = false;
  function onFrame() {
    ticking = false;
    var y = window.pageYOffset || docEl.scrollTop || 0;
    var docH = Math.max(1, docEl.scrollHeight - window.innerHeight);
    var p = Math.min(1, Math.max(0, y / docH));
    if (progressEl) progressEl.style.transform = 'scaleX(' + p.toFixed(4) + ')';

    if (masthead) {
      var navBottom = masthead.getBoundingClientRect().bottom;
      var dark = false;
      for (var i = 0; i < darkBands.length; i++) {
        var br = darkBands[i].getBoundingClientRect();
        if (br.top <= navBottom - 1 && br.bottom > navBottom - 1) { dark = true; break; }
      }
      if (dark !== masthead.classList.contains('is-dark')) masthead.classList.toggle('is-dark', dark);
    }

    if (hero && heroCopy && !REDUCE) {
      var hr = hero.getBoundingClientRect();
      var hp = Math.min(1, Math.max(0, -hr.top / Math.max(1, hr.height)));
      heroCopy.style.transform = 'translate3d(0,' + (hp * 84).toFixed(2) + 'px,0) scale(' + (1 - hp * 0.06).toFixed(4) + ')';
      heroCopy.style.opacity = Math.max(0, 1 - hp * 1.15).toFixed(3);
      if (scrollCue) scrollCue.style.opacity = Math.max(0, 1 - hp * 2.5).toFixed(3);
    }
  }
  function requestTick() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(onFrame);
  }
  window.addEventListener('scroll', requestTick, { passive: true });
  window.addEventListener('resize', requestTick);
  window.addEventListener('load', requestTick);
  onFrame();
})();
