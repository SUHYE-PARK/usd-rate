# Overseas official product lists, shown when a search finds nothing in Korean official data.
#  - US: FDA Drugs@FDA data files (public domain). Only products marketed as Rx or OTC (discontinued and
#    tentative approvals are left out).
#  - EU: EMA "Medicines" list (reuse allowed with source acknowledged). Only human medicines with status Authorised.
# Each source is downloaded into raw/intl/<src>; if a download fails the last good copy is kept and intl.json
# records the failure with the last good time. Output: site/data/intl.json
import csv, io, json, os, re, sys, time, urllib.request, zipfile
from datetime import datetime, timezone, timedelta

B = os.environ.get('DRUG_BASE') or '/mnt/project-files/drug-search-build'
RAW = B + '/raw/intl'; os.makedirs(RAW, exist_ok=True)
OUT = B + '/site/data/intl.json'
KST = timezone(timedelta(hours=9))
now = lambda: datetime.now(KST).strftime('%Y.%m.%d %H:%M')
UA = {'User-Agent': 'Mozilla/5.0 (compatible; drug-search/1.0)'}
SRC = {
    'us': ('https://www.fda.gov/media/89850/download?attachment', 'drugsatfda.zip'),
    'eu': ('https://www.ema.europa.eu/en/documents/report/medicines-output-medicines-report_en.xlsx', 'ema.xlsx'),
}
ST = RAW + '/status.json'
st = json.load(open(ST)) if os.path.exists(ST) else {}

def ok_file(src, path):
    try:
        if src == 'us': return 'Products.txt' in zipfile.ZipFile(path).namelist()
        import openpyxl; openpyxl.load_workbook(path, read_only=True).close(); return True
    except Exception:
        return False

def fetch(src):
    url, name = SRC[src]; dst = f'{RAW}/{name}'; tmp = f'{RAW}/new-{name}'   # keep the extension (openpyxl checks it)
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
                open(tmp, 'wb').write(r.read())
            if ok_file(src, tmp):
                os.replace(tmp, dst); st[src] = {'ok': True, 'last_ok': now()}; return
        except Exception:
            pass
        time.sleep(5 + i * 5)
    if os.path.exists(tmp): os.remove(tmp)
    st[src] = {'ok': False, 'last_ok': (st.get(src) or {}).get('last_ok', '')}

def ymd(s):
    s = str(s or '').strip()
    m = re.match(r'(\d{4})-(\d\d)-(\d\d)', s)
    if m: return f'{m[1]}.{m[2]}.{m[3]}'
    m = re.match(r'(\d\d)/(\d\d)/(\d{4})', s)
    if m: return f'{m[3]}.{m[2]}.{m[1]}'
    return ''

def us():
    z = zipfile.ZipFile(f'{RAW}/drugsatfda.zip')
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), 'latin-1'), delimiter='\t')
    apps = {r['ApplNo']: r for r in rd('Applications.txt')}
    mkt = {(r['ApplNo'], r['ProductNo']): r['MarketingStatusID'] for r in rd('MarketingStatus.txt')}
    orig = {}
    for r in rd('Submissions.txt'):
        if r['SubmissionType'] == 'ORIG' and r['SubmissionStatus'] == 'AP': orig[r['ApplNo']] = ymd(r['SubmissionStatusDate'])
    g = {}
    for r in rd('Products.txt'):
        if mkt.get((r['ApplNo'], r['ProductNo'])) not in ('1', '2'): continue   # 1 Rx, 2 OTC (3 discontinued, 4 tentative)
        a = apps.get(r['ApplNo']) or {}
        k = (r['ApplNo'], r['DrugName'].strip(), r['ActiveIngredient'].strip())
        x = g.setdefault(k, {'c': 'US', 'n': k[1], 'i': k[2], 'h': (a.get('SponsorName') or '').strip(), 'd': orig.get(r['ApplNo'], ''),
                             't': (a.get('ApplType') or '').strip(), 'no': r['ApplNo'], 's': [], 'f': r['Form'].strip()})
        s = r['Strength'].strip()
        if s and s not in x['s']: x['s'].append(s)
    return list(g.values())

def eu():
    import openpyxl
    rows = list(openpyxl.load_workbook(f'{RAW}/ema.xlsx', read_only=True).active.iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(rows) if r and 'Name of medicine' in [str(c).strip() if c else '' for c in r])
    H = [str(c).strip() if c else '' for c in rows[hi]]; ix = {h: i for i, h in enumerate(H)}
    col = lambda r, h: r[ix[h]] if h in ix and ix[h] < len(r) and r[ix[h]] is not None else ''
    out = []
    for r in rows[hi + 1:]:
        if str(col(r, 'Category')).strip() != 'Human' or str(col(r, 'Medicine status')).strip() != 'Authorised': continue
        inn = str(col(r, 'International non-proprietary name (INN) / common name')).strip()
        act = str(col(r, 'Active substance')).strip()
        out.append({'c': 'EU', 'n': str(col(r, 'Name of medicine')).strip(), 'i': inn or act, 'a': act if act.lower() != inn.lower() else '',
                    'h': str(col(r, 'Marketing authorisation developer / applicant / holder')).strip(),
                    'd': ymd(col(r, 'Marketing authorisation date')), 'no': str(col(r, 'EMA product number')).strip(),
                    'u': str(col(r, 'Medicine URL')).strip(), 'gen': 'G' if str(col(r, 'Generic')).strip() == 'Yes' else 'B' if str(col(r, 'Biosimilar')).strip() == 'Yes' else ''})
    return out

if __name__ == '__main__':
    for s in SRC: fetch(s)
    json.dump(st, open(ST, 'w'), ensure_ascii=False, indent=1)
    items, fails = [], []
    for s, f in (('us', us), ('eu', eu)):
        try: items += f()
        except Exception as e: fails.append(s); print(s, 'parse failed', e)
    # press headlines (Korean trade press + overseas RSS), searchable when a query has no Korean results
    NA = B + '/raw/news/archive.json'
    if os.path.exists(NA):
        nw = [{'t': a['t'], 'o': a['o'], 'd': a['d'], 'u': a['u']} for a in json.load(open(NA)).values()]
        json.dump({'items': nw}, open(B + '/site/data/news.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    if not items: sys.exit('no overseas data')
    json.dump({'v': 1, 'src': st, 'items': items}, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('intl', len(items), {s: sum(1 for x in items if x['c'] == s.upper()) for s in SRC}, st, 'fails', fails)
