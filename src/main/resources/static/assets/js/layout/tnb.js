// tnb.js
import { store } from '../store/store.js';
import { toast } from './toast.js';

export function initTnb() {
  const nameEl = document.getElementById('user-name');
  const logoutBtn = document.getElementById('btn-logout');

  store.on('user', u => { if(nameEl) nameEl.textContent = u?.displayName || u?.username || ''; });
  const u = store.get().user;
  if (nameEl) nameEl.textContent = u?.displayName || u?.username || '';

  logoutBtn?.addEventListener('click', async () => {
    if (!confirm('로그아웃 하시겠습니까?')) return;
    try {
      const r = await fetch('/api/auth/logout',{method:'POST',credentials:'same-origin'});
      const d = await r.json().catch(()=>({}));
      if (d.success) { toast('로그아웃되었습니다.','s'); setTimeout(()=>location.replace('/login'),600); }
    } catch { toast('오류가 발생했습니다.','e'); }
  });
}
