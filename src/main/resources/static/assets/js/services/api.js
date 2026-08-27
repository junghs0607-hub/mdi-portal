// api.js
const BASE = window.__PORTAL_CONFIG__?.apiBase || '/api';
let _redir = false;

// XSRF-TOKEN 쿠키 → X-XSRF-TOKEN 헤더 (Spring Security CookieCsrfTokenRepository 방식)
const xsrfToken = () => {
  const m = document.cookie.match(/(?:^|;\s*)XSRF-TOKEN=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : null;
};
export const csrfHeaders = () => {
  const t = xsrfToken();
  return t ? { 'X-XSRF-TOKEN': t } : {};
};

async function req(url, opts = {}, redir401 = false) {
  // 주의: 헤더는 마지막에 병합해야 opts.headers가 기본 헤더를 통째로 덮어쓰지 않음
  const { headers = {}, ...rest } = opts;
  const r = await fetch(BASE + url, {
    credentials: 'same-origin',
    ...rest,
    headers: {
      'Content-Type': 'application/json',
      'X-Requested-With': 'XMLHttpRequest',
      ...csrfHeaders(),
      ...headers,
    },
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
  logout:          ()      => req('/auth/logout', { method:'POST' }),
  health:          ()      => req('/health'),
  // 마이페이지
  saveMe:          (body)  => req('/me', { method:'PUT', body: JSON.stringify(body) }),
  // 관리자 - 사용자 관리
  adminUsers:      ()      => req('/admin/users'),
  saveAdminUser:   (id, b) => req(`/admin/users/${encodeURIComponent(id)}`, { method:'PUT', body: JSON.stringify(b) }),
};

export { BASE as API_BASE };
