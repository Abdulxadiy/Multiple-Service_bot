<template>
  <div class="seg">
    <!-- Tanlangan bo'lim ostidagi siljiydigan fon -->
    <div
      class="absolute top-1 bottom-1 rounded-xl bg-card shadow-sm transition-all duration-300 ease-[cubic-bezier(.2,.8,.2,1)]"
      :class="activeClass"
      :style="{ width: `calc((100% - 8px) / ${options.length})`, transform: `translateX(${index * 100}%)` }"
    ></div>
    <button
      v-for="o in options"
      :key="o.id"
      type="button"
      class="seg-btn"
      :class="modelValue === o.id ? activeText : 'text-hint'"
      @click="select(o.id)"
    >
      {{ o.label }}
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue';
import { telegram } from '../../services/telegram';

const props = defineProps({
  modelValue: [String, Number],
  options: Array,
  activeClass: { type: String, default: '' },
  activeText: { type: String, default: 'text-ink' }
});
const emit = defineEmits(['update:modelValue']);
const index = computed(() => Math.max(0, props.options.findIndex((o) => o.id === props.modelValue)));

function select(id) {
  if (id === props.modelValue) return;
  telegram.haptic.selection();
  emit('update:modelValue', id);
}
</script>
