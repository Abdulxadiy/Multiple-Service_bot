<template>
  <div class="space-y-4 pb-20">
    <!-- User Header -->
    <div class="flex items-center justify-between pt-2">
      <div>
        <p class="text-xs text-tg-hint">Salom, xush kelibsiz 👋</p>
        <h2 class="text-xl font-bold text-tg-text">
          {{ data?.user?.username ? `@${data.user.username}` : 'Foydalanuvchi' }}
        </h2>
      </div>
      <div class="w-10 h-10 rounded-full bg-blue-100 dark:bg-blue-900/40 text-blue-600 dark:text-blue-400 flex items-center justify-center font-bold text-sm">
        🤖
      </div>
    </div>

    <!-- Balance Hero Card -->
    <div class="p-6 rounded-3xl bg-gradient-to-br from-blue-600 via-indigo-600 to-purple-700 text-white shadow-xl shadow-blue-500/15">
      <div class="flex items-center justify-between mb-1 opacity-80">
        <span class="text-xs font-medium">Umumiy Balans</span>
        <span class="text-xs">💳 {{ data?.finance?.wallets?.length || 0 }} ta hamyon</span>
      </div>
      <div class="text-3xl font-extrabold tracking-tight mb-5">
        {{ formatMoney(data?.finance?.total_balance) }}
      </div>

      <!-- Quick Action Buttons -->
      <div class="grid grid-cols-3 gap-2">
        <button
          @click="$emit('open-tx', 'income')"
          class="py-2.5 px-3 bg-white/20 hover:bg-white/30 backdrop-blur-md rounded-2xl text-xs font-bold flex items-center justify-center gap-1.5 active:scale-95 transition-all"
        >
          <span>🟢</span> Kirim
        </button>
        <button
          @click="$emit('open-tx', 'expense')"
          class="py-2.5 px-3 bg-white/20 hover:bg-white/30 backdrop-blur-md rounded-2xl text-xs font-bold flex items-center justify-center gap-1.5 active:scale-95 transition-all"
        >
          <span>🔴</span> Chiqim
        </button>
        <button
          @click="$emit('open-reminder')"
          class="py-2.5 px-3 bg-white/20 hover:bg-white/30 backdrop-blur-md rounded-2xl text-xs font-bold flex items-center justify-center gap-1.5 active:scale-95 transition-all"
        >
          <span>🔔</span> Eslatma
        </button>
      </div>
    </div>

    <!-- Monthly In/Out Overview -->
    <div class="grid grid-cols-2 gap-3">
      <div class="p-4 rounded-2xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800">
        <p class="text-[11px] text-tg-hint font-medium mb-1">Shu oy daromad</p>
        <p class="text-base font-bold text-green-500">
          +{{ formatMoney(data?.finance?.month_income) }}
        </p>
      </div>
      <div class="p-4 rounded-2xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800">
        <p class="text-[11px] text-tg-hint font-medium mb-1">Shu oy xarajat</p>
        <p class="text-base font-bold text-red-500">
          -{{ formatMoney(data?.finance?.month_expense) }}
        </p>
      </div>
    </div>

    <!-- Live CBU Currency Ticker -->
    <div class="p-4 rounded-2xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800">
      <div class="flex items-center justify-between mb-3">
        <h4 class="text-xs font-bold text-tg-text uppercase tracking-wider flex items-center gap-1.5">
          <span>💱</span> CBU Valyuta Kurslari
        </h4>
        <button @click="$emit('switch-tab', 'currency')" class="text-xs text-tg-link hover:underline font-medium">
          Kalkulyator ➔
        </button>
      </div>
      <div class="grid grid-cols-3 gap-2">
        <div
          v-for="rate in data?.top_currency_rates"
          :key="rate.ccy"
          class="p-2.5 rounded-xl bg-tg-bg text-center border border-gray-100 dark:border-gray-800"
        >
          <div class="text-xs font-semibold mb-0.5">{{ rate.flag }} {{ rate.ccy }}</div>
          <div class="text-sm font-bold">{{ (rate.rate).toLocaleString() }}</div>
          <div
            class="text-[10px] font-semibold"
            :class="rate.diff >= 0 ? 'text-green-500' : 'text-red-500'"
          >
            {{ rate.diff >= 0 ? `+${rate.diff}` : rate.diff }}
          </div>
        </div>
      </div>
    </div>

    <!-- Today's Reminders -->
    <div class="p-4 rounded-2xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800">
      <div class="flex items-center justify-between mb-3">
        <h4 class="text-xs font-bold text-tg-text uppercase tracking-wider flex items-center gap-1.5">
          <span>📝</span> Bugungi Eslatmalar ({{ data?.today_reminders?.length || 0 }})
        </h4>
        <button @click="$emit('switch-tab', 'reminders')" class="text-xs text-tg-link hover:underline font-medium">
          Barchasi ➔
        </button>
      </div>

      <div v-if="!data?.today_reminders?.length" class="text-center py-4 text-xs text-tg-hint">
        Bugun uchun faol eslatmalar yo'q 🎉
      </div>
      <div v-else class="space-y-2">
        <div
          v-for="rem in data.today_reminders"
          :key="rem.id"
          class="p-3 rounded-xl bg-tg-bg flex items-center justify-between border border-gray-100 dark:border-gray-800"
        >
          <div class="truncate mr-2">
            <p class="text-xs font-bold text-tg-text truncate">
              {{ rem.text || (rem.media_type === 'voice' ? '🎙 Ovozli eslatma' : rem.media_type === 'photo' ? '📷 Rasm eslatma' : 'Eslatma') }}
            </p>
            <p class="text-[10px] text-tg-hint">{{ rem.remind_at_formatted }}</p>
          </div>
          <button
            @click="$emit('complete-reminder', rem.id)"
            class="px-2.5 py-1 text-xs bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400 rounded-lg font-bold whitespace-nowrap active:scale-95"
          >
            ✓ Bajarildi
          </button>
        </div>
      </div>
    </div>

    <!-- Recent Transactions -->
    <div class="p-4 rounded-2xl bg-tg-secondaryBg border border-gray-100 dark:border-gray-800">
      <div class="flex items-center justify-between mb-3">
        <h4 class="text-xs font-bold text-tg-text uppercase tracking-wider flex items-center gap-1.5">
          <span>📜</span> So'nggi Amallar
        </h4>
        <button @click="$emit('switch-tab', 'finance')" class="text-xs text-tg-link hover:underline font-medium">
          Tarix ➔
        </button>
      </div>

      <div v-if="!data?.recent_transactions?.length" class="text-center py-4 text-xs text-tg-hint">
        Hozircha tranzaksiyalar mavjud emas
      </div>
      <div v-else class="space-y-2">
        <div
          v-for="tx in data.recent_transactions"
          :key="tx.id"
          @click="$emit('edit-tx', tx)"
          class="p-3 rounded-xl bg-tg-bg flex items-center justify-between border border-gray-100 dark:border-gray-800 active:scale-[0.99] transition-all cursor-pointer"
        >
          <div class="flex items-center gap-3 truncate">
            <div
              class="w-8 h-8 rounded-xl flex items-center justify-center text-sm font-bold flex-shrink-0"
              :class="tx.type === 'income' ? 'bg-green-100 text-green-600 dark:bg-green-900/30 dark:text-green-400' : 'bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400'"
            >
              {{ tx.type === 'income' ? '↓' : '↑' }}
            </div>
            <div class="truncate">
              <p class="text-xs font-bold text-tg-text truncate">{{ tx.category }}</p>
              <p class="text-[10px] text-tg-hint truncate">{{ tx.wallet_name }} • {{ tx.created_at_formatted }}</p>
            </div>
          </div>
          <div
            class="text-xs font-extrabold whitespace-nowrap ml-2"
            :class="tx.type === 'income' ? 'text-green-500' : 'text-red-500'"
          >
            {{ tx.type === 'income' ? '+' : '-' }}{{ formatMoney(tx.amount) }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  data: Object
});

defineEmits(['switch-tab', 'open-tx', 'edit-tx', 'open-reminder', 'complete-reminder']);

function formatMoney(amount) {
  return `${(amount || 0).toLocaleString('ru-RU')} so'm`;
}
</script>
