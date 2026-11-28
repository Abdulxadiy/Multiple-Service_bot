<template>
  <div class="space-y-4 pb-24">
    <!-- Header -->
    <div class="flex items-center justify-between pt-2">
      <div>
        <h2 class="text-xl font-bold text-tg-text">Parollar Seyfi</h2>
        <p class="text-xs text-tg-hint">Fernet (AES-128) bilan shifrlangan xotira</p>
      </div>

      <div class="flex items-center gap-2">
        <button
          v-if="isUnlocked"
          @click="lockVault"
          class="p-2 text-tg-hint hover:text-tg-text bg-tg-secondaryBg rounded-xl text-xs font-bold active:scale-95"
          title="Qulflash"
        >
          🔒 Qulflash
        </button>
        <button
          v-if="isUnlocked"
          @click="$emit('open-account-modal')"
          class="py-2 px-3.5 bg-tg-button text-tg-buttonText rounded-2xl text-xs font-bold shadow-md active:scale-95 transition-all"
        >
          + Yangi parol
        </button>
      </div>
    </div>

    <!-- Locked Screen View -->
    <div v-if="!isUnlocked" class="p-8 my-6 text-center bg-tg-secondaryBg rounded-3xl border border-gray-100 dark:border-gray-800">
      <div class="w-20 h-20 bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 rounded-full flex items-center justify-center mx-auto mb-4 text-3xl">
        🔐
      </div>
      <h3 class="text-lg font-bold text-tg-text mb-1">Seyf hozirda qulflangan</h3>
      <p class="text-xs text-tg-hint max-w-xs mx-auto mb-6">
        Parollarni ko'rish va boshqarish uchun shaxsiy PIN-kodingizni kiriting.
      </p>
      <button
        @click="$emit('request-pin')"
        class="py-3 px-6 bg-tg-button text-tg-buttonText rounded-2xl text-sm font-bold shadow-lg shadow-blue-500/20 active:scale-95 transition-all"
      >
        🔓 PIN-kod orqali ochish
      </button>
    </div>

    <!-- Unlocked Vault Content -->
    <div v-else class="space-y-4">
      <!-- Search Input -->
      <div class="relative">
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Akkaunt yoki loginni qidirish..."
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-2xl pl-10 pr-4 py-3 border border-transparent focus:border-tg-button focus:outline-none"
        />
        <span class="absolute left-3.5 top-3.5 text-tg-hint text-sm">🔍</span>
        <button
          v-if="searchQuery"
          @click="searchQuery = ''"
          class="absolute right-3.5 top-3.5 text-tg-hint hover:text-tg-text text-xs"
        >
          ✕
        </button>
      </div>

      <!-- Categories Filter Tabs -->
      <div class="flex items-center gap-2 overflow-x-auto pb-1">
        <button
          @click="selectedCategoryId = null"
          :class="selectedCategoryId === null ? 'bg-tg-button text-tg-buttonText font-bold shadow-sm' : 'bg-tg-secondaryBg text-tg-hint'"
          class="px-3.5 py-1.5 rounded-xl text-xs whitespace-nowrap transition-all"
        >
          Barchasi ({{ accounts.length }})
        </button>
        <button
          v-for="cat in categories"
          :key="cat.id"
          @click="selectedCategoryId = cat.id"
          :class="selectedCategoryId === cat.id ? 'bg-tg-button text-tg-buttonText font-bold shadow-sm' : 'bg-tg-secondaryBg text-tg-hint'"
          class="px-3.5 py-1.5 rounded-xl text-xs whitespace-nowrap transition-all"
        >
          📁 {{ cat.name }} ({{ cat.account_count }})
        </button>
        <button
          @click="showAddCategory = true"
          class="px-3 py-1.5 rounded-xl text-xs text-tg-link bg-tg-secondaryBg hover:bg-gray-200 dark:hover:bg-gray-700 whitespace-nowrap font-medium"
        >
          + Kategoriya
        </button>
      </div>

      <!-- Accounts List -->
      <div v-if="loading" class="text-center py-8 text-xs text-tg-hint">
        Yuklanmoqda...
      </div>
      <div v-else-if="!filteredAccounts.length" class="text-center py-8 text-xs text-tg-hint rounded-2xl bg-tg-secondaryBg">
        Parollar topilmadi
      </div>
      <div v-else class="space-y-3">
        <div
          v-for="acc in filteredAccounts"
          :key="acc.id"
          class="p-4 rounded-2xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800 space-y-2.5"
        >
          <!-- Top Row -->
          <div class="flex items-center justify-between">
            <div class="flex items-center gap-2 truncate">
              <span class="w-8 h-8 rounded-xl bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 flex items-center justify-center font-bold text-xs flex-shrink-0">
                🔑
              </span>
              <span class="font-bold text-sm text-tg-text truncate">{{ acc.title }}</span>
            </div>
            <button
              @click="$emit('edit-account', acc)"
              class="text-xs text-tg-hint hover:text-tg-text p-1"
            >
              ✏️ Tahrirlash
            </button>
          </div>

          <!-- Login Row -->
          <div v-if="acc.login" class="flex items-center justify-between bg-tg-bg px-3 py-2 rounded-xl text-xs">
            <span class="text-tg-hint truncate mr-2">{{ acc.login }}</span>
            <button
              @click="copyText(acc.login, 'Login nusxalandi!')"
              class="text-tg-link font-medium active:scale-95 flex-shrink-0"
            >
              Nusxalash 📋
            </button>
          </div>

          <!-- Password Row -->
          <div class="flex items-center justify-between bg-tg-bg px-3 py-2 rounded-xl text-xs font-mono">
            <span class="truncate mr-2">
              {{ revealedPasswords[acc.id] || '••••••••••••' }}
            </span>
            <div class="flex items-center gap-3 flex-shrink-0">
              <button
                @click="togglePassword(acc.id)"
                class="text-tg-hint hover:text-tg-text text-sm"
              >
                {{ revealedPasswords[acc.id] ? '🙈' : '👁' }}
              </button>
              <button
                @click="copyPassword(acc.id)"
                class="text-tg-link font-medium active:scale-95 text-xs"
              >
                Nusxalash 📋
              </button>
            </div>
          </div>

          <p v-if="acc.note" class="text-[11px] text-tg-hint italic px-1">
            "{{ acc.note }}"
          </p>
        </div>
      </div>
    </div>

    <!-- Add Category Modal -->
    <div v-if="showAddCategory" class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div class="w-full max-w-sm bg-tg-bg rounded-3xl p-5 border border-gray-100 dark:border-gray-800">
        <h3 class="text-base font-bold text-tg-text mb-3">Yangi kategoriya qo'shish</h3>
        <input
          v-model="newCategoryName"
          maxlength="50"
          type="text"
          placeholder="Masalan: Ijtimoiy tarmoqlar, Banklar..."
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 mb-4 border border-transparent focus:border-tg-button focus:outline-none"
        />
        <div class="flex gap-2">
          <button @click="showAddCategory = false" class="flex-1 py-2.5 text-xs text-tg-hint rounded-xl font-medium">
            Bekor qilish
          </button>
          <button
            @click="createCategory"
            :disabled="!newCategoryName"
            class="flex-1 py-2.5 bg-tg-button text-tg-buttonText text-xs font-bold rounded-xl disabled:opacity-50"
          >
            Yaratish
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue';
import { api, getVaultToken, setVaultToken } from '../services/api';
import { telegram } from '../services/telegram';

const props = defineProps({
  categories: Array
});

const emit = defineEmits(['request-pin', 'open-account-modal', 'edit-account', 'refresh-categories', 'notify']);

const isUnlocked = ref(Boolean(getVaultToken()));
const accounts = ref([]);
const loading = ref(false);
const searchQuery = ref('');
const selectedCategoryId = ref(null);
const revealedPasswords = ref({});

const showAddCategory = ref(false);
const newCategoryName = ref('');

onMounted(() => {
  if (isUnlocked.value) {
    loadAccounts();
  }
});

watch(isUnlocked, (unlocked) => {
  if (unlocked) {
    loadAccounts();
  }
});

watch(selectedCategoryId, () => {
  if (isUnlocked.value) loadAccounts();
});

// Qidiruv: har bir harf uchun so'rov yubormaslik (debounce)
let searchTimer = null;
watch(searchQuery, () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    if (isUnlocked.value) loadAccounts();
  }, 350);
});

// Ochilgan parollar 30 soniyadan keyin avtomatik yashiriladi
const REVEAL_MS = 30000;
const revealTimers = {};

function hidePassword(accId) {
  delete revealedPasswords.value[accId];
  clearTimeout(revealTimers[accId]);
  delete revealTimers[accId];
}

function clearRevealed() {
  Object.keys(revealTimers).forEach((id) => clearTimeout(revealTimers[id]));
  Object.keys(revealTimers).forEach((id) => delete revealTimers[id]);
  revealedPasswords.value = {};
}

function onVisibility() {
  if (document.hidden) clearRevealed();
}
document.addEventListener('visibilitychange', onVisibility);

onBeforeUnmount(() => {
  clearTimeout(searchTimer);
  clearRevealed();
  document.removeEventListener('visibilitychange', onVisibility);
});

// Sessiya tugagan (403) yoki PIN o'rnatilmagan (409) holatlar
function handleError(err) {
  if (err && (err.status === 403 || err.status === 409)) {
    setVaultToken('');
    isUnlocked.value = false;
    clearRevealed();
    accounts.value = [];
    emit('request-pin');
    return true;
  }
  emit('notify', (err && err.message) || 'Xatolik yuz berdi');
  return false;
}

async function loadAccounts() {
  loading.value = true;
  try {
    const params = {};
    if (selectedCategoryId.value) params.category_id = selectedCategoryId.value;
    if (searchQuery.value) params.search = searchQuery.value;
    accounts.value = await api.getVaultAccounts(params);
  } catch (err) {
    handleError(err);
  } finally {
    loading.value = false;
  }
}

const filteredAccounts = computed(() => accounts.value);

async function togglePassword(accId) {
  if (revealedPasswords.value[accId]) {
    hidePassword(accId);
    telegram.haptic.selection();
    return;
  }

  try {
    telegram.haptic.impact('light');
    const res = await api.getVaultPassword(accId);
    revealedPasswords.value[accId] = res.password;
    clearTimeout(revealTimers[accId]);
    revealTimers[accId] = setTimeout(() => hidePassword(accId), REVEAL_MS);
  } catch (err) {
    handleError(err);
  }
}

async function copyPassword(accId) {
  try {
    let pwd = revealedPasswords.value[accId];
    if (!pwd) {
      const res = await api.getVaultPassword(accId);
      pwd = res.password;
    }
    await copyText(pwd, 'Parol nusxalandi!');
  } catch (err) {
    handleError(err);
  }
}

function fallbackCopy(text) {
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try {
    ok = document.execCommand('copy');
  } catch (e) {
    ok = false;
  }
  document.body.removeChild(ta);
  return ok;
}

async function copyText(text, message) {
  let ok = false;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      ok = true;
    }
  } catch (e) {
    ok = false;
  }
  if (!ok) ok = fallbackCopy(text);

  if (ok) {
    telegram.haptic.notification('success');
    emit('notify', message);
  } else {
    telegram.haptic.notification('error');
    emit('notify', 'Nusxalab bo\'lmadi');
  }
}

async function lockVault() {
  try {
    await api.lockVault();
  } catch (e) {
    // Server bilan bog'lanib bo'lmasa ham lokal qulflaymiz
  }
  setVaultToken('');
  isUnlocked.value = false;
  accounts.value = [];
  clearRevealed();
  telegram.haptic.notification('warning');
}

async function createCategory() {
  if (!newCategoryName.value) return;
  try {
    await api.createVaultCategory(newCategoryName.value.trim());
    showAddCategory.value = false;
    newCategoryName.value = '';
    emit('refresh-categories');
    telegram.haptic.notification('success');
  } catch (err) {
    handleError(err);
  }
}

function setUnlocked(val) {
  isUnlocked.value = val;
  if (!val) {
    accounts.value = [];
    clearRevealed();
  }
}

defineExpose({
  setUnlocked,
  loadAccounts
});
</script>
