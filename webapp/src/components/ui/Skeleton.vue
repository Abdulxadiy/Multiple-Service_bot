<template>
  <div class="relative overflow-hidden bg-card2 dark:bg-card2" :class="rounded">
    <div class="absolute inset-0 -translate-x-full animate-shimmer bg-gradient-to-r from-transparent via-white/50 dark:via-white/5 to-transparent"></div>
  </div>
</template>

<script setup>
defineProps({ rounded: { type: String, default: 'rounded-2xl' } });
</script>
