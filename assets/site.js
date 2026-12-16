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
  var panel = backdrop.querySelector('.modal');
  var bar = document.getElementById('cert-modal-bar');
  var titleEl = document.getElementById('cert-modal-title');
  var codeEl = document.getElementById('cert-modal-code');
  var lastFocus = null;
  var pos = null;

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
    titleEl.textContent = c.name;
    codeEl.textContent = code + ' · ' + c.level;
    if (c.en) body.appendChild(el('p', 'modal-en-name', c.en.name));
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
      var st = section('考点权重与知识范围');
      var list = el('div', 'modal-topics');
      c.topics.forEach(function (t) {
        var row = el('div', 'modal-topic');
        var head = el('button', 'mt-row');
        head.type = 'button';
        head.setAttribute('aria-expanded', 'false');
        head.title = '展开 / 收起该考点的详细范围';
        head.appendChild(el('span', 'mt-caret', '▸'));
        head.appendChild(el('span', 'mt-name', t.name));
        var bar = el('span', 'mt-bar');
        var fill = el('i');
        fill.style.width = t.weight + '%';
        bar.appendChild(fill);
        head.appendChild(bar);
        head.appendChild(el('span', 'mt-weight', t.weight + '%'));
        row.appendChild(head);

        var detail = el('div', 'mt-detail');
        detail.hidden = true;
        if (t.desc) detail.appendChild(el('p', 'mt-desc', t.desc));
        if (t.points && t.points.length) {
          var ul = el('ul', 'mt-points');
          t.points.forEach(function (p) { ul.appendChild(el('li', null, p)); });
          detail.appendChild(ul);
        }
        if (t.training && t.training.length) {
          var tr = el('div', 'mt-links');
          tr.appendChild(el('span', 'mt-links-label', '推荐培训'));
          t.training.forEach(function (l) {
            var a = el('a', null, l.t);
            a.href = l.u; a.target = '_blank'; a.rel = 'noopener';
            tr.appendChild(a);
          });
          detail.appendChild(tr);
        }
        if (t.reading && t.reading.length) {
          var rd = el('details', 'mt-read');
          var sum = el('summary', null, '延伸阅读（' + t.reading.length + ' 篇，英文）');
          rd.appendChild(sum);
          var rl = el('div', 'mt-links');
          t.reading.forEach(function (l) {
            var a = el('a', null, l.t);
            a.href = l.u; a.target = '_blank'; a.rel = 'noopener';
            rl.appendChild(a);
          });
          rd.appendChild(rl);
          detail.appendChild(rd);
        }
        if (!t.desc && !(t.points && t.points.length) &&
            !(t.training && t.training.length) && !(t.reading && t.reading.length)) {
          detail.appendChild(el('p', 'mt-desc', '官网未提供该考点的进一步说明。'));
        }
        row.appendChild(detail);
        head.addEventListener('click', function () {
          var openNow = detail.hidden;
          detail.hidden = !openNow;
          head.setAttribute('aria-expanded', openNow ? 'true' : 'false');
          row.classList.toggle('open', openNow);
        });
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
      '信息整理摘译自 NVIDIA 官方英文认证页（官网页面更新于 ' + c.updated +
      '，本站整理于 ' + data.source_date + '）；报名、价格与考试政策以官网为准。'));
    body.appendChild(foot);
    return true;
  }

  function clampPos(x, y) {
    var w = panel.offsetWidth, h = panel.offsetHeight;
    var maxX = Math.max(8, window.innerWidth - w - 8);
    var maxY = Math.max(8, window.innerHeight - h - 8);
    return { x: Math.min(Math.max(8, x), maxX), y: Math.min(Math.max(8, y), maxY) };
  }

  function place() {
    var p;
    if (pos) p = clampPos(pos.x, pos.y);
    else p = clampPos((window.innerWidth - panel.offsetWidth) / 2,
                      (window.innerHeight - panel.offsetHeight) / 2);
    panel.style.left = p.x + 'px';
    panel.style.top = p.y + 'px';
  }

  function open(code) {
    if (!render(code)) return;
    lastFocus = document.activeElement;
    backdrop.hidden = false;
    place();
    body.scrollTop = 0;
    closeBtn.focus();
  }

  function close() {
    backdrop.hidden = true;
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  var drag = null;
  bar.addEventListener('pointerdown', function (e) {
    if (e.target.closest('.modal-close')) return;
    drag = { dx: e.clientX - panel.offsetLeft, dy: e.clientY - panel.offsetTop };
    bar.setPointerCapture(e.pointerId);
    panel.classList.add('dragging');
    e.preventDefault();
  });
  bar.addEventListener('pointermove', function (e) {
    if (!drag) return;
    var p = clampPos(e.clientX - drag.dx, e.clientY - drag.dy);
    panel.style.left = p.x + 'px';
    panel.style.top = p.y + 'px';
  });
  function endDrag(e) {
    if (!drag) return;
    drag = null;
    panel.classList.remove('dragging');
    pos = { x: panel.offsetLeft, y: panel.offsetTop };
    if (bar.hasPointerCapture && bar.hasPointerCapture(e.pointerId)) {
      bar.releasePointerCapture(e.pointerId);
    }
  }
  bar.addEventListener('pointerup', endDrag);
  bar.addEventListener('pointercancel', endDrag);
  window.addEventListener('resize', function () {
    if (!backdrop.hidden) place();
  });

  document.addEventListener('click', function (e) {
    var btn = e.target.closest ? e.target.closest('[data-cert]') : null;
    if (btn) open(btn.getAttribute('data-cert'));
  });
  closeBtn.addEventListener('click', close);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && !backdrop.hidden) close();
  });
})();
