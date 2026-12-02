import json, os, re, time, urllib.request, urllib.parse, urllib.error, sys
from concurrent.futures import ThreadPoolExecutor

BASE = 'https://learn.learn.nvidia.com/api/ibl/v1/course_metadata?course_key='
CACHE = os.path.join(os.path.dirname(__file__), 'cache')
os.makedirs(CACHE, exist_ok=True)

def safe(cid):
    return re.sub(r'[^A-Za-z0-9._-]+', '_', cid)

def ids_for_code(code):
    """Derive EN base id and ZH id from known version numbers."""
    # version numbers per code, from official links / catalog
    V = {
        'S-FX-39':'V1','C-FX-30':'V1','C-FX-09':'V2','S-FX-26':'V1','C-FX-11':'V1',
        'C-FX-15':'V1','S-FX-15':'V1','S-FX-19':'V1','S-FX-32':'V1','S-FX-45':'V1',
        'S-FX-40':'V1','C-FX-25':'V1','S-FX-41':'V1','S-FX-43':'V1','C-FX-26':'V2',
        'S-FX-44':'V1','S-FX-24':'V1','C-FX-31':'V1','C-FX-27':'V1','C-MF-03':'V1',
        'C-FX-29':'V1','C-FX-17':'V1','S-FX-34':'V1','C-FX-08':'V1','S-FX-14':'V1',
        'S-FX-01':'V1','C-RX-02':'V2','C-FX-01':'V3','S-IV-01':'V1','C-FX-06':'V2',
        'C-MF-01':'V2','C-TC-01':'V1','C-FX-03':'V3','C-FX-07':'V2','C-MF-02':'V1',
        'T-DS-02':'V1','C-MG-01':'V3','S-OV-35':'V1','C-OV-07':'V1','C-OV-05':'V1',
        'S-OV-37':'V1','S-OV-39':'V1','S-OV-41':'V1','S-OV-57':'V1','S-OV-15':'V1',
        'S-OV-55':'V1','S-OV-13':'V1','S-OV-16':'V1','S-OV-53':'V1','S-OV-11':'V1',
        'C-AC-01':'V2','S-AC-04':'V2','C-AC-02':'V2','S-AC-10':'V1','S-AC-03':'V2',
        'S-AC-13':'V1','S-AC-14':'V1','C-DS-02':'V2','C-DS-04':'V1','S-NP-04':'V1',
        'S-NP-03':'V1','C-NP-01':'V1',
    }
    if code == 'EDU-F-NT-00':
        return 'course-v1:EDU+EDU-F-NT-00+V1'
    v = V[code]
    return 'course-v1:DLI+%s+%s' % (code, v)

def fetch(cid):
    fn = os.path.join(CACHE, safe(cid) + '.json')
    if os.path.exists(fn) and os.path.getsize(fn) > 50:
        return cid, 'cached'
    url = BASE + urllib.parse.quote(cid, safe='')
    last = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read().decode('utf-8')
            d = json.loads(raw)
            json.dump({'ok': True, 'data': d}, open(fn,'w',encoding='utf-8'), ensure_ascii=False)
            return cid, 'ok'
        except urllib.error.HTTPError as e:
            if e.code == 404:
                json.dump({'ok': False, 'status': 404}, open(fn,'w',encoding='utf-8'))
                return cid, '404'
            last = e
            time.sleep(1.5*(attempt+1))
        except Exception as e:
            last = e
            time.sleep(1.5*(attempt+1))
    return cid, 'ERR:%s' % last

codes = ['S-FX-39','C-FX-30','C-FX-09','S-FX-26','C-FX-11','C-FX-15','S-FX-15','S-FX-19','S-FX-32','S-FX-45','S-FX-40','C-FX-25','S-FX-41','S-FX-43','C-FX-26','S-FX-44','S-FX-24','C-FX-31','C-FX-27','C-FX-18','C-MF-03','C-FX-29','C-FX-17','S-FX-34','C-FX-08','S-FX-14','S-FX-01','C-RX-02','C-FX-01','S-IV-01','C-FX-06','C-MF-01','C-TC-01','C-FX-03','C-FX-07','C-MF-02','T-DS-02','C-MG-01','S-OV-35','C-OV-07','C-OV-05','S-OV-37','S-OV-39','S-OV-41','S-OV-57','S-OV-15','S-OV-55','S-OV-13','S-OV-16','S-OV-53','S-OV-11','C-AC-01','S-AC-04','C-AC-02','S-AC-10','S-AC-03','S-AC-13','S-AC-14','C-DS-02','C-DS-04','S-NP-04','S-NP-03','C-NP-01','EDU-F-NT-00']

targets = []
for c in codes:
    if c == 'C-FX-18':
        continue  # retired, no page
    base = ids_for_code(c)
    targets.append(base)
    if c != 'EDU-F-NT-00':
        targets.append(base + '-ZH')

print('targets', len(targets))
results = []
with ThreadPoolExecutor(max_workers=6) as ex:
    for cid, st in ex.map(fetch, targets):
        results.append((cid, st))

from collections import Counter
print(Counter(st.split(':')[0] for _, st in results))
for cid, st in results:
    if not st.startswith(('ok','cached','404')):
        print('FAIL', cid, st)
