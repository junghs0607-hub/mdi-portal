// personalization.js
import { api, csrfHeaders, API_BASE } from './api.js';
import { store } from '../store/store.js';

const DELAY = window.__PORTAL_CONFIG__?.debounceMs || 900;
let timer = null, started = false;

export async function loadPersonal() {
  try {
    const r = await api.getPersonal();
    return (r?.success && r.data && Object.keys(r.data).length) ? r.data : {};
  } catch { return {}; }
}

/**
 * 저장된 개인화 복원.
 * 탭의 이름/URL/아이콘은 항상 현재 앱 목록 기준으로 최신화하고 (앱 URL 변경 반영),
 * 현재 사용자가 접근할 수 없는 앱의 탭은 제거한다.
 * @param cfg   저장된 개인화 설정
 * @param apps  현재 사용자가 접근 가능한 앱 목록
 */
export async function restorePersonal(cfg, apps = []) {
  if (!cfg || !Object.keys(cfg).length) return;
  const { tabs: saved = [], activeTabId, ui = {} } = cfg;
  const byId = new Map(apps.map(a => [a.appId, a]));

  const tabs = (Array.isArray(saved) ? saved : [])
    .filter(t => byId.has(t.appId))
    .sort((a,b)=>(a.order??0)-(b.order??0))
    .map(t => {
      const a = byId.get(t.appId);
      return {
        tabId: t.tabId || `tab_${a.appId}`,
        appId: a.appId, appName: a.appName, appUrl: a.appUrl,
        appType: a.appType || 'iframe', appIcon: a.appIcon || 'grid',
      };
    });

  store.set({
    tabs,
    activeTabId: tabs.some(t=>t.tabId===activeTabId)
      ? activeTabId
      : (tabs[0]?.tabId ?? null),
    ui: { ...store.get().ui, ...ui },
  });
}

export function watchPersonal() {
  if (started) return; started = true;

  const snapshot = () => {
    const { tabs, activeTabId, ui } = store.get();
    return { tabs: tabs.map((t,i)=>({...t,order:i})), activeTabId, ui };
  };

  const save = () => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => {
      timer = null;
      api.savePersonal(snapshot()).catch(()=>{});
    }, DELAY);
  };

  // 페이지 종료/이동/탭 숨김 시 디바운스 대기 중이던 변경을 즉시 전송 (유실 방지)
  const flushNow = () => {
    if (!timer) return;
    clearTimeout(timer); timer = null;
    fetch(API_BASE + '/personalization', {
      method: 'PUT',
      credentials: 'same-origin',
      keepalive: true,
      headers: { 'Content-Type':'application/json', ...csrfHeaders() },
      body: JSON.stringify(snapshot()),
    }).catch(()=>{});
  };
  window.addEventListener('pagehide', flushNow);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') flushNow();
  });

  ['tabs','activeTabId','ui'].forEach(k => store.on(k, save));
}
