"""Build downloads/nv-dli-courses.xlsx from data/courses.json and data/extra_courses.json."""
import json, os, math, urllib.parse
import xlsxwriter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://weicyang.github.io/NV-courses/'
REPO = 'https://github.com/weicyang/NV-courses'
OUT = os.path.join(ROOT, 'downloads', 'nv-dli-courses.xlsx')

SOURCE_LABEL = {
    'zh': '官方中文',
    'zh_translation': '英文摘译',
    'placeholder': '页面待完善',
    'retired': '已下架',
}


def load():
    with open(os.path.join(ROOT, 'data', 'courses.json'), encoding='utf-8') as f:
        return json.load(f)


def load_extra():
    with open(os.path.join(ROOT, 'data', 'extra_courses.json'), encoding='utf-8') as f:
        return json.load(f)


def extra_official_url(code, version, zh=False):
    cid = 'course-v1:DLI+%s+%s' % (code, version)
    if zh:
        cid += '-ZH'
    return 'https://learn.nvidia.com/courses/course-detail?course_id=' + urllib.parse.quote(cid, safe='')


def ordered_courses(data):
    by_code = {c['code']: c for c in data['courses']}
    out, seen = [], set()
    for cat, sub, codes in data.get('layout') or []:
        for code in codes:
            if code in by_code and code not in seen:
                out.append(by_code[code])
                seen.add(code)
    out += [c for c in data['courses'] if c['code'] not in seen]
    return out


def official_links(c):
    links = {'zh': None, 'en': None, 'tw': None}
    for v in c['versions']:
        for key in links:
            url = (v.get('links') or {}).get(key)
            if url and not links[key]:
                links[key] = url
    return links


def main():
    data = load()
    cats = {c['id']: c for c in data['categories']}
    courses = ordered_courses(data)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)

    wb = xlsxwriter.Workbook(OUT, {'strings_to_urls': False})
    wb.set_properties({
        'title': 'NVIDIA DLI 课程清单',
        'subject': 'NVIDIA DLI 课程地图导出',
        'author': 'NV-courses',
        'comments': '数据整理自 NVIDIA DLI 官方课程目录、课程详情页与目录外课程直链',
    })

    hdr = wb.add_format({'bold': True, 'font_color': '#ffffff', 'bg_color': '#76b900',
                         'align': 'center', 'valign': 'vcenter', 'border': 1, 'border_color': '#d0d0c8',
                         'text_wrap': True, 'font_size': 10})
    cell = wb.add_format({'valign': 'top', 'border': 1, 'border_color': '#e2e0d8', 'font_size': 10})
    cell_c = wb.add_format({'valign': 'top', 'align': 'center', 'border': 1,
                            'border_color': '#e2e0d8', 'font_size': 10})
    wrap = wb.add_format({'valign': 'top', 'text_wrap': True, 'border': 1,
                          'border_color': '#e2e0d8', 'font_size': 10})
    link = wb.add_format({'valign': 'top', 'font_color': '#1155cc', 'underline': 1,
                          'border': 1, 'border_color': '#e2e0d8', 'font_size': 9})
    zebra = wb.add_format({'valign': 'top', 'border': 1, 'border_color': '#e2e0d8',
                           'font_size': 10, 'bg_color': '#f7f7f2'})
    zebra_wrap = wb.add_format({'valign': 'top', 'text_wrap': True, 'border': 1,
                                'border_color': '#e2e0d8', 'font_size': 10, 'bg_color': '#f7f7f2'})
    zebra_c = wb.add_format({'valign': 'top', 'align': 'center', 'border': 1,
                             'border_color': '#e2e0d8', 'font_size': 10, 'bg_color': '#f7f7f2'})

    ws = wb.add_worksheet('课程清单')
    headers = ['序号', '课程编号', '课程名称（中文）', '课程名称（英文）', '一级分类', '二级分类',
               '级别', '形式', '时长', '价格', '状态', '语言', '内容来源', '课程简介',
               'GitHub 详情页', 'NVIDIA 官方页（简中）', 'NVIDIA 官方页（英文）',
               'NVIDIA 官方页（繁体）', '版本']
    widths = [6, 16, 34, 46, 16, 16, 10, 16, 9, 14, 10, 12, 12, 62, 46, 46, 46, 46, 26]
    for i, (h, w) in enumerate(zip(headers, widths)):
        ws.write(0, i, h, hdr)
        ws.set_column(i, i, w)
    ws.set_row(0, 30)
    ws.freeze_panes(1, 0)
    ws.autofilter(0, 0, len(courses), len(headers) - 1)

    for n, c in enumerate(courses, start=1):
        cat = cats.get(c['category'], {})
        sub = next((s['name'] for s in (cat.get('subs') or []) if s['id'] == c['subcategory']), '')
        off = official_links(c)
        versions = ' / '.join(
            '%s（%s%s）' % (v['code'], v['delivery'],
                           (' · ' + v['title_zh']) if v.get('title_zh') and v['title_zh'] != c['title_zh'] else '')
            for v in c['versions'])
        row = n
        odd = n % 2 == 0
        fmt = lambda f: f
        body = zebra if odd else cell
        bodyw = zebra_wrap if odd else wrap
        bodyc = zebra_c if odd else cell_c
        ws.write_number(row, 0, n, bodyc)
        ws.write_string(row, 1, c['code'], bodyc)
        ws.write_string(row, 2, c['title_zh'] or '', bodyw)
        ws.write_string(row, 3, c['title_en'] or '', bodyw)
        ws.write_string(row, 4, cat.get('name') or '', body)
        ws.write_string(row, 5, sub, body)
        ws.write_string(row, 6, c['level'], bodyc)
        ws.write_string(row, 7, ' / '.join(c['formats']), body)
        ws.write_string(row, 8, c['hours'], bodyc)
        ws.write_string(row, 9, ' / '.join(c['prices']), bodyc)
        ws.write_string(row, 10, c['status_label'], bodyc)
        ws.write_string(row, 11, ' / '.join(c['languages']), bodyc)
        ws.write_string(row, 12, SOURCE_LABEL.get(c['content_source'], '官方内容'), bodyc)
        ws.write_string(row, 13, c['summary'] or '', bodyw)
        ws.write_url(row, 14, SITE + 'courses/%s.html' % c['slug'], link,
                     string='本站详情页')
        for col, key in ((15, 'zh'), (16, 'en'), (17, 'tw')):
            if off[key]:
                ws.write_url(row, col, off[key], link, string=off[key])
            else:
                ws.write_string(row, col, '—', bodyc)
        ws.write_string(row, 18, versions, bodyw)
        summary_len = len(c['summary'] or '')
        lines = max(1, math.ceil(summary_len / 30))
        ws.set_row(row, min(90, max(30, 15 * lines + 6)))

    # ---------- 目录外课程 ----------
    extra = load_extra()
    ecs = extra['courses']
    tname = {t['id']: t['name'] for t in extra['types']}
    torder = {t['id']: i for i, t in enumerate(extra['types'])}
    ecs = sorted(ecs, key=lambda c: torder.get(c['type'], 99))

    wsx = wb.add_worksheet('目录外课程')
    hx = ['序号', '课程编号', '课程名称（中文）', '课程名称（英文）', '分类', '形式', '时长', '语言',
          '内容来源', '课程简介', '有效期至', '本站详情页', 'NVIDIA 官方页（简中）', 'NVIDIA 官方页（英文）']
    wx = [6, 18, 34, 46, 16, 14, 9, 12, 12, 62, 12, 46, 46, 46]
    for i, (h, w) in enumerate(zip(hx, wx)):
        wsx.write(0, i, h, hdr)
        wsx.set_column(i, i, w)
    wsx.set_row(0, 30)
    wsx.freeze_panes(1, 0)
    wsx.autofilter(0, 0, len(ecs), len(hx) - 1)

    for n, c in enumerate(ecs, start=1):
        odd = n % 2 == 0
        body = zebra if odd else cell
        bodyw = zebra_wrap if odd else wrap
        bodyc = zebra_c if odd else cell_c
        has_zh = c['lang'] == 'zh'
        wsx.write_number(n, 0, n, bodyc)
        wsx.write_string(n, 1, ' / '.join(c['codes']), bodyc)
        wsx.write_string(n, 2, c['title_zh'] or '', bodyw)
        wsx.write_string(n, 3, c['title_en'] or '', bodyw)
        wsx.write_string(n, 4, tname.get(c['type'], c['type']), body)
        wsx.write_string(n, 5, c.get('format') or '', bodyc)
        wsx.write_string(n, 6, c.get('hours') or '', bodyc)
        wsx.write_string(n, 7, '简中 / EN' if has_zh else 'EN', bodyc)
        wsx.write_string(n, 8, '官方中文' if has_zh else '英文摘译', bodyc)
        wsx.write_string(n, 9, c.get('summary') or '', bodyw)
        wsx.write_string(n, 10, c.get('end') or '—', bodyc)
        wsx.write_url(n, 11, SITE + 'courses/%s.html' % c['codes'][0].lower(), link, string='本站详情页')
        if has_zh:
            wsx.write_url(n, 12, extra_official_url(c['codes'][0], c['version'], zh=True), link,
                          string=extra_official_url(c['codes'][0], c['version'], zh=True))
        else:
            wsx.write_string(n, 12, '—', bodyc)
        en_url = extra_official_url(c['codes'][0], c['version'])
        wsx.write_url(n, 13, en_url, link, string=en_url)
        summary_len = len(c.get('summary') or '')
        lines = max(1, math.ceil(summary_len / 32))
        wsx.set_row(n, min(60, max(24, 15 * lines + 6)))

    # ---------- 分类汇总 ----------
    ws2 = wb.add_worksheet('分类汇总')
    h2 = ['一级分类', '课程数', '在售', '即将下架', '非公开目录', '已下架', '官方中文', '英文摘译']
    w2 = [22, 10, 10, 12, 14, 10, 12, 12]
    for i, (h, w) in enumerate(zip(h2, w2)):
        ws2.write(0, i, h, hdr)
        ws2.set_column(i, i, w)
    ws2.set_row(0, 26)
    ws2.freeze_panes(1, 0)
    r = 1
    totals = [0] * 7
    for cat in data['categories']:
        cc = [x for x in courses if x['category'] == cat['id']]
        vals = [len(cc),
                sum(1 for x in cc if x['status'] == 'ok'),
                sum(1 for x in cc if x['status'] == 'leaving'),
                sum(1 for x in cc if x['status'] == 'hidden'),
                sum(1 for x in cc if x['status'] == 'retired'),
                sum(1 for x in cc if x['content_source'] == 'zh'),
                sum(1 for x in cc if x['content_source'] == 'zh_translation')]
        totals = [a + b for a, b in zip(totals, vals)]
        ws2.write_string(r, 0, cat['name'], cell)
        for i, v in enumerate(vals, start=1):
            ws2.write_number(r, i, v, cell_c)
        r += 1
    ws2.write_string(r, 0, '合计', hdr)
    for i, v in enumerate(totals, start=1):
        ws2.write_number(r, i, v, hdr)

    # ---------- 说明 ----------
    ws3 = wb.add_worksheet('说明')
    ws3.set_column(0, 0, 18)
    ws3.set_column(1, 1, 100)
    title = wb.add_format({'bold': True, 'font_size': 14, 'font_color': '#1c1917'})
    label = wb.add_format({'bold': True, 'valign': 'top', 'font_color': '#1c1917'})
    note = wb.add_format({'valign': 'top', 'text_wrap': True, 'font_color': '#44403c'})
    ws3.write(0, 0, 'NVIDIA DLI 课程清单', title)
    rows = [
        ('整理日期', '2026-12-07'),
        ('课程数量', '%d 门官方目录课程（「课程清单」）；另有 %d 门目录外课程（「目录外课程」）' % (len(courses), len(ecs))),
        ('站点首页', SITE),
        ('GitHub 仓库', REPO),
        ('数据来源', 'NVIDIA DLI 官方课程目录、课程详情页与目录外课程直链（learn.nvidia.com / nvidia.cn/training）'),
        ('内容标注', '官方中文 = 直接整理官方简体中文页；英文摘译 = 仅英文官方页，由本站摘译；'
                 '页面待完善 = 官方页仍为占位内容；已下架 = 课程已从官方目录移除。'),
        ('目录外课程', '不在官方课程目录、仅通过课程直链可达的课程，单列于「目录外课程」工作表；'
                  '其中 18 门提供官方简中页面，其余为英文官方页并附本站中文摘译。'),
        ('链接说明', '「本站详情页」指向 GitHub Pages 上的课程页；「NVIDIA 官方页」为官方课程详情链接，'
                 '按简中 / 英文 / 繁体分别列出，缺失时显示 —。'),
        ('免责声明', '本站为非官方课程导览，课程版权归 NVIDIA 所有；价格、时长、证书与开课状态以官方页面为准。'),
    ]
    for i, (k, v) in enumerate(rows, start=1):
        ws3.write(i, 0, k, label)
        if v.startswith('http'):
            ws3.write_url(i, 1, v, note, string=v)
        else:
            ws3.write_string(i, 1, v, note)

    wb.close()
    print('wrote', OUT, 'courses:', len(courses), 'extra:', len(ecs))


if __name__ == '__main__':
    main()
