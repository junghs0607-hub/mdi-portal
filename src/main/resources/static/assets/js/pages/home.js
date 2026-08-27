// home.js - 홈 대시보드 (바로가기 그리드 + 통계)
import { api }         from '../services/api.js';
import { openApp }     from './portal-bridge.js';

const esc = s => String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

function tick() {
  const el = document.getElementById('stat-time');
  if (el) el.textContent = new Date().toLocaleTimeString('ko-KR', { hour:'2-digit', minute:'2-digit' });
}

async function init() {
  tick();
  setInterval(tick, 30000);

  const statEl = document.getElementById('stat-apps');
  const quick  = document.getElementById('quick');
  if (!quick) return;

  try {
    const r   = await api.apps();
    const apps = r?.data || [];
    if (statEl) statEl.textContent = String(apps.length);

    quick.innerHTML = '';
    if (!apps.length) {
      quick.innerHTML = '<div class="empty" style="grid-column:1/-1;padding:16px">이용 가능한 앱이 없습니다.</div>';
      return;
    }
    apps.forEach(a => {
      const b = document.createElement('button');
      b.type  = 'button';
      b.className = 'quick-tile';
      b.innerHTML =
        `<span class="q-name">${esc(a.appName)}</span>` +
        `<span class="q-desc">${esc(a.description || '')}</span>`;
      b.addEventListener('click', () => {
        // 포털 안에서는 부모에 탭 열기 요청, 단독 접근이면 포털로 이동
        if (!openApp(a.appId)) location.href = '/';
      });
      quick.appendChild(b);
    });
  } catch (e) {
    quick.innerHTML = '<div class="empty" style="grid-column:1/-1;padding:16px">앱 목록을 불러오지 못했습니다.</div>';
  }
}

init();
