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

(function () {
  var backdrop = document.getElementById('cert-modal');
  var dataEl = document.getElementById('cert-data');
  if (!backdrop || !dataEl) return;
  var data;
  try { data = JSON.parse(dataEl.textContent); } catch (e) { return; }
  var body = document.getElementById('cert-modal-body');
  var closeBtn = backdrop.querySelector('.modal-close');
  var lastFocus = null;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  function section(title) {
    var s = el('section', 'modal-sec');
    s.appendChild(el('h4', null, title));
    return s;
  }

  function render(code) {
    var c = data.certs[code];
    if (!c) return false;
    body.textContent = '';
    var head = el('div', 'modal-head');
    var h = el('h3', null, c.name);
    h.id = 'cert-modal-title';
    head.appendChild(h);
    head.appendChild(el('span', 'modal-code', code + ' · ' + c.level));
    body.appendChild(head);
    body.appendChild(el('p', 'modal-desc', c.desc));

    var grid = el('div', 'modal-grid');
    var rows = [
      ['考试时长', c.exam.duration],
      ['考试价格', c.exam.price],
      ['题量', c.exam.questions],
      ['考试语言', c.exam.language],
      ['考试形式', c.exam.platform || data.common.platform]
    ];
    if (c.exam.lab) rows.push(['动手实验', c.exam.lab]);
    if (c.exam.scoring) rows.push(['评分方式', c.exam.scoring]);
    rows.forEach(function (r) {
      var cell = el('div', 'modal-cell');
      cell.appendChild(el('span', null, r[0]));
      cell.appendChild(el('b', null, r[1]));
      grid.appendChild(cell);
    });
    body.appendChild(grid);

    if (c.prereq) {
      var sp = section('建议基础');
      sp.appendChild(el('p', null, c.prereq));
      body.appendChild(sp);
    }
    if (c.audience || (c.roles && c.roles.length)) {
      var sa = section('适合人群');
      if (c.audience) sa.appendChild(el('p', null, c.audience));
      if (c.roles && c.roles.length) {
        var chips = el('div', 'modal-roles');
        c.roles.forEach(function (r) { chips.appendChild(el('span', null, r)); });
        sa.appendChild(chips);
      }
      body.appendChild(sa);
    }
    if (c.topics && c.topics.length) {
      var st = section('考点权重');
      var list = el('div', 'modal-topics');
      c.topics.forEach(function (t) {
        var row = el('div', 'modal-topic');
        row.appendChild(el('span', 'mt-name', t.name));
        var bar = el('span', 'mt-bar');
        var fill = el('i');
        fill.style.width = t.weight + '%';
        bar.appendChild(fill);
        row.appendChild(bar);
        row.appendChild(el('span', 'mt-weight', t.weight + '%'));
        list.appendChild(row);
      });
      st.appendChild(list);
      if (c.topics_note) st.appendChild(el('p', 'modal-note', c.topics_note));
      body.appendChild(st);
    }
    var sv = section('有效期与凭证');
    sv.appendChild(el('p', null, data.common.validity));
    sv.appendChild(el('p', null, data.common.credential));
    body.appendChild(sv);

    var foot = el('div', 'modal-foot');
    var a = el('a', null, '官方认证页 ↗');
    a.href = c.url;
    a.target = '_blank';
    a.rel = 'noopener';
    foot.appendChild(a);
    foot.appendChild(el('p', 'modal-note',
      '信息整理摘译自 NVIDIA 官方英文认证页（页面更新于 ' + c.updated +
      '，本站整理于 ' + data.source_date + '）；报名、价格与考试政策以官网为准。'));
    body.appendChild(foot);
    return true;
  }

  function open(code) {
    if (!render(code)) return;
    lastFocus = document.activeElement;
    backdrop.hidden = false;
    document.body.style.overflow = 'hidden';
    body.scrollTop = 0;
    closeBtn.focus();
  }

  function close() {
    backdrop.hidden = true;
    document.body.style.overflow = '';
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  document.addEventListener('click', function (e) {
    var btn = e.target.closest ? e.target.closest('[data-cert]') : null;
    if (btn) open(btn.getAttribute('data-cert'));
  });
  closeBtn.addEventListener('click', close);
  backdrop.addEventListener('click', function (e) {
    if (e.target === backdrop) close();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && !backdrop.hidden) close();
  });
})();
