// 금리 · 전망 · 기사 링크 (손으로 업데이트하는 파일)
// data.js 와 달리 자동으로 바뀌지 않습니다. 회의 결과가 나오면 이 파일의 숫자만 고치면 됩니다.
window.OUTLOOK = {
  asOf: '2026-12-12',

  us: {
    name: '미국 연준 기준금리',
    rate: '4.00~4.25%',
    upper: 4.25,
    last: '2026-12-09',
    lastMove: '+0.25%p 인상 (만장일치)',
    next: '2027-01-27',            // FOMC 1월 26~27일 회의, 발표는 27일 (한국 시간 28일 새벽)
    nextLabel: '1월 26~27일 FOMC',
    guide: '점도표: 2027년 말 중간값 4.6% (내년 두 번 더 인상 예상)',
    links: [
      { title: '美 Fed, 내년 최대 3회 인상 열어놨다… [심성미의 중앙은행 워치]', press: '한국경제', date: '2026-12-10', url: 'https://www.hankyung.com/article/202612101322i' },
      { title: '연준 FOMC 일정·성명 (공식)', press: '미국 연준', url: 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm' }
    ]
  },
  kr: {
    name: '한국은행 기준금리',
    rate: '3.25%',
    upper: 3.25,
    last: '2026-11-26',
    lastMove: '+0.25%p 인상 (올해 세 번째)',
    next: '2027-01-14',
    nextLabel: '1월 14일 금통위',
    guide: '금통위원 6개월 뒤 금리 전망 중간값 3.50%',
    links: [
      { title: '금통위, 기준금리 연 3.25%로 인상 결정', press: '서울신문', date: '2026-11-26', url: 'https://www.seoul.co.kr/news/economy/finance/2026/11/26/20261126500036' },
      { title: '통화정책방향 2026.11.26 (공식)', press: '한국은행', url: 'https://www.bok.or.kr/portal/bbs/P0000559/view.do?menuNo=200690&nttId=11067084' }
    ]
  },
  gap: {
    links: [
      { title: '금리 인상에도 환율 보합…국고채는 매파 점도표에 상승 [김혜란의 FX]', press: '서울경제', date: '2026-12-10', url: 'https://m.sedaily.com/article/20119477' }
    ]
  },

  // 기관 전망 (매매기준율에 해당하는 시장 환율, 분기 평균)
  forecast: {
    source: 'KB국민은행 KB Think 「2027년 연간 경제 및 금융시장 전망」 (2026.11.26)',
    url: 'https://kbthink.com/investment/fx/monthly/261126-1.html',
    year: 2027,
    avg: 1320,
    range: [1270, 1380],
    quarters: [1350, 1340, 1310, 1280],
    others: '골드만삭스 2027년 말 1,250원 아래 가능성 · OCBC 2027년 말 1,260원 방향'
  },

  more: 'https://search.naver.com/search.naver?where=news&sort=1&query=%ED%99%98%EC%9C%A8+%EC%97%B0%EC%A4%80+%EA%B8%88%EB%A6%AC'
};
