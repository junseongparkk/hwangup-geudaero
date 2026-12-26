/* 환급 그대로 — 계산기와 순위 필터. 외부 라이브러리 없음. */
(function () {
  'use strict';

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

  // 테스트·디버그용 (브라우저 콘솔에서 확인)
  window.HGD = { toDigits: toDigits, parseAmount: parseAmount, formatKRW: formatKRW, parseRate: parseRate, calcFee: calcFee };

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

    var rangeMax = amountRange ? (parseInt(amountRange.max, 10) || 2000000) : 2000000;

    var appMeta = function (slug) {
      return data.apps[slug] || { name: '', kind: 'private', fee_status: 'needs_verification', rank: null };
    };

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

    var update = function () {
      var digits = toDigits(amountInput.value);
      var hasAmount = digits !== '';
      var amount = hasAmount ? parseInt(digits, 10) : 0;
      wholeEl.textContent = hasAmount ? formatKRW(amount) : '0';
      syncRange(amount);

      var meta = appMeta(appSelect.value);
      appNameEl.textContent = meta.name;
      appTagEl.textContent = (meta.kind === 'public' ? '공공' : '민간') + (meta.rank ? ' · AI ' + meta.rank + '위' : '');
      appTagEl.className = 'tag tag-' + meta.kind;
      syncPills(appSelect.value);

      if (meta.fee_status === 'public_free') {
        hypoBox.hidden = true;
        feeLineEl.className = 'r-fee is-free';
        feeLineEl.textContent = hasAmount ? '수수료 0원 — 그대로 ' + formatKRW(amount) + '원' : '수수료 0원 — 그대로 받습니다';
        netEl.textContent = (meta.operator ? meta.operator + ' ' : '') + '공개 서비스입니다. 그대로 받는 금액과 차이가 없습니다.';
        return;
      }

      hypoBox.hidden = false;
      var rate = parseRate(hypoInput.value);
      if (rate === null) {
        feeLineEl.className = 'r-fee is-pending';
        feeLineEl.textContent = '수수료율 확인 중 · 계산 보류';
        netEl.textContent = '공식 약관·요금 페이지에서 요율을 확인하기 전에는 금액을 계산하지 않습니다.';
      } else {
        var fee = calcFee(amount, rate);
        feeLineEl.className = 'r-fee is-hypo';
        feeLineEl.textContent = '수수료 ' + formatKRW(fee) + '원 (요율 ' + rate + '%, 직접 입력)';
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
    });
    Array.prototype.forEach.call(appPills, function (btn) {
      btn.addEventListener('click', function () {
        var slug = btn.getAttribute('data-app');
        if (appSelect.value !== slug) {
          appSelect.value = slug;
          hypoInput.value = '';
        }
        update();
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
})();
