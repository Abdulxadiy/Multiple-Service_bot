<template>
  <div v-if="isOpen" class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-md p-4 animate-fade-in">
    <div class="w-full max-w-sm bg-tg-bg rounded-3xl p-6 shadow-2xl border border-gray-100 dark:border-gray-800 text-center">
      <div class="w-16 h-16 bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 rounded-full flex items-center justify-center mx-auto mb-4 text-2xl">
        {{ mode === 'code' ? '🔑' : '🔐' }}
      </div>

      <!-- Error alert -->
      <div v-if="error" class="mb-4 p-2.5 bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 rounded-xl text-xs font-medium animate-shake">
        {{ error }}
      </div>

      <!-- 1. PIN kiritish (seyfni ochish) -->
      <template v-if="mode === 'verify'">
        <h3 class="text-xl font-bold text-tg-text mb-1">Seyfni ochish</h3>
        <p class="text-xs text-tg-hint mb-5">PIN-kodingizni kiriting va «Ochish» tugmasini bosing</p>

        <template v-if="!textMode">
          <!-- Dots display -->
          <div class="flex justify-center gap-2 mb-5 min-h-[16px] flex-wrap">
            <div
              v-for="i in Math.max(4, pin.length)"
              :key="i"
              class="w-3.5 h-3.5 rounded-full border-2 transition-all duration-200"
              :class="pin.length >= i ? 'bg-tg-button border-tg-button scale-110' : 'border-gray-300 dark:border-gray-700'"
            ></div>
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
              @click="backspace"
              class="h-14 rounded-2xl bg-tg-secondaryBg text-tg-text font-bold text-lg active:scale-95 transition-all"
            >
              ⌫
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
              @click="tryVerify"
              :disabled="loading || pin.length < 4"
              class="h-14 rounded-2xl bg-tg-button text-tg-buttonText font-bold text-sm disabled:opacity-40 active:scale-95 transition-all"
            >
              {{ loading ? '...' : 'Ochish' }}
            </button>
          </div>
        </template>

        <!-- Harf/belgili PIN uchun matn maydoni -->
        <form v-else class="mb-3 space-y-3" @submit.prevent="tryVerify">
          <input
            v-model="pin"
            type="password"
            maxlength="20"
            autocomplete="current-password"
            placeholder="PIN-kod"
            class="w-full bg-tg-secondaryBg text-tg-text text-sm font-mono rounded-xl px-3 py-3 border border-transparent focus:border-tg-button focus:outline-none"
          />
          <button
            type="submit"
            :disabled="loading || pin.length < 4"
            class="w-full py-3 bg-tg-button text-tg-buttonText rounded-xl font-bold text-sm disabled:opacity-50 active:scale-95 transition-all"
          >
            {{ loading ? 'Tekshirilmoqda...' : 'Ochish' }}
          </button>
        </form>

        <button type="button" @click="toggleTextMode" class="text-[11px] text-tg-hint underline mb-3">
          {{ textMode ? '🔢 Raqamli klaviatura' : '🔤 PIN-kodimda harflar bor' }}
        </button>

        <div class="flex items-center justify-between pt-1">
          <button type="button" @click="setMode('recover')" class="text-xs text-tg-link hover:underline font-medium">
            ❓ PIN-kodni unutdingizmi?
          </button>
          <button type="button" @click="close" class="text-xs text-tg-hint hover:text-tg-text font-medium">
            Bekor qilish
          </button>
        </div>
      </template>

      <!-- 2. Birinchi marta PIN o'rnatish -->
      <template v-else-if="mode === 'setup'">
        <h3 class="text-xl font-bold text-tg-text mb-1">PIN-kod o'rnatish</h3>
        <p class="text-xs text-tg-hint mb-4">Seyfdan foydalanish uchun 4–20 belgidan iborat PIN-kod o'rnating</p>
        <form class="space-y-3 mb-4 text-left" @submit.prevent="trySetup">
          <input
            v-model="newPin"
            type="password"
            maxlength="20"
            autocomplete="new-password"
            placeholder="Yangi PIN-kod"
            class="w-full bg-tg-secondaryBg text-tg-text text-sm font-mono rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
          />
          <input
            v-model="newPinConfirm"
            type="password"
            maxlength="20"
            autocomplete="new-password"
            placeholder="PIN-kodni takrorlang"
            class="w-full bg-tg-secondaryBg text-tg-text text-sm font-mono rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
          />
          <button
            type="submit"
            :disabled="loading || newPin.length < 4"
            class="w-full py-3 bg-tg-button text-tg-buttonText rounded-xl font-bold text-sm disabled:opacity-50 active:scale-95 transition-all"
          >
            {{ loading ? 'Saqlanmoqda...' : 'PIN-kodni saqlash' }}
          </button>
        </form>
        <button type="button" @click="close" class="w-full py-2 text-xs text-tg-hint font-medium">Bekor qilish</button>
      </template>

      <!-- 3. Tiklash -->
      <template v-else-if="mode === 'recover'">
        <h3 class="text-xl font-bold text-tg-text mb-1">PIN-kodni tiklash</h3>
        <p class="text-xs text-tg-hint mb-4">
          PIN o'rnatilganda berilgan tiklash kodini va yangi PIN-kodni kiriting
        </p>

        <form class="space-y-3 mb-6 text-left" @submit.prevent="tryRecover">
          <div>
            <label class="block text-xs font-medium text-tg-hint mb-1">Tiklash kodi (masalan: ABCD-1234)</label>
            <input
              v-model="recoveryCode"
              type="text"
              maxlength="20"
              autocomplete="off"
              placeholder="XXXX-XXXX"
              class="w-full bg-tg-secondaryBg text-tg-text text-sm font-mono uppercase rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-tg-hint mb-1">Yangi PIN-kod (4–20 belgi)</label>
            <input
              v-model="newPin"
              type="password"
              maxlength="20"
              autocomplete="new-password"
              placeholder="Yangi PIN"
              class="w-full bg-tg-secondaryBg text-tg-text text-sm font-mono rounded-xl px-3 py-2.5 border border-transparent focus:border-tg-button focus:outline-none"
            />
          </div>
          <button
            type="submit"
            :disabled="loading || !recoveryCode || newPin.length < 4"
            class="w-full py-3 bg-tg-button text-tg-buttonText rounded-xl font-bold text-sm disabled:opacity-50 active:scale-95 transition-all"
          >
            {{ loading ? 'Tekshirilmoqda...' : 'Tiklash va ochish' }}
          </button>
        </form>
        <button type="button" @click="setMode('verify')" class="w-full py-2 text-xs text-tg-hint font-medium">
          🔙 Orqaga (PIN kiritish)
        </button>
      </template>

      <!-- 4. Yangi tiklash kodini ko'rsatish -->
      <template v-else-if="mode === 'code'">
        <h3 class="text-xl font-bold text-tg-text mb-1">Tiklash kodingiz</h3>
        <p class="text-xs text-tg-hint mb-4">
          Ushbu kodni xavfsiz joyga yozib qo'ying. PIN-kodni unutsangiz, faqat shu kod bilan tiklay olasiz.
          U boshqa ko'rsatilmaydi!
        </p>
        <div class="mb-5 py-3 px-4 rounded-2xl bg-tg-secondaryBg font-mono text-2xl font-bold tracking-widest text-tg-text select-all">
          {{ shownCode }}
        </div>
        <button
          type="button"
          @click="finishCode"
          class="w-full py-3 bg-tg-button text-tg-buttonText rounded-xl font-bold text-sm active:scale-95 transition-all"
        >
          Yozib oldim, davom etish
        </button>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue';
import { api, setVaultToken } from '../services/api';
import { telegram } from '../services/telegram';

const props = defineProps({
  isOpen: Boolean,
  hasPin: { type: Boolean, default: true }
});

const emit = defineEmits(['close', 'authenticated', 'pin-set']);

const mode = ref('verify'); // verify | setup | recover | code
const pin = ref('');
const error = ref('');
const loading = ref(false);
const textMode = ref(false);
const recoveryCode = ref('');
const newPin = ref('');
const newPinConfirm = ref('');
const shownCode = ref('');
let pendingToken = '';

watch(() => props.isOpen, (open) => {
  if (open) {
    resetFields();
    mode.value = props.hasPin ? 'verify' : 'setup';
  } else {
    // Modal yopilganda kiritilgan maxfiy qiymatlarni xotiradan tozalaymiz
    resetFields();
  }
});

function resetFields() {
  pin.value = '';
  error.value = '';
  recoveryCode.value = '';
  newPin.value = '';
  newPinConfirm.value = '';
  shownCode.value = '';
  pendingToken = '';
}

function setMode(m) {
  error.value = '';
  pin.value = '';
  newPin.value = '';
  newPinConfirm.value = '';
  mode.value = m;
}

function toggleTextMode() {
  textMode.value = !textMode.value;
  pin.value = '';
}

function pressNum(n) {
  // Avtomatik yuborish YO'Q: 5-20 xonali PIN egalari ham bemalol kiritishi mumkin
  if (pin.value.length < 20) {
    pin.value += String(n);
    telegram.haptic.impact('light');
  }
}

function backspace() {
  pin.value = pin.value.slice(0, -1);
  telegram.haptic.selection();
}

function authenticated(token) {
  setVaultToken(token);
  telegram.haptic.notification('success');
  emit('authenticated', token);
  emit('close');
}

async function tryVerify() {
  if (pin.value.length < 4 || loading.value) return;
  loading.value = true;
  error.value = '';

  try {
    const res = await api.verifyVaultPin(pin.value);
    if (res.vault_token) authenticated(res.vault_token);
  } catch (err) {
    telegram.haptic.notification('error');
    if (err.status === 409) {
      emit('pin-set', false);
      setMode('setup');
      return;
    }
    error.value = err.message || "PIN-kod noto'g'ri!";
  } finally {
    pin.value = '';
    loading.value = false;
  }
}

async function trySetup() {
  if (newPin.value !== newPinConfirm.value) {
    error.value = 'PIN-kodlar mos kelmadi';
    return;
  }
  loading.value = true;
  error.value = '';
  try {
    const res = await api.setVaultPin(newPin.value);
    emit('pin-set', true);
    if (res.recovery_code) {
      pendingToken = res.vault_token;
      shownCode.value = res.recovery_code;
      mode.value = 'code';
    } else if (res.vault_token) {
      authenticated(res.vault_token);
    }
  } catch (err) {
    telegram.haptic.notification('error');
    error.value = err.message;
  } finally {
    newPin.value = '';
    newPinConfirm.value = '';
    loading.value = false;
  }
}

async function tryRecover() {
  loading.value = true;
  error.value = '';
  try {
    const res = await api.recoverVaultPin(recoveryCode.value, newPin.value);
    if (res.new_recovery_code) {
      // Eski kod bekor qilindi — yangisini albatta ko'rsatamiz
      pendingToken = res.vault_token;
      shownCode.value = res.new_recovery_code;
      mode.value = 'code';
    } else if (res.vault_token) {
      authenticated(res.vault_token);
    }
  } catch (err) {
    telegram.haptic.notification('error');
    error.value = err.message || "Tiklash kodi noto'g'ri!";
  } finally {
    newPin.value = '';
    loading.value = false;
  }
}

function finishCode() {
  const token = pendingToken;
  shownCode.value = '';
  pendingToken = '';
  if (token) {
    authenticated(token);
  } else {
    emit('close');
  }
}

function close() {
  emit('close');
}
</script>
