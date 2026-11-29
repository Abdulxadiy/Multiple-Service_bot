<template>
  <BottomSheet
    :open="open"
    :title="isEdit ? 'Eslatmani tahrirlash' : 'Yangi eslatma'"
    :action-text="saving ? 'Saqlanmoqda...' : 'Saqlash'"
    :action-disabled="!valid"
    :action-loading="saving"
    @close="$emit('close')"
    @closed="$emit('closed')"
    @action="save"
  >
    <label class="label">Nima haqida eslatay?</label>
    <textarea ref="textInput" v-model="form.text" maxlength="2000" rows="3" class="field resize-none" placeholder="Masalan: Dori ichish, onamga qo'ng'iroq qilish..."></textarea>

    <label class="label mt-4">Qachon?</label>
    <div class="flex gap-2 flex-wrap">
      <button
        v-for="p in presets"
        :key="p.label"
        type="button"
        class="chip !py-1.5"
        :class="activePreset === p.label ? 'bg-acc text-white' : 'bg-card2 text-ink'"
        @click="applyPreset(p)"
      >
        {{ p.label }}
      </button>
    </div>
    <input v-model="form.remind_at" type="datetime-local" class="field mt-2.5" @input="activePreset = ''" />
    <p class="text-xs text-hint mt-1.5 ml-1">{{ whenHint }}</p>

    <label class="label mt-4">Takrorlash</label>
    <div class="grid grid-cols-4 gap-2">
      <button
        v-for="r in repeats"
        :key="r.id"
        type="button"
        class="rounded-2xl py-2.5 text-[11px] font-semibold border-2 transition active:scale-95"
        :class="form.repeat_type === r.id ? 'border-acc bg-acc/[.08] text-acc' : 'border-transparent bg-card2'"
        @click="form.repeat_type = r.id"
      >
        <span class="block text-lg mb-0.5">{{ r.icon }}</span>{{ r.label }}
      </button>
    </div>

    <button v-if="isEdit" type="button" class="btn-danger w-full mt-6" :disabled="saving" @click="remove">🗑 Eslatmani o'chirish</button>
  </BottomSheet>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import BottomSheet from '../ui/BottomSheet.vue';
import { api } from '../../services/api';
import { telegram } from '../../services/telegram';
import { closeSheet, toast, toastError, remindersChanged } from '../../store';
import { toLocalInput, withOffset, dayLabel, hhmm, relative } from '../../utils/format';

const props = defineProps({ open: Boolean, reminder: Object });
defineEmits(['close', 'closed']);

const isEdit = computed(() => Boolean(props.reminder?.id));
const textInput = ref(null);
const saving = ref(false);
const activePreset = ref('');

const defaultTime = () => {
  const d = new Date();
  d.setMinutes(d.getMinutes() + 30);
  return toLocalInput(d);
};

const form = ref({
  text: props.reminder?.text || '',
  remind_at: props.reminder?.remind_at ? toLocalInput(props.reminder.remind_at) : defaultTime(),
  repeat_type: props.reminder?.repeat_type || 'none'
});

// Rasm yoki ovozli eslatmada matn bo'lmasligi mumkin
const valid = computed(() => (form.value.text.trim() || (isEdit.value && props.reminder.media_type !== 'text')) && form.value.remind_at);

const whenHint = computed(() => {
  const d = new Date(form.value.remind_at);
  if (Number.isNaN(d.getTime())) return '';
  if (d < new Date()) return "⚠️ Bu vaqt o'tib ketgan";
  return `${dayLabel(d)}, ${hhmm(d)} · ${relative(d)}`;
});

const presets = [
  { label: '15 daqiqa', minutes: 15 },
  { label: '30 daqiqa', minutes: 30 },
  { label: '1 soat', minutes: 60 },
  { label: '3 soat', minutes: 180 },
  { label: 'Bugun 20:00', today: 20 },
  { label: 'Ertaga 09:00', tomorrow: 9 }
];

const repeats = [
  { id: 'none', label: 'Bir marta', icon: '1️⃣' },
  { id: 'daily', label: 'Har kuni', icon: '🔄' },
  { id: 'weekly', label: 'Har hafta', icon: '📆' },
  { id: 'monthly', label: 'Har oy', icon: '🗓' }
];

function applyPreset(p) {
  telegram.haptic.selection();
  activePreset.value = p.label;
  const d = new Date();
  if (p.minutes) d.setMinutes(d.getMinutes() + p.minutes);
  else if (p.today) {
    d.setHours(p.today, 0, 0, 0);
    if (d < new Date()) d.setDate(d.getDate() + 1);
  } else if (p.tomorrow) {
    d.setDate(d.getDate() + 1);
    d.setHours(p.tomorrow, 0, 0, 0);
  }
  form.value.remind_at = toLocalInput(d);
}

async function save() {
  if (!valid.value || saving.value) return;
  saving.value = true;
  telegram.haptic.impact('medium');
  const payload = {
    remind_at: withOffset(form.value.remind_at),
    repeat_type: form.value.repeat_type
  };
  if (form.value.text.trim()) payload.text = form.value.text.trim();
  try {
    if (isEdit.value) await api.updateReminder(props.reminder.id, payload);
    else await api.createReminder(payload);
    telegram.haptic.notification('success');
    toast(isEdit.value ? 'Eslatma yangilandi ✓' : 'Eslatma saqlandi ⏰');
    closeSheet();
    remindersChanged();
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}

async function remove() {
  const ok = await telegram.confirm("Ushbu eslatma o'chirilsinmi?");
  if (!ok) return;
  saving.value = true;
  try {
    await api.deleteReminder(props.reminder.id);
    telegram.haptic.notification('warning');
    toast("Eslatma o'chirildi");
    closeSheet();
    remindersChanged();
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}

onMounted(() => {
  if (!isEdit.value) setTimeout(() => textInput.value?.focus(), 350);
});
</script>
