"""Build data/courses.json from the curated course list + official DLI metadata."""
import json, os, re, io, urllib.parse
from dli_parse import parse_overview, content_empty, strip_tags

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
CACHE = os.path.join(TOOLS, 'cache')

CANON = {
    'C-FX-09': ['S-FX-26'],
    'C-FX-15': ['S-FX-15'],
    'C-FX-25': ['S-FX-41'],
    'C-FX-26': ['S-FX-44'],
    'C-FX-01': ['S-FX-01'],
    'C-FX-08': ['S-FX-14'],
    'C-AC-01': ['S-AC-04'],
    'C-AC-02': ['S-AC-10'],
    'C-FX-11': ['S-FX-12'],
    'C-FX-17': ['S-FX-42'],
    'C-RX-02': ['S-RX-02'],
}

VERSION = {
    'S-FX-39': 'V1', 'C-FX-30': 'V1', 'C-FX-09': 'V2', 'S-FX-26': 'V1', 'C-FX-11': 'V1', 'S-FX-12': 'V2',
    'S-FX-42': 'V1', 'S-RX-02': 'V2',
    'C-FX-15': 'V1', 'S-FX-15': 'V1', 'S-FX-19': 'V1', 'S-FX-32': 'V1', 'S-FX-45': 'V1',
    'S-FX-40': 'V1', 'C-FX-25': 'V1', 'S-FX-41': 'V1', 'S-FX-43': 'V1', 'C-FX-26': 'V2',
    'S-FX-44': 'V1', 'S-FX-24': 'V1', 'C-FX-31': 'V1', 'C-FX-27': 'V1', 'C-MF-03': 'V1',
    'C-FX-29': 'V1', 'C-FX-18': 'V1', 'C-FX-17': 'V1', 'S-FX-34': 'V1', 'C-FX-08': 'V1', 'S-FX-14': 'V1',
    'S-FX-01': 'V1', 'C-RX-02': 'V2', 'C-FX-01': 'V3', 'S-IV-01': 'V1', 'C-FX-06': 'V2',
    'C-MF-01': 'V2', 'C-TC-01': 'V1', 'C-FX-03': 'V3', 'C-FX-07': 'V2', 'C-MF-02': 'V1',
    'T-DS-02': 'V1', 'C-MG-01': 'V3', 'S-OV-35': 'V1', 'C-OV-07': 'V1', 'C-OV-05': 'V1',
    'S-OV-37': 'V1', 'S-OV-39': 'V1', 'S-OV-41': 'V1', 'S-OV-57': 'V1', 'S-OV-15': 'V1',
    'S-OV-55': 'V1', 'S-OV-13': 'V1', 'S-OV-16': 'V1', 'S-OV-53': 'V1', 'S-OV-11': 'V1',
    'C-AC-01': 'V2', 'S-AC-04': 'V2', 'C-AC-02': 'V2', 'S-AC-10': 'V1', 'S-AC-03': 'V2',
    'S-AC-13': 'V1', 'S-AC-14': 'V1', 'C-DS-02': 'V2', 'C-DS-04': 'V1', 'S-NP-04': 'V1',
    'S-NP-03': 'V1', 'C-NP-01': 'V1', 'EDU-F-NT-00': 'V1',
}

CATS = [
    {
        'id': 'ai-app', 'name': 'AI 应用开发', 'color': '#4338ca',
        'desc': '围绕大语言模型构建应用：LLM 应用基础、提示工程、RAG 检索、Agent 智能体与多模态。',
        'subs': [
            {'id': 'app-basic', 'name': '应用基础与 Prompt', 'desc': '从模型生命周期到提示工程，建立 LLM 应用开发的起点。'},
            {'id': 'rag', 'name': 'RAG 与检索', 'desc': '从 RAG 智能体到生产部署与检索评估，覆盖检索增强生成全链路。'},
            {'id': 'agent', 'name': 'Agent 智能体', 'desc': '代理式 AI 架构、多智能体工作流、深度研究智能体与智能体安全。'},
            {'id': 'multimodal', 'name': '多模态与生成式', 'desc': '多模态智能体与扩散模型，连接文本、图像和视频生成。'},
        ],
    },
    {'id': 'inference', 'name': '推理与部署', 'color': '#c2410c',
     'desc': '模型压缩、推理优化与规模化部署，让模型在真实业务里跑得动、跑得起。'},
    {'id': 'training', 'name': '训练与微调', 'color': '#0f766e',
     'desc': '从深度学习基础到 Transformer、模型并行、多 GPU 训练与知识注入、轻量定制。'},
    {'id': 'cuda', 'name': '算子与加速计算', 'color': '#1d4ed8',
     'desc': 'CUDA C++ / Python 编程与 Nsight 性能剖析，掌握 GPU 加速的底层能力。'},
    {'id': 'robotics', 'name': '机器人与物理 AI', 'color': '#6d28d9',
     'desc': 'Isaac 机器人开发、运动数据生成、软件在环测试，以及 Cosmos 世界模型。'},
    {'id': 'omniverse', 'name': '3D 仿真与数字孪生', 'color': '#0e7490',
     'desc': 'OpenUSD 与 Omniverse Kit：构建、扩展和运营数字孪生与 3D 应用。'},
    {'id': 'industry', 'name': '行业 AI 应用', 'color': '#b45309',
     'desc': '工业检测、预测性维护、异常检测、Jetson 边缘 AI 与实时视频分析。'},
    {'id': 'data', 'name': '数据科学', 'color': '#15803d',
     'desc': '用 RAPIDS 在 GPU 上加速数据处理与端到端数据科学工作流。'},
    {'id': 'infra', 'name': '基础设施与网络', 'color': '#475569',
     'desc': 'AI 数据中心、拥塞控制与 DOCA 网络加速，支撑大规模 AI 工厂。'},
]

LAYOUT = [
    ('ai-app', 'app-basic', ['C-FX-30', 'C-FX-09', 'C-FX-11']),
    ('ai-app', 'rag', ['C-FX-15', 'S-FX-19', 'S-FX-32', 'S-FX-45', 'C-FX-18']),
    ('ai-app', 'agent', ['S-FX-39', 'C-FX-25', 'S-FX-40', 'S-FX-43', 'C-FX-29', 'C-MF-03']),
    ('ai-app', 'multimodal', ['C-FX-17', 'C-FX-08']),
    ('inference', None, ['C-FX-27', 'S-FX-24', 'C-FX-06']),
    ('training', None, ['C-FX-01', 'C-FX-03', 'C-FX-07', 'C-MG-01', 'C-FX-26', 'C-FX-31', 'S-FX-34']),
    ('cuda', None, ['C-AC-01', 'C-AC-02', 'S-AC-03', 'S-AC-13', 'S-AC-14']),
    ('robotics', None, ['S-OV-35', 'C-OV-07', 'C-OV-05', 'S-OV-37', 'S-OV-39', 'S-OV-41', 'S-OV-57']),
    ('omniverse', None, ['S-OV-15', 'S-OV-55', 'S-OV-13', 'S-OV-16', 'S-OV-53', 'S-OV-11']),
    ('industry', None, ['C-MF-01', 'C-MF-02', 'C-TC-01', 'C-RX-02', 'S-IV-01', 'T-DS-02']),
    ('data', None, ['C-DS-02', 'C-DS-04']),
    ('infra', None, ['S-NP-04', 'S-NP-03', 'C-NP-01', 'EDU-F-NT-00']),
]

TITLE_EN = {
    'C-FX-18': 'Deploying RAG Pipelines for Production at Scale',
    'C-MF-03': 'Building Observable and Scalable Multi-Agent Workflows',
    'C-FX-29': 'Developing Secure AI Agents with LLMs',
    'S-OV-35': "A Beginner's Guide to Autonomous Robots",
    'EDU-F-NT-00': 'Introduction to Networking',
}

# Manual Chinese titles for courses without a Chinese official title in metadata.
TITLE_ZH = {
    'C-FX-18': '在生产环境大规模部署 RAG 工作流',
    'C-FX-31': '开放模型实战手册：为生产定制 Nemotron',
    'C-MF-03': '构建可观测、可扩展的多智能体工作流',
    'C-FX-29': '使用 LLM 开发安全的 AI 智能体',
    'C-FX-06': '构建对话式 AI 应用',
    'C-TC-01': 'AI 在异常检测中的应用',
    'C-MF-02': 'AI 在预测性维护中的应用',
    'S-OV-41': '用 NVIDIA GPU 加速库与 AI 模型加速 ROS 2 工作负载',
    'S-OV-55': 'OpenUSD 系统课：从基础到应用概念',
    'S-OV-13': '扩展 Omniverse Kit 应用构建数字孪生',
    'S-OV-16': '用 Python 创建 Omniverse 扩展',
    'S-OV-53': '基于 DGX Cloud 为 Omniverse 构建 AI 材质生成',
    'S-OV-11': 'Omniverse 开发入门',
    'S-AC-03': '用 Nsight 性能剖析工具优化 CUDA 机器学习代码',
    'S-AC-13': 'Nsight Analysis System：编写自定义 Python 分析脚本',
    'S-AC-14': '找到瓶颈：用 Nsight Systems 优化 AI 流水线',
    'C-DS-04': '用高效工作流提升数据科学成果',
    'EDU-F-NT-00': '网络入门',
    'S-OV-35': '自主机器人入门',
    'S-FX-44': '为大语言模型添加新知识（自主版）',
    'T-DS-02': '使用 Morpheus 检测敏感信息',
    'S-NP-04': 'AI 基础架构与运维基础',
    'S-NP-03': '拥塞控制入门',
    'C-NP-01': '构建基于 DOCA 的拥塞控制算法优化 AI 工作负载',
    'C-OV-07': '使用 NVIDIA Isaac 模拟、训练、验证和部署端到端机器人开发工作流',
    'C-RX-02': '使用 Jetson Nano 开发 AI 应用',
    'S-IV-01': '构建实时视频 AI 应用',
    'S-FX-01': '深度学习新手入门',
    'S-FX-14': '生成式 AI —— 扩散模型基础',
    'S-FX-12': '开发基于提示工程的大语言模型（LLM）应用',
    'S-FX-42': '利用多模态模型搭建 AI 智能体',
    'S-RX-02': '使用 Jetson Nano 开发 AI 应用',
}

LEVEL_MAP = {
    'Technical - Beginner': '初级', 'Technical - Intermediate': '中级',
    'Technical - Advanced': '高级', 'General Interest': '科普',
}
STATUS_MAP = [
    ('在售', 'ok', '在售'), ('即将下架', 'leaving', '即将下架'),
    ('非公开目录', 'hidden', '非公开目录'), ('已下架', 'retired', '已下架'),
    ('未开课', 'soon', '即将上线'),
]
STATUS_RANK = {'ok': 0, 'soon': 1, 'leaving': 2, 'hidden': 3, 'retired': 4}


def safe(cid):
    return re.sub(r'[^A-Za-z0-9._-]+', '_', cid)


def course_id(code, lang='en'):
    if code == 'EDU-F-NT-00':
        base = 'course-v1:EDU+EDU-F-NT-00+' + VERSION[code]
    else:
        base = 'course-v1:DLI+%s+%s' % (code, VERSION[code])
    return base + ('-ZH' if lang == 'zh' else '')


def load_meta(code, lang='en'):
    fn = os.path.join(CACHE, safe(course_id(code, lang)) + '.json')
    if not os.path.exists(fn):
        return None
    d = json.load(open(fn, encoding='utf-8'))
    return d['data'] if d.get('ok') else None


def official_url(cid):
    return 'https://learn.nvidia.com/courses/course-detail?course_id=' + urllib.parse.quote(cid, safe='')


def load_search():
    index = {'en': {}, 'zh_hans': {}, 'zh_hant': {}}
    for lang, fn in (('en', 'dli_all_en.json'), ('zh', 'dli_all_zh.json')):
        data = json.load(open(os.path.join(TOOLS, fn), encoding='utf-8'))['results']
        for r in data:
            d = r['data']
            m = re.search(r'\+([A-Z]+-[A-Z]+-\d+)\+', d.get('course_id', ''))
            if not m:
                m = re.search(r'\+([A-Z]+-[A-Z]+-\d+)\+', d.get('course_id', ''))
            code = m.group(1) if m else None
            if not code:
                continue
            ed = d.get('edx_data') or {}
            lang_key = ed.get('language')
            if lang == 'en':
                index['en'][code] = d
            elif lang_key == 'zh_HANT':
                index['zh_hant'][code] = d
            else:
                index['zh_hans'][code] = d
    return index


def norm_space(s):
    return re.sub(r'\s+', ' ', (s or '')).strip()


def parse_langs(raw):
    raw = raw or ''
    out = []
    if 'EN' in raw:
        out.append('EN')
    if '简' in raw:
        out.append('简中')
    if '繁' in raw:
        out.append('繁中')
    if '日' in raw:
        out.append('日')
    return out


def parse_price(raw):
    raw = raw or ''
    m = re.search(r'US\$\s*(\d+)', raw)
    if m:
        return {'label': 'US$%s' % m.group(1), 'type': 'paid', 'amount': int(m.group(1))}
    if '免费' in raw:
        return {'label': '免费', 'type': 'free', 'amount': 0}
    if '询价' in raw:
        return {'label': '询价', 'type': 'quote', 'amount': None}
    return {'label': '—', 'type': 'unknown', 'amount': None}


def parse_status(raw):
    for needle, key, label in STATUS_MAP:
        if needle in (raw or ''):
            return {'key': key, 'label': label, 'note': norm_space(raw)}
    return {'key': 'ok', 'label': '在售', 'note': norm_space(raw)}


def parse_hours(raw):
    m = re.search(r'([\d.]+)\s*h', raw or '')
    if m:
        return '%s 小时' % m.group(1).rstrip('.')
    m = re.search(r'([\d.]+)\s*(?:小时|分钟)', raw or '')
    if m:
        return m.group(0)
    return '—'


def zh_title_from_search(search, code):
    d = search['zh_hans'].get(code)
    if d:
        ed = d.get('edx_data') or {}
        t = ed.get('title') or d.get('name')
        if t:
            return norm_space(t)
    return None


def en_title_from_search(search, code):
    d = search['en'].get(code)
    if d:
        t = d.get('name') or (d.get('edx_data') or {}).get('title')
        if t:
            return norm_space(t)
    return None


def main():
    rows = json.load(open(os.path.join(TOOLS, 'source_rows.json'), encoding='utf-8'))
    overrides = json.load(open(os.path.join(ROOT, 'data', 'zh_overrides.json'), encoding='utf-8'))
    search = load_search()

    by_code = {}
    for r in rows:
        tds = r['tds']
        if len(tds) < 8:
            continue
        m = re.search(r'([A-Z]+-[A-Z]+-\d+|EDU-F-NT-\d+)', tds[0])
        if not m:
            continue
        code = m.group(1)
        attrs = dict(re.findall(r'data-([a-z]+)="([^"]*)"', r['attrs']))
        item = {
            'code': code, 'attrs': attrs, 'tds': [norm_space(t) for t in tds],
            'links': r['links'],
        }
        by_code[code] = item

    groups = []
    all_codes = set()
    for cat, sub, codes in LAYOUT:
        for c in codes:
            all_codes.add(c)
            for v in CANON.get(c, []):
                all_codes.add(v)
    missing = all_codes - set(by_code)
    if missing:
        raise SystemExit('missing source rows: %s' % sorted(missing))

    for cat, sub, codes in LAYOUT:
        for canonical in codes:
            variant_codes = [canonical] + CANON.get(canonical, [])
            src = by_code[canonical]

            versions = []
            for vc in variant_codes:
                vr = by_code[vc]
                va = vr['attrs']
                vmeta_en = load_meta(vc, 'en')
                vmeta_zh = load_meta(vc, 'zh')
                vtitle_zh = (norm_space(vmeta_zh.get('title')) if vmeta_zh and vmeta_zh.get('title') else None) \
                    or zh_title_from_search(search, vc) or TITLE_ZH.get(vc) or TITLE_ZH.get(canonical)
                vtitle_en = (norm_space(vmeta_en.get('title')) if vmeta_en and vmeta_en.get('title') else None) \
                    or en_title_from_search(search, vc)
                links = {'en': None, 'zh': None, 'tw': None}
                for u in vr['links']:
                    q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
                    cid = (q.get('course_id') or [''])[0]
                    if not cid:
                        continue
                    if cid.endswith('-ZH'):
                        links['zh'] = links['zh'] or u
                    elif cid.endswith('-TW'):
                        links['tw'] = links['tw'] or u
                    else:
                        links['en'] = links['en'] or u
                # always provide canonical official urls (retired courses have none)
                if va.get('st') != 'retired':
                    base_id = course_id(vc, 'en')
                    if not links['en']:
                        links['en'] = official_url(base_id)
                    if not links['zh']:
                        links['zh'] = official_url(base_id + '-ZH')
                else:
                    links = {'en': None, 'zh': None, 'tw': None}
                versions.append({
                    'code': vc,
                    'fmt': va.get('fmt', ''),
                    'delivery': '讲师工作坊' if va.get('fmt') == 'IL' else ('在线自主' if va.get('fmt') == 'SP' else ''),
                    'hours': parse_hours(vr['tds'][2]),
                    'raw_hours': vr['tds'][2],
                    'price': parse_price(vr['tds'][4]),
                    'certificate': '能力证书' in vr['tds'][4],
                    'status': parse_status(vr['tds'][6]),
                    'languages': parse_langs(vr['tds'][5]),
                    'title_zh': vtitle_zh,
                    'title_en': vtitle_en,
                    'links': links,
                })

            primary = versions[0]
            meta_en = load_meta(canonical, 'en')
            meta_zh = load_meta(canonical, 'zh')
            if not meta_en and len(versions) > 1:
                meta_en = load_meta(variant_codes[-1], 'en')
            if not meta_zh and len(versions) > 1:
                meta_zh = load_meta(variant_codes[-1], 'zh')

            title_zh = primary['title_zh'] or TITLE_ZH.get(canonical) or src['tds'][0]
            title_en = primary['title_en'] or (meta_en.get('title') if meta_en else None) or TITLE_EN.get(canonical) or canonical

            # Content: prefer official Chinese metadata overview, else English.
            content = None
            content_source = None
            if meta_zh and len(meta_zh.get('overview') or '') >= 400:
                parsed = parse_overview(meta_zh['overview'])
                if not content_empty(parsed):
                    content = parsed
                    content_source = 'zh'
            if content is None and meta_en and len(meta_en.get('overview') or '') >= 400:
                parsed = parse_overview(meta_en['overview'])
                if not content_empty(parsed):
                    content = parsed
                    content_source = 'en'
            if content is None:
                content = {'about': [], 'objectives': [], 'topics': [], 'outline': [], 'prerequisites': []}
                content_source = 'none'

            note = None
            if canonical in overrides:
                ov = overrides[canonical]
                content = {
                    'about': ov.get('about', []),
                    'objectives': ov.get('objectives', []),
                    'topics': ov.get('topics', []),
                    'outline': ov.get('outline', []),
                    'prerequisites': ov.get('prerequisites', []),
                }
                if canonical == 'C-FX-18':
                    content_source = 'retired'
                elif canonical in ('S-OV-55', 'EDU-F-NT-00'):
                    content_source = 'placeholder'
                else:
                    content_source = 'zh_translation'
                note = ov.get('note')
            if note is None:
                if content_source == 'zh':
                    note = '课程介绍、学习目标、课程大纲与先修要求整理自 NVIDIA DLI 官方课程页（简体中文）。'
                elif content_source == 'en':
                    note = '官方课程页为英文，本站摘译。'
                else:
                    note = '暂无官方课程页内容。'

            # Summary: curated Chinese text from the source table
            summary = src['tds'][3]

            level = src['tds'][1]
            if level in ('未标注', ''):
                level = LEVEL_MAP.get((meta_en or {}).get('level'), '未标注')

            status = min((v['status']['key'] for v in versions), key=lambda k: STATUS_RANK.get(k, 9))
            status_label = {'ok': '在售', 'soon': '即将上线', 'leaving': '即将下架',
                            'hidden': '非公开目录', 'retired': '已下架'}.get(status, '在售')

            langs = []
            for v in versions:
                for l in v['languages']:
                    if l not in langs:
                        langs.append(l)

            prices = []
            for v in versions:
                p = v['price']['label']
                if p not in prices:
                    prices.append(p)

            group = {
                'code': canonical,
                'slug': canonical.lower(),
                'codes': variant_codes,
                'category': cat,
                'subcategory': sub,
                'title_zh': title_zh,
                'title_en': title_en,
                'summary': summary,
                'level': level,
                'level_official': (meta_en or {}).get('level') or '',
                'hours': primary['hours'],
                'duration_official': (meta_en or {}).get('duration') or '',
                'formats': sorted({v['delivery'] for v in versions if v['delivery']}),
                'prices': prices,
                'certificate': any(v['certificate'] for v in versions),
                'status': status,
                'status_label': status_label,
                'status_note': ' / '.join(dict.fromkeys(v['status']['note'] for v in versions if v['status']['note'])),
                'languages': langs,
                'topics': (meta_en or {}).get('topics') or [],
                'versions': versions,
                'content': content,
                'content_source': content_source,
                'source_note': note,
                'official_overview_zh': bool(meta_zh and (meta_zh.get('title') or '').strip() and canonical != 'EDU-F-NT-00'),
                'official_overview_en': bool(meta_en and (meta_en.get('overview') or '').strip()),
            }
            groups.append(group)

    # order within layout already enforced
    assert len(groups) == 56, len(groups)

    cats_out = []
    for c in CATS:
        cg = [g for g in groups if g['category'] == c['id']]
        cat = {k: c[k] for k in ('id', 'name', 'color', 'desc')}
        if 'subs' in c:
            cat['subs'] = []
            for s in c['subs']:
                cat['subs'].append({
                    'id': s['id'], 'name': s['name'], 'desc': s['desc'],
                    'courses': [g['code'] for g in cg if g['subcategory'] == s['id']],
                })
        cat['courses'] = [g['code'] for g in cg]
        cat['count'] = len(cg)
        cats_out.append(cat)

    stats = {
        'courses': len(groups),
        'categories': len(cats_out),
        'on_sale': sum(1 for g in groups if g['status'] in ('ok', 'soon')),
        'with_zh': sum(1 for g in groups if '简中' in g['languages']),
        'with_official_zh': sum(1 for g in groups if g['content_source'] == 'zh'),
        'with_official_en': sum(1 for g in groups if g['official_overview_en']),
        'translated': sum(1 for g in groups if g['content_source'] == 'zh_translation'),
        'instructor_versions': sum(1 for g in groups if any(v['fmt'] == 'IL' for v in g['versions'])),
        'self_paced_versions': sum(1 for g in groups if any(v['fmt'] == 'SP' for v in g['versions'])),
        'merged_pairs': sum(1 for g in groups if len(g['versions']) > 1),
        'generated': '2026-12-02',
    }

    out = {'stats': stats, 'categories': cats_out, 'layout': LAYOUT, 'courses': groups}
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, 'data', 'courses.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

    # diagnostics
    w = io.open(os.path.join(TOOLS, '_build_report.txt'), 'w', encoding='utf-8')
    w.write(json.dumps(stats, ensure_ascii=False, indent=1) + '\n\n')
    for g in groups:
        c = g['content']
        w.write('%-12s %-6s %-10s zh=%s en=%-3s | about=%d obj=%d top=%d out=%d pre=%d | %s\n' % (
            g['code'], g['category'], g['status'], g['content_source'],
            'Y' if g['official_overview_en'] else 'N',
            len(c['about']), len(c['objectives']), len(c['topics']),
            len(c['outline']), len(c['prerequisites']), g['title_zh']))
    w.close()
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    main()
