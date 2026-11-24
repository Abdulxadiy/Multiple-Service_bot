<template>
  <div v-if="isOpen" class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-md p-4 animate-fade-in">
    <div class="w-full max-w-sm bg-tg-bg rounded-3xl p-6 shadow-2xl border border-gray-100 dark:border-gray-800 text-center">
      <div class="w-16 h-16 bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 rounded-full flex items-center justify-center mx-auto mb-4 text-2xl">
        🔐
      </div>

      <template v-if="!isRecoveryMode">
        <h3 class="text-xl font-bold text-tg-text mb-1">Seyfni ochish</h3>
        <p class="text-xs text-tg-hint mb-6">Parollarni ko'rish uchun 4-6 xonali shaxsiy PIN-kodingizni kiriting</p>

        <!-- Dots display -->
        <div class="flex justify-center gap-3 mb-6">
          <div
            v-for="i in 6"
            :key="i"
            class="w-4 h-4 rounded-full border-2 transition-all duration-200"
            :class="pin.length >= i ? 'bg-tg-button border-tg-button scale-110' : 'border-gray-300 dark:border-gray-700'"
          ></div>
        </div>

        <!-- Error alert -->
        <div v-if="error" class="mb-4 p-2.5 bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 rounded-xl text-xs font-medium animate-shake">
          {{ error }}
        </div>

        <!-- Numpad -->
        <div class="grid grid-cols-3 gap-3 mb-3">
          <button
            v-for="num in [1, 2, 3, 4, 5, 6, 7, 8, 9]"
            :key="num"
            type="button"
            @click="pressNum(num)"
            class="h-14 rounded-2xl bg-tg-secondaryBg text-tg-text font-bold text-xl active:bg-gray-200 dark:active:bg-gray-700 active:scale-95 transition-all"
          >
            {{ num }}
          </button>
          <button
            type="button"
            @click="clearPin"
            class="h-14 rounded-2xl bg-tg-secondaryBg text-tg-hint font-medium text-xs active:scale-95 transition-all"
          >
            Tozalash
          </button>
          <button
            type="button"
            @click="pressNum(0)"
            class="h-14 rounded-2xl bg-tg-secondaryBg text-tg-text font-bold text-xl active:scale-95 transition-all"
          >
            0
          </button>
          <button
            type="button"
            @click="backspace"
            class="h-14 rounded-2xl bg-tg-secondaryBg text-tg-text font-bold text-lg active:scale-95 transition-all"
          >
            ⌫
          </button>
        </div>

        <div class="flex items-center justify-between pt-2">
          <button
            type="button"
            @click="isRecoveryMode = true"
            class="text-xs text-tg-link hover:underline font-medium"
          >
            ❓ PIN-kodni unutdingizmi?
          </button>
          <button
            type="button"
            @click="close"
            class="text-xs text-tg-hint hover:text-tg-text font-medium"
          >
            Bekor qilish
          </button>
        </div>
      </template>

      <!-- Recovery Mode -->
      <template v-else>
        <h3 class="text-xl font-bold text-tg-text mb-1">PIN-kodni tiklash</h3>
        <p class="text-xs text-tg-hint mb-4">
          Botda berilgan 8 xonali tiklash kodini va yangi PIN-kodni kiriting
        </p>

        <div v-if="error" class="mb-4 p-2.5 bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 rounded-xl text-xs font-medium">
          {{ error }}
        </div>

        <div class="space-y-3 mb-6 text-left">
          <div>
            <label class="block text-xs font-medium text-tg-hint mb-1">Tiklash kodi (masalan: ABCD-1234)</label>
            <input
              v-model="recoveryCode"
              type="text"
              placeholder="XXXX-XXXX"
              class="w-full bg-tg-secondaryBg text-tg-text text-sm font-mono uppercase rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-tg-hint mb-1">Yangi 4-6 xonali PIN-kod</label>
            <input
              v-model="newPin"
              type="password"
              maxlength="6"
              placeholder="Yangi PIN"
              class="w-full bg-tg-secondaryBg text-tg-text text-sm font-mono rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
            />
          </div>
        </div>

        <div class="space-y-2">
          <button
            type="button"
            @click="tryRecover"
            :disabled="loading || !recoveryCode || newPin.length < 4"
            class="w-full py-3 bg-tg-button text-tg-buttonText rounded-xl font-bold text-sm disabled:opacity-50 active:scale-95 transition-all"
          >
            {{ loading ? 'Tekshirilmoqda...' : 'Tiklash va ochish' }}
          </button>
          <button
            type="button"
            @click="isRecoveryMode = false"
            class="w-full py-2 text-xs text-tg-hint font-medium"
          >
            🔙 Orqaga (PIN kiritish)
          </button>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue';
import { api, setVaultToken } from '../services/api';
import { telegram } from '../services/telegram';

const props = defineProps({
  isOpen: Boolean
});

const emit = defineEmits(['close', 'authenticated']);

const pin = ref('');
const error = ref('');
const loading = ref(false);
const isRecoveryMode = ref(false);
const recoveryCode = ref('');
const newPin = ref('');

watch(() => props.isOpen, (open) => {
  if (open) {
    pin.value = '';
    error.value = '';
    isRecoveryMode.value = false;
    recoveryCode.value = '';
    newPin.value = '';
  }
});

function pressNum(n) {
  if (pin.value.length < 6) {
    pin.value += n;
    telegram.haptic.impact('light');
    if (pin.value.length >= 4) {
      tryVerify();
    }
  }
}

function backspace() {
  pin.value = pin.value.slice(0, -1);
  telegram.haptic.selection();
}

function clearPin() {
  pin.value = '';
  error.value = '';
  telegram.haptic.selection();
}

async function tryVerify() {
  if (pin.value.length < 4) return;
  loading.value = true;
  error.value = '';

  try {
    const res = await api.verifyVaultPin(pin.value);
    if (res.vault_token) {
      setVaultToken(res.vault_token);
      telegram.haptic.notification('success');
      emit('authenticated', res.vault_token);
      emit('close');
    }
  } catch (err) {
    telegram.haptic.notification('error');
    error.value = err.message || 'PIN-kod noto\'g\'ri!';
    pin.value = '';
  } finally {
    loading.value = false;
  }
}

async function tryRecover() {
  loading.value = true;
  error.value = '';
  try {
    const res = await api.recoverVaultPin(recoveryCode.value, newPin.value);
    if (res.vault_token) {
      setVaultToken(res.vault_token);
      telegram.haptic.notification('success');
      emit('authenticated', res.vault_token);
      emit('close');
    }
  } catch (err) {
    telegram.haptic.notification('error');
    error.value = err.message || 'Tiklash kodi noto\'g\'ri!';
  } finally {
    loading.value = false;
  }
}

function close() {
  emit('close');
}
</script>
