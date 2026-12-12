// 손으로 고칠 일이 거의 없는 설정만 둡니다.
// 금리 숫자와 기사는 update_outlook.py 가 매일 live.js 에 자동으로 채웁니다.
window.OUTLOOK = {
  us: {
    name: '미국 연준 기준금리',
    official: { title: '연준 금리 결정·성명 (공식)', press: '미국 연준', url: 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm' }
  },
  kr: {
    name: '한국은행 기준금리',
    official: { title: '한국은행 통화정책방향 (공식)', press: '한국은행', url: 'https://www.bok.or.kr/portal/singl/baseRate/list.do?dataSeCd=01&menuNo=200643' }
  },
  // 앞으로의 전망 (공식 발표·중립 언론 기준)
  // 평일 하루 두 번 Claude 예약 작업이 공식 발표를 확인해 이 블록을 고칩니다.
  //   asOf    : 내용을 마지막으로 바꾼 날 (새 발표를 반영한 날)
  //   checked : 새 발표가 있는지 마지막으로 확인한 시각 (KST)
  // 확인이 4일 넘게 끊기거나, asOf 뒤에 미국·한국 금리가 바뀌면 화면에서 자동으로 숨깁니다.
  view: {
    asOf: '2026-12-12',
    checked: '2026-12-12 20:00',
    maxCheckAgeDays: 4,
    fed: { dot2027: 4.6, hikes: '두 번 정도', pce2026: 3.7, pce2027: 2.4 },
    krCpi: { month: '11월', rate: 2.7, trend: '석 달째 조금씩 낮아지는 중', core: 2.9 },
    bok: { cpi2027: 2.4, growth2027: 4.1, dots: '3.50%(8명분)·3.75%(7명분)', likely: '내년 2월쯤 한 번 더 올려 3.50%' },
    fx: {
      down: '증권사 10곳 중 7곳은 내년 중 1,200원대까지 내려갈 수 있다고 보고, 골드만삭스는 내년 말 1,280원을 예상해요',
      downWhy: '반도체 수출로 달러가 꾸준히 들어오고 한국 경제가 좋아진다는 이유예요',
      up: '우리은행은 1,340~1,540원 사이에서 점점 올라 내년 4분기엔 평균 1,460원까지 갈 수 있다고 봐요'
    },
    // 공식 기관·주요 언론사만
    sources: [
      { title: '연준 12월 경제전망표', url: 'https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20261209.htm' },
      { title: '한국은행 경제전망(11월)', url: 'https://www.bok.or.kr/eng/bbs/E0000634/view.do?menuNo=400069&nttId=11067094' },
      { title: '아시아경제: 11월 소비자물가 2.7%', url: 'https://view.asiae.co.kr/article/2026120208084934627' },
      { title: '파이낸셜뉴스: 한은, 내년 1~2회 인상 무게', url: 'https://www.fnnews.com/news/202612101811148101' },
      { title: '이데일리: 증권사 10곳 중 7곳 내년 1200원대', url: 'https://tv.edaily.co.kr/News/NewsRead?NewsId=01685926645642112&Kind=257' },
      { title: '서울경제: 골드만 내년 1280원', url: 'https://m.sedaily.com/article/20118264' },
      { title: '한국경제: 우리은행 내년 1400원대', url: 'https://www.hankyung.com/article/2026111601641' }
    ]
  },
  more: 'https://search.naver.com/search.naver?where=news&sort=1&query=%ED%99%98%EC%9C%A8+%EC%97%B0%EC%A4%80+%EA%B8%88%EB%A6%AC'
};
