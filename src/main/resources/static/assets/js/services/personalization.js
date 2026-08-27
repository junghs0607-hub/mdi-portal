// personalization.js
import { api }   from './api.js';
import { store } from '../store/store.js';

const DELAY = window.__CFG__?.debounce || 900;
let timer = null, started = false;

export async function loadPersonal() {
  try {
    const r = await api.getPersonal();
    return (r?.success && r.data && Object.keys(r.data).length) ? r.data : {};
  } catch { return {}; }
}

export async function restorePersonal(cfg) {
  if (!cfg || !Object.keys(cfg).length) return;
  const { tabs: saved = [], activeTabId, ui = {} } = cfg;
  store.set({
    tabs: Array.isArray(saved)
      ? saved.sort((a,b)=>(a.order??0)-(b.order??0))
              .map(t=>({ tabId:t.tabId, appId:t.appId, appName:t.appName,
                          appUrl:t.appUrl, appType:t.appType||'iframe', appIcon:t.appIcon||'grid' }))
      : [],
    activeTabId: activeTabId || null,
    ui: { ...store.get().ui, ...ui },
  });
}

export function watchPersonal() {
  if (started) return; started = true;
  const save = () => {
    const { tabs, activeTabId, ui } = store.get();
    const body = { tabs: tabs.map((t,i)=>({...t,order:i})), activeTabId, ui };
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => api.savePersonal(body).catch(()=>{}), DELAY);
  };
  ['tabs','activeTabId','ui'].forEach(k => store.on(k, save));
}
