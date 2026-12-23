# one-off check (not part of the site): can dosage form be told exactly for products without a HIRA code?
#  - MFDS 낱알식별 (MdcinGrnIdntfcInfoService) FORM_CODE_NAME
#  - MFDS 허가 상세의 성상(CHART) 항목 (sample)
# compares each with the HIRA 주성분코드 form code where both exist. prints counts only.
import json, os, glob, re, urllib.request, urllib.parse, collections, random, time, sys
KEY = os.environ['DATAGOKR_KEY'].strip()
if '%' not in KEY: KEY = urllib.parse.quote(KEY, safe='')
W = sys.argv[1]
def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r: return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            err = e; time.sleep(5)
    raise err
def items(d):
    b = d.get('body') or d.get('response', {}).get('body') or {}
    it = b.get('items') or []
    if isinstance(it, dict): it = it.get('item') or []
    return it if isinstance(it, list) else [it], int(b.get('totalCount') or 0)
# universe: normal finished products + HIRA form codes (from the saved raw data)
prod = {}
for f in glob.glob(W + '/raw/dtl/*.json'):
    d = json.load(open(f)); its = d.get('items') or []
    for it in its:
        if it.get('CANCEL_NAME') == '정상' and it.get('MAKE_MATERIAL_FLAG') == '완제의약품': prod[str(it['ITEM_SEQ'])] = it
code = collections.defaultdict(set)
for f in glob.glob(W + '/raw/hira/*.json'):
    d = json.load(open(f)); its = d.get('items') or d.get('response', {}).get('body', {}).get('items') or []
    for it in its: code[str(it.get('mdsCd')).zfill(9)].add(str(it.get('gnlNmCd') or '')[-2:])
hform = {}
for s, it in prod.items():
    fs = set()
    for e in str(it.get('EDI_CODE') or '').split(','):
        e = e.strip()
        if e and e != 'None': fs |= code.get(e, set())
    fs = {x for x in fs if x}
    if fs: hform[s] = fs
print('products', len(prod), 'with HIRA form', len(hform))
# 1) 낱알식별
G = {}
base = 'https://apis.data.go.kr/1471000/MdcinGrnIdntfcInfoService03/getMdcinGrnIdntfcInfoList03'
try:
    d = get(f'{base}?serviceKey={KEY}&type=json&numOfRows=100&pageNo=1'); it, tot = items(d)
    print('pill-id total', tot, 'fields', sorted(it[0].keys()) if it else None)
    pages = (tot + 99) // 100
    for p in range(1, pages + 1):
        if p > 1: it, _ = items(get(f'{base}?serviceKey={KEY}&type=json&numOfRows=100&pageNo={p}'))
        for x in it: G[str(x.get('ITEM_SEQ'))] = x.get('FORM_CODE_NAME') or ''
except Exception as e:
    print('pill-id failed', type(e).__name__, str(e)[:100])
H2G = {'TB': {'정제', '필름코팅정', '나정', '저작정', '당의정', '다층정'}, 'CH': {'경질캡슐'}, 'CS': {'연질캡슐'}}
gc = collections.Counter(G.values()); print('pill-id forms', gc.most_common(40))
both = [s for s in prod if s in G and s in hform]; nocode = [s for s in prod if s in G and s not in hform]
print('pill-id covers products', sum(1 for s in prod if s in G), 'of which no HIRA code', len(nocode))
pair = collections.Counter((tuple(sorted(hform[s])), G[s]) for s in both); print('HIRA vs pill-id pairs', pair.most_common(60))
# 2) 성상(CHART) sample from the detail API
dt = 'https://apis.data.go.kr/1471000/DrugPrdtPrmsnInfoService08/getDrugPrdtPrmsnDtlInq08'
try:
    d = get(f'{dt}?serviceKey={KEY}&type=json&numOfRows=100&pageNo=1'); it, tot = items(d)
    print('detail fields', sorted(it[0].keys()))
    random.seed(1); pages = random.sample(range(1, (tot + 99) // 100 + 1), 25)
    rows = []
    for p in pages:
        it, _ = items(get(f'{dt}?serviceKey={KEY}&type=json&numOfRows=100&pageNo={p}')); rows += it
    rows = [x for x in rows if str(x.get('ITEM_SEQ')) in prod]
    ch = [x for x in rows if (x.get('CHART') or '').strip()]
    print('chart sample', len(rows), 'with chart', len(ch))
    for x in random.sample(ch, min(25, len(ch))): print('  CHART', str(x.get('ITEM_SEQ')), sorted(hform.get(str(x.get('ITEM_SEQ')), [])), (x.get('CHART') or '')[:90].replace('\n', ' '))
except Exception as e:
    print('detail failed', type(e).__name__, str(e)[:100])
