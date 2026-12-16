"""Generate the static site (index.html + courses/<slug>.html) from data/courses.json."""
import json, os, re, html, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data', 'courses.json')
EXTRA = os.path.join(ROOT, 'data', 'extra_courses.json')
EXTRA_DETAILS = os.path.join(ROOT, 'data', 'extra_details.json')
EXTRA_META = os.path.join(ROOT, 'tools', 'extra_meta.json')
LEARNING_PATHS = os.path.join(ROOT, 'data', 'learning_paths.json')
CERT_DETAILS = os.path.join(ROOT, 'data', 'cert_details.json')
ASSETS = 'assets'

SOURCE_LABEL = {
    'zh': ('官方中文', 'zh'),
    'zh_translation': ('英文摘译', 'paid'),
    'placeholder': ('页面待完善', 'hidden'),
    'retired': ('已下架', 'retired'),
}
STATUS_CLASS = {'ok': '', 'leaving': 'leaving', 'hidden': 'hidden', 'retired': 'retired'}

EARLY_THEME = """<script id="lec-theme-early">(function(){try{var s=localStorage.getItem("lec-theme");if(s==="dark"||(!s&&matchMedia("(prefers-color-scheme: dark)").matches))document.documentElement.classList.add("dark")}catch(e){}})();</script>"""
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect width='32' height='32' rx='9' fill='%2376b900'/%3E%3Cpath d='M7 22V10h3.2l6 8.1V10H19v12h-3.2l-6-8.1V22z' fill='%2312110f'/%3E%3C/svg%3E")


def esc(s):
    return html.escape(s or '', quote=True)


def load():
    with open(DATA, encoding='utf-8') as f:
        return json.load(f)


def load_extra():
    with open(EXTRA, encoding='utf-8') as f:
        return json.load(f)


def load_extra_details():
    with open(EXTRA_DETAILS, encoding='utf-8') as f:
        return json.load(f)


def load_extra_meta():
    with open(EXTRA_META, encoding='utf-8') as f:
        return json.load(f)


def load_learning_paths():
    with open(LEARNING_PATHS, encoding='utf-8') as f:
        return json.load(f)


def load_cert_details():
    with open(CERT_DETAILS, encoding='utf-8') as f:
        return json.load(f)


def cert_modal_html():
    payload = json.dumps(load_cert_details(), ensure_ascii=False,
                         separators=(',', ':')).replace('</', '<\\/')
    return (
        '<div class="modal-backdrop" id="cert-modal" hidden>'
        '<div class="modal" role="dialog" aria-labelledby="cert-modal-title">'
        '<div class="modal-bar" id="cert-modal-bar" title="拖拽移动面板">'
        '<span class="modal-grip" aria-hidden="true">⠿</span>'
        '<h3 id="cert-modal-title"></h3>'
        '<span class="modal-code" id="cert-modal-code"></span>'
        '<button class="modal-close" type="button" aria-label="关闭认证详情" title="关闭 (Esc)">×</button>'
        '</div>'
        '<div class="modal-body" id="cert-modal-body"></div>'
        '</div></div>'
        '<script type="application/json" id="cert-data">%s</script>' % payload
    )


def extra_meta_map(meta):
    out = {}
    for items in meta['types'].values():
        for it in items:
            out[it['code']] = it
    return out


def build_order(data):
    cats = {c['id']: c for c in data['categories']}
    order, by_code = [], {}
    for cat, sub, codes in data['layout']:
        for code in codes:
            by_code[code] = (cat, sub, len(order))
            order.append(code)
    return cats, order, by_code


def course_url(c):
    return 'courses/%s.html' % c['slug']


def fmt_cert(v):
    return '是' if v else '否'


def price_badge(c):
    ps = c['prices']
    if not ps or ps == ['—']:
        return '<span class="badge">价格 —</span>'
    if all(p == '免费' for p in ps):
        return '<span class="badge free">免费</span>'
    if any(p.startswith('US$') for p in ps):
        return '<span class="badge paid">%s</span>' % esc(' / '.join(ps))
    return '<span class="badge paid">%s</span>' % esc(' / '.join(ps))


def lang_badge(c):
    if '简中' in c['languages']:
        return '<span class="badge zh">中文</span>'
    return '<span class="badge">EN</span>'


def status_badge(c):
    if c['status'] == 'ok':
        return ''
    cls = STATUS_CLASS.get(c['status'], '')
    return '<span class="card-status %s">%s</span>' % (cls, esc(c['status_label']))


def meta_badges(c):
    out = ['<span class="badge level">%s</span>' % esc(c['level'])]
    if c['hours'] and c['hours'] != '—':
        out.append('<span class="badge">%s</span>' % esc(c['hours']))
    out.append(price_badge(c))
    out.append(lang_badge(c))
    return ''.join(out)


def card_html(c, cats):
    cat = cats[c['category']]
    sub = cat.get('subs') or []
    sub_name = next((s['name'] for s in sub if s['id'] == c['subcategory']), '')
    alias = [(v.get('title_zh') or '', v['code'], v.get('delivery') or '')
             for v in c['versions'][1:]
             if (v.get('title_zh') or '') and v['title_zh'] != c['title_zh']]
    hay = ' '.join([c['code'], ' '.join(c['codes']), c['title_zh'] or '', c['title_en'] or '',
                    ' '.join((v.get('title_zh') or '') for v in c['versions']),
                    ' '.join((v.get('title_en') or '') for v in c['versions']),
                    c['summary'] or '', ' '.join(c['topics']), cat['name'], sub_name]).lower()
    alias_html = ''.join(
        '<div class="card-alias">含%s版：%s（%s）</div>' % (esc(delivery), esc(title), esc(code))
        for title, code, delivery in alias)
    return (
        '<a class="course-card" href="%s" data-cat="%s" data-search="%s">'
        '<div class="card-top"><span class="card-code">%s</span>%s</div>'
        '<div class="card-title">%s</div>'
        '<div class="card-en">%s</div>'
        '%s'
        '<p class="card-summary">%s</p>'
        '<div class="card-meta">%s</div>'
        '</a>'
    ) % (course_url(c), esc(c['category']), esc(hay), esc(c['code']), status_badge(c),
         esc(c['title_zh'] or c['title_en'] or c['code']), esc(c['title_en'] or ''),
         alias_html, esc(c['summary'] or ''), meta_badges(c))


def topbar(root='', exam=False):
    prefix = '' if root == '' else root
    exam_link = '<a href="%sexam.html">在线做题</a>' % prefix if exam else ''
    return (
        '<header class="top">'
        '<a class="brand" href="%sindex.html"><b></b>NVIDIA DLI <span>课程地图</span></a>'
        '<nav><a href="%sindex.html#catalog">全部课程</a><a href="%sindex.html#dli-paths">DLI 路径</a>'
        '<a href="%sindex.html#directions">课程分类</a><a href="%sindex.html#paths">选课路线</a>'
        '<a href="%sindex.html#extra">目录外课程</a><a href="%sindex.html#notes">数据说明</a>%s</nav>'
        '<div class="top-actions"><span class="search-chip">/ 搜索</span>'
        '<button class="icon-btn" data-theme-toggle type="button">☾ 深色</button></div>'
        '</header>'
    ) % (prefix, prefix, prefix, prefix, prefix, prefix, prefix, exam_link)


def footer():
    return (
        '<footer class="foot">'
        '<p>本站为非官方的课程导览，课程名称、简介与大纲整理自 NVIDIA 深度学习培训中心（DLI）官方课程页，版权归 NVIDIA 所有。</p>'
        '<p>内容整理日期 2026-12-02 · 官方入口 <a href="https://www.nvidia.cn/training/" target="_blank" rel="noopener">nvidia.cn/training</a>'
        ' · <a href="https://www.nvidia.com/en-us/training/" target="_blank" rel="noopener">nvidia.com/training</a></p>'
        '</footer>'
    )


def page_shell(title, desc, body, root, body_style=''):
    return (
        '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="UTF-8">\n'
        + EARLY_THEME +
        '\n<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        '<title>%s</title>\n<meta name="description" content="%s">\n'
        '<link rel="icon" href="%s">\n<link rel="stylesheet" href="%s%s/site.css?v=6">\n</head>\n'
        '<body%s>\n%s\n<script src="%s%s/site.js?v=6"></script>\n</body>\n</html>\n'
    ) % (esc(title), esc(desc), FAVICON, root, ASSETS, (' style="%s"' % body_style) if body_style else '',
         body, root, ASSETS)


def section_head(id_, title, desc='', mono=''):
    d = '<p>%s</p>' % desc if desc else ''
    m = '<span class="mono">%s</span>' % mono if mono else ''
    return ('<div class="section-head" id="%s"><div><h2>%s</h2>%s</div>%s</div>'
            % (id_, title, d, m))


def extra_slug(c):
    return c['codes'][0].lower()


def extra_course_url(c):
    return 'courses/%s.html' % extra_slug(c)


def extra_official_url(code, version, zh=False):
    cid = 'course-v1:DLI+%s+%s' % (code, version)
    if zh:
        cid += '-ZH'
    return 'https://learn.nvidia.com/courses/course-detail?course_id=' + urllib.parse.quote(cid, safe='')


def extra_url(c):
    return extra_official_url(c['codes'][0], c['version'])


def extra_card(c):
    label, cls = ('官方中文', 'zh') if c['lang'] == 'zh' else ('英文摘译', 'en')
    end = '<span class="xend">至 %s</span>' % esc(c['end']) if c.get('end') else ''
    return (
        '<a class="xcard" href="%s" data-xtype="%s">'
        '<div class="xcard-top"><span class="xcard-code">%s</span>'
        '<span class="xcard-badge %s">%s</span></div>'
        '<div class="xcard-title">%s</div>'
        '<div class="xcard-en">%s</div>'
        '<p class="xcard-desc">%s</p>'
        '<div class="xcard-meta"><span>%s</span><span>%s</span>%s</div>'
        '</a>'
    ) % (esc(extra_course_url(c)), esc(c['type']), esc(' / '.join(c['codes'])), cls, label,
         esc(c['title_zh']), esc(c['title_en']), esc(c['summary']),
         esc(c['hours']), esc(c['format']), end)


def extra_section(extras):
    courses = extras['courses']
    types = extras['types']
    total = len(courses)
    by_type = {t['id']: [c for c in courses if c['type'] == t['id']] for t in types}

    tabs = ['<button class="xtab on" data-xtype="all" type="button" style="--cat:#4338ca">'
            '全部 <b>%d</b></button>' % total]
    for t in types:
        tabs.append('<button class="xtab" data-xtype="%s" type="button" style="--cat:%s">%s <b>%d</b></button>'
                    % (t['id'], t['color'], esc(t['name']), len(by_type[t['id']])))
    tabs_html = ''.join(tabs)

    groups = []
    for t in types:
        items = by_type[t['id']]
        if not items:
            continue
        cards = ''.join(extra_card(c) for c in items)
        groups.append(
            '<div class="xgroup" data-xtype="%s" style="--cat:%s">'
            '<div class="xgroup-head"><div><h3>%s</h3><p>%s</p></div>'
            '<span class="xcount">%d 门</span></div>'
            '<div class="xgrid">%s</div></div>'
            % (t['id'], t['color'], esc(t['name']), esc(t['desc']), len(items), cards))
    groups_html = ''.join(groups)

    explain = (
        '<div class="xnote"><p><b>收录口径：</b>%s</p>'
        '<p>卡片标注「官方中文」表示官方提供简体中文课程页，其余按官方英文页摘译；'
        '同题多编号的课程合并为一张卡片并列出全部编号。点击卡片可打开站内中文详情页；'
        '课程页可能设置访问截止日期，以卡片上的日期徽标为准；费用与报名信息请以官方页面为准。</p></div>'
    ) % esc(extras['intro'])

    body = (
        section_head('extra', '目录外课程',
                     '未列入 DLI 官方目录、不进站内搜索索引、仅直链可达的 %d 门课程，按类型分组浏览；'
                     '每门课程均可打开站内中文详情页。' % total,
                     'BEYOND THE CATALOG')
        + explain
        + '<div class="xtabs">%s</div>' % tabs_html
        + groups_html
    )
    return body


def build_course_index(data, extras):
    index = {}
    for c in data['courses']:
        entry = {
            'title': c['title_zh'] or c['title_en'] or c['code'],
            'url': course_url(c),
        }
        for code in c['codes']:
            index.setdefault(code.upper(), entry)
    for c in extras['courses']:
        entry = {
            'title': c['title_zh'] or c['title_en'],
            'url': extra_course_url(c),
        }
        for code in c['codes']:
            index.setdefault(code.upper(), entry)
    return index


def lp_course_chip(code, entry):
    return ('<a class="lp-course" href="%s" title="%s">'
            '<span>%s</span><code>%s</code></a>'
            % (esc(entry['url']), esc(entry['title']), esc(entry['title']), esc(code)))


def lp_ext_chip(ext):
    tag = ext.get('tag', '官网')
    return ('<a class="lp-course lp-ext" href="%s" target="_blank" rel="noopener" '
            'title="%s（NVIDIA 官方页面）">'
            '<span>%s</span><code>%s ↗</code></a>'
            % (esc(ext['url']), esc(ext['name']), esc(ext['name']), esc(tag)))


def lp_soon_chip(item):
    return ('<span class="lp-course lp-soon" title="%s">'
            '<span>%s</span><code>即将上线</code></span>'
            % (esc(item['desc']), esc(item['name'])))


PLATFORM_META = {
    'DLI': ('dli', '备考课程全部为 DLI 课程（learn.nvidia.com），本站有中文详情页'),
    'Academy': ('academy', '备考课程全部为 NVIDIA Academy 课程，链接直达官网'),
    '官方教程': ('docs', '备考材料为官方免费文档教程 Learn OpenUSD，不属于 DLI 或 Academy 平台'),
    '待定': ('tbd', '配套课程尚未上线，所属平台待官方公布；按基础设施主题推测为 Academy'),
}


def platform_badge(plat):
    cls, tip = PLATFORM_META.get(plat, ('tbd', ''))
    return ('<span class="lp-platform %s" title="%s">%s</span>'
            % (cls, esc(tip), esc(plat)))


def lp_course_list(codes, index, external=(), upcoming=()):
    chips, missing = [], []
    for code in codes:
        entry = index.get(code.upper())
        if entry:
            chips.append(lp_course_chip(code, entry))
        else:
            missing.append(code)
    chips.extend(lp_ext_chip(ext) for ext in external)
    n = len(chips)
    chips.extend(lp_soon_chip(item) for item in upcoming)
    html = '<div class="lp-courses">%s</div>' % ''.join(chips) if chips else ''
    if missing:
        html += ('<p class="lp-gap">另有 %d 门未收录：%s</p>'
                 % (len(missing), esc('、'.join(missing))))
    return html, n, missing


def lp_path_html(path, index):
    resolved, missing = 0, []
    if path.get('subs'):
        subs = []
        for sub in path['subs']:
            upcoming = sub.get('upcoming', [])
            body, n, miss = lp_course_list(
                sub.get('courses', []), index, sub.get('external', []),
                upcoming)
            resolved += n
            missing += miss
            if sub.get('exam'):
                parts = sub['exam'].split(' · ')
                head = ('<h5><button class="lp-name" type="button" data-cert="%s" '
                        'aria-haspopup="dialog" title="查看 %s 认证详情">%s</button></h5>'
                        % (esc(parts[0]), esc(parts[0]), esc(sub['name'])))
                label = parts[0] + (' · ' + parts[-1] if len(parts) > 1 else '')
                head += ('<button class="lp-exam" type="button" data-cert="%s" '
                         'aria-haspopup="dialog" title="查看 %s 认证详情">%s ⓘ</button>'
                         % (esc(parts[0]), esc(parts[0]), esc(label)))
            else:
                head = '<h5>%s</h5>' % esc(sub['name'])
            if sub.get('platform'):
                head += platform_badge(sub['platform'])
            if upcoming:
                head += ('<span>%d 门（即将上线）</span>' % len(upcoming)
                         if n == 0 else
                         '<span>%d 门 + %d 即将上线</span>' % (n, len(upcoming)))
            else:
                head += '<span>%d 门</span>' % n
            note = ('<p class="lp-gap">%s</p>' % esc(sub['note'])
                    if sub.get('note') else '')
            subs.append(
                '<div class="lp-sub"><div class="lp-sub-head">%s</div>%s%s</div>'
                % (head, body, note))
        content = '<div class="lp-subs">%s</div>' % ''.join(subs)
        unique = {code.upper() for sub in path['subs']
                  for code in sub.get('courses', [])}
        total = sum(1 for code in unique if code in index)
        total += len({ext['url'] for sub in path['subs']
                      for ext in sub.get('external', [])})
    else:
        content, resolved, missing = lp_course_list(path['courses'], index)
        total = len(path['courses'])
    if path.get('subs'):
        count = '%d 个认证 · %d 门课程（去重）' % (len(path['subs']), total)
        if missing:
            count += '（%d 门未收录）' % len(missing)
        soon = sum(len(sub.get('upcoming', [])) for sub in path['subs'])
        if soon:
            count += ' · 另 %d 门即将上线' % soon
    else:
        count = '%d / %d 门' % (resolved, total) if missing else '%d 门' % resolved
    link_label = path.get('link_label', '官方路径')
    return (
        '<div class="lp-row">'
        '<div class="lp-info"><h4>%s</h4><p>%s</p>'
        '<div class="lp-meta"><span>%s</span>'
        '<a href="%s" target="_blank" rel="noopener">%s ↗</a></div></div>'
        '%s</div>'
    ) % (esc(path['name']), esc(path['desc']), count, esc(path['official']),
         esc(link_label), content)


def learning_paths_html(lp, index):
    groups = []
    for group in lp['groups']:
        rows = ''.join(lp_path_html(path, index) for path in group['paths'])
        if group['id'] == 'certification':
            count = ' · '.join(
                '%s %d' % (path['name'].replace('认证', ''), len(path.get('subs', [])))
                for path in group['paths'])
        else:
            count = '%d 条路径' % len(group['paths'])
        groups.append(
            '<div class="lp-group %s">'
            '<div class="lp-group-head"><div><h3>%s</h3><p>%s</p></div>'
            '<span class="lp-group-count">%s</span></div>'
            '<div class="lp-list">%s</div></div>'
            % (esc(group['id']), esc(group['name']), esc(group['desc']),
               count, rows))
    return ''.join(groups)


def build_index(data, cats, order, by_code, extras, lp):
    courses = {c['code']: c for c in data['courses']}
    stats = data['stats']
    extra_total = len(extras['courses'])
    course_index = build_course_index(data, extras)
    dli_html = learning_paths_html(lp, course_index)

    stat_items = [
        (stats['courses'], '门课程'),
        (stats['categories'], '个课程分类'),
        (stats['with_official_zh'], '门使用官方中文内容'),
        (stats['merged_pairs'], '组双版本合并'),
    ]
    stats_html = ''.join('<div class="stat"><b>%s</b><span>%s</span></div>' % (n, t) for n, t in stat_items)

    directions = []
    for cat in data['categories']:
        n = sum(1 for c in data['courses'] if c['category'] == cat['id'])
        directions.append(
            '<a class="direction" href="#cat-%s" style="--cat:%s"><span class="dot"></span>'
            '<div><h3>%s</h3><p>%s</p></div><span class="n">%d 门</span></a>'
            % (cat['id'], cat['color'], esc(cat['name']), esc(cat['desc']), n))
    directions_html = ''.join(directions)

    chips = ['<button class="chip on" data-cat="all" type="button">全部</button>']
    for cat in data['categories']:
        chips.append('<button class="chip" data-cat="%s" type="button" style="--cat:%s">%s</button>'
                     % (cat['id'], cat['color'], esc(cat['name'])))
    chips_html = ''.join(chips)

    blocks = []
    for cat in data['categories']:
        codes = [code for code in order if by_code.get(code, (None,))[0] == cat['id']]
        if not codes:
            continue
        subs = cat.get('subs') or []
        inner = []
        if subs:
            for sub in subs:
                scodes = [code for code in codes if by_code[code][1] == sub['id']]
                if not scodes:
                    continue
                cards = ''.join(card_html(courses[code], cats) for code in scodes)
                inner.append('<div class="subgroup"><h3 class="sub-head">%s</h3>'
                             '<div class="card-grid">%s</div></div>' % (esc(sub['name']), cards))
            leftover = [code for code in codes if by_code[code][1] not in {s['id'] for s in subs}]
            if leftover:
                inner.append('<div class="subgroup"><div class="card-grid">%s</div></div>'
                             % ''.join(card_html(courses[code], cats) for code in leftover))
        else:
            inner.append('<div class="subgroup"><div class="card-grid">%s</div></div>'
                         % ''.join(card_html(courses[code], cats) for code in codes))
        blocks.append(
            '<section class="cat-block" id="cat-%s" data-cat="%s" style="--cat:%s">'
            '<div class="cat-head"><h2>%s</h2><span class="code">%s</span>'
            '<span class="count-inline">%d 门</span></div><p class="cat-desc">%s</p>%s</section>'
            % (cat['id'], cat['id'], cat['color'], esc(cat['name']), esc(cat['id'].upper()),
               len(codes), esc(cat['desc']), ''.join(inner)))
    catalog_html = ''.join(blocks)

    path_rows = []
    for cat, sub, codes in data['layout']:
        cat_info = cats.get(cat)
        if not cat_info:
            continue
        sub_name = ''
        if sub:
            sub_name = next((s['name'] for s in (cat_info.get('subs') or []) if s['id'] == sub), '')
        steps = []
        for i, code in enumerate(codes):
            c = courses.get(code)
            if not c:
                continue
            if i:
                steps.append('<span class="path-arrow">→</span>')
            steps.append('<a class="path-step" href="%s">%s <code>%s</code></a>'
                         % (course_url(c), esc(c['title_zh']), esc(code)))
        if not steps:
            continue
        label = '<div class="path-label"><span class="dot"></span><div>%s%s</div></div>' % (
            esc(cat_info['name']), ('<small>%s</small>' % esc(sub_name)) if sub_name else '')
        path_rows.append('<div class="path-row" style="--cat:%s">%s<div class="path-steps">%s</div></div>'
                         % (cat_info['color'], label, ''.join(steps)))
    paths_html = ''.join(path_rows)
    extra_html = extra_section(extras)

    notes = (
        '<div class="notes">'
        '<div class="note-card"><h3>内容来源</h3><p>课程名称、简介、学习目标、大纲与先修要求整理自 NVIDIA DLI 官方课程目录与课程详情页'
        '（learn.nvidia.com）。官方目录数据抓取于 2026-12-02，价格、时长与开课状态可能随官方调整。</p>'
        '<p><a href="downloads/nv-dli-courses.xlsx?v=2" download>下载课程清单 Excel</a>：56 门官方目录课程 + 69 门目录外课程（单独工作表），'
        '含分类、简介、本站 GitHub 详情页与 NVIDIA 官方页链接。</p></div>'
        '<div class="note-card"><h3>内容标注</h3><ul>'
        '<li><b>官方中文</b>：官方课程页提供简体中文内容，直接整理。</li>'
        '<li><b>英文摘译</b>：仅提供英文官方页的课程，由本站摘译并保留技术名词。</li>'
        '<li><b>页面待完善</b>：官方页面仍为占位模板，简介依据课程目录整理。</li>'
        '<li><b>已下架</b>：课程已从官方目录移除，保留存档页供参考。</li></ul></div>'
        '<div class="note-card"><h3>状态与版本</h3><ul>'
        '<li>状态分为在售、即将下架、非公开目录、已下架，取自官方目录清单。</li>'
        '<li>讲师工作坊（C-）与在线自主（S-）内容一致的课程合并为一页；合并版本保留各自官方课程名，卡片上会标注另一版本名称，页内用版本表对比价格、时长与证书。</li>'
        '<li>多语言课程不拆页：语言以徽标展示，正文统一为简体中文。</li></ul></div>'
        '<div class="note-card"><h3>免责声明</h3><p>本站为个人整理的非官方导览，与 NVIDIA 无隶属关系。'
        '课程内容的版权归 NVIDIA 所有；报名、价格、证书等信息请以 '
        '<a href="https://www.nvidia.cn/training/" target="_blank" rel="noopener">NVIDIA DLI 官网</a> 为准。</p></div>'
        '</div>'
    )

    cert_levels = {
        path['name']: len(path.get('subs', []))
        for group in lp['groups'] if group['id'] == 'certification'
        for path in group['paths']
    }
    cert_total = sum(cert_levels.values())
    training_total = sum(
        len(group['paths']) for group in lp['groups'] if group['id'] != 'certification')
    dli_head = (
        '<div class="section-head" id="dli-paths"><div><h2>DLI 学习路径</h2>'
        '<p>NVIDIA 官网的认证学习路径（助理级 %d 项、专业级 %d 项）与 %d 条按主题划分的培训路径；'
        'DLI 课程链接到本站详情页，Academy 课程直链官网。</p></div>'
        '<div class="section-actions"><a class="pdf-link" href="downloads/nvidia-learning-paths-zh.pdf?v=2" target="_blank" rel="noopener">官方路径 PDF</a>'
        '<a class="pdf-link" href="downloads/nvidia-training-course-catalog-zh.pdf?v=1" target="_blank" rel="noopener" title="NVIDIA 培训课程目录（2026 年 10 月，中文译本，译自官方英文目录）">官方课程目录PDF</a>'
        '<a class="pdf-link" href="downloads/nvidia-training-system-overview-zh.pdf?v=2" target="_blank" rel="noopener" title="DLI 与 Academy 课程体系解读：平台背景、课程类型对比、官方目录分类对应、15 条认证路径分类（2026 年 12 月整理）">课程体系 PDF</a>'
        '<span class="mono">LEARNING PATHS</span></div></div>'
        % (cert_levels.get('助理级认证', 0), cert_levels.get('专业级认证', 0), training_total)
    )

    body = (
        topbar(exam=True) +
        '<aside class="page-nav"><a href="#overview" class="active">概览</a><a href="#dli-paths">DLI 学习路径</a>'
        '<a href="#directions">课程分类</a>'
        '<a href="#catalog">全部课程</a><a href="#paths">选课路线</a><a href="#extra">目录外课程</a>'
        '<a href="#notes">数据说明</a></aside>'
        '<main class="wrap">'
        '<section class="hero" id="overview">'
        '<div class="eyebrow">NVIDIA DLI · COURSE ATLAS · 2026-12</div>'
        '<h1>NVIDIA DLI 课程地图</h1>'
        '<p class="lead">把 NVIDIA 深度学习培训中心（DLI）的课程整理成一张可检索的地图：'
        '按 AI 应用、推理、训练、算子加速、机器人、仿真、行业落地等课程分类归类，'
        '并单独整理 NVIDIA 官网的认证学习路径（助理级 %d 项、专业级 %d 项）与 %d 条按主题划分的培训路径。'
        '每门课程都有独立详情页，内容整理自 DLI 官方课程页，并标注官方中文、英文摘译或已下架状态。'
        '官方目录之外另有 %d 门未列入目录、不进站内搜索索引、仅直链可达的课程，单独列在选课路线之后。</p>'
        '<div class="stats">%s</div>'
        '<div class="quick-links"><div class="quick-row">'
        '<a class="dli-link" href="#dli-paths">DLI 学习路径</a>'
        '<a href="#catalog">浏览 %d 门课程</a><a href="#paths">查看选课路线</a>'
        '<a href="#extra">目录外 %d 门课程</a>'
        '<a class="site-link" href="https://www.nvidia.com/en-us/training/" target="_blank" rel="noopener">DLI 英文官网 ↗</a>'
        '<a class="site-link" href="https://www.nvidia.cn/training/" target="_blank" rel="noopener">DLI 中文官网 ↗</a>'
        '</div><div class="quick-row">'
        '<a class="export-link" href="downloads/nv-dli-courses.xlsx?v=2" download>导出课程清单 Excel</a>'
        '<a class="exam-link" href="exam.html">✎ 在线做题 · 1874 题</a>'
        '</div></div>'
        '</section>'
        '%s%s'
        '%s<div class="direction-grid">%s</div>'
        '%s'
        '<div class="catalog"><div class="toolbar">'
        '<div class="search-box"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">'
        '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>'
        '<input id="q" type="search" placeholder="搜索课程名、编号或关键词…" autocomplete="off"><kbd>/</kbd></div>'
        '<div class="chips">%s</div><span class="count" id="count">显示 %d / %d 门</span></div>'
        '<div id="empty" class="note" hidden>没有匹配的课程，换个关键词或课程分类试试。</div>'
        '%s</div>'
        '%s<div class="path-list">%s</div>'
        '%s'
        '%s%s'
        '</main>%s%s'
    ) % (cert_levels.get('助理级认证', 0), cert_levels.get('专业级认证', 0),
         training_total, extra_total, stats_html, data['stats']['courses'], extra_total,
         dli_head, dli_html,
         section_head('directions', '课程分类', '九个课程分类按主题组织全部课程，可配合下方筛选与搜索使用。', 'CATEGORIES'),
         directions_html, section_head('catalog', '全部课程', '支持按课程分类筛选与关键词搜索；卡片上的「英文摘译」「已下架」等标记表示内容来源与当前状态。', 'CATALOG'),
         chips_html, data['stats']['courses'], data['stats']['courses'], catalog_html,
         '<div class="section-head" id="paths"><div><div class="title-row"><h2>选课路线</h2>'
         '</div><p>按主题与难度递进排列的选课顺序，供参考，并非官方认证路径。</p></div>'
         '<span class="mono">ROUTES</span></div>', paths_html,
         extra_html, section_head('notes', '数据说明', '', 'SOURCES'), notes, footer(),
         cert_modal_html())

    return page_shell('NVIDIA DLI 课程地图 · 56 门收录 + %d 门目录外课程' % extra_total,
                      'NVIDIA 深度学习培训中心（DLI）课程整理：56 门官方目录课程、%d 项 DLI 认证与 %d 条培训路径、'
                      '9 个课程分类，另附 %d 门未列入官方目录、仅直链可达的课程页，含官方中文内容与英文摘译。'
                      % (cert_total, training_total, extra_total),
                      body, '')


def official_links_html(c):
    multi = sum(1 for v in c['versions'] if any((v.get('links') or {}).values())) > 1
    seen, parts = set(), []
    for v in c['versions']:
        for key, label in (('zh', '简中'), ('en', 'EN'), ('tw', '繁中')):
            url = (v.get('links') or {}).get(key)
            if not url or url in seen:
                continue
            seen.add(url)
            name = '官方页 · ' + label + ((' · ' + v['code']) if multi else '')
            parts.append('<a class="official-btn" href="%s" target="_blank" rel="noopener">%s ↗</a>'
                         % (esc(url), esc(name)))
    if not parts:
        return ('<div class="official-row"><span class="official-label">NVIDIA 官方课程页</span>'
                '<span class="official-none">官方页面已下架，无可用链接</span></div>')
    return ('<div class="official-row"><span class="official-label">NVIDIA 官方课程页</span>%s</div>'
            % ''.join(parts))


def content_blocks(blocks):
    return ''.join(blocks) if blocks else ''


def outline_html(rows):
    out = []
    for row in rows:
        part = esc(row.get('part') or '')
        time = esc(row.get('time') or '')
        items = ''.join('<li>%s</li>' % it for it in row.get('items') or [])
        cls = 'outline-row' if (part or time) else 'outline-row no-part'
        out.append('<div class="%s"><div class="outline-part">%s%s</div>'
                   '<ul class="outline-items">%s</ul></div>'
                   % (cls, part, ('<span class="time">%s</span>' % time) if time else '', items))
    return '<div class="outline">%s</div>' % ''.join(out)


def version_html(c):
    rows = []
    for v in c['versions']:
        links = []
        for key, label in (('zh', '简中'), ('en', 'EN'), ('tw', '繁中')):
            url = (v.get('links') or {}).get(key)
            if url:
                links.append('<a class="v-link" href="%s" target="_blank" rel="noopener">%s ↗</a>'
                             % (esc(url), label))
        if not links:
            links.append('<span class="v-none">官方页面已下架</span>')
        status = v['status']['label']
        if v['status'].get('note') and v['status']['note'] != status:
            status += '<br><span class="v-none">%s</span>' % esc(v['status']['note'])
        rows.append(
            '<tr><td class="v-code">%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>'
            '<td>%s</td><td>%s</td><td><div class="v-links">%s</div></td></tr>'
            % (esc(v['code']), esc(v['delivery']), esc(v['hours']),
               esc(v['price']['label']), fmt_cert(v['certificate']), esc(v['title_zh']),
               esc(v['status']['label']), ''.join(links)))
    return ('<div class="table-scroll"><table class="version-table"><thead><tr><th>编号</th><th>形式</th><th>时长</th>'
            '<th>价格</th><th>证书</th><th>版本标题</th><th>状态</th><th>官方页面</th></tr></thead>'
            '<tbody>%s</tbody></table></div>' % ''.join(rows))


def text_list_html(items):
    parts, buf = [], []

    def flush():
        if buf:
            parts.append('<ul>%s</ul>' % ''.join('<li>%s</li>' % esc(x) for x in buf))
            del buf[:]

    for it in items:
        if it.endswith('：'):
            flush()
            parts.append('<p>%s</p>' % esc(it))
        else:
            buf.append(it)
    flush()
    return ''.join(parts)


def section_text_html(items):
    if not items:
        return ''
    if len(items) == 1 and not items[0].endswith('：'):
        return '<p>%s</p>' % esc(items[0])
    return text_list_html(items)


def extra_versions_html(c, meta_by_code):
    rows = []
    for code in c['codes']:
        m = meta_by_code.get(code) or {}
        ver = m.get('ver') or c['version']
        fmt = '讲师工作坊' if code.startswith('C-') else '在线自主'
        hours = m.get('duration') or c['hours']
        has_zh = bool(m.get('zh_title'))
        lang = '简中 / EN' if has_zh else 'EN'
        end = (m.get('end') or c.get('end') or '')[:10] or '—'
        title = m.get('zh_title') or m.get('title_en') or c['title_en']
        links = []
        if has_zh:
            links.append(('简中', extra_official_url(code, ver, True)))
        links.append(('EN', extra_official_url(code, ver, False)))
        link_html = ''.join('<a class="v-link" href="%s" target="_blank" rel="noopener">%s ↗</a>'
                            % (esc(u), label) for label, u in links)
        rows.append(
            '<tr><td class="v-code">%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>'
            '<td>%s</td><td><div class="v-links">%s</div></td></tr>'
            % (esc(code), esc(fmt), esc(hours), esc(lang), esc(end), esc(title), link_html))
    return ('<div class="table-scroll"><table class="version-table"><thead><tr><th>编号</th><th>形式</th>'
            '<th>时长</th><th>语言</th><th>访问截止</th><th>版本标题</th><th>官方页面</th></tr></thead>'
            '<tbody>%s</tbody></table></div>' % ''.join(rows))


def extra_official_links_html(c, meta_by_code):
    multi = len(c['codes']) > 1
    seen, parts = set(), []
    for code in c['codes']:
        m = meta_by_code.get(code) or {}
        ver = m.get('ver') or c['version']
        suffix = (' · ' + code) if multi else ''
        links = []
        if m.get('zh_title'):
            links.append(('简中', extra_official_url(code, ver, True)))
        links.append(('EN', extra_official_url(code, ver, False)))
        for label, url in links:
            if url in seen:
                continue
            seen.add(url)
            name = '官方页 · ' + label + suffix
            parts.append('<a class="official-btn" href="%s" target="_blank" rel="noopener">%s ↗</a>'
                         % (esc(url), esc(name)))
    return ('<div class="official-row"><span class="official-label">NVIDIA 官方课程页</span>%s</div>'
            % ''.join(parts))


def build_extra_detail(c, detail, extras, meta_by_code, prev_c, next_c):
    tinfo = next(t for t in extras['types'] if t['id'] == c['type'])
    source = detail.get('source') or ('zh' if c['lang'] == 'zh' else 'en')
    label, label_cls = ('官方中文', 'zh') if source == 'zh' else ('英文摘译', 'paid')

    meta = [
        ('课程编号', ' / '.join(c['codes']),
         ' / '.join('%s %s' % (code, (meta_by_code.get(code) or {}).get('ver') or c['version'])
                    for code in c['codes'])),
        ('类型', tinfo['name'], '目录外课程'),
        ('形式', c['format'], ''),
        ('时长', c['hours'], ''),
        ('语言', '简中 / EN' if c['lang'] == 'zh' else 'EN', ''),
        ('访问截止', c.get('end') or '未标注', ''),
        ('收录状态', '仅直链可达', '未列入官方目录'),
        ('内容来源', label, ''),
    ]
    meta_html = ''.join(
        '<div class="meta-item"><dt>%s</dt><dd>%s%s</dd></div>'
        % (esc(k), esc(str(v)), ('<span class="sub">%s</span>' % esc(sub)) if sub else '')
        for k, v, sub in meta)

    sections, toc = [], []
    if detail.get('note'):
        sections.append('<p class="placeholder">%s</p>' % esc(detail['note']))
    if detail['about']:
        toc.append(('about', '课程介绍'))
        sections.append('<section class="section" id="about"><h2>课程介绍</h2>%s</section>'
                        % ''.join('<p>%s</p>' % esc(x) for x in detail['about']))
    if detail['objectives']:
        toc.append(('objectives', '学习目标'))
        sections.append('<section class="section" id="objectives"><h2>学习目标</h2>%s</section>'
                        % section_text_html(detail['objectives']))
    if detail['topics']:
        toc.append(('topics', '课程主题'))
        sections.append('<section class="section" id="topics"><h2>课程主题</h2>%s</section>'
                        % section_text_html(detail['topics']))
    if detail['outline']:
        toc.append(('outline', '课程大纲'))
        sections.append('<section class="section" id="outline"><h2>课程大纲</h2>%s</section>'
                        % outline_html(detail['outline']))
    if detail['prerequisites']:
        toc.append(('prerequisites', '先修要求'))
        sections.append('<section class="section" id="prerequisites"><h2>先修要求</h2>%s</section>'
                        % section_text_html(detail['prerequisites']))
    toc.append(('versions', '版本与官方页面'))
    merge_note = ('同题多编号的课程合并为一页，各编号的官方页面见下表。' if len(c['codes']) > 1 else '')
    sections.append('<section class="section" id="versions"><h2>版本与官方页面</h2>%s'
                    '<p class="placeholder">讲师工作坊（C-）与在线自主（S-）按课程编号分别列出；%s'
                    '费用、报名与开课信息请以官方页面为准。</p></section>'
                    % (extra_versions_html(c, meta_by_code), merge_note))
    toc.append(('source', '来源说明'))
    source_note = ('课程介绍、学习目标、主题、大纲与先修要求整理自 NVIDIA 官方简体中文课程页。'
                   if source == 'zh' else
                   '官方课程页仅提供英文内容，本站对课程介绍、学习目标、主题、大纲与先修要求进行了中文摘译，技术名词保留英文。')
    sections.append(
        '<section class="section" id="source"><h2>来源说明</h2>'
        '<div class="note source"><b>内容标注：%s。</b>%s<br>'
        '本课程未列入 DLI 官方课程目录、不进官方站内搜索索引，仅可通过直链访问官方课程页。'
        '整理日期 2026-12-04；官方课程页可能随时更新，费用、时长与证书信息请以官方链接为准。</div></section>'
        % (esc(label), esc(source_note)))

    toc_html = ''.join('<a href="#%s">%s</a>' % (i, t) for i, t in toc)
    pager = ['<nav class="pager">']
    if prev_c:
        pager.append('<a href="%s.html"><span class="dir">← 上一门</span><div class="t">%s</div></a>'
                     % (extra_slug(prev_c), esc(prev_c['title_zh'])))
    else:
        pager.append('<span></span>')
    if next_c:
        pager.append('<a class="next" href="%s.html"><span class="dir">下一门 →</span><div class="t">%s</div></a>'
                     % (extra_slug(next_c), esc(next_c['title_zh'])))
    pager.append('</nav>')

    badges = ['<span class="badge">%s</span>' % esc(c['hours']),
              '<span class="badge">%s</span>' % esc(c['format']),
              '<span class="badge zh">中文</span>' if c['lang'] == 'zh' else '<span class="badge">EN</span>',
              '<span class="badge %s">%s</span>' % (label_cls, esc(label)),
              '<span class="badge">目录外</span>']
    if c.get('end'):
        badges.append('<span class="badge">至 %s</span>' % esc(c['end']))

    body = (
        '<header class="detail-top"><a class="brand" href="../index.html"><b></b>NVIDIA DLI <span>课程地图</span></a>'
        '<a class="back" href="../index.html#extra">← 返回目录外课程</a>'
        '<button class="icon-btn" data-theme-toggle type="button">☾ 深色</button></header>'
        '<aside class="toc">%s</aside>'
        '<main class="detail">'
        '<div class="detail-hero">'
        '<div class="crumbs"><a href="../index.html">课程地图</a><span class="sep">/</span>'
        '<a href="../index.html#extra">目录外课程</a><span class="sep">/</span><span>%s</span></div>'
        '<div class="kicker"><span class="cat">%s</span><span>·</span><span>目录外课程</span></div>'
        '<h1>%s</h1><p class="en">%s</p>'
        '<p class="lead">%s</p>'
        '<div class="badges">%s</div>'
        '%s'
        '<dl class="meta-grid">%s</dl>'
        '</div>'
        '%s%s'
        '</main>%s'
    ) % (toc_html, esc(c['codes'][0]), esc(tinfo['name']), esc(c['title_zh']), esc(c['title_en']),
         esc(c['summary']), ''.join(badges), extra_official_links_html(c, meta_by_code), meta_html,
         ''.join(sections), ''.join(pager), footer())

    title = '%s（%s）· NVIDIA DLI 目录外课程' % (c['title_zh'], c['codes'][0])
    desc = c['summary'] or '%s %s' % (c['title_zh'], c['title_en'])
    return page_shell(title, desc, body, '../', '--cat:%s' % tinfo['color'])


def build_detail(c, data, cats, prev_c, next_c):
    cat = cats[c['category']]
    sub_name = next((s['name'] for s in (cat.get('subs') or []) if s['id'] == c['subcategory']), '')
    label, label_cls = SOURCE_LABEL.get(c['content_source'], ('官方内容', 'zh'))

    meta = [
        ('课程编号', c['code'], ' / '.join(c['codes']) if len(c['codes']) > 1 else ''),
        ('形式', ' / '.join(c['formats']), ''),
        ('时长', c['hours'], c.get('duration_official') or ''),
        ('价格', ' / '.join(c['prices']), ''),
        ('证书', '有证书' if c['certificate'] else '无证书', ''),
        ('语言', ' / '.join(c['languages']), ''),
        ('状态', c['status_label'], c['status_note'] if c['status_note'] != c['status_label'] else ''),
        ('级别', c['level'], c['level_official'] or ''),
    ]
    meta_html = ''.join(
        '<div class="meta-item"><dt>%s</dt><dd>%s%s</dd></div>'
        % (esc(k), esc(str(v)), ('<span class="sub">%s</span>' % esc(sub)) if sub else '')
        for k, v, sub in meta)

    sections = []
    toc = []
    if c['content']['about']:
        toc.append(('about', '课程介绍'))
        sections.append('<section class="section" id="about"><h2>课程介绍</h2>%s</section>'
                        % content_blocks(c['content']['about']))
    if c['content']['objectives']:
        toc.append(('objectives', '学习目标'))
        sections.append('<section class="section" id="objectives"><h2>学习目标</h2>%s</section>'
                        % content_blocks(c['content']['objectives']))
    if c['content']['topics']:
        toc.append(('topics', '课程主题'))
        sections.append('<section class="section" id="topics"><h2>课程主题</h2>%s</section>'
                        % content_blocks(c['content']['topics']))
    if c['content']['outline']:
        toc.append(('outline', '课程大纲'))
        sections.append('<section class="section" id="outline"><h2>课程大纲</h2>%s</section>'
                        % outline_html(c['content']['outline']))
    if c['content']['prerequisites']:
        toc.append(('prerequisites', '先修要求'))
        sections.append('<section class="section" id="prerequisites"><h2>先修要求</h2>%s</section>'
                        % content_blocks(c['content']['prerequisites']))
    toc.append(('versions', '版本与官方页面'))
    merge_note = ('合并版本保留各自的官方课程名，见下表「版本标题」列。' if len(c['versions']) > 1 else '')
    sections.append('<section class="section" id="versions"><h2>版本与官方页面</h2>%s'
                    '<p class="placeholder">讲师工作坊（C-）与在线自主（S-）按官方目录合并展示；%s'
                    '价格为官方标价，报名与开课信息以官方页面为准。</p></section>' % (version_html(c), merge_note))
    toc.append(('source', '来源说明'))
    sections.append(
        '<section class="section" id="source"><h2>来源说明</h2>'
        '<div class="note source"><b>内容标注：%s。</b>%s<br>'
        '整理日期 2026-12-02；官方课程页可能随时更新，费用、时长与证书信息请以官方链接为准。</div></section>'
        % (esc(label), esc(c['source_note'])))

    toc_html = ''.join('<a href="#%s">%s</a>' % (i, t) for i, t in toc)
    pager = ['<nav class="pager">']
    if prev_c:
        pager.append('<a href="%s.html"><span class="dir">← 上一门</span><div class="t">%s</div></a>'
                     % (prev_c['slug'], esc(prev_c['title_zh'])))
    else:
        pager.append('<span></span>')
    if next_c:
        pager.append('<a class="next" href="%s.html"><span class="dir">下一门 →</span><div class="t">%s</div></a>'
                     % (next_c['slug'], esc(next_c['title_zh'])))
    pager.append('</nav>')

    kicker_meta = ' · '.join(x for x in [c['code'], ' / '.join(c['formats']), c['level']] if x)
    badges = [meta_badges(c)]
    if c['status'] != 'ok':
        badges.append('<span class="badge %s">%s</span>' % (STATUS_CLASS.get(c['status'], ''), esc(c['status_label'])))
    badges.append('<span class="badge %s">%s</span>' % (label_cls, esc(label)))
    if c['certificate']:
        badges.append('<span class="badge free">有证书</span>')

    body = (
        '<header class="detail-top"><a class="brand" href="../index.html"><b></b>NVIDIA DLI <span>课程地图</span></a>'
        '<a class="back" href="../index.html#cat-%s">← 返回方向</a>'
        '<button class="icon-btn" data-theme-toggle type="button">☾ 深色</button></header>'
        '<aside class="toc">%s</aside>'
        '<main class="detail">'
        '<div class="detail-hero">'
        '<div class="crumbs"><a href="../index.html">课程地图</a><span class="sep">/</span>'
        '<a href="../index.html#cat-%s">%s</a><span class="sep">/</span><span>%s</span></div>'
        '<div class="kicker"><span class="cat">%s%s</span><span>·</span><span>%s</span></div>'
        '<h1>%s</h1><p class="en">%s</p>'
        '<p class="lead">%s</p>'
        '<div class="badges">%s</div>'
        '%s'
        '<dl class="meta-grid">%s</dl>'
        '</div>'
        '%s%s'
        '</main>%s'
    ) % (c['category'], toc_html, c['category'], esc(cat['name']), esc(c['code']),
         esc(cat['name']), (' · ' + esc(sub_name)) if sub_name else '', esc(kicker_meta),
         esc(c['title_zh'] or c['title_en']), esc(c['title_en'] or ''),
         esc(c['summary'] or ''), ''.join(badges), official_links_html(c), meta_html,
         ''.join(sections), ''.join(pager), footer())

    title = '%s（%s）· NVIDIA DLI 课程地图' % (c['title_zh'] or c['title_en'], c['code'])
    desc = c['summary'] or '%s %s' % (c['title_zh'], c['title_en'])
    return page_shell(title, desc, body, '../', '--cat:%s' % cat['color'])


def build_readme(data, extras, lp):
    stats = data['stats']
    extra_total = len(extras['courses'])
    cert_total = sum(
        len(path.get('subs', []))
        for group in lp['groups'] if group['id'] == 'certification'
        for path in group['paths'])
    cert_levels = {
        path['name']: len(path.get('subs', []))
        for group in lp['groups'] if group['id'] == 'certification'
        for path in group['paths']}
    training_total = sum(
        len(group['paths']) for group in lp['groups'] if group['id'] != 'certification')
    return r"""# NVIDIA DLI 课程地图

把 NVIDIA 深度学习培训中心（DLI）的课程整理成静态站点：%d 门官方目录课程、%d 项 DLI 认证与 %d 条培训路径、%d 个课程分类，每门课程一个独立详情页；另附 %d 门目录外课程。

## 结构

- `index.html` — 首页：DLI 学习路径、课程分类导航、搜索筛选、全部课程、选课路线、目录外课程（按类型子标签切换）、数据说明，并可导出课程清单 Excel
- `data/learning_paths.json` — NVIDIA 官网认证学习路径（助理级 / 专业级）与按主题划分的培训路径、课程编号清单及 Academy 官方外链，DLI 课程构建时映射到本站课程详情页
- `data/cert_details.json` — 15 项认证的中文详情（英文名释义 / 考试时长 / 价格 / 题量 / 语言 / 建议基础 / 适合人群 / 考点权重与逐考点知识范围 / 推荐培训与延伸阅读链接 / 有效期），整理摘译自 NVIDIA 官方英文认证页；首页点击路径名称或认证价格按钮弹出可拖拽详情面板
- `courses/<code>.html` — 课程详情页（课程介绍 / 学习目标 / 主题 / 大纲 / 先修要求 / 版本与官方链接 / 来源说明），官方目录课程与目录外课程各有一页；页头附 NVIDIA 官方课程页链接（简中 / 英文 / 繁体）
- `downloads/nv-dli-courses.xlsx` — 课程清单 Excel：分类、简介、本站详情页与 NVIDIA 官方页双链接
- `downloads/nvidia-training-course-catalog.pdf` — NVIDIA 官方培训课程目录（2026 年 10 月，英文，23 页；页面不再挂链接，仅作存档与译文依据）
- `downloads/nvidia-training-course-catalog-zh.pdf` — 上述课程目录的中文译本（24 页，89 个条目全译，含译注；以英文原版为准）
- `downloads/nvidia-training-system-overview-zh.pdf` — 课程体系解读（DLI 与 Academy 的背景与课程类型对比、官方课程目录分类与平台对应、15 条认证路径按备考课程平台分类；2026-12 整理）
- `data/courses.json` — 官方目录课程数据（由 `tools/build_data.py` 从官方数据构建）
- `data/extra_courses.json` — 目录外课程数据（%d 门，含官方中文与英文摘译说明）
- `data/extra_details.json` — 目录外课程中文正文（课程介绍、目标、主题、大纲、先修要求）
- `tools/extra_meta.json`、`tools/extra_cache/` — 目录外课程的官方 API 元数据快照
- `tools/` — 数据抓取、解析与站点生成脚本
- `assets/site.css`、`assets/site.js` — 样式与交互（主题切换、搜索筛选、目录高亮、目录外类型切换、可拖拽认证详情面板）
- `exam.html` — 在线做题页（练习模式）：1874 题全中文，即时判分 / 解析 / 收藏 / 错题本 / 进度 / 筛选搜索
- `assets/exam.css`、`assets/exam.js` — 做题页样式（暖纸 + NVIDIA 绿）与原生 JS 练习引擎（localStorage 持久化）
- `data/exam.json` — 题库完整数据（1874 题，单文件）；`data/exam_index.json` + `data/exam/<cert>.json` — 按认证拆分的懒加载版本（做题页实际加载）
- `tools/build_exam.py` — 从 `D:\exam\NV-AI应用考题库\中文分类题库` 构建做题数据（可用 `NV_BANK` 环境变量或首个参数覆盖题库路径）

## 本地预览

```bash
python -m http.server 8000
# 打开 http://localhost:8000/
```

## 重新构建

```bash
python tools/build_data.py   # 需要 tools/cache/ 中的官方 API 缓存
python tools/build_site.py
python tools/build_excel.py  # 重新生成 downloads/nv-dli-courses.xlsx
python tools/build_exam.py   # 重新生成 data/exam.json + data/exam/*.json（需访问题库源目录）
```

## 在线做题（练习模式）

`exam.html`（线上 `/NV-courses/exam.html`）从首页顶部导航「在线做题」与 hero 快捷链接进入。首版为**练习模式**：

- 单选即点即判、多选「提交本题」后判分；答对绿、答错红并高亮正确项；有解析则展示，无解析显示「本题暂无解析，正确答案已高亮」（不编造）。
- 开放题「显示参考要点」后自评「已掌握 / 待复习」，待复习自动入错题本。
- 收藏 ★、错题本（答错自动收入、重答正确自动移出）、题号导航网格、总进度与正确率、上一题 / 下一题。
- 筛选：级别 / 认证 / 主题（12 类）/ 题型 + 关键词搜索（`/` 聚焦、`Esc` 清空）；快捷键 `1–5` 选项、`←/→` 翻题、`Enter` 提交、`B` 收藏。
- 进度 / 收藏 / 错题本存于浏览器 localStorage，刷新后保留；支持深色模式与移动端布局。
- **限时模拟考模式留待后续**。

题库源为社区回忆·模拟题（非官方），中文翻译与解析回填脚本见题库工程 `D:\exam\NV-AI应用考题库`（`extract_remaining.py` / `assemble_remaining.py` / `backfill_align.py` / `backfill_insert.py` / `verify_zh.py`）。页面顶部常驻免责声明：仅供学习参考，不代表 NVIDIA 官方考题，版权归原作者/来源站点所有。

## 部署

GitHub Pages：Settings → Pages → Build and deployment → Deploy from a branch → `main` / `(root)`。

## 内容说明

- 官方中文：%d 门课程直接整理官方简体中文内容
- 英文摘译：%d 门仅有英文官方页的课程由本站摘译并标注
- 页面待完善：2 门官方页面仍为占位内容
- 已下架：1 门课程保留存档页
- 版本合并：%d 组讲师工作坊（C-）与在线自主（S-）合并为一页对比
- 目录外课程：%d 门课程未列入官方目录、不进站内搜索索引，仅直链可达，单独列于选课路线之后；每门课程均有站内中文详情页（官方中文或英文摘译）
- DLI 学习路径：%d 项认证（助理级 %d、专业级 %d）与 %d 条按主题划分的培训路径；DLI 课程链接至本站详情页，Academy 课程直链官网，官网有但本站未收录的课程会在路径行标注

本站为非官方课程导览，课程版权归 NVIDIA 所有；价格、时长与证书以官方页面为准。
""" % (stats['courses'], cert_total, training_total, stats['categories'], extra_total, extra_total,
       stats['with_official_zh'], stats['translated'], stats['merged_pairs'], extra_total,
       cert_total, cert_levels.get('助理级认证', 0), cert_levels.get('专业级认证', 0),
       training_total)


def main():
    data = load()
    extras = load_extra()
    lp = load_learning_paths()
    extra_details = load_extra_details()
    extra_meta = load_extra_meta()
    meta_by_code = extra_meta_map(extra_meta)
    data['layout'] = data.get('layout') or []
    cats, order, by_code = build_order(data)
    courses = {c['code']: c for c in data['courses']}

    index_html = build_index(data, cats, order, by_code, extras, lp)
    with open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(index_html)

    out_dir = os.path.join(ROOT, 'courses')
    os.makedirs(out_dir, exist_ok=True)
    ordered = [courses[code] for code in order if code in courses]
    seen = {c['code'] for c in ordered}
    ordered += [c for c in data['courses'] if c['code'] not in seen]

    for i, c in enumerate(ordered):
        prev_c = ordered[i - 1] if i > 0 else None
        next_c = ordered[i + 1] if i + 1 < len(ordered) else None
        html_text = build_detail(c, data, cats, prev_c, next_c)
        with open(os.path.join(out_dir, c['slug'] + '.html'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(html_text)

    extra_list = extras['courses']
    for i, c in enumerate(extra_list):
        detail = extra_details.get(c['codes'][0])
        if not detail:
            raise SystemExit('missing extra detail: %s' % c['codes'][0])
        prev_c = extra_list[i - 1] if i > 0 else None
        next_c = extra_list[i + 1] if i + 1 < len(extra_list) else None
        html_text = build_extra_detail(c, detail, extras, meta_by_code, prev_c, next_c)
        with open(os.path.join(out_dir, extra_slug(c) + '.html'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(html_text)

    with open(os.path.join(ROOT, '.nojekyll'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('')
    with open(os.path.join(ROOT, 'README.md'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(build_readme(data, extras, lp))

    print('index.html + %d course pages + %d extra pages generated'
          % (len(ordered), len(extra_list)))


if __name__ == '__main__':
    main()
