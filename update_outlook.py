"""Daily update of policy rates and reference articles -> live.js

Rates
  US  : New York Fed target range, then FRED (DFEDTARL / DFEDTARU), then BIS
  KR  : Bank of Korea ECOS (base rate 722Y001 / 0101000), then BIS
  JP  : Bank of Japan home page (guideline for the overnight call rate), then BIS
  EA  : European Central Bank data API (deposit facility rate), then BIS
  CN  : People's Bank of China loan prime rate notice (1 year), then BIS
  BIS = its daily bulk file of central bank policy rates. It runs some days late, so it is
  only the backup, and "checked" never claims more than the day its data reaches.
News
  Only official public feeds that may be shown elsewhere with a link back:
  US Federal Reserve monetary-policy press releases (US government, public domain)
  and Bank of Korea RSS (press releases on rates/FX, financial market trends).
  Google News is not used: its terms do not allow showing results on another site.
  If nothing new or a source fails, the previous values in live.js are kept.

Standard library only, so the GitHub runner needs nothing installed.
"""
import csv, functools, html, io, json, os, re, sys, urllib.parse, urllib.request, zipfile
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
    'boj.or.jp': '일본은행', 'ecb.europa.eu': '유럽중앙은행',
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
MAX_AGE = 45      # days; official releases are less frequent than news

FEEDS = {
    'us':  [('https://www.federalreserve.gov/feeds/press_monetary.xml', '미국 연준', 'federalreserve.gov', None)],
    'kr':  [('https://www.bok.or.kr/portal/bbs/P0000559/news.rss?menuNo=200690', '한국은행', 'bok.or.kr',
             re.compile(r'기준금리|통화정책|금융통화위원회|금통위'))],
    # Bank of Japan and European Central Bank: their own official English feeds, monetary-policy items only
    'jp':  [('https://www.boj.or.jp/en/rss/whatsnew.xml', '일본은행', 'boj.or.jp',
             re.compile(r'(?i)monetary policy|policy rate|statement on|outlook for economic|summary of opinions|minutes of the|economic activity and prices'))],
    'ea':  [('https://www.ecb.europa.eu/rss/press.html', '유럽중앙은행', 'ecb.europa.eu',
             re.compile(r'(?i)monetary policy|interest rate|policy statement|governing council|press conference|account of the|economic bulletin|macroeconomic projections'))],
    'gap': [('https://www.bok.or.kr/portal/bbs/P0002017/news.rss?menuNo=200365', '한국은행', 'bok.or.kr', None),
            ('https://www.bok.or.kr/portal/bbs/P0000559/news.rss?menuNo=200690', '한국은행', 'bok.or.kr',
             re.compile(r'환율|외환|국제수지|외화'))],
}


def when(txt):
    txt = (txt or '').strip()
    try:
        return parsedate_to_datetime(txt).astimezone(KST)
    except Exception:
        pass
    m = re.match(r'(\d{4})[-./](\d{1,2})[-./](\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?', txt)
    if m:
        y, mo, d, h, mi = m.groups()
        return datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), tzinfo=KST)
    return None


def official_feed(url, press, site, only):
    """RSS 2.0 or RSS 1.0 (RDF, used by the Bank of Japan): tags are matched whatever their namespace."""
    def kid(el, name):
        for c in el:
            if c.tag.rsplit('}', 1)[-1] == name:
                return (c.text or '').strip()
        return ''
    out, seen = [], 0
    for it in ET.fromstring(get(url).strip().encode('utf-8')).iter():
        if it.tag.rsplit('}', 1)[-1] != 'item':
            continue
        seen += 1
        title = re.sub(r'\s+', ' ', html.unescape(kid(it, 'title'))).strip()
        link = kid(it, 'link') or it.get('{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about', '')
        if link.startswith('http://'):
            link = 'https://' + link[7:]
        if not title or not link.startswith('https://') or (only and not only.search(title)):
            continue
        dt = when(kid(it, 'pubDate') or kid(it, 'date'))
        if not dt:
            continue
        out.append({'title': title, 'press': press, 'date': dt.strftime('%Y-%m-%d'),
                    'ts': dt.strftime('%Y-%m-%d %H:%M'), 'site': site, 'url': link})
    print(f'  {site}: {seen} items, {len(out)} matching')
    return out


def get(url, timeout=60, tries=3):
    return get_bytes(url, timeout, tries).decode('utf-8', 'replace')


def get_bytes(url, timeout=60, tries=3):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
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


@functools.lru_cache(maxsize=None)
def bis_file():
    """All daily policy rates since 2020 from the BIS bulk file: {country: [(date, rate), ...]}."""
    z = zipfile.ZipFile(io.BytesIO(get_bytes('https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip')))
    out = {}
    with z.open(z.namelist()[0]) as f:
        rows = csv.reader(io.TextIOWrapper(f, encoding='utf-8-sig'))
        head = [h.split(':')[0] for h in next(rows)]
        fr, ar, tm, ob = (head.index(c) for c in ('FREQ', 'REF_AREA', 'TIME_PERIOD', 'OBS_VALUE'))
        for r in rows:
            if r[fr][:1] == 'D' and r[tm] >= '2020' and r[ob] not in ('', 'NaN'):
                out.setdefault(r[ar].split(':')[0], []).append((r[tm][:10], float(r[ob])))
    return {c: sorted(v) for c, v in out.items()}


def bis(country):
    return bis_file()[country]


def ecb():
    """Deposit facility rate, the ECB's steering rate."""
    start = (NOW - timedelta(days=800)).strftime('%Y-%m-%d')
    url = f'https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?startPeriod={start}&format=csvdata'
    return sorted((r['TIME_PERIOD'], float(r['OBS_VALUE'])) for r in csv.DictReader(io.StringIO(get(url))) if r['OBS_VALUE'])


def parse_boj(page):
    """(rate, in force since or None) from the Bank of Japan's home page."""
    t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', page)))
    rate = float(re.search(r'call rate to remain at around (\d+(?:\.\d+)?) percent\b', t).group(1))
    # the date is printed beside the deposit facility rate; it only speaks for the guideline while the two are equal
    m = re.search(r'Complementary Deposit Facility (\d+(?:\.\d+)?) ?% since ([A-Z][a-z]+ \d{1,2}, \d{4})', t)
    since = None
    if m and float(m.group(1)) == rate:
        since = datetime.strptime(m.group(2), '%B %d, %Y').strftime('%Y-%m-%d')
    return rate, since


def parse_lpr(notice):
    """(1-year loan prime rate, notice date) from a People's Bank of China notice."""
    t = re.sub(r'\s+', '', html.unescape(re.sub(r'<[^>]+>', '', notice)))
    m = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日贷款市场报价利率（LPR）为：1年期LPR为(\d+(?:\.\d+)?)%', t)
    return float(m.group(4)), f'{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'


def lpr():
    base = 'https://www.pbc.gov.cn/zhengcehuobisi/125207/125213/125440/3876551/index.html'
    link = re.search(r'href="([^"]+)"[^>]*title="\d{4}年\d{1,2}月\d{1,2}日[^"]*LPR[^"]*"', get(base)).group(1)
    rate, day = parse_lpr(get(urllib.parse.urljoin(base, link)))
    if day < (NOW - timedelta(days=45)).strftime('%Y-%m-%d'):      # it comes out every month
        raise ValueError(f'latest notice is old: {day}')
    return rate, day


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


LAG = 5            # days; covers weekends plus holidays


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
    # data that stops days ago does not confirm today's rate: say how far it really reaches
    if last_obs and last_obs < (NOW - timedelta(days=LAG)).strftime('%Y-%m-%d'):
        new['checked'] = max(last_obs + ' 23:59', (old or {}).get('checked') or '')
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


def norm(t):
    return re.sub(r'[^0-9A-Za-z가-힣]', '', t)[:24]


FEED_OK = {}       # feed -> last time it answered; health.py reads it, the page does not


def update_news(old_list, queries, max_age=None):
    found = []
    for f in queries:
        try:
            found += official_feed(*f)
            FEED_OK[f[2] + ' ' + f[0].split('/')[-2]] = NOW.strftime('%Y-%m-%d %H:%M')
        except Exception as e:
            print(f'  feed {f[0]} failed:', e)
    if not found:
        print('  no fresh articles; keeping only stored ones still inside the window')
    cutoff = (NOW - timedelta(days=max_age or MAX_AGE)).strftime('%Y-%m-%d')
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


def sane(old, cur):
    """A misread page must not reach the site: no policy rate here moves by more than 1.5 points at once."""
    if not -2 <= cur <= 20 or (old and abs(cur - old['rate']) > 1.5):
        raise ValueError(f'implausible rate {cur}')
    return cur


def jp_rate(old):
    cur, since = parse_boj(get('https://www.boj.or.jp/en/'))
    sane(old, cur)
    if old and since and since > NOW.strftime('%Y-%m-%d'):      # decided but not in force yet
        return dict(old, source='일본은행', checked=NOW.strftime('%Y-%m-%d %H:%M'))
    new = merge_rate(old, cur, since, None, '일본은행')
    return dict(new, changed=since) if since else new


def ea_rate(old):
    s = ecb()
    sane(old, s[-1][1])
    return merge_rate(old, *last_change(s), 'ECB', s[-1][0])


def cn_rate(old):
    cur, day = lpr()
    return merge_rate(old, sane(old, cur), day, None, '중국 인민은행')


def update_rate(old, name, own, country):
    """The central bank's own publication first, the BIS file if that fails."""
    try:
        return own(old)
    except Exception as e:
        print(f'  {name} own source failed:', repr(e))
    try:
        s = bis(country)
        return merge_rate(old, *last_change(s), 'BIS', s[-1][0])
    except Exception as e:
        print(f'  BIS {country} failed:', repr(e))
    return old


# ---------- are the numbers on the page right? ----------
# Each number is compared with a second official source, separate from the one it came from.
# health.py reads the result every day; the page does not show it.
def verify_rates(now):
    """Policy rates against the BIS file, on the last day that file covers."""
    out = {}
    for k, c in (('us', 'US'), ('kr', 'KR'), ('jp', 'JP'), ('ea', 'XM'), ('cn', 'CN')):
        r = now[k]
        day, want = bis(c)[-1]
        have = r['rate'] if day >= r['changed'] else r.get('prev')      # what we say applied on that day
        if k == 'us':
            want += 0.125                                               # BIS keeps the middle of the range
        out[k] = {'day': day, 'page': have, 'official': want, 'ok': have is not None and abs(have - want) < 0.006}
    return out


def verify_fx():
    """Exchange rates (Korea Exim Bank) against the Bank of Korea's basic rates for the same days."""
    s = open(os.path.join(HERE, 'data.js'), encoding='utf-8').read()
    H = json.loads(s[s.index('{'):s.rindex('}') + 1])
    days = {'USD': H['exim']['days']}
    for c in ('JPY(100)', 'EUR', 'CNH'):
        days[c] = {d: v[c] for d, v in H['fx'].items() if v and c in v}
    key = os.environ.get('ECOS_KEY') or 'sample'
    a, b = (NOW - timedelta(days=13)).strftime('%Y%m%d'), NOW.strftime('%Y%m%d')
    out = {}
    for c, item in (('USD', '0000001'), ('JPY(100)', '0000002'), ('EUR', '0000003'), ('CNH', '0000053')):
        j = json.loads(get(f'https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/1/10/731Y001/D/{a}/{b}/{item}'))
        bok = {f"{r['TIME'][:4]}-{r['TIME'][4:6]}-{r['TIME'][6:8]}": float(r['DATA_VALUE']) for r in j['StatisticSearch']['row']}
        both = sorted(d for d in bok if days[c].get(d))
        d = both[-1]
        bad = [x for x in both if abs(days[c][x][2] / bok[x] - 1) > 0.002]
        send, receive, base = days[c][max(k for k, v in days[c].items() if v)]
        out[c] = {'day': d, 'page': days[c][d][2], 'official': bok[d],
                  'ok': not bad and base * 0.97 < receive < base < send < base * 1.03}
    return out


def verify(old, now):
    """Once a day, and again at once when a rate changed or the last comparison did not match."""
    res = dict(old.get('verify') or {})
    moved = any((old.get(k) or {}).get('rate') != now[k]['rate'] for k in now)
    for name, fn in (('rates', lambda: verify_rates(now)), ('fx', verify_fx)):
        p = res.get(name) or {}
        recent = p.get('at', '') > (NOW - timedelta(hours=12)).strftime('%Y-%m-%d %H:%M')
        if recent and not (name == 'rates' and moved) and all(v['ok'] for v in p['items'].values()):
            continue
        try:
            items = fn()
            res[name] = {'at': NOW.strftime('%Y-%m-%d %H:%M'), 'items': items}
            for k, v in items.items():
                print(f'  verify {k}: page {v["page"]} official {v["official"]} ({v["day"]})', 'ok' if v['ok'] else 'MISMATCH')
        except Exception as e:
            print(f'  verify {name} failed:', repr(e))
    return res


def main():
    old = load_old()
    print('rates')
    us = update_us(old.get('us'))
    kr = update_kr(old.get('kr'))
    print('  US', us and us.get('rate'), us and us.get('source'), '| KR', kr and kr.get('rate'), kr and kr.get('source'))
    jp = update_rate(old.get('jp'), 'JP', jp_rate, 'JP')
    ea = update_rate(old.get('ea'), 'EA', ea_rate, 'XM')
    cn = update_rate(old.get('cn'), 'CN', cn_rate, 'CN')
    print('  JP', jp and jp.get('rate'), '| EA', ea and ea.get('rate'), '| CN', cn and cn.get('rate'))
    print('verify')
    try:
        checks = verify(old, {'us': us, 'kr': kr, 'jp': jp, 'ea': ea, 'cn': cn})
    except Exception as e:                # a comparison must never stop the update itself
        print('  verify failed:', repr(e))
        checks = old.get('verify') or {}
    print('news')
    news = {}
    FEED_OK.update(old.get('feeds') or {})
    for k, feeds in FEEDS.items():
        news[k] = update_news(old.get('news', {}).get(k), feeds, 120 if k in ('jp', 'ea') else None)
        for a in news[k]:
            print(f'  [{k}] {a["date"]} {a["press"]} | {a["title"][:50]}')
    data = {'fetched': NOW.strftime('%Y-%m-%d %H:%M'), 'us': us, 'kr': kr, 'jp': jp, 'ea': ea, 'cn': cn, 'news': news, 'feeds': FEED_OK, 'verify': checks}
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('window.LIVE = ' + json.dumps(data, ensure_ascii=False, indent=1) + ';\n')
    print('saved live.js')


if __name__ == '__main__':
    sys.exit(main())
