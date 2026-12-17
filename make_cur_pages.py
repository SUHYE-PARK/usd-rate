"""Make /jpy/, /eur/, /cny/ copies of the rate page (index.html).

Each copy is the same page with its own title and link preview (KakaoTalk, Band
and others read these tags without running scripts), a <base> so every file
still loads from the site root, and window.__CUR so the page shows that
currency. Run after the page version is stamped so the copies carry the same
version as index.html.
"""
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://suhye-park.github.io/usd-rate/'
PAGES = {
    'jpy': ('JPY', '엔화', '일본 엔화(100엔)'),
    'eur': ('EUR', '유로', '유럽 유로'),
    'cny': ('CNH', '위안화', '중국 위안화'),
}


def main():
    src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    for folder, (code, name, long_name) in PAGES.items():
        s = src.replace('<head>\n', '<head>\n<base href="../">\n<script>window.__CUR="%s";</script>\n' % code, 1)
        s = s.replace('달러 송금환율', name + ' 송금환율')
        s = s.replace('미국 달러 송금', long_name + ' 송금')
        s = s.replace('content="%s"' % SITE, 'content="%s%s/"' % (SITE, folder))
        s = re.sub(r'%sog\.png\?v=\d+' % re.escape(SITE), '%sog-%s.png?v=1' % (SITE, folder), s)
        os.makedirs(os.path.join(ROOT, folder), exist_ok=True)
        open(os.path.join(ROOT, folder, 'index.html'), 'w', encoding='utf-8').write(s)
        print(folder, 'written')


if __name__ == '__main__':
    main()
