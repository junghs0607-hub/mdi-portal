// toast.js
const wrap = document.getElementById('toast-container');
export function toast(msg, type = 'i', ms = 3000) {
  if (!wrap) return;
  const el = document.createElement('div');
  el.className = 'toast' + (type === 'i' ? '' : ' ' + type);
  el.textContent = msg;
  wrap.appendChild(el);
  const rm = () => {
    el.classList.add('out');
    el.addEventListener('animationend', () => el.remove(), { once: true });
    setTimeout(() => el.remove(), 300);
  };
  const t = ms > 0 ? setTimeout(rm, ms) : null;
  el.addEventListener('click', () => { if(t) clearTimeout(t); rm(); });
}
