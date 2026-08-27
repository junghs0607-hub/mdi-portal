// service.js - 서비스 상태 + 앱 카탈로그
import { api } from '../services/api.js';

const esc = s => String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

async function loadApps() {
  const el = document.getElementById('svc-body');
  if (!el) return;
  try {
    const r = await api.apps();
    const apps = r?.data || [];
    el.innerHTML = apps.length ? '' : '<tr><td colspan="5" class="empty">이용 가능한 앱이 없습니다.</td></tr>';
    apps.forEach(a => {
      const tr = document.createElement('tr');
      tr.innerHTML =
        `<td><b>${esc(a.appName)}</b></td>` +
        `<td style="color:var(--t2)">${esc(a.description || '')}</td>` +
        `<td><code style="font-size:12px;color:var(--t3)">${esc(a.appUrl)}</code></td>` +
        `<td><span class="badge user">${esc(a.appType || 'iframe')}</span></td>` +
        `<td><span class="badge ok">정상</span></td>`;
      el.appendChild(tr);
    });
  } catch (e) {
    el.innerHTML = '<tr><td colspan="5" class="empty">앱 목록을 불러오지 못했습니다.</td></tr>';
  }
}

async function runHealth() {
  const badge  = document.getElementById('svc-badge');
  const result = document.getElementById('health-result');
  const btn    = document.getElementById('btn-health');
  if (!result) return;
  btn.disabled = true;
  result.textContent = '확인 중...';
  const t0 = performance.now();
  try {
    const r = await api.health();
    const ms = Math.round(performance.now() - t0);
    if (r?.success) {
      badge.textContent = '정상';
      result.textContent = `정상 응답 (${ms}ms)`;
    } else {
      badge.textContent = '점검 필요';
      badge.className = 'badge off';
      result.textContent = '응답이 성공이 아닙니다.';
    }
  } catch (e) {
    badge.textContent = '점검 필요';
    badge.className = 'badge off';
    result.textContent = `실패: ${e.message}`;
  } finally {
    btn.disabled = false;
  }
}

document.getElementById('btn-health')?.addEventListener('click', runHealth);
loadApps();
runHealth();
