<template>
  <div>
    <!-- Salomlashish -->
    <div class="flex items-center justify-between pt-1">
      <div class="min-w-0">
        <h2 class="text-[23px] font-extrabold tracking-tight truncate">Salom, {{ firstName }} 👋</h2>
        <p class="text-[13px] text-hint mt-0.5">{{ today }}</p>
      </div>
      <div class="w-11 h-11 rounded-full overflow-hidden bg-card shadow-soft flex items-center justify-center flex-shrink-0 font-bold text-acc">
        <img v-if="photoUrl" :src="photoUrl" alt="" class="w-full h-full object-cover" />
        <span v-else>{{ initial }}</span>
      </div>
    </div>

    <template v-if="d">
      <!-- Balans kartasi -->
      <div class="relative mt-4 rounded-[26px] p-5 text-white overflow-hidden shadow-hero bg-[linear-gradient(135deg,#4f46e5_0%,#3b82f6_55%,#06b6d4_100%)] animate-pop">
        <div class="absolute -right-10 -top-10 w-40 h-40 rounded-full bg-white/10"></div>
        <div class="absolute right-16 -bottom-14 w-32 h-32 rounded-full bg-white/[.07]"></div>
        <div class="relative flex items-center justify-between text-xs opacity-90">
          <span>Umumiy balans</span>
          <button type="button" class="px-2 py-1 rounded-lg bg-white/15 active:scale-95" @click="hidden = !hidden">{{ hidden ? '👁 Ko\'rsatish' : '🙈 Yashirish' }}</button>
        </div>
        <div class="relative text-[32px] font-extrabold tracking-tight mt-1 tabular-nums">
          <template v-if="hidden">••• ••• so'm</template>
          <template v-else><AnimatedNumber :value="d.finance.total_balance" /> so'm</template>
        </div>
        <div class="relative grid grid-cols-2 gap-2 mt-4 text-xs">
          <button type="button" class="text-left rounded-2xl bg-white/[.16] px-3 py-2.5 active:scale-[.97] transition" @click="$emit('switch-tab', 'finance')">
            ↓ Kirim (oy)
            <b class="block text-[15px] mt-0.5 tabular-nums">+{{ hidden ? '•••' : money(d.finance.month_income) }}</b>
          </button>
          <button type="button" class="text-left rounded-2xl bg-white/[.16] px-3 py-2.5 active:scale-[.97] transition" @click="$emit('switch-tab', 'finance')">
            ↑ Chiqim (oy)
            <b class="block text-[15px] mt-0.5 tabular-nums">−{{ hidden ? '•••' : money(d.finance.month_expense) }}</b>
          </button>
        </div>
      </div>

      <!-- Tez amallar -->
      <div class="grid grid-cols-4 gap-2.5 mt-4">
        <button v-for="(a, i) in quickActions" :key="a.label" type="button" class="card py-3 flex flex-col items-center gap-1.5 text-[11px] font-semibold active:scale-95 transition animate-pop" :style="{ animationDelay: `${80 + i * 50}ms` }" @click="a.run">
          <span class="w-10 h-10 rounded-[13px] flex items-center justify-center text-lg" :class="a.bg">{{ a.icon }}</span>
          {{ a.label }}
        </button>
      </div>

      <!-- Bugungi eslatmalar -->
      <div class="sec-title">
        Bugungi eslatmalar
        <button type="button" class="sec-link" @click="$emit('switch-tab', 'reminders')">Hammasi</button>
      </div>
      <div v-if="!d.today_reminders.length" class="card px-4 py-5 text-center text-[13px] text-hint">Bugun uchun eslatma yo'q 🎉</div>
      <div v-else class="card px-4 divided">
        <TransitionGroup name="list">
          <div v-for="(r, i) in d.today_reminders" :key="r.id" class="row-item" :style="{ '--i': i }">
            <div class="ic bg-warn/10">{{ r.has_photo ? '📷' : '⏰' }}</div>
            <div class="flex-1 min-w-0">
              <div class="text-[14px] font-semibold truncate">{{ reminderTitle(r) }}</div>
              <div class="text-xs text-hint mt-0.5">{{ hhmm(r.remind_at) }}<span v-if="r.repeat_type !== 'none'"> · {{ REPEAT_LABELS[r.repeat_type] }}</span></div>
            </div>
            <button type="button" class="w-7 h-7 rounded-full border-2 border-line flex-shrink-0 active:scale-90 transition hover:border-pos" aria-label="Bajarildi" @click="complete(r)"></button>
          </div>
        </TransitionGroup>
      </div>

      <!-- Valyuta kurslari -->
      <div class="sec-title">
        Valyuta kurslari
        <button type="button" class="sec-link" @click="$emit('switch-tab', 'currency')">Kalkulyator</button>
      </div>
      <div class="grid grid-cols-3 gap-2">
        <button v-for="r in d.top_currency_rates" :key="r.ccy" type="button" class="card p-3 text-left active:scale-95 transition" @click="$emit('switch-tab', 'currency')">
          <div class="text-xs text-hint">{{ r.flag }} {{ r.ccy }}</div>
          <div class="text-[15px] font-bold mt-0.5 tabular-nums">{{ rateText(r.rate) }}</div>
          <div class="text-[11px] font-semibold mt-0.5" :class="r.diff >= 0 ? 'text-pos' : 'text-neg'">{{ r.diff >= 0 ? '▲' : '▼' }} {{ pct(r) }}%</div>
        </button>
      </div>

      <!-- So'nggi amallar -->
      <div class="sec-title">
        So'nggi amallar
        <button type="button" class="sec-link" @click="$emit('switch-tab', 'finance')">Hammasi</button>
      </div>
      <div v-if="!d.recent_transactions.length" class="card px-4 py-5 text-center text-[13px] text-hint">Hozircha amallar yo'q</div>
      <div v-else class="card px-4 divided">
        <button v-for="tx in d.recent_transactions.slice(0, 5)" :key="tx.id" type="button" class="row-item w-full text-left active:opacity-70" @click="openSheet('tx', { tx })">
          <div class="ic" :class="tx.type === 'income' ? 'bg-pos/10' : 'bg-acc/10'">{{ catIcon(tx.category, tx.type) }}</div>
          <div class="flex-1 min-w-0">
            <div class="text-[14px] font-semibold truncate">{{ tx.category }}</div>
            <div class="text-xs text-hint mt-0.5 truncate">{{ tx.note || tx.wallet_name }} · {{ tx.created_at_formatted }}</div>
          </div>
          <div class="text-[14px] font-bold tabular-nums" :class="tx.type === 'income' ? 'text-pos' : 'text-neg'">{{ tx.type === 'income' ? '+' : '−' }}{{ money(tx.amount) }}</div>
        </button>
      </div>
    </template>

    <!-- Birinchi yuklanish: skelet -->
    <template v-else>
      <Skeleton class="h-[168px] mt-4" rounded="rounded-[26px]" />
      <div class="grid grid-cols-4 gap-2.5 mt-4">
        <Skeleton v-for="i in 4" :key="i" class="h-[78px]" rounded="rounded-[20px]" />
      </div>
      <Skeleton class="h-5 w-40 mt-6" rounded="rounded-lg" />
      <Skeleton class="h-[128px] mt-3" rounded="rounded-[20px]" />
      <Skeleton class="h-5 w-32 mt-6" rounded="rounded-lg" />
      <div class="grid grid-cols-3 gap-2 mt-3">
        <Skeleton v-for="i in 3" :key="i" class="h-[76px]" rounded="rounded-[20px]" />
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { state, openSheet, remindersChanged, toastError, toast } from '../store';
import { api, getVaultToken } from '../services/api';
import { telegram } from '../services/telegram';
import { money, todayLabel, hhmm, catIcon, reminderTitle, REPEAT_LABELS } from '../utils/format';
import AnimatedNumber from '../components/ui/AnimatedNumber.vue';
import Skeleton from '../components/ui/Skeleton.vue';

const emit = defineEmits(['switch-tab']);

const d = computed(() => state.dashboard);
const user = telegram.getUser();
const firstName = user.first_name || user.username || 'do\'stim';
const initial = (firstName[0] || '?').toUpperCase();
const photoUrl = user.photo_url || '';
const today = todayLabel();

// Balansni yashirish (yonidagilar ko'rmasligi uchun) — qurilmada eslab qolinadi
const hidden = ref(localStorage.getItem('hide_balance') === '1');
watch(hidden, (v) => {
  telegram.haptic.selection();
  try {
    localStorage.setItem('hide_balance', v ? '1' : '0');
  } catch (e) {}
});

const quickActions = [
  { label: 'Kirim', icon: '➕', bg: 'bg-pos/10', run: () => openSheet('tx', { type: 'income' }) },
  { label: 'Chiqim', icon: '➖', bg: 'bg-neg/10', run: () => openSheet('tx', { type: 'expense' }) },
  { label: 'Eslatma', icon: '⏰', bg: 'bg-warn/10', run: () => openSheet('reminder') },
  {
    label: 'Parol',
    icon: '🔐',
    bg: 'bg-acc/10',
    run: () => {
      emit('switch-tab', 'vault');
      if (getVaultToken()) openSheet('account');
    }
  }
];

function rateText(v) {
  return v >= 1000 ? money(v) : Number(v).toLocaleString('ru-RU', { maximumFractionDigits: 2 });
}

function pct(r) {
  const prev = r.rate - r.diff;
  if (!prev) return '0.00';
  return Math.abs((r.diff / prev) * 100).toFixed(2);
}

async function complete(r) {
  telegram.haptic.notification('success');
  const list = state.dashboard.today_reminders;
  const idx = list.indexOf(r);
  list.splice(idx, 1);
  try {
    await api.updateReminderStatus(r.id, 'completed');
    toast('Bajarildi ✓');
    remindersChanged();
  } catch (e) {
    list.splice(idx, 0, r);
    toastError(e);
  }
}
</script>
