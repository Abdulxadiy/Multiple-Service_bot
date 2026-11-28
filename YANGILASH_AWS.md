# AWS serverdagi botni yangilash yo'riqnomasi

Bu yo'riqnoma xavfsizlik va xato tuzatishlaridan keyin AWS EC2 serveridagi ishlab turgan botni yangilash uchun.
Barcha qadamlar qaytariladigan: avval zaxira olinadi, muammo bo'lsa eski versiyaga qaytish mumkin.

## Eng oson yo'l: bitta buyruq

Serverga SSH orqali kiring va quyidagini ishga tushiring. Skript zaxira oladi, yangi kodni o'rnatadi,
botni avtomatik qayta ishga tushadigan qilib sozlaydi va tekshiradi:

```bash
curl -fsSL https://raw.githubusercontent.com/Abdulxadiy/Multiple-Service_bot/main/scripts/deploy_aws.sh | bash
```

Keyin (Docker bo'lsa) Mini App, HTTPS tunnel va kunlik zaxirani yoqish uchun:

```bash
curl -fsSL https://raw.githubusercontent.com/Abdulxadiy/Multiple-Service_bot/main/scripts/server_setup.sh | bash
```

Quyidagi qo'lda bajariladigan qadamlar skript nima qilishini batafsil tushuntiradi.

## 0. Muhim qoidalar

- **`ENCRYPTION_KEY` ni (yoki `.secret_key` faylini) o'zgartirmang.** U o'zgarsa, seyfdagi barcha parollar ochilmay qoladi.
- `BOT_TOKEN` va `GROQ_API_KEY` o'zgarmaydi, ular avvalgidek qoladi.
- `.env` da **`ENVIRONMENT=production`** bo'lishi shart. `development` bo'lsa, API'da test rejimi
  (initData'siz kirish) yoqiladi va Mini App himoyasiz qoladi.
- Python **3.10 yoki undan yangi** versiya kerak (`python3 --version`). Docker obrazida 3.11 bor.

## 1. Zaxira olish

```bash
cd ~/Multiple-Service_bot            # bot papkangiz
mkdir -p ~/bot_backup_$(date +%F)
cp -a bot.db .env .secret_key ~/bot_backup_$(date +%F)/ 2>/dev/null
tar czf ~/bot_code_$(date +%F).tgz --exclude=webapp/node_modules .
```

PostgreSQL ishlatsangiz: `pg_dump "$DATABASE_URL" > ~/bot_backup_$(date +%F)/db.sql`

## 2. Yangi kodni serverga ko'chirish

Kompyuteringizdan (bot.db, .env va .secret_key ko'chirilmaydi):

```bash
rsync -av --exclude bot.db --exclude .env --exclude .secret_key --exclude '__pycache__' \
  -e "ssh -i ~/D/Codes/aws_keys/telegram_bot.pem" \
  ./Multiple-Service_bot/ ec2-user@13.221.119.103:~/Multiple-Service_bot/
```

`webapp/dist` tayyor holda yig'ilgan, serverda `npm` kerak emas (Docker o'zi yig'adi).

## 3a. Docker bilan ishlasa

```bash
cd ~/Multiple-Service_bot
# docker-compose endi POSTGRES_PASSWORD ni .env dan talab qiladi (standart parol olib tashlandi).
# Agar avval standart parol bilan ishlagan bo'lsa, .env ga o'sha eski parolni yozing:
#   POSTGRES_PASSWORD=...
# 8080 port endi faqat 127.0.0.1 da ochiladi. Tashqaridan to'g'ridan-to'g'ri kerak bo'lsa: API_BIND=0.0.0.0
docker compose build bot
docker compose up -d
docker compose logs -f bot
```

## 3b. Docker'siz (systemd / screen / nohup) ishlasa

```bash
cd ~/Multiple-Service_bot
source venv/bin/activate            # virtual muhit bo'lsa
pip install -r requirements.txt
sudo systemctl restart <bot-servis-nomi>     # yoki eski jarayonni to'xtatib: python main.py
journalctl -u <bot-servis-nomi> -f
```

## 4. Birinchi ishga tushishda nima bo'ladi

- Baza avtomatik yangilanadi (Alembic): mavjud jadvallar o'zgarmaydi, faqat ikkita yangi jadval
  (`pin_lockouts`, `vault_sessions`) qo'shiladi. Ma'lumotlar o'chmaydi.
- Logda `Mini App API serveri ishga tushdi` yozuvi chiqishi kerak, xato (Traceback) bo'lmasligi kerak.
- `ENCRYPTION_KEY` topilmasa, bot productionda **ishga tushmaydi** (yangi kalit yaratib, eski
  parollarni yo'qotmaslik uchun). Kalit `.env` da yoki `.secret_key` faylida bo'lishi kerak.

## 5. Tekshirish

1. Botga `/start` yozing, menyu chiqishi kerak.
2. `35000 tushlik` deb yozing, xarajat qo'shilishi kerak. `100 usd` deb yozing, valyuta hisoblanishi kerak.
3. Seyfda bitta parolni oching (PIN so'raladi).
4. Mini App'ni oching: Seyf bo'limida PIN kiritib, «Ochish» tugmasini bosing.
5. `curl -s http://127.0.0.1:8080/api/health` qilib, `"status": "ok"` javobini ko'ring.

## 6. Muammo bo'lsa, ortga qaytish

```bash
cd ~ && rm -rf Multiple-Service_bot_new && mv Multiple-Service_bot Multiple-Service_bot_new
mkdir Multiple-Service_bot && tar xzf ~/bot_code_<sana>.tgz -C Multiple-Service_bot
cp -a ~/bot_backup_<sana>/bot.db Multiple-Service_bot/
# so'ng botni qayta ishga tushiring
```

Yangi jadvallar eski kodga xalaqit bermaydi, shuning uchun bazani qaytarish shart emas.

## 7. Foydalanuvchi uchun o'zgargan narsalar

- Seyf PIN-kodi endi 4–20 belgi bo'lishi mumkin. `1234`, `0000` kabi oddiy PIN'lar qabul qilinmaydi
  (eski PIN'ingiz ishlashda davom etadi).
- 5 marta noto'g'ri PIN kiritilsa, seyf 10 daqiqaga bloklanadi (bot va Mini App uchun umumiy).
- Mini App'da seyf 15 daqiqadan keyin avtomatik qulflanadi, ochilgan parol 30 soniyada yashiriladi.
- «Login/parol orqali tiklash» olib tashlandi (xavfsiz emas edi). PIN'ni faqat tiklash kodi bilan tiklash mumkin.
  Tiklash kodi ishlatilgandan keyin yangisi beriladi.
- Hamyon o'chirilganda uning tranzaksiyalari tarixda qoladi.
- `/cancel` buyrug'i har qanday jarayonni bekor qiladi.

## 8. Testlar (ixtiyoriy)

```bash
pip install -r requirements-dev.txt
python -m pytest -q tests
```
