<template>
  <div v-if="isOpen" class="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/60 backdrop-blur-sm p-0 sm:p-4 animate-fade-in">
    <div class="w-full max-w-lg bg-tg-bg rounded-t-3xl sm:rounded-3xl p-6 shadow-2xl border border-gray-100 dark:border-gray-800 max-h-[90vh] overflow-y-auto">
      <div class="flex items-center justify-between pb-4 border-b border-gray-100 dark:border-gray-800">
        <h3 class="text-lg font-bold text-tg-text">
          {{ isEdit ? 'Akkauntni tahrirlash' : 'Yangi parol qo\'shish' }}
        </h3>
        <button @click="close" class="text-tg-hint hover:text-tg-text p-2 rounded-full">
          ✕
        </button>
      </div>

      <!-- Category Select -->
      <div class="my-4">
        <label class="block text-xs font-medium text-tg-hint mb-1">Kategoriya</label>
        <select
          v-model="form.category_id"
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
        >
          <option v-for="c in categories" :key="c.id" :value="c.id">
            📁 {{ c.name }}
          </option>
        </select>
      </div>

      <!-- Title Input -->
      <div class="mb-4">
        <label class="block text-xs font-medium text-tg-hint mb-1">Xizmat yoki sayt nomi</label>
        <input
          v-model="form.title"
          maxlength="150"
          type="text"
          placeholder="Masalan: Google, Telegram, Click..."
          class="w-full bg-tg-secondaryBg text-tg-text text-sm font-semibold rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
          required
        />
      </div>

      <!-- Login Input -->
      <div class="mb-4">
        <label class="block text-xs font-medium text-tg-hint mb-1">Login / Email / Telefon</label>
        <input
          v-model="form.login"
          maxlength="255"
          type="text"
          placeholder="user@example.com yoki +99890..."
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
        />
      </div>

      <!-- Password Input with Generator -->
      <div class="mb-4">
        <div class="flex items-center justify-between mb-1">
          <label class="block text-xs font-medium text-tg-hint">Parol</label>
          <button
            type="button"
            @click="generatePassword"
            class="text-xs text-tg-link hover:underline font-medium flex items-center gap-1"
          >
            🎲 Kuchli parol yaratish
          </button>
        </div>
        <div class="relative">
          <input
            v-model="form.password"
            maxlength="500"
            autocomplete="new-password"
            :type="showPassword ? 'text' : 'password'"
            :placeholder="isEdit ? 'O\'zgartirmaslik uchun bo\'sh qoldiring' : 'Maxfiy parol'"
            class="w-full bg-tg-secondaryBg text-tg-text text-sm font-mono rounded-xl px-3 py-2.5 pr-10 border border-transparent focus:border-tg-button focus:outline-none"
            :required="!isEdit"
          />
          <button
            type="button"
            @click="showPassword = !showPassword"
            class="absolute right-3 top-2.5 text-tg-hint hover:text-tg-text"
          >
            {{ showPassword ? '🙈' : '👁' }}
          </button>
        </div>
      </div>

      <!-- Note Input -->
      <div class="mb-6">
        <label class="block text-xs font-medium text-tg-hint mb-1">Qo'shimcha eslatma (ixtiyoriy)</label>
        <textarea
          v-model="form.note"
          maxlength="1000"
          rows="2"
          placeholder="Masalan: Ikki bosqichli kod zaxirasi..."
          class="w-full bg-tg-secondaryBg text-tg-text text-sm rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none resize-none"
        ></textarea>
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
          :disabled="loading || !form.title.trim() || !form.category_id || (!isEdit && !form.password)"
          class="flex-1 py-3.5 bg-tg-button text-tg-buttonText rounded-2xl font-bold text-sm shadow-lg shadow-blue-500/20 active:scale-95 disabled:opacity-50 transition-all"
        >
          {{ loading ? 'Saqlanmoqda...' : 'Saqlash' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue';
import { api } from '../services/api';
import { telegram } from '../services/telegram';

const props = defineProps({
  isOpen: Boolean,
  isEdit: Boolean,
  initialData: Object,
  categories: Array,
  loading: Boolean
});

const emit = defineEmits(['close', 'submit', 'delete']);

const form = ref({
  category_id: null,
  title: '',
  login: '',
  password: '',
  note: ''
});

const showPassword = ref(false);

// Har safar modal ochilganda forma qaytadan to'ldiriladi (eski ma'lumot qolib ketmasligi uchun)
watch(() => [props.isOpen, props.initialData], ([open, data]) => {
  if (!open) {
    form.value.password = '';
    showPassword.value = false;
    return;
  }
  if (data) {
    form.value = {
      id: data.id,
      category_id: data.category_id ?? props.categories?.[0]?.id ?? null,
      title: data.title || '',
      login: data.login || '',
      password: '',
      note: data.note || ''
    };
    showPassword.value = false;
  } else {
    resetForm();
  }
}, { immediate: true });

function resetForm() {
  form.value = {
    category_id: props.categories?.[0]?.id || null,
    title: '',
    login: '',
    password: '',
    note: ''
  };
  showPassword.value = false;
}

async function generatePassword() {
  try {
    telegram.haptic.impact('light');
    const res = await api.generatePassword(16);
    form.value.password = res.password;
    showPassword.value = true;
  } catch (err) {
    telegram.haptic.notification('error');
  }
}

function close() {
  emit('close');
}

function onSubmit() {
  telegram.haptic.impact('medium');
  const payload = {
    ...form.value,
    title: form.value.title.trim(),
    login: form.value.login?.trim() || null,
    note: form.value.note?.trim() || null
  };
  // Tahrirlashda bo'sh parol — "o'zgartirilmaydi" degani
  if (props.isEdit && !payload.password) delete payload.password;
  emit('submit', payload);
}

function onDelete() {
  telegram.haptic.notification('warning');
  emit('delete', form.value.id);
}
</script>
