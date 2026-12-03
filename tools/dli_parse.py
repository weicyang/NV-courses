"""Parse NVIDIA DLI course_metadata overview HTML into clean structured content."""
import re
from html.parser import HTMLParser
from html import escape

ALLOWED = {'a', 'strong', 'b', 'em', 'i', 'u', 'br', 'code', 'ul', 'ol', 'li',
           'p', 'h2', 'h3', 'h4', 'table', 'thead', 'tbody', 'tr', 'td', 'th',
           'blockquote', 'sub', 'sup'}
VOID = {'br'}
DROP = {'style', 'script', 'img', 'iframe', 'svg', 'video', 'audio',
        'noscript', 'form', 'button', 'input', 'select', 'textarea'}
SKIP_SELF = {'img', 'br', 'input'}

SECTION_MAP = [
    ('about this course', 'about'),
    ('about', 'about'),
    ('overview', 'about'),
    ('objectives', 'objectives'),
    ('topics', 'topics'),
    ('outline', 'outline'),
    ('prerequisites', 'prerequisites'),
]

HEAD_KEYS = [
    (('课程介绍', '课程简介', '本课程简介', '课程概述', 'about this course', 'course overview', 'overview'), 'about'),
    (('学习目标', '您将能够', 'learning objectives', 'learning outcomes', 'objectives', 'what you will learn'), 'objectives'),
    (('课程主题', '涵盖主题', 'topics'), 'topics'),
    (('课程大纲', '课程安排', 'course outline', 'agenda'), 'outline'),
    (('先修知识', '先修要求', '预备知识', 'prerequisites', 'requirements', 'recommended pre-work'), 'prerequisites'),
    (('培训详情', '课程详情', '课程模式'), 'details'),
]

MARKETING = ['常用链接', '报名 NVIDIA AI 培训班', '免费领取课程', '更多中文课程',
             'DLI 小助手', '遇到问题', '下载完整课程大纲', '查看全部课程', '查看更多 NVIDIA',
             '购买此课', '中文官网首页', '更多实践培训', '如需通过 NVIDIA 深度学习培训中心',
             '更多课程', '相关培训', '推荐课程',
             'Contact us for pricing', 'Download workshop datasheet']

DETAIL_LABELS = ('课程时长', '价格', '企业专属培训', '预备知识', '先修知识', '先修要求',
                 '课程涵盖的技术', '涉及的', '课程测评问题类型', '培训证书', '硬件要求',
                 '课程语言', '课程模式', '课程详情', '课程团队')


class Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0
        self.p_open = False

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in DROP:
            if t not in SKIP_SELF:
                self.skip += 1
            return
        if self.skip:
            return
        if t in ALLOWED:
            if t in ('p', 'ul', 'ol', 'h2', 'h3', 'h4', 'table', 'blockquote') and self.p_open:
                self.out.append('</p>')
                self.p_open = False
            if t == 'a':
                href = dict(attrs).get('href', '')
                if href.startswith(('http://', 'https://')):
                    self.out.append('<a href="%s" target="_blank" rel="noopener">' % escape(href, quote=True))
                else:
                    self.out.append('<a>')
            else:
                self.out.append('<%s>' % t)
            if t == 'p':
                self.p_open = True

    def handle_startendtag(self, tag, attrs):
        if tag.lower() == 'br':
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in DROP:
            if t not in SKIP_SELF and self.skip > 0:
                self.skip -= 1
            return
        if self.skip:
            return
        if t in ALLOWED and t not in VOID:
            self.out.append('</%s>' % t)
            if t == 'p':
                self.p_open = False

    def handle_data(self, data):
        if not self.skip:
            self.out.append(escape(data, quote=False))

    def close(self):
        super().close()
        if self.p_open:
            self.out.append('</p>')
            self.p_open = False


def sanitize(html):
    if not html:
        return ''
    s = Sanitizer()
    s.feed(html)
    s.close()
    out = ''.join(s.out)
    out = re.sub(r'<a></a>', '', out)
    out = re.sub(r'\s+', ' ', out)
    out = re.sub(r'>\s+<', '><', out)
    return out.strip()


def strip_tags(html):
    s = Sanitizer()
    s.feed(html or '')
    s.close()
    txt = ''.join(s.out)
    txt = re.sub(r'<[^>]+>', '', txt)
    txt = txt.replace('&gt;', '>').replace('&lt;', '<').replace('&amp;', '&')
    return re.sub(r'\s+', ' ', txt).strip()


def _norm_head(text):
    t = strip_tags(text).lower()
    t = re.sub(r'[\s:：、，,。.]+', '', t)
    return t


def _head_key(text):
    n = _norm_head(text)
    if not n:
        return None
    for needles, key in HEAD_KEYS:
        for needle in needles:
            nn = _norm_head(needle)
            if n == nn or (len(nn) >= 4 and nn in n):
                return key
    return None


def _split_sections(overview):
    found = []
    for m in re.finditer(r'<section[^>]*class="([^"]*)"[^>]*>(.*?)</section>', overview, re.S | re.I):
        cls = m.group(1).lower().strip()
        body = m.group(2)
        key = None
        for needle, target in SECTION_MAP:
            if needle == cls:
                key = target
                break
        if key is None:
            for needle, target in SECTION_MAP:
                if needle in cls:
                    key = target
                    break
        if key:
            found.append((key, body))
    return found


def _blocks(html):
    html = sanitize(html)
    if not html:
        return []
    html = re.sub(r'<li>\s*(?:&gt;|>)\s*', '<li>', html)
    blocks = [m.group(0) for m in re.finditer(
        r'<(p|ul|ol|h2|h3|h4|table|blockquote)>.*?</\1>', html, re.S)]
    return [b for b in blocks if strip_tags(b)]


COURSE_LINK = re.compile(r'https?://(?:learn\.nvidia\.com/courses/course-detail|'
                         r'www\.nvidia\.(?:cn|com)/training/(?:instructor-led-workshops|online|educator-programs))')


def _all_course_links(block):
    hrefs = re.findall(r'<a href="([^"]+)"', block)
    if not hrefs:
        return False
    return all(COURSE_LINK.match(h) for h in hrefs) and len(strip_tags(block)) < 600


SECTION_TITLES = ['课程介绍', '本课程简介', '课程简介', '课程概述', '学习目标', '您将能够',
                  '课程主题', '涵盖主题', '课程大纲', '课程安排', '先修知识', '先修要求', '预备知识',
                  '培训详情', '课程详情', '课程模式', 'about this course', 'overview',
                  'learning objectives', 'objectives', 'course outline', 'agenda',
                  'prerequisites', 'requirements']
SECTION_TITLES_NORM = {re.sub(r'[\s:：、，,。.]+', '', t.lower()) for t in SECTION_TITLES}


def _is_section_heading(block):
    m = re.match(r'<(h2|h3|h4)[^>]*>(.*?)</\1>$', block.strip(), re.S)
    if not m:
        return False
    return _norm_head(m.group(2)) in SECTION_TITLES_NORM


def _drop_marketing(block):
    text = strip_tags(block)
    if _is_section_heading(block):
        return False
    if any(k in text for k in MARKETING):
        return False
    if _all_course_links(block):
        return False
    return True


def _outline_from_blocks(body):
    """Outline sections that are plain lists instead of agenda tables."""
    out = []
    part = ''
    for b in _blocks(body):
        if not _drop_marketing(b):
            continue
        if b.startswith(('<ul', '<ol')):
            items = [strip_tags(li) for li in re.findall(r'<li>(.*?)</li>', b, re.S | re.I)]
            items = [x for x in items if x]
            if items:
                out.append({'part': part, 'time': '', 'items': items})
                part = ''
        else:
            text = strip_tags(b)
            if text:
                part = text.rstrip('：: ').strip()
    return out


def _parse_outline(html):
    sanitized = sanitize(html)
    rows = re.findall(r'<tr>(.*?)</tr>', sanitized, re.S | re.I)
    out = []
    for row in rows:
        th = re.search(r'<th[^>]*>(.*?)</th>', row, re.S | re.I)
        cells = re.findall(r'<td>(.*?)</td>', row, re.S | re.I)
        if th and cells:
            left = th.group(1)
            item_cells = cells
        elif cells:
            left = cells[0]
            item_cells = cells[1:]
        else:
            continue
        left_text = strip_tags(left)
        if not left_text:
            continue
        if '学习更多 DLI' in left_text or left_text in ('下一步', 'Next Steps'):
            continue
        time = ''
        m = re.search(r'[（(]\s*([^（）()]*?(?:分钟|小时|min|minute|hour|hr)[^（）()]*?)\s*[）)]\s*$',
                      left_text, re.I)
        if m:
            time = m.group(1).strip()
            part = left_text[:m.start()].strip()
        else:
            part = left_text
        items = []
        for cell in item_cells:
            lis = [strip_tags(li) for li in re.findall(r'<li>(.*?)</li>', cell, re.S | re.I)]
            lis = [x for x in lis if x]
            if lis:
                items.extend(lis)
            else:
                p_text = strip_tags(cell)
                if p_text:
                    items.append(p_text)
        if part:
            out.append({'part': part, 'time': time, 'items': items})
    return out


def _details_parts(html):
    """Extract prerequisites / tech stack from a 'course details' block."""
    blocks = _blocks(html)
    pre, topics = [], []
    mode = None
    for b in blocks:
        text = strip_tags(b)
        head = text[:24]
        label = None
        for lab in DETAIL_LABELS:
            if lab in head[:len(lab) + 3]:
                label = lab
                break
        if label:
            if label in ('预备知识', '先修知识', '先修要求'):
                mode = 'pre'
            elif label in ('课程涵盖的技术', '涉及的'):
                mode = 'topics'
            else:
                mode = None
        if mode == 'pre':
            t = re.sub(r'^(预备知识|先修知识|先修要求)[：:]?\s*', '', text).strip()
            if t:
                pre.append('<p>%s</p>' % escape(t))
        elif mode == 'topics':
            t = re.sub(r'^(课程涵盖的技术|涉及的)[：:]?\s*', '', strip_tags(b)).strip()
            if t:
                topics.append('<p><strong>课程涵盖的技术：</strong>%s</p>' % escape(t))
    return pre, topics


def _split_objectives(blocks):
    """Leading description paragraphs before '通过学习本课程…' belong to the overview."""
    about, rest = [], []
    markers = ('通过学习本课程', '完成本课程', '学完本课程', '参加本课程', '您将能够', '学员将能够',
               'by participating', 'you will be able', 'after completing', 'learning objectives')
    saw_list = any(b.startswith(('<ul', '<ol')) for b in blocks)
    for b in blocks:
        text = strip_tags(b).lower()
        if (not rest and b.startswith('<p') and saw_list
                and not any(m.lower() in text for m in markers)):
            about.append(b)
        else:
            rest.append(b)
    return about, rest


def parse_overview(html):
    """Return dict: about[], objectives[], topics[], outline[], prerequisites[]."""
    result = {'about': [], 'objectives': [], 'topics': [], 'outline': [], 'prerequisites': []}
    if not html or not html.strip():
        return result

    sections = _split_sections(html)
    if sections:
        for key, body in sections:
            if key == 'outline':
                rows = _parse_outline(body) or _outline_from_blocks(body)
                if rows:
                    result['outline'].extend(rows)
                else:
                    result['topics'].extend(b for b in _blocks(body) if _drop_marketing(b))
            elif key == 'prerequisites':
                result['prerequisites'].extend(b for b in _blocks(body) if _drop_marketing(b))
            elif key == 'objectives':
                obj = [b for b in _blocks(body) if _drop_marketing(b)]
                pre, main = _split_objectives(obj)
                result['about'].extend(pre)
                result['objectives'].extend(main)
            else:
                result[key].extend(b for b in _blocks(body) if _drop_marketing(b))
        return result

    heads = []
    for m in re.finditer(r'<h([234])[^>]*>(.*?)</h\1>', html, re.S | re.I):
        key = _head_key(m.group(2))
        if key:
            heads.append((m.start(), m.end(), key))

    if heads:
        pre = html[:heads[0][0]]
        result['about'].extend(b for b in _blocks(pre) if _drop_marketing(b))
        for idx, (start, end, key) in enumerate(heads):
            body = html[end:heads[idx + 1][0] if idx + 1 < len(heads) else len(html)]
            if key == 'outline':
                rows = _parse_outline(body) or _outline_from_blocks(body)
                if rows:
                    result['outline'].extend(rows)
                else:
                    result['topics'].extend(b for b in _blocks(body) if _drop_marketing(b))
            elif key == 'details':
                pre_blocks, tech_blocks = _details_parts(body)
                result['prerequisites'].extend(pre_blocks)
                result['topics'].extend(tech_blocks)
            elif key == 'prerequisites':
                result['prerequisites'].extend(b for b in _blocks(body) if _drop_marketing(b))
            elif key == 'objectives':
                obj = [b for b in _blocks(body) if _drop_marketing(b)]
                pre, main = _split_objectives(obj)
                result['about'].extend(pre)
                result['objectives'].extend(main)
            else:
                result[key].extend(b for b in _blocks(body) if _drop_marketing(b))
        return result

    result['about'].extend(b for b in _blocks(html) if _drop_marketing(b))
    return result


def content_empty(c):
    return not any([c.get('about'), c.get('objectives'), c.get('topics'),
                    c.get('outline'), c.get('prerequisites')])
