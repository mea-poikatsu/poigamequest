// S02 ポイ活ゲーム攻略Wiki 共通スクリプト
// ・ゲーム一覧は scripts/build_site.py で静的HTML化するため、実行時データ取得は行わない。
// ・ゲーム名検索は、このページの静的HTMLに存在するゲームカードを絞り込む方式（外部通信なし）。
//   絞り込みはゲーム名のみ。ジャンル・難易度・OS等の追加フィルタは仕様外のため実装しない。
// ・referral_click 計測：案件CTA（data-ref-service / data-ref-placement 属性付きリンク）の
//   クリックを GA4 イベントとして送信する。site_id は 's02' で統一する。
//   媒体別UTM（utm_source / utm_medium / utm_campaign / utm_content / utm_term）が
//   URLに付いている場合は、同じイベントへそのまま含めて媒体別の帰属を測れるようにする。
(function () {
  'use strict';

  function normalize(s) {
    return (s || '').toLowerCase().replace(/\s+/g, '');
  }

  // 実際のページ種別判定（referral_click / cta_click 共通）
  function pageType() {
    var path = location.pathname || '';
    if (/(^|\/)contact(\.html)?\/?$/.test(path)) return 'contact';
    if (path.indexOf('/games/') !== -1) return 'game';
    if (/(^|\/)svc-[^/]+\.html$/.test(path)) return 'service';
    if (path === '/' || path === '/poigamequest/' || path === '/index.html' || path === '/poigamequest/index.html') return 'hub';
    return 'page';
  }

  function applyFilter(form) {
    var input = form.querySelector('input[name="q"], input[type="search"]');
    var scope = form.closest('main') || document;
    var cards = scope.querySelectorAll('.game-card');
    if (!input || !cards.length) return;
    var q = normalize(input.value);
    var shown = 0;
    cards.forEach(function (card) {
      var name = normalize(card.getAttribute('data-name') || card.textContent);
      var hit = !q || name.indexOf(q) !== -1;
      card.hidden = !hit;
      if (hit) shown++;
    });
    var count = scope.querySelector('[data-search-count]');
    if (count) count.textContent = q ? '該当 ' + shown + '件 / 全' + cards.length + '件' : '全' + cards.length + '件';
    var empty = scope.querySelector('[data-search-empty]');
    if (empty) empty.hidden = shown !== 0;
  }

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('form[data-game-search]').forEach(function (form) {
      var input = form.querySelector('input');
      form.addEventListener('submit', function (ev) {
        if (typeof window.gtag === 'function') window.gtag('event', 'search', { site_id: 's02', page_type: 'game' });
        // 同一ページ内にカードがある場合はページ遷移せず絞り込む
        if (document.querySelector('.game-card')) {
          ev.preventDefault();
          applyFilter(form);
        }
      });
      if (input) {
        input.addEventListener('input', function () { applyFilter(form); });
      }
      // ゲーム一覧へ ?q= 付きで遷移してきた場合は初期状態で絞り込む
      var q = new URLSearchParams(location.search).get('q');
      if (q && input) {
        input.value = q;
        applyFilter(form);
      }
    });
  });

  // referral_click 計測（GA4）
  document.addEventListener('click', function (ev) {
    var t = ev.target;
    var a = t && t.closest ? t.closest('a[data-ref-service]') : null;
    if (!a) return;
    if (typeof window.gtag === 'function') {
      var params = new URLSearchParams(location.search);
      var eventParams = {
        service: a.getAttribute('data-ref-service') || '',
        placement: a.getAttribute('data-ref-placement') || '',
        site_id: 's02',
        page_type: pageType()
      };
      ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'].forEach(function (key) {
        var value = params.get(key);
        if (value) eventParams[key] = value;
      });
      window.gtag('event', 'referral_click', eventParams);
    }
  });

  // cta_click: 紹介リンク（data-ref-service / sponsored）以外の主要CTAのみ
  document.addEventListener('click', function (ev) {
    var t = ev.target;
    var a = t && t.closest ? t.closest('a.cta-btn, a.mh-cta, a.mh-dcta, a.register-btn, a.btn-primary') : null;
    if (!a) return;
    if (a.hasAttribute('data-ref-service')) return;
    var rel = (a.getAttribute('rel') || '').split(/\s+/);
    if (rel.indexOf('sponsored') !== -1) return;
    if (typeof window.gtag === 'function') {
      window.gtag('event', 'cta_click', { site_id: 's02', placement: a.getAttribute('data-position') || a.className || '', page_type: pageType() });
    }
  });

  // generate_lead: お問い合わせ送信完了ページ（?sent=1）到達時のみ。個人情報は送らない。
  // gtag未準備時は準備できるまで待ってから送信し、送信できた場合だけ重複防止を確定する。
  // 重複防止は「この到達1回」単位（送信後にsentパラメータをURLから除去し再読み込みでの二重発火を防ぐ）。
  // セッション単位の恒久フラグは使わないため、後日の正当な再送信は改めて計測される。
  var leadSent = false;
  function sendGenerateLead(attempt) {
    if (leadSent) return;
    if (typeof window.gtag === 'function') {
      window.gtag('event', 'generate_lead', { site_id: 's02', form_type: 'contact', page_type: 'contact' });
      leadSent = true;
      try {
        var url = new URL(location.href);
        url.searchParams.delete('sent');
        history.replaceState(null, '', url.pathname + url.search + url.hash);
      } catch (e) {}
      return;
    }
    if (attempt < 40) {
      setTimeout(function () { sendGenerateLead(attempt + 1); }, 250);
    }
    // 10秒待ってもgtag未準備なら送信済みにしない（sentパラメータを残し再読み込みで再試行可能にする）
  }
  function checkGenerateLead() {
    try {
      var params = new URLSearchParams(location.search);
      if (params.get('sent') === '1' && pageType() === 'contact') sendGenerateLead(0);
    } catch (e) {}
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', checkGenerateLead);
  } else {
    checkGenerateLead();
  }
})();
