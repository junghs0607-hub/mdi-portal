// portal-bridge.js - 내부 앱 페이지(iFrame) → 포털 부모 창 브리지
// 같은 출처에서만 동작하며, 포털 안이 아닐 때(단독 접근)는 안전하게 no-op.

const parent = (() => {
  try { return window.parent !== window ? window.parent : null; }
  catch { return null; } // 크로스 오리진 등 접근 불가
})();

/** 포털에서 앱 탭 열기. 성공 여부 반환 */
export function openApp(appId) {
  try { return parent?.__portal?.openApp?.(appId) === true; }
  catch { return false; }
}

/** 부모 포털의 사용자 정보 갱신 (마이페이지 프로필 저장 후 TNB 이름 반영) */
export function refreshParentUser() {
  try { parent?.__portal?.refreshUser?.(); } catch { /* no-op */ }
}
