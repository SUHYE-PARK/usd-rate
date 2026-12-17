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
  jp: {
    name: '일본은행 정책금리',
    official: { title: '일본은행 금융정책 (공식)', press: '일본은행', url: 'https://www.boj.or.jp/en/mopo/index.htm' }
  },
  ea: {
    name: '유럽중앙은행 정책금리',
    official: { title: '유럽중앙은행 금리 결정 (공식)', press: '유럽중앙은행', url: 'https://www.ecb.europa.eu/mopo/decisions/html/index.en.html' }
  },
  cn: {
    name: '중국 인민은행 정책금리',
    official: { title: '중국 인민은행 (공식)', press: '중국 인민은행', url: 'https://www.pbc.gov.cn/en/' }
  },
  moreBy: {
    'JPY(100)': 'https://search.naver.com/search.naver?where=news&sort=1&query=%EC%97%94%ED%99%94+%ED%99%98%EC%9C%A8+%EC%9D%BC%EB%B3%B8%EC%9D%80%ED%96%89',
    EUR: 'https://search.naver.com/search.naver?where=news&sort=1&query=%EC%9C%A0%EB%A1%9C+%ED%99%98%EC%9C%A8+%EC%9C%A0%EB%9F%BD%EC%A4%91%EC%95%99%EC%9D%80%ED%96%89',
    CNH: 'https://search.naver.com/search.naver?where=news&sort=1&query=%EC%9C%84%EC%95%88%ED%99%94+%ED%99%98%EC%9C%A8+%EC%9D%B8%EB%AF%BC%EC%9D%80%ED%96%89'
  },
  more: 'https://search.naver.com/search.naver?where=news&sort=1&query=%ED%99%98%EC%9C%A8+%EC%97%B0%EC%A4%80+%EA%B8%88%EB%A6%AC'
};
