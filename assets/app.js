/* 원룸 리빙 노트 — 카테고리 필터, 목차 하이라이트, 읽기 진행 막대 */
(function () {
  'use strict';

  /* ---------- 카테고리 필터 (홈) ---------- */
  var grid = document.getElementById('post-grid');
  var filterBar = document.querySelector('.filter-bar');

  if (grid && filterBar) {
    var buttons = Array.prototype.slice.call(filterBar.querySelectorAll('.filter-btn'));
    var cards = Array.prototype.slice.call(grid.querySelectorAll('.post-card'));
    var countEl = document.getElementById('post-count');
    var emptyEl = document.getElementById('empty-state');

    var labelOf = function (btn) {
      if (!btn) return '';
      var first = btn.childNodes[0];
      return first ? first.textContent.trim() : btn.textContent.trim();
    };

    var applyFilter = function (slug, options) {
      options = options || {};
      var visible = 0;
      cards.forEach(function (card) {
        var show = slug === 'all' || card.getAttribute('data-category') === slug;
        card.hidden = !show;
        if (show) visible += 1;
      });

      var activeBtn = null;
      buttons.forEach(function (btn) {
        var on = btn.getAttribute('data-filter') === slug;
        btn.classList.toggle('is-active', on);
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        if (on) activeBtn = btn;
      });

      if (countEl) {
        var label = slug === 'all' ? '전체' : labelOf(activeBtn);
        countEl.textContent = label + ' ' + visible + '편';
      }
      if (emptyEl) emptyEl.hidden = visible !== 0;

      if (options.updateHash && window.history && history.replaceState) {
        var url = slug === 'all' ? window.location.pathname + window.location.search : '#cat-' + slug;
        try {
          history.replaceState(null, '', url);
        } catch (err) {
          /* file:// 등에서 실패해도 필터는 유지 */
        }
      }
    };

    buttons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        applyFilter(btn.getAttribute('data-filter'), { updateHash: true });
      });
    });

    if (emptyEl) {
      emptyEl.addEventListener('click', function (event) {
        var target = event.target.closest('[data-filter-reset]');
        if (target) applyFilter('all', { updateHash: true });
      });
    }

    var validCategories = buttons.map(function (btn) {
      return btn.getAttribute('data-filter');
    });

    var applyFromHash = function (shouldScroll) {
      var match = /^#cat-([a-z0-9-]+)$/.exec(window.location.hash || '');
      if (match && validCategories.indexOf(match[1]) !== -1) {
        applyFilter(match[1]);
        if (shouldScroll) {
          var anchor = document.getElementById('cat-' + match[1]);
          if (anchor && anchor.scrollIntoView) {
            anchor.scrollIntoView({ behavior: 'smooth', block: 'center' });
          }
        }
      }
    };

    applyFromHash(true);
    window.addEventListener('hashchange', function () {
      applyFromHash(true);
    });

    /* 카테고리 안내 카드에서 필터로 바로 이동 */
    document.addEventListener('click', function (event) {
      var jump = event.target.closest('[data-cat-jump]');
      if (!jump) return;
      var slug = jump.getAttribute('data-cat-jump');
      if (validCategories.indexOf(slug) === -1) return;
      event.preventDefault();
      applyFilter(slug, { updateHash: true });
      var postsSection = document.getElementById('posts');
      if (postsSection && postsSection.scrollIntoView) {
        postsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
      var btn = document.getElementById('cat-' + slug);
      if (btn) btn.focus({ preventScroll: true });
    });
  }

  /* ---------- 목차 하이라이트 + 읽기 진행 막대 (글) ---------- */
  var tocLinks = Array.prototype.slice.call(document.querySelectorAll('.toc a[href^="#"]'));
  var headings = tocLinks
    .map(function (link) {
      var id = link.getAttribute('href').slice(1);
      var el = document.getElementById(id);
      return el ? { link: link, el: el } : null;
    })
    .filter(Boolean);

  var progressBar = document.querySelector('.read-progress');
  var ticking = false;

  var updateOnScroll = function () {
    ticking = false;

    if (progressBar) {
      var doc = document.documentElement;
      var max = doc.scrollHeight - window.innerHeight;
      var ratio = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
      progressBar.style.width = (ratio * 100).toFixed(2) + '%';
    }

    if (headings.length) {
      var line = window.scrollY + 190;
      var current = null;
      headings.forEach(function (item) {
        if (item.el.getBoundingClientRect().top + window.scrollY <= line) current = item;
      });
      tocLinks.forEach(function (link) {
        link.classList.remove('is-active');
      });
      if (current) current.link.classList.add('is-active');
    }
  };

  var onScroll = function () {
    if (ticking) return;
    ticking = true;
    window.requestAnimationFrame(updateOnScroll);
  };

  if (progressBar || headings.length) {
    updateOnScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
  }
})();
