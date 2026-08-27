// tabs.js - 탭 & 프레임 통합
// 주의: ID/클래스는 templates/index.html(신규 마크업) 기준으로 맞춤
import { store }  from '../store/store.js';
import { toast }  from '../layout/toast.js';
import { icon }   from '../app-list/icons.js';

const MAX    = window.__PORTAL_CONFIG__?.maxTabs || 10;
const track  = document.getElementById('mdi-tabs-container');
const vp     = document.getElementById('mdi-tabs-viewport');
const btnL   = document.getElementById('tab-scroll-left');
const btnR   = document.getElementById('tab-scroll-right');
const frames = document.getElementById('mdi-frames-container');
const empty  = document.getElementById('mdi-empty-state');

// drop-shield 생성 (mdi-content-area 안에 추가)
const shield = document.createElement('div');
shield.id = 'drop-shield';
document.getElementById('mdi-content-area')?.appendChild(shield);

let scrollX = 0, dragSrcIdx = null;
const cache = new Map();   // tabId -> frameEl

const esc = s => String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const uid = id => `tab_${id}_${Date.now()}_${(Math.random()*1e4|0)}`;

/* ── Public API ─────────────────────────────────────── */
export function openTab(app) {
  if (!app?.appId) return;
  const { tabs } = store.get();
  const dup = tabs.find(t => t.appId === app.appId);
  if (dup) { activate(dup.tabId); toast(`'${app.appName}'은 이미 열려있습니다.`,'i'); return; }
  if (tabs.length >= MAX) { toast(`최대 ${MAX}개 탭까지 열 수 있습니다.`,'w'); return; }
  const t = { tabId:uid(app.appId), appId:app.appId, appName:app.appName,
               appUrl:app.appUrl, appType:app.appType||'iframe', appIcon:app.appIcon||'grid' };
  store.set({ tabs:[...tabs,t], activeTabId:t.tabId });
}

export function closeTab(tabId) {
  const { tabs, activeTabId } = store.get();
  const idx = tabs.findIndex(t => t.tabId === tabId);
  if (idx < 0) return;
  const next = tabs.filter(t => t.tabId !== tabId);
  let aid = activeTabId;
  if (aid === tabId) aid = next.length ? (next[idx] ?? next[idx-1])?.tabId ?? null : null;
  store.set({ tabs: next, activeTabId: aid });
}

export function activate(tabId) {
  if (store.get().activeTabId === tabId) return;
  store.set({ activeTabId: tabId });
}

export function reorder(from, to) {
  if (from === to) return;
  const arr = [...store.get().tabs];
  arr.splice(to, 0, arr.splice(from, 1)[0]);
  store.set({ tabs: arr });
}

/* ── Init ───────────────────────────────────────────── */
export function initTabs() {
  store.on('tabs',        renderTabs);
  store.on('activeTabId', renderTabs);
  btnL?.addEventListener('click', () => scroll(-160));
  btnR?.addEventListener('click', () => scroll(+160));
  document.addEventListener('keydown', e => {
    if (e.ctrlKey && e.key==='Tab')  { e.preventDefault(); nav(e.shiftKey?-1:1); }
    // Ctrl+W는 브라우저 예약키라 가로챌 수 없음 → Alt+W 사용
    if (e.altKey && (e.key==='w' || e.key==='W')) {
      e.preventDefault();
      const { activeTabId } = store.get();
      if (activeTabId) closeTab(activeTabId);
    }
  });
  renderTabs();
}

/* ── Render ─────────────────────────────────────────── */
function renderTabs() {
  if (!track) return;
  const { tabs, activeTabId } = store.get();

  // ① 탭 바
  track.innerHTML = '';
  tabs.forEach((t, i) => track.appendChild(mkTabEl(t, i, t.tabId === activeTabId)));

  // ② 프레임 동기화
  const live = new Set(tabs.map(t => t.tabId));
  cache.forEach((el, id) => { if (!live.has(id)) { el.remove(); cache.delete(id); } });
  tabs.forEach(t => {
    if (!cache.has(t.tabId)) {
      const el = mkFrame(t);
      frames?.appendChild(el);
      cache.set(t.tabId, el);
    }
    cache.get(t.tabId).classList.toggle('active', t.tabId === activeTabId);
  });

  // ③ empty state
  empty?.classList.toggle('show', tabs.length === 0);

  updateArrows();
  scrollActive();
}

function mkTabEl(t, idx, active) {
  const el = document.createElement('div');
  el.className = 'tab' + (active ? ' active' : '');
  el.dataset.tabId = t.tabId;
  el.draggable = true;
  el.title = t.appName;
  el.innerHTML =
    `<span class="tab-ic">${icon(t.appIcon)}</span>` +
    `<span class="tab-lbl">${esc(t.appName)}</span>` +
    `<button class="tab-x" type="button" aria-label="닫기">&#x2715;</button>`;

  el.addEventListener('click', e => { if(!e.target.closest('.tab-x')) activate(t.tabId); });
  el.querySelector('.tab-x').addEventListener('click', e => { e.stopPropagation(); closeTab(t.tabId); });
  el.addEventListener('mousedown', e => { if(e.button===1){ e.preventDefault(); closeTab(t.tabId); } });

  el.addEventListener('dragstart', e => {
    dragSrcIdx = idx;
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/tab', String(idx));
    el.classList.add('dragging');
    e.stopPropagation();
  });
  el.addEventListener('dragend', () => { dragSrcIdx = null; el.classList.remove('dragging'); track.querySelectorAll('.drag-over').forEach(x=>x.classList.remove('drag-over')); });
  el.addEventListener('dragover', e => { if(dragSrcIdx===null) return; e.preventDefault(); e.stopPropagation(); el.classList.add('drag-over'); });
  el.addEventListener('dragleave', () => el.classList.remove('drag-over'));
  el.addEventListener('drop', e => { e.preventDefault(); e.stopPropagation(); el.classList.remove('drag-over'); if(dragSrcIdx!==null&&dragSrcIdx!==idx) reorder(dragSrcIdx,idx); dragSrcIdx=null; });
  return el;
}

function mkFrame(t) {
  const w = document.createElement('div');
  w.className = 'frame-wrap';
  w.dataset.tabId = t.tabId;

  const loader = document.createElement('div');
  loader.className = 'frame-loader';
  const spinnerHtml = () => `<div class="spinner"></div><p>${esc(t.appName)} 로딩 중...</p>`;
  loader.innerHTML = spinnerHtml();

  const iframe = document.createElement('iframe');
  iframe.className = 'mdi-frame';
  iframe.title = t.appName;
  iframe.src   = t.appUrl;
  iframe.setAttribute('loading','lazy');

  const showError = (code) => {
    loader.innerHTML =
      `<div class="frame-error">` +
        `<div class="frame-error-icon">&#x26A0;</div>` +
        `<div class="frame-error-title">${esc(t.appName)} 로드 실패 <span>(${esc(code)})</span></div>` +
        `<button type="button" class="frame-error-retry">다시 시도</button>` +
      `</div>`;
    loader.querySelector('.frame-error-retry')?.addEventListener('click', () => {
      loader.innerHTML = spinnerHtml();
      try { iframe.contentWindow.location.reload(); }
      catch { iframe.src = t.appUrl; }
    });
  };

  iframe.addEventListener('load', () => {
    // 같은 출처일 때만 확인 가능: 에러 페이지면 <html data-portal-error="404"> 마커가 있음
    let code = null;
    try {
      const doc = iframe.contentDocument;
      code = doc?.documentElement?.getAttribute('data-portal-error')
          || doc?.body?.getAttribute('data-portal-error')
          || null;
    } catch { /* 크로스 오리진 프레임: 내용 확인 불가 */ }
    if (code) showError(code);
    else loader.style.display = 'none';
  });
  // 프레임 자체가 실패한 경우(네트워크 오류 등)
  iframe.addEventListener('error', () => showError('ERR'));

  w.appendChild(loader);
  w.appendChild(iframe);
  return w;
}

/* ── Scroll ─────────────────────────────────────────── */
function scroll(d) {
  if (!vp||!track) return;
  const max = Math.max(0, track.scrollWidth - vp.clientWidth);
  scrollX = Math.max(0, Math.min(max, scrollX + d));
  track.style.transform = `translateX(-${scrollX}px)`;
  updateArrows();
}
function updateArrows() {
  if (!vp||!track) return;
  const ov  = track.scrollWidth > vp.clientWidth + 2;
  const max = track.scrollWidth - vp.clientWidth;
  btnL?.classList.toggle('show', ov && scrollX > 1);
  btnR?.classList.toggle('show', ov && scrollX < max - 1);
}
function scrollActive() {
  const { activeTabId } = store.get();
  if (!activeTabId || !vp) return;
  requestAnimationFrame(() => {
    const el = track?.querySelector('.tab.active');
    if (!el) return;
    const l = el.offsetLeft, r = l + el.offsetWidth;
    if (l < scrollX) scrollX = Math.max(0, l - 8);
    else if (r > scrollX + vp.clientWidth) scrollX = r - vp.clientWidth + 8;
    track.style.transform = `translateX(-${scrollX}px)`;
    updateArrows();
  });
}
function nav(d) {
  const { tabs, activeTabId } = store.get();
  if (!tabs.length) return;
  const i = tabs.findIndex(t => t.tabId === activeTabId);
  activate(tabs[(i+d+tabs.length)%tabs.length].tabId);
}

/* ── Shield (DnD용) ─────────────────────────────────── */
export function showShield(show) { shield.style.display = show ? 'block' : 'none'; }
