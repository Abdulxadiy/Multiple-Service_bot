<template>
  <div v-if="isOpen" class="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/60 backdrop-blur-sm p-0 sm:p-4 animate-fade-in">
    <div class="w-full max-w-lg bg-tg-bg rounded-t-3xl sm:rounded-3xl p-6 shadow-2xl border border-gray-100 dark:border-gray-800 max-h-[90vh] overflow-y-auto">
      <div class="flex items-center justify-between pb-4 border-b border-gray-100 dark:border-gray-800">
        <h3 class="text-lg font-bold text-tg-text">Yangi eslatma yaratish</h3>
        <button @click="close" class="text-tg-hint hover:text-tg-text p-2 rounded-full">
          ✕
        </button>
      </div>

      <!-- Text Input -->
      <div class="my-4">
        <label class="block text-xs font-medium text-tg-hint mb-1">Eslatma matni</label>
        <textarea
          v-model="form.text"
          maxlength="2000"
          rows="3"
          placeholder="Nima haqida eslatish kerak? Masalan: Shifokor qabuli, Kitob o'qish..."
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none resize-none"
          required
        ></textarea>
      </div>

      <!-- Quick Time Presets -->
      <div class="mb-4">
        <label class="block text-xs font-medium text-tg-hint mb-1.5">Tezkor vaqtlar</label>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="p in presets"
            :key="p.label"
            type="button"
            @click="applyPreset(p)"
            class="px-3 py-1.5 text-xs font-medium bg-tg-secondaryBg text-tg-text hover:bg-gray-200 dark:hover:bg-gray-700 rounded-xl active:scale-95 transition-all"
          >
            {{ p.label }}
          </button>
        </div>
      </div>

      <!-- Custom Datetime-Local Picker -->
      <div class="mb-4">
        <label class="block text-xs font-medium text-tg-hint mb-1">Aniq sana va vaqt (Toshkent vaqti)</label>
        <input
          v-model="form.remind_at"
          type="datetime-local"
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
          required
        />
      </div>

      <!-- Repeat Mode -->
      <div class="mb-6">
        <label class="block text-xs font-medium text-tg-hint mb-1">Takrorlanish tartibi</label>
        <select
          v-model="form.repeat_type"
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
        >
          <option value="none">🚫 Bir martalik</option>
          <option value="daily">🔄 Har kuni (bir vaqtda)</option>
          <option value="weekly">📆 Har hafta</option>
          <option value="monthly">🗓 Har oy</option>
        </select>
      </div>

      <!-- Submit Button -->
      <button
        type="button"
        @click="onSubmit"
        :disabled="loading || !form.text.trim() || !form.remind_at"
        class="w-full py-3.5 bg-tg-button text-tg-buttonText rounded-2xl font-bold text-sm shadow-lg shadow-blue-500/20 active:scale-95 disabled:opacity-50 transition-all"
      >
        {{ loading ? 'Yaratilmoqda...' : 'Eslatma saqlash' }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue';
import { telegram } from '../services/telegram';

const props = defineProps({
  isOpen: Boolean,
  loading: Boolean
});

const emit = defineEmits(['close', 'submit']);

const form = ref({
  text: '',
  remind_at: '',
  repeat_type: 'none'
});

const presets = [
  { label: '⏱ 15 daqiqa', minutes: 15 },
  { label: '⏳ 30 daqiqa', minutes: 30 },
  { label: '🕒 1 soat', minutes: 60 },
  { label: '🕓 3 soat', minutes: 180 },
  { label: '🌅 Ertaga 09:00', type: 'tomorrow_morning' }
];

watch(() => props.isOpen, (open) => {
  if (open) {
    initDefaultTime();
  }
});

function initDefaultTime() {
  const now = new Date();
  now.setMinutes(now.getMinutes() + 30);
  form.value = {
    text: '',
    remind_at: formatDatetimeLocal(now),
    repeat_type: 'none'
  };
}

function formatDatetimeLocal(date) {
  const pad = (n) => String(n).padStart(2, '0');
  const yyyy = date.getFullYear();
  const mm = pad(date.getMonth() + 1);
  const dd = pad(date.getDate());
  const hh = pad(date.getHours());
  const min = pad(date.getMinutes());
  return `${yyyy}-${mm}-${dd}T${hh}:${min}`;
}

function withOffset(local) {
  const d = new Date(local);
  if (!local || Number.isNaN(d.getTime())) return local;
  const off = -d.getTimezoneOffset();
  const sign = off >= 0 ? '+' : '-';
  const abs = Math.abs(off);
  const pad = (n) => String(n).padStart(2, '0');
  const base = local.length === 16 ? `${local}:00` : local.slice(0, 19);
  return `${base}${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`;
}

function applyPreset(p) {
  telegram.haptic.impact('light');
  const d = new Date();
  if (p.minutes) {
    d.setMinutes(d.getMinutes() + p.minutes);
  } else if (p.type === 'tomorrow_morning') {
    d.setDate(d.getDate() + 1);
    d.setHours(9, 0, 0, 0);
  }
  form.value.remind_at = formatDatetimeLocal(d);
}

function close() {
  emit('close');
}

function onSubmit() {
  telegram.haptic.impact('medium');
  // datetime-local qiymatiga qurilmaning vaqt mintaqasini qo'shamiz,
  // aks holda server uni Toshkent vaqti deb hisoblaydi
  emit('submit', {
    text: form.value.text.trim(),
    remind_at: withOffset(form.value.remind_at),
    repeat_type: form.value.repeat_type
  });
}
</script>
