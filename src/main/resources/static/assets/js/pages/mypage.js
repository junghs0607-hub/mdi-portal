// mypage.js - 내 정보 수정 (이름/이메일)
import { api }               from '../services/api.js';
import { refreshParentUser } from './portal-bridge.js';

const nameEl = document.getElementById('mp-name');
const mailEl = document.getElementById('mp-email');
const msgEl  = document.getElementById('mp-msg');
const btn    = document.getElementById('mp-save');

function msg(text, ok = true) {
  if (!msgEl) return;
  msgEl.textContent = text;
  msgEl.className = `msg show ${ok ? 'ok' : 'err'}`;
}

btn?.addEventListener('click', async () => {
  const displayName = nameEl.value.trim();
  const email       = mailEl.value.trim();
  if (!displayName) { msg('이름을 입력하세요.', false); return; }

  btn.disabled = true;
  try {
    const r = await api.saveMe({ displayName, email });
    msg(r?.message || '저장되었습니다.', true);
    refreshParentUser(); // 포털 상단 사용자 이름 즉시 반영
  } catch (e) {
    msg(`저장 실패: ${e.message}`, false);
  } finally {
    btn.disabled = false;
  }
});
