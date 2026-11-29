import { telegram } from './telegram';

const API_BASE = '/api';
let vaultToken = sessionStorage.getItem('vault_token') || '';
let vaultExpiresAt = Number(sessionStorage.getItem('vault_expires_at') || 0);

export const setVaultToken = (token, expiresInSec = 0) => {
  vaultToken = token;
  if (token) {
    sessionStorage.setItem('vault_token', token);
    if (expiresInSec) {
      vaultExpiresAt = Date.now() + expiresInSec * 1000;
      sessionStorage.setItem('vault_expires_at', String(vaultExpiresAt));
    }
  } else {
    vaultExpiresAt = 0;
    sessionStorage.removeItem('vault_token');
    sessionStorage.removeItem('vault_expires_at');
  }
};

export const getVaultToken = () => vaultToken;
export const getVaultExpiresAt = () => vaultExpiresAt;

async function request(endpoint, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    'X-Telegram-Init-Data': telegram.getInitData(),
    ...options.headers
  };
  if (vaultToken) headers['X-Vault-Token'] = vaultToken;

  let response;
  try {
    response = await fetch(`${API_BASE}${endpoint}`, { ...options, headers });
  } catch (e) {
    const err = new Error("Internet aloqasi yo'q. Qayta urinib ko'ring.");
    err.status = 0;
    throw err;
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    let message = errorData.detail;
    if (Array.isArray(message)) {
      message = "Kiritilgan ma'lumotlar noto'g'ri";
    } else if (typeof message !== 'string' || !message) {
      message = "So'rovni bajarishda xatolik yuz berdi";
    }
    const err = new Error(message);
    err.status = response.status;
    if (response.status === 403 && endpoint.startsWith('/vault')) {
      // Seyf sessiyasi tugagan — tokenni tozalaymiz
      setVaultToken('');
    }
    throw err;
  }

  if (response.status === 204) return null;
  if (options.raw) return response;
  return response.json();
}

const json = (method, body) => ({ method, body: JSON.stringify(body) });

// ---- Kesh: oldingi ma'lumotni darhol ko'rsatib, fonda yangilash (stale-while-revalidate) ----
// Faqat maxfiy bo'lmagan ma'lumotlar (moliya, eslatmalar, kurslar). Seyf keshlanmaydi.
const CACHE_PREFIX = 'msb_cache_v1:';
const memory = new Map();

function cacheKey(key) {
  const uid = telegram.getUser()?.id || 0;
  return `${CACHE_PREFIX}${uid}:${key}`;
}

export const cache = {
  get(key) {
    const k = cacheKey(key);
    if (memory.has(k)) return memory.get(k);
    try {
      const raw = localStorage.getItem(k);
      if (raw) {
        const val = JSON.parse(raw);
        memory.set(k, val);
        return val;
      }
    } catch (e) {}
    return undefined;
  },
  set(key, value) {
    const k = cacheKey(key);
    memory.set(k, value);
    try {
      localStorage.setItem(k, JSON.stringify(value));
    } catch (e) {}
  },
  clear() {
    memory.clear();
    try {
      Object.keys(localStorage)
        .filter((k) => k.startsWith(CACHE_PREFIX))
        .forEach((k) => localStorage.removeItem(k));
    } catch (e) {}
  }
};

export const api = {
  // Dashboard
  getDashboard: () => request('/dashboard'),

  // Moliya
  getFinanceOverview: (period = 'month') => request(`/finance/overview?period=${period}`),
  getWallets: () => request('/finance/wallets'),
  createWallet: (name, initial_balance = 0) => request('/finance/wallets', json('POST', { name, initial_balance })),
  updateWallet: (id, data) => request(`/finance/wallets/${id}`, json('PUT', data)),
  deleteWallet: (id) => request(`/finance/wallets/${id}`, { method: 'DELETE' }),
  getFinanceCategories: (type) => request(`/finance/categories${type ? `?type=${type}` : ''}`),
  createFinanceCategory: (type, name) => request('/finance/categories', json('POST', { type, name })),
  renameFinanceCategory: (id, name) => request(`/finance/categories/${id}`, json('PUT', { name })),
  deleteFinanceCategory: (id) => request(`/finance/categories/${id}`, { method: 'DELETE' }),
  getTransactions: (params = {}) => {
    const query = new URLSearchParams(params).toString();
    return request(`/finance/transactions${query ? `?${query}` : ''}`);
  },
  createTransaction: (data) => request('/finance/transactions', json('POST', data)),
  updateTransaction: (id, data) => request(`/finance/transactions/${id}`, json('PUT', data)),
  deleteTransaction: (id) => request(`/finance/transactions/${id}`, { method: 'DELETE' }),

  // Seyf
  getVaultStatus: () => request('/vault/status'),
  lockVault: () => request('/vault/lock', { method: 'POST' }),
  verifyVaultPin: (pin) => request('/vault/verify-pin', json('POST', { pin })),
  setVaultPin: (pin, current_pin = null) => request('/vault/set-pin', json('POST', { pin, current_pin })),
  recoverVaultPin: (recovery_code, new_pin) => request('/vault/recover-pin', json('POST', { recovery_code, new_pin })),
  newRecoveryCode: (pin) => request('/vault/new-recovery-code', json('POST', { pin })),
  getVaultCategories: () => request('/vault/categories'),
  createVaultCategory: (name) => request('/vault/categories', json('POST', { name })),
  deleteVaultCategory: (id) => request(`/vault/categories/${id}`, { method: 'DELETE' }),
  getVaultAccounts: (params = {}) => {
    const query = new URLSearchParams(params).toString();
    return request(`/vault/accounts${query ? `?${query}` : ''}`);
  },
  getVaultPassword: (id) => request(`/vault/accounts/${id}/password`),
  createVaultAccount: (data) => request('/vault/accounts', json('POST', data)),
  updateVaultAccount: (id, data) => request(`/vault/accounts/${id}`, json('PUT', data)),
  deleteVaultAccount: (id) => request(`/vault/accounts/${id}`, { method: 'DELETE' }),
  generatePassword: (length = 16) => request('/vault/generate-password', json('POST', { length })),

  // Eslatmalar
  getReminders: (status = 'pending') => request(`/reminders?status=${status}`),
  createReminder: (data) => request('/reminders', json('POST', data)),
  updateReminder: (id, data) => request(`/reminders/${id}`, json('PUT', data)),
  updateReminderStatus: (id, status) => request(`/reminders/${id}/status`, json('PATCH', { status })),
  snoozeReminder: (id, minutes) => request(`/reminders/${id}/snooze`, json('POST', { minutes })),
  deleteReminder: (id) => request(`/reminders/${id}`, { method: 'DELETE' }),
  clearReminderHistory: () => request('/reminders/history', { method: 'DELETE' }),
  async getReminderPhotoUrl(id) {
    const res = await request(`/reminders/${id}/photo`, { raw: true });
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },

  // Valyuta
  getCurrencyRates: () => request('/currency/rates'),
  convertCurrency: (from_ccy, to_ccy, amount) => request('/currency/convert', json('POST', { from_ccy, to_ccy, amount }))
};
