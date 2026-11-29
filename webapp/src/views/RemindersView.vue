<template>
  <div>
    <div class="flex items-center justify-between pt-1">
      <h2 class="text-[23px] font-extrabold tracking-tight">Eslatmalar</h2>
    </div>

    <Segmented
      v-model="tab"
      :options="[
        { id: 'pending', label: `Faol · ${pending.length}` },
        { id: 'completed', label: `Tarix${historyLoaded ? ` · ${history.length}` : ''}` }
      ]"
      class="mt-3"
    />

    <!-- Faol eslatmalar -->
    <template v-if="tab === 'pending'">
      <div v-if="loading && !pending.length" class="card px-4 mt-4 divided">
        <div v-for="i in 3" :key="i" class="row-item">
          <Skeleton class="w-6 h-6" rounded="rounded-full" />
          <div class="flex-1 space-y-2"><Skeleton class="h-3.5 w-2/3" rounded="rounded" /><Skeleton class="h-3 w-1/3" rounded="rounded" /></div>
        </div>
      </div>
      <EmptyState v-else-if="!pending.length" class="mt-4" icon="☕️" title="Faol eslatmalar yo'q" text="Yangi eslatma qo'shing yoki botga ovozli xabar yuboring." action="＋ Eslatma qo'shish" @action="openSheet('reminder')" />
      <template v-else>
      <div v-for="g in pendingGroups" :key="g.label">
        <div class="sec-title !mt-4">{{ g.label }}</div>
        <div class="card overflow-hidden">
          <TransitionGroup name="list" tag="div" class="relative divided">
            <SwipeRow
              v-for="(r, i) in g.items"
              :id="`r${r.id}`"
              :key="r.id"
              :style="{ '--i': i }"
              :actions="[
                { label: 'Tahrir', icon: '✏️', color: '#3b82f6', onClick: () => openSheet('reminder', { reminder: r }) },
                { label: 'O\'chir', icon: '🗑', color: '#e5484d', onClick: () => remove(r, 'pending') }
              ]"
              @tap="openSheet('reminder', { reminder: r })"
            >
              <div class="row-item px-4">
                <button type="button" class="w-6 h-6 rounded-full border-2 border-line flex-shrink-0 active:scale-90 transition" aria-label="Bajarildi" @click.stop="complete(r)"></button>
                <button v-if="r.has_photo" type="button" class="w-11 h-11 rounded-xl overflow-hidden flex-shrink-0 bg-card2" @click.stop="showPhoto(r)">
                  <img v-if="thumbs[r.id]" :src="thumbs[r.id]" alt="" class="w-full h-full object-cover" />
                  <span v-else class="w-full h-full flex items-center justify-center">📷</span>
                </button>
                <div class="flex-1 min-w-0">
                  <div class="text-[14px] font-semibold leading-snug line-clamp-2 break-words">
                    {{ reminderTitle(r) }}
                  </div>
                  <div class="text-xs text-hint mt-1 flex items-center gap-1.5 flex-wrap">
                    <span>{{ hhmm(r.remind_at) }} · {{ relative(r.remind_at) }}</span>
                    <span v-if="r.repeat_type !== 'none'" class="text-[10px] font-bold px-1.5 py-0.5 rounded-md bg-acc/10 text-acc">🔄 {{ REPEAT_LABELS[r.repeat_type] }}</span>
                    <span v-if="r.status === 'notified'" class="text-[10px] font-bold px-1.5 py-0.5 rounded-md bg-warn/10 text-warn">🔔 Yuborildi</span>
                  </div>
                </div>
                <button type="button" class="btn-soft flex-shrink-0" @click.stop="snooze(r)">⏰ +15</button>
              </div>
            </SwipeRow>
          </TransitionGroup>
        </div>
      </div>
      </template>
    </template>

    <!-- Tarix -->
    <template v-else>
      <div class="sec-title !mt-4">
        Bajarilganlar
        <button v-if="history.length" type="button" class="sec-link !text-neg" @click="clearHistory">🗑 Tarixni tozalash</button>
      </div>
      <div v-if="loading && !history.length" class="card px-4 divided">
        <div v-for="i in 3" :key="i" class="row-item"><Skeleton class="h-4 w-full" rounded="rounded" /></div>
      </div>
      <EmptyState v-else-if="!history.length" icon="📭" title="Tarix bo'sh" text="Bajarilgan eslatmalar shu yerda ko'rinadi." />
      <div v-else class="card overflow-hidden">
        <TransitionGroup name="list" tag="div" class="relative divided">
          <SwipeRow
            v-for="(r, i) in history"
            :id="`h${r.id}`"
            :key="r.id"
            :style="{ '--i': Math.min(i, 10) }"
            :actions="[{ label: 'O\'chir', icon: '🗑', color: '#e5484d', onClick: () => remove(r, 'history') }]"
            @tap="reopen(r)"
          >
            <div class="row-item px-4">
              <span class="w-6 h-6 rounded-full bg-pos text-white text-[13px] flex items-center justify-center flex-shrink-0">✓</span>
              <div class="flex-1 min-w-0">
                <div class="text-[14px] font-medium line-through text-hint truncate">{{ reminderTitle(r) }}</div>
                <div class="text-xs text-hint mt-0.5">{{ r.completed_at ? `${dayLabel(r.completed_at)} ${hhmm(r.completed_at)}` : r.remind_at_formatted }}</div>
              </div>
              <span class="text-[11px] text-acc font-semibold">↩︎ Qaytarish</span>
            </div>
          </SwipeRow>
        </TransitionGroup>
      </div>
    </template>

    <button type="button" class="fixed z-30 right-4 bottom-[calc(80px+env(safe-area-inset-bottom))] w-14 h-14 rounded-[20px] bg-acc text-white text-3xl shadow-hero active:scale-90 transition flex items-center justify-center" aria-label="Yangi eslatma" @click="openSheet('reminder')">＋</button>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onActivated, onBeforeUnmount } from 'vue';
import { api, cache } from '../services/api';
import { state, openSheet, deleteWithUndo, remindersChanged, toast, toastError } from '../store';
import { telegram } from '../services/telegram';
import { hhmm, relative, dayLabel, groupByDay, reminderTitle, REPEAT_LABELS } from '../utils/format';
import Segmented from '../components/ui/Segmented.vue';
import SwipeRow from '../components/ui/SwipeRow.vue';
import Skeleton from '../components/ui/Skeleton.vue';
import EmptyState from '../components/ui/EmptyState.vue';

const tab = ref('pending');
const pending = ref(cache.get('reminders_pending') || []);
const history = ref([]);
const historyLoaded = ref(false);
const loading = ref(false);
const thumbs = reactive({});

const pendingGroups = computed(() => groupByDay(pending.value, (r) => r.remind_at));

async function loadPending() {
  loading.value = true;
  try {
    pending.value = await api.getReminders('pending');
    cache.set('reminders_pending', pending.value);
    loadThumbs();
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}

async function loadHistory() {
  loading.value = true;
  try {
    history.value = await api.getReminders('completed');
    historyLoaded.value = true;
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}

function reload() {
  loadPending();
  if (tab.value === 'completed' || historyLoaded.value) loadHistory();
}

// Rasmli eslatmalarning kichik ko'rinishi (Telegram'dan server orqali olinadi)
async function loadThumbs() {
  for (const r of pending.value) {
    if (r.has_photo && !thumbs[r.id]) {
      try {
        thumbs[r.id] = await api.getReminderPhotoUrl(r.id);
      } catch (e) {
        // rasm yuklanmasa belgisi ko'rinib turadi
      }
    }
  }
}

async function showPhoto(r) {
  telegram.haptic.impact('light');
  if (!thumbs[r.id]) {
    try {
      thumbs[r.id] = await api.getReminderPhotoUrl(r.id);
    } catch (e) {
      toastError(e);
      return;
    }
  }
  state.photo = thumbs[r.id];
}

async function complete(r) {
  telegram.haptic.notification('success');
  const idx = pending.value.indexOf(r);
  pending.value.splice(idx, 1);
  try {
    await api.updateReminderStatus(r.id, 'completed');
    toast(r.repeat_type !== 'none' ? 'Bajarildi ✓ (takrorlanuvchi eslatma)' : 'Bajarildi ✓');
    remindersChanged();
  } catch (e) {
    pending.value.splice(idx, 0, r);
    toastError(e);
  }
}

async function reopen(r) {
  telegram.haptic.impact('light');
  const idx = history.value.indexOf(r);
  history.value.splice(idx, 1);
  try {
    await api.updateReminderStatus(r.id, 'pending');
    toast('Eslatma qayta faollashtirildi');
    remindersChanged();
  } catch (e) {
    history.value.splice(idx, 0, r);
    toastError(e);
  }
}

async function snooze(r) {
  telegram.haptic.impact('light');
  try {
    await api.snoozeReminder(r.id, 15);
    toast('15 daqiqaga surildi ⏰');
    remindersChanged();
  } catch (e) {
    toastError(e);
  }
}

function remove(r, which) {
  const listRef = which === 'history' ? history : pending;
  const idx = listRef.value.indexOf(r);
  deleteWithUndo({
    text: "Eslatma o'chirildi",
    remove: () => listRef.value.splice(idx, 1),
    restore: () => listRef.value.splice(idx, 0, r),
    commit: async () => {
      await api.deleteReminder(r.id);
      remindersChanged();
    }
  });
}

async function clearHistory() {
  const ok = await telegram.confirm(`Bajarilgan ${history.value.length} ta eslatma butunlay o'chirilsinmi?`);
  if (!ok) return;
  try {
    await api.clearReminderHistory();
    history.value = [];
    telegram.haptic.notification('success');
    toast('Tarix tozalandi');
  } catch (e) {
    toastError(e);
  }
}

watch(tab, (t) => {
  if (t === 'completed' && !historyLoaded.value) loadHistory();
});
watch(() => state.rev.reminders, reload);

loadPending();
let lastActivated = Date.now();
onActivated(() => {
  if (Date.now() - lastActivated > 30000) reload();
  lastActivated = Date.now();
});

onBeforeUnmount(() => {
  Object.values(thumbs).forEach((u) => URL.revokeObjectURL(u));
});
</script>
