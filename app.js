/* 환급 그대로 — 계산기·순위 필터·스크롤 모션. 외부 라이브러리 없음.
   html.js 가 붙어 있을 때만 등장·카운트업 모션이 켜지고, JS 가 없으면 HTML 그대로 전부 읽힌다. */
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

  function easeOutCubic(t) { return 1 - Math.pow(1 - t, 3); }

  // 테스트·디버그용 (브라우저 콘솔에서 확인)
  window.HGD = { toDigits: toDigits, parseAmount: parseAmount, formatKRW: formatKRW, parseRate: parseRate, calcFee: calcFee };

  // ------------------------------------------------------------------ 계산기 (부드럽게 굴러가는 숫자)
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

    // 공공 무료('수수료 0원 — 그대로 N원') 또는 직접 입력 요율('수수료 N원 (요율 R%, 직접 입력)')의 숫자를 부드럽게 굴린다.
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
      appTagEl.textContent = (meta.kind === 'public' ? '공공' : '민간') + (meta.rank ? ' · AI ' + meta.rank + '위' : '');
      appTagEl.className = 'tag tag-' + meta.kind;
      syncPills(appSelect.value);

      if (meta.fee_status === 'public_free') {
        hypoBox.hidden = true;
        if (hasAmount) {
          renderFeeNumber('is-free', '수수료 0원 — 그대로 ', amount, '원');
        } else {
          stopFeeNumber();
          feeLineEl.className = 'r-fee is-free';
          feeLineEl.textContent = '수수료 0원 — 그대로 받습니다';
        }
        netEl.textContent = (meta.operator ? meta.operator + ' ' : '') + '공개 서비스입니다. 그대로 받는 금액과 차이가 없습니다.';
        return;
      }

      hypoBox.hidden = false;
      var rate = parseRate(hypoInput.value);
      if (rate === null) {
        stopFeeNumber();
        feeLineEl.className = 'r-fee is-pending';
        feeLineEl.textContent = '수수료율 확인 중 · 계산 보류';
        netEl.textContent = '공식 약관·요금 페이지에서 요율을 확인하기 전에는 금액을 계산하지 않습니다.';
      } else {
        var fee = calcFee(amount, rate);
        renderFeeNumber('is-hypo', '수수료 ', fee, '원 (요율 ' + rate + '%, 직접 입력)');
        netEl.textContent = '받는 금액 ' + formatKRW(amount - fee) + '원 · 그대로 받을 때와의 차이 ' + formatKRW(fee) + '원';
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
    update();
  }

  // ------------------------------------------------------------------ 순위 필터
  var filterButtons = document.querySelectorAll('.filter .chip');
  if (filterButtons.length) {
    var ledger = document.getElementById('rank-ledger') || document.querySelector('.ledger');
    Array.prototype.forEach.call(filterButtons, function (btn) {
      btn.addEventListener('click', function () {
        var f = btn.getAttribute('data-filter');
        Array.prototype.forEach.call(filterButtons, function (b) {
          var on = b === btn;
          b.classList.toggle('is-on', on);
          b.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
        if (!ledger) return;
        Array.prototype.forEach.call(ledger.querySelectorAll('.ledger-row'), function (row) {
          row.hidden = !(f === 'all' || row.getAttribute('data-kind') === f);
        });
      });
    });
  }

  // ------------------------------------------------------------------ 스크롤 코레오그래피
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
