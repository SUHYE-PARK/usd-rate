# Downloads every official source into raw_new/<src>, checks it is complete,
# then swaps it into raw/<src>. If a source fails, raw/<src> keeps the last good copy
# and status.json records the failure (the page shows a warning with the last good time).
# Usage: python3 -I fetch.py [src ...]   src in: dtl dmf ptnt hira ob   (default: all)
import json, os, sys, time, shutil, hashlib, urllib.request, urllib.parse, concurrent.futures as cf, zipfile, io
from datetime import datetime, timezone, timedelta

B = os.environ.get('DRUG_BASE') or '/mnt/project-files/drug-search-build'
KEY = (os.environ.get('DATAGOKR_KEY') or open('/mnt/project-files/.config/datagokr.key').read()).strip()
if '%' not in KEY: KEY = urllib.parse.quote(KEY, safe='')   # Decoding 키를 넣어도 Encoding 키와 같게 동작
KST = timezone(timedelta(hours=9))
# A run can be cut off (the machine it runs on may restart). Pages already saved in raw_new/<src> by the SAME
# run (same RUN_ID) are kept and only the missing pages are downloaded; a new run starts from empty.
RUN_ID = os.environ.get('RUN_ID') or 'manual'
def have(path):
    try: json.load(open(path)); return True
    except Exception: return False
now = lambda: datetime.now(KST).strftime('%Y.%m.%d %H:%M')
LABEL = {'dtl': '식약처 의약품 제품 허가정보', 'dmf': '식약처 원료의약품 DMF', 'ptnt': '식약처 의약품 국내 특허현황',
         'hira': '심평원 약가기준정보', 'list': '식약처 의약품 제품 허가 목록', 'pinfo': '식약처 의약품 특허정보', 'ob': 'FDA Orange Book'}
MFDS = {
    'dtl': ('https://apis.data.go.kr/1471000/DrugPrdtPrmsnInfoService08/getDrugPrdtPrmsnDtlInq08', 100),
    'dmf': ('https://apis.data.go.kr/1471000/MdcDmfInfoService02/getMdcDmfList02', 500),
    'ptnt': ('https://apis.data.go.kr/1471000/DrugDmstPtntStusService/getDrugDmstPtntStusService', 500),
    'pinfo': ('https://apis.data.go.kr/1471000/MdcinPatentInfoService2/getMdcinPatentInfoList2', 500),
    'list': ('https://apis.data.go.kr/1471000/DrugPrdtPrmsnInfoService08/getDrugPrdtPrmsnInq08', 500),
}
DTL_KEEP = ['ITEM_SEQ', 'ITEM_NAME', 'ITEM_ENG_NAME', 'ENTP_NAME', 'ENTP_ENG_NAME', 'ITEM_PERMIT_DATE', 'ETC_OTC_CODE', 'EDI_CODE',
            'PERMIT_KIND_NAME', 'MAKE_MATERIAL_FLAG', 'NEWDRUG_CLASS_NAME', 'INDUTY_TYPE', 'CANCEL_DATE', 'CANCEL_NAME', 'CHANGE_DATE',
            'MAIN_ITEM_INGR', 'MAIN_INGR_ENG', 'ATC_CODE', 'REEXAM_TARGET', 'REEXAM_DATE', 'DATA_PROTECT_START_DATE',
            'DATA_PROTECT_END_DATE', 'RARE_DRUG_YN', 'CNSGN_MANUF', 'MATERIAL_NAME']
HIRA = 'https://apis.data.go.kr/B551182/dgamtCrtrInfoService1.2/getDgamtList'
OB = 'https://www.fda.gov/media/76860/download?attachment'

def get_json(url, tries=80):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                j = json.loads(r.read())
            if (j.get('header') or {}).get('resultCode') == '00': return j['body']
            if ((j.get('response') or {}).get('header') or {}).get('resultCode') == '00': return j['response']['body']
        except Exception:
            pass
        time.sleep(min(2 + i, 15))
    raise RuntimeError('API 응답 없음')

def items_of(body):
    x = body.get('items')
    if isinstance(x, dict): x = x.get('item')
    if isinstance(x, dict): x = [x]
    return x or []

def mfds(src, out):
    base, rows = MFDS[src]
    url = lambda p: f'{base}?serviceKey={KEY}&type=json&numOfRows={rows}&pageNo={p}'
    b1 = get_json(url(1)); total = int(b1['totalCount']); n = (total + rows - 1) // rows
    def save(p, body):
        it = items_of(body)
        if src == 'dtl': it = [{k: x.get(k) for k in DTL_KEEP} for x in it]
        if src == 'pinfo': it = [{k: x.get(k) for k in ('ITEM_SEQ', 'PAGE_GB_NM', 'PATENT_GB_CODE', 'DOMESTIC_INVN_NM', 'PATENTEE', 'DOMESTIC_PATENT_NO', 'DOMESTIC_PATENT_STATUS', 'DOMESTIC_END_DATE')} for x in it]
        if src == 'list': it = [{'ITEM_SEQ': x.get('ITEM_SEQ'), 'BIG_PRDT_IMG_URL': x.get('BIG_PRDT_IMG_URL'), 'CANCEL_NAME': x.get('CANCEL_NAME')} for x in it]
        json.dump({'total': total, 'items': it}, open(f'{out}/p{p}.json', 'w'), ensure_ascii=False)
        return len(it)
    got = save(1, b1)
    def page(p):
        f = f'{out}/p{p}.json'
        if have(f): return len(json.load(open(f))['items'])
        return save(p, get_json(url(p)))
    with cf.ThreadPoolExecutor(8 if src == 'dtl' else 3) as ex:
        for c in ex.map(page, range(2, n + 1)): got += c
    for f in os.listdir(out):   # pages beyond the current total (total shrank since an earlier attempt)
        if f.startswith('p') and f.endswith('.json') and int(f[1:-5]) > n: os.remove(f'{out}/{f}')
    if got < total * 0.995: raise RuntimeError(f'{got}/{total}건만 수신')
    return got

def hira(out):
    # HIRA needs a company filter; mnfEntpNm is a substring match. Broad substrings first,
    # then every MFDS company name the broad ones missed.
    qs = ['주', '제약', '약품', '바이오', '코리아', '유한', '파마', '메디', '헬스']
    ents = set()
    for f in os.listdir(B + '/raw/dtl'):
        for x in json.load(open(f'{B}/raw/dtl/{f}'))['items']:
            e = (x.get('ENTP_NAME') or '').strip()
            if e and not any(q in e for q in qs): ents.add(e)
    qs += sorted(ents)
    seen = {}
    qd = out + '/q'; os.makedirs(qd, exist_ok=True)
    def one(q):
        u = lambda p: f'{HIRA}?serviceKey={KEY}&_type=json&numOfRows=500&pageNo={p}&mnfEntpNm={urllib.parse.quote(q)}'
        h = hashlib.md5(q.encode()).hexdigest()[:12]
        def pg(p):
            f = f'{qd}/{h}_{p}.json'
            if have(f): return json.load(open(f))
            b = get_json(u(p), 40); d = {'t': int(b.get('totalCount') or 0), 'items': items_of(b)}
            json.dump(d, open(f, 'w'), ensure_ascii=False); return d
        d1 = pg(1); rows = list(d1['items'])
        with cf.ThreadPoolExecutor(4) as ex2:   # pages of one company filter in parallel
            for d in ex2.map(pg, range(2, (d1['t'] + 499) // 500 + 1)): rows += d['items']
        return rows
    fails = 0
    with cf.ThreadPoolExecutor(3) as ex:
        for q, f in [(q, ex.submit(one, q)) for q in qs]:
            try:
                for r in f.result(): seen[(r.get('mdsCd'), r.get('adtStaDd'))] = r
            except Exception:
                fails += 1
    if fails > len(qs) * 0.02 or len(seen) < 20000: raise RuntimeError(f'조회 실패 {fails}건')
    rows = list(seen.values())
    for i in range(0, len(rows), 5000):
        json.dump({'items': rows[i:i + 5000]}, open(f'{out}/p{i // 5000 + 1}.json', 'w'), ensure_ascii=False)
    shutil.rmtree(qd, ignore_errors=True)
    return len(rows)

def ob(out):
    for i in range(10):
        try:
            req = urllib.request.Request(OB, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=300) as r: z = zipfile.ZipFile(io.BytesIO(r.read()))
            for n in ('products.txt', 'patent.txt', 'exclusivity.txt'):
                open(f'{out}/{n}', 'wb').write(z.read(n))
            return sum(1 for _ in open(f'{out}/products.txt'))
        except Exception:
            time.sleep(10)
    raise RuntimeError('다운로드 실패')

def run(src):
    out = f'{B}/raw_new/{src}'
    mark = out + '/.run'
    if not (os.path.exists(mark) and open(mark).read().strip() == RUN_ID):
        shutil.rmtree(out, ignore_errors=True); os.makedirs(out); open(mark, 'w').write(RUN_ID)
    st = json.load(open(B + '/status.json')) if os.path.exists(B + '/status.json') else {}
    prev = st.get(src, {})
    try:
        n = ob(out) if src == 'ob' else hira(out) if src == 'hira' else mfds(src, out)
        old = f'{B}/raw/{src}'; shutil.rmtree(old + '.old', ignore_errors=True)
        if os.path.exists(old): os.rename(old, old + '.old')
        if os.path.exists(mark): os.remove(mark)
        os.rename(out, old); shutil.rmtree(old + '.old', ignore_errors=True)
        rec = {'label': LABEL[src], 'ok': True, 'last_ok': now(), 'rows': n}
    except Exception as e:
        rec = {'label': LABEL[src], 'ok': False, 'last_ok': prev.get('last_ok', ''), 'rows': prev.get('rows', 0), 'error': str(e)[:120]}
    st = json.load(open(B + '/status.json')) if os.path.exists(B + '/status.json') else {}
    st[src] = rec; json.dump(st, open(B + '/status.json', 'w'), ensure_ascii=False, indent=1)
    print(src, rec, flush=True)

if __name__ == '__main__':
    srcs = sys.argv[1:] or ['ob', 'dmf', 'ptnt', 'pinfo', 'list', 'dtl', 'hira']
    for s in srcs: run(s)   # dtl before hira: hira uses the fresh company list
