#!/bin/bash
# GitHub Actions: refresh the drug search site's data from official sources and save it.
#  - raw downloads + status.json live (compressed) on branch drug-raw; the built site lives on branch drug-site.
#  - A source that fails keeps its last good copy (status.json records it; the page shows a warning).
#  - Without the DATAGOKR_KEY secret nothing is downloaded: the site is rebuilt from the last saved data.
set -u
R=$GITHUB_WORKSPACE; W=$RUNNER_TEMP/drug; export DRUG_BASE=$W RUN_ID=gh-$GITHUB_RUN_ID
mkdir -p $W/site
cp $R/drug-build/index.html $W/site/index.html
git -C $R fetch -q --depth 1 origin drug-raw && git -C $R show FETCH_HEAD:raw.tar.gz | tar -xz -C $W || echo "no saved raw data"
# Retry slots (12:20 / 18:20 KST): run only if the last run left a source failed.
if [ "${SLOT:-}" = retry ]; then
  # (only the official domestic sources count: the overseas FDA list never downloads from GitHub's servers, so it must not trigger a full rerun)
  if [ -f $W/status.json ] && ! grep -q '"ok": false' $W/status.json; then
    echo "all sources fine at the last run: nothing to retry"; echo "skip=1" >> "${GITHUB_OUTPUT:-/dev/null}"; exit 0
  fi
fi
failed(){ python3 -c "import json;print(' '.join(k for k,v in json.load(open('$W/status.json')).items() if not v.get('ok')))" 2>/dev/null; }
# Downloads share a time budget so that a source that hangs (the portal sometimes stops answering for hours) cannot
# use up the whole job: the site is still rebuilt from what was received, and the hung source keeps its last good copy.
T0=$(date +%s); BUDGET=${FETCH_BUDGET_MIN:-235}
left(){ echo $(( BUDGET - ( $(date +%s) - T0 ) / 60 )); }
fetch1(){ # $1 source, $2 minutes allowed (also at most what is left of the budget)
  local m=$(left); [ "$2" -lt "$m" ] && m=$2
  if [ "$m" -lt 3 ]; then cut_off $1 "시간 초과로 이번 갱신에서 받지 못함"; return; fi
  timeout -k 30 ${m}m python3 -I $R/drug-build/fetch.py $1; local rc=$?
  if [ $rc -eq 124 ] || [ $rc -eq 137 ]; then cut_off $1 "API 응답 지연(${m}분 초과)"; fi
}
cut_off(){ # record a source stopped by the time limit exactly as fetch.py records a failure, and keep its last good copy
  [ -d $W/raw/$1 ] || { [ -d $W/raw/$1.old ] && mv $W/raw/$1.old $W/raw/$1; }
  python3 - "$W" "$1" "$2" <<'PY'
import json, os, sys
W, src, why = sys.argv[1:4]
LABEL = {'dtl': '식약처 의약품 제품 허가정보', 'dmf': '식약처 원료의약품 DMF', 'ptnt': '식약처 의약품 국내 특허현황',
         'hira': '심평원 약가기준정보', 'list': '식약처 의약품 제품 허가 목록', 'pinfo': '식약처 의약품 특허정보', 'ob': 'FDA Orange Book'}
f = f'{W}/status.json'; st = json.load(open(f)) if os.path.exists(f) else {}
p = st.get(src, {})
st[src] = {'label': LABEL.get(src, src), 'ok': False, 'last_ok': p.get('last_ok', ''), 'rows': p.get('rows', 0), 'error': why}
json.dump(st, open(f, 'w'), ensure_ascii=False, indent=1); print(src, st[src], flush=True)
PY
}
if [ -n "${DATAGOKR_KEY:-}" ]; then
  SRCS="ob dmf ptnt pinfo list dtl hira"
  # a retry slot downloads again only the sources that failed at the last run; the others keep their fresh copy
  if [ "${SLOT:-}" = retry ]; then SRCS=$(failed); echo "retry slot: downloading again only $SRCS"; fi
  for s in $SRCS; do
    case $s in dtl) lim=120;; pinfo) lim=90;; hira) lim=75;; list) lim=60;; *) lim=45;; esac
    fetch1 $s $lim
  done
  # second try for any source that failed (sites are sometimes briefly down), only if time is left; the last good copy is kept otherwise
  F=$(failed); if [ -n "$F" ] && [ "$(left)" -gt 30 ]; then echo "retrying after 10 minutes: $F"; sleep 600; for s in $F; do RUN_ID=$RUN_ID-2 fetch1 $s 45; done; fi
else
  echo "::warning::DATAGOKR_KEY secret is not set: rebuilding from the last saved data"
fi
# FDA Orange Book: fda.gov does not serve GitHub's servers. If our own download failed, use the copy downloaded
# normally from FDA by the other refresh (branch drug-ob), when it is newer than what we have.
python3 - "$W" "$R" <<'PY' || echo "Orange Book copy not used"
import json, os, subprocess, sys
W, R = sys.argv[1], sys.argv[2]
st = json.load(open(f'{W}/status.json')) if os.path.exists(f'{W}/status.json') else {}
ob = st.get('ob', {})
if ob.get('ok'): sys.exit(0)
if subprocess.run(['git', '-C', R, 'fetch', '-q', '--depth', '1', 'origin', 'drug-ob']).returncode: sys.exit(1)
show = lambda f: subprocess.run(['git', '-C', R, 'show', 'FETCH_HEAD:' + f], capture_output=True, check=True).stdout
last = json.loads(show('ob_status.json'))['last_ok']
def key(t): return t.replace('.', '').replace(':', '').replace(' ', '')
if ob.get('last_ok') and key(last) <= key(ob['last_ok']):
    # the copy is the one already in use: it is still the latest official FDA download, so do not show a failure while it is recent (3 days)
    import datetime
    age = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=9) - datetime.datetime.strptime(ob['last_ok'], '%Y.%m.%d %H:%M')
    if age <= datetime.timedelta(days=3):
        st['ob'] = dict(ob, ok=True); json.dump(st, open(f'{W}/status.json', 'w'), ensure_ascii=False, indent=1)
        print('Orange Book copy of', ob['last_ok'], 'still current')
    else: print('Orange Book copy is not newer')
    sys.exit(0)
os.makedirs(f'{W}/raw/ob', exist_ok=True)
for f in ('products.txt', 'patent.txt', 'exclusivity.txt'): open(f'{W}/raw/ob/{f}', 'wb').write(show(f))
st['ob'] = {'label': 'FDA Orange Book', 'ok': True, 'last_ok': last, 'rows': sum(1 for _ in open(f'{W}/raw/ob/products.txt', 'rb'))}
json.dump(st, open(f'{W}/status.json', 'w'), ensure_ascii=False, indent=1)
print('Orange Book from FDA download of', last)
PY
python3 -I $R/drug-build/news.py || echo "news failed (last headlines kept)"
if ! python3 -I $R/drug-build/build.py; then
  # never fail the job: the site keeps showing the last good data (the weekly check reports lasting problems)
  echo "::warning::build failed: the published site is left as it was"; echo "skip=1" >> "${GITHUB_OUTPUT:-/dev/null}"; exit 0
fi
python3 $R/drug-build/intl.py || echo "overseas lists failed (page shows domestic data only)"
python3 -I $R/drug-build/newp.py || echo "new-approvals list failed (home tab hidden)"
save(){ # $1 branch, $2 directory whose files become the branch's only commit
  local T=$RUNNER_TEMP/wt-$1; rm -rf $T
  git -C $R worktree add -q --detach $T && cd $T && git checkout -q --orphan tmp-$1 && git rm -rqf . 2>/dev/null
  cp -r $2/. $T/ && git add -A && git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" commit -qm "$1 $(TZ=Asia/Seoul date '+%F %H:%M KST')"
  local rc=1; for i in 1 2 3 4 5; do git push -qf origin HEAD:refs/heads/$1 && { rc=0; break; }; sleep $((i * 20)); done
  cd $R; git worktree remove --force $T; return $rc
}
mkdir -p $RUNNER_TEMP/rawpkg && tar -czf $RUNNER_TEMP/rawpkg/raw.tar.gz -C $W --exclude='*.old' raw status.json
save drug-raw $RUNNER_TEMP/rawpkg || echo "::warning::could not save raw data (next run starts from the previous copy)"
save drug-site $W/site || { echo "::warning::could not save the site: the published site is left as it was"; echo "skip=1" >> "${GITHUB_OUTPUT:-/dev/null}"; exit 0; }
echo "saved"
