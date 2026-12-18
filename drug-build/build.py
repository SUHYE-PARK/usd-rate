# Builds the search site's data files from raw official API downloads.
# Inputs: raw/dtl (MFDS 제품 허가 상세), raw/dmf (MFDS DMF), raw/ptnt (MFDS 국내 특허현황),
#         raw/hira (HIRA 약가), raw/ob (FDA Orange Book), status.json (per-source fetch status)
# Output: site/data/index.json (search index), site/data/g/<shard>.json (group details), site/data/meta.json
import json, glob, os, re, hashlib, collections, sys
from datetime import datetime, timezone, timedelta

B = os.environ.get('DRUG_BASE') or '/mnt/project-files/drug-search-build'
RAW = B + '/raw'
OUT = B + '/site/data'
KST = timezone(timedelta(hours=9))
NSHARD = 64

def load_pages(d, path=('body', 'items')):
    rows = []
    for f in sorted(glob.glob(f'{RAW}/{d}/p*.json'), key=lambda x: int(re.findall(r'p(\d+)', x)[-1])):
        j = json.load(open(f, encoding='utf-8'))
        if 'items' in j and isinstance(j['items'], list):
            rows += j['items']; continue
        x = j
        for k in path: x = x.get(k, {}) if isinstance(x, dict) else {}
        if isinstance(x, dict) and 'item' in x: x = x['item']
        if isinstance(x, dict): x = [x]
        rows += x or []
    return rows

# ---------- name normalisation (rule shown on the page) ----------
KO_SUFFIX = ['브롬화수소산염', '염산염', '황산염', '베실산염', '말레산염', '푸마르산염', '타르타르산염', '메실산염', '시트르산염',
             '숙신산염', '황산수소염', '아디프산염', '인산이수소염', '인산수소염', '인산염', '아세트산염', '토실산염', '옥살산염', '질산염', '락트산염', '글루콘산염', '에실산염',
             '나파디실산염', '캄실산염', '오로트산염', '아스파르트산염', '말산염', '벤조산염', '살리실산염', '스테아르산염',
             '이세티온산염', '팔미트산염', '파모산염', '히벤즈산염', '브롬화물', '요오드화물', '염화물', '나트륨', '칼륨', '칼슘',
             '마그네슘', '아연', '리튬', '메글루민', '트로메타민', '올라민', '수화물', '일수화물', '이수화물', '삼수화물', '반수화물',
             '세스퀴수화물', '무수물', '에탄올화물', '용매화물', '디', '헤미', '염']
KO_PREFIX = ['브롬화수소산', '말레인산', '푸마르산', '오로트산', '아디프산', '베실산', '캄실산', '염산', '황산', '질산', '인산', '말레산', '푸마르산', '초산', '구연산', '주석산', '메실산', '베실산']
EN_SUFFIX = ['hydrobromide', 'hydrochloride', 'dihydrochloride', 'sulfate', 'sulphate', 'besylate', 'besilate', 'maleate',
             'fumarate', 'hemifumarate', 'tartrate', 'bitartrate', 'mesylate', 'mesilate', 'dimesylate', 'citrate', 'succinate',
             'phosphate', 'diphosphate', 'acetate', 'tosylate', 'tosilate', 'oxalate', 'nitrate', 'lactate', 'gluconate',
             'esylate', 'napadisylate', 'camsylate', 'camsilate', 'orotate', 'aspartate', 'malate', 'benzoate', 'salicylate',
             'stearate', 'isethionate', 'palmitate', 'pamoate', 'hibenzate', 'bromide', 'iodide', 'chloride', 'sodium',
             'disodium', 'potassium', 'calcium', 'magnesium', 'zinc', 'lithium', 'meglumine', 'tromethamine', 'olamine',
             'hydrate', 'monohydrate', 'dihydrate', 'trihydrate', 'hemihydrate', 'sesquihydrate', 'anhydrous', 'ethanolate',
             'micronized', 'micronised', 'hcl', 'adipate', 'bisulfate', 'hydrogen', 'dihydrogen', 'hyclate', 'erbumine', 'medoxomil', 'axetil']

def ko_base(n):
    n = re.sub(r'\(.*?\)|\[.*?\]', '', n or '').replace(' ', '')
    for p in KO_PREFIX:
        if n.startswith(p) and len(n) > len(p) + 1: n = n[len(p):]; break
    changed = True
    while changed:
        changed = False
        for s in KO_SUFFIX:
            if n.endswith(s) and len(n) > len(s) + 1:
                n = n[:-len(s)]; changed = True; break
    return n

def en_base(n):
    w = re.sub(r'\(.*?\)', ' ', (n or '').lower()).replace(',', ' ').split()
    w = [x for x in w if x not in EN_SUFFIX]
    return ' '.join(w).strip()

# 제형(가공) 표기: 같은 원료를 과립·펠렛·고체분산체 등으로 가공한 것. 염·수화물·에스테르·용매화물은 다른 원료이므로 여기에 넣지 않음
KO_FORM = re.compile(r'(장용코팅펠렛|장용성펠렛|장용펠렛|펠렛|장용성과립|장용과립|서방성과립|지속과립|제피과립|제피세립|과립|세립|고체분산체|파우더|무수유당혼합물|유당혼합물|과당혼합물|액)$')
EN_FORM = {'enteric', 'coated', 'coating', 'pellet', 'pellets', 'granule', 'granules', 'solid', 'dispersion', 'powder', 'sustained', 'release', 'delayed', 'premix', 'solution'}

def ko_core(n):
    # 제형 표기와 함량 %를 떼어 낸 원료 기준명 (염·수화물 표기는 ko_base 그대로)
    n = re.sub(r'\(.*?\)|\[.*?\]', '', n or '').replace(' ', '')
    n = re.sub(r'[\d.]+\s*%$', '', n)
    for _ in range(3):
        m = KO_FORM.sub('', n)
        if m == n or len(m) < 2: break
        n = m
    return ko_base(n)

def en_core(n):
    w = [x for x in en_base(n).split() if x not in EN_FORM and not re.fullmatch(r'[\d.]+%', x)]   # 함량 %만 뗌 (2.5수화물·4000 같은 숫자는 다른 원료일 수 있어 그대로)
    return ' '.join(w)

def combo_key(parts):
    # 복합제 성분 조합 키: 각 성분의 염·수화물 표기를 뺀 기본명, 알파벳순 (2개 이상일 때만)
    b = sorted({en_base(x) for x in parts if en_base(x)})
    return '|'.join(b) if len(b) > 1 else ''

def salt_of(full, base):
    s = re.sub(r'\(.*?\)', '', full or '').replace(' ', '')
    rest = s.replace(base, '', 1)
    return rest

STRENGTH = re.compile(r'\s*\d[\d.,/]*\s*(밀리그램|밀리그람|마이크로그램|마이크로그람|나노그램|그램|그람|밀리리터|밀리리타|리터|mg|g|ml|mL|㎎|㎍|%|퍼센트|단위|IU|국제단위|μg|mcg)(\s*/\s*\d*\s*(밀리리터|mL|ml|정|캡슐))?', re.I)

def numkey(x):
    n = [float(v) for v in re.findall(r'\d+(?:\.\d+)?', re.sub(r'\(.*?\)', '', x))]
    return (0, n) if n else (1, [])

def _num(x):
    try:
        v = float(x); return ('%g' % v)
    except Exception: return x

def mat_strength(m, drop=()):
    # official 원료약품 분량 (MATERIAL_NAME): per active ingredient, "성분정보: ○○으로서 5.0밀리그램" if given, else 분량+단위
    if not m: return ''
    ents = []
    for ent in str(m).split(';'):
        kv = {}
        for part in ent.split('|'):
            if ':' in part:
                k, v = part.split(':', 1); kv[k.strip()] = v.strip()
        if kv.get('성분명') and re.sub(r'\s', '', kv['성분명']) not in drop: ents.append(kv)
    # 식약처 원료약품 분량은 같은 처방을 여러 번 적기도 함(내수용/수출용, 포장 단위별, 1형/2형, 층별 등): 같은 성분이 다시 나오면 다음 묶음.
    # 묶음이 모두 같으면 하나만 쓰고(예: 370밀리그램/370밀리그램 -> 370밀리그램), 서로 다르면 하나의 함량으로 단정하지 않고 비워 둠(허가사항 링크로 확인)
    blocks = [[]]
    for kv in ents:
        n = re.sub(r'\s', '', kv['성분명'])
        if any(re.sub(r'\s', '', x['성분명']) == n for x in blocks[-1]): blocks.append([])
        blocks[-1].append(kv)
    if len(blocks) > 1:
        sig = lambda b: sorted((re.sub(r'\s', '', x['성분명']), _num(x.get('분량', '')), x.get('단위', '')) for x in b)
        if any(sig(b) != sig(blocks[0]) for b in blocks[1:]): return ''
        ents = max(blocks, key=lambda b: sum(1 for x in b if x.get('성분정보')))   # 같은 처방 중 성분정보(○○으로서)가 더 많이 적힌 묶음
    out = []
    for kv in ents:
        info = kv.get('성분정보', '')
        mm = re.search(r'(?:으로서|으로써|로서|으로)\s*([\d.]+)\s*([A-Za-z가-힣μ㎎㎍%]+)', info)
        if mm: out.append(_num(mm.group(1)) + mm.group(2))
        elif kv.get('분량') and kv.get('단위') and ko_base(kv['성분명']) == re.sub(r'\(.*?\)|\s', '', kv['성분명']):
            out.append(_num(kv['분량']) + kv['단위'])   # 분량 is the strength only when the listed ingredient is not a salt/hydrate form
        elif kv.get('분량') and kv.get('단위'):
            out.append(_num(kv['분량']) + kv['단위'] + '(' + re.sub(r'\s+', '', kv['성분명']) + ')')   # amount of the salt form as listed: show it WITH the salt name, never as a bare strength
        else: return ''
    return '/'.join(out) if len(out) <= 3 else ''   # many-ingredient (e.g. 한약) products: too long to show as one strength

UNITS = [(r'밀리그램|밀리그람|㎎|mg', 'mg'), (r'마이크로그램|마이크로그람|㎍|μg|mcg', 'μg'), (r'나노그램', 'ng'),
         (r'밀리리터|밀리리타|㎖|ml|mL', 'mL'), (r'(?<![밀μmk])그램|(?<![밀μmk])그람', 'g'), (r'국제단위|아이\.?유|IU', 'IU')]
def unit_norm(x):
    # same unit written differently in the official names (밀리그램 / 밀리그람 / mg) -> one form, so 5mg and 5밀리그램 are one strength
    for pat, u in UNITS: x = re.sub(pat, u, x, flags=re.I)
    return re.sub(r'\s*/\s*', '/', x).strip()

def item_strength(it):
    # 함량: 식약처 품목명에 단위와 함께 적힌 함량(예: 10밀리그램, 5/80mg, 0.45%)만 뽑고, 없으면 공식 원료약품 분량(성분정보)을 씀.
    # 품목명의 나머지(제품명)는 절대 함량으로 쓰지 않음.
    n = re.sub(r'\(.*?\)', '', it.get('name') or '')
    hits = [m.group(0).strip() for m in STRENGTH.finditer(n)]
    if hits: return '/'.join(hits)
    return it.get('mst', '') or ''

def fam_pay(f):
    # 심평원 약가기준정보에 '급여'로 등재된 품목이 하나라도 있으면 1
    return 1 if any((it.get('price') or {}).get('pay') == '급여' for it in f['items'] if not it['cancel']) else 0

def fam_strengths(f):
    # strengths of a product family, smallest first (e.g. ['2.5밀리그램', '5밀리그램', '10밀리그램'])
    act = [it for it in f['items'] if not it['cancel']] or f['items']
    st = [x for x in dict.fromkeys(item_strength(it) for it in act) if x]
    st = [unit_norm(x) for x in st]
    st = [re.sub(r'^([\d.]+)(mg|μg|g|mL)/([\d.]+)\2$', r'\1/\3\2', x) for x in st]   # 5mg/10mg -> 5/10mg (same unit)
    st = list(dict.fromkeys(x for x in st if re.search(r'\d', x)))   # a chip without any number is not a strength
    return sorted(st, key=numkey)

def family_name(item_name):
    n = re.sub(r'\(.*?\)', '', item_name or '')
    n = STRENGTH.sub('', n)
    n = re.sub(r'(?<=[가-힣A-Za-z])\s*\d[\d.,/]*\s*$', '', n)  # bare trailing strength, e.g. 정500, 정10/20
    n = re.sub(r'[\s/,+]+$', '', n)
    n = re.sub(r'\s+', ' ', n).strip(' -_')
    if '수출용' in re.sub(r'\s', '', item_name or ''):   # 식약처 품목명에 (수출용)이 있으면 수출 전용 품목: 이름에 그대로 표시
        n = (n or item_name) + '(수출용)'
    return n or item_name

def parse_main(s):
    # "[M282671]피네레논(미분화)|[M...]..." -> [(code,name)]
    out = []
    for part in (s or '').split('|'):
        m = re.match(r'\s*\[(M\d+)\](.+)', part)
        if m: out.append((m.group(1), m.group(2).strip()))
        elif part.strip(): out.append(('', part.strip()))
    return out

# 같은 원료를 두 가지 규격으로 나란히 적은 경우(내수용/수출용, KP/JP, 미분화 등) 하나로 봄. 서로 다른 염·짝이온(나트륨/칼륨 등)이나 괄호로 구분된 다른 균주·성분은 합치지 않음
_ALT_TAG = re.compile(r'\((수출용\d*|내수용|미분화|미세화|멸균|무균|유상|분말형|[\d.]+%)\)')
# 원료를 완충제와 미리 섞은 혼합 원료(예: 세프타지딤수화물·건조탄산나트륨). 완충제는 유효성분이 아님
_BUFFER = {'건조탄산나트륨', '탄산나트륨', '무수탄산나트륨', '탄산수소나트륨', 'L-아르기닌', '아르기닌', '시트르산', '무수시트르산'}
_MIX_SPLIT = re.compile(r'[·ㆍ*,]|(?<=[가-힣])[.\-](?=[가-힣])')
_HYD = re.compile(r'(무수물|세스퀴수화물|반수화물|일수화물|이수화물|삼수화물|사수화물|오수화물|육수화물|칠수화물|수화물)$')
_PRE2SUF = {'말레인산': '말레산염', '초산': '아세트산염', '구연산': '시트르산염', '주석산': '타르타르산염'}
def alt_moiety(n):
    n = _ALT_TAG.sub('', re.sub(r'\s', '', n or ''))
    for _ in range(3):
        m = KO_FORM.sub('', n)
        if m == n or len(m) < 2: break
        n = m
    for p in sorted(KO_PREFIX, key=len, reverse=True):
        if n.startswith(p) and len(n) > len(p) + 1:
            n = n[len(p):] + _PRE2SUF.get(p, p + '염'); break
    if n.startswith('무수') and len(n) > 4: n = n[2:]
    for _ in range(2):
        m = _HYD.sub('', n)
        if m == n or len(m) < 2: break
        n = m
    return n

def _mat_amounts(m):
    # 원료약품 분량에서 성분명별로 적힌 양(분량+단위, '○○으로서' 양)을 모음
    out = collections.defaultdict(set)
    for ent in str(m or '').split(';'):
        kv = {}
        for part in ent.split('|'):
            if ':' in part:
                k, v = part.split(':', 1); kv[k.strip()] = v.strip()
        n = re.sub(r'\s', '', kv.get('성분명', ''))
        if not n: continue
        if kv.get('분량') and kv.get('단위'): out[n].add(unit_norm(_num(kv['분량']) + kv['단위']))
        mm = re.search(r'(?:으로서|으로써|로서)\s*([\d.]+)\s*([A-Za-z가-힣μ㎎㎍%]+)', kv.get('성분정보', ''))
        if mm: out[n].add(unit_norm(_num(mm.group(1)) + mm.group(2)))
    return out

def merge_alt_mains(mains, it):
    # 반환: (남길 성분 목록, 뺀 성분명 집합). 같은 원료로 보이고 원료약품 분량의 양까지 같을 때만 합침(양이 다르면 실제 복합 처방일 수 있어 그대로)
    if len(mains) < 2: return mains, set()
    grp = collections.OrderedDict()
    _k = lambda n: (lambda x: re.sub(r'이(나트륨|칼륨)', r'\1', x) if len(x) >= 8 else x)(alt_moiety(n))   # 덱사메타손포스페이트이나트륨 = 덱사메타손포스페이트나트륨 (짧은 무기염 이름은 제외)
    for m in mains: grp.setdefault(_k(m[1]), []).append(m)
    # 혼합 원료: 이름을 나눈 각 부분이 이미 따로 적힌 성분이거나 완충제뿐이면, 같은 성분을 한 번 더 적은 것이므로 뺌 (정보 손실 없음)
    drop0 = set()
    for m in mains:
        nm = re.sub(r'\s', '', m[1]); parts = [x for x in _MIX_SPLIT.split(re.sub(r'\(?\d+:\d+\)?$', '', _ALT_TAG.sub('', nm))) if x]
        if len(parts) < 2: continue
        others = {k for k, v in grp.items() for o in v if o is not m}
        pk = [_k(re.sub(r'\d+:\d+$', '', x)) for x in parts]
        if any(x in others for x in pk) and all(x in others or p in _BUFFER for x, p in zip(pk, parts)):
            drop0.add(nm)
    if drop0:
        mains = [m for m in mains if re.sub(r'\s', '', m[1]) not in drop0]
        grp = collections.OrderedDict()
        for m in mains: grp.setdefault(_k(m[1]), []).append(m)
    if all(len(v) == 1 for v in grp.values()): return mains, drop0
    am = _mat_amounts(it.get('MATERIAL_NAME'))
    iname = re.sub(r'\s', '', it.get('ITEM_NAME') or '')
    keep, drop = [], set(drop0)
    for v in grp.values():
        if len(v) == 1: keep.append(v[0]); continue
        sets = [am.get(re.sub(r'\s', '', m[1]), set()) for m in v]
        if not all(sets) or not set.intersection(*sets): keep.extend(v); continue
        kps = re.findall(r'성분명\s*:\s*([^|]+)\|[^;]*?규격\s*:\s*KP', str(it.get('MATERIAL_NAME') or ''))
        kps = {re.sub(r'\s', '', x) for x in kps}
        best = next((m for m in v if '(' + re.sub(r'\s', '', m[1]) + ')' in iname), None) \
            or next((m for m in v if re.sub(r'\s', '', m[1]) in kps), None) \
            or next((m for m in v if not _ALT_TAG.search(m[1])), v[0])
        keep.append(best); drop.update(re.sub(r'\s', '', m[1]) for m in v if m is not best)
    keep.sort(key=lambda m: mains.index(m))
    return keep, drop

_EN_ALTW = {'export', 'for', 'oil', 'powder', 'granules', 'granule', 'micronized', 'micronised', 'solid', 'dispersion', 'dispersions', 'concentrate',
            'hydrate', 'monohydrate', 'dihydrate', 'trihydrate', 'anhydrous'}
def _eng_dedupe(eng, n):
    # 영문 성분명에서 같은 원료의 다른 규격·혼합 원료 표기를 빼고 n개가 남으면 그것을, 아니면 '' (추측하지 않음)
    ps = [x.strip() for x in (eng or '').split('/') if x.strip()]
    key = lambda x: ' '.join(w for w in re.sub(r'[()\d.%]', ' ', x.lower()).split() if w not in _EN_ALTW)
    out, seen = [], set()
    for x in ps:
        if '·' in x or 'dried sodium carbonate' in x.lower() or 'arginine' in x.lower() and len(ps) > n: continue
        k = key(x)
        if k in seen: continue
        seen.add(k); out.append(x)
    return '/'.join(out) if len(out) == n else ''

def d8(s):
    s = (s or '').strip()
    if re.fullmatch(r'\d{8}', s): return f'{s[:4]}-{s[4:6]}-{s[6:]}'
    return s[:10] if s and s != 'None' else ''

def obdate(s):
    try: return datetime.strptime(s, '%b %d, %Y').strftime('%Y-%m-%d')
    except Exception: return ''

# ---------- 같은 원료의 표기 차이 통일 ----------
# 식약처 허가 자료에는 같은 원료가 띄어쓰기·하이픈·대소문자·옛 표기(염산X/X염산염)·음역 차이(클래리스로마이신/클래리트로마이신)로
# 다르게 적힌 경우가 있음. 아래 두 경우에만 하나의 이름으로 통일하고(추측 없음), 다른 염·수화물·함량·비율은 절대 합치지 않음.
#  1) 띄어쓰기·하이픈·가운뎃점·대소문자·전각/반각·물결표·화살표 표기만 다른 경우
#  2) 식약처가 붙인 영문 성분명(그 성분 하나만 든 허가 기준)이 완전히 같고, 한글명의 염·수화물 표기와 숫자(함량·비율 등)가 모두 같으며,
#     염 표기를 뺀 이름이 거의 같은 경우(음역·옛 표기 차이)
import unicodedata, difflib
_TRL = {'디엘': 'dl', '엘': 'l', '디': 'd', '에스': 's', 'ㅣ': 'l', '\u1175': 'l'}
def _n1(n):
    n = unicodedata.normalize('NFKC', n or '').lower()
    n = n.replace('∼', '~').replace('～', '~').replace('-->', '→').replace('->', '→')
    n = re.sub(r'(?<!\d)\.|\.(?!\d)', '', n)
    n = re.sub(r'(^|[+(])(디엘|엘|디|에스|ㅣ|\u1175)[\-‐‑–—\s]+', lambda m: m.group(1) + _TRL[m.group(2)] + '-', n)   # 엘-/디-/에스- = L-/D-/S-
    return re.sub(r'[\s\-‐‑–—·∙ㆍ•●,*]', '', n)
_SALTW = [('일수화물', '1H'), ('이수화물', '2H'), ('삼수화물', '3H'), ('사수화물', '4H'), ('오수화물', '5H'), ('육수화물', '6H'), ('칠수화물', '7H'),
          ('세스퀴수화물', '1.5H'), ('반수화물', '.5H'), ('수화물', 'H'), ('무수물', 'A'), ('무수', 'A'),
          ('황산수소', 'HSO4'), ('염산염', 'HCl'), ('염산', 'HCl'), ('염화물', 'Cl'), ('염화', 'Cl'), ('브롬화수소산', 'HBr'), ('브롬화물', 'Br'), ('브롬화', 'Br'),
          ('요오드화', 'I'), ('황산', 'SO4'), ('메실산', 'MES'), ('메탄설폰산', 'MES'), ('베실산', 'BES'), ('말레인산', 'MAL'), ('말레산', 'MAL'),
          ('타르타르산', 'TAR'), ('주석산', 'TAR'), ('숙신산', 'SUC'), ('호박산', 'SUC'), ('푸마르산', 'FUM'), ('시트르산', 'CIT'), ('구연산', 'CIT'),
          ('인산', 'PO4'), ('아세트산', 'AC'), ('초산', 'AC'), ('질산', 'NO3'), ('토실산', 'TOS'), ('락트산', 'LAC'), ('젖산', 'LAC'),
          ('글루콘산', 'GLU'), ('옥살산', 'OX'), ('옥산산', 'OX'), ('수산', 'OX'), ('이나트륨', 'Na2'), ('디나트륨', 'Na2'), ('나트륨', 'Na'), ('칼륨', 'K'),
          ('칼슘', 'Ca'), ('마그네슘', 'Mg'), ('미분화', 'MIC'), ('미세화', 'MIC')]
def _salt_sig(n):
    n = _n1(n); out = []
    for k, v in _SALTW:
        while k in n: out.append(v); n = n.replace(k, '', 1)
    return tuple(sorted(out)), n
_LAT_OK = {'d', 'l', 'dl', 's', 'b', 'o', 'n', 'p'}   # 광학이성질체·위치 표기(D-/디-, L-/엘-, S-/에스-, B형/비형 등)
def _latin(n): return set(re.findall(r'[a-z]+', unicodedata.normalize('NFKC', n or '').lower()))
def _digits(n): return tuple(re.findall(r'\d+', _n1(n)))
_P2S = [('브롬화수소산', '브롬화수소산염'), ('말레인산', '말레산염'), ('메실산', '메실산염'), ('베실산', '베실산염'), ('토실산', '토실산염'), ('푸마르산', '푸마르산염'),
        ('주석산', '타르타르산염'), ('구연산', '시트르산염'), ('호박산', '숙신산염'), ('초산', '아세트산염'), ('염산', '염산염'), ('황산', '황산염'), ('질산', '질산염'),
        ('브롬화', '브롬화물'), ('염화', '염화물')]
def _pre2suf(k):
    for a, b in _P2S:
        m = re.match(r'(dl|d|l|s|n)?' + a + r'(.{2,})$', k)
        if m: return (m.group(1) or '') + m.group(2) + b
    return k
def name_canon(dtl):
    cnt, act = collections.Counter(), collections.Counter()
    eng = collections.defaultdict(collections.Counter)
    for it in dtl:
        ms = [m[1] for m in parse_main(it.get('MAIN_ITEM_INGR'))]
        for n in ms:
            cnt[n] += 1
            if (it.get('CANCEL_NAME') or '정상') == '정상': act[n] += 1
        e = (it.get('MAIN_INGR_ENG') or '').strip()
        if len(ms) == 1 and e and '/' not in e: eng[ms[0]][re.sub(r'\s+', ' ', e.lower())] += 1
    par = {n: n for n in cnt}
    def f(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    def u(a, b): par[f(a)] = f(b)
    by1 = {}
    for n in cnt:   # 1) 표기만 다른 경우
        k = _n1(n)
        if k in by1: u(n, by1[k])
        else: by1[k] = n
    for n in cnt:   # 붙여 쓴 엘멘톨·에스오메프라졸 등: 같은 이름의 L-/S- 표기가 실제로 있을 때만
        k = _n1(n); m = re.match(r'(디엘|엘|디|에스)(.{2,})$', k)
        if m and (_TRL[m.group(1)] + m.group(2)) in by1: u(n, by1[_TRL[m.group(1)] + m.group(2)])
    by2 = {}   # 옛 표기(염산X·황산X·말레인산X…)와 새 표기(X염산염·X황산염·X말레산염…): 같은 화학명의 두 표기법
    for n in cnt:
        k = _pre2suf(_n1(n))
        if k in by2: u(n, by2[k])
        else: by2[k] = n
    byE = collections.defaultdict(list)
    for n, c in eng.items():   # 2) 같은 영문 성분명 + 같은 염·수화물·숫자 + 거의 같은 이름
        byE[max(c, key=c.get)].append(n)
    for e, L in byE.items():
        for i in range(len(L)):
            si, ci = _salt_sig(L[i])
            for j in range(i + 1, len(L)):
                sj, cj = _salt_sig(L[j])
                if si != sj or _digits(L[i]) != _digits(L[j]): continue
                if (_latin(L[i]) ^ _latin(L[j])) - _LAT_OK: continue   # 영문 표기(균주·규격 기호 등)가 다르면 합치지 않음
                if difflib.SequenceMatcher(None, ci, cj).ratio() >= 0.75: u(L[i], L[j])
    sets = collections.defaultdict(list)
    for n in cnt: sets[f(n)].append(n)
    OLD = re.compile(r'^(염산|황산|말레인산|메실산|베실산|주석산|구연산|호박산|초산|인산|브롬화|염화|푸마르산|카르바민산|요오드화)|^(엘|디엘|에스)|^디-|메칠|에칠|ℓ|ㅣ')
    canon = {}
    for L in sets.values():
        if len(L) < 2: continue
        best = max(L, key=lambda n: (not OLD.search(n), -len(re.findall(r'\s', n)), act[n], cnt[n], -len(n), n))
        for n in L:
            if n != best: canon[n] = best
    return canon
def apply_canon(dtl, canon):
    if not canon: return
    cs = {re.sub(r'\s', '', k): v for k, v in canon.items()}
    def fix_main(s):
        out = []
        for part in (s or '').split('|'):
            m = re.match(r'(\s*\[M\d+\])(.+)', part)
            if m and m.group(2).strip() in canon: part = m.group(1) + canon[m.group(2).strip()]
            elif not m and part.strip() in canon: part = canon[part.strip()]
            out.append(part)
        return '|'.join(out)
    def fix_mat(s):
        return re.sub(r'(성분명\s*:\s*)([^|;]+)', lambda m: m.group(1) + cs.get(re.sub(r'\s', '', m.group(2)), m.group(2)), s or '')
    for it in dtl:
        it['MAIN_ITEM_INGR'] = fix_main(it.get('MAIN_ITEM_INGR'))
        if it.get('MATERIAL_NAME'): it['MATERIAL_NAME'] = fix_mat(it['MATERIAL_NAME'])

def main():
    status = json.load(open(B + '/status.json')) if os.path.exists(B + '/status.json') else {}
    dtl = load_pages('dtl')
    for it in dtl:  # official names sometimes carry line breaks, e.g. '암로딘정(암로디핀말레산염\n)'
        it['ITEM_NAME'] = re.sub(r'\s*\)', ')', re.sub(r'\(\s*', '(', re.sub(r'\s+', ' ', it.get('ITEM_NAME') or ''))).strip()
    apply_canon(dtl, name_canon(dtl))   # 같은 원료의 표기 차이(띄어쓰기·하이픈·옛 표기 등)를 하나의 이름으로
    dmf = load_pages('dmf')
    ptnt = load_pages('ptnt')
    hira = load_pages('hira', ('response', 'body', 'items'))
    pinfo = load_pages('pinfo')
    kp_by = collections.defaultdict(list); _seen = set()
    # 소멸·무효·포기·거절·취하(식약처 특허정보 공식 상태값) 및 존속기간 만료일이 지난 특허는 제외
    TODAY0 = datetime.now(KST).strftime('%Y-%m-%d')
    def dead(x):
        st = (x.get('DOMESTIC_PATENT_STATUS') or '').strip()
        if st.startswith('소멸') or st in ('무효', '포기', '거절', '취하'): return True
        end = (x.get('DOMESTIC_END_DATE') or '').strip()
        return bool(end) and end <= TODAY0
    live_no = {x.get('DOMESTIC_PATENT_NO') for x in pinfo if not dead(x)}
    dead_no = {x.get('DOMESTIC_PATENT_NO') for x in pinfo if dead(x)} - live_no
    for x in pinfo:
        k = (str(x.get('ITEM_SEQ')), x.get('DOMESTIC_PATENT_NO'), x.get('PATENT_GB_CODE'))
        if not x.get('DOMESTIC_PATENT_NO') or k in _seen or dead(x): continue
        _seen.add(k)
        kp_by[k[0]].append({'no': x.get('DOMESTIC_PATENT_NO'), 'type': '·'.join(re.findall(r'물질\([^)]*\)|물질|조성|용도|제법|기타', x.get('PATENT_GB_CODE') or '')), 'title': x.get('DOMESTIC_INVN_NM') or '',
                            'holder': x.get('PATENTEE') or '', 'status': x.get('DOMESTIC_PATENT_STATUS') or '', 'end': x.get('DOMESTIC_END_DATE') or '',
                            'gb': x.get('PAGE_GB_NM') or ''})
    img = {str(x.get('ITEM_SEQ')): x.get('BIG_PRDT_IMG_URL') for x in load_pages('list') if (x.get('BIG_PRDT_IMG_URL') or '').startswith('https://nedrug.mfds.go.kr/')}
    print('rows', len(dtl), len(dmf), len(ptnt), len(hira), file=sys.stderr)

    # HIRA price by EDI code (current row = latest adtStaDd)
    TODAY = int(datetime.now(KST).strftime('%Y%m%d'))
    price = {}
    for h in hira:
        code = str(h.get('mdsCd') or '')
        if not code: continue
        d = int(h.get('adtStaDd') or 0)
        if d > TODAY: continue  # not yet in force
        if code not in price or d > int(price[code].get('adtStaDd') or 0):
            price[code] = h
    price = {k: v for k, v in price.items() if v.get('payTpNm') != '삭제' and v.get('mxCprc')}

    # Patents by product code
    pt_by_item = collections.defaultdict(list)
    for p in ptnt:
        pt_by_item[str(p.get('PTNT_PRDLST_CRTR_CD'))].append(p)

    # ---------- products -> families -> groups ----------
    groups = {}  # base key -> group
    def gkey(kb, eb):
        return (eb or kb or '').lower()
    code_eng = {}   # 성분코드 -> 영문 성분명 (단일 성분 허가에서)
    _ce = collections.defaultdict(collections.Counter)
    for it in dtl:
        _mm = parse_main(it.get('MAIN_ITEM_INGR'))
        if len(_mm) == 1 and _mm[0][0] and (it.get('MAIN_INGR_ENG') or '').strip() and '/' not in it['MAIN_INGR_ENG']:
            _ce[_mm[0][0]][it['MAIN_INGR_ENG'].strip()] += 1
    code_eng = {k: v.most_common(1)[0][0] for k, v in _ce.items()}
    for it in dtl:
        if (it.get('MAKE_MATERIAL_FLAG') or '') != '완제의약품': continue
        mains = parse_main(it.get('MAIN_ITEM_INGR'))
        seen=set(); _mk=lambda x: re.sub(r'\s', '', x).replace('->', '→')   # 띄어쓰기·화살표 표기만 다른 같은 성분은 하나 (예: 타크로리무스수화물 / 타크로리무스 수화물)
        mains=[m for m in mains if not (_mk(m[1]) in seen or seen.add(_mk(m[1])))]
        _m0 = list(mains); mains, _drop = merge_alt_mains(mains, it)   # 같은 원료의 두 규격 병기(예: 세파클러/세파클러수화물 각 250mg)는 단일제
        _eng = it.get('MAIN_INGR_ENG') or ''
        if _drop:   # 영문 성분명은 식약처가 알파벳순으로 적어 한글 순서와 맞지 않음: 남긴 성분의 코드로, 그 성분 하나만 든 다른 허가의 영문명을 씀
            _ee = [code_eng.get(m[0]) for m in mains]
            _eng = '/'.join(sorted(_ee)) if all(_ee) else _eng_dedupe(_eng, len(mains))
        if len(mains) != 1:  # single-ingredient products only for salt grouping; combos get their own key
            kname = '+'.join(m[1] for m in mains) or ''
            ename = _eng.lower()
            kb, eb = kname, ename
        else:
            kname = mains[0][1]
            ename = _eng
            kb, eb = ko_base(kname), en_base(ename)
        if not kb and not eb: continue
        key = gkey(kb, eb) if len(mains) == 1 else 'combo:' + (eb or kb)
        g = groups.setdefault(key, {'key': key, 'base_ko': kb, 'base_en': eb, 'fam': {}})
        if len(mains) == 1 and len(kb) < len(g['base_ko'] or kb + 'x'): g['base_ko'] = kb
        fam_id = (it.get('ENTP_NAME') or '') + '|' + family_name(it.get('ITEM_NAME'))
        f = g['fam'].setdefault(fam_id, {'name': family_name(it.get('ITEM_NAME')), 'entp': it.get('ENTP_NAME') or '',
                                         'ingr': kname, 'ingr_en': ename, 'eng': re.sub(r'\s*\(.*?\)|\s*[\d.]+\s*(mg|g|ml|%|mcg|μg).*$', '', it.get('ITEM_ENG_NAME') or '', flags=re.I).strip(), 'entp_en': (it.get('ENTP_ENG_NAME') or '').strip(), 'items': []})
        seq = it.get('ITEM_SEQ')
        pr = price.get(str(it.get('EDI_CODE') or '').split(',')[0])
        f['items'].append({
            'seq': seq, 'name': it.get('ITEM_NAME'), 'date': d8(it.get('ITEM_PERMIT_DATE')),
            'new': (it.get('NEWDRUG_CLASS_NAME') or '') == '신약', 'cancel': (it.get('CANCEL_NAME') or '정상') != '정상',
            'cancel_name': it.get('CANCEL_NAME') or '', 'cancel_date': d8(it.get('CANCEL_DATE')),
            'etc': it.get('ETC_OTC_CODE') or '', 'edi': it.get('EDI_CODE') or '', 'atc': it.get('ATC_CODE') or '',
            'reexam': it.get('REEXAM_DATE') or '', 'dp': [d8(it.get('DATA_PROTECT_START_DATE')), d8(it.get('DATA_PROTECT_END_DATE'))],
            'imp': '수입' in (it.get('INDUTY_TYPE') or ''), 'cnsgn': it.get('CNSGN_MANUF') if it.get('CNSGN_MANUF') not in (None, 'None') else '',
            'price': ({'p': pr.get('mxCprc'), 'd': d8(str(pr.get('adtStaDd'))), 'unit': pr.get('unit'), 'pay': pr.get('payTpNm')} if pr else None),
            'mst': mat_strength(it.get('MATERIAL_NAME'), _drop),
            'img': img.get(str(seq), ''),
            'kp': sorted(kp_by.get(str(seq), []), key=lambda p: p['end'] or '9999'),
            'pt': [{'no': p.get('PTNT_NO'), 'holder': p.get('PTHD_NM'), 'reg': p.get('PTNT_REG_DT')} for p in pt_by_item.get(str(seq), []) if re.sub(r'-\d{4}$', '', p.get('PTNT_NO') or '') not in dead_no],
        })
        _it = f['items'][-1]; _st = unit_norm(item_strength(_it))
        if len(mains) == 1:   # 단일제: 품목명에 같은 함량이 여러 번 적힌 경우(1회용·수출명 병기 등) 하나로. 서로 다른 함량은 그대로 둠
            _p = [x.strip() for x in _st.split('/')]
            _u = [re.fullmatch(r'[\d.,]+\s*([A-Za-zμ%가-힣]+)', x) for x in _p]
            if len(_p) > 1 and all(_u) and not any(m.group(1).lower() in ('ml', 'l') for m in _u):   # 한 허가에 여러 함량(5mg, 10mg / 500mg, 1g). 20mg/0.2mL 같은 농도 표기는 그대로
                _q = []
                for x in _p:
                    if x.lower() not in [y.lower() for y in _q]: _q.append(x)
                _st = _q[0] if len(_q) == 1 else ', '.join(_q)   # 복합제(5/80mg)와 헷갈리지 않게 쉼표로
            elif len(_p) > 1 and len(set(_p)) == 1: _st = _p[0]
        _it['st'] = re.sub(r'^([\d.]+)(mg|μg|g|mL)/([\d.]+)\2$', r'\1/\3\2', _st)

    # DMF by base
    dmf_by = collections.defaultdict(list)
    for d in dmf:
        kb = ko_base(d.get('INGR_KOR_NAME'))
        dmf_by[kb].append({'no': d.get('DMF_PERMIT_NO'), 'ingr': d.get('INGR_KOR_NAME'), 'entp': d.get('ENTP_NAME'),
                           'mf': d.get('MNFCTR_NAME'), 'addr': d.get('MNFCTR_PLACE'), 'cty': d.get('MANUF_COUNTRY_CODE_NM'),
                           'date': d.get('DMF_PERMIT_DATE'), 'kind': d.get('NOTICE_CODE')})
    dmf_core = collections.defaultdict(list)
    for kb, L in dmf_by.items():
        dmf_core[ko_core(kb)].extend(L)
    def dmf_for(base):
        # 공식 등록 원료명 그대로 + 같은 원료의 제형(과립·펠렛 등) 등록. 화면에서는 등록 원료명별 탭으로 따로 보여 줌
        L = list(dmf_by.get(base, [])); have = {x['no'] for x in L}
        for x in dmf_core.get(ko_core(base), []):
            if x['no'] not in have: L.append(x); have.add(x['no'])
        return L

    # Orange Book
    ob = collections.defaultdict(list)
    ob_core = collections.defaultdict(list)
    ob_combo = collections.defaultdict(list)  # 복합제: 성분 조합(염 제외, 순서 무관) -> Orange Book 품목
    obp = collections.defaultdict(list); obe = collections.defaultdict(list)
    obdir = RAW + '/ob'
    if os.path.exists(obdir + '/products.txt'):
        def rd(f):
            L = open(f'{obdir}/{f}', encoding='latin-1').read().splitlines()
            h = L[0].split('~'); return [dict(zip(h, l.split('~'))) for l in L[1:] if l]
        for r in rd('patent.txt'): obp[(r['Appl_Type'], r['Appl_No'], r['Product_No'])].append(r)
        for r in rd('exclusivity.txt'): obe[(r['Appl_Type'], r['Appl_No'], r['Product_No'])].append(r)
        for r in rd('products.txt'):
            ing = r['Ingredient']
            if ';' in ing:
                ob_combo[combo_key(ing.split(';'))].append(r); continue
            ob[en_base(ing)].append(r)
            ob_core[en_core(ing)].append(r)


    TODAY_S = datetime.now(KST).strftime('%Y-%m-%d'); SOON_S = (datetime.now(KST) + timedelta(days=365)).strftime('%Y-%m-%d')
    expiring = {}
    # press headlines (not official evidence): match by brand stem / base ingredient appearing in the headline
    news = list(json.load(open(RAW + '/news/archive.json')).values()) if os.path.exists(RAW + '/news/archive.json') else []
    FORM = re.compile(r'(필름코팅정|서방정|장용정|츄어블정|구강붕해정|발포정|연질캡슐|경질캡슐|캡슐|정|주사액|주사|주|시럽|현탁액|점안액|액|산|과립|크림|연고|겔|패취|패치|좌제|흡입제|스프레이)$')
    key2g = collections.defaultdict(set)
    for key, g in groups.items():
        ks = set()
        if not key.startswith('combo:') and len(g['base_ko'] or '') >= 3: ks.add(g['base_ko'])
        if not key.startswith('combo:') and len(ko_core(g['base_ko'] or '')) >= 3: ks.add(ko_core(g['base_ko']))
        for f in g['fam'].values():
            st = FORM.sub('', re.sub(r'^(어린이|유아용)', '', f['name'].replace(' ', '')))
            if len(st) >= 3 and not re.fullmatch(r'[가-힣]{3}', st) or len(st) >= 4: ks.add(st)
        for k in ks: key2g[k].add(key)
    news_by = collections.defaultdict(list)
    for a in news:
        t = a['t']; hit = set(); L = len(t)
        isw = lambda c: c.isalnum()
        for i in range(L):
            if i and isw(t[i - 1]): continue  # must start a word
            for j in range(i + 3, min(L, i + 20) + 1):
                ks = key2g.get(t[i:j])
                if not ks: continue
                nxt = t[j] if j < L else ' '
                if isw(nxt) and nxt not in '은는이가을를의에과와도로으만': continue  # must end the word (particles allowed)
                if j + 1 < L and nxt in '은는이가을를의에과와도로으만' and isw(t[j + 1]) and t[j + 1] not in '는를로서의': continue
                hit |= ks
        for gk in hit: news_by[gk].append(a)
    index = []
    base2gid = {}
    shards = collections.defaultdict(dict)
    for key, g in groups.items():
        fams = list(g['fam'].values())
        for f in fams:
            f['items'].sort(key=lambda x: x['name'])
            act = [i for i in f['items'] if not i['cancel']]
            f['date'] = min((i['date'] for i in f['items'] if i['date']), default='')
            f['new'] = any(i['new'] for i in f['items'])
            f['cancel'] = not act
            f['exact'] = '+'.join(sorted(re.sub(r'\(.*?\)', '', f['ingr']).replace(' ', '').split('+')))
        # US originator: earliest-approved NDA for this base (Orange Book)
        if key.startswith('combo:'):
            ck = combo_key(re.split(r'/', g['base_en'] or ''))
            us_rows = ob_combo.get(ck, []) if ck else []
        else:
            us_rows = ob.get(g['base_en'], []) if g['base_en'] else []
        ndas = [r for r in us_rows if r['Appl_Type'] == 'N']
        def dkey(r):
            d = obdate(r['Approval_Date']); return d or '0000'
        us_orig = min(ndas, key=dkey) if ndas else None
        us_brand = us_orig['Trade_Name'].lower() if us_orig else ''
        for f in fams:
            f['brand_match'] = bool(us_brand) and bool(re.search(r'\b' + re.escape(us_brand) + r'\b', (f.get('eng') or '').lower()))
            f['orig'] = f['new'] or f['brand_match']
        orig_ingr = {f['exact'] for f in fams if f['orig']}
        for f in fams:
            if f['orig']: f['type'] = '오리지널'
            elif orig_ingr and f['exact'] not in orig_ingr: f['type'] = '다른 염'
            elif orig_ingr: f['type'] = '제네릭'
            else: f['type'] = ''
        # 취소·취하·유효기간만료·폐업 등 (식약처 CANCEL_NAME 이 '정상'이 아닌 품목)은 화면에서 제외.
        # 분류(오리지널/제네릭/다른 염)는 공식 오리지널 기준으로 먼저 정한 뒤 제외한다.
        g['orig_gone'] = any(f['orig'] for f in fams) and not any(f['orig'] and not f['cancel'] for f in fams)
        for f in fams:
            f['items'] = [i for i in f['items'] if not i['cancel']]
            f['date'] = min((i['date'] for i in f['items'] if i['date']), default='')
        fams = [f for f in fams if f['items']]
        if not fams:
            continue
        g['us_orig'] = ({'trade': us_orig['Trade_Name'], 'ing': us_orig['Ingredient'], 'firm': us_orig['Applicant_Full_Name'],
                         'appl': 'N' + us_orig['Appl_No'], 'date': obdate(us_orig['Approval_Date']) or '1982 이전'} if us_orig else None)
        # US (제형 표기 때문에 오렌지북과 이름이 안 맞으면 같은 원료 기준으로 한 번 더 찾음: 표시용)
        if not us_rows and g['base_en'] and not key.startswith('combo:'):
            us_rows = ob_core.get(en_core(g['base_en']), [])
        us = []
        if g['base_en']:
            for r in us_rows:
                if r.get('Type') == 'DISCN': continue  # FDA 판매중단(Discontinued) 품목 제외
                k = (r['Appl_Type'], r['Appl_No'], r['Product_No'])
                us.append({'ing': r['Ingredient'], 'trade': r['Trade_Name'], 'appl': r['Appl_Type'] + r['Appl_No'], 'prod': r['Product_No'],
                           'type': r['Appl_Type'], 'str': r['Strength'], 'df': r['DF;Route'], 'firm': r['Applicant_Full_Name'],
                           'date': obdate(r['Approval_Date']) if 'Approved Prior' not in r['Approval_Date'] else '1982 이전',
                           'rld': r['RLD'] == 'Yes', 'mkt': r['Type'],
                           'pt': [{'no': p['Patent_No'], 'exp': obdate(p['Patent_Expire_Date_Text']), 'ds': p['Drug_Substance_Flag'] == 'Y',
                                   'dp': p['Drug_Product_Flag'] == 'Y', 'use': p['Patent_Use_Code']} for p in obp.get(k, []) if (obdate(p['Patent_Expire_Date_Text']) or '') > TODAY0],
                           'ex': [{'code': e['Exclusivity_Code'], 'exp': obdate(e['Exclusivity_Date'])} for e in obe.get(k, []) if (obdate(e['Exclusivity_Date']) or '') > TODAY0]})
        dm = dmf_for(g['base_ko']) if not key.startswith('combo:') else []
        if not key.startswith('combo:'): base2gid.setdefault(g['base_ko'], hashlib.md5(key.encode()).hexdigest()[:10])
        gid = hashlib.md5(key.encode()).hexdigest()[:10]
        shard = int(gid, 16) % NSHARD
        detail = {'id': gid, 'base_ko': g['base_ko'], 'base_en': g['base_en'], 'combo': key.startswith('combo:'), 'orig_gone': g.get('orig_gone', False),
                  'fam': sorted(fams, key=lambda f: (f['type'] != '오리지널', f['cancel'], -int((f['date'] or '0').replace('-', '') or 0))),
                  'us_orig': g.get('us_orig'), 'dmf': sorted(dm, key=lambda x: x['date'] or '', reverse=True), 'us': us,
                  'news': sorted(news_by.get(key, []), key=lambda a: a['d'], reverse=True)[:15]}
        if key.startswith('combo:'):
            # 복합제: 성분별로 KDMF를 따로 (식약처 주성분 표기를 + 로 나눈 각 성분)
            comps = []
            for part in (g['base_ko'] or '').split('+'):
                b = ko_base(part)
                if b and b not in [c['base'] for c in comps]:
                    comps.append({'name': part, 'base': b, 'n': len(dmf_for(b))})   # 목록 자체는 dmf.json(9번째 칸=성분 기준명)에서 읽음
            detail['dmfc'] = comps
        shards[shard][gid] = detail
        for i, f in enumerate(detail['fam']):
            if f['cancel']: continue
            for it in f['items']:
                for p in it['kp']:
                    if p['status'] == '등록' and TODAY_S <= p['end'] <= SOON_S:
                        expiring[(gid, i, p['no'], p['type'])] = [f'{gid}_{i}', f['name'], f['ingr'], p['no'], p['type'], p['title'], p['end']]
        for i, f in enumerate(detail['fam']):
            index.append([gid, i, f['name'], f['ingr'], f['entp'], f['type'], f['date'], 1 if f['cancel'] else 0, g['base_en'], ' / '.join(fam_strengths(f)), fam_pay(f), f.get('eng') or '', f.get('entp_en') or ''])
    # combination products listed under each single ingredient they contain
    combo_by = collections.defaultdict(list); single_of = {}
    for sh in shards.values():
        for gid, d in sh.items():
            if not d['combo']:
                single_of.setdefault(d['base_ko'], []).append(d); continue
            for i, f in enumerate(d['fam']):
                act = [it for it in f['items'] if not it['cancel']] or f['items']
                st = ' / '.join(fam_strengths(f))
                for c in set(ko_base(x) for x in f['ingr'].split('+')):
                    combo_by[c].append([f'{gid}_{i}', f['name'], f['ingr'], f['entp'], f['date'], 1 if f['cancel'] else 0, st, fam_pay(f)])
    for base, ds in single_of.items():
        for d in ds: d['combos'] = sorted(combo_by.get(base, []), key=lambda r: (r[5], -int(re.sub(r'\D', '', r[4] or '') or 0)))[:400]
    os.makedirs(OUT + '/g', exist_ok=True)
    for s, d in shards.items():
        # 복합제 성분별 KDMF: 같은 조각 안에서는 성분마다 한 번만 담음 ([원료명, 제조처, 국가, DMF홀더, 등록일, 번호, 주소])
        kd = {}
        for gd in list(d.values()):
            for c in gd.get('dmfc') or []:
                if c['base'] not in kd:
                    kd[c['base']] = [[x['ingr'] or '', x['mf'] or '', x['cty'] or '', x['entp'] or '', x['date'] or '', x['no'] or '', x['addr'] or '']
                                     for x in sorted(dmf_for(c['base']), key=lambda x: x['date'] or '', reverse=True)]
        d['_kd'] = kd
        json.dump(d, open(f'{OUT}/g/{s}.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    json.dump(sorted(expiring.values(), key=lambda r: (r[6], r[1])), open(OUT + '/expiring.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    # index.json: 반복되는 문자열(원료명·허가사·영문 성분명·함량)은 사전으로 묶어 크기를 줄임 (화면에서 원래 행으로 복원)
    cols = [3, 4, 8, 9, 12]; dic = [{} for _ in cols]; rows = []
    for r in index:
        r = list(r)
        for k, c in enumerate(cols):
            v = r[c] or ''
            if v not in dic[k]: dic[k][v] = len(dic[k])
            r[c] = dic[k][v]
        rows.append(r)
    json.dump({'v': 2, 'c': cols, 'd': [list(x.keys()) for x in dic], 'rows': rows}, open(OUT + '/index.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    # KDMF 원료 제조사 / DMF 홀더 search list: [gid (ingredient page, '' if no domestic product), 원료명, 제조사, 국가, DMF 홀더, 등록일, DMF 번호]
    dmf_rows = [[base2gid.get(b, ''), d['ingr'] or '', d['mf'] or '', d['cty'] or '', d['entp'] or '', d['date'] or '', d['no'] or '', d['addr'] or '', b]
                for b, L in dmf_by.items() for d in L]
    dmf_rows.sort(key=lambda r: r[5], reverse=True)
    json.dump(dmf_rows, open(OUT + '/dmf.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    meta = {'built': datetime.now(KST).strftime('%Y.%m.%d %H:%M'), 'status': status,
            'counts': {'products': len(dtl), 'dmf': len(dmf), 'patents': len(ptnt), 'patent_info': len(pinfo), 'expiring': len(expiring), 'news': len(news), 'prices': len(price), 'groups': len(groups), 'families': len(index)}}
    json.dump(meta, open(OUT + '/meta.json', 'w', encoding='utf-8'), ensure_ascii=False)
    print(json.dumps(meta['counts']), file=sys.stderr)

if __name__ == '__main__':
    main()
