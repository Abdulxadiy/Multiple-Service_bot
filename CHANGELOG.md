# O'zgarishlar tarixi (Changelog)
Format: [Semantic Versioning](https://semver.org/lang/uz/).

## v3.12.0 — Mini App: yangi dizayn va yetishmagan funksiyalar (2026-11-28)
- Yangi dizayn: gradientli balans kartasi, kategoriyalar diagrammasi, kunlar bo'yicha guruhlangan ro'yxatlar
- Tungi rejim tuzatildi: Mini App Telegram mavzusiga (kunduzgi/tungi) ergashadi, sarlavha rangi ham mos
- Oynalar pastdan chiqadi (bottom sheet, pastga surib yopiladi), "Saqlash" Telegram'ning pastki tugmasida
- Animatsiyalar: bo'limlar o'tishi, balans sanab chiqishi, ro'yxatlar, skelet yuklash, haptic
- Surib tahrirlash/o'chirish va 4,5 soniyalik "Qaytarish", pastga tortib yangilash, balansni yashirish
- Yangi: hamyonni tahrirlash/o'chirish, moliya kategoriyalari (qo'shish, nomini o'zgartirish, o'chirish), davr bo'yicha hisobot
- Yangi: eslatmani tahrirlash, bajarilganlar tarixi va uni tozalash, rasmli eslatma rasmi, +15 daqiqa
- Yangi: PIN-kodni o'zgartirish, yangi tiklash kodi, parol kategoriyalarini o'chirish, parol kuchi ko'rsatkichi, avtomatik qulflanish taymeri
- Tezlik: oldingi ma'lumot keshdan darhol ko'rinadi, kam ishlatiladigan bo'limlar kerak bo'lganda yuklanadi, statik fayllar 1 yil keshlanadi va gzip bilan siqiladi
- API: `PUT /finance/categories/{id}`, `GET /finance/overview?period=`, `PUT /reminders/{id}`, `DELETE /reminders/history`, `GET /reminders/{id}/photo`, `POST /vault/new-recovery-code`

## v3.11.1 — Tuzatish (2026-11-28)
- `deploy_aws.sh` Docker rejimida muvaffaqiyatli tugaganda ham xato kodi (1) qaytarardi, shu sabab `&&` bilan keyingi buyruq ishlamasdi

## v3.11.0 — Mini App Telegram ichida (2026-11-28)
- Bot ishga tushganda chat menyu tugmasini Mini App'ga avtomatik ulaydi (BotFather shart emas)
- `server_setup.sh`: doimiy HTTPS manzil (Caddy + Let's Encrypt, domensiz sslip.io yoki o'z domeningiz); Cloudflare tunnel `--tunnel` bilan

## v3.10.0 — Serverni yakuniy sozlash (2026-11-28)
- `scripts/server_setup.sh`: 8080 portni yopadi, Cloudflare HTTPS tunnel va MINI_APP_URL ni avtomatik sozlaydi
- Server qayta yoqilganda tunnel manzili avtomatik yangilanadi
- PostgreSQL bazasining kunlik zaxirasi (14 kun)

## v3.9.1 — AWS deploy skripti (2026-11-28)
- `scripts/deploy_aws.sh`: zaxira, yangilash, systemd/Docker, kunlik zaxira va tekshiruv bitta buyruqda

## v3.9.0 — Deploy, testlar va hujjatlar (2026-11-28)
- Ko'p bosqichli Dockerfile, docker-compose xavfsizroq sozlamalar
- SQLite'dan PostgreSQL'ga barcha jadvallarni ko'chirish skripti
- 45 ta avtomatik test
- AWS'da yangilash yo'riqnomasi (YANGILASH_AWS.md)

## v3.8.0 — Telegram Mini App (2026-11-28)
- 5-20 belgili PIN'lar ishlaydi, PIN o'rnatish va tiklash oqimlari
- Seyf 15 daqiqada avtomatik qulflanadi, ochilgan parol 30 soniyada yashiriladi
- Formalar tekshiruvi, vaqt mintaqasi, xatolik xabarlari
- Taxminiy valyuta kurslari haqida ogohlantirish

## v3.7.0 — Valyuta va bot yadrosi (2026-11-28)
- CBU ishlamasa taxminiy kurslar ogohlantirish bilan ko'rsatiladi
- /cancel buyrug'i qo'shildi
- Bot faqat shaxsiy chatlarda ishlaydi
- Ixtiyoriy Redis FSM saqlash, to'g'ri to'xtatish (graceful shutdown)

## v3.6.0 — Eslatmalar (2026-11-28)
- Takrorlanuvchi eslatmalar o'tib ketgan vaqtlar uchun spam yubormaydi, oylar kalendar bo'yicha
- Doimiy Telegram xatolarida cheksiz qayta urinish to'xtatildi
- Ovozli xabarlar uchun uzunlik va hajm cheklovi
- Vaqt mintaqasi to'g'ri hisoblanadi

## v3.5.0 — Moliya moduli (2026-11-28)
- Hamyon balanslari atomik yangilanadi (yo'qolgan yangilanishlar yo'q)
- Hamyon o'chirilganda tranzaksiyalar tarixi saqlanadi
- '100 usd' kabi xabarlar endi xarajat sifatida yozilmaydi
- Boshqa foydalanuvchi hamyoniga yozish imkoni yopildi

## v3.4.0 — Parollar seyfi xavfsizligi (2026-11-28)
- PIN-kod brute-force himoyasi bazada saqlanadi (bot va Mini App uchun umumiy)
- PIN'ni o'zgartirish va yangi tiklash kodi olish uchun joriy PIN talab qilinadi
- Mini App seyfi qisqa muddatli sessiya tokeni bilan himoyalangan
- Boshqa foydalanuvchi kategoriyasiga yozish (IDOR) yopildi
- Barcha API so'rovlarida uzunlik va qiymat cheklovlari

## v3.3.0 — Ma'lumotlar bazasi migratsiyalari (2026-11-28)
- Alembic migratsiyalari bot ishga tushganda avtomatik bajariladi, mavjud baza avtomatik belgilanadi
- SQLite'da FOREIGN KEY yoqildi
- Barcha vaqtlar UTC bilan bir xil saqlanadi
- Yangi jadvallar: pin_lockouts, vault_sessions

## v3.2.1 — Shoshilinch xavfsizlik tuzatishlari (2026-11-28)
- Mini App orqali serverdagi fayllarni (.env, bot.db, .secret_key) o'qish zaifligi yopildi
- Telegram initData tekshiruvi kuchaytirildi, dev-rejim productionda o'chirildi
- GROQ_API_KEY sozlamasi qo'shildi (ovozli funksiyalar qayta ishlaydi)
- Telegram HTML xabarlari uchun escape yordamchilari

## v3.2.0
- Bulutli deploy (Render, Koyeb, Cloudflare tunnel) va Telegram Mini App.
