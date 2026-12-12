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
  more: 'https://search.naver.com/search.naver?where=news&sort=1&query=%ED%99%98%EC%9C%A8+%EC%97%B0%EC%A4%80+%EA%B8%88%EB%A6%AC'
};
