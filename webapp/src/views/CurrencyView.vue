<template>
  <div class="space-y-4 pb-24">
    <!-- Header -->
    <div class="pt-2">
      <h2 class="text-xl font-bold text-tg-text">Valyuta Kurslari & Konvertor</h2>
      <p class="text-xs text-tg-hint">O'zbekiston Respublikasi Markaziy Banki (CBU)</p>
    </div>

    <!-- Converter Card -->
    <div class="p-5 rounded-3xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800 space-y-4">
      <h3 class="text-xs font-bold text-tg-text uppercase tracking-wider flex items-center gap-1.5">
        <span>🧮</span> Tezkor Hisoblagich (Kalkulyator)
      </h3>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center">
        <!-- From -->
        <div class="bg-tg-bg p-3.5 rounded-2xl border border-gray-100 dark:border-gray-800">
          <label class="block text-[11px] text-tg-hint mb-1">Mendan</label>
          <div class="flex items-center gap-2">
            <input
              v-model.number="amount"
              type="number"
              min="0"
              placeholder="0"
              @input="calculate"
              class="w-full bg-transparent text-xl font-bold text-tg-text focus:outline-none"
            />
            <select
              v-model="fromCcy"
              @change="calculate"
              class="bg-tg-secondaryBg text-tg-text text-xs font-bold px-2.5 py-1.5 rounded-xl border border-transparent focus:outline-none"
            >
              <option value="USD">🇺🇸 USD</option>
              <option value="EUR">🇪🇺 EUR</option>
              <option value="RUB">🇷🇺 RUB</option>
              <option value="UZS">🇺🇿 UZS</option>
              <option value="KZT">🇰🇿 KZT</option>
              <option value="TRY">🇹🇷 TRY</option>
            </select>
          </div>
        </div>

        <!-- Swap Button -->
        <div class="flex justify-center -my-1 sm:my-0">
          <button
            @click="swapCurrencies"
            class="w-10 h-10 rounded-full bg-tg-button text-tg-buttonText flex items-center justify-center font-bold text-sm shadow-md active:scale-95 transition-all"
            title="Almashtirish"
          >
            ⇄
          </button>
        </div>

        <!-- To -->
        <div class="bg-tg-bg p-3.5 rounded-2xl border border-gray-100 dark:border-gray-800">
          <label class="block text-[11px] text-tg-hint mb-1">Menga</label>
          <div class="flex items-center gap-2">
            <div class="w-full text-xl font-bold text-tg-text truncate">
              {{ result !== null ? formatNumber(result) : '...' }}
            </div>
            <select
              v-model="toCcy"
              @change="calculate"
              class="bg-tg-secondaryBg text-tg-text text-xs font-bold px-2.5 py-1.5 rounded-xl border border-transparent focus:outline-none"
            >
              <option value="UZS">🇺🇿 UZS</option>
              <option value="USD">🇺🇸 USD</option>
              <option value="EUR">🇪🇺 EUR</option>
              <option value="RUB">🇷🇺 RUB</option>
              <option value="KZT">🇰🇿 KZT</option>
              <option value="TRY">🇹🇷 TRY</option>
            </select>
          </div>
        </div>
      </div>

      <!-- Rate Info Badge -->
      <div v-if="rateInfo" class="text-center text-xs text-tg-hint pt-1 font-medium">
        1 {{ fromCcy }} ≈ {{ formatNumber(rateInfo) }} {{ toCcy }}
      </div>
    </div>

    <div v-if="isFallback" class="p-3 rounded-2xl bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300 text-xs">
      ⚠️ Markaziy bank serveriga ulanib bo'lmadi. Ko'rsatilgan kurslar taxminiy, haqiqiy kursdan farq qilishi mumkin.
    </div>
    <div v-if="errorMsg" class="p-3 rounded-2xl bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300 text-xs">
      {{ errorMsg }}
    </div>

    <!-- Live Rates Table -->
    <div class="space-y-2">
      <div class="flex items-center justify-between px-1">
        <span class="text-xs font-bold text-tg-hint uppercase">
          Rasmiy Kurslar ({{ lastUpdated || 'Bugun' }})
        </span>
        <button
          @click="loadRates"
          :disabled="loading"
          class="text-xs text-tg-link hover:underline font-medium"
        >
          🔄 Yangilash
        </button>
      </div>

      <div v-if="loading" class="text-center py-8 text-xs text-tg-hint">
        Kurslar yangilanmoqda...
      </div>
      <div v-else class="space-y-2">
        <div
          v-for="item in rates"
          :key="item.ccy"
          class="p-3.5 rounded-2xl bg-tg-secondaryBg flex items-center justify-between border border-gray-100 dark:border-gray-800"
        >
          <div class="flex items-center gap-3">
            <div class="text-2xl">{{ item.flag }}</div>
            <div>
              <p class="text-xs font-bold text-tg-text">{{ item.ccy }}</p>
              <p class="text-[10px] text-tg-hint">{{ item.name_uz }}</p>
            </div>
          </div>
          <div class="text-right">
            <p class="text-sm font-extrabold text-tg-text">
              {{ formatNumber(item.rate) }} so'm
            </p>
            <p
              class="text-[11px] font-semibold"
              :class="item.diff >= 0 ? 'text-green-500' : 'text-red-500'"
            >
              {{ item.diff >= 0 ? `+${item.diff}` : item.diff }}
            </p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { api } from '../services/api';
import { telegram } from '../services/telegram';

const rates = ref([]);
const lastUpdated = ref('');
const loading = ref(false);
const isFallback = ref(false);
const errorMsg = ref('');

const amount = ref(100);
const fromCcy = ref('USD');
const toCcy = ref('UZS');
const result = ref(null);
const rateInfo = ref(null);

onMounted(async () => {
  await loadRates();
  calculate();
});

async function loadRates() {
  loading.value = true;
  try {
    const res = await api.getCurrencyRates();
    rates.value = res.rates;
    lastUpdated.value = res.last_updated;
    isFallback.value = Boolean(res.is_fallback);
    errorMsg.value = '';
  } catch (err) {
    errorMsg.value = err.message || 'Kurslarni yuklab bo\'lmadi';
  } finally {
    loading.value = false;
  }
}

let calcSeq = 0;
async function calculate() {
  const a = Number(amount.value);
  if (!Number.isFinite(a) || a <= 0) {
    result.value = 0;
    return;
  }
  // Eski (sekin) javob yangisini bosib ketmasligi uchun
  const seq = ++calcSeq;
  try {
    const res = await api.convertCurrency(fromCcy.value, toCcy.value, a);
    if (seq !== calcSeq) return;
    result.value = res.result;
    rateInfo.value = res.rate;
  } catch (err) {
    if (seq !== calcSeq) return;
    result.value = null;
    errorMsg.value = err.message || 'Hisoblashda xatolik';
  }
}

function swapCurrencies() {
  telegram.haptic.impact('light');
  const temp = fromCcy.value;
  fromCcy.value = toCcy.value;
  toCcy.value = temp;
  calculate();
}

function formatNumber(num) {
  if (num === null || num === undefined) return '0';
  return Number(num).toLocaleString('ru-RU');
}
</script>
