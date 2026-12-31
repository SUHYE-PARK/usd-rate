import urllib.request, urllib.error, re, io, zipfile
from concurrent.futures import ThreadPoolExecutor
UA={'User-Agent':'Mozilla/5.0 (usd-rate page updater)'}
B='https://stats.bis.org/api/'
U={
'v1':B+'v1/data/WS_CBPOL/D.JP/all?startPeriod=2026-12-01&format=csv',
'v2':B+'v2/data/dataflow/BIS/WS_CBPOL/1.0/D.JP?startPeriod=2026-12-01&format=csv',
'v2c':B+'v2/data/dataflow/BIS/WS_CBPOL/1.0/D.CN?c%5BTIME_PERIOD%5D=ge:2026-12-01&format=csv',
'v2multi':B+'v2/data/dataflow/BIS/WS_CBPOL/1.0/D.XM?lastNObservations=20&format=csv',
'bulk':'https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip',
'ecb':'https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?startPeriod=2026-06-01&format=csvdata',
'boj':'https://www.boj.or.jp/en/',
'bojlist':'https://www.boj.or.jp/en/mopo/mpmdeci/state_2026/index.htm',
'pbc':'https://www.pbc.gov.cn/en/3688229/3688335/3883798/index.html',
'pbccn':'https://www.pbc.gov.cn/zhengcehuobisi/125207/125213/125440/3876551/index.html',
}
def go(k):
    try:
        with urllib.request.urlopen(urllib.request.Request(U[k],headers=UA),timeout=40) as r: return k,r.status,dict(r.headers),r.read()
    except urllib.error.HTTPError as e: return k,e.code,dict(e.headers),e.read()
    except Exception as e: return k,'ERR',{},repr(e).encode()
for k,s,h,b in ThreadPoolExecutor(10).map(go,U):
    print('=====',k,s,len(b),h.get('Content-Type'),h.get('Server'),h.get('Retry-After'))
    if k=='bulk' and s==200:
        z=zipfile.ZipFile(io.BytesIO(b)); n=z.namelist()[0]; print(n)
        L=z.read(n).decode('utf-8','replace').splitlines(); print(L[0]); print('\n'.join([l[:300] for l in L if re.search(r'(^|,)"?(JP|CN|XM)\b',l) and '2026-12-2' in l][-12:])); continue
    t=b.decode('utf-8','replace')
    if k.startswith('boj'):
        t=re.sub(r'(?s)<script.*?</script>','',t)
        for m in re.finditer(r'(?i)complementary deposit|call rate to remain|Guideline for Money',t): print('  ..',repr(t[max(0,m.start()-200):m.end()+350]))
    else: print(t[:700],'\n ...\n',t[-900:])
