# 첫 화면 「새로 허가된 제품」 탭 자료 (site/data/newp.json)
#  - 허가 자료: build.py가 만든 site/data/g/*.json (식약처 의약품 제품 허가정보) 에서 계산. 추측 없이 허가 기록으로 확인되는 기준만 사용
#    신약          : 식약처 허가정보의 신약 구분(NEWDRUG_CLASS_NAME == '신약')
#    국내 첫 원료   : 같은 원료(염·수화물까지 같은 것, 복합제는 같은 조합)로 그 전에 허가된 제품이 없음
#    다른 회사 첫 허가: 그 전에는 한 회사 제품만 허가돼 있던 원료에 다른 회사가 처음 허가받음
#    기존 원료      : 그 밖
#  - 정상 상태(취소·취하 아님)인 전문의약품, 최근 3개월 허가분만. 같은 업체의 같은 제품(함량만 다른 것)은 한 줄로
import collections, glob, json, os, re, sys
from datetime import datetime, timedelta, timezone

B = os.environ.get('DRUG_BASE') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = B + '/site/data'
KST = timezone(timedelta(hours=9))
today = datetime.now(KST).date()
since = (today - timedelta(days=92)).isoformat()


def short_name(n):
    n = (n or '').split('(')[0].strip()
    m = re.sub(r'\s*\d[\d.,/]*\s*(밀리그램|마이크로그램|그램|밀리리터|단위|mg|mcg|μg|g|mL|ml|%|IU).*$', '', n).strip()
    return m or n


def main():
    allk = collections.defaultdict(list)
    rows = []
    for f in sorted(glob.glob(OUT + '/g/*.json')):
        for gid, g in json.load(open(f, encoding='utf-8')).items():
            for fi, fam in enumerate(g.get('fam') or []):
                ingr = fam.get('exact') or fam.get('ingr') or ''
                key = (gid, ingr)
                entp = (fam.get('entp') or '').strip()
                for it in fam.get('items') or []:
                    d = it.get('date') or ''
                    if not d: continue
                    allk[key].append((d, entp))
                    if not it.get('cancel') and d >= since and it.get('etc') == '전문의약품':
                        rows.append({'key': key, 'gid': gid, 'fi': fi, 'date': d, 'name': it.get('name') or '',
                                     'fam': fam.get('name') or '', 'entp': entp, 'ingr': ingr, 'new': bool(it.get('new'))})
    fams = {}
    for r in rows:
        prev = [x for x in allk[r['key']] if x[0] < r['date']]
        cos = {x[1] for x in prev}
        if r['new']: cat = 'n'
        elif not prev: cat = 'f'
        elif len(cos) == 1 and r['entp'] not in cos: cat = 'o'
        else: cat = 'e'
        k = (r['gid'], r['fi'])
        x = fams.get(k)
        rank = 'nfoe'.index(cat)
        if x is None:
            fams[k] = x = {'c': cat, 'd': r['date'], 'm': short_name(r['name']) or r['fam'], 'e': r['entp'], 'i': r['ingr'],
                           'h': f"p-{r['gid']}-{r['fi']}", 'k': 0}
        x['k'] += 1
        if rank < 'nfoe'.index(x['c']): x['c'] = cat
        if r['date'] > x['d']: x['d'] = r['date']
    items = sorted(fams.values(), key=lambda x: (x['d'], x['m']), reverse=True)

    # 신규 등록 원료(KDMF): site/data/dmf.json [gid, 원료명, 제조소, 국가, 등록업체, 등록일, 등록번호, 주소, 성분]
    #   새로 등록된 것만: 등록번호 끝에 (1)·(A) 같은 괄호 번호가 붙은 건(기존 등록번호에 덧붙은 추가·변경 등록)은 제외하고,
    #   같은 등록번호가 더 이른 날짜로 이미 있는 건, 아직 등록번호가 없는 건도 제외
    dm = []
    try:
        drows = json.load(open(OUT + '/dmf.json', encoding='utf-8'))
    except Exception:
        drows = []
    earliest = {}
    for r in drows:
        if len(r) > 6 and r[5] and (r[6] or '').strip():
            k = r[6].strip()
            if k not in earliest or r[5] < earliest[k]: earliest[k] = r[5]
    for r in drows:
        if len(r) <= 6 or not r[5] or r[5] < since: continue
        no = (r[6] or '').strip()
        if not no or re.search(r'\([^)]*\)$', no): continue   # 번호가 아직 없는 건은 신규인지 확인할 수 없어 번호가 붙은 뒤에 표시
        if no and earliest.get(no, r[5]) < r[5]: continue
        if re.match(r'\d{8}', no) and no[:8] != r[5].replace('-', ''): continue   # 번호에 적힌 등록일이 더 이르면 기존 등록
        dm.append({'g': r[0], 'n': r[1] or '', 'm': (r[2] or '').strip(), 'c': r[3] or '', 'e': (r[4] or '').strip(), 'd': r[5]})
    dm.sort(key=lambda x: (x['d'], x['n']), reverse=True)
    json.dump({'since': since, 'items': items, 'dmf': dm}, open(OUT + '/newp.json', 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    c = collections.Counter(x['c'] for x in items)
    print('newp', dict(c), 'dmf', len(dm), file=sys.stderr)


if __name__ == '__main__':
    main()
