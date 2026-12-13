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
if [ -n "${DATAGOKR_KEY:-}" ]; then
  for s in ob dmf ptnt pinfo list dtl hira; do python3 -I $R/drug-build/fetch.py $s; done
else
  echo "::warning::DATAGOKR_KEY secret is not set: rebuilding from the last saved data"
fi
python3 -I $R/drug-build/news.py || echo "news failed (last headlines kept)"
python3 -I $R/drug-build/build.py || { echo "::error::build failed: the published site is left as it was"; exit 1; }
python3 -I $R/drug-build/intl.py || echo "overseas lists failed (page shows domestic data only)"
save(){ # $1 branch, $2 directory whose files become the branch's only commit
  local T=$RUNNER_TEMP/wt-$1; rm -rf $T
  git -C $R worktree add -q --detach $T && cd $T && git checkout -q --orphan tmp-$1 && git rm -rqf . 2>/dev/null
  cp -r $2/. $T/ && git add -A && git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" commit -qm "$1 $(TZ=Asia/Seoul date '+%F %H:%M KST')" && git push -qf origin HEAD:refs/heads/$1
  local rc=$?; cd $R; git worktree remove --force $T; return $rc
}
mkdir -p $RUNNER_TEMP/rawpkg && tar -czf $RUNNER_TEMP/rawpkg/raw.tar.gz -C $W --exclude='*.old' raw status.json
save drug-raw $RUNNER_TEMP/rawpkg || exit 1
save drug-site $W/site || exit 1
echo "saved"
