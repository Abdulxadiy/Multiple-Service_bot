<template>
  <BottomSheet
    :open="open"
    :title="titles[mode]"
    :action-text="actionText"
    :action-disabled="actionDisabled"
    :action-loading="loading"
    @close="$emit('close')"
    @closed="$emit('closed')"
    @action="submit"
  >
    <div class="text-center">
      <div class="w-16 h-16 mx-auto rounded-[22px] flex items-center justify-center text-3xl" :class="mode === 'code' ? 'bg-warn/10' : 'bg-acc/10'">
        {{ mode === 'code' ? '🔑' : mode === 'recover' ? '❓' : '🔐' }}
      </div>
      <p class="text-[13px] text-hint mt-3 max-w-[290px] mx-auto">{{ hints[mode] }}</p>
    </div>

    <Transition name="fade">
      <div v-if="error" :key="error" class="mt-3 rounded-2xl bg-neg/10 text-neg text-[13px] font-medium px-3.5 py-2.5 text-center animate-shake">{{ error }}</div>
    </Transition>

    <!-- PIN bilan ochish: raqamli klaviatura -->
    <template v-if="mode === 'verify' && !textMode">
      <div class="flex justify-center gap-3 my-6 min-h-[16px] flex-wrap" :class="error ? 'animate-shake' : ''">
        <div
          v-for="i in Math.max(4, pin.length)"
          :key="i"
          class="w-3.5 h-3.5 rounded-full transition-all duration-200"
          :class="pin.length >= i ? 'bg-acc scale-110' : 'bg-line'"
        ></div>
      </div>
      <div class="grid grid-cols-3 gap-2.5 max-w-[300px] mx-auto">
        <button
          v-for="n in [1, 2, 3, 4, 5, 6, 7, 8, 9]"
          :key="n"
          type="button"
          class="h-[58px] rounded-2xl bg-card2 text-[22px] font-semibold active:scale-95 active:bg-line transition"
          @click="press(n)"
        >
          {{ n }}
        </button>
        <button type="button" class="h-[58px] rounded-2xl text-[13px] font-semibold text-hint active:scale-95" @click="textMode = true">ABC</button>
        <button type="button" class="h-[58px] rounded-2xl bg-card2 text-[22px] font-semibold active:scale-95 active:bg-line transition" @click="press(0)">0</button>
        <button type="button" class="h-[58px] rounded-2xl text-xl active:scale-95" aria-label="O'chirish" @click="backspace">⌫</button>
      </div>
      <button type="button" class="block mx-auto mt-4 text-[13px] text-acc font-semibold" @click="setMode('recover')">PIN-kodni unutdingizmi?</button>
    </template>

    <template v-else-if="mode === 'verify'">
      <input v-model="pin" type="password" maxlength="20" autocomplete="current-password" class="field mt-5 font-mono text-center" placeholder="PIN-kod" @keyup.enter="submit" />
      <button type="button" class="block mx-auto mt-3 text-[13px] text-hint font-semibold" @click="textMode = false">🔢 Raqamli klaviatura</button>
      <button type="button" class="block mx-auto mt-3 text-[13px] text-acc font-semibold" @click="setMode('recover')">PIN-kodni unutdingizmi?</button>
    </template>

    <!-- PIN o'rnatish / o'zgartirish -->
    <template v-else-if="mode === 'setup' || mode === 'change'">
      <div class="space-y-3 mt-5">
        <input v-if="mode === 'change'" v-model="currentPin" type="password" maxlength="20" autocomplete="current-password" class="field font-mono" placeholder="Joriy PIN-kod" />
        <input v-model="newPin" type="password" maxlength="20" autocomplete="new-password" class="field font-mono" placeholder="Yangi PIN-kod (4–20 belgi)" />
        <input v-model="newPin2" type="password" maxlength="20" autocomplete="new-password" class="field font-mono" placeholder="Yangi PIN-kodni takrorlang" @keyup.enter="submit" />
      </div>
      <p class="text-xs text-hint mt-2 ml-1">💡 1234 yoki 1111 kabi oson PIN qabul qilinmaydi.</p>
    </template>

    <!-- Tiklash -->
    <template v-else-if="mode === 'recover'">
      <div class="space-y-3 mt-5">
        <input v-model="recoveryCode" type="text" maxlength="20" autocomplete="off" class="field font-mono uppercase tracking-widest" placeholder="Tiklash kodi: XXXX-XXXX" />
        <input v-model="newPin" type="password" maxlength="20" autocomplete="new-password" class="field font-mono" placeholder="Yangi PIN-kod" @keyup.enter="submit" />
      </div>
      <button v-if="hasPin()" type="button" class="block mx-auto mt-4 text-[13px] text-hint font-semibold" @click="setMode('verify')">← PIN kiritishga qaytish</button>
    </template>

    <!-- Yangi tiklash kodi olish -->
    <template v-else-if="mode === 'newcode'">
      <input v-model="pin" type="password" maxlength="20" autocomplete="current-password" class="field mt-5 font-mono text-center" placeholder="Joriy PIN-kod" @keyup.enter="submit" />
      <p class="text-xs text-warn mt-2 text-center">Eski tiklash kodi bekor qilinadi.</p>
    </template>

    <!-- Kodni ko'rsatish -->
    <template v-else-if="mode === 'code'">
      <button type="button" class="w-full mt-5 rounded-2xl bg-card2 py-4 font-mono text-[26px] font-extrabold tracking-[.2em] active:scale-[.98] transition animate-pop" @click="copyCode">
        {{ shownCode }}
      </button>
      <p class="text-xs text-hint mt-2 text-center">Bosib nusxalang · Bu kod boshqa ko'rsatilmaydi!</p>
    </template>
  </BottomSheet>
</template>

<script setup>
import { ref, computed, onBeforeUnmount } from 'vue';
import BottomSheet from '../ui/BottomSheet.vue';
import { api } from '../../services/api';
import { telegram } from '../../services/telegram';
import { state, closeSheet, toast, setVaultUnlocked, hasPin } from '../../store';
import { copyText } from '../../utils/format';

const props = defineProps({ open: Boolean, mode: { type: String, default: 'verify' } });
defineEmits(['close', 'closed']);

const mode = ref(props.mode);
const pin = ref('');
const currentPin = ref('');
const newPin = ref('');
const newPin2 = ref('');
const recoveryCode = ref('');
const shownCode = ref('');
const error = ref('');
const loading = ref(false);
const textMode = ref(false);
let pending = null; // { token, expiresIn } — kod ko'rsatilgandan keyin seyf ochiladi

const titles = {
  verify: 'Seyfni ochish',
  setup: "PIN-kod o'rnatish",
  change: "PIN-kodni o'zgartirish",
  recover: 'PIN-kodni tiklash',
  newcode: 'Yangi tiklash kodi',
  code: 'Tiklash kodingiz'
};
const hints = {
  verify: 'Parollarni ko\'rish uchun PIN-kodingizni kiriting',
  setup: 'Seyfdan foydalanish uchun shaxsiy PIN-kod o\'rnating',
  change: 'Joriy PIN-kodni va yangisini kiriting',
  recover: "PIN o'rnatilganda berilgan tiklash kodini va yangi PIN-kodni kiriting",
  newcode: 'Yangi tiklash kodi olish uchun PIN-kodingizni tasdiqlang',
  code: "Ushbu kodni xavfsiz joyga yozib qo'ying. PIN-kodni unutsangiz, faqat shu kod bilan tiklay olasiz."
};

const actionText = computed(() => {
  if (loading.value) return 'Tekshirilmoqda...';
  return {
    verify: 'Ochish',
    setup: 'PIN-kodni saqlash',
    change: 'Yangi PIN-kodni saqlash',
    recover: 'Tiklash va ochish',
    newcode: 'Yangi kod olish',
    code: 'Yozib oldim'
  }[mode.value];
});

const actionDisabled = computed(() => {
  switch (mode.value) {
    case 'verify':
    case 'newcode':
      return pin.value.length < 4;
    case 'setup':
      return newPin.value.length < 4 || newPin2.value.length < 4;
    case 'change':
      return currentPin.value.length < 4 || newPin.value.length < 4 || newPin2.value.length < 4;
    case 'recover':
      return recoveryCode.value.trim().length < 4 || newPin.value.length < 4;
    default:
      return false;
  }
});

function clearSecrets() {
  pin.value = '';
  currentPin.value = '';
  newPin.value = '';
  newPin2.value = '';
  recoveryCode.value = '';
}

function setMode(m) {
  clearSecrets();
  error.value = '';
  mode.value = m;
}

function press(n) {
  if (pin.value.length >= 20) return;
  telegram.haptic.impact('light');
  pin.value += String(n);
  error.value = '';
}

function backspace() {
  telegram.haptic.selection();
  pin.value = pin.value.slice(0, -1);
}

function fail(e) {
  telegram.haptic.notification('error');
  error.value = e?.message || 'Xatolik yuz berdi';
}

function unlockWith(token, expiresIn) {
  setVaultUnlocked(token, expiresIn);
  telegram.haptic.notification('success');
}

function showCode(code, token, expiresIn) {
  pending = token ? { token, expiresIn } : null;
  shownCode.value = code;
  mode.value = 'code';
  error.value = '';
}

async function submit() {
  if (actionDisabled.value || loading.value) return;
  loading.value = true;
  error.value = '';
  try {
    if (mode.value === 'verify') {
      const res = await api.verifyVaultPin(pin.value);
      unlockWith(res.vault_token, res.expires_in);
      toast('Seyf ochildi 🔓');
      closeSheet();
    } else if (mode.value === 'setup' || mode.value === 'change') {
      if (newPin.value !== newPin2.value) throw new Error('Yangi PIN-kodlar mos kelmadi');
      const res = await api.setVaultPin(newPin.value, mode.value === 'change' ? currentPin.value : null);
      if (state.dashboard?.user) state.dashboard.user.has_pin = true;
      if (res.recovery_code) showCode(res.recovery_code, res.vault_token, res.expires_in);
      else {
        unlockWith(res.vault_token, res.expires_in);
        toast(mode.value === 'change' ? "PIN-kod o'zgartirildi ✓" : "PIN-kod o'rnatildi ✓");
        closeSheet();
      }
    } else if (mode.value === 'recover') {
      const res = await api.recoverVaultPin(recoveryCode.value.trim(), newPin.value);
      showCode(res.new_recovery_code, res.vault_token, res.expires_in);
    } else if (mode.value === 'newcode') {
      const res = await api.newRecoveryCode(pin.value);
      showCode(res.recovery_code, null);
    } else if (mode.value === 'code') {
      if (pending) unlockWith(pending.token, pending.expiresIn);
      pending = null;
      shownCode.value = '';
      closeSheet();
    }
  } catch (e) {
    if (e.status === 409 && mode.value === 'verify') {
      if (state.dashboard?.user) state.dashboard.user.has_pin = false;
      setMode('setup');
    } else {
      fail(e);
    }
  } finally {
    if (mode.value === 'verify' || mode.value === 'newcode') pin.value = '';
    loading.value = false;
  }
}

async function copyCode() {
  if (await copyText(shownCode.value)) {
    telegram.haptic.notification('success');
    toast('Tiklash kodi nusxalandi');
  }
}

// Kiritilgan maxfiy qiymatlar oynadan keyin xotirada qolmasin
onBeforeUnmount(() => {
  clearSecrets();
  shownCode.value = '';
  pending = null;
});
</script>
