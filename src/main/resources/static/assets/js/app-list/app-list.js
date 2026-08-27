// app-list.js
import { store }             from '../store/store.js';
import { openTab, showShield } from '../mdi/tabs.js';
import { icon20 }            from './icons.js';
import { toast }             from '../layout/toast.js';

const listEl   = document.getElementById('app-list-body');
const searchEl = document.getElementById('app-search');
const sideEl   = document.getElementById('app-list-panel');
const toggleEl = document.getElementById('btn-toggle-sidebar');
const overlay  = document.getElementById('drag-overlay');

let _app = null;   // 드래그 중인 앱

const esc = s => String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

export function initAppList() {
  store.on('apps', render);
  store.on('tabs', render);
  store.on('ui',   s => {
    sideEl?.classList.toggle('collapsed', !!s?.sidebarCollapsed);
    overlay?.classList.toggle('no-side',  !!s?.sidebarCollapsed);
  });

  searchEl?.addEventListener('input', e => filter(e.target.value.trim()));
  toggleEl?.addEventListener('click',  toggleSidebar);

  // ── 드롭존: shield ──
  const shield = document.getElementById('drop-shield');
  if (shield) {
    shield.addEventListener('dragover',  e => { e.preventDefault(); e.dataTransfer.dropEffect='copy'; });
    shield.addEventListener('dragenter', e => e.preventDefault());
    shield.addEventListener('drop', e => {
      e.preventDefault();
      drop(e);
    });
  }

  // ── 드롭존: 탭바 ──
  const tabBar = document.getElementById('mdi-tab-bar');
  if (tabBar) {
    tabBar.addEventListener('dragover',  e => { if(!_app) return; e.preventDefault(); e.dataTransfer.dropEffect='copy'; });
    tabBar.addEventListener('drop', e => { if(!_app) return; e.preventDefault(); drop(e); });
  }

  // ── 드롭존: empty state ──
  const emptyEl = document.getElementById('mdi-empty-state');
  if (emptyEl) {
    emptyEl.addEventListener('dragover',  e => { if(!_app) return; e.preventDefault(); e.dataTransfer.dropEffect='copy'; });
    emptyEl.addEventListener('drop', e => { if(!_app) return; e.preventDefault(); drop(e); });
  }

  render();
}

function render() {
  const { apps } = store.get();
  draw(apps);
}

function draw(apps) {
  if (!listEl) return;
  listEl.innerHTML = '';
  if (!apps?.length) {
    listEl.innerHTML = '<div style="padding:20px;text-align:center;color:#94a3b8;font-size:13px">앱이 없습니다</div>';
    return;
  }
  apps.forEach(a => listEl.appendChild(mkItem(a)));
}

function mkItem(app) {
  const { tabs } = store.get();
  const isOpen   = tabs.some(t => t.appId === app.appId);

  const el = document.createElement('div');
  el.className  = 'app-item' + (isOpen ? ' open' : '');
  el.draggable  = true;
  el.tabIndex   = 0;
  el.dataset.id = app.appId;
  el.setAttribute('role','button');
  el.setAttribute('aria-label', app.appName + ' 열기');

  el.innerHTML =
    `<div class="app-ic">${icon20(app.appIcon)}</div>` +
    `<div class="app-info">` +
      `<div class="app-name">${esc(app.appName)}</div>` +
      `<div class="app-desc">${esc(app.description)}</div>` +
    `</div>` +
    (isOpen ? '<div class="app-dot"></div>' : '');

  el.addEventListener('click',   () => openTab(app));
  el.addEventListener('keydown', e => { if(e.key==='Enter'||e.key===' '){ e.preventDefault(); openTab(app); } });

  el.addEventListener('dragstart', e => {
    _app = app;
    e.dataTransfer.effectAllowed = 'copy';
    e.dataTransfer.setData('text/plain', app.appId);
    el.classList.add('dragging');
    showShield(true);
    requestAnimationFrame(() => overlay?.classList.add('show'));
  });

  el.addEventListener('dragend', () => {
    el.classList.remove('dragging');
    overlay?.classList.remove('show');
    showShield(false);
    setTimeout(() => { _app = null; }, 80);
  });

  return el;
}

function drop(e) {
  overlay?.classList.remove('show');
  showShield(false);

  let app = _app;
  if (!app) {
    const id = e.dataTransfer?.getData('text/plain');
    if (id) app = store.get().apps.find(a => a.appId === id);
  }
  if (app) openTab(app);
  else toast('앱 데이터를 찾을 수 없습니다.','e');
  _app = null;
}

function filter(q) {
  const { apps } = store.get();
  if (!q) { draw(apps); return; }
  const ql = q.toLowerCase();
  draw(apps.filter(a => a.appName.toLowerCase().includes(ql) || (a.description||'').toLowerCase().includes(ql)));
}

function toggleSidebar() {
  const { ui } = store.get();
  store.set({ ui: { ...ui, sidebarCollapsed: !ui.sidebarCollapsed } });
}
