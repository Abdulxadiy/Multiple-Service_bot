<template>
  <div class="card px-6 py-9 text-center">
    <div class="text-4xl mb-3 animate-pop">{{ icon }}</div>
    <div class="font-bold text-[15px]">{{ title }}</div>
    <p v-if="text" class="text-[13px] text-hint mt-1 max-w-[260px] mx-auto">{{ text }}</p>
    <button v-if="action" type="button" class="btn-soft mt-4 !px-4 !py-2.5 !text-[13px]" @click="$emit('action')">{{ action }}</button>
  </div>
</template>

<script setup>
defineProps({ icon: String, title: String, text: String, action: String });
defineEmits(['action']);
</script>
