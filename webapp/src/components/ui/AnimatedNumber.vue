<template>
  <span>{{ display }}</span>
</template>

<script setup>
import { ref, watch, onBeforeUnmount } from 'vue';
import { money } from '../../utils/format';

// Raqam o'zgarganda sanab chiqadigan (count-up) animatsiya
const props = defineProps({
  value: { type: Number, default: 0 },
  format: { type: Function, default: money },
  duration: { type: Number, default: 700 }
});

const current = ref(0);
const display = ref(props.format(0));
let raf = 0;

function animate(to) {
  cancelAnimationFrame(raf);
  const from = current.value;
  if (from === to || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    current.value = to;
    display.value = props.format(to);
    return;
  }
  const start = performance.now();
  const step = (now) => {
    const t = Math.min(1, (now - start) / props.duration);
    const eased = 1 - Math.pow(1 - t, 3);
    current.value = from + (to - from) * eased;
    display.value = props.format(Math.round(current.value));
    if (t < 1) raf = requestAnimationFrame(step);
  };
  raf = requestAnimationFrame(step);
}

watch(() => props.value, (v) => animate(Number(v) || 0), { immediate: true });
onBeforeUnmount(() => cancelAnimationFrame(raf));
</script>
