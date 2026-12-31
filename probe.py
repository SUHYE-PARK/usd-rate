import urllib.request, re, time
UA={'User-Agent':'Mozilla/5.0 (usd-rate page updater)'}
def g(u):
    t=time.time(); r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40); b=r.read().decode('utf-8','replace'); print(r.status,round(time.time()-t,1),r.url); return b
b=g('https://www.pbc.gov.cn/zhengcehuobisi/125207/125213/125440/3876551/index.html')
m=[x for x in re.finditer(r'<a [^>]*href="([^"]+)"[^>]*>([^<]*(?:LPR|报价利率)[^<]*)</a>(.{0,200})',b,re.S)]
for x in m[:6]: print(repr(x.group(0)[:500]))
a=[x for x in m if '公告' in x.group(2) or '月' in x.group(2)][0].group(1)
t=g(urllib.parse.urljoin('https://www.pbc.gov.cn/',a))
p=re.sub(r'<[^>]+>','',re.sub(r'(?s)<(script|style).*?</\1>','',t))
for x in re.finditer(r'1年期LPR',p): print(repr(p[max(0,x.start()-200):x.end()+150]))
for q in re.findall(r'<meta[^>]*Date[^>]*>',t): print(q)
