<template>
  <div class="min-h-screen bg-tg-bg text-tg-text flex flex-col justify-between max-w-lg mx-auto px-4 pt-3">
    <!-- Toast Notification -->
    <div
      v-if="toastMessage"
      class="fixed top-4 left-1/2 -translate-x-1/2 z-50 bg-gray-900 text-white dark:bg-white dark:text-gray-900 px-4 py-2 rounded-2xl text-xs font-semibold shadow-2xl animate-bounce"
    >
      {{ toastMessage }}
    </div>

    <!-- Active View Area -->
    <main class="flex-1">
      <!-- Loading Skeleton on first load -->
      <div v-if="initialLoading" class="space-y-4 pt-10 text-center text-xs text-tg-hint">
        <div class="w-12 h-12 rounded-full border-4 border-tg-button border-t-transparent animate-spin mx-auto mb-3"></div>
        Yuklanmoqda...
      </div>

      <template v-else>
        <!-- 1. Dashboard Tab -->
        <DashboardView
          v-if="activeTab === 'dashboard'"
          :data="dashboardData"
          @switch-tab="switchTab"
          @open-tx="openAddTx"
          @edit-tx="openEditTx"
          @open-reminder="reminderModalOpen = true"
          @complete-reminder="completeReminder"
        />

        <!-- 2. Finance Tab -->
        <FinanceView
          v-else-if="activeTab === 'finance'"
          ref="financeViewRef"
          :wallets="wallets"
          :categoryBreakdown="categoryBreakdown"
          @open-tx="openAddTx"
          @edit-tx="openEditTx"
          @refresh-wallets="loadFinanceMeta"
          @notify="showToast"
        />

        <!-- 3. Vault Tab -->
        <VaultView
          v-else-if="activeTab === 'vault'"
          ref="vaultViewRef"
          :categories="vaultCategories"
          @request-pin="vaultPinModalOpen = true"
          @open-account-modal="openAddAccount"
          @edit-account="openEditAccount"
          @refresh-categories="loadVaultCategories"
          @notify="showToast"
        />

        <!-- 4. Reminders Tab -->
        <RemindersView
          v-else-if="activeTab === 'reminders'"
          ref="remindersViewRef"
          @open-modal="reminderModalOpen = true"
          @notify="showToast"
        />

        <!-- 5. Currency Tab -->
        <CurrencyView
          v-else-if="activeTab === 'currency'"
        />
      </template>
    </main>

    <!-- Bottom Navigation Bar -->
    <nav class="fixed bottom-0 left-0 right-0 z-40 bg-tg-bg/95 backdrop-blur-lg border-t border-gray-200/80 dark:border-gray-800/80 max-w-lg mx-auto">
      <div class="grid grid-cols-5 h-16 items-center px-1">
        <button
          v-for="item in navItems"
          :key="item.id"
          type="button"
          @click="switchTab(item.id)"
          class="flex flex-col items-center justify-center h-full transition-all active:scale-90"
          :class="activeTab === item.id ? 'text-tg-button font-bold' : 'text-tg-hint font-medium'"
        >
          <span class="text-xl mb-0.5">{{ item.icon }}</span>
          <span class="text-[10px] tracking-tight">{{ item.label }}</span>
        </button>
      </div>
    </nav>

    <!-- Modals -->
    <!-- Transaction Modal -->
    <TransactionModal
      :isOpen="txModalOpen"
      :isEdit="txModalEdit"
      :initialData="currentTx"
      :wallets="wallets"
      :categories="financeCategories"
      :loading="txLoading"
      @close="txModalOpen = false"
      @submit="handleTxSubmit"
      @delete="handleTxDelete"
    />

    <!-- Vault PIN Modal -->
    <VaultPinModal
      :isOpen="vaultPinModalOpen"
      :hasPin="hasPin"
      @close="vaultPinModalOpen = false"
      @authenticated="onVaultAuthenticated"
      @pin-set="onPinSet"
    />

    <!-- Account Modal -->
    <AccountModal
      :isOpen="accountModalOpen"
      :isEdit="accountModalEdit"
      :initialData="currentAccount"
      :categories="vaultCategories"
      :loading="accountLoading"
      @close="accountModalOpen = false"
      @submit="handleAccountSubmit"
      @delete="handleAccountDelete"
    />

    <!-- Reminder Modal -->
    <ReminderModal
      :isOpen="reminderModalOpen"
      :loading="reminderLoading"
      @close="reminderModalOpen = false"
      @submit="handleReminderSubmit"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue';
import { api, getVaultToken } from './services/api';
import { telegram } from './services/telegram';

import DashboardView from './views/DashboardView.vue';
import FinanceView from './views/FinanceView.vue';
import VaultView from './views/VaultView.vue';
import RemindersView from './views/RemindersView.vue';
import CurrencyView from './views/CurrencyView.vue';

import TransactionModal from './components/TransactionModal.vue';
import VaultPinModal from './components/VaultPinModal.vue';
import AccountModal from './components/AccountModal.vue';
import ReminderModal from './components/ReminderModal.vue';

const activeTab = ref('dashboard');
const initialLoading = ref(true);
const toastMessage = ref('');

// Data caches
const dashboardData = ref(null);
const wallets = ref([]);
const financeCategories = ref([]);
const categoryBreakdown = ref([]);
const vaultCategories = ref([]);

// Component refs
const financeViewRef = ref(null);
const vaultViewRef = ref(null);
const remindersViewRef = ref(null);

// Modal states
const txModalOpen = ref(false);
const txModalEdit = ref(false);
const currentTx = ref(null);
const txLoading = ref(false);

const vaultPinModalOpen = ref(false);
const hasPin = computed(() => dashboardData.value?.user?.has_pin !== false);

const accountModalOpen = ref(false);
const accountModalEdit = ref(false);
const currentAccount = ref(null);
const accountLoading = ref(false);

const reminderModalOpen = ref(false);
const reminderLoading = ref(false);

const navItems = [
  { id: 'dashboard', label: 'Bosh sahifa', icon: '🏠' },
  { id: 'finance', label: 'Moliya', icon: '💰' },
  { id: 'vault', label: 'Seyf', icon: '🔐' },
  { id: 'reminders', label: 'Eslatma', icon: '📝' },
  { id: 'currency', label: 'Valyuta', icon: '💱' }
];

onMounted(async () => {
  telegram.init();
  await loadInitialData();
  setupBackButton();
});

watch(activeTab, () => {
  setupBackButton();
});

function setupBackButton() {
  if (activeTab.value !== 'dashboard') {
    telegram.backButton.show(() => {
      switchTab('dashboard');
    });
  } else {
    telegram.backButton.hide();
  }
}

function switchTab(tabId) {
  telegram.haptic.selection();
  activeTab.value = tabId;
  // PIN bo'lmasa ham modal ochiladi — u "PIN o'rnatish" rejimida ko'rsatiladi
  if (tabId === 'vault' && !getVaultToken()) {
    vaultPinModalOpen.value = true;
  }
}

async function loadInitialData() {
  initialLoading.value = true;
  try {
    const res = await api.getDashboard();
    dashboardData.value = res;
    wallets.value = res.finance.wallets;
    categoryBreakdown.value = res.finance.category_breakdown;

    // Background load categories
    loadFinanceCategories();
    loadVaultCategories();
  } catch (err) {
    showToast(err.message || 'Xatolik yuz berdi');
  } finally {
    initialLoading.value = false;
  }
}

async function loadFinanceMeta() {
  try {
    const ov = await api.getFinanceOverview();
    wallets.value = ov.wallets;
    categoryBreakdown.value = ov.category_breakdown;
    if (dashboardData.value) {
      dashboardData.value.finance = ov;
    }
  } catch (e) {}
}

async function loadFinanceCategories() {
  try {
    financeCategories.value = await api.getFinanceCategories();
  } catch (e) {}
}

async function loadVaultCategories() {
  try {
    vaultCategories.value = await api.getVaultCategories();
  } catch (e) {}
}

// Transaction handlers
function openAddTx(type = 'expense') {
  currentTx.value = {
    type,
    amount: null,
    wallet_id: wallets.value[0]?.id || null,
    category: '',
    note: ''
  };
  txModalEdit.value = false;
  txModalOpen.value = true;
}

function openEditTx(tx) {
  currentTx.value = { ...tx };
  txModalEdit.value = true;
  txModalOpen.value = true;
}

async function handleTxSubmit(formData) {
  txLoading.value = true;
  try {
    if (txModalEdit.value) {
      await api.updateTransaction(formData.id, formData);
      showToast('Amal tahrirlandi');
    } else {
      await api.createTransaction(formData);
      showToast('Yangi amal qo\'shildi');
    }
    txModalOpen.value = false;
    await loadFinanceMeta();
    if (financeViewRef.value) financeViewRef.value.loadTransactions();
  } catch (err) {
    showToast(err.message);
  } finally {
    txLoading.value = false;
  }
}

async function handleTxDelete(txId) {
  txLoading.value = true;
  try {
    await api.deleteTransaction(txId);
    txModalOpen.value = false;
    showToast('Amal o\'chirildi');
    await loadFinanceMeta();
    if (financeViewRef.value) financeViewRef.value.loadTransactions();
  } catch (err) {
    showToast(err.message);
  } finally {
    txLoading.value = false;
  }
}

// Vault handlers
function onVaultAuthenticated() {
  if (vaultViewRef.value) {
    vaultViewRef.value.setUnlocked(true);
  }
}

function onPinSet(value) {
  if (dashboardData.value?.user) {
    dashboardData.value.user.has_pin = value;
  }
}

// Seyf sessiyasi tugagan bo'lsa (403/409) — qulflab, PIN so'raymiz
function handleVaultError(err) {
  if (err && (err.status === 403 || err.status === 409)) {
    accountModalOpen.value = false;
    if (vaultViewRef.value) vaultViewRef.value.setUnlocked(false);
    vaultPinModalOpen.value = true;
    showToast('Seyf sessiyasi tugadi, PIN-kodni qayta kiriting');
    return;
  }
  showToast(err?.message || 'Xatolik yuz berdi');
}

function openAddAccount() {
  currentAccount.value = null;
  accountModalEdit.value = false;
  accountModalOpen.value = true;
}

function openEditAccount(acc) {
  currentAccount.value = { ...acc };
  accountModalEdit.value = true;
  accountModalOpen.value = true;
}

async function handleAccountSubmit(formData) {
  accountLoading.value = true;
  try {
    if (accountModalEdit.value) {
      await api.updateVaultAccount(formData.id, formData);
      showToast('Akkaunt yangilandi');
    } else {
      await api.createVaultAccount(formData);
      showToast('Yangi parol saqlandi');
    }
    accountModalOpen.value = false;
    loadVaultCategories();
    if (vaultViewRef.value) vaultViewRef.value.loadAccounts();
  } catch (err) {
    handleVaultError(err);
  } finally {
    accountLoading.value = false;
  }
}

async function handleAccountDelete(accId) {
  accountLoading.value = true;
  try {
    await api.deleteVaultAccount(accId);
    accountModalOpen.value = false;
    showToast('Akkaunt o\'chirildi');
    loadVaultCategories();
    if (vaultViewRef.value) vaultViewRef.value.loadAccounts();
  } catch (err) {
    handleVaultError(err);
  } finally {
    accountLoading.value = false;
  }
}

// Reminders handlers
async function handleReminderSubmit(formData) {
  reminderLoading.value = true;
  try {
    await api.createReminder(formData);
    reminderModalOpen.value = false;
    showToast('Eslatma saqlandi ⏰');
    if (remindersViewRef.value) remindersViewRef.value.loadReminders();
    // Refresh dashboard
    const res = await api.getDashboard();
    dashboardData.value = res;
  } catch (err) {
    showToast(err.message);
  } finally {
    reminderLoading.value = false;
  }
}

async function completeReminder(id) {
  try {
    await api.updateReminderStatus(id, 'completed');
    showToast('Bajarildi deb belgilandi ✓');
    const res = await api.getDashboard();
    dashboardData.value = res;
    if (remindersViewRef.value) remindersViewRef.value.loadReminders();
  } catch (err) {
    showToast(err.message || 'Xatolik yuz berdi');
  }
}

let toastTimer = null;
function showToast(msg) {
  toastMessage.value = msg;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toastMessage.value = '';
  }, 2500);
}
</script>
