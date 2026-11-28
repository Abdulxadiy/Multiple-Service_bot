<template>
  <div>
    <div class="flex items-center justify-between pt-1">
      <h2 class="text-[23px] font-extrabold tracking-tight">Moliya</h2>
      <button type="button" class="btn-soft !text-[13px] !px-3.5" @click="openSheet('finCategories')">🏷 Kategoriyalar</button>
    </div>

    <Segmented v-model="period" :options="periods" class="mt-3" />

    <!-- Davr bo'yicha xulosa va diagramma -->
    <div class="card mt-3 p-4">
      <div class="grid grid-cols-2 gap-2 mb-3">
        <div class="rounded-2xl bg-pos/10 px-3 py-2.5">
          <div class="text-[11px] font-semibold text-pos">↓ Kirim</div>
          <div class="text-[15px] font-bold tabular-nums mt-0.5"><AnimatedNumber :value="overview?.month_income || 0" /></div>
        </div>
        <div class="rounded-2xl bg-neg/10 px-3 py-2.5">
          <div class="text-[11px] font-semibold text-neg">↑ Chiqim</div>
          <div class="text-[15px] font-bold tabular-nums mt-0.5"><AnimatedNumber :value="overview?.month_expense || 0" /></div>
        </div>
      </div>
      <div v-if="chartItems.length" class="flex items-center gap-4">
        <DonutChart :key="period" :items="chartItems" center-label="Chiqim" :center-value="moneyShort(overview.month_expense)" />
        <div class="flex-1 min-w-0 space-y-1.5">
          <div v-for="c in chartItems" :key="c.label" class="flex items-center gap-2 text-xs">
            <span class="w-2.5 h-2.5 rounded-[4px] flex-shrink-0" :style="{ background: c.color }"></span>
            <span class="truncate flex-1">{{ c.label }}</span>
            <b class="tabular-nums">{{ c.pct }}%</b>
          </div>
        </div>
      </div>
      <div v-else-if="overview" class="text-center text-[13px] text-hint py-3">Bu davrda chiqim yo'q</div>
      <Skeleton v-else class="h-[132px]" />
    </div>

    <!-- Hamyonlar -->
    <div class="sec-title">
      Hamyonlar
      <button v-if="walletFilter" type="button" class="sec-link" @click="walletFilter = null">✕ Filtrni olish</button>
    </div>
    <div class="flex gap-2.5 overflow-x-auto -mx-4 px-4 pb-1 snap-x">
      <button
        v-for="(w, i) in walletList"
        :key="w.id"
        type="button"
        class="relative min-w-[156px] rounded-[20px] p-3.5 text-left text-white snap-start active:scale-[.97] transition shadow-soft"
        :class="walletFilter && walletFilter !== w.id ? 'opacity-50' : ''"
        :style="{ background: walletGradient(i) }"
        @click="toggleWallet(w.id)"
      >
        <div class="text-xs opacity-90 truncate pr-6">{{ w.name }}</div>
        <div class="text-[17px] font-extrabold mt-1.5 tabular-nums">{{ money(w.balance) }}</div>
        <span v-if="w.is_default" class="text-[10px] font-bold bg-white/20 px-1.5 py-0.5 rounded-md mt-1.5 inline-block">Asosiy</span>
        <span class="absolute right-1.5 top-1.5 w-8 h-8 flex items-center justify-center rounded-full active:bg-white/20" @click.stop="openSheet('wallet', { wallet: w })">⋯</span>
      </button>
      <button type="button" class="min-w-[92px] rounded-[20px] border-2 border-dashed border-line text-hint font-semibold text-[13px] active:scale-95 transition" @click="openSheet('wallet')">＋ Yangi</button>
    </div>

    <!-- Amallar -->
    <div class="sec-title">
      Amallar
      <div class="flex gap-1">
        <button
          v-for="f in typeFilters"
          :key="f.id"
          type="button"
          class="px-2.5 py-1 rounded-lg text-xs font-semibold transition"
          :class="typeFilter === f.id ? f.on : 'text-hint'"
          @click="typeFilter = f.id"
        >
          {{ f.label }}
        </button>
      </div>
    </div>

    <div v-if="loading && !transactions.length" class="card px-4 divided">
      <div v-for="i in 4" :key="i" class="row-item">
        <Skeleton class="w-10 h-10" rounded="rounded-[13px]" />
        <div class="flex-1 space-y-2"><Skeleton class="h-3.5 w-2/3" rounded="rounded" /><Skeleton class="h-3 w-1/3" rounded="rounded" /></div>
      </div>
    </div>
    <EmptyState v-else-if="!filtered.length" icon="🧾" title="Amallar topilmadi" text="Bu davr uchun kirim yoki chiqim yo'q." action="＋ Amal qo'shish" @action="openSheet('tx')" />
    <div v-else class="space-y-3">
      <div v-for="g in groups" :key="g.label">
        <div class="flex items-center justify-between text-xs font-semibold text-hint px-1 mb-1.5">
          <span>{{ g.label }}</span>
          <span class="tabular-nums">{{ dayTotal(g.items) }}</span>
        </div>
        <div class="card overflow-hidden">
          <TransitionGroup name="list" tag="div" class="relative divided">
            <SwipeRow
              v-for="(tx, i) in g.items"
              :id="`tx${tx.id}`"
              :key="tx.id"
              :style="{ '--i': i }"
              :actions="[
                { label: 'Tahrir', icon: '✏️', color: '#3b82f6', onClick: () => openSheet('tx', { tx }) },
                { label: 'O\'chir', icon: '🗑', color: '#e5484d', onClick: () => remove(tx) }
              ]"
              @tap="openSheet('tx', { tx })"
            >
              <div class="row-item px-4">
                <div class="ic" :class="tx.type === 'income' ? 'bg-pos/10' : 'bg-acc/10'">{{ catIcon(tx.category, tx.type) }}</div>
                <div class="flex-1 min-w-0">
                  <div class="text-[14px] font-semibold truncate">{{ tx.category }}</div>
                  <div class="text-xs text-hint mt-0.5 truncate">{{ tx.note ? `${tx.note} · ` : '' }}{{ tx.wallet_name }} · {{ hhmm(tx.created_at) }}</div>
                </div>
                <div class="text-[14px] font-bold tabular-nums" :class="tx.type === 'income' ? 'text-pos' : 'text-neg'">{{ tx.type === 'income' ? '+' : '−' }}{{ money(tx.amount) }}</div>
              </div>
            </SwipeRow>
          </TransitionGroup>
        </div>
      </div>
      <p class="text-center text-[11px] text-hint pt-1">💡 Amalni chapga surib tahrirlash yoki o'chirish mumkin</p>
    </div>

    <button type="button" class="fixed z-30 right-4 bottom-[calc(80px+env(safe-area-inset-bottom))] w-14 h-14 rounded-[20px] bg-acc text-white text-3xl shadow-hero active:scale-90 transition flex items-center justify-center" aria-label="Yangi amal" @click="openSheet('tx')">＋</button>
  </div>
</template>

<script setup>
import { ref, computed, watch, onActivated } from 'vue';
import { api, cache } from '../services/api';
import { state, openSheet, deleteWithUndo, financeChanged, toastError, wallets } from '../store';
import { money, moneyShort, hhmm, catIcon, groupByDay, walletGradient, CHART_COLORS } from '../utils/format';
import Segmented from '../components/ui/Segmented.vue';
import DonutChart from '../components/ui/DonutChart.vue';
import AnimatedNumber from '../components/ui/AnimatedNumber.vue';
import SwipeRow from '../components/ui/SwipeRow.vue';
import Skeleton from '../components/ui/Skeleton.vue';
import EmptyState from '../components/ui/EmptyState.vue';

const periods = [
  { id: 'today', label: 'Bugun' },
  { id: 'week', label: 'Hafta' },
  { id: 'month', label: 'Oy' },
  { id: 'all', label: 'Hammasi' }
];
const typeFilters = [
  { id: '', label: 'Hammasi', on: 'bg-acc/10 text-acc' },
  { id: 'income', label: 'Kirim', on: 'bg-pos/10 text-pos' },
  { id: 'expense', label: 'Chiqim', on: 'bg-neg/10 text-neg' }
];

const period = ref('month');
const walletFilter = ref(null);
const typeFilter = ref('');
const overview = ref(cache.get('overview_month') || null);
const transactions = ref(cache.get('tx_month_') || []);
const loading = ref(false);

const walletList = computed(() => wallets());

const chartItems = computed(() => {
  const list = overview.value?.category_breakdown || [];
  const top = list.slice(0, 5).map((c, i) => ({ label: c.category, value: c.total, pct: Math.round(c.percentage), color: CHART_COLORS[i] }));
  const rest = list.slice(5);
  if (rest.length) {
    const value = rest.reduce((s, c) => s + c.total, 0);
    const pct = Math.round(rest.reduce((s, c) => s + c.percentage, 0));
    top.push({ label: 'Boshqalar', value, pct, color: CHART_COLORS[7] });
  }
  return top;
});

const filtered = computed(() => (typeFilter.value ? transactions.value.filter((t) => t.type === typeFilter.value) : transactions.value));
const groups = computed(() => groupByDay(filtered.value, (t) => t.created_at));

function dayTotal(items) {
  const s = items.reduce((acc, t) => acc + (t.type === 'income' ? t.amount : -t.amount), 0);
  return `${s >= 0 ? '+' : '−'}${money(Math.abs(s))}`;
}

let seq = 0;
async function load() {
  const p = period.value;
  const w = walletFilter.value;
  const key = `${p}_${w || ''}`;
  const cachedTx = cache.get(`tx_${key}`);
  if (cachedTx) transactions.value = cachedTx;
  const cachedOv = cache.get(`overview_${p}`);
  if (cachedOv) overview.value = cachedOv;
  else overview.value = null;
  if (!cachedTx) transactions.value = [];

  const my = ++seq;
  loading.value = true;
  try {
    const params = { period: p, limit: 200 };
    if (w) params.wallet_id = w;
    const [ov, txs] = await Promise.all([api.getFinanceOverview(p), api.getTransactions(params)]);
    if (my !== seq) return;
    overview.value = ov;
    transactions.value = txs;
    cache.set(`overview_${p}`, ov);
    cache.set(`tx_${key}`, txs);
  } catch (e) {
    if (my === seq) toastError(e);
  } finally {
    if (my === seq) loading.value = false;
  }
}

function toggleWallet(id) {
  walletFilter.value = walletFilter.value === id ? null : id;
}

function remove(tx) {
  const idx = transactions.value.indexOf(tx);
  deleteWithUndo({
    text: "Amal o'chirildi",
    remove: () => transactions.value.splice(idx, 1),
    restore: () => transactions.value.splice(idx, 0, tx),
    commit: async () => {
      await api.deleteTransaction(tx.id);
      financeChanged();
    }
  });
}

watch([period, walletFilter], load);
watch(() => state.rev.finance, load);

load();
let lastActivated = Date.now();
onActivated(() => {
  if (Date.now() - lastActivated > 30000) load();
  lastActivated = Date.now();
});
</script>
