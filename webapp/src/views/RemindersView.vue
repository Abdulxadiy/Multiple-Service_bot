<template>
  <div class="space-y-4 pb-24">
    <!-- Header -->
    <div class="flex items-center justify-between pt-2">
      <div>
        <h2 class="text-xl font-bold text-tg-text">Eslatmalar</h2>
        <p class="text-xs text-tg-hint">Rejalar va o'z vaqtida bildirishnomalar</p>
      </div>

      <button
        @click="$emit('open-modal')"
        class="py-2 px-3.5 bg-tg-button text-tg-buttonText rounded-2xl text-xs font-bold shadow-md active:scale-95 transition-all"
      >
        + Yangi eslatma
      </button>
    </div>

    <!-- Status Tabs -->
    <div class="grid grid-cols-2 gap-2 p-1 bg-tg-secondaryBg rounded-2xl">
      <button
        @click="setStatus('pending')"
        :class="activeStatus === 'pending' ? 'bg-tg-bg text-tg-text font-bold shadow-sm' : 'text-tg-hint'"
        class="py-2 rounded-xl text-xs font-medium transition-all"
      >
        📌 Faol ({{ pendingCount }})
      </button>
      <button
        @click="setStatus('completed')"
        :class="activeStatus === 'completed' ? 'bg-tg-bg text-tg-text font-bold shadow-sm' : 'text-tg-hint'"
        class="py-2 rounded-xl text-xs font-medium transition-all"
      >
        ✅ Bajarilganlar
      </button>
    </div>

    <!-- Reminders List -->
    <div v-if="loading" class="text-center py-8 text-xs text-tg-hint">
      Yuklanmoqda...
    </div>
    <div v-else-if="!reminders.length" class="text-center py-10 text-xs text-tg-hint bg-tg-secondaryBg rounded-3xl">
      {{ activeStatus === 'pending' ? 'Hozircha faol eslatmalar yo\'q ☕️' : 'Bajarilgan eslatmalar tarixi bo\'sh' }}
    </div>
    <div v-else class="space-y-3">
      <div
        v-for="r in reminders"
        :key="r.id"
        class="p-4 rounded-2xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800 space-y-3 transition-all"
      >
        <!-- Top: Checkbox + Text -->
        <div class="flex items-start gap-3">
          <button
            @click="toggleStatus(r)"
            class="w-6 h-6 rounded-lg border-2 flex items-center justify-center flex-shrink-0 mt-0.5 transition-all"
            :class="r.status === 'completed' ? 'bg-green-500 border-green-500 text-white' : 'border-gray-300 dark:border-gray-600'"
          >
            <span v-if="r.status === 'completed'" class="text-xs font-bold">✓</span>
          </button>
          <div class="flex-1 min-w-0">
            <p
              class="text-sm font-semibold text-tg-text leading-snug break-words"
              :class="r.status === 'completed' ? 'line-through text-tg-hint' : ''"
            >
              {{ r.text || (r.media_type === 'voice' ? '🎙 Ovozli eslatma' : r.media_type === 'photo' ? '📷 Rasm eslatma' : 'Eslatma') }}
            </p>
          </div>
        </div>

        <!-- Bottom: Meta and Actions -->
        <div class="flex items-center justify-between text-xs pt-1 border-t border-gray-200/50 dark:border-gray-700/50">
          <div class="flex items-center gap-2">
            <span class="text-tg-hint font-medium">🕒 {{ r.remind_at_formatted }}</span>
            <span v-if="r.repeat_type !== 'none'" class="text-[10px] bg-blue-100 text-blue-600 dark:bg-blue-900/40 dark:text-blue-400 px-1.5 py-0.5 rounded-md font-semibold">
              🔄 {{ formatRepeat(r.repeat_type) }}
            </span>
          </div>

          <!-- Snooze and Delete Actions -->
          <div class="flex items-center gap-1.5">
            <button
              v-if="r.status === 'pending'"
              @click="snooze(r.id, 60)"
              class="px-2 py-1 text-[11px] bg-tg-bg hover:bg-gray-200 dark:hover:bg-gray-700 text-tg-hint rounded-lg font-medium active:scale-95"
              title="1 soatga surish"
            >
              +1 soat
            </button>
            <button
              @click="deleteReminder(r.id)"
              class="p-1 text-red-400 hover:text-red-600 rounded-lg active:scale-95 text-xs"
              title="O'chirish"
            >
              🗑
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { api } from '../services/api';
import { telegram } from '../services/telegram';

const emit = defineEmits(['open-modal', 'notify']);

const activeStatus = ref('pending');
const reminders = ref([]);
const pendingCount = ref(0);
const loading = ref(false);

onMounted(() => {
  loadReminders();
});

async function loadReminders() {
  loading.value = true;
  try {
    reminders.value = await api.getReminders(activeStatus.value);
    if (activeStatus.value === 'pending') {
      pendingCount.value = reminders.value.length;
    }
  } catch (err) {
    emit('notify', err.message || 'Xatolik yuz berdi');
  } finally {
    loading.value = false;
  }
}

function setStatus(s) {
  activeStatus.value = s;
  telegram.haptic.selection();
  loadReminders();
}

async function toggleStatus(r) {
  telegram.haptic.notification('success');
  const newStatus = r.status === 'completed' ? 'pending' : 'completed';
  try {
    await api.updateReminderStatus(r.id, newStatus);
    loadReminders();
  } catch (err) {
    emit('notify', err.message || 'Xatolik yuz berdi');
  }
}

async function snooze(id, minutes) {
  telegram.haptic.impact('light');
  try {
    await api.snoozeReminder(id, minutes);
    emit('notify', `${minutes} daqiqaga kechiktirildi`);
    loadReminders();
  } catch (err) {
    emit('notify', err.message || 'Xatolik yuz berdi');
  }
}

async function deleteReminder(id) {
  telegram.haptic.notification('warning');
  try {
    await api.deleteReminder(id);
    loadReminders();
    emit('notify', "Eslatma o'chirildi");
  } catch (err) {
    emit('notify', err.message || 'Xatolik yuz berdi');
  }
}

function formatRepeat(type) {
  const map = {
    daily: 'Har kuni',
    weekly: 'Har hafta',
    monthly: 'Har oy'
  };
  return map[type] || type;
}

defineExpose({
  loadReminders
});
</script>
