// Ilova bo'ylab umumiy holat va amallar
import { reactive } from 'vue';
import { api, cache, getVaultToken, setVaultToken } from './services/api';
import { telegram } from './services/telegram';

export const state = reactive({
  dashboard: cache.get('dashboard') || null,
  financeCategories: cache.get('fin_categories') || [],
  vaultCategories: [],
  vaultUnlocked: Boolean(getVaultToken()),
  // Ochiq oyna (bottom sheet): { name, props }
  sheet: null,
  photo: null, // to'liq ekranda ko'rsatilayotgan rasm URL
  toast: null, // { id, text, type, undo }
  // Ma'lumot o'zgarganda ko'rinishlar o'zini yangilashi uchun hisoblagichlar
  rev: { finance: 0, reminders: 0, vault: 0, currency: 0 }
});

export function wallets() {
  return state.dashboard?.finance?.wallets || [];
}

// ---- Oynalar ----
export function openSheet(name, props = {}) {
  telegram.haptic.impact('light');
  state.sheet = { name, props, key: Date.now() };
}

export function closeSheet() {
  state.sheet = null;
}

// ---- Bildirishnoma (toast) ----
let toastTimer = null;
export function toast(text, opts = {}) {
  clearTimeout(toastTimer);
  state.toast = { id: Date.now(), text, type: opts.type || 'info', undo: opts.undo || null };
  if (opts.type === 'error') telegram.haptic.notification('error');
  toastTimer = setTimeout(() => {
    state.toast = null;
  }, opts.duration || (opts.undo ? 4500 : 2600));
}

export function dismissToast() {
  clearTimeout(toastTimer);
  state.toast = null;
}

export function toastError(err) {
  toast(err?.message || 'Xatolik yuz berdi', { type: 'error' });
}

// ---- "Qaytarish" bilan o'chirish ----
// Element darhol ro'yxatdan olinadi, server so'rovi 4.5 soniyadan keyin yuboriladi.
// Ilova yopilsa yoki fonga o'tsa, kutilayotgan o'chirishlar darhol bajariladi.
const pendingDeletes = new Map();

export function deleteWithUndo({ text, remove, restore, commit }) {
  const id = `${Date.now()}_${Math.random()}`;
  remove();
  telegram.haptic.notification('warning');
  const run = async () => {
    if (!pendingDeletes.has(id)) return;
    pendingDeletes.delete(id);
    try {
      await commit();
    } catch (e) {
      restore();
      toastError(e);
    }
  };
  const timer = setTimeout(run, 4500);
  pendingDeletes.set(id, { run, timer });
  toast(text, {
    undo: () => {
      const p = pendingDeletes.get(id);
      if (!p) return;
      clearTimeout(p.timer);
      pendingDeletes.delete(id);
      restore();
      telegram.haptic.notification('success');
      dismissToast();
    }
  });
}

export function flushPendingDeletes() {
  for (const p of [...pendingDeletes.values()]) {
    clearTimeout(p.timer);
    p.run();
  }
}

// ---- Ma'lumot yuklash ----
let dashboardPromise = null;
export function loadDashboard() {
  if (dashboardPromise) return dashboardPromise;
  dashboardPromise = api
    .getDashboard()
    .then((res) => {
      state.dashboard = res;
      cache.set('dashboard', res);
      return res;
    })
    .finally(() => {
      dashboardPromise = null;
    });
  return dashboardPromise;
}

export async function loadFinanceCategories() {
  try {
    const cats = await api.getFinanceCategories();
    state.financeCategories = cats;
    cache.set('fin_categories', cats);
  } catch (e) {}
}

export async function loadVaultCategories() {
  try {
    state.vaultCategories = await api.getVaultCategories();
  } catch (e) {}
}

// Moliya o'zgarganda: bosh sahifa (balans, hamyonlar) va moliya ekrani yangilanadi
export function financeChanged() {
  state.rev.finance++;
  loadDashboard().catch(() => {});
}

export function remindersChanged() {
  state.rev.reminders++;
  loadDashboard().catch(() => {});
}

export function vaultChanged() {
  state.rev.vault++;
  loadVaultCategories();
}

// ---- Seyf ----
export function setVaultUnlocked(token, expiresIn) {
  if (token) {
    setVaultToken(token, expiresIn);
    state.vaultUnlocked = true;
  } else {
    setVaultToken('');
    state.vaultUnlocked = false;
  }
}

export async function lockVault() {
  try {
    await api.lockVault();
  } catch (e) {
    // Server javob bermasa ham lokal qulflaymiz
  }
  setVaultUnlocked(null);
  telegram.haptic.notification('warning');
}

// Seyf sessiyasi tugagan (403) yoki PIN o'rnatilmagan (409)
export function handleVaultError(err) {
  if (err && (err.status === 403 || err.status === 409)) {
    setVaultUnlocked(null);
    openSheet('pin', { mode: err.status === 409 ? 'setup' : 'verify' });
    toast('Seyf yopildi, PIN-kodni qayta kiriting');
    return true;
  }
  toastError(err);
  return false;
}

export function hasPin() {
  return state.dashboard?.user?.has_pin !== false;
}
