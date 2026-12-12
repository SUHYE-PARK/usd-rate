"""Daily update of policy rates and reference articles -> live.js

Rates
  US  : FRED (DFEDTARL / DFEDTARU), fallback BIS policy rates
  KR  : Bank of Korea ECOS (base rate 722Y001 / 0101000), fallback BIS
News
  Google News RSS (Korean), major outlets only, newest first.
  If nothing new or a source fails, the previous values in live.js are kept.

Standard library only, so the GitHub runner needs nothing installed.
"""
import csv, html, io, json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'live.js')
UA = {'User-Agent': 'Mozilla/5.0 (usd-rate page updater)'}

# Only neutral, fact-reporting sources count: official bodies, news agencies (wire services)
# and economic/financial dailies that report market data. General political dailies and
# broadcasters are left out on purpose, so no side of politics is favoured. Checked against
# the article's own web address, so blogs, cafes, wikis and personal sites never get in.
TRUSTED = {
    # official bodies
    'bok.or.kr': '한국은행', 'moef.go.kr': '기획재정부', 'korea.kr': '대한민국 정책브리핑',
    'kostat.go.kr': '국가데이터처', 'federalreserve.gov': '미국 연준',
    # news agencies
    'yna.co.kr': '연합뉴스', 'einfomax.co.kr': '연합인포맥스', 'news1.kr': '뉴스1', 'newsis.com': '뉴시스',
    # economic / financial dailies
    'hankyung.com': '한국경제', 'mk.co.kr': '매일경제', 'sedaily.com': '서울경제', 'edaily.co.kr': '이데일리',
    'mt.co.kr': '머니투데이', 'fnnews.com': '파이낸셜뉴스', 'heraldcorp.com': '헤럴드경제', 'asiae.co.kr': '아시아경제',
}
# opinion pieces are not facts
OPINION = re.compile(r'\[(사설|칼럼|기고|시론|논단|데스크|오피니언|기자수첩|기자의 눈|취재수첩|여의도 ?칼럼|視角|시각)[^\]]*\]|사설\s*[:|]|칼럼\s*[:|]')

NEWS = {
    'us':  ['연준 기준금리', 'FOMC 금리'],
    'kr':  ['한국은행 기준금리', '금통위 기준금리'],
    'gap': ['원달러 환율 마감', '원·달러 환율 연준'],
}
KEEP = 2          # articles per card
MAX_AGE = 7       # days; older articles are dropped, never shown


def get(url, timeout=60, tries=3):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception:
            if n == tries - 1:
                raise


def load_old():
    try:
        s = open(OUT, encoding='utf-8').read()
        return json.loads(s[s.index('{'):s.rindex('}') + 1])
    except Exception:
        return {}


# ---------- rates ----------
def fred(series):
    start = (NOW - timedelta(days=800)).strftime('%Y-%m-%d')
    rows = list(csv.reader(io.StringIO(get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={start}'))))[1:]
    return [(d, float(v)) for d, v in rows if v not in ('', '.')]


def nyfed():
    """Target range from the New York Fed's official EFFR data (about one year of business days)."""
    j = json.loads(get('https://markets.newyorkfed.org/api/rates/unsecured/effr/last/250.json'))
    rows = sorted((r['effectiveDate'], float(r['targetRateFrom']), float(r['targetRateTo'])) for r in j['refRates'])
    return [(d, lo) for d, lo, up in rows], [(d, up) for d, lo, up in rows]


def bis(country):
    start = (NOW - timedelta(days=800)).strftime('%Y-%m-%d')
    url = f'https://stats.bis.org/api/v1/data/WS_CBPOL/D.{country}/all?startPeriod={start}&format=csv'
    rows = list(csv.DictReader(io.StringIO(get(url))))
    out = []
    for r in rows:
        d = r.get('TIME_PERIOD') or r.get('Time period') or ''
        v = r.get('OBS_VALUE') or r.get('Observation value') or ''
        if d and v not in ('', 'NaN'):
            out.append((d[:10], float(v)))
    return sorted(out)


def ecos():
    key = os.environ.get('ECOS_KEY') or 'sample'
    end = NOW.strftime('%Y%m%d')
    start = (NOW - timedelta(days=13)).strftime('%Y%m%d')   # 10 rows max with the sample key
    url = f'https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/1/10/722Y001/D/{start}/{end}/0101000'
    j = json.loads(get(url))
    rows = j['StatisticSearch']['row']
    return sorted((f"{r['TIME'][:4]}-{r['TIME'][4:6]}-{r['TIME'][6:8]}", float(r['DATA_VALUE'])) for r in rows)


def last_change(series):
    """(current, changed_on, previous) from a sorted (date, value) list."""
    cur = series[-1][1]
    i = len(series) - 1
    while i > 0 and series[i - 1][1] == cur:
        i -= 1
    prev = series[i - 1][1] if i > 0 else None
    return cur, series[i][0], prev


def merge_rate(old, cur, changed, prev, src, last_obs=None):
    """Keep the stored change date/previous value unless the rate actually moved."""
    # a source that lags behind what we already know (e.g. BIS a few days late) must not undo it
    if old and last_obs and old.get('changed') and last_obs < old['changed']:
        print(f'  {src} data ends {last_obs}, older than stored change {old["changed"]}; keeping stored')
        return old
    if old and abs(old.get('rate', -1) - cur) < 1e-9:
        new = dict(old)
        if prev is not None and changed:          # a full history beats what we stored
            new.update(changed=changed, prev=prev)
    else:
        new = {'rate': cur, 'changed': changed or NOW.strftime('%Y-%m-%d'),
               'prev': prev if prev is not None else (old or {}).get('rate')}
    new['source'] = src
    new['checked'] = NOW.strftime('%Y-%m-%d %H:%M')
    return new


def update_us(old):
    for name, fetch in (('NY Fed', nyfed), ('FRED', lambda: (fred('DFEDTARL'), fred('DFEDTARU')))):
        try:
            lo, up = fetch()
            c, ch, p = last_change(up)
            new = merge_rate(old, c, ch, p, name, up[-1][0])
            if new is not old:
                new['low'] = lo[-1][1]
                if p is not None:
                    new['prevLow'] = round(p - (up[-1][1] - lo[-1][1]), 2)
            return new
        except Exception as e:
            print(f'  {name} failed:', e)
    try:
        s = bis('US')                     # BIS stores the midpoint of the target range
        mid, ch, pmid = last_change(s)
        new = merge_rate(old, mid + 0.125, ch, None if pmid is None else pmid + 0.125, 'BIS', s[-1][0])
        if new is not old:
            new['low'] = mid - 0.125
        return new
    except Exception as e:
        print('  BIS US failed:', e)
    return old


def update_kr(old):
    try:
        s = ecos()
        c, ch, p = last_change(s)
        # inside a 2-week window a "change" at the first row is just the window edge
        if p is None:
            ch = None
        return merge_rate(old, c, ch, p, 'ECOS', s[-1][0])
    except Exception as e:
        print('  ECOS failed:', e)
    try:
        s = bis('KR')
        return merge_rate(old, *last_change(s), 'BIS', s[-1][0])
    except Exception as e:
        print('  BIS KR failed:', e)
    return old


# ---------- news ----------
def trusted(item):
    """Outlet name if the article's site is on the TRUSTED list, else None."""
    src = item.find('source')
    if src is None:
        return None
    host = urllib.parse.urlparse(src.get('url') or '').hostname or ''
    for dom, name in TRUSTED.items():
        if host == dom or host.endswith('.' + dom):
            return name, dom          # our own name for the outlet, not the feed's label
    return None


def clean_title(t, press):
    t = html.unescape(t or '').strip()
    if press and t.endswith(' - ' + press):
        t = t[: -len(press) - 3]
    t = re.sub(r'\s+', ' ', t).strip()
    return re.sub(r'\s*[|\-–]\s*$', '', t)


def google_news(query):
    q = urllib.parse.quote(f'{query} when:7d')
    xml = get(f'https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko')
    out = []
    for it in ET.fromstring(xml).iter('item'):
        t = trusted(it)
        if not t:
            continue
        press, site = t
        title = it.findtext('title') or ''
        link = it.findtext('link') or ''
        if OPINION.search(title) or '/opinion' in link.lower():
            continue
        try:
            dt = parsedate_to_datetime(it.findtext('pubDate')).astimezone(KST)
        except Exception:
            continue
        out.append({'title': clean_title(it.findtext('title'), press), 'press': press,
                    'date': dt.strftime('%Y-%m-%d'), 'ts': dt.strftime('%Y-%m-%d %H:%M'), 'site': site,
                    'url': it.findtext('link')})
    return out


def norm(t):
    return re.sub(r'[^0-9A-Za-z가-힣]', '', t)[:24]


def update_news(old_list, queries):
    found = []
    for q in queries:
        try:
            found += google_news(q)
        except Exception as e:
            print(f'  news "{q}" failed:', e)
    if not found:
        print('  no fresh articles; keeping only stored ones still inside the window')
    cutoff = (NOW - timedelta(days=MAX_AGE)).strftime('%Y-%m-%d')
    pool, seen = [], set()
    for a in sorted(found + (old_list or []), key=lambda a: a.get('ts', a['date']), reverse=True):
        k = norm(a['title'])
        if k in seen or a['date'] < cutoff or a.get('site') not in TRUSTED:
            continue
        seen.add(k)
        a = dict(a, press=TRUSTED[a['site']])
        pool.append(a)
    # one article per outlet first, so the two links are not from the same paper
    pick, used = [], set()
    for a in pool:
        if a['press'] not in used:
            pick.append(a); used.add(a['press'])
        if len(pick) == KEEP:
            break
    for a in pool:
        if len(pick) == KEEP:
            break
        if a not in pick:
            pick.append(a)
    return pick


def main():
    old = load_old()
    print('rates')
    us = update_us(old.get('us'))
    kr = update_kr(old.get('kr'))
    print('  US', us and us.get('rate'), us and us.get('source'), '| KR', kr and kr.get('rate'), kr and kr.get('source'))
    print('news')
    news = {}
    for k, qs in NEWS.items():
        news[k] = update_news(old.get('news', {}).get(k), qs)
        for a in news[k]:
            print(f'  [{k}] {a["date"]} {a["press"]} | {a["title"][:50]}')
    data = {'fetched': NOW.strftime('%Y-%m-%d %H:%M'), 'us': us, 'kr': kr, 'news': news}
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('window.LIVE = ' + json.dumps(data, ensure_ascii=False, indent=1) + ';\n')
    print('saved live.js')


if __name__ == '__main__':
    sys.exit(main())
