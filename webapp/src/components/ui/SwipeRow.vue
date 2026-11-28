<template>
  <div class="relative overflow-hidden">
    <!-- Surilganda ochiladigan tugmalar -->
    <div class="absolute inset-y-0 right-0 flex" :style="{ width: `${actionsWidth}px` }">
      <button
        v-for="a in actions"
        :key="a.label"
        type="button"
        class="flex-1 flex flex-col items-center justify-center gap-0.5 text-white text-[11px] font-bold"
        :style="{ background: a.color }"
        @click="runAction(a)"
      >
        <span class="text-base leading-none">{{ a.icon }}</span>{{ a.label }}
      </button>
    </div>
    <div
      class="relative bg-card"
      :style="{ transform: `translateX(${offset}px)`, transition: dragging ? 'none' : 'transform .28s cubic-bezier(.2,.8,.2,1)' }"
      @touchstart.passive="onStart"
      @touchmove="onMove"
      @touchend="onEnd"
      @touchcancel="onEnd"
      @click="onClick"
    >
      <slot />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue';
import { telegram } from '../../services/telegram';
import { swipeState } from './swipeState';

const props = defineProps({
  id: [String, Number],
  actions: { type: Array, default: () => [] } // [{ label, icon, color, onClick }]
});
const emit = defineEmits(['tap']);

const ACTION_W = 72;
const actionsWidth = computed(() => props.actions.length * ACTION_W);
const offset = ref(0);
const dragging = ref(false);
let sx = 0, sy = 0, base = 0, mode = null, moved = false;

// Bir vaqtda faqat bitta qator ochiq tursin
watch(() => swipeState.openId, (id) => {
  if (id !== props.id) offset.value = 0;
});

function onStart(e) {
  sx = e.touches[0].clientX;
  sy = e.touches[0].clientY;
  base = offset.value;
  mode = null;
  moved = false;
}
function onMove(e) {
  const dx = e.touches[0].clientX - sx;
  const dy = e.touches[0].clientY - sy;
  if (!mode) {
    if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return;
    mode = Math.abs(dx) > Math.abs(dy) ? 'h' : 'v';
  }
  if (mode !== 'h') return;
  e.preventDefault();
  dragging.value = true;
  moved = true;
  const next = Math.min(0, base + dx);
  offset.value = next < -actionsWidth.value ? -actionsWidth.value + (next + actionsWidth.value) / 4 : next;
}
function onEnd() {
  if (!dragging.value) return;
  dragging.value = false;
  if (offset.value < -actionsWidth.value / 2.5) {
    if (offset.value !== -actionsWidth.value) telegram.haptic.selection();
    offset.value = -actionsWidth.value;
    swipeState.openId = props.id;
  } else {
    offset.value = 0;
    if (swipeState.openId === props.id) swipeState.openId = null;
  }
}
function onClick() {
  if (moved) return;
  if (offset.value !== 0) {
    offset.value = 0;
    swipeState.openId = null;
    return;
  }
  emit('tap');
}
function runAction(a) {
  offset.value = 0;
  swipeState.openId = null;
  a.onClick?.();
}
</script>
