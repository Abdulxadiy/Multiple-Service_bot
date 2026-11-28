<template>
  <Teleport to="body">
    <Transition name="sheet-dim" appear>
      <div v-if="open" class="fixed inset-0 z-50 bg-black/45 dark:bg-black/60" @click="requestClose"></div>
    </Transition>
    <Transition name="sheet" appear @after-leave="$emit('closed')">
      <div
        v-if="open"
        ref="panel"
        class="fixed inset-x-0 bottom-0 z-50 mx-auto max-w-lg bg-card rounded-t-[28px] shadow-sheet flex flex-col"
        :style="panelStyle"
        role="dialog"
        aria-modal="true"
      >
        <!-- Ushlagich va sarlavha: pastga surib yopish mumkin -->
        <div
          class="pt-2.5 px-5 pb-2 touch-none cursor-grab"
          @touchstart.passive="onDragStart"
          @touchmove.passive="onDragMove"
          @touchend="onDragEnd"
          @touchcancel="onDragEnd"
        >
          <div class="w-10 h-[5px] rounded-full bg-line mx-auto mb-3"></div>
          <div v-if="title" class="flex items-center justify-between">
            <h3 class="text-[19px] font-extrabold tracking-tight">{{ title }}</h3>
            <button type="button" class="w-8 h-8 -mr-1 rounded-full bg-card2 text-hint flex items-center justify-center active:scale-90 transition" @click="requestClose" aria-label="Yopish">✕</button>
          </div>
        </div>

        <div ref="scroller" class="flex-1 overflow-y-auto overscroll-contain px-5 pb-4">
          <slot />
        </div>

        <!-- Telegram tashqarisida (brauzerda) tugma oynaning o'zida chiziladi -->
        <div v-if="actionText && !useMainButton" class="px-5 pt-2 pb-[max(16px,env(safe-area-inset-bottom))] border-t border-line/60">
          <button type="button" class="btn-primary w-full" :class="actionClass" :disabled="actionDisabled || actionLoading" @click="$emit('action')">
            <span v-if="actionLoading" class="w-4 h-4 border-2 border-white/60 border-t-transparent rounded-full animate-spin"></span>
            {{ actionText }}
          </button>
        </div>
        <div v-else class="pb-[max(12px,env(safe-area-inset-bottom))]"></div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue';
import { telegram } from '../../services/telegram';

const props = defineProps({
  open: Boolean,
  title: String,
  actionText: String,
  actionDisabled: Boolean,
  actionLoading: Boolean,
  actionColor: String, // Telegram MainButton rangi (masalan o'chirish uchun qizil)
  actionClass: String,
  maxHeight: { type: String, default: '88vh' }
});
const emit = defineEmits(['close', 'action', 'closed']);

const useMainButton = telegram.mainButton.supported;
const dragY = ref(0);
const dragging = ref(false);
let startY = 0;
let startT = 0;

const panelStyle = computed(() => ({
  maxHeight: props.maxHeight,
  transform: dragY.value ? `translateY(${dragY.value}px)` : undefined,
  transition: dragging.value ? 'none' : undefined
}));

function requestClose() {
  emit('close');
}

function onDragStart(e) {
  dragging.value = true;
  startY = e.touches[0].clientY;
  startT = Date.now();
}
function onDragMove(e) {
  if (!dragging.value) return;
  const dy = e.touches[0].clientY - startY;
  dragY.value = dy > 0 ? dy : dy / 6;
}
function onDragEnd() {
  if (!dragging.value) return;
  dragging.value = false;
  const velocity = dragY.value / Math.max(1, Date.now() - startT);
  if (dragY.value > 110 || velocity > 0.6) {
    telegram.haptic.impact('light');
    emit('close');
    // Yopilish animatsiyasi joriy holatdan davom etadi
    setTimeout(() => (dragY.value = 0), 300);
  } else {
    dragY.value = 0;
  }
}

// ---- Telegram MainButton ----
function syncMainButton() {
  if (!useMainButton) return;
  if (props.open && props.actionText) {
    telegram.mainButton.show({
      text: props.actionText,
      onClick: () => {
        if (!props.actionDisabled && !props.actionLoading) emit('action');
      },
      disabled: props.actionDisabled,
      loading: props.actionLoading,
      color: props.actionColor
    });
  } else {
    telegram.mainButton.hide();
  }
}

watch(() => [props.open, props.actionText, props.actionColor], syncMainButton, { immediate: true });
watch(
  () => [props.actionDisabled, props.actionLoading],
  () => {
    if (useMainButton && props.open && props.actionText) {
      telegram.mainButton.update({ disabled: props.actionDisabled, loading: props.actionLoading });
    }
  }
);

onBeforeUnmount(() => {
  if (useMainButton) telegram.mainButton.hide();
});
</script>

<style scoped>
.sheet-enter-active {
  transition: transform 0.38s cubic-bezier(0.2, 0.9, 0.25, 1);
}
.sheet-leave-active {
  transition: transform 0.26s cubic-bezier(0.4, 0, 1, 1);
}
.sheet-enter-from,
.sheet-leave-to {
  transform: translateY(100%) !important;
}
.sheet-dim-enter-active,
.sheet-dim-leave-active {
  transition: opacity 0.28s ease;
}
.sheet-dim-enter-from,
.sheet-dim-leave-to {
  opacity: 0;
}
</style>
