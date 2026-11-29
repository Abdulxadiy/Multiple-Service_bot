<template>
  <div class="min-h-screen max-w-lg mx-auto" @touchstart.passive="ptrStart" @touchmove.passive="ptrMove" @touchend="ptrEnd">
    <!-- Pastga tortib yangilash belgisi -->
    <div
      class="fixed left-1/2 z-30 -translate-x-1/2 w-9 h-9 rounded-full bg-card shadow-soft flex items-center justify-center transition-opacity"
      :style="{ top: `${Math.min(pull, 80) - 40}px`, opacity: pull > 8 || refreshing ? 1 : 0 }"
    >
      <span
        class="w-4 h-4 border-2 border-acc border-t-transparent rounded-full"
        :class="refreshing ? 'animate-spin' : ''"
        :style="refreshing ? {} : { transform: `rotate(${pull * 4}deg)` }"
      ></span>
    </div>

    <main class="px-4 pt-3 pb-28" :style="{ transform: pull ? `translateY(${Math.min(pull, 80) * 0.5}px)` : '', transition: pulling ? 'none' : 'transform .25s ease' }">
      <Transition :name="tabTransition" mode="out-in" @after-enter="restoreScroll">
        <KeepAlive>
          <component :is="views[activeTab]" :key="activeTab" @switch-tab="switchTab" />
        </KeepAlive>
      </Transition>
    </main>

    <!-- Pastki menyu -->
    <nav class="fixed bottom-0 inset-x-0 z-40 max-w-lg mx-auto bg-card/95 backdrop-blur-xl border-t border-line pb-[env(safe-area-inset-bottom)]">
      <div class="relative grid grid-cols-5 h-[62px]">
        <div
          class="absolute top-0 h-[3px] w-6 rounded-b-full bg-acc transition-transform duration-300 ease-[cubic-bezier(.2,.8,.2,1)]"
          :style="{ left: 'calc(10% - 12px)', transform: `translateX(${tabIndex * navStep}px)` }"
        ></div>
        <button
          v-for="item in navItems"
          :key="item.id"
          type="button"
          class="flex flex-col items-center justify-center gap-0.5 active:scale-90 transition-transform"
          :class="activeTab === item.id ? 'text-acc' : 'text-hint'"
          @click="switchTab(item.id)"
        >
          <span class="text-[21px] leading-none transition-all duration-300" :class="activeTab === item.id ? 'scale-110' : 'grayscale opacity-60'">{{ item.icon }}</span>
          <span class="text-[10px] font-semibold">{{ item.label }}</span>
        </button>
      </div>
    </nav>

    <!-- Bildirishnoma -->
    <Transition name="toast">
      <div
        v-if="state.toast"
        :key="state.toast.id"
        class="fixed z-[60] left-4 right-4 max-w-md mx-auto bottom-[calc(76px+env(safe-area-inset-bottom))] rounded-2xl px-4 py-3 flex items-center justify-between gap-3 shadow-xl text-[13px] font-medium bg-slate-800 text-white dark:bg-slate-100 dark:text-slate-900"
        @click="!state.toast.undo && dismissToast()"
      >
        <span class="flex items-center gap-2">
          <span v-if="state.toast.type === 'error'">⚠️</span>
          {{ state.toast.text }}
        </span>
        <button v-if="state.toast.undo" type="button" class="font-extrabold text-sky-400 dark:text-blue-600 tracking-wide active:scale-95" @click.stop="state.toast.undo()">
          QAYTARISH
        </button>
      </div>
    </Transition>

    <!-- Oynalar (bottom sheet) -->
    <component
      v-if="renderedSheet"
      :is="sheets[renderedSheet.name]"
      :key="renderedSheet.key"
      v-bind="renderedSheet.props"
      :open="sheetVisible"
      @close="closeSheet"
      @closed="onSheetClosed"
    />

    <!-- Rasmni to'liq ekranda ko'rish -->
    <Transition name="fade">
      <div v-if="state.photo" class="fixed inset-0 z-[70] bg-black/90 flex items-center justify-center p-4" @click="state.photo = null">
        <img :src="state.photo" alt="Eslatma rasmi" class="max-w-full max-h-full rounded-2xl animate-pop" />
        <button type="button" class="absolute top-4 right-4 w-10 h-10 rounded-full bg-white/15 text-white text-lg">✕</button>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, defineAsyncComponent } from 'vue';
import { telegram } from './services/telegram';
import { getVaultToken } from './services/api';
import {
  state, closeSheet, dismissToast, loadDashboard, loadFinanceCategories, loadVaultCategories,
  flushPendingDeletes, toastError, openSheet, hasPin
} from './store';

import DashboardView from './views/DashboardView.vue';
import FinanceView from './views/FinanceView.vue';

// Kam ishlatiladigan bo'limlar va oynalar kerak bo'lganda yuklanadi (lazy load)
const views = {
  dashboard: DashboardView,
  finance: FinanceView,
  vault: defineAsyncComponent(() => import('./views/VaultView.vue')),
  reminders: defineAsyncComponent(() => import('./views/RemindersView.vue')),
  currency: defineAsyncComponent(() => import('./views/CurrencyView.vue'))
};

const sheets = {
  tx: defineAsyncComponent(() => import('./components/sheets/TransactionSheet.vue')),
  wallet: defineAsyncComponent(() => import('./components/sheets/WalletSheet.vue')),
  finCategories: defineAsyncComponent(() => import('./components/sheets/FinanceCategoriesSheet.vue')),
  reminder: defineAsyncComponent(() => import('./components/sheets/ReminderSheet.vue')),
  account: defineAsyncComponent(() => import('./components/sheets/AccountSheet.vue')),
  pin: defineAsyncComponent(() => import('./components/sheets/PinSheet.vue')),
  vaultCategories: defineAsyncComponent(() => import('./components/sheets/VaultCategoriesSheet.vue'))
};

const navItems = [
  { id: 'dashboard', label: 'Asosiy', icon: '🏠' },
  { id: 'finance', label: 'Moliya', icon: '💰' },
  { id: 'vault', label: 'Parollar', icon: '🔐' },
  { id: 'reminders', label: 'Eslatma', icon: '⏰' },
  { id: 'currency', label: 'Valyuta', icon: '💱' }
];
const order = navItems.map((n) => n.id);

const activeTab = ref('dashboard');
const tabIndex = computed(() => order.indexOf(activeTab.value));
const tabTransition = ref('tab-fwd');
const navStep = ref(0);
const scrollPositions = {};

function measureNav() {
  navStep.value = Math.min(window.innerWidth, 512) / 5;
}

function switchTab(id) {
  if (id === activeTab.value) {
    window.scrollTo({ top: 0, behavior: 'smooth' });
    return;
  }
  telegram.haptic.selection();
  scrollPositions[activeTab.value] = window.scrollY;
  tabTransition.value = order.indexOf(id) > tabIndex.value ? 'tab-fwd' : 'tab-back';
  activeTab.value = id;
  if (id === 'vault' && !getVaultToken()) {
    openSheet('pin', { mode: hasPin() ? 'verify' : 'setup' });
  }
}

function restoreScroll() {
  window.scrollTo(0, scrollPositions[activeTab.value] || 0);
}

// ---- Oynalarni yopish animatsiyasi bilan boshqarish ----
const renderedSheet = ref(null);
const sheetVisible = ref(false);
watch(
  () => state.sheet,
  (s) => {
    if (s) {
      renderedSheet.value = s;
      sheetVisible.value = true;
    } else {
      sheetVisible.value = false;
    }
  }
);
function onSheetClosed() {
  if (!state.sheet) renderedSheet.value = null;
}

// ---- Telegram "Orqaga" tugmasi ----
function onBack() {
  if (state.photo) state.photo = null;
  else if (state.sheet) closeSheet();
  else if (activeTab.value !== 'dashboard') switchTab('dashboard');
}
watch(
  () => [activeTab.value, Boolean(state.sheet), Boolean(state.photo)],
  ([tab, sheet, photo]) => {
    telegram.backButton.set(tab !== 'dashboard' || sheet || photo ? onBack : null);
  }
);

// ---- Pastga tortib yangilash ----
const pull = ref(0);
const pulling = ref(false);
const refreshing = ref(false);
let py = 0;
let canPull = false;

function ptrStart(e) {
  canPull = window.scrollY <= 0 && !state.sheet && !refreshing.value;
  py = e.touches[0].clientY;
}
function ptrMove(e) {
  if (!canPull) return;
  const dy = e.touches[0].clientY - py;
  if (dy <= 0) {
    pull.value = 0;
    return;
  }
  pulling.value = true;
  const next = Math.min(110, dy * 0.55);
  if (pull.value < 70 && next >= 70) telegram.haptic.impact('light');
  pull.value = next;
}
async function ptrEnd() {
  if (!pulling.value) return;
  pulling.value = false;
  if (pull.value >= 70) {
    refreshing.value = true;
    pull.value = 56;
    await refreshCurrent();
    refreshing.value = false;
  }
  pull.value = 0;
}

async function refreshCurrent() {
  const tab = activeTab.value;
  try {
    if (tab === 'finance') state.rev.finance++;
    if (tab === 'reminders') state.rev.reminders++;
    if (tab === 'vault') state.rev.vault++;
    if (tab === 'currency') state.rev.currency++;
    await Promise.all([loadDashboard(), loadFinanceCategories()]);
    telegram.haptic.notification('success');
  } catch (e) {
    toastError(e);
  }
}

// Ilova fonga o'tsa: "Qaytarish" kutayotgan o'chirishlarni bajarib qo'yamiz
function onVisibility() {
  if (document.hidden) flushPendingDeletes();
  else if (Date.now() - lastLoad > 60000) {
    lastLoad = Date.now();
    loadDashboard().catch(() => {});
  }
}
let lastLoad = Date.now();

onMounted(() => {
  telegram.init();
  measureNav();
  window.addEventListener('resize', measureNav);
  document.addEventListener('visibilitychange', onVisibility);
  window.addEventListener('pagehide', flushPendingDeletes);

  // Keshdagi ma'lumot darhol ko'rinadi, yangisi fonda yuklanadi
  loadDashboard().catch(toastError);
  loadFinanceCategories();
  loadVaultCategories();

  // Bot'dan "?tab=reminders" kabi havola bilan ochilsa
  const tab = new URLSearchParams(location.search).get('tab') || window.Telegram?.WebApp?.initDataUnsafe?.start_param;
  if (tab && order.includes(tab)) switchTab(tab);
});

onBeforeUnmount(() => {
  window.removeEventListener('resize', measureNav);
  document.removeEventListener('visibilitychange', onVisibility);
  window.removeEventListener('pagehide', flushPendingDeletes);
});
</script>
