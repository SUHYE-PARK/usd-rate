"""Is any data on the public site silently out of date or wrong?  python3 health.py

Reads only the published site (what visitors get), so a broken download, a broken
save and a broken publish all show up here. Prints one line per problem and exits
with 1; prints OK and exits with 0 when everything is fresh.
"""
import json, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

SITE = 'https://suhye-park.github.io/usd-rate/'
NOW = datetime.now(timezone(timedelta(hours=9))).replace(tzinfo=None)
PAGES = ['home/', 'fx/', '', 'jpy/', 'eur/', 'cny/', 'drug/']
RATES = {'us': '미국 금리', 'kr': '한국 금리', 'jp': '일본 금리', 'ea': '유럽 금리', 'cn': '중국 금리'}


def get(path):
    for n in range(3):
        try:
            with urllib.request.urlopen(f'{SITE}{path}?t={int(time.time())}', timeout=40) as r:
                return r.read().decode('utf-8')
        except Exception:
            if n == 2:
                raise
            time.sleep(3)


def parse(s):
    return json.loads(s[s.index('{'):s.rindex('}') + 1])


def hours(t):
    t = (t or '1970-01-01').replace('.', '-')
    return (NOW - datetime.strptime(t if ' ' in t else t + ' 00:00', '%Y-%m-%d %H:%M')).total_seconds() / 3600


def check(load=get):
    bad = []

    def old(name, t, limit):
        if hours(t) > limit:
            bad.append(f'{name}: 마지막 {t or "없음"} ({hours(t) / 24:.1f}일 전, 허용 {limit / 24:.1f}일)')

    def part(name, fn):
        try:
            fn()
        except Exception as e:
            bad.append(f'{name}: 읽지 못함 {e!r}')

    def live():
        L = parse(load('live.js'))
        old('금리·공식 자료 갱신', L.get('fetched'), 30)
        for k, name in RATES.items():
            r = L.get(k) or {}
            old(name, r.get('checked'), 30)
            if not isinstance(r.get('rate'), (int, float)):
                bad.append(f'{name}: 값 없음')
        for f, t in (L.get('feeds') or {}).items():
            old('공식 자료 목록 ' + f, t, 54)
        if not L.get('feeds'):
            bad.append('공식 자료 목록: 확인 기록 없음')
        # values, not just times: update_outlook.py compares them with a second official source; BIS refreshes some countries only about once a month
        for name, label, lag in (('rates', '금리 값 대조(BIS)', 45), ('fx', '환율 값 대조(한국은행)', 12)):
            v = (L.get('verify') or {}).get(name) or {}
            old(label, v.get('at'), 40)
            for k, x in (v.get('items') or {}).items():
                old(f'{label} {k} 비교 자료', x['day'], 24 * lag)
                if not x['ok']:
                    bad.append(f'{label} {k}: 값이 다름. 화면 {x["page"]}, 공식 {x["official"]} ({x["day"]})')

    def fx():
        H = parse(load('data.js'))
        old('환율 갱신', H.get('fetched'), 30)
        for c, d in [('USD', H), *((c, (H.get('cur') or {}).get(c) or {}) for c in ('JPY(100)', 'EUR', 'CNH'))]:
            # no notices on weekends and holidays: the longest holiday runs take about 10 days
            old(f'환율 고시 {c}', (d.get('today') or {}).get('noticed'), 24 * (6 if NOW.month not in (1, 2, 9, 10) else 11))

    def drug():
        M = parse(load('drug/data/meta.json'))
        old('의약품 자료 다시 만들기', M.get('built'), 36)
        for k, s in M['status'].items():
            old('의약품 ' + s.get('label', k), s.get('last_ok'), 84 if k == 'ob' else 48)
        for k, n in M['counts'].items():
            if not n:
                bad.append(f'의약품 {k}: 0건')

    def intl():
        for k, s in parse(load('drug/data/intl.json'))['src'].items():
            old(f'해외 허가 목록 {k}', s.get('last_ok'), 84)

    def news():
        old('의약품 기사', max(a['d'] for a in parse(load('drug/data/news.json'))['items']), 24 * 5)

    for p in PAGES:
        def page(p=p):
            if '</html>' not in load(p):
                bad.append(f'화면 /{p}: 내용이 잘림')
        part(f'화면 /{p}', page)
    for name, fn in (('금리', live), ('환율', fx), ('의약품', drug), ('해외 허가 목록', intl), ('의약품 기사', news)):
        part(name, fn)
    return bad


if __name__ == '__main__':
    problems = check()
    print('\n'.join(problems) or 'OK')
    sys.exit(1 if problems else 0)
