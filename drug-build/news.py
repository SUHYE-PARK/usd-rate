# Collects headlines + links (never article bodies) from Korean pharma trade press list pages,
# allowed by each site's robots.txt for all user agents. Keeps a rolling 1-year archive in raw/news/archive.json.
# Press coverage is shown on the page separately and labelled as not official evidence.
import json, os, re, time, html, urllib.request
from datetime import datetime, timezone, timedelta

B = os.environ.get('DRUG_BASE') or '/mnt/project-files/drug-search-build'
KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
OUT = B + '/raw/news'; os.makedirs(OUT, exist_ok=True)
ARC = OUT + '/archive.json'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; drug-search-headlines/1.0)'}
PAGES = 8

def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read().decode('utf-8', 'ignore')
        except Exception:
            time.sleep(3 + i * 3)
    return ''

def clean(t): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t))).strip()

def date_in(seg):
    m = re.search(r'(20\d\d)[.\-/](\d\d)[.\-/](\d\d)', seg)
    if m: return f'{m[1]}-{m[2]}-{m[3]}'
    m = re.search(r'>\s*(\d\d)-(\d\d) \d\d:\d\d\s*<', seg)
    if m:
        y = NOW.year - (1 if int(m[1]) > NOW.month else 0)
        return f'{y}-{m[1]}-{m[2]}'
    return ''

def parse(src, s):
    out = []
    if src == '데일리팜':
        for m in re.finditer(r'<a href="(https://www\.dailypharm\.com/user/news/\d+)">(.*?)</a>', s, re.S):
            t = re.search(r'class="lin_title">(.*?)</div>', m[2], re.S)
            if t: out.append((m[1], clean(t[1]), date_in(m[2])))
    elif src == '약업신문':
        for m in re.finditer(r'<a href="(/news/index\.html\?mode=view[^"]*?nid=(\d+)[^"]*)">(.*?)</a>', s, re.S):
            t = re.search(r'class="title_con">(.*?)</div>', m[3], re.S)
            if t: out.append((f'https://www.yakup.com/news/index.html?mode=view&nid={m[2]}', clean(t[1]), date_in(m[3])))
    else:
        parts = re.split(r'<li class="altlist-text-item">', s)
        for p in parts[1:]:
            m = re.search(r'<a href="(https://www\.(?:kpanews\.co\.kr|medipana\.com)/news/articleView\.html\?idxno=\d+)"[^>]*>(.*?)</a>', p, re.S)
            if m: out.append((m[1], clean(m[2]), date_in(p)))
    return out

SITES = [
    ('데일리팜', lambda p: f'https://www.dailypharm.com/user/news?group=%EC%A2%85%ED%95%A9&page={p}', 5),
    ('약업신문', lambda p: f'https://www.yakup.com/news/index.html?cat=all&num_start={(p - 1) * 20}', 2),
    ('약사공론', lambda p: f'https://www.kpanews.co.kr/news/articleList.html?view_type=sm&page={p}', 2),
    ('메디파나뉴스', lambda p: f'https://www.medipana.com/news/articleList.html?view_type=sm&page={p}', 2),
]

# Overseas press: official RSS feeds (headline + link + date only), shown for searches with no Korean results
FEEDS = [('STAT', 'https://www.statnews.com/feed/'), ('BioPharma Dive', 'https://www.biopharmadive.com/feeds/news/'),
         ('New York Times', 'https://rss.nytimes.com/services/xml/rss/nyt/Health.xml'), ('EMA', 'https://www.ema.europa.eu/en/news.xml'),
         ('BBC', 'https://feeds.bbci.co.uk/news/health/rss.xml'), ('The Guardian', 'https://www.theguardian.com/society/health/rss'),
         ('WHO', 'https://www.who.int/rss-feeds/news-english.xml'), ('Pharmaceutical Technology', 'https://www.pharmaceutical-technology.com/feed/')]
def rss(s):
    out = []
    for it in re.findall(r'<item\b.*?</item>', s, re.S):
        t = re.search(r'<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>', it, re.S)
        u = re.search(r'<link>(?:<!\[CDATA\[)?\s*(https?://[^<\]\s]+)', it, re.S)
        d = re.search(r'<pubDate>(.*?)</pubDate>', it, re.S)
        if not (t and u): continue
        dd = ''
        if d:
            try: dd = datetime.strptime(re.sub(r'\s+[A-Z]{2,4}$|\s+[+-]\d{4}$', '', d[1].strip()), '%a, %d %b %Y %H:%M:%S').strftime('%Y-%m-%d')
            except Exception: dd = ''
        out.append((u[1].strip(), clean(t[1]), dd))
    return out

def main():
    arc = json.load(open(ARC)) if os.path.exists(ARC) else {}
    ok = {}
    for src, url, delay in SITES:
        n = 0
        for p in range(1, PAGES + 1):
            s = get(url(p))
            for u, t, d in parse(src, s):
                if not t: continue
                if u not in arc: arc[u] = {'t': t, 'o': src, 'd': d or NOW.strftime('%Y-%m-%d'), 'u': u}; n += 1
                elif d and not arc[u].get('d'): arc[u]['d'] = d
            time.sleep(delay)
        ok[src] = n
    for src, url in FEEDS:
        n = 0
        for u, t, d in rss(get(url)):
            if t and u not in arc: arc[u] = {'t': t, 'o': src, 'd': d or NOW.strftime('%Y-%m-%d'), 'u': u, 'f': 1}; n += 1
        ok[src] = n
    cut = (NOW - timedelta(days=365)).strftime('%Y-%m-%d')
    arc = {k: v for k, v in arc.items() if v['d'] >= cut}
    json.dump(arc, open(ARC + '.tmp', 'w'), ensure_ascii=False); os.replace(ARC + '.tmp', ARC)
    print('news new', ok, 'total', len(arc))

if __name__ == '__main__':
    main()
