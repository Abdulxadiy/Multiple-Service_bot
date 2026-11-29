<template>
  <BottomSheet :open="open" title="Parol kategoriyalari" @close="$emit('close')" @closed="$emit('closed')">
    <div class="flex gap-2">
      <input v-model="newName" maxlength="60" class="field flex-1" placeholder="Masalan: Ijtimoiy, Bank, Ish" @keyup.enter="add" />
      <button type="button" class="btn-soft !px-4 !text-[13px]" :disabled="!newName.trim() || busy" @click="add">＋</button>
    </div>
    <div class="mt-3">
      <TransitionGroup name="list" tag="div" class="relative divided">
        <div v-for="(c, i) in state.vaultCategories" :key="c.id" class="row-item" :style="{ '--i': i }">
          <div class="ic bg-acc/10">📁</div>
          <div class="flex-1 min-w-0">
            <div class="text-[14px] font-medium truncate">{{ c.name }}</div>
            <div class="text-xs text-hint">{{ c.account_count }} ta parol</div>
          </div>
          <button type="button" class="w-9 h-9 rounded-xl bg-neg/10 text-sm active:scale-90" aria-label="O'chirish" @click="remove(c)">🗑</button>
        </div>
      </TransitionGroup>
      <p v-if="!state.vaultCategories.length" class="text-center text-[13px] text-hint py-6">Hali kategoriya yo'q</p>
    </div>
  </BottomSheet>
</template>

<script setup>
import { ref } from 'vue';
import BottomSheet from '../ui/BottomSheet.vue';
import { api } from '../../services/api';
import { telegram } from '../../services/telegram';
import { state, toast, handleVaultError, vaultChanged, loadVaultCategories } from '../../store';

defineProps({ open: Boolean });
defineEmits(['close', 'closed']);

const newName = ref('');
const busy = ref(false);

async function add() {
  const name = newName.value.trim();
  if (!name || busy.value) return;
  busy.value = true;
  try {
    await api.createVaultCategory(name);
    newName.value = '';
    await loadVaultCategories();
    telegram.haptic.notification('success');
  } catch (e) {
    handleVaultError(e);
  } finally {
    busy.value = false;
  }
}

async function remove(c) {
  const msg = c.account_count
    ? `"${c.name}" kategoriyasi va undagi ${c.account_count} ta parol butunlay o'chirilsinmi?`
    : `"${c.name}" kategoriyasi o'chirilsinmi?`;
  if (!(await telegram.confirm(msg))) return;
  try {
    await api.deleteVaultCategory(c.id);
    telegram.haptic.notification('warning');
    toast("Kategoriya o'chirildi");
    vaultChanged();
  } catch (e) {
    handleVaultError(e);
  }
}
</script>
