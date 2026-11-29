<template>
  <svg :width="size" :height="size" viewBox="0 0 42 42" class="flex-shrink-0 -rotate-90">
    <circle cx="21" cy="21" r="15.915" fill="none" class="stroke-card2" stroke-width="5.5" />
    <circle
      v-for="(s, i) in segments"
      :key="s.label"
      cx="21"
      cy="21"
      r="15.915"
      fill="none"
      :stroke="s.color"
      stroke-width="5.5"
      :stroke-dasharray="`${mounted ? Math.max(0, s.pct - gap) : 0} ${100 - (mounted ? Math.max(0, s.pct - gap) : 0)}`"
      :stroke-dashoffset="-s.start"
      stroke-linecap="butt"
      class="transition-[stroke-dasharray] duration-700 ease-out"
      :style="{ transitionDelay: `${i * 70}ms` }"
    />
    <g class="rotate-90 origin-center">
      <text x="21" y="19.6" text-anchor="middle" font-size="3.3" class="fill-hint">{{ centerLabel }}</text>
      <text x="21" y="25" text-anchor="middle" font-size="4.6" font-weight="800" class="fill-ink">{{ centerValue }}</text>
    </g>
  </svg>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue';

const props = defineProps({
  items: Array, // [{ label, value, color }]
  size: { type: Number, default: 132 },
  centerLabel: String,
  centerValue: String
});

const mounted = ref(false);
onMounted(() => requestAnimationFrame(() => (mounted.value = true)));

const gap = computed(() => (props.items.length > 1 ? 0.8 : 0));
const segments = computed(() => {
  const total = props.items.reduce((s, i) => s + i.value, 0) || 1;
  let acc = 0;
  return props.items.map((i) => {
    const pct = (i.value / total) * 100;
    const seg = { ...i, pct, start: acc };
    acc += pct;
    return seg;
  });
});
</script>
