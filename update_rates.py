"""USD/KRW rates from the Korea Exim Bank open API (official, free key) -> data.js

API: https://oapi.koreaexim.go.kr/site/program/financial/exchangeJSON
     ?authkey=KEY&searchdate=YYYYMMDD&data=AP01
The key comes from the EXIM_KEY secret. Without it nothing changes.

One call returns one day. Daily rows are kept inside data.js (exim_days) so each
run only asks for days it does not have yet. The first runs fill in the last three
years a few hundred days at a time (the API allows 1,000 calls a day). Until that
is finished the page keeps showing the previous data, so the chart never shows a
half-filled year. data.js is only rewritten after a run that worked.
"""
import datetime as dt
import http.cookiejar
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'data.js')
API = 'https://oapi.koreaexim.go.kr/site/program/financial/exchangeJSON'
KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST)
PER_RUN = 250      # calls in one run
PER_DAY = 900      # stay under the API's 1,000 a day
RECHECK = 7        # always ask again for the last few days


def load():
    try:
        with open(OUT, encoding='utf-8-sig') as f:
            s = f.read().strip()
        return json.loads(s[s.index('=') + 1:].rstrip(';').strip())
    except Exception as e:
        print('could not read data.js:', e)
        return None


def num(v):
    return round(float(str(v).replace(',', '')), 2)


opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


OTHER = ('JPY(100)', 'EUR', 'CNH')   # also kept: yen (per 100), euro, yuan, same three years as the dollar


def fetch(key, day, extra=None):
    """[tts, ttb, base] for USD on that day, None if no notice that day.
    If extra is a dict, the other currencies of the same answer are put into it."""
    url = f'{API}?authkey={key}&searchdate={day:%Y%m%d}&data=AP01'
    for i in range(3):
        try:
            with opener.open(urllib.request.Request(url, headers={'User-Agent': 'usd-rate page updater'}), timeout=30) as r:
                rows = json.loads(r.read().decode('utf-8') or '[]')
            break
        except Exception as e:
            if i == 2:
                raise
            print('  retry', day, e)
            time.sleep(3 * (i + 1))
    usd = None
    for row in rows or []:
        res = row.get('result')
        if res == 3:
            raise SystemExit('EXIM_KEY is not valid (result 3). data.js unchanged.')
        if res == 4:
            raise StopIteration('daily limit reached')
        cur = row.get('cur_unit')
        try:
            v = [num(row['tts']), num(row['ttb']), num(row['deal_bas_r'])]
        except Exception:
            continue
        if cur == 'USD':
            usd = v
        elif extra is not None and cur in OTHER:
            extra[cur] = v
    return usd


def avg(rows):
    ds = sorted(rows)
    return {
        'send': round(sum(rows[d][0] for d in ds) / len(ds), 2),
        'base': round(sum(rows[d][2] for d in ds) / len(ds), 2),
        'days': len(ds), 'from': ds[0], 'to': ds[-1],
    }


def main():
    key = os.environ.get('EXIM_KEY', '').strip()
    if not key:
        print('No EXIM_KEY yet: rates not updated, data.js unchanged.')
        return 0
    old = load() or {}
    ex = old.get('exim') or {}
    days = ex.get('days') or {}          # 'YYYY-MM-DD': [tts, ttb, base] or null (no notice)
    calls = ex.get('calls') or {}
    today = NOW.date()
    tkey = today.isoformat()
    calls = {tkey: calls.get(tkey, 0)}
    fx = {k: v for k, v in (old.get('fx') or {}).items() if k >= dt.date(today.year - 2, 1, 1).isoformat()}
    start = dt.date(today.year - 2, 1, 1)

    # newest first: recheck the last few days, then fill any gaps going back
    want = []
    d = today
    while d >= start:
        k = d.isoformat()
        if d.weekday() < 5 and ((today - d).days < RECHECK or k not in days):
            want.append(d)
        d -= dt.timedelta(days=1)

    # other currencies: every business day of the same three years, asked once per day (newest first)
    fxwant = [today - dt.timedelta(days=i) for i in range((today - start).days + 1)]
    fxwant = [d for d in fxwant if d.weekday() < 5 and d.isoformat() not in fx and d not in want]
    want = want + fxwant

    asked = 0
    for d in want:
        if asked >= PER_RUN or calls[tkey] >= PER_DAY:
            break
        extra = {}
        try:
            v = fetch(key, d, extra)
        except StopIteration:
            print('  daily limit reached')
            break
        asked += 1
        calls[tkey] += 1
        k = d.isoformat()
        # today before the morning notice: leave it open so the next run asks again
        if v is None and d == today:
            days.pop(k, None)
        else:
            days[k] = v
        if extra:
            fx[k] = extra
        elif v is None and d != today:
            fx[k] = {}
    print(f'asked {asked} days ({calls[tkey]} today)')

    have = {k: v for k, v in days.items() if v}
    missing = [d for d in want if d != today and d.isoformat() not in days]
    ready = bool(have) and not missing
    ex = {'days': dict(sorted(days.items())), 'calls': calls, 'ready': ready}
    print(f'days with a notice: {len(have)}, still to fetch: {len(missing)}, ready: {ready}')
    fxmissing = [d for d in fxwant if d != today and d.isoformat() not in fx]
    print(f'other currencies: {len(fx)} days kept, still to fetch: {len(fxmissing)}')

    if ready:
        rates = {}
        for n in (7, 4):                     # months, then years
            groups = {}
            for k in have:
                groups.setdefault(k[:n], {})[k] = have[k]
            for g in sorted(groups):
                rates[g] = avg(groups[g])
        last = max(have)
        tts, ttb, base = have[last]
        payload = {
            'currency': 'USD', 'source': 'Korea Exim Bank open API', 'bank': '한국수출입은행',
            'fetched': NOW.strftime('%Y-%m-%d %H:%M'),
            'today': {'send': tts, 'receive': ttb, 'base': base, 'noticed': last},
            'rates': rates, 'exim': ex, 'fx': dict(sorted(fx.items())),
        }
        if fx:                               # each other currency gets the same summary as the dollar (fills in as days arrive)
            cur = {}
            for c in OTHER:
                ch = {k: v[c] for k, v in fx.items() if v and c in v}
                if not ch:
                    continue
                r2 = {}
                for n in (7, 4):
                    groups = {}
                    for k in ch:
                        groups.setdefault(k[:n], {})[k] = ch[k]
                    for g in sorted(groups):
                        r2[g] = avg(groups[g])
                lk = max(ch)
                cur[c] = {'today': {'send': ch[lk][0], 'receive': ch[lk][1], 'base': ch[lk][2], 'noticed': lk}, 'rates': r2}
            payload['cur'] = cur
        print('  latest', last, 'send', tts)
    else:
        payload = dict(old, exim=ex, fx=dict(sorted(fx.items())))         # keep showing the old numbers while filling in

    tmp = OUT + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('window.HANA = ' + json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + ';\n')
    os.replace(tmp, OUT)
    print('saved data.js')
    return 0


if __name__ == '__main__':
    sys.exit(main())
