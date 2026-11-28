<template>
  <div v-if="isOpen" class="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/60 backdrop-blur-sm p-0 sm:p-4 animate-fade-in">
    <div class="w-full max-w-lg bg-tg-bg rounded-t-3xl sm:rounded-3xl p-6 shadow-2xl border border-gray-100 dark:border-gray-800 max-h-[90vh] overflow-y-auto">
      <div class="flex items-center justify-between pb-4 border-b border-gray-100 dark:border-gray-800">
        <h3 class="text-lg font-bold text-tg-text">
          {{ isEdit ? 'Amalni tahrirlash' : 'Yangi amal qo\'shish' }}
        </h3>
        <button @click="close" class="text-tg-hint hover:text-tg-text p-2 rounded-full">
          ✕
        </button>
      </div>

      <!-- Type Switcher -->
      <div class="grid grid-cols-2 gap-2 my-4 p-1 bg-tg-secondaryBg rounded-2xl">
        <button
          type="button"
          @click="setType('expense')"
          :class="form.type === 'expense' ? 'bg-red-500 text-white shadow-md' : 'text-tg-hint'"
          class="py-2.5 rounded-xl font-semibold text-sm transition-all duration-200"
        >
          🔴 Chiqim
        </button>
        <button
          type="button"
          @click="setType('income')"
          :class="form.type === 'income' ? 'bg-green-500 text-white shadow-md' : 'text-tg-hint'"
          class="py-2.5 rounded-xl font-semibold text-sm transition-all duration-200"
        >
          🟢 Kirim
        </button>
      </div>

      <!-- Amount Input -->
      <div class="mb-4">
        <label class="block text-xs font-medium text-tg-hint mb-1">Summa (so'mda)</label>
        <div class="relative">
          <input
            v-model.number="form.amount"
            type="number"
            placeholder="0"
            class="w-full bg-tg-secondaryBg text-tg-text text-2xl font-bold rounded-2xl px-4 py-3 border border-transparent focus:border-tg-button focus:outline-none transition-all"
            required
          />
          <span class="absolute right-4 top-4 text-tg-hint font-medium">so'm</span>
        </div>

        <!-- Quick Amount Badges -->
        <div class="flex flex-wrap gap-1.5 mt-2">
          <button
            v-for="preset in [10000, 50000, 100000, 500000, 1000000]"
            :key="preset"
            type="button"
            @click="addAmount(preset)"
            class="px-2.5 py-1 text-xs font-medium bg-tg-secondaryBg text-tg-hint rounded-lg hover:bg-gray-200 dark:hover:bg-gray-700 active:scale-95 transition-all"
          >
            +{{ formatBadge(preset) }}
          </button>
        </div>
      </div>

      <!-- Wallet Selector -->
      <div class="mb-4">
        <label class="block text-xs font-medium text-tg-hint mb-1">Hamyon</label>
        <div class="grid grid-cols-2 sm:grid-cols-3 gap-2">
          <button
            v-for="w in wallets"
            :key="w.id"
            type="button"
            @click="form.wallet_id = w.id"
            :class="form.wallet_id === w.id ? 'border-tg-button bg-tg-button/10 text-tg-button font-bold' : 'border-gray-200 dark:border-gray-800 text-tg-text'"
            class="p-2.5 text-xs rounded-xl border text-left flex flex-col justify-between transition-all"
          >
            <span>{{ w.name }}</span>
            <span class="text-[10px] text-tg-hint">{{ formatMoney(w.balance) }}</span>
          </button>
        </div>
      </div>

      <!-- Category Selector -->
      <div class="mb-4">
        <label class="block text-xs font-medium text-tg-hint mb-1">Kategoriya</label>
        <div class="grid grid-cols-2 gap-2 max-h-40 overflow-y-auto p-1">
          <button
            v-for="cat in filteredCategories"
            :key="cat.id"
            type="button"
            @click="form.category = cat.name"
            :class="form.category === cat.name ? 'border-tg-button bg-tg-button/10 text-tg-button font-bold' : 'border-gray-200 dark:border-gray-800 text-tg-text'"
            class="p-2.5 text-xs rounded-xl border text-left truncate transition-all"
          >
            {{ cat.name }}
          </button>
        </div>
      </div>

      <!-- Note Input -->
      <div class="mb-6">
        <label class="block text-xs font-medium text-tg-hint mb-1">Izoh (ixtiyoriy)</label>
        <input
          v-model="form.note"
          maxlength="255"
          type="text"
          placeholder="Masalan: Tushlik, taxi..."
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
        />
      </div>

      <!-- Submit / Delete Buttons -->
      <div class="flex gap-2">
        <button
          v-if="isEdit"
          type="button"
          @click="onDelete"
          class="px-4 py-3 bg-red-100 text-red-600 rounded-2xl font-bold text-sm hover:bg-red-200 active:scale-95 transition-all"
        >
          🗑 O'chirish
        </button>
        <button
          type="button"
          @click="onSubmit"
          :disabled="loading || !amountValid || !form.category"
          class="flex-1 py-3.5 bg-tg-button text-tg-buttonText rounded-2xl font-bold text-sm shadow-lg shadow-blue-500/20 active:scale-95 disabled:opacity-50 transition-all"
        >
          {{ loading ? 'Saqlanmoqda...' : 'Saqlash' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue';
import { telegram } from '../services/telegram';

const props = defineProps({
  isOpen: Boolean,
  isEdit: Boolean,
  initialData: Object,
  wallets: Array,
  categories: Array,
  loading: Boolean
});

const emit = defineEmits(['close', 'submit', 'delete']);

const form = ref({
  type: 'expense',
  amount: null,
  wallet_id: null,
  category: '',
  note: ''
});

const MAX_AMOUNT = 1e15;

const filteredCategories = computed(() => {
  return (props.categories || []).filter(c => c.type === form.value.type);
});


watch(() => [props.isOpen, props.initialData], ([open, data]) => {
  if (!open) return;
  if (data) {
    form.value = {
      id: data.id,
      type: data.type || 'expense',
      amount: data.amount ?? null,
      wallet_id: data.wallet_id ?? defaultWalletId(),
      category: data.category || '',
      note: data.note || ''
    };
  } else {
    resetForm();
  }
  ensureCategory();
}, { immediate: true });

function defaultWalletId() {
  const w = props.wallets?.find(w => w.is_default) || props.wallets?.[0];
  return w?.id || null;
}

// Kategoriya bo'sh bo'lsa, tanlangan turdagi birinchi kategoriyani qo'yamiz
function ensureCategory() {
  const list = filteredCategories.value;
  if (!form.value.category || (list.length && !list.some(c => c.name === form.value.category) && !props.isEdit)) {
    form.value.category = list[0]?.name || '';
  }
}

const amountValid = computed(() => {
  const a = Number(form.value.amount);
  return Number.isFinite(a) && Math.round(a) > 0 && a <= MAX_AMOUNT;
});

function resetForm() {
  form.value = {
    type: 'expense',
    amount: null,
    wallet_id: defaultWalletId(),
    category: '',
    note: ''
  };
}


function setType(t) {
  form.value.type = t;
  telegram.haptic.selection();
  const firstCat = filteredCategories.value[0];
  form.value.category = firstCat ? firstCat.name : '';
}

function addAmount(val) {
  form.value.amount = (form.value.amount || 0) + val;
  telegram.haptic.impact('light');
}

function formatBadge(val) {
  if (val >= 1000000) return `${val / 1000000} mln`;
  if (val >= 1000) return `${val / 1000}k`;
  return val;
}

function formatMoney(amount) {
  return `${(amount || 0).toLocaleString('ru-RU')} so'm`;
}

function close() {
  emit('close');
}

function onSubmit() {
  telegram.haptic.impact('medium');
  if (!amountValid.value) return;
  emit('submit', {
    ...form.value,
    amount: Math.round(Number(form.value.amount)),
    note: form.value.note?.trim() || null
  });
}

function onDelete() {
  telegram.haptic.notification('warning');
  emit('delete', form.value.id);
}
</script>
