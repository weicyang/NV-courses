(function () {
  var root = document.documentElement;

  function syncThemeBtn() {
    var dark = root.classList.contains('dark');
    document.querySelectorAll('[data-theme-toggle]').forEach(function (b) {
      b.textContent = dark ? '☀ 浅色' : '☾ 深色';
      b.setAttribute('aria-label', dark ? '切换到浅色模式' : '切换到深色模式');
    });
  }
  document.querySelectorAll('[data-theme-toggle]').forEach(function (b) {
    b.addEventListener('click', function () {
      root.classList.toggle('dark');
      try { localStorage.setItem('lec-theme', root.classList.contains('dark') ? 'dark' : 'light'); } catch (e) {}
      syncThemeBtn();
    });
  });
  syncThemeBtn();

  var q = document.getElementById('q');
  if (q) {
    var chips = Array.prototype.slice.call(document.querySelectorAll('.chip[data-cat]'));
    var cards = Array.prototype.slice.call(document.querySelectorAll('.course-card'));
    var blocks = Array.prototype.slice.call(document.querySelectorAll('.cat-block'));
    var countEl = document.getElementById('count');
    var emptyEl = document.getElementById('empty');
    var total = cards.length;
    var cat = 'all';

    function apply() {
      var terms = q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      var shown = 0;
      cards.forEach(function (card) {
        var hay = card.getAttribute('data-search') || '';
        var okCat = cat === 'all' || card.getAttribute('data-cat') === cat;
        var okText = terms.every(function (t) { return hay.indexOf(t) !== -1; });
        var show = okCat && okText;
        card.hidden = !show;
        if (show) shown++;
      });
      blocks.forEach(function (block) {
        var any = block.querySelector('.course-card:not([hidden])');
        block.hidden = !any;
        block.querySelectorAll('.subgroup').forEach(function (g) {
          g.hidden = !g.querySelector('.course-card:not([hidden])');
        });
      });
      if (countEl) countEl.textContent = '显示 ' + shown + ' / ' + total + ' 门';
      if (emptyEl) emptyEl.hidden = shown !== 0;
    }

    chips.forEach(function (chip) {
      chip.addEventListener('click', function () {
        chips.forEach(function (c) { c.classList.remove('on'); });
        chip.classList.add('on');
        cat = chip.getAttribute('data-cat');
        apply();
      });
    });
    q.addEventListener('input', apply);
    q.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { q.value = ''; apply(); q.blur(); }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === '/' && document.activeElement !== q) {
        e.preventDefault();
        q.focus();
      }
    });
    apply();
  }

  var xtabs = Array.prototype.slice.call(document.querySelectorAll('.xtab[data-xtype]'));
  if (xtabs.length) {
    var xgroups = Array.prototype.slice.call(document.querySelectorAll('.xgroup[data-xtype]'));
    xtabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        xtabs.forEach(function (t) { t.classList.remove('on'); t.setAttribute('aria-pressed', 'false'); });
        tab.classList.add('on');
        tab.setAttribute('aria-pressed', 'true');
        var type = tab.getAttribute('data-xtype');
        xgroups.forEach(function (g) {
          g.hidden = type !== 'all' && g.getAttribute('data-xtype') !== type;
        });
      });
      tab.setAttribute('aria-pressed', tab.classList.contains('on') ? 'true' : 'false');
    });
  }

  var pageNav = document.querySelector('.page-nav');
  if (pageNav) {
    var navLinks = Array.prototype.slice.call(pageNav.querySelectorAll('a[href^="#"]'));
    var navSecs = navLinks.map(function (a) {
      return document.getElementById(a.getAttribute('href').slice(1));
    });
    var navLock = 0;
    function navSet(idx) {
      navLinks.forEach(function (a, i) { a.classList.toggle('active', i === idx); });
    }
    function navSpy() {
      if (Date.now() < navLock) return;
      var y = window.scrollY + 160, idx = 0;
      for (var i = 0; i < navSecs.length; i++) {
        var s = navSecs[i];
        if (s && s.getBoundingClientRect().top + window.scrollY <= y) idx = i;
      }
      var doc = document.documentElement;
      if (window.innerHeight + window.scrollY >= doc.scrollHeight - 4) idx = navLinks.length - 1;
      navSet(idx);
    }
    navLinks.forEach(function (a, i) {
      a.addEventListener('click', function () {
        navSet(i);
        navLock = Date.now() + 700;
      });
    });
    window.addEventListener('scroll', navSpy, { passive: true });
    window.addEventListener('resize', navSpy);
    navSpy();
  }

  var tocLinks = Array.prototype.slice.call(document.querySelectorAll('.toc a[href^="#"]'));
  if (tocLinks.length && 'IntersectionObserver' in window) {
    var map = {};
    tocLinks.forEach(function (a) { map[a.getAttribute('href').slice(1)] = a; });
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          tocLinks.forEach(function (a) { a.classList.remove('active'); });
          var a = map[en.target.id];
          if (a) a.classList.add('active');
        }
      });
    }, { rootMargin: '-20% 0px -68% 0px' });
    Object.keys(map).forEach(function (id) {
      var el = document.getElementById(id);
      if (el) obs.observe(el);
    });
  }
})();
