<template>
  <div>
    <div class="flex items-center justify-between pt-1">
      <h2 class="text-[23px] font-extrabold tracking-tight">Parollar</h2>
      <span class="text-[11px] text-hint font-medium">🔒 Shifrlangan seyf</span>
    </div>

    <!-- Qulflangan holat -->
    <template v-if="!state.vaultUnlocked">
      <div class="card mt-4 px-6 py-10 text-center">
        <div class="w-20 h-20 mx-auto rounded-[26px] bg-acc/10 flex items-center justify-center text-4xl animate-pop">🔐</div>
        <h3 class="text-lg font-extrabold mt-4">Seyf qulflangan</h3>
        <p class="text-[13px] text-hint mt-1 max-w-[260px] mx-auto">Parollarni ko'rish uchun PIN-kodingizni kiriting.</p>
        <button type="button" class="btn-primary mt-5" @click="unlock">🔓 PIN bilan ochish</button>
      </div>
      <div class="sec-title">Xavfsizlik</div>
      <div class="card px-4 divided">
        <button type="button" class="row-item w-full text-left" @click="openSheet('pin', { mode: 'recover' })">
          <div class="ic bg-warn/10">❓</div>
          <div class="flex-1 text-[14px] font-medium">PIN-kodni unutdim</div>
          <span class="text-hint text-lg">›</span>
        </button>
      </div>
    </template>

    <!-- Ochiq seyf -->
    <template v-else>
      <div class="mt-4 rounded-[20px] p-3.5 flex items-center gap-3 text-white bg-[linear-gradient(135deg,#0f766e,#10b981)] shadow-soft animate-pop">
        <div class="w-10 h-10 rounded-[13px] bg-white/20 flex items-center justify-center text-lg">🔓</div>
        <div class="flex-1 min-w-0">
          <div class="text-[14px] font-bold">Seyf ochiq</div>
          <div class="text-xs opacity-90">{{ remaining ? `${remaining} dan keyin avtomatik qulflanadi` : 'Ochiq' }}</div>
        </div>
        <button type="button" class="btn !bg-white/20 !text-white text-xs px-3 py-2" @click="lockVault">Qulflash</button>
      </div>

      <div class="relative mt-3">
        <input v-model="search" type="search" class="field !bg-card !pl-11 shadow-soft" placeholder="Qidirish..." />
        <span class="absolute left-4 top-1/2 -translate-y-1/2 text-hint">🔍</span>
        <button v-if="search" type="button" class="absolute right-3 top-1/2 -translate-y-1/2 w-7 h-7 rounded-full bg-card2 text-hint text-xs" @click="search = ''">✕</button>
      </div>

      <div class="flex gap-2 mt-3 overflow-x-auto -mx-4 px-4 pb-1">
        <button type="button" class="chip" :class="!category ? 'bg-acc text-white' : 'bg-card text-ink shadow-soft'" @click="category = null">Hammasi · {{ totalCount }}</button>
        <button
          v-for="c in state.vaultCategories"
          :key="c.id"
          type="button"
          class="chip"
          :class="category === c.id ? 'bg-acc text-white' : 'bg-card text-ink shadow-soft'"
          @click="category = c.id"
        >
          {{ c.name }} <span class="opacity-60">{{ c.account_count }}</span>
        </button>
        <button type="button" class="chip bg-card text-acc shadow-soft" @click="openSheet('vaultCategories')">＋</button>
      </div>

      <div v-if="loading && !accounts.length" class="card px-4 mt-3 divided">
        <div v-for="i in 3" :key="i" class="row-item">
          <Skeleton class="w-10 h-10" rounded="rounded-[13px]" />
          <div class="flex-1 space-y-2"><Skeleton class="h-3.5 w-1/2" rounded="rounded" /><Skeleton class="h-3 w-1/3" rounded="rounded" /></div>
        </div>
      </div>
      <EmptyState
        v-else-if="!accounts.length"
        class="mt-3"
        icon="🗝"
        :title="search ? 'Hech narsa topilmadi' : 'Parollar yo\'q'"
        :text="search ? 'Boshqa so\'z bilan qidirib ko\'ring.' : 'Birinchi parolingizni qo\'shing.'"
        :action="search ? '' : '＋ Parol qo\'shish'"
        @action="openSheet('account')"
      />
      <div v-else class="card mt-3 overflow-hidden">
        <TransitionGroup name="list" tag="div" class="relative divided">
          <div v-for="(a, i) in accounts" :key="a.id" :style="{ '--i': Math.min(i, 10) }" class="bg-card">
            <div class="row-item px-4 cursor-pointer" @click="toggle(a.id)">
              <div class="ic font-bold text-[15px]" :class="iconFor(a).bg ? '' : 'bg-acc/10 text-acc'" :style="iconFor(a).bg ? { background: iconFor(a).bg } : {}">
                {{ iconFor(a).icon || iconFor(a).letter }}
              </div>
              <div class="flex-1 min-w-0">
                <div class="text-[14px] font-semibold truncate">{{ a.title }}</div>
                <div class="text-xs text-hint mt-0.5 truncate font-mono tracking-wider">{{ revealed[a.id] || '••••••••••' }}</div>
              </div>
              <button type="button" class="btn-soft flex-shrink-0" @click.stop="copyPassword(a)">Nusxa</button>
            </div>
            <!-- Kengaytirilgan tafsilot -->
            <div class="grid transition-[grid-template-rows] duration-300 ease-out" :class="expanded === a.id ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]'">
              <div class="overflow-hidden">
                <div class="px-4 pb-3.5 space-y-2">
                  <div v-if="a.login" class="flex items-center justify-between gap-2 bg-card2 rounded-xl px-3 py-2.5 text-[13px]">
                    <span class="text-hint">👤</span>
                    <span class="flex-1 truncate">{{ a.login }}</span>
                    <button type="button" class="text-acc font-semibold text-xs" @click="copy(a.login, 'Login nusxalandi')">Nusxa</button>
                  </div>
                  <div class="flex items-center justify-between gap-2 bg-card2 rounded-xl px-3 py-2.5 text-[13px]">
                    <span class="text-hint">🔑</span>
                    <span class="flex-1 truncate font-mono">{{ revealed[a.id] || '••••••••••' }}</span>
                    <button type="button" class="text-acc font-semibold text-xs" @click="reveal(a)">{{ revealed[a.id] ? 'Yashirish' : 'Ko\'rsatish' }}</button>
                  </div>
                  <p v-if="a.note" class="text-xs text-hint px-1 whitespace-pre-line break-words">📝 {{ a.note }}</p>
                  <div class="flex items-center justify-between pt-0.5">
                    <span class="text-[11px] text-hint px-1">Yangilangan: {{ a.updated_at }}</span>
                    <button type="button" class="btn-soft" @click="openSheet('account', { account: a })">✏️ Tahrirlash</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </TransitionGroup>
      </div>

      <div class="sec-title">Xavfsizlik</div>
      <div class="card px-4 divided">
        <button type="button" class="row-item w-full text-left" @click="openSheet('pin', { mode: 'change' })">
          <div class="ic bg-acc/10">🔄</div>
          <div class="flex-1 text-[14px] font-medium">PIN-kodni o'zgartirish</div>
          <span class="text-hint text-lg">›</span>
        </button>
        <button type="button" class="row-item w-full text-left" @click="openSheet('pin', { mode: 'newcode' })">
          <div class="ic bg-warn/10">🔑</div>
          <div class="flex-1 text-[14px] font-medium">Yangi tiklash kodi olish</div>
          <span class="text-hint text-lg">›</span>
        </button>
        <button type="button" class="row-item w-full text-left" @click="openSheet('vaultCategories')">
          <div class="ic bg-neg/10">🏷</div>
          <div class="flex-1 text-[14px] font-medium">Kategoriyalarni boshqarish</div>
          <span class="text-hint text-lg">›</span>
        </button>
      </div>

      <button type="button" class="fixed z-30 right-4 bottom-[calc(80px+env(safe-area-inset-bottom))] w-14 h-14 rounded-[20px] bg-acc text-white text-3xl shadow-hero active:scale-90 transition flex items-center justify-center" aria-label="Yangi parol" @click="openSheet('account')">＋</button>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onActivated, onDeactivated, onBeforeUnmount } from 'vue';
import { api, getVaultExpiresAt } from '../services/api';
import { state, openSheet, lockVault, handleVaultError, toast, setVaultUnlocked, hasPin } from '../store';
import { telegram } from '../services/telegram';
import { serviceIcon, copyText } from '../utils/format';
import Skeleton from '../components/ui/Skeleton.vue';
import EmptyState from '../components/ui/EmptyState.vue';

const accounts = ref([]);
const loading = ref(false);
const search = ref('');
const category = ref(null);
const expanded = ref(null);
const revealed = reactive({});
const revealTimers = {};
const REVEAL_MS = 30000;

const totalCount = computed(() => state.vaultCategories.reduce((s, c) => s + c.account_count, 0));

function iconFor(a) {
  return serviceIcon(a.title);
}

function unlock() {
  openSheet('pin', { mode: hasPin() ? 'verify' : 'setup' });
}

async function load() {
  if (!state.vaultUnlocked) return;
  loading.value = true;
  try {
    const params = {};
    if (category.value) params.category_id = category.value;
    if (search.value.trim()) params.search = search.value.trim();
    accounts.value = await api.getVaultAccounts(params);
  } catch (e) {
    handleVaultError(e);
  } finally {
    loading.value = false;
  }
}

function toggle(id) {
  telegram.haptic.selection();
  expanded.value = expanded.value === id ? null : id;
}

async function fetchPassword(a) {
  if (revealed[a.id]) return revealed[a.id];
  const res = await api.getVaultPassword(a.id);
  return res.password;
}

async function reveal(a) {
  if (revealed[a.id]) {
    hide(a.id);
    return;
  }
  try {
    telegram.haptic.impact('light');
    revealed[a.id] = await fetchPassword(a);
    clearTimeout(revealTimers[a.id]);
    // Ochilgan parol 30 soniyadan keyin avtomatik yashiriladi
    revealTimers[a.id] = setTimeout(() => hide(a.id), REVEAL_MS);
  } catch (e) {
    handleVaultError(e);
  }
}

function hide(id) {
  delete revealed[id];
  clearTimeout(revealTimers[id]);
  delete revealTimers[id];
}

function clearRevealed() {
  Object.keys(revealed).forEach(hide);
}

async function copy(text, msg) {
  const ok = await copyText(text);
  if (ok) {
    telegram.haptic.notification('success');
    toast(msg);
  } else {
    toast("Nusxalab bo'lmadi", { type: 'error' });
  }
}

async function copyPassword(a) {
  try {
    await copy(await fetchPassword(a), 'Parol nusxalandi 🔑');
  } catch (e) {
    handleVaultError(e);
  }
}

// ---- Avtomatik qulflanish taymeri ----
const now = ref(Date.now());
let ticker = null;
const remaining = computed(() => {
  const exp = getVaultExpiresAt();
  if (!exp || !state.vaultUnlocked) return '';
  const s = Math.max(0, Math.round((exp - now.value) / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
});

function tick() {
  now.value = Date.now();
  const exp = getVaultExpiresAt();
  if (state.vaultUnlocked && exp && exp <= now.value) {
    setVaultUnlocked(null);
    toast('Seyf avtomatik qulflandi 🔒');
  }
}

function startTicker() {
  clearInterval(ticker);
  ticker = setInterval(tick, 1000);
}

let searchTimer = null;
watch(search, () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(load, 300);
});
watch(category, load);
watch(() => state.rev.vault, load);
watch(
  () => state.vaultUnlocked,
  (u) => {
    if (u) load();
    else {
      accounts.value = [];
      expanded.value = null;
      clearRevealed();
    }
  }
);

function onVisibility() {
  if (document.hidden) clearRevealed();
}
document.addEventListener('visibilitychange', onVisibility);

load();
startTicker();
onActivated(startTicker);
onDeactivated(() => {
  clearInterval(ticker);
  clearRevealed();
});
onBeforeUnmount(() => {
  clearInterval(ticker);
  clearTimeout(searchTimer);
  clearRevealed();
  document.removeEventListener('visibilitychange', onVisibility);
});
</script>
