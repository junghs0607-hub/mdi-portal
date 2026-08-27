// MDI Portal 프론트엔드 E2E 검증
// 실제 index.html + 실제 app.js(번들)를 jsdom DOM에서 구동해
// 부팅 → 개인화 복원(권한 필터) → 탭 조작 → 검색 → 자동저장까지 확인한다.
// 사용: npm install && npm test  (백엔드/DB 불필요)
const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');
const { JSDOM, VirtualConsole } = require('jsdom');

const REPO = path.resolve(__dirname, '..', '..');
const HTML = path.join(REPO, 'src/main/resources/templates/index.html');
const ENTRY = path.join(REPO, 'src/main/resources/static/assets/js/app.js');
const BUNDLE = path.join(__dirname, '.app.bundle.js');

// ① app.js 번들 (import 해결)
execSync(`"${require.resolve('esbuild/bin/esbuild').replace(/"/g, '\\"')}" "${ENTRY}" --bundle --format=iife --platform=browser --outfile="${BUNDLE}"`, { stdio: 'pipe' });

const html = fs.readFileSync(HTML, 'utf8').replace(/ th:href="[^"]*"/g, '').replace(/ th:src="[^"]*"/g, '');
const bundle = fs.readFileSync(BUNDLE, 'utf8');

// ② API 목업
const calls = { put: [] };
const APPS = [
  { appId: 'app_home',    appName: '홈',     appUrl: '/home',      appIcon: 'home',     appType: 'iframe', description: '홈 대시보드' },
  { appId: 'app_service', appName: '서비스', appUrl: '/service',   appIcon: 'settings', appType: 'iframe', description: '서비스 관리' },
  { appId: 'app_board',   appName: '게시판', appUrl: '/board.jsp', appIcon: 'list',     appType: 'jsp',    description: '공지사항' },
];
const SAVED = {
  success: true,
  data: {
    tabs: [
      // appUrl이 레거시(오래된) 값 → 복원 시 현재 앱 목록 메타데이터로 최신화되어야 함
      { tabId: 'tab_home_1',  appId: 'app_home',  appName: '홈(옛이름)', appUrl: '/home-legacy',   appType: 'iframe', appIcon: 'home', order: 0 },
      { tabId: 'tab_user_9',  appId: 'app_user',  appName: '사용자관리', appUrl: '/admin/users.jsp', appType: 'jsp', appIcon: 'users', order: 1 }, // 권한 없음 → 제거 대상
      { tabId: 'tab_board_3', appId: 'app_board', appName: '게시판',   appUrl: '/board.jsp',     appType: 'jsp',    appIcon: 'list', order: 2 },
    ],
    activeTabId: 'tab_user_9',   // 제거될 탭 → 첫 탭으로 보정되어야 함
    ui: { sidebarCollapsed: true },
  },
};

const json = o => ({ ok: true, status: 200, json: async () => o });

const vc = new VirtualConsole(); // 조용히
const dom = new JSDOM(html, { url: 'http://localhost/', runScripts: 'dangerously', pretendToBeVisual: true, virtualConsole: vc });
const { window } = dom;
const { document } = window;

window.fetch = (url, opts = {}) => {
  const u = String(url);
  if (u.includes('/api/me'))   return Promise.resolve(json({ success: true, data: { userId: 'usr_admin', username: 'admin', displayName: '관리자', role: 'ADMIN' } }));
  if (u.includes('/api/apps')) return Promise.resolve(json({ success: true, data: APPS }));
  if (u.includes('/api/personalization')) {
    if ((opts.method || 'GET').toUpperCase() === 'PUT') {
      calls.put.push(JSON.parse(opts.body));
      return Promise.resolve(json({ success: true }));
    }
    return Promise.resolve(json(SAVED));
  }
  return Promise.resolve(json({ success: true }));
};
window.confirm = () => true;
window.__PORTAL_CONFIG__ = { maxTabs: 10, debounceMs: 40, apiBase: '/api' };

let passed = 0, failed = 0;
const ok = (cond, name) => { cond ? (passed++, console.log('  ✓ ' + name)) : (failed++, console.log('  ✗ FAIL: ' + name)); };
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  window.eval(bundle);
  await sleep(150);

  console.log('— 부팅/렌더 —');
  ok(document.getElementById('user-display-name').textContent === '관리자', '사용자명 표시 (#user-display-name)');
  const items = document.querySelectorAll('#app-list-body .app-item');
  ok(items.length === 3, `앱 목록 3개 렌더 (실제 ${items.length})`);

  console.log('— 개인화 복원 (권한 필터) —');
  const tabs = document.querySelectorAll('#mdi-tabs-container .tab');
  ok(tabs.length === 2, `권한 없는 app_user 탭 제거 → 2개 (실제 ${tabs.length})`);
  ok(document.querySelector('#mdi-tabs-container .tab.active .tab-lbl')?.textContent === '홈', '무효화된 activeTabId 대신 첫 탭(홈) 활성');
  ok(document.getElementById('app-list-panel').classList.contains('collapsed'), '사이드바 collapsed 복원');
  ok(document.querySelectorAll('#mdi-frames-container .frame-wrap').length === 2, '프레임 2개 생성');
  ok(!document.getElementById('mdi-empty-state').classList.contains('show'), 'empty state 숨김');
  const lbls = document.querySelectorAll('#mdi-tabs-container .tab-lbl');
  ok(lbls.length === 2 && lbls[0].textContent === '홈' && lbls[1].textContent === '게시판', '탭 순서 보존');
  const homeIfr = document.querySelector('#mdi-frames-container .frame-wrap[data-tab-id="tab_home_1"] iframe');
  ok(homeIfr?.getAttribute('src') === '/home', `탭 메타데이터 최신화 (레거시 URL → 현재 앱 URL, 실제 ${homeIfr?.getAttribute('src')})`);
  ok(lbls[0].textContent === '홈', '레거시 탭 이름도 현재 이름으로 갱신');

  console.log('— 탭 조작 —');
  items[1].dispatchEvent(new window.Event('click', { bubbles: true }));
  await sleep(20);
  ok(document.querySelectorAll('#mdi-tabs-container .tab').length === 3, '클릭으로 새 탭 열림');
  ok(document.querySelector('.tab.active .tab-lbl')?.textContent === '서비스', '새 탭 활성화');
  items[1].dispatchEvent(new window.Event('click', { bubbles: true }));
  await sleep(20);
  ok(document.querySelectorAll('#mdi-tabs-container .tab').length === 3, '중복 탭 방지');
  ok(document.querySelectorAll('#toast-container .toast').length >= 1, '토스트 표시 (#toast-container)');

  document.querySelector('.tab.active .tab-x').dispatchEvent(new window.Event('click', { bubbles: true }));
  await sleep(20);
  ok(document.querySelectorAll('#mdi-tabs-container .tab').length === 2, '탭 닫기 동작');
  ok(!!document.querySelector('.tab.active'), '닫은 뒤 인접 탭 활성화');

  console.log('— 검색 —');
  const search = document.getElementById('app-search');
  search.value = '게시';
  search.dispatchEvent(new window.Event('input', { bubbles: true }));
  await sleep(20);
  ok(document.querySelectorAll('#app-list-body .app-item').length === 1, '검색 필터 동작');
  search.value = '';
  search.dispatchEvent(new window.Event('input', { bubbles: true }));

  console.log('— 자동 저장 (디바운스 PUT) —');
  await sleep(150);
  ok(calls.put.length >= 1, `개인화 PUT 호출됨 (${calls.put.length}회)`);
  const last = calls.put[calls.put.length - 1];
  ok(last.tabs.length === 2 && last.tabs[0].appId === 'app_home', 'PUT 페이로드에 현재 탭 상태 반영');
  ok(typeof last.activeTabId === 'string', 'PUT 페이로드에 activeTabId 포함');

  console.log('— 사이드바 토글 —');
  document.getElementById('btn-toggle-sidebar').dispatchEvent(new window.Event('click', { bubbles: true }));
  await sleep(10);
  ok(!document.getElementById('app-list-panel').classList.contains('collapsed'), '사이드바 펼침 토글');

  console.log('— 전체 탭 닫기 → empty state —');
  document.querySelectorAll('#mdi-tabs-container .tab-x').forEach(x => x.dispatchEvent(new window.Event('click', { bubbles: true })));
  await sleep(20);
  ok(document.querySelectorAll('#mdi-tabs-container .tab').length === 0, '모든 탭 닫기');
  ok(document.getElementById('mdi-empty-state').classList.contains('show'), 'empty state 표시');
  ok(document.querySelectorAll('#mdi-frames-container .frame-wrap').length === 0, '프레임 정리');

  console.log('— 부모 브리지 (내부 앱 페이지 → 포털) —');
  ok(typeof window.__portal?.openApp === 'function' && typeof window.__portal?.refreshUser === 'function', 'window.__portal 노출');
  window.__portal.openApp('app_service');
  await sleep(20);
  ok(document.querySelectorAll('#mdi-tabs-container .tab').length === 1, 'openApp으로 탭 열림');
  ok(document.querySelector('.tab.active .tab-lbl')?.textContent === '서비스', '열린 탭 활성');
  ok(window.__portal.openApp('app_user') === false, '권한 없는/없는 앱 openApp은 false');

  console.log(`\n결과: ${passed} 통과 / ${failed} 실패`);
  fs.rmSync(BUNDLE, { force: true });
  process.exit(failed ? 1 : 0);
})().catch(e => { console.error('하네스 오류:', e); process.exit(1); });
