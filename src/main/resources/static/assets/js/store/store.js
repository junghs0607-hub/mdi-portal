// store.js
class Store {
  #s; #m = new Map();
  constructor(init) { this.#s = { ...init }; }
  get()                { return this.#s; }
  set(patch, silent)   {
    const prev = this.#s;
    this.#s = { ...this.#s, ...patch };
    if (!silent) {
      Object.keys(patch).forEach(k => this.#fire(k, this.#s[k], prev[k]));
      this.#fire('*', this.#s, prev);
    }
  }
  on(k, cb) {
    if (!this.#m.has(k)) this.#m.set(k, new Set());
    this.#m.get(k).add(cb);
    return () => this.#m.get(k).delete(cb);
  }
  #fire(k, nv, ov) {
    this.#m.get(k)?.forEach(cb => { try { cb(nv, ov); } catch(e) { console.error(e); } });
  }
}

export const store = new Store({
  user: null, apps: [], tabs: [], activeTabId: null,
  ui: { sidebarCollapsed: false },
});
