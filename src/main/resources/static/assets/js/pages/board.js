// board.js - 공지사항 게시판 (데모 데이터, 클라이언트 검색/상세 보기)
const NOTICES = [
  { no: 6, tag: '공지', title: '8월 정기 점검 안내', author: '관리자', date: '2026-08-24', views: 128,
    body: '안정적인 서비스 제공을 위해 아래 일정에 정기 점검을 진행합니다.\n\n  - 일시: 2026-08-30 (일) 02:00 ~ 04:00\n  - 내용: WAS 업데이트 및 DB 점검\n\n점검 중에는 포털 로그인이 일시 중단됩니다. 양해 부탁드립니다.' },
  { no: 5, tag: '업데이트', title: '탭 단축키 추가 (Alt+W)', author: '관리자', date: '2026-08-27', views: 96,
    body: '열려 있는 MDI 탭을 빠르게 닫는 단축키 Alt+W가 추가되었습니다.\n\n  - Ctrl+Tab / Ctrl+Shift+Tab : 다음/이전 탭 이동\n  - Alt+W : 현재 탭 닫기\n\n브라우저 예약키인 Ctrl+W는 사용할 수 없어 Alt+W로 지정되었습니다.' },
  { no: 4, tag: '보안', title: '비밀번호 저장 방식 개선', author: '관리자', date: '2026-08-27', views: 41,
    body: '계정 비밀번호를 평문으로 저장하던 방식을 bcrypt 해시로 전환했습니다.\n기존 계정은 서버 기동 시 자동으로 마이그레이션되며, 비밀번호는 변경되지 않습니다.' },
  { no: 3, tag: '안내', title: '개인화 레이아웃 자동 저장', author: '관리자', date: '2026-08-20', views: 210,
    body: '탭 구성, 순서, 활성 탭, 사이드바 접힘 상태는 자동으로 저장됩니다.\n다음 로그인 시 이어서 작업할 수 있습니다.' },
  { no: 2, tag: '공지', title: '리포트 앱 신규 출시', author: '관리자', date: '2026-08-12', views: 167,
    body: '월별 트래픽과 앱별 사용 점유율을 한눈에 볼 수 있는 리포트 앱이 출시되었습니다.\n앱 목록에서 "리포트"를 열어 확인해 보세요.' },
  { no: 1, tag: '이벤트', title: '여름 이벤트 종료 안내', author: '운영팀', date: '2026-08-08', views: 302,
    body: '6월부터 진행된 여름 이벤트가 8월 7일부로 종료되었습니다.\n참여해 주신 모든 분들께 감사드립니다.' },
];

const esc = s => String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

const bodyEl  = document.getElementById('board-body');
const emptyEl = document.getElementById('board-empty');
const detailEl  = document.getElementById('board-detail');
const searchEl  = document.getElementById('board-search');

function tagBadge(tag) {
  const cls = tag === '공지' ? 'admin' : 'user';
  return `<span class="badge ${cls}">${esc(tag)}</span>`;
}

function render(list) {
  if (!bodyEl) return;
  bodyEl.innerHTML = '';
  emptyEl.style.display = list.length ? 'none' : 'block';
  list.forEach(n => {
    const tr = document.createElement('tr');
    tr.className = 'rowlink';
    tr.innerHTML =
      `<td>${n.no}</td>` +
      `<td><b>${esc(n.title)}</b></td>` +
      `<td>${tagBadge(n.tag)}</td>` +
      `<td>${esc(n.author)}</td>` +
      `<td>${n.date}</td>` +
      `<td>${n.views}</td>`;
    tr.addEventListener('click', () => openDetail(n));
    bodyEl.appendChild(tr);
  });
}

function openDetail(n) {
  document.getElementById('detail-title').textContent = `[${n.tag}] ${n.title}`;
  document.getElementById('detail-meta').textContent = `${n.author} · ${n.date} · 조회 ${n.views}`;
  document.getElementById('detail-body').textContent = n.body;
  detailEl.style.display = 'block';
  detailEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

searchEl?.addEventListener('input', e => {
  const q = e.target.value.trim().toLowerCase();
  render(!q ? NOTICES : NOTICES.filter(n =>
    n.title.toLowerCase().includes(q) || n.author.toLowerCase().includes(q)));
});
document.getElementById('board-back')?.addEventListener('click', () => {
  detailEl.style.display = 'none';
  searchEl?.focus();
});

render(NOTICES);
