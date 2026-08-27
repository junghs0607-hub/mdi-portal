// tnb.js
import { store } from '../store/store.js';
import { api }   from '../services/api.js';
import { toast } from './toast.js';

export function initTnb() {
  const nameEl = document.getElementById('user-display-name');
  const logoutBtn = document.getElementById('btn-logout');

  store.on('user', u => { if(nameEl) nameEl.textContent = u?.displayName || u?.username || ''; });
  const u = store.get().user;
  if (nameEl) nameEl.textContent = u?.displayName || u?.username || '';

  logoutBtn?.addEventListener('click', async () => {
    if (!confirm('로그아웃 하시겠습니까?')) return;
    try {
      const d = await api.logout();          // CSRF 토큰 헤더 자동 첨부
      if (d?.success) { toast('로그아웃되었습니다.','s'); setTimeout(()=>location.replace('/login'),600); }
      else toast('로그아웃에 실패했습니다.','e');
    } catch { toast('오류가 발생했습니다.','e'); }
  });
}
