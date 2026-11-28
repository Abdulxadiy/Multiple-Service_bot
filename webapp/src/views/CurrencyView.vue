<template>
  <div>
    <div class="flex items-center justify-between pt-1">
      <h2 class="text-[23px] font-extrabold tracking-tight">Valyuta</h2>
      <span class="text-[11px] text-hint font-medium">🏦 CBU · {{ lastUpdated || '...' }}</span>
    </div>

    <div v-if="isFallback" class="mt-3 rounded-2xl bg-warn/10 text-warn text-xs font-medium px-3.5 py-2.5">
      ⚠️ CBU bilan bog'lanib bo'lmadi, kurslar taxminiy.
    </div>

    <!-- Kalkulyator -->
    <div class="card mt-3 p-4">
      <label class="label">Summa</label>
      <div class="flex items-center gap-2">
        <input v-model.number="amount" type="number" inputmode="decimal" min="0" class="field !text-[22px] !font-extrabold flex-1 min-w-0" placeholder="0" />
        <select v-model="fromCcy" class="field !w-[108px] !px-3 font-semibold">
          <option v-for="c in ccyList" :key="c.ccy" :value="c.ccy">{{ c.flag }} {{ c.ccy }}</option>
        </select>
      </div>

      <div class="flex items-center gap-3 my-2.5">
        <div class="flex-1 h-px bg-line"></div>
        <button type="button" class="w-10 h-10 rounded-full bg-acc/10 text-acc text-lg flex items-center justify-center transition-transform duration-300 active:scale-90" :style="{ transform: `rotate(${swaps * 180}deg)` }" aria-label="Almashtirish" @click="swap">⇅</button>
        <div class="flex-1 h-px bg-line"></div>
      </div>

      <div class="flex items-center gap-2">
        <div class="flex-1 min-w-0 rounded-2xl bg-acc/[.07] px-4 py-3">
          <div class="text-[22px] font-extrabold tabular-nums truncate text-acc">
            <AnimatedNumber :value="result || 0" :format="fmt" :duration="400" />
          </div>
        </div>
        <select v-model="toCcy" class="field !w-[108px] !px-3 font-semibold">
          <option v-for="c in ccyList" :key="c.ccy" :value="c.ccy">{{ c.flag }} {{ c.ccy }}</option>
        </select>
      </div>
      <p v-if="unitRate" class="text-xs text-hint mt-2.5 text-center">1 {{ fromCcy }} = {{ fmt(unitRate) }} {{ toCcy }}</p>

      <div class="flex gap-2 mt-3 overflow-x-auto -mx-4 px-4">
        <button v-for="p in presets" :key="p.label" type="button" class="chip bg-card2 text-ink" @click="applyPreset(p)">{{ p.label }}</button>
      </div>
    </div>

    <!-- Kurslar -->
    <div class="sec-title">Bugungi kurslar</div>
    <div v-if="!rates.length && loading" class="card px-4 divided">
      <div v-for="i in 5" :key="i" class="row-item"><Skeleton class="h-5 w-full" rounded="rounded" /></div>
    </div>
    <div v-else class="card px-4 divided">
      <TransitionGroup name="list">
        <button v-for="(r, i) in rates" :key="r.ccy" type="button" class="row-item w-full text-left active:opacity-70" :style="{ '--i': i }" @click="pick(r.ccy)">
          <div class="ic bg-card2 text-xl">{{ r.flag }}</div>
          <div class="flex-1 min-w-0">
            <div class="text-[14px] font-semibold">{{ r.ccy }}</div>
            <div class="text-xs text-hint truncate">{{ r.name_uz }}</div>
          </div>
          <div class="text-right">
            <div class="text-[14px] font-bold tabular-nums">{{ fmt(r.rate) }}</div>
            <div class="text-[11px] font-semibold" :class="r.diff >= 0 ? 'text-pos' : 'text-neg'">{{ r.diff >= 0 ? '▲ +' : '▼ ' }}{{ r.diff }}</div>
          </div>
        </button>
      </TransitionGroup>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue';
import { api, cache } from '../services/api';
import { state, toastError } from '../store';
import { telegram } from '../services/telegram';
import AnimatedNumber from '../components/ui/AnimatedNumber.vue';
import Skeleton from '../components/ui/Skeleton.vue';

const cached = cache.get('rates');
const rates = ref(cached?.rates || []);
const lastUpdated = ref(cached?.last_updated || '');
const isFallback = ref(Boolean(cached?.is_fallback));
const loading = ref(false);

const amount = ref(100);
const fromCcy = ref('USD');
const toCcy = ref('UZS');
const result = ref(null);
const unitRate = ref(null);
const swaps = ref(0);

const ccyList = computed(() => [{ ccy: 'UZS', flag: '🇺🇿' }, ...rates.value.map((r) => ({ ccy: r.ccy, flag: r.flag }))]);

const presets = [
  { label: '💵 100 $', amount: 100, from: 'USD', to: 'UZS' },
  { label: '💵 500 $', amount: 500, from: 'USD', to: 'UZS' },
  { label: '💶 100 €', amount: 100, from: 'EUR', to: 'UZS' },
  { label: '🇷🇺 5 000 ₽', amount: 5000, from: 'RUB', to: 'UZS' },
  { label: "🇺🇿 1 mln so'm → $", amount: 1000000, from: 'UZS', to: 'USD' }
];

function fmt(n) {
  const v = Number(n) || 0;
  return v.toLocaleString('ru-RU', { maximumFractionDigits: v >= 100 ? 0 : 2 }).replace(/,(?=\d{3})/g, ' ');
}

async function loadRates() {
  loading.value = true;
  try {
    const res = await api.getCurrencyRates();
    rates.value = res.rates;
    lastUpdated.value = res.last_updated;
    isFallback.value = Boolean(res.is_fallback);
    cache.set('rates', res);
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}

let seq = 0;
let timer = null;
function calculate() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    const a = Number(amount.value);
    if (!Number.isFinite(a) || a <= 0) {
      result.value = 0;
      return;
    }
    const my = ++seq;
    try {
      const res = await api.convertCurrency(fromCcy.value, toCcy.value, a);
      if (my !== seq) return;
      result.value = res.result;
      unitRate.value = res.rate;
    } catch (e) {
      if (my === seq) toastError(e);
    }
  }, 250);
}

function swap() {
  telegram.haptic.impact('light');
  swaps.value++;
  [fromCcy.value, toCcy.value] = [toCcy.value, fromCcy.value];
}

function applyPreset(p) {
  telegram.haptic.selection();
  amount.value = p.amount;
  fromCcy.value = p.from;
  toCcy.value = p.to;
}

function pick(ccy) {
  telegram.haptic.selection();
  fromCcy.value = ccy;
  toCcy.value = 'UZS';
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

watch([amount, fromCcy, toCcy], calculate);
watch(() => state.rev.currency, loadRates);

loadRates();
calculate();
</script>
