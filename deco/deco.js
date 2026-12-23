/* Holiday title decoration (Korea time). Day-only holidays show on the day itself;
   Seollal, Chuseok and Christmas show from a few days before.
   Lunar dates: Korea Astronomy and Space Science Institute calendar (checked 2027-2035).
   Icons: Microsoft Fluent Emoji, MIT License (see deco/LICENSE.txt). */
(function () {
  var S = document.currentScript, BASE = S ? S.src.replace(/deco\.js.*$/, '') : '../deco/';
  var LUNAR = { // year: [seollal, daeboreum, buddha, chuseok]
    2027: ['2027-02-07', '2027-02-21', '2027-05-13', '2027-09-15'],
    2028: ['2028-01-27', '2028-02-10', '2028-05-02', '2028-10-03'],
    2029: ['2029-02-13', '2029-02-27', '2029-05-20', '2029-09-22'],
    2030: ['2030-02-03', '2030-02-17', '2030-05-09', '2030-09-12'],
    2031: ['2031-01-23', '2031-02-06', '2031-05-28', '2031-10-01'],
    2032: ['2032-02-11', '2032-02-25', '2032-05-16', '2032-09-19'],
    2033: ['2033-01-31', '2033-02-14', '2033-05-06', '2033-09-08'],
    2034: ['2034-02-19', '2034-03-05', '2034-05-25', '2034-09-27'],
    2035: ['2035-02-08', '2035-02-22', '2035-05-15', '2035-09-16']
  };
  var DONGJI = { 2026: 22, 2027: 22, 2028: 21, 2029: 21, 2030: 22, 2031: 22, 2032: 21, 2033: 21, 2034: 21, 2035: 22 };
  var WD = '일월화수목금토';
  function U(y, m, d) { return Date.UTC(y, m - 1, d); }
  function P(s) { var a = s.split('-'); return U(+a[0], +a[1], +a[2]); }
  var DAY = 864e5;
  function md(t) { var d = new Date(t); return (d.getUTCMonth() + 1) + '/' + d.getUTCDate() + '(' + WD[d.getUTCDay()] + ')'; }
  function img(n) { return '<img src="' + BASE + 'img/' + n + '.png" alt="" draggable="false">'; }
  function flag() {
    return '<svg class="dk-fl" viewBox="-36 -24 72 48" aria-hidden="true"><rect x="-36" y="-24" width="72" height="48" fill="#fff"/>' +
      '<g transform="rotate(-56.3099325)"><g id="dkb2"><path id="dkb" d="M-6-25H6M-6-22H6M-6-19H6" stroke="#000" stroke-width="2"/><use href="#dkb" y="44"/></g>' +
      '<path stroke="#fff" stroke-width="1" d="M0 17v10"/><circle fill="#cd2e3a" r="12"/>' +
      '<path fill="#0047a0" d="M0-12A6 6 0 0 0 0 0A6 6 0 0 1 0 12A12 12 0 0 1 0-12z"/></g>' +
      '<g transform="rotate(-123.6900675)"><use href="#dkb2"/><path stroke="#fff" stroke-width="1" d="M0-23.5v3M0 17v3.5M0 23.5v3"/></g>' +
      '<rect x="-35.6" y="-23.6" width="71.2" height="47.2" fill="none" stroke="#d5dbe5" stroke-width=".8"/></svg>';
  }
  function sticks() { // a plain chocolate stick snack, drawn here (no product packaging or logo)
    var g = '<svg class="dk-st" viewBox="0 0 48 48" aria-hidden="true">', x = [14, 22, 30];
    for (var i = 0; i < 3; i++) g += '<g transform="rotate(' + (-14 + i * 14) + ' 24 44)"><rect x="' + (x[i] - 2.6 + (i - 1) * -2) + '" y="5" width="5.2" height="39" rx="2.6" fill="#e9c58b"/>' +
      '<rect x="' + (x[i] - 3.1 + (i - 1) * -2) + '" y="4" width="6.2" height="27" rx="3.1" fill="#6b3a22"/><rect x="' + (x[i] - 1.6 + (i - 1) * -2) + '" y="7" width="1.4" height="20" rx=".7" fill="#9a5a38"/></g>';
    return g + '</svg>';
  }
  var HG = ['<span class="dk-hg"><i>ㄱ</i><i>ㄴ</i></span>', '<span class="dk-hg"><i>ㄷ</i><i>ㄹ</i></span>'];

  // public holidays used to find the end of the Seollal and Chuseok breaks (substitute holiday rule)
  function holi(t, L) {
    var d = new Date(t), m = d.getUTCMonth() + 1, dd = d.getUTCDate(), k = m * 100 + dd;
    if ([101, 301, 505, 606, 815, 1003, 1009, 1225].indexOf(k) >= 0) return true;
    if (L) { if (t === P(L[2])) return true; for (var j = -1; j <= 1; j++) if (t === P(L[0]) + j * DAY || t === P(L[3]) + j * DAY) return true; }
    return false;
  }
  function brk(c, L) { // [first, last] day of a three-day break around c, with substitute days added
    var a = c - DAY, b = c + DAY, extra = 0;
    for (var t = a; t <= b; t += DAY) { var w = new Date(t).getUTCDay(); if (w === 0) extra++; else if (otherHoli(t, c, L)) extra++; }
    while (extra > 0) { b += DAY; var w2 = new Date(b).getUTCDay(); if (w2 !== 0 && w2 !== 6 && !holi(b, L)) extra--; }
    return [a, b];
  }
  function otherHoli(t, c, L) { // a different public holiday falling inside the break
    var d = new Date(t), k = (d.getUTCMonth() + 1) * 100 + d.getUTCDate();
    if ([101, 301, 505, 606, 815, 1003, 1009, 1225].indexOf(k) >= 0) return true;
    if (L && t === P(L[2])) return true;
    var other = (c === P(L[0])) ? P(L[3]) : P(L[0]);
    return Math.abs(t - other) <= DAY;
  }

  function pick(t) {
    var d = new Date(t), y = d.getUTCFullYear(), m = d.getUTCMonth() + 1, dd = d.getUTCDate(), k = m * 100 + dd;
    var L = LUNAR[y], R = null;
    function day(name, l, r, msg, cls) { return { l: l, r: r, h: '<b>오늘은 ' + name + '</b>' + (msg ? ' · ' + msg : ''), c: cls || '' }; }
    // day-only
    var fixed = {
      101: ['새해 첫날', img('newyear1'), img('newyear2'), '새해 복 많이 받으세요'],
      214: ['밸런타인데이', img('heart'), img('heart')],
      301: ['3·1절', flag(), flag()],
      314: ['화이트데이', img('candy'), img('candy')],
      405: ['식목일', img('tree'), img('seedling')],
      505: ['어린이날', img('balloon'), img('balloon')],
      508: ['어버이날', img('bouquet'), img('bouquet'), '감사합니다'],
      515: ['스승의날', img('tulip'), img('tulip'), '감사합니다'],
      717: ['제헌절', img('scroll'), img('scroll')],
      815: ['광복절', flag(), flag()],
      1003: ['개천절', flag(), flag()],
      1009: ['한글날', HG[0], HG[1]],
      1111: ['빼빼로데이', sticks(), sticks()]
    };
    if (L) {
      var sl = P(L[0]), cs = P(L[3]);
      // Seollal / Chuseok: the day itself first
      if (t === sl) return day('설날', img('seol'), img('seol'), '새해 복 많이 받으세요');
      if (t === cs) return day('추석', img('moon'), img('rice'), '풍성한 한가위 보내세요');
    }
    // Seollal / Chuseok break days come before other days
    if (L) {
      var list = [[P(L[0]), '설', 7, img('seol'), img('seol'), '새해 복 많이 받으세요'], [P(L[3]), '추석', 7, img('moon'), img('rice'), '풍성한 한가위 보내세요']];
      for (var i = 0; i < 2; i++) {
        var it = list[i], b = brk(it[0], L);
        if (t >= b[0] && t <= b[1]) return { l: it[3], r: it[4], h: '<b>즐거운 ' + it[1] + ' 연휴</b> · ' + it[5], c: '' };
      }
    }
    if (k === 606) return { l: '', r: '', h: '<b>오늘은 현충일</b> · 순국선열과 호국영령을 추모합니다', c: 'dk-mourn' };
    if (fixed[k]) { var f = fixed[k]; return day(f[0], f[1], f[2], f[3]); }
    if (L) {
      if (t === P(L[1])) return day('정월대보름', img('moon'), img('moon'), '소원 성취하세요');
      if (t === P(L[2])) return day('부처님오신날', img('lotus'), img('lotus'));
    }
    if (m === 12 && dd === DONGJI[y]) return day('동지', img('snowflake'), img('snowflake'));
    if (m === 12 && dd === 25) return day('크리스마스', img('xmastree'), img('snowman'), 'Merry Christmas');
    // the days before the Seollal / Chuseok breaks, then Christmas week
    if (L) {
      var list = [[P(L[0]), '설', 7, img('seol'), img('seol'), '새해 복 많이 받으세요'], [P(L[3]), '추석', 7, img('moon'), img('rice'), '풍성한 한가위 보내세요']];
      for (var i = 0; i < 2; i++) {
        var it = list[i], b = brk(it[0], L);
        if (t >= b[0] - it[2] * DAY && t < b[0]) return { l: it[3], r: it[4], h: '<b>' + it[1] + ' 연휴 ' + md(b[0]) + '~' + md(b[1]) + '</b> · D-' + Math.round((b[0] - t) / DAY), c: '' };
      }
    }
    if (m === 12 && dd >= 26) return { l: img('newyear1'), r: img('newyear2'), h: '<b>1월 1일(' + WD[new Date(U(y + 1, 1, 1)).getUTCDay()] + ') 새해 첫날</b> · D-' + (32 - dd), c: '' };
    if (m === 12 && dd >= 18 && dd < 25) return { l: img('xmastree'), r: img('snowman'), h: '<b>12월 25일(' + WD[new Date(U(y, 12, 25)).getUTCDay()] + ') 크리스마스</b> · D-' + (25 - dd), c: '' };
    return R;
  }

  function today() { var n = new Date(Date.now() + 9 * 36e5); return U(n.getUTCFullYear(), n.getUTCMonth() + 1, n.getUTCDate()); }
  // the title keeps its own display (block, flex or hidden): icons sit inline on both sides of the text
  var css = '.dk-i{display:inline-flex;align-items:center;justify-content:center;vertical-align:middle;width:.95em;height:.95em;margin:0 .28em;position:relative;top:-.06em}' +
    '.dk-h>.dk-i:first-child{margin-left:0}.dk-h>.dk-i:last-child{margin-right:0}.dk-h>.dk-tx{vertical-align:middle}' +
    '.dk-i img,.dk-i svg.dk-st{width:100%;height:100%;display:block}.dk-i svg.dk-fl{width:1.05em;height:.7em;display:block;flex:0 0 auto}' +
    '.dk-hg{display:inline-flex;gap:2px}.dk-hg i{font-style:normal;font-size:.42em;font-weight:800;line-height:1;width:1.45em;height:1.45em;display:grid;place-items:center;border-radius:4px;color:#fff;background:#2F4A7A}.dk-hg i+i{background:#e0a422}' +
    '.dk-i:has(.dk-hg){width:auto}' +
    'p.dk-g{margin:8px 0 0;text-align:center;font-size:clamp(13px,2.2vw,15px);color:#2F4A7A;line-height:1.45}p.dk-g b{font-weight:800}' +
    'p.dk-g.dk-mourn{color:#5d6778}p.dk-g+p.lead{margin-top:4px}' +
    'p.dk-g.dk-left{text-align:left;margin:2px 0 6px}' +
    '@media(max-width:420px){h1.dk-h:not(.dk-left){font-size:min(26px,7vw)}.dk-h>.dk-tx.dk-nw{white-space:nowrap}.dk-i{width:.82em;height:.82em;margin:0 .2em}.dk-i svg.dk-fl{width:.95em;height:.63em}.dk-hg{gap:1px}.dk-hg i{font-size:.36em;border-radius:3px}}';
  function apply(h1, t, after, left, nog) {
    if (!h1) return;
    var key = h1.getAttribute('data-dk-day'), r = pick(t), id = r ? r.h : '';
    if (key === id) return;
    h1.setAttribute('data-dk-day', id);
    if (h1.__dkHTML == null) { h1.__dkHTML = h1.innerHTML; h1.__dkLen = h1.textContent.trim().length; }
    var anchor = after || h1, g = anchor.nextElementSibling && anchor.nextElementSibling.classList.contains('dk-g') ? anchor.nextElementSibling : null;
    if (!r) { h1.classList.remove('dk-h'); h1.innerHTML = h1.__dkHTML; if (g) g.remove(); return; }
    h1.classList.add('dk-h'); if (left) h1.classList.add('dk-left');
    h1.innerHTML = (r.l ? '<span class="dk-i" aria-hidden="true">' + r.l + '</span>' : '') + '<span class="dk-tx"></span>' + (r.r ? '<span class="dk-i" aria-hidden="true">' + r.r + '</span>' : '');
    var tx = h1.querySelector('.dk-tx'); tx.innerHTML = h1.__dkHTML; if (h1.__dkLen <= 18) tx.classList.add('dk-nw');
    if (nog) { if (g) g.remove(); return; }
    if (!g) { g = document.createElement('p'); g.className = 'dk-g'; anchor.parentNode.insertBefore(g, anchor.nextSibling); }
    g.className = 'dk-g ' + r.c + (left ? ' dk-left' : ''); g.innerHTML = r.h;
  }
  function addCss() { if (document.getElementById('dk-css')) return; var s = document.createElement('style'); s.id = 'dk-css'; s.textContent = css; document.head.appendChild(s); }
  window.PMHDeco = { pick: pick, apply: function (h1, ymd, o) { o = o || {}; addCss(); apply(h1, ymd ? P(ymd) : today(), o.after || null, !!o.left, !!o.noGreeting); } };
  // script attributes: data-sel = the title, data-after = where the greeting line goes (default: right after the title), data-left = left-aligned title
  function run() { try { addCss(); var sel = S.getAttribute('data-sel') || 'main h1', af = S.getAttribute('data-after'); apply(document.querySelector(sel), today(), af ? document.querySelector(af) : null, S.hasAttribute('data-left')); } catch (e) { } }
  if (S && S.hasAttribute('data-auto')) {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
    setInterval(run, 60000); document.addEventListener('visibilitychange', function () { if (!document.hidden) run(); });
  }
})();
