<template>
  <BottomSheet
    :open="open"
    :title="isEdit ? 'Hamyonni tahrirlash' : 'Yangi hamyon'"
    :action-text="saving ? 'Saqlanmoqda...' : isEdit ? 'Saqlash' : 'Hamyon qo\'shish'"
    :action-disabled="!name.trim()"
    :action-loading="saving"
    @close="$emit('close')"
    @closed="$emit('closed')"
    @action="save"
  >
    <label class="label">Nomi</label>
    <input v-model="name" maxlength="50" class="field" placeholder="Masalan: 💳 Plastik, 💵 Naqd, 🐷 Jamg'arma" />

    <label class="label mt-4">{{ isEdit ? 'Joriy balans' : "Boshlang'ich balans" }}</label>
    <div class="relative">
      <input :value="balanceText" inputmode="numeric" class="field !text-lg !font-bold tabular-nums !pr-14" placeholder="0" @input="onBalance" />
      <span class="absolute right-4 top-1/2 -translate-y-1/2 text-hint font-semibold">so'm</span>
    </div>
    <button type="button" class="text-xs text-acc font-semibold mt-2 ml-1" @click="negative = !negative">
      {{ negative ? '➕ Musbat qilish' : '➖ Manfiy balans (qarz)' }}
    </button>
    <p v-if="isEdit" class="text-xs text-hint mt-2 ml-1">💡 Balansni qo'lda tuzatish uchun. Amallar tarixi o'zgarmaydi.</p>

    <button v-if="isEdit" type="button" class="btn-danger w-full mt-6" :disabled="saving" @click="remove">🗑 Hamyonni o'chirish</button>
  </BottomSheet>
</template>

<script setup>
import { ref, computed } from 'vue';
import BottomSheet from '../ui/BottomSheet.vue';
import { api } from '../../services/api';
import { telegram } from '../../services/telegram';
import { closeSheet, toast, toastError, financeChanged } from '../../store';
import { money } from '../../utils/format';

const props = defineProps({ open: Boolean, wallet: Object });
defineEmits(['close', 'closed']);

const isEdit = computed(() => Boolean(props.wallet?.id));
const name = ref(props.wallet?.name || '');
const balance = ref(Math.abs(props.wallet?.balance || 0));
const negative = ref((props.wallet?.balance || 0) < 0);
const saving = ref(false);

const balanceText = computed(() => (balance.value ? money(balance.value) : ''));

function onBalance(e) {
  const digits = e.target.value.replace(/\D/g, '').slice(0, 15);
  balance.value = digits ? Number(digits) : 0;
  e.target.value = balanceText.value;
}

async function save() {
  if (!name.value.trim() || saving.value) return;
  saving.value = true;
  const value = negative.value ? -balance.value : balance.value;
  try {
    if (isEdit.value) await api.updateWallet(props.wallet.id, { name: name.value.trim(), balance: value });
    else await api.createWallet(name.value.trim(), value);
    telegram.haptic.notification('success');
    toast(isEdit.value ? 'Hamyon yangilandi ✓' : "Hamyon qo'shildi ✓");
    closeSheet();
    financeChanged();
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}

async function remove() {
  const ok = await telegram.confirm(`"${props.wallet.name}" hamyoni o'chirilsinmi? Amallar tarixi saqlanib qoladi.`);
  if (!ok) return;
  saving.value = true;
  try {
    await api.deleteWallet(props.wallet.id);
    telegram.haptic.notification('warning');
    toast("Hamyon o'chirildi");
    closeSheet();
    financeChanged();
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}
</script>
