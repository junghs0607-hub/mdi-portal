// report.js - 통계 리포트 (CSS 바 차트 + conic-gradient 도넛, 외부 라이브러리 없음)
const MONTHLY = [
  { m: '3월',  v: 6_120 }, { m: '4월', v: 7_480 }, { m: '5월', v: 7_020 },
  { m: '6월',  v: 9_310 }, { m: '7월', v: 10_850 }, { m: '8월', v: 12_480 },
];
const SHARE = [
  { name: '홈',     pct: 42, color: '#2563eb' },
  { name: '게시판', pct: 23, color: '#7c3aed' },
  { name: '리포트', pct: 18, color: '#0ea5e9' },
  { name: '서비스', pct: 11, color: '#22c55e' },
  { name: '기타',   pct: 6,  color: '#94a3b8' },
];
const EVENTS = [
  { time: '14:22', text: '관리자 로그인',        ok: true },
  { time: '13:58', text: '개인화 설정 저장',      ok: true },
  { time: '13:41', text: '게시판 조회',           ok: true },
  { time: '12:17', text: '헬스체크 타임아웃 1회', ok: false },
  { time: '11:03', text: '사용자 정보 갱신',      ok: true },
];

const esc = s => String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

function renderMonthly() {
  const el = document.getElementById('monthly-chart');
  if (!el) return;
  const max = Math.max(...MONTHLY.map(x => x.v));
  el.innerHTML = '';
  MONTHLY.forEach(({ m, v }) => {
    const row = document.createElement('div');
    row.className = 'bar-row';
    row.innerHTML =
      `<span>${m}</span>` +
      `<div class="bar"><span style="width:0"></span></div>` +
      `<span style="text-align:right;color:var(--t1);font-weight:600">${v.toLocaleString()}</span>`;
    el.appendChild(row);
    requestAnimationFrame(() => {
      row.querySelector('.bar > span').style.width = Math.round(v / max * 100) + '%';
    });
  });
}

function renderDonut() {
  const donut  = document.getElementById('usage-donut');
  const legend = document.getElementById('usage-legend');
  if (!donut || !legend) return;

  // conic-gradient용 누적 구간 생성
  let acc = 0;
  const stops = SHARE.map(s => {
    const from = acc; acc += s.pct;
    return `${s.color} ${from}% ${acc}%`;
  });
  donut.style.background = `conic-gradient(${stops.join(',')})`;

  legend.innerHTML = SHARE.map(s =>
    `<div><span class="dot" style="background:${s.color}"></span>${esc(s.name)} <b style="color:var(--t1)">${s.pct}%</b></div>`
  ).join('');
}

function renderEvents() {
  const el = document.getElementById('events-body');
  if (!el) return;
  el.innerHTML = EVENTS.map(e =>
    `<tr><td style="color:var(--t3)">${e.time}</td><td>${esc(e.text)}</td>` +
    `<td><span class="badge ${e.ok ? 'ok' : 'off'}">${e.ok ? '정상' : '주의'}</span></td></tr>`
  ).join('');
}

renderMonthly();
renderDonut();
renderEvents();
