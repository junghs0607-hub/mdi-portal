// admin-users.js - 사용자 관리 (ADMIN 전용)
import { api } from '../services/api.js';

const esc   = s => String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const body  = document.getElementById('users-body');
const msgEl = document.getElementById('users-msg');
const myUserId = document.body.dataset.userid || '';

function msg(text, ok = true) {
  if (!msgEl) return;
  msgEl.textContent = text;
  msgEl.className = `msg show ${ok ? 'ok' : 'err'}`;
  setTimeout(() => msgEl.classList.remove('show'), 3500);
}

function row(user) {
  const tr = document.createElement('tr');
  const self = user.userId === myUserId;
  const disabled = self ? 'disabled' : '';

  tr.innerHTML =
    `<td><b>${esc(user.username)}</b>${self ? ' <span class="badge user">나</span>' : ''}</td>` +
    `<td><input type="text" data-f="displayName" value="${esc(user.displayName || '')}" maxlength="50"></td>` +
    `<td><input type="email" data-f="email" value="${esc(user.email || '')}" maxlength="100"></td>` +
    `<td><select data-f="role" ${disabled}>` +
      `<option value="USER"  ${user.role !== 'ADMIN' ? 'selected' : ''}>USER</option>` +
      `<option value="ADMIN" ${user.role === 'ADMIN' ? 'selected' : ''}>ADMIN</option>` +
    `</select></td>` +
    `<td>${self
        ? `<span class="badge ${user.enabled ? 'ok' : 'off'}">${user.enabled ? '활성' : '비활성'}</span>`
        : `<button type="button" class="btn ghost sm" data-f="toggle">${user.enabled ? '비활성화' : '활성화'}</button>`}</td>` +
    `<td><button type="button" class="btn sm" data-f="save">저장</button></td>`;

  let enabled = !!user.enabled;

  // 활성/비활성 토글 (버튼 라벨만 바꾸고 저장 시 반영)
  tr.querySelector('[data-f="toggle"]')?.addEventListener('click', e => {
    enabled = !enabled;
    e.target.textContent = enabled ? '비활성화' : '활성화';
  });

  tr.querySelector('[data-f="save"]')?.addEventListener('click', async e => {
    const btn = e.currentTarget;
    const payload = {
      displayName: tr.querySelector('[data-f="displayName"]').value.trim(),
      email:       tr.querySelector('[data-f="email"]').value.trim(),
      role:        tr.querySelector('[data-f="role"]').value,
      enabled,
    };
    if (!payload.displayName) { msg('이름은 비울 수 없습니다.', false); return; }
    btn.disabled = true;
    try {
      const r = await api.saveAdminUser(user.userId, payload);
      msg(`'${user.username}' 저장 완료` + (r?.message ? ` - ${r.message}` : ''), true);
      await load(); // 목록 갱신 (상태 배지 반영)
    } catch (err) {
      msg(`저장 실패: ${err.message}`, false);
      btn.disabled = false;
    }
  });

  return tr;
}

async function load() {
  if (!body) return;
  try {
    const r = await api.adminUsers();
    const users = r?.data || [];
    body.innerHTML = '';
    users.forEach(u => body.appendChild(row(u)));
    if (!users.length) body.innerHTML = '<tr><td colspan="6" class="empty">사용자가 없습니다.</td></tr>';
  } catch (e) {
    body.innerHTML = `<tr><td colspan="6" class="empty">목록을 불러오지 못했습니다: ${esc(e.message)}</td></tr>`;
  }
}

load();
