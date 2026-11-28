import { telegram } from './telegram';

const API_BASE = '/api';
let vaultToken = sessionStorage.getItem('vault_token') || '';

export const setVaultToken = (token) => {
  vaultToken = token;
  if (token) {
    sessionStorage.setItem('vault_token', token);
  } else {
    sessionStorage.removeItem('vault_token');
  }
};

export const getVaultToken = () => vaultToken;

async function request(endpoint, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    'X-Telegram-Init-Data': telegram.getInitData(),
    ...options.headers
  };

  if (vaultToken) {
    headers['X-Vault-Token'] = vaultToken;
  }

  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    let message = errorData.detail;
    if (Array.isArray(message)) {
      message = 'Kiritilgan ma\'lumotlar noto\'g\'ri';
    } else if (typeof message !== 'string' || !message) {
      message = 'So\'rovni bajarishda xatolik yuz berdi';
    }
    const err = new Error(message);
    err.status = response.status;
    if (response.status === 403 && endpoint.startsWith('/vault')) {
      // Vault sessiyasi tugagan — tokenni tozalaymiz
      setVaultToken('');
    }
    throw err;
  }

  if (response.status === 204) return null;
  return response.json();
}

export const api = {
  // Dashboard
  getDashboard: () => request('/dashboard'),

  // Finance
  getFinanceOverview: () => request('/finance/overview'),
  getWallets: () => request('/finance/wallets'),
  createWallet: (name, initial_balance = 0) => request('/finance/wallets', {
    method: 'POST',
    body: JSON.stringify({ name, initial_balance })
  }),
  updateWallet: (id, data) => request(`/finance/wallets/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data)
  }),
  deleteWallet: (id) => request(`/finance/wallets/${id}`, {
    method: 'DELETE'
  }),
  getFinanceCategories: (type) => request(`/finance/categories${type ? `?type=${type}` : ''}`),
  createFinanceCategory: (type, name) => request('/finance/categories', {
    method: 'POST',
    body: JSON.stringify({ type, name })
  }),
  deleteFinanceCategory: (id) => request(`/finance/categories/${id}`, {
    method: 'DELETE'
  }),
  getTransactions: (params = {}) => {
    const query = new URLSearchParams(params).toString();
    return request(`/finance/transactions?${query}`);
  },
  createTransaction: (data) => request('/finance/transactions', {
    method: 'POST',
    body: JSON.stringify(data)
  }),
  updateTransaction: (id, data) => request(`/finance/transactions/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data)
  }),
  deleteTransaction: (id) => request(`/finance/transactions/${id}`, {
    method: 'DELETE'
  }),

  // Vault
  getVaultStatus: () => request('/vault/status'),
  lockVault: () => request('/vault/lock', { method: 'POST' }),
  verifyVaultPin: (pin) => request('/vault/verify-pin', {
    method: 'POST',
    body: JSON.stringify({ pin })
  }),
  setVaultPin: (pin, current_pin = null) => request('/vault/set-pin', {
    method: 'POST',
    body: JSON.stringify({ pin, current_pin })
  }),
  recoverVaultPin: (recovery_code, new_pin) => request('/vault/recover-pin', {
    method: 'POST',
    body: JSON.stringify({ recovery_code, new_pin })
  }),
  getVaultCategories: () => request('/vault/categories'),
  createVaultCategory: (name) => request('/vault/categories', {
    method: 'POST',
    body: JSON.stringify({ name })
  }),
  deleteVaultCategory: (id) => request(`/vault/categories/${id}`, {
    method: 'DELETE'
  }),
  getVaultAccounts: (params = {}) => {
    const query = new URLSearchParams(params).toString();
    return request(`/vault/accounts?${query}`);
  },
  getVaultPassword: (id) => request(`/vault/accounts/${id}/password`),
  createVaultAccount: (data) => request('/vault/accounts', {
    method: 'POST',
    body: JSON.stringify(data)
  }),
  updateVaultAccount: (id, data) => request(`/vault/accounts/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data)
  }),
  deleteVaultAccount: (id) => request(`/vault/accounts/${id}`, {
    method: 'DELETE'
  }),
  generatePassword: (length = 16) => request('/vault/generate-password', {
    method: 'POST',
    body: JSON.stringify({ length })
  }),

  // Reminders
  getReminders: (status = 'pending') => request(`/reminders?status=${status}`),
  createReminder: (data) => request('/reminders', {
    method: 'POST',
    body: JSON.stringify(data)
  }),
  updateReminderStatus: (id, status) => request(`/reminders/${id}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status })
  }),
  snoozeReminder: (id, minutes) => request(`/reminders/${id}/snooze`, {
    method: 'POST',
    body: JSON.stringify({ minutes })
  }),
  deleteReminder: (id) => request(`/reminders/${id}`, {
    method: 'DELETE'
  }),

  // Currency
  getCurrencyRates: () => request('/currency/rates'),
  convertCurrency: (from_ccy, to_ccy, amount) => request('/currency/convert', {
    method: 'POST',
    body: JSON.stringify({ from_ccy, to_ccy, amount })
  })
};
