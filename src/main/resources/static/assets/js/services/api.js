// api.js
const BASE = window.__CFG__?.api || '/api';
let _redir = false;

async function req(url, opts = {}, redir401 = false) {
  const r = await fetch(BASE + url, {
    credentials: 'same-origin',
    headers: { 'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest', ...opts.headers },
    ...opts,
  }).catch(e => { throw Object.assign(new Error(e.message), { status: 0 }); });

  if (r.status === 401) {
    if (redir401 && !_redir) { _redir = true; location.replace('/login'); return new Promise(()=>{}); }
    throw Object.assign(new Error('Unauthorized'), { status: 401 });
  }
  const data = await r.json().catch(() => ({ success: r.ok }));
  if (!r.ok) throw Object.assign(new Error(data?.message || 'Error'), { status: r.status });
  return data;
}

export const api = {
  me:              ()      => req('/me', {}, true),
  apps:            ()      => req('/apps'),
  getPersonal:     ()      => req('/personalization'),
  savePersonal:    (body)  => req('/personalization', { method:'PUT', body: JSON.stringify(body) }),
};
