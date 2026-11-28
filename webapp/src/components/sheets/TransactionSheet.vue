<template>
  <BottomSheet
    :open="open"
    :title="isEdit ? 'Amalni tahrirlash' : 'Yangi amal'"
    :action-text="saving ? 'Saqlanmoqda...' : 'Saqlash'"
    :action-disabled="!valid"
    :action-loading="saving"
    @close="$emit('close')"
    @closed="$emit('closed')"
    @action="save"
  >
    <Segmented
      v-model="form.type"
      :options="[
        { id: 'income', label: '🟢 Kirim' },
        { id: 'expense', label: '🔴 Chiqim' }
      ]"
      :active-class="form.type === 'expense' ? '!bg-neg' : '!bg-pos'"
      active-text="text-white"
    />

    <!-- Summa -->
    <div class="text-center mt-5">
      <div class="inline-flex items-baseline gap-2 max-w-full">
        <input
          ref="amountInput"
          :value="amountText"
          inputmode="numeric"
          class="bg-transparent outline-none text-center text-[44px] font-extrabold tracking-tight tabular-nums w-full min-w-0 placeholder:text-line"
          :class="form.type === 'expense' ? 'text-ink' : 'text-pos'"
          :style="{ width: `${Math.max(2, amountText.length) * 0.62}em`, maxWidth: '260px' }"
          placeholder="0"
          @input="onAmountInput"
        />
        <span class="text-xl font-bold text-hint">so'm</span>
      </div>
      <p class="text-xs text-hint h-4">{{ usdHint }}</p>
    </div>
    <div class="flex gap-1.5 justify-center flex-wrap mt-3">
      <button v-for="p in presets" :key="p" type="button" class="chip !py-1.5 !text-xs bg-card2 text-hint" @click="addAmount(p)">+{{ presetLabel(p) }}</button>
    </div>

    <!-- Kategoriya -->
    <label class="label mt-5">Kategoriya</label>
    <div class="grid grid-cols-4 gap-2">
      <button
        v-for="c in categories"
        :key="c.id"
        type="button"
        class="rounded-2xl py-2.5 px-1 text-[11px] font-semibold border-2 transition active:scale-95 min-w-0"
        :class="form.category === c.name ? (form.type === 'expense' ? 'border-neg bg-neg/[.08]' : 'border-pos bg-pos/[.08]') : 'border-transparent bg-card2'"
        @click="pickCategory(c.name)"
      >
        <span class="block text-xl mb-0.5">{{ catIcon(c.name, c.type) }}</span>
        <span class="block truncate">{{ c.name }}</span>
      </button>
      <button v-if="!adding" type="button" class="rounded-2xl py-2.5 text-[11px] font-semibold bg-card2 text-acc active:scale-95" @click="adding = true">
        <span class="block text-xl mb-0.5">＋</span>Yangi
      </button>
    </div>
    <div v-if="adding" class="flex gap-2 mt-2">
      <input v-model="newCat" maxlength="50" class="field flex-1" placeholder="Yangi kategoriya nomi" @keyup.enter="addCategory" />
      <button type="button" class="btn-soft !px-4" :disabled="!newCat.trim()" @click="addCategory">Qo'shish</button>
    </div>

    <!-- Hamyon -->
    <label class="label mt-4">Hamyon</label>
    <div class="flex gap-2 overflow-x-auto -mx-5 px-5 pb-1">
      <button
        v-for="w in walletList"
        :key="w.id"
        type="button"
        class="rounded-2xl px-3.5 py-2.5 text-left border-2 transition active:scale-95 flex-shrink-0"
        :class="form.wallet_id === w.id ? 'border-acc bg-acc/[.08]' : 'border-transparent bg-card2'"
        @click="form.wallet_id = w.id"
      >
        <div class="text-[13px] font-semibold">{{ w.name }}</div>
        <div class="text-[11px] text-hint tabular-nums">{{ money(w.balance) }}</div>
      </button>
    </div>

    <label class="label mt-4">Izoh</label>
    <input v-model="form.note" maxlength="255" class="field" placeholder="Masalan: Korzinka, taksi..." />

    <button v-if="isEdit" type="button" class="btn-danger w-full mt-5" :disabled="saving" @click="remove">🗑 Amalni o'chirish</button>
  </BottomSheet>
</template>

<script setup>
import { ref, computed, watch, onMounted, nextTick } from 'vue';
import BottomSheet from '../ui/BottomSheet.vue';
import Segmented from '../ui/Segmented.vue';
import { api } from '../../services/api';
import { telegram } from '../../services/telegram';
import { state, wallets, closeSheet, toast, toastError, financeChanged, loadFinanceCategories } from '../../store';
import { money, catIcon } from '../../utils/format';

const props = defineProps({ open: Boolean, tx: Object, type: { type: String, default: 'expense' } });
defineEmits(['close', 'closed']);

const isEdit = computed(() => Boolean(props.tx?.id));
const walletList = computed(() => wallets());
const defaultWallet = () => (walletList.value.find((w) => w.is_default) || walletList.value[0])?.id || null;

const form = ref({
  type: props.tx?.type || props.type,
  amount: props.tx?.amount || null,
  wallet_id: props.tx?.wallet_id ?? defaultWallet(),
  category: props.tx?.category || '',
  note: props.tx?.note || ''
});
const saving = ref(false);
const adding = ref(false);
const newCat = ref('');
const amountInput = ref(null);

const categories = computed(() => state.financeCategories.filter((c) => c.type === form.value.type));
const amountText = computed(() => (form.value.amount ? money(form.value.amount) : ''));
const valid = computed(() => form.value.amount > 0 && form.value.amount <= 1e15 && form.value.category);

const usd = computed(() => state.dashboard?.top_currency_rates?.find((r) => r.ccy === 'USD')?.rate);
const usdHint = computed(() => {
  if (!usd.value || !form.value.amount) return '';
  const v = form.value.amount / usd.value;
  return `≈ ${v.toLocaleString('ru-RU', { maximumFractionDigits: 2 })} $ · CBU kursi bo'yicha`;
});

const presets = [10000, 50000, 100000, 500000, 1000000];
const presetLabel = (v) => (v >= 1e6 ? `${v / 1e6} mln` : `${v / 1000}k`);

function onAmountInput(e) {
  const digits = e.target.value.replace(/\D/g, '').slice(0, 15);
  form.value.amount = digits ? Number(digits) : null;
  // Kursor oxirida qolsin, raqamlar bo'sh joy bilan ajratiladi
  e.target.value = amountText.value;
}

function addAmount(v) {
  telegram.haptic.impact('light');
  form.value.amount = (form.value.amount || 0) + v;
}

function pickCategory(name) {
  telegram.haptic.selection();
  form.value.category = name;
}

function ensureCategory() {
  if (!categories.value.some((c) => c.name === form.value.category) && !isEdit.value) {
    form.value.category = categories.value[0]?.name || '';
  }
}

watch(() => form.value.type, () => {
  if (!isEdit.value || form.value.type !== props.tx?.type) form.value.category = categories.value[0]?.name || '';
});
watch(categories, ensureCategory);

async function addCategory() {
  const name = newCat.value.trim();
  if (!name) return;
  try {
    await api.createFinanceCategory(form.value.type, name);
    await loadFinanceCategories();
    form.value.category = name;
    newCat.value = '';
    adding.value = false;
    telegram.haptic.notification('success');
  } catch (e) {
    toastError(e);
  }
}

async function save() {
  if (!valid.value || saving.value) return;
  saving.value = true;
  telegram.haptic.impact('medium');
  const payload = { ...form.value, note: form.value.note?.trim() || null };
  try {
    if (isEdit.value) await api.updateTransaction(props.tx.id, payload);
    else await api.createTransaction(payload);
    telegram.haptic.notification('success');
    toast(isEdit.value ? 'Amal yangilandi ✓' : form.value.type === 'income' ? "Kirim qo'shildi ✓" : "Chiqim qo'shildi ✓");
    closeSheet();
    financeChanged();
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}

async function remove() {
  const ok = await telegram.confirm("Ushbu amal o'chirilsinmi? Hamyon balansi qayta hisoblanadi.");
  if (!ok) return;
  saving.value = true;
  try {
    await api.deleteTransaction(props.tx.id);
    telegram.haptic.notification('warning');
    toast("Amal o'chirildi");
    closeSheet();
    financeChanged();
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}

onMounted(() => {
  ensureCategory();
  if (!isEdit.value) nextTick(() => setTimeout(() => amountInput.value?.focus(), 350));
});
</script>
