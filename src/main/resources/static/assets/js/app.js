// app.js
import { store }                              from './store/store.js';
import { api }                               from './services/api.js';
import { loadPersonal, restorePersonal, watchPersonal } from './services/personalization.js';
import { initTabs, openTab }                 from './mdi/tabs.js';
import { initAppList }                       from './app-list/app-list.js';
import { initTnb }                           from './layout/tnb.js';
import { toast }                             from './layout/toast.js';

async function boot() {
  try {
    // ① UI 초기화 (구독자 먼저 등록)
    initTnb();
    initTabs();
    initAppList();

    // ② 내부 앱 페이지(iframe)용 브리지 노출 (같은 출처에서만 사용됨)
    window.__portal = {
      openApp(appId) {
        const app = store.get().apps.find(a => a.appId === appId);
        if (!app) return false;
        openTab(app);
        return true;
      },
      async refreshUser() {
        try { const r = await api.me(); if (r?.success) store.set({ user: r.data }); } catch { /* no-op */ }
      },
    };

    // ③ 인증 확인
    let meRes;
    try { meRes = await api.me(); }
    catch (e) {
      if (e.status === 401) { location.replace('/login'); return; }
      throw e;
    }
    if (!meRes?.success) { location.replace('/login'); return; }

    // ④ 데이터 로드
    const [appsRes, cfg] = await Promise.all([
      api.apps().catch(() => null),
      loadPersonal(),
    ]);

    // ⑤ 상태 설정
    const apps = appsRes?.data || [];
    store.set({ user: meRes.data });
    store.set({ apps });

    // ⑥ 개인화 복원 (현재 권한의 앱 목록 기준으로 필터)
    await restorePersonal(cfg, apps);

    // ⑦ 자동 저장
    watchPersonal();

    console.info('[Portal] Ready ✓', meRes.data?.displayName);
  } catch (e) {
    console.error('[Portal] boot failed:', e);
    toast('포털 초기화 실패: ' + e.message, 'e', 0);
  }
}

document.readyState === 'loading'
  ? document.addEventListener('DOMContentLoaded', boot)
  : boot();
