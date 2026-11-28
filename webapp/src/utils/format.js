// Formatlash va kichik yordamchilar

export function money(n) {
  const v = Math.round(Number(n) || 0);
  return v.toLocaleString('ru-RU').replace(/,/g, ' ');
}

export function moneyShort(n) {
  const v = Math.abs(Number(n) || 0);
  const sign = n < 0 ? '−' : '';
  if (v >= 1e9) return `${sign}${trim(v / 1e9)} mlrd`;
  if (v >= 1e6) return `${sign}${trim(v / 1e6)} mln`;
  if (v >= 1e4) return `${sign}${trim(v / 1e3)} ming`;
  return `${sign}${money(v)}`;
}

function trim(x) {
  return (Math.round(x * 100) / 100).toString().replace('.', ',');
}

const MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];
const WEEKDAYS = ['Yakshanba', 'Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba'];

export function todayLabel(d = new Date()) {
  return `${WEEKDAYS[d.getDay()]}, ${d.getDate()}-${MONTHS[d.getMonth()]}`;
}

function startOfDay(d) {
  const x = new Date(d);
  x.setHours(0, 0, 0, 0);
  return x;
}

// "Bugun", "Ertaga", "Kecha" yoki "3-dekabr"
export function dayLabel(date) {
  const d = new Date(date);
  if (Number.isNaN(d.getTime())) return '';
  const diff = Math.round((startOfDay(d) - startOfDay(new Date())) / 86400000);
  if (diff === 0) return 'Bugun';
  if (diff === 1) return 'Ertaga';
  if (diff === -1) return 'Kecha';
  const year = d.getFullYear() !== new Date().getFullYear() ? ` ${d.getFullYear()}` : '';
  return `${d.getDate()}-${MONTHS[d.getMonth()]}${year}`;
}

export function hhmm(date) {
  const d = new Date(date);
  if (Number.isNaN(d.getTime())) return '';
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

// "2 soatdan keyin", "15 daqiqa oldin"
export function relative(date) {
  const d = new Date(date);
  if (Number.isNaN(d.getTime())) return '';
  const mins = Math.round((d - Date.now()) / 60000);
  const abs = Math.abs(mins);
  let txt;
  if (abs < 1) return 'hozir';
  if (abs < 60) txt = `${abs} daqiqa`;
  else if (abs < 60 * 24) txt = `${Math.round(abs / 60)} soat`;
  else txt = `${Math.round(abs / 1440)} kun`;
  return mins > 0 ? `${txt}dan keyin` : `${txt} oldin`;
}

// Bir xil kun bo'yicha guruhlash: [{ label, items }]
export function groupByDay(items, getDate) {
  const groups = [];
  let current = null;
  for (const it of items) {
    const label = dayLabel(getDate(it));
    if (!current || current.label !== label) {
      current = { label, items: [] };
      groups.push(current);
    }
    current.items.push(it);
  }
  return groups;
}

// ---- Kategoriya va xizmatlar uchun belgilar ----
const CATEGORY_ICONS = [
  [/oziq|ovqat|bozor|mahsulot|korzinka|market/i, '🛒'],
  [/tushlik|kafe|restoran|fast|ovqatlan|choy|qahva/i, '🍽'],
  [/transport|taksi|taxi|yandex|avtobus|metro|benzin|yoqilg|mashina/i, '🚕'],
  [/kommunal|gaz|svet|elektr|suv|internet|aloqa|telefon|uy/i, '🏠'],
  [/kiyim|poyabzal/i, '👕'],
  [/salomat|dori|apteka|shifo|kasal|doktor/i, '💊'],
  [/sovg|tug'ilgan|bayram/i, '🎁'],
  [/ta'lim|talim|kurs|kitob|o'qish|maktab/i, '📚'],
  [/ko'ngil|kino|o'yin|sayohat|dam/i, '🎉'],
  [/oylik|maosh|ish haqi|ish/i, '💼'],
  [/biznes|savdo|daromad|foyda/i, '📈'],
  [/qarz|kredit|bank/i, '🏦'],
  [/bonus|mukofot|keshbek|cashback/i, '🎉'],
  [/jamg'arma|omonat/i, '🐷'],
  [/sport|zal/i, '🏋️'],
  [/bola|farzand/i, '🧸']
];

export function catIcon(name = '', type = 'expense') {
  for (const [re, icon] of CATEGORY_ICONS) if (re.test(name)) return icon;
  return type === 'income' ? '💰' : '💸';
}

export const CHART_COLORS = ['#3b82f6', '#f59e0b', '#e5484d', '#10b981', '#8b5cf6', '#06b6d4', '#ec4899', '#94a3b8'];

const WALLET_GRADIENTS = [
  'linear-gradient(135deg,#2563eb,#7c3aed)',
  'linear-gradient(135deg,#059669,#14b8a6)',
  'linear-gradient(135deg,#f59e0b,#ef4444)',
  'linear-gradient(135deg,#0ea5e9,#6366f1)',
  'linear-gradient(135deg,#db2777,#9333ea)',
  'linear-gradient(135deg,#475569,#0f172a)'
];

export function walletGradient(index) {
  return WALLET_GRADIENTS[index % WALLET_GRADIENTS.length];
}

const SERVICE_ICONS = [
  [/telegram/i, '✈️', '#0ea5e926'],
  [/gmail|google|mail|pochta/i, '📧', '#ef444426'],
  [/click|payme|uzum|bank|kapital|hamkor|ipak|anor|tbc/i, '🏦', '#22c55e26'],
  [/instagram|insta/i, '📸', '#ec489926'],
  [/facebook|meta/i, '📘', '#3b82f626'],
  [/github|gitlab|code/i, '💻', '#64748b26'],
  [/youtube/i, '▶️', '#ef444426'],
  [/apple|icloud/i, '🍎', '#94a3b826'],
  [/wifi|router/i, '📶', '#8b5cf626'],
  [/steam|game|o'yin|playstation|xbox/i, '🎮', '#8b5cf626'],
  [/aws|server|ssh|vps|cloud/i, '🖥', '#6366f126']
];

export function serviceIcon(title = '') {
  for (const [re, icon, bg] of SERVICE_ICONS) if (re.test(title)) return { icon, bg };
  const letter = (title.trim()[0] || '?').toUpperCase();
  return { letter, bg: '' };
}

export const REPEAT_LABELS = {
  none: 'Bir martalik',
  daily: 'Har kuni',
  weekly: 'Har hafta',
  monthly: 'Har oy'
};

export function reminderTitle(r) {
  if (r.text) return r.text;
  if (r.media_type === 'voice') return '🎙 Ovozli eslatma';
  if (r.media_type === 'photo') return '📷 Rasmli eslatma';
  return 'Eslatma';
}

// datetime-local qiymati uchun "YYYY-MM-DDTHH:MM"
export function toLocalInput(date) {
  const d = new Date(date);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

// datetime-local qiymatiga qurilmaning vaqt mintaqasini qo'shadi
export function withOffset(local) {
  const d = new Date(local);
  if (!local || Number.isNaN(d.getTime())) return local;
  const off = -d.getTimezoneOffset();
  const sign = off >= 0 ? '+' : '-';
  const abs = Math.abs(off);
  const pad = (n) => String(n).padStart(2, '0');
  const base = local.length === 16 ? `${local}:00` : local.slice(0, 19);
  return `${base}${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`;
}

export async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (e) {}
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try {
    ok = document.execCommand('copy');
  } catch (e) {}
  document.body.removeChild(ta);
  return ok;
}
