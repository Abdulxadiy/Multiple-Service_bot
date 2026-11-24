# 🚀 Serverga Joylash va Mini Appni Ishga Tushirish Qo'llanmasi

Ushbu qo'llanma yordamida siz **hech qanday domen sotib olmasdan** va ortiqcha xarajatlarsiz Telegram Bot va Mini Appingizni **24/7 rejimda ishlaydigan bepul bulutli serverga (Render / Koyeb)** bir necha daqiqada joylashingiz mumkin.

---

## 💡 Nima uchun Domen Sotib Olish Shart Emas?

Telegram Mini App (TMA) — bu bot ichida ochiladigan ichki web-sahifa. Telegram qoidalariga ko'ra u faqat bitta talabga ega: **havola xavfsiz `https://` (SSL) bilan ochilishi kerak**.

Render va Koyeb kabi zamonaviy bulutli serverlar loyihangizga avtomatik ravishda **bepul, doimiy va xavfsiz HTTPS subdomen** (masalan: `https://multiple-service-bot-xxxx.onrender.com`) beradi. Shuning uchun domen sotib olishga mutlaqo hojat yo'q!

---

## 🌟 1-Usul: Render.com orqali Bepul Serverga Joylash (Tavsiya etiladi)

Loyihada allaqachon tayyor [`render.yaml`](render.yaml) Blueprint fayli mavjud. Bu butun serverni 1 ta tugma bilan avtomatik ko'tarish imkonini beradi.

### 1-Qadam: GitHub ga o'zgarishlarni yuklash
Agar kodingizni GitHub dagi repozitoriyangizga push qilmagan bo'lsangiz:
```bash
git push origin main
```

### 2-Qadam: Render.com da hisob ochish
1. [Render.com](https://render.com) saytiga kiring va GitHub akkauntingiz orqali kiring (Sign in with GitHub).
2. Render boshqaruv panelida yuqori o'ng burchakdagi **"New +"** tugmasini bosing va **"Blueprint"** bo'limini tanlang.
3. GitHub ro'yxatidan o'zingizning `Multiple-Service_bot` repozitoriyangizni tanlang (`Connect`).

### 3-Qadam: Sozlamalarni kiritish va ishga tushirish
Render loyihadagi `render.yaml` faylini avtomatik o'qiydi:
1. Sizdan faqat **`BOT_TOKEN`** (Telegram BotFather dan olingan tokeningiz) ni kiritishni so'raydi.
2. Tokenni kiritgach, **"Apply"** tugmasini bosing.
3. Render quyidagilarni o'zi avtomatik bajaradi:
   - ✅ Bepul PostgreSQL ma'lumotlar bazasini yaratadi.
   - ✅ Docker orqali audio (FFmpeg) va Python muhitini o'rnatadi.
   - ✅ Bepul HTTPS domen (`https://multiple-service-bot-xxxx.onrender.com`) beradi.
   - ✅ Botimiz `render.yaml` orqali ushbu HTTPS manzilni avtomatik ravishda `MINI_APP_URL` sifatida taniydi.
   - ✅ O'rnatilgan `keep_alive_worker` xizmati tufayli server hech qachon uxlab qolmaydi (24/7 faol turadi).

---

## ⚡️ 2-Usul: O'z Kompyuteringizda Bepul Tunnel Bilan Ishlatish

Agar serverga joylashdan oldin o'z kompyuteringizda telefoningiz orqali sinab ko'rmoqchi bo'lsangiz:

Loyihada yaratilgan maxsus buyruqni bering:
```bash
python scripts/run_with_tunnel.py
```

Ushbu skript:
1. Bir necha soniyada bepul xavfsiz HTTPS havola (`https://xxxx.loca.lt`) yaratadi.
2. Ushbu havolani botingizga avtomatik biriktiradi.
3. Botni ishga tushiradi. Telefoningizdan Telegram botingizga kirsangiz, `📱 Mini Appni ochish` tugmasi darhol ochiladi va ishlaydi!

---

## 📱 3-Qadam: Telegramda Pastki Menu Tugmasini Sozlash

Serveringiz (yoki tunnel) ishga tushgach, Mini App Telegramingizda eng qulay ko'rinishda (pastki doimiy tugma) ochilishi uchun:

1. Telegramda [@BotFather](https://t.me/BotFather) botiga kiring.
2. `/mybots` buyrug'ini yuboring va o'z botingizni tanlang.
3. **Bot Settings** ➡️ **Menu Button** ➡️ **Configure menu button** bo'limiga kiring.
4. Render sizga bergan HTTPS manzilni (yoki tunnel havolasini) yuboring:
   `https://multiple-service-bot-xxxx.onrender.com`
5. Tugma nomini yuboring (masalan: `📱 Ilova` yoki `🚀 Mini App`).

Tayyor! Endi barcha foydalanuvchilar botingizga kirganda chatning pastki chap qismida chiroyli `📱 Ilova` tugmasi paydo bo'ladi va bosilganda barcha 4 ta xizmat (Moliya, Seyf, Eslatmalar, Valyuta) bir zumda ochiladi!
