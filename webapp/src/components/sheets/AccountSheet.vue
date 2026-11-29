<template>
  <BottomSheet
    :open="open"
    :title="isEdit ? 'Parolni tahrirlash' : 'Yangi parol'"
    :action-text="saving ? 'Saqlanmoqda...' : 'Saqlash'"
    :action-disabled="!valid"
    :action-loading="saving"
    @close="$emit('close')"
    @closed="$emit('closed')"
    @action="save"
  >
    <label class="label">Kategoriya</label>
    <div class="flex gap-2 overflow-x-auto -mx-5 px-5 pb-1">
      <button
        v-for="c in state.vaultCategories"
        :key="c.id"
        type="button"
        class="chip"
        :class="form.category_id === c.id ? 'bg-acc text-white' : 'bg-card2 text-ink'"
        @click="form.category_id = c.id"
      >
        {{ c.name }}
      </button>
      <button v-if="!addingCat" type="button" class="chip bg-card2 text-acc" @click="addingCat = true">＋ Kategoriya</button>
    </div>
    <div v-if="addingCat" class="flex gap-2 mt-2">
      <input v-model="newCat" maxlength="60" class="field flex-1" placeholder="Yangi kategoriya nomi" @keyup.enter="addCategory" />
      <button type="button" class="btn-soft !px-4" :disabled="!newCat.trim()" @click="addCategory">Qo'shish</button>
    </div>
    <p v-if="!state.vaultCategories.length" class="text-xs text-warn mt-1.5 ml-1">Avval kategoriya qo'shing (masalan: Ijtimoiy, Bank).</p>

    <label class="label mt-4">Xizmat yoki sayt nomi</label>
    <input v-model="form.title" maxlength="150" class="field" placeholder="Masalan: Google, Telegram, Click" />

    <label class="label mt-4">Login / Email / Telefon</label>
    <input v-model="form.login" maxlength="255" autocomplete="off" class="field" placeholder="user@example.com" />

    <div class="flex items-center justify-between mt-4">
      <label class="label !mb-1.5">Parol</label>
      <button type="button" class="text-xs font-semibold text-acc mb-1.5 mr-1 active:scale-95" @click="generate">🎲 Kuchli parol yaratish</button>
    </div>
    <div class="relative">
      <input
        v-model="form.password"
        maxlength="500"
        autocomplete="new-password"
        :type="show ? 'text' : 'password'"
        class="field font-mono !pr-12"
        :placeholder="isEdit ? 'O\'zgartirmaslik uchun bo\'sh qoldiring' : 'Maxfiy parol'"
      />
      <button type="button" class="absolute right-3 top-1/2 -translate-y-1/2 w-8 h-8 text-hint" @click="show = !show">{{ show ? '🙈' : '👁' }}</button>
    </div>
    <div v-if="form.password" class="flex items-center gap-2 mt-2 ml-1">
      <div class="flex-1 grid grid-cols-4 gap-1">
        <div v-for="i in 4" :key="i" class="h-1.5 rounded-full transition-colors duration-300" :class="i <= strength.score ? strength.color : 'bg-line'"></div>
      </div>
      <span class="text-[11px] font-semibold" :class="strength.text">{{ strength.label }}</span>
    </div>

    <label class="label mt-4">Eslatma (ixtiyoriy)</label>
    <textarea v-model="form.note" maxlength="1000" rows="2" class="field resize-none" placeholder="Masalan: zaxira kodlar..."></textarea>

    <button v-if="isEdit" type="button" class="btn-danger w-full mt-6" :disabled="saving" @click="remove">🗑 Parolni o'chirish</button>
  </BottomSheet>
</template>

<script setup>
import { ref, computed, onBeforeUnmount } from 'vue';
import BottomSheet from '../ui/BottomSheet.vue';
import { api } from '../../services/api';
import { telegram } from '../../services/telegram';
import { state, closeSheet, toast, handleVaultError, vaultChanged, loadVaultCategories } from '../../store';

const props = defineProps({ open: Boolean, account: Object });
defineEmits(['close', 'closed']);

const isEdit = computed(() => Boolean(props.account?.id));
const form = ref({
  category_id: props.account?.category_id ?? state.vaultCategories[0]?.id ?? null,
  title: props.account?.title || '',
  login: props.account?.login || '',
  password: '',
  note: props.account?.note || ''
});
const show = ref(false);
const saving = ref(false);
const addingCat = ref(false);
const newCat = ref('');

async function addCategory() {
  const name = newCat.value.trim();
  if (!name) return;
  try {
    const cat = await api.createVaultCategory(name);
    await loadVaultCategories();
    form.value.category_id = cat.id;
    newCat.value = '';
    addingCat.value = false;
    telegram.haptic.notification('success');
  } catch (e) {
    handleVaultError(e);
  }
}

const valid = computed(() => form.value.title.trim() && form.value.category_id && (isEdit.value || form.value.password));

const strength = computed(() => {
  const p = form.value.password || '';
  let score = 0;
  if (p.length >= 8) score++;
  if (p.length >= 12) score++;
  if (/[A-Z]/.test(p) && /[a-z]/.test(p)) score++;
  if (/\d/.test(p) && /[^A-Za-z0-9]/.test(p)) score++;
  score = Math.max(1, score);
  return [
    null,
    { score: 1, label: 'Zaif', color: 'bg-neg', text: 'text-neg' },
    { score: 2, label: "O'rtacha", color: 'bg-warn', text: 'text-warn' },
    { score: 3, label: 'Yaxshi', color: 'bg-acc', text: 'text-acc' },
    { score: 4, label: 'Kuchli', color: 'bg-pos', text: 'text-pos' }
  ][score];
});

async function generate() {
  try {
    telegram.haptic.impact('light');
    const res = await api.generatePassword(16);
    form.value.password = res.password;
    show.value = true;
  } catch (e) {
    handleVaultError(e);
  }
}

async function save() {
  if (!valid.value || saving.value) return;
  saving.value = true;
  const payload = {
    ...form.value,
    title: form.value.title.trim(),
    login: form.value.login?.trim() || null,
    note: form.value.note?.trim() || null
  };
  if (isEdit.value && !payload.password) delete payload.password;
  try {
    if (isEdit.value) await api.updateVaultAccount(props.account.id, payload);
    else await api.createVaultAccount(payload);
    telegram.haptic.notification('success');
    toast(isEdit.value ? 'Parol yangilandi ✓' : 'Parol saqlandi 🔐');
    closeSheet();
    vaultChanged();
  } catch (e) {
    handleVaultError(e);
  } finally {
    saving.value = false;
  }
}

async function remove() {
  const ok = await telegram.confirm(`"${props.account.title}" paroli butunlay o'chirilsinmi?`);
  if (!ok) return;
  saving.value = true;
  try {
    await api.deleteVaultAccount(props.account.id);
    telegram.haptic.notification('warning');
    toast("Parol o'chirildi");
    closeSheet();
    vaultChanged();
  } catch (e) {
    handleVaultError(e);
  } finally {
    saving.value = false;
  }
}

// Oyna yopilganda maxfiy qiymat xotirada qolmasin
onBeforeUnmount(() => {
  form.value.password = '';
});
</script>
