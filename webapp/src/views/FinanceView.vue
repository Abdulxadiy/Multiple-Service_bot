<template>
  <div class="space-y-4 pb-24">
    <!-- Header -->
    <div class="flex items-center justify-between pt-2">
      <div>
        <h2 class="text-xl font-bold text-tg-text">Moliya va Hamyonlar</h2>
        <p class="text-xs text-tg-hint">Balans va kirim-chiqimlar hisobi</p>
      </div>
      <button
        @click="$emit('open-tx', 'expense')"
        class="py-2 px-3.5 bg-tg-button text-tg-buttonText rounded-2xl text-xs font-bold shadow-md active:scale-95 transition-all"
      >
        + Yangi amal
      </button>
    </div>

    <!-- Wallets Carousel -->
    <div class="space-y-2">
      <div class="flex items-center justify-between px-1">
        <span class="text-xs font-bold text-tg-hint uppercase">Hamyonlarim</span>
        <button @click="showAddWallet = true" class="text-xs text-tg-link hover:underline font-medium">
          + Yangi hamyon
        </button>
      </div>

      <div class="flex gap-3 overflow-x-auto pb-1 snap-x">
        <div
          v-for="w in wallets"
          :key="w.id"
          @click="selectedWalletId = (selectedWalletId === w.id ? null : w.id)"
          :class="selectedWalletId === w.id ? 'ring-2 ring-tg-button' : ''"
          class="min-w-[150px] p-4 rounded-2xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800 snap-start flex-shrink-0 cursor-pointer active:scale-95 transition-all"
        >
          <div class="flex items-center justify-between mb-2">
            <span class="text-sm font-semibold truncate">{{ w.name }}</span>
            <span v-if="w.is_default" class="text-[9px] bg-blue-100 text-blue-600 px-1.5 py-0.5 rounded-full font-bold">Asosiy</span>
          </div>
          <p class="text-base font-extrabold text-tg-text">{{ formatMoney(w.balance) }}</p>
        </div>
      </div>
    </div>

    <!-- Period Filter Pills -->
    <div class="flex gap-2 overflow-x-auto py-1">
      <button
        v-for="p in periods"
        :key="p.id"
        @click="selectPeriod(p.id)"
        :class="activePeriod === p.id ? 'bg-tg-button text-tg-buttonText font-bold shadow-sm' : 'bg-tg-secondaryBg text-tg-hint'"
        class="px-3.5 py-1.5 rounded-xl text-xs whitespace-nowrap transition-all"
      >
        {{ p.label }}
      </button>
    </div>

    <!-- Category Expense Breakdown -->
    <div v-if="categoryBreakdown?.length" class="p-4 rounded-2xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800">
      <h4 class="text-xs font-bold text-tg-text uppercase tracking-wider mb-3">
        📊 Xarajatlar taqsimoti (TOP)
      </h4>
      <div class="space-y-2.5">
        <div v-for="cat in categoryBreakdown.slice(0, 5)" :key="cat.category">
          <div class="flex justify-between text-xs font-medium mb-1">
            <span class="truncate">{{ cat.category }}</span>
            <span class="font-bold text-tg-hint">{{ formatMoney(cat.total) }} ({{ cat.percentage }}%)</span>
          </div>
          <div class="w-full bg-gray-200 dark:bg-gray-700 h-2 rounded-full overflow-hidden">
            <div
              class="bg-gradient-to-r from-blue-500 to-indigo-600 h-full rounded-full transition-all duration-500"
              :style="{ width: `${Math.min(cat.percentage, 100)}%` }"
            ></div>
          </div>
        </div>
      </div>
    </div>

    <!-- Transactions Section -->
    <div class="space-y-2">
      <div class="flex items-center justify-between px-1">
        <span class="text-xs font-bold text-tg-hint uppercase">
          Tranzaksiyalar ({{ transactions.length }})
        </span>
        <div class="flex gap-1 text-xs">
          <button
            @click="filterType = ''"
            :class="!filterType ? 'font-bold text-tg-button' : 'text-tg-hint'"
            class="px-1.5 py-0.5"
          >
            Barchasi
          </button>
          <span>•</span>
          <button
            @click="filterType = 'income'"
            :class="filterType === 'income' ? 'font-bold text-green-500' : 'text-tg-hint'"
            class="px-1.5 py-0.5"
          >
            Kirim
          </button>
          <span>•</span>
          <button
            @click="filterType = 'expense'"
            :class="filterType === 'expense' ? 'font-bold text-red-500' : 'text-tg-hint'"
            class="px-1.5 py-0.5"
          >
            Chiqim
          </button>
        </div>
      </div>

      <div v-if="loading" class="text-center py-8 text-xs text-tg-hint">
        Yuklanmoqda...
      </div>
      <div v-else-if="!filteredTransactions.length" class="text-center py-8 text-xs text-tg-hint rounded-2xl bg-tg-secondaryBg">
        Ushbu davr uchun amallar topilmadi
      </div>
      <div v-else class="space-y-2">
        <div
          v-for="tx in filteredTransactions"
          :key="tx.id"
          @click="$emit('edit-tx', tx)"
          class="p-3.5 rounded-2xl bg-tg-secondaryBg flex items-center justify-between active:scale-[0.99] transition-all cursor-pointer border border-gray-100 dark:border-gray-800"
        >
          <div class="flex items-center gap-3 truncate">
            <div
              class="w-10 h-10 rounded-xl flex items-center justify-center text-base font-bold flex-shrink-0"
              :class="tx.type === 'income' ? 'bg-green-100 text-green-600 dark:bg-green-900/30 dark:text-green-400' : 'bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400'"
            >
              {{ tx.type === 'income' ? '↓' : '↑' }}
            </div>
            <div class="truncate">
              <p class="text-xs font-bold text-tg-text truncate">{{ tx.category }}</p>
              <p class="text-[10px] text-tg-hint truncate">
                {{ tx.wallet_name }} • {{ tx.created_at_formatted }}
                <span v-if="tx.note">• "{{ tx.note }}"</span>
              </p>
            </div>
          </div>
          <div
            class="text-sm font-extrabold whitespace-nowrap ml-2"
            :class="tx.type === 'income' ? 'text-green-500' : 'text-red-500'"
          >
            {{ tx.type === 'income' ? '+' : '-' }}{{ formatMoney(tx.amount) }}
          </div>
        </div>
      </div>
    </div>

    <!-- Add Wallet Simple Modal -->
    <div v-if="showAddWallet" class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div class="w-full max-w-sm bg-tg-bg rounded-3xl p-5 border border-gray-100 dark:border-gray-800">
        <h3 class="text-base font-bold text-tg-text mb-3">Yangi hamyon qo'shish</h3>
        <input
          v-model="newWalletName"
            maxlength="50"
          type="text"
          placeholder="Masalan: 🏦 Jamg'arma, 💵 Dollar..."
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 mb-3 border border-transparent focus:border-tg-button focus:outline-none"
        />
        <input
          v-model.number="newWalletBalance"
          type="number"
          placeholder="Boshlang'ich balans (so'mda)"
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 mb-4 border border-transparent focus:border-tg-button focus:outline-none"
        />
        <div class="flex gap-2">
          <button @click="showAddWallet = false" class="flex-1 py-2.5 text-xs text-tg-hint rounded-xl font-medium">
            Bekor qilish
          </button>
          <button
            @click="createWallet"
            :disabled="!newWalletName"
            class="flex-1 py-2.5 bg-tg-button text-tg-buttonText text-xs font-bold rounded-xl disabled:opacity-50"
          >
            Qo'shish
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue';
import { api } from '../services/api';
import { telegram } from '../services/telegram';

const props = defineProps({
  wallets: Array,
  categoryBreakdown: Array
});

const emit = defineEmits(['open-tx', 'edit-tx', 'refresh-wallets', 'notify']);

const transactions = ref([]);
const loading = ref(false);
const activePeriod = ref('month');
const selectedWalletId = ref(null);
const filterType = ref('');

const showAddWallet = ref(false);
const newWalletName = ref('');
const newWalletBalance = ref(0);

const periods = [
  { id: 'today', label: 'Bugun' },
  { id: 'week', label: 'Shu hafta' },
  { id: 'month', label: 'Shu oy' },
  { id: 'all', label: 'Barchasi' }
];

onMounted(() => {
  loadTransactions();
});

watch([activePeriod, selectedWalletId], () => {
  loadTransactions();
});

async function loadTransactions() {
  loading.value = true;
  try {
    const params = { period: activePeriod.value };
    if (selectedWalletId.value) params.wallet_id = selectedWalletId.value;
    transactions.value = await api.getTransactions(params);
  } catch (err) {
    emit('notify', err.message || 'Xatolik yuz berdi');
  } finally {
    loading.value = false;
  }
}

const filteredTransactions = computed(() => {
  if (!filterType.value) return transactions.value;
  return transactions.value.filter(t => t.type === filterType.value);
});

function selectPeriod(p) {
  activePeriod.value = p;
  telegram.haptic.selection();
}

async function createWallet() {
  if (!newWalletName.value) return;
  try {
    await api.createWallet(newWalletName.value.trim(), Math.round(Number(newWalletBalance.value) || 0));
    showAddWallet.value = false;
    newWalletName.value = '';
    newWalletBalance.value = 0;
    emit('refresh-wallets');
    telegram.haptic.notification('success');
  } catch (err) {
    emit('notify', err.message || 'Xatolik yuz berdi');
  }
}

function formatMoney(amount) {
  return `${(amount || 0).toLocaleString('ru-RU')} so'm`;
}

defineExpose({
  loadTransactions
});
</script>
