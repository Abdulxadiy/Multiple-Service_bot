<template>
  <BottomSheet :open="open" title="Kategoriyalar" @close="$emit('close')" @closed="$emit('closed')">
    <Segmented
      v-model="type"
      :options="[
        { id: 'expense', label: '🔴 Chiqim' },
        { id: 'income', label: '🟢 Kirim' }
      ]"
    />

    <div class="flex gap-2 mt-4">
      <input v-model="newName" maxlength="50" class="field flex-1" :placeholder="type === 'expense' ? 'Yangi chiqim kategoriyasi' : 'Yangi kirim kategoriyasi'" @keyup.enter="add" />
      <button type="button" class="btn-soft !px-4 !text-[13px]" :disabled="!newName.trim() || busy" @click="add">＋</button>
    </div>

    <div class="mt-3 divided">
      <TransitionGroup name="list" tag="div" class="relative divided">
        <div v-for="(c, i) in list" :key="c.id" class="row-item" :style="{ '--i': i }">
          <div class="ic bg-card2">{{ catIcon(c.name, c.type) }}</div>
          <input
            v-if="editing === c.id"
            v-model="editName"
            maxlength="50"
            class="field !py-2 flex-1 sheet-edit-input"
            @keyup.enter="rename(c)"
            @blur="rename(c)"
          />
          <div v-else class="flex-1 text-[14px] font-medium truncate">{{ c.name }}</div>
          <button v-if="editing !== c.id" type="button" class="w-9 h-9 rounded-xl bg-card2 text-sm active:scale-90" aria-label="Nomini o'zgartirish" @click="startEdit(c)">✏️</button>
          <button type="button" class="w-9 h-9 rounded-xl bg-neg/10 text-sm active:scale-90" aria-label="O'chirish" @click="remove(c)">🗑</button>
        </div>
      </TransitionGroup>
      <p v-if="!list.length" class="text-center text-[13px] text-hint py-6">Kategoriyalar yo'q</p>
    </div>
    <p class="text-xs text-hint mt-3 ml-1">💡 Kategoriyani o'chirish eski amallarga ta'sir qilmaydi.</p>
  </BottomSheet>
</template>

<script setup>
import { ref, computed, nextTick } from 'vue';
import BottomSheet from '../ui/BottomSheet.vue';
import Segmented from '../ui/Segmented.vue';
import { api } from '../../services/api';
import { telegram } from '../../services/telegram';
import { state, toast, toastError, loadFinanceCategories } from '../../store';
import { catIcon } from '../../utils/format';

defineProps({ open: Boolean });
defineEmits(['close', 'closed']);

const type = ref('expense');
const newName = ref('');
const editing = ref(null);
const editName = ref('');
const busy = ref(false);

const list = computed(() => state.financeCategories.filter((c) => c.type === type.value));

async function add() {
  const name = newName.value.trim();
  if (!name || busy.value) return;
  busy.value = true;
  try {
    await api.createFinanceCategory(type.value, name);
    newName.value = '';
    await loadFinanceCategories();
    telegram.haptic.notification('success');
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = false;
  }
}

function startEdit(c) {
  editing.value = c.id;
  editName.value = c.name;
  nextTick(() => document.querySelector('.sheet-edit-input')?.focus());
}

async function rename(c) {
  if (editing.value !== c.id) return;
  const name = editName.value.trim();
  editing.value = null;
  if (!name || name === c.name) return;
  try {
    await api.renameFinanceCategory(c.id, name);
    await loadFinanceCategories();
    toast('Nomi o\'zgartirildi ✓');
  } catch (e) {
    toastError(e);
  }
}

async function remove(c) {
  const ok = await telegram.confirm(`"${c.name}" kategoriyasi o'chirilsinmi?`);
  if (!ok) return;
  try {
    await api.deleteFinanceCategory(c.id);
    await loadFinanceCategories();
    telegram.haptic.notification('warning');
    toast("Kategoriya o'chirildi");
  } catch (e) {
    toastError(e);
  }
}
</script>
