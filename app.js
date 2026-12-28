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

  // 영수증 계산 — build_site.py receipt_calc 와 같은 규칙·같은 문구 (스냅샷 JSON 결정론 계산)
  function receiptCalc(amount, slug) {
    var meta = CALC.apps[slug];
    if (!meta) return null;
    var nr = netAt(amount, meta);
    var best = bestNetOf(amount);
    var tr = meta.tracked_rank;
    var rawLo = meta.fee_status === 'verified_fixed' ? meta.rate : meta.rate_min;
    var rawHi = meta.fee_status === 'verified_fixed' ? meta.rate : meta.rate_max;
    var convAmts = [300000, 500000, 1000000];
    var convLabels = ['30만', '50만', '100만'];
    var out = {
      meta: meta, slug: slug, amount: amount, trackedRank: tr,
      weekLabel: CALC.week_label || CALC.week || '',
      mentionMeta: meta.name + ' · ' + (meta.mention_label || '') + ' · ' + (meta.kind === 'public' ? '공공' : '민간'),
      noLine: (CALC.week_label || CALC.week || '') + ' · ' + meta.name + ' · ' + formatKRW(amount) + '원',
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
      out.status = 'pending';
      out.lossText = '계산 보류';
      out.lossSub = nr.kind === 'unverified' ? '요율 확인 중 — 공식 문서에 자체 요율이 없습니다'
        : '고정 수수료 적용 가능 — 정액 비공개(' + formatKRW(nr.threshold || 1000000) + '원 이상)';
      out.gapText = '—';
      out.netText = '계산 보류';
      out.rankText = tr + '위 → 계산 불가';
      out.verdict = nr.kind === 'unverified'
        ? (meta.name + ' — 공식 문서에 요율이 없어 금액을 계산하지 않습니다(요율 확인 중).')
        : (meta.name + ' — 예상 환급액 100만 원 이상은 고정 수수료 적용 가능(정액 비공개)으로 계산을 보류합니다.');
      out.annual = '—';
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
      out.lossSub = '공공 직접 서비스 · 별도 이용료 안내 확인되지 않음';
      out.netText = formatKRW(amount);
      out.verdict = meta.operator
        ? (meta.name + ' — 공공 직접 서비스(' + meta.operator + '). 별도 이용료 안내가 확인되지 않아 실수령 ' + formatKRW(amount) + '원 기준으로 비교합니다.')
        : (meta.name + ' — 공공 직접 서비스. 별도 이용료 안내가 확인되지 않아 실수령 ' + formatKRW(amount) + '원 기준으로 비교합니다.');
      out.annual = '공공 직접 서비스 · 누적 손실 0원';
      return out;
    }
    out.status = 'loss';
    out.lossText = feeRangeText(nr.feeMin, nr.feeMax);
    out.netText = nr.min === nr.max ? formatKRW(nr.min) : formatKRW(nr.min) + '~' + formatKRW(nr.max);
    if (nr.kind === 'reference') {
      out.lossSub = '참고 ' + rateText(rawLo) + '~' + rateText(rawHi) + '% · 2022년 공식 게시물 참고 범위 · 현재 적용 여부 미확인';
    } else if (nr.kind === 'fixed') {
      out.lossSub = '요율 ' + rateText(rawLo) + '% + 부가세 10% 별도 (포함 ' + rateText(nr.rateHi) + '%) · 공식 고객센터·약관 확인';
    } else {
      var bits = ['요율 ' + rateText(rawLo) + '~' + rateText(rawHi) + '% · 공식 고객센터·약관 확인'];
      if (meta.vat_separate === null || meta.vat_separate === undefined) bits.push('부가세 포함 여부 미확인');
      if (meta.fixed_fee_threshold_krw) bits.push(formatKRW(meta.fixed_fee_threshold_krw) + '원 이상 고정 수수료 전환');
      out.lossSub = bits.join(' · ');
    }
    out.verdict = meta.name + ' — ' + formatKRW(amount) + '원 중 ' + out.lossText + '원이 수수료로 나갑니다. 공공 경로('
      + out.bestName + ') 대비 차액 ' + out.gapText + '원.';
    out.annual = '연 1회 환급 기준 · 3년 누적 ' + feeRangeText(3 * nr.feeMin, 3 * nr.feeMax) + '원';
    return out;
  }

  // ---- 공유 URL 쿼리 (?amt=&app=) · localStorage 기록 ----
  var HIST_KEY = 'hgd_calc_history_v1';
  var STEP_KEY = 'hgd_run_steps_v1';
  var SNAP_KEY = 'hgd_snapshot_cache_v1';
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
    return base + '?amt=' + encodeURIComponent(String(amount)) + '&app=' + encodeURIComponent(String(slug));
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

  // ---- 히어로: AI 오추천 손실액 영수증 (단 한 장의 인터랙티브 영수증) ----
  var receiptRoot = document.getElementById('loss-receipt');
  var rcAmountInput = document.getElementById('rc-amount');
  var rcPills = document.querySelectorAll('.rc-pill');
  var rcQuick = document.querySelectorAll('.rc-quick .rc-q');
  var rcState = { slug: (CALC && CALC.defaultDiagApp) || 'samjjomsam', amount: (CALC && CALC.defaultDiagAmount) || 300000 };
  var rcUserTouched = false;

  function rcMoneyHtml(txt) {
    var t = String(txt == null ? '' : txt);
    if (t === '계산 보류' || t === '—') return escHtml(t);
    return escHtml(t) + '<span class="rc-unit">원</span>';
  }

  function renderReceipt(amount, slug) {
    if (!receiptRoot || !CALC || !CALC.apps[slug]) return;
    var d = receiptCalc(amount, slug);
    if (!d) return;
    var noEl = document.getElementById('rc-no');
    if (noEl) noEl.textContent = d.noLine;
    var lossEl = document.getElementById('rc-loss');
    lossEl.innerHTML = rcMoneyHtml(d.lossText);
    lossEl.classList.toggle('is-zero', d.status === 'free');
    lossEl.classList.toggle('is-pending', d.status === 'pending');
    document.getElementById('rc-loss-sub').textContent = d.lossSub;
    document.getElementById('rc-gap').innerHTML = rcMoneyHtml(d.gapText);
    document.getElementById('rc-net').innerHTML = rcMoneyHtml(d.netText);
    document.getElementById('rc-rank').textContent = d.rankText;
    document.getElementById('rc-verdict').textContent = d.verdict;
    document.getElementById('rc-annual').textContent = d.annual;
    var convEls = document.querySelectorAll('#rc-conv .rc-conv-item');
    Array.prototype.forEach.call(convEls, function (li, i) {
      var c = d.conv[i];
      if (!c) return;
      var strong = li.querySelector('strong');
      if (strong) strong.textContent = c.text;
      li.classList.toggle('is-on', c.on);
      li.classList.toggle('is-pending', c.pending);
    });
    Array.prototype.forEach.call(rcPills, function (btn) {
      var on = btn.getAttribute('data-app') === slug;
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    Array.prototype.forEach.call(rcQuick, function (btn) {
      btn.classList.toggle('is-on', parseInt(btn.getAttribute('data-amount'), 10) === amount);
    });
    try { window.HGD._receiptLast = d; } catch (e) {}
  }

  function applyReceiptChange(amount, slug, fromUser) {
    rcState.amount = amount; rcState.slug = slug;
    if (fromUser) rcUserTouched = true;
    if (rcAmountInput && fromUser) rcAmountInput.value = amount ? parseInt(amount, 10).toLocaleString('ko-KR') : '';
    renderReceipt(amount, slug);
    if (fromUser && window.HGD.applyCondition) window.HGD.applyCondition(amount ? String(amount) : '', slug);
  }

  // 영수증 이미지 저장 — 브라우저 canvas 로 그려 PNG 다운로드 (외부 라이브러리 없음)
  function saveReceiptImage(amount, slug) {
    if (!CALC || !CALC.apps[slug]) return;
    var d = receiptCalc(amount, slug);
    var st = document.getElementById('rc-status');
    var W = 1080, pad = 64, LW = W - pad * 2;
    var FONT = '"HGD Sans", "Noto Sans CJK KR", "Apple SD Gothic Neo", sans-serif';
    var MONO = 'ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace';
    var cv = document.createElement('canvas');
    cv.width = W; cv.height = 16;
    var ctx = cv.getContext('2d');
    if (!ctx) { if (st) st.textContent = '이 브라우저에서는 이미지 저장을 지원하지 않습니다'; return; }
    var ops = [], y = 0;
    function setFont(w, s, mono) { ctx.font = w + ' ' + s + 'px ' + (mono ? MONO : FONT); }
    function wrap(text, maxW) {
      var out = [], cur = '';
      for (var i = 0; i < text.length; i++) {
        var ch = text.charAt(i);
        if (ch === '\n') { out.push(cur); cur = ''; continue; }
        var t = cur + ch;
        if (ctx.measureText(t).width > maxW && cur) { out.push(cur); cur = ch; } else cur = t;
      }
      if (cur) out.push(cur);
      return out;
    }
    function text(t, opt) {
      opt = opt || {};
      var s = opt.s || 26, w = opt.w || 400, mono = !!opt.mono;
      setFont(w, s, mono);
      var lines = opt.wrap ? wrap(String(t), opt.maxW || LW) : [String(t)];
      var lh = Math.round(s * (opt.lh || 1.48));
      var x = opt.x != null ? opt.x : pad;
      var align = opt.align || 'left';
      var yStart = opt.at !== undefined ? opt.at : y;
      lines.forEach(function (ln, i) {
        ops.push({ k: 't', t: ln, x: x, y: yStart + Math.round(s * 0.98) + i * lh, s: s, w: w, c: opt.c || '#F5F5F7', mono: mono, a: align });
      });
      var end = yStart + lh * lines.length;
      if (opt.at === undefined) y = end;
      return end;
    }
    function gap(g) { y += g; }
    function rule(c) { ops.push({ k: 'l', y: y, c: c || 'rgba(255,255,255,.22)' }); y += 1; }

    gap(52);
    var topY = y;
    text('GenRank.com · ' + (d.weekLabel || '') + ' · 질문 1 · AI 6곳 24답 · 추적 10곳', { s: 21, mono: true, c: '#A1A1A6', at: topY });
    text(d.noLine, { s: 21, mono: true, c: '#A1A1A6', x: W - pad, align: 'right', at: topY });
    y = topY + 38;
    text('AI 오추천 손실액 영수증', { s: 54, w: 700 });
    text('AI가 많이 추천한 앱에서 받으면 내 환급금 중 얼마가 수수료로 나가는지, 영수증 한 장으로 계산합니다.', { s: 25, c: '#A1A1A6', wrap: true });
    gap(22); rule('rgba(255,255,255,.28)'); gap(24);
    text('내가 낼 환급금', { s: 25, c: '#A1A1A6' });
    text(formatKRW(amount) + '원', { s: 40, w: 700 });
    gap(12);
    text('AI가 많이 추천한 앱', { s: 25, c: '#A1A1A6' });
    text(d.mentionMeta, { s: 32, w: 700 });
    gap(22); rule(); gap(22);
    text('실제 나가는 수수료 · 손실액', { s: 26, c: '#A1A1A6' });
    var zero = d.status === 'free', pend = d.status === 'pending';
    text(pend ? d.lossText : (d.lossText + '원'), { s: pend ? 56 : 86, w: 700, c: zero ? '#30D158' : '#FF7B72' });
    text(d.lossSub, { s: 24, c: '#A1A1A6', wrap: true });
    gap(18);
    text('공공 직접 서비스(' + d.bestName + ') 대비 차액', { s: 25, c: '#A1A1A6' });
    text(pend ? d.gapText : (d.gapText + '원'), { s: 40, w: 700 });
    gap(8);
    text('예상 실수령', { s: 25, c: '#A1A1A6' });
    text(pend ? d.netText : (d.netText + '원'), { s: 40, w: 700 });
    gap(8);
    text('AI 언급 순위 → 실수령 순위', { s: 25, c: '#A1A1A6' });
    text(d.rankText, { s: 32, w: 700 });
    gap(22); rule(); gap(20);
    text('한 줄 판정', { s: 23, w: 700, c: '#2997FF' });
    text(d.verdict, { s: 30, w: 700, wrap: true });
    gap(20); rule(); gap(20);
    text('연간·조건별 손실액 환산', { s: 23, w: 700, c: '#2997FF' });
    text(d.conv.map(function (c) { return c.label + ' ' + c.text; }).join(' · '), { s: 28, w: 700, wrap: true });
    gap(4);
    text(d.annual, { s: 26, c: '#D2D2D7' });
    gap(18); rule(); gap(20);
    text('스냅샷 JSON 계산', { s: 23, w: 700, c: '#2997FF' });
    var insightEl = document.getElementById('rc-insight');
    var insightTxt = insightEl ? insightEl.textContent.replace(/^스냅샷 JSON 계산/, '').trim() : '';
    text(insightTxt, { s: 24, c: '#D2D2D7', wrap: true });
    gap(22); rule(); gap(20);
    text('공공 앱은 ‘공공 직접 서비스 · 별도 이용료 안내 확인되지 않음’, 민간 앱은 공식 문서에서 확인한 요율만 계산합니다. 세무 조언이 아닙니다.', { s: 21, c: '#A1A1A6', wrap: true });
    gap(8);
    var shareBase = (CALC.siteBase || location.href.split('#')[0].split('?')[0]);
    var shareTxt = shareBase + '?amt=' + encodeURIComponent(String(amount)) + '&app=' + encodeURIComponent(String(slug));
    text('출처: GenRank.com · ' + (d.weekLabel || '') + ' 측정 · ' + shareTxt, { s: 19, c: '#86868B', wrap: true });
    gap(22);
    var pat = [1, 2, 4, 1, 3, 1, 2, 1, 4, 2, 1, 3, 1, 1, 2, 3];
    var bx = pad;
    for (var bi = 0; bi < 48 && bx < W - pad; bi++) {
      var bw = pat[bi % pat.length];
      ops.push({ k: 'r', x: bx, y: y, w: bw, h: 30, c: 'rgba(255,255,255,.80)' });
      bx += bw + 3;
    }
    gap(30 + 40);

    cv.height = Math.max(320, y);
    ctx = cv.getContext('2d');
    ctx.fillStyle = '#0D0D0F'; ctx.fillRect(0, 0, W, cv.height);
    ctx.strokeStyle = 'rgba(255,255,255,.18)'; ctx.lineWidth = 2; ctx.strokeRect(2, 2, W - 4, cv.height - 4);
    ops.forEach(function (o) {
      if (o.k === 'l') {
        ctx.strokeStyle = o.c; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(pad, o.y); ctx.lineTo(W - pad, o.y); ctx.stroke();
      } else if (o.k === 'r') {
        ctx.fillStyle = o.c; ctx.fillRect(o.x, o.y, o.w, o.h);
      } else {
        ctx.font = o.w + ' ' + o.s + 'px ' + (o.mono ? MONO : FONT);
        ctx.fillStyle = o.c; ctx.textAlign = o.a; ctx.textBaseline = 'alphabetic';
        ctx.fillText(o.t, o.x, o.y);
      }
    });
    try {
      var url = cv.toDataURL('image/png');
      var a = document.createElement('a');
      a.href = url;
      a.download = 'hwangup-loss-receipt-' + amount + '-' + slug + '.png';
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      try { window.HGD._receiptPngLength = url.length; } catch (e2) {}
      if (st) { st.textContent = '영수증 이미지를 저장했습니다'; clearTimeout(st._t); st._t = setTimeout(function () { st.textContent = ''; }, 3500); }
    } catch (e) {
      if (st) st.textContent = '이미지 저장에 실패했습니다 — 내용 복사를 이용해 주세요';
    }
  }
  window.HGD.saveReceiptImage = saveReceiptImage;

  if (receiptRoot && CALC) {
    if (rcAmountInput) {
      rcAmountInput.addEventListener('input', function () {
        var digits = toDigits(rcAmountInput.value);
        if (rcAmountInput.value !== digits && digits !== '') rcAmountInput.value = parseInt(digits, 10).toLocaleString('ko-KR');
        applyReceiptChange(digits ? parseInt(digits, 10) : 0, rcState.slug, true);
      });
    }
    Array.prototype.forEach.call(rcQuick, function (btn) {
      btn.addEventListener('click', function () {
        var amt = parseInt(btn.getAttribute('data-amount'), 10) || 0;
        if (rcAmountInput) rcAmountInput.value = formatKRW(amt);
        applyReceiptChange(amt, rcState.slug, true);
      });
    });
    Array.prototype.forEach.call(rcPills, function (btn) {
      btn.addEventListener('click', function () {
        applyReceiptChange(rcState.amount, btn.getAttribute('data-app'), true);
      });
    });
    renderReceipt(rcState.amount, rcState.slug);

    var rcShare = document.getElementById('rc-share');
    if (rcShare) {
      rcShare.addEventListener('click', function () {
        var url = buildShareUrl(rcState.amount || 0, rcState.slug);
        var st = document.getElementById('rc-status');
        if (navigator.share) {
          navigator.share({ title: 'AI 오추천 손실액 영수증 — 환급 그대로', url: url }).then(function () {
            if (st) { st.textContent = '공유 창을 열었습니다'; setTimeout(function () { st.textContent = ''; }, 2800); }
          }, function () { copyText(url, st, '조건 링크를 복사했습니다'); });
        } else {
          copyText(url, st, '조건 링크를 복사했습니다');
        }
      });
    }
    var rcCopy = document.getElementById('rc-copy');
    if (rcCopy) {
      rcCopy.addEventListener('click', function () {
        copyText(buildSummaryText(), document.getElementById('rc-status'), '영수증 내용을 복사했습니다');
      });
    }
    var rcSave = document.getElementById('rc-save-img');
    if (rcSave) {
      rcSave.addEventListener('click', function () { saveReceiptImage(rcState.amount, rcState.slug); });
    }
  }

  window.HGD._onMainChange = function (slug, amount) {
    currentSlug = slug; currentAmount = amount;
    if (CALC && CALC.apps[slug]) {
      rcState.slug = slug; rcState.amount = amount;
      if (rcAmountInput) rcAmountInput.value = amount ? formatKRW(amount) : '';
      renderReceipt(amount, slug);
      pushUrlState(amount, slug);
      if (amount > 0) scheduleHistory(amount, slug);
      updateStepAppLink(slug);
      updateShareButtonTitle();
    }
  };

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
    histList.innerHTML = '';
    if (!list.length) {
      histList.hidden = true;
      if (histEmpty) histEmpty.hidden = false;
      return;
    }
    histList.hidden = false;
    if (histEmpty) histEmpty.hidden = true;
    list.forEach(function (item) {
      var meta = CALC.apps[item.app];
      if (!meta) return;
      var n = netAt(item.amt, meta);
      var li = document.createElement('li'); li.className = 'history-item';
      var btn = document.createElement('button');
      btn.type = 'button'; btn.className = 'history-btn';
      btn.setAttribute('data-amt', String(item.amt)); btn.setAttribute('data-app', item.app);
      var main = document.createElement('span'); main.className = 'history-main';
      main.textContent = formatKRW(item.amt) + '원 · ' + meta.name;
      var sub = document.createElement('span'); sub.className = 'history-sub';
      var netTxt = n.pending ? '계산 보류 — 요율 확인 중'
        : ('예상 실수령 ' + (n.min === n.max ? formatKRW(n.min) : formatKRW(n.min) + '~' + formatKRW(n.max)) + '원');
      sub.textContent = netTxt + (item.at ? ' · ' + fmtWhen(item.at) : '');
      btn.appendChild(main); btn.appendChild(sub); li.appendChild(btn); histList.appendChild(li);
    });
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
      applyReceiptChange(amt, slug, false);
      if (rcAmountInput) rcAmountInput.value = formatKRW(amt);
      var sim = document.getElementById('simulator');
      if (sim && sim.scrollIntoView) sim.scrollIntoView({ behavior: REDUCE ? 'auto' : 'smooth', block: 'start' });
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

  // ---- 조건 공유 링크 복사 ----
  function updateShareButtonTitle() {
    var btns = document.querySelectorAll('.js-share-link');
    Array.prototype.forEach.call(btns, function (b) {
      b.title = currentAmount ? buildShareUrl(currentAmount, currentSlug) : '';
    });
  }
  var shareButtons = document.querySelectorAll('.js-share-link');
  Array.prototype.forEach.call(shareButtons, function (btn) {
    btn.addEventListener('click', function () {
      if (!currentSlug) return;
      var url = buildShareUrl(currentAmount || 0, currentSlug);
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
    if (!stepAppLink || !CALC || !CALC.apps[slug]) return;
    stepAppLink.href = 'app/' + slug + '.html';
    stepAppLink.textContent = '선택한 앱(' + CALC.apps[slug].name + ') 페이지 보기';
  }
  function buildSummaryText() {
    if (!CALC) return '';
    var slug = currentSlug || (window.HGD.getCondition ? window.HGD.getCondition().slug : null);
    var amount = currentAmount || (window.HGD.getCondition ? window.HGD.getCondition().amount : 0);
    var meta = CALC.apps[slug];
    if (!meta) return '';
    var d = receiptCalc(amount, slug);
    var won = function (t) { return (t === '계산 보류' || t === '—') ? '' : '원'; };
    var lines = [
      '[환급 그대로] ' + (CALC.week_label || CALC.week || '') + ' GenRank.com 스냅샷 기준 — AI 오추천 손실액 영수증',
      '예상 환급액: ' + formatKRW(amount) + '원 · 선택한 앱: ' + meta.name + ' (' + (meta.kind === 'public' ? '공공' : '민간') + ')',
      'AI 언급 순위: 추적 10곳 중 ' + d.trackedRank + '위 (' + (meta.mention_label || '') + ')',
      '실제 나가는 수수료(손실액): ' + d.lossText + won(d.lossText),
      '예상 실수령: ' + d.netText + won(d.netText),
      '공공 경로(' + d.bestName + ') 대비 차액: ' + d.gapText + won(d.gapText),
      '한 줄 판정: ' + d.verdict,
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
    printBtn.addEventListener('click', function () { window.print(); });
  }
  renderSteps();

  // ---- 초기 상태: URL 쿼리 (?amt=&app=) 우선, 없으면 기본값 ----
  (function initState() {
    if (!CALC) return;
    var qs = '';
    try { qs = new URLSearchParams(location.search); } catch (e) { qs = null; }
    var qAmt = qs ? toDigits(qs.get('amt') || '') : '';
    var qApp = qs ? (qs.get('app') || '') : '';
    var amt = qAmt ? parseInt(qAmt, 10) : null;
    var slug = (qApp && CALC.apps[qApp]) ? qApp : null;
    if (amt !== null || slug) {
      var startAmt = amt !== null ? amt : 300000;
      var startSlug = slug || (CALC.defaultApp || 'sontax-app');
      if (window.HGD.applyCondition) window.HGD.applyCondition(String(startAmt), startSlug);
      applyReceiptChange(startAmt, startSlug, false);
      if (rcAmountInput) rcAmountInput.value = formatKRW(startAmt);
    } else {
      var mainCond = window.HGD.getCondition ? window.HGD.getCondition() : { slug: CALC.defaultApp, amount: 300000 };
      currentSlug = mainCond.slug; currentAmount = mainCond.amount;
      renderReceipt(rcState.amount, rcState.slug);
      updateStepAppLink(mainCond.slug);
      updateShareButtonTitle();
    }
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
