# 🚀 Telegram Mini App (TMA) Integratsiyasi: Yo'l Xaritasi va Ishlar Ro'yxati

Ushbu hujjat **Multiple-Service Bot** ga Telegram Mini App qo'shish bo'yicha barcha vazifalar, arxitektura va bosqichma-bosqich ishlarni o'z ichiga oladi.

---

## 📌 Loyiha Arxitekturasi va Gibrid Model

- **Bot (aiogram 3)**: Ovozli xabarlar (Whisper AI), tezkor xabarlar (`35000 tushlik`, `100$`) va eslatma push bildirishnomalari uchun javob beradi.
- **Mini App (Frontend)**: Asosiy vizual boshqaruv markazi — Dashboard, Moliya tahliliy grafiklari, Hamyonlar, Parollar seyfi (PIN va qidiruv bilan), Taqvimli eslatmalar, Valyuta konvertori.
- **Backend (FastAPI)**: Mavjud SQLAlchemy 2.0 ma'lumotlar bazasi va modellaridan foydalanib, xavfsiz REST API taqdim etadi. Autentifikatsiya Telegram `initData` (HMAC-SHA256) orqali amalga oshiriladi.

---

## 📋 Qadam-baqadam Ishlar Ro'yxati (Checklist)

### 🔹 1-Bosqich: Backend API va Autentifikatsiya (FastAPI)
- [x] `requirements.txt` ga `fastapi`, `uvicorn[standard]` qo'shish va sozlash.
- [x] `config/settings.py` ga Mini App sozlamalarini (`MINI_APP_URL`, `API_HOST`, `API_PORT`) kiritish.
- [x] `core/api/` papkasini tashkil qilish:
  - [x] `auth.py`: Telegram `initData` orqali HMAC-SHA256 xavfsiz validatsiya va foydalanuvchini aniqlash.
  - [x] `routers/dashboard.py`: Umumiy holat (balanslar, bugungi eslatmalar, valyutalar, so'nggi amallar).
  - [x] `routers/finance.py`: Hamyonlar, kategoriyalar, tranzaksiyalar (CRUD) va tahliliy hisobotlar.
  - [x] `routers/vault.py`: PIN tekshirish (rate-limit bilan), kategoriyalar, akkauntlar, parollarni AES-256 bilan shifrlash/ochish.
  - [x] `routers/reminders.py`: Faol va bajarilgan eslatmalar ro'yxati, yangi qo'shish, statusni o'zgartirish, snooze.
  - [x] `routers/currency.py`: CBU jonli kurslari va hisoblash konvertori.
- [x] `main.py` da Bot va API serverini asinxron birgalikda ishga tushirish mexanizmini joriy qilish.

### 🔹 2-Bosqich: Frontend Mini App (SPA) Tuzilishi
- [x] `webapp/` jildida Vite + Vue 3 + Tailwind CSS loyihasini initsializatsiya qilish.
- [x] Telegram WebApp SDK (`Telegram.WebApp`) sozlash va ranglar mavzusini (Light/Dark theme params) ulash.
- [x] Navigatsiya tizimi: Pastki panel (Bottom Navigation) orqali 5 ta asosiy bo'limga tezkor o'tish:
  1. 🏠 **Dashboard**
  2. 💰 **Moliya**
  3. 🔐 **Seyf**
  4. 📝 **Eslatmalar**
  5. 💱 **Valyuta**
- [x] Telegram UX imkoniyatlari: Haptic feedback (tebranish), Telegram BackButton, ma'lumot kiritishda tasodifiy yopilishdan himoya (`enableClosingConfirmation`).

### 🔹 3-Bosqich: Har bir Xizmat Sahifalari (UI/UX)
- [x] **Moliya Moduli**:
  - [x] Hamyonlar kartalari (balans ko'rsatkichlari).
  - [x] Xarajatlar doiraviy grafigi (Donut chart).
  - [x] Yangi kirim/chiqim qo'shish modal oynasi (raqamli klaviatura bilan).
  - [x] Tranzaksiyalar ro'yxati va filtrlash (kunlik, haftalik, oylik).
- [x] **Parollar Seyfi Moduli**:
  - [x] Xavfsiz PIN kiritish ekrani (numpad).
  - [x] Jonli qidiruv (search bar) va kategoriyalar filtri.
  - [x] Akkaunt kartasi: 1-bosishda nusxalash, parolni ko'rish/yashirish (👁).
  - [x] Yangi parol qo'shish va kuchli parol generatori.
- [x] **Eslatmalar Moduli**:
  - [x] Taqvim va sana/vaqt tanlagich (HTML5 datetime picker).
  - [x] Faol va bajarilgan eslatmalar ro'yxati (checkbox bilan).
  - [x] Takrorlanish sozlamalari (har kuni, har hafta, har oy).
- [x] **Valyuta Moduli**:
  - [x] CBU rasmiy kurslari ro'yxati (o'zgarish dinamikasi bilan).
  - [x] Ikki tomonlama jonli konvertor (Swap ⇄ tugmasi bilan).

### 🔹 4-Bosqich: Bot bilan To'liq Integratsiya va Sinov
- [x] Botning ReplyKeyboard klaviaturasiga `📱 Ilovani ochish` (WebApp) tugmasini qo'shish.
- [x] Asosiy va Inline menyularda WebApp tugmasini dinamik ulash.
- [x] Mahalliy va server muhitlarida sinovdan o'tkazish.

---

## 🔍 Qayta Tekshiruv Natijasi (Audit)
Barcha muhim omillar tekshirildi:
- ✅ **Asia/Tashkent (UTC+5)** vaqt mintaqasi bot va Mini Appda bir xil ishlashi;
- ✅ **AES-256 (Fernet)** shifrlash va PIN-kod xavfsizligi saqlanishi;
- ✅ **Baza ma'lumotlari birligi**: Botdagi ovozli buyruqlar ham, Mini Appdagi amallar ham yagona bazada zudlik bilan aks etishi;
- ✅ **Yengil va mustaqil ishlash**: Mini App statik fayllarini to'g'ridan-to'g'ri FastAPI o'zi tarqatishi mumkin.
