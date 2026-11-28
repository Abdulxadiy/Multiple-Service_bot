#!/usr/bin/env bash
# ==============================================================================
# Multiple-Service Bot — AWS EC2 serverda bir buyruq bilan yangilash
#
# Serverga SSH orqali kirgandan keyin:
#   curl -fsSL https://raw.githubusercontent.com/Abdulxadiy/Multiple-Service_bot/main/scripts/deploy_aws.sh | bash
# yoki bot papkasini aniq ko'rsatib:
#   curl -fsSL .../deploy_aws.sh | bash -s -- /home/ec2-user/Multiple-Service_bot
#
# Nima qiladi:
#   1. Bot papkasini va qanday ishlayotganini (Docker / systemd / oddiy jarayon) aniqlaydi
#   2. .env, .secret_key, bot.db va kodning zaxirasini oladi (~/bot_backups/)
#   3. GitHub main dan yangi kodni oladi
#   4. ENVIRONMENT=production ni tekshiradi (BOT_TOKEN, GROQ, ENCRYPTION_KEY ga TEGMAYDI)
#   5. Docker bo'lsa: faqat bot konteynerini qayta yig'adi
#      Docker bo'lmasa: venv + kutubxonalar + systemd xizmati (avtomatik qayta ishga tushadi)
#   6. Har kuni 03:30 da bot.db zaxirasi (SQLite bo'lsa)
#   7. Health va xavfsizlik tekshiruvi; muammo bo'lsa ortga qaytarish buyrug'ini ko'rsatadi
# ==============================================================================
set -euo pipefail

REPO_URL="https://github.com/Abdulxadiy/Multiple-Service_bot.git"
SERVICE="multiple-bot"
TS="$(date +%Y%m%d_%H%M%S)"
BACKUP_ROOT="$HOME/bot_backups"
BACKUP="$BACKUP_ROOT/deploy_$TS"

say()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m  ✓ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m  ! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m  ✗ %s\033[0m\n' "$*"; exit 1; }

env_get() { grep -E "^$1=" "$APP/.env" 2>/dev/null | tail -1 | cut -d= -f2- | tr -d '"'"'" || true; }
env_set() {  # env_set KEY VALUE — mavjud bo'lsa almashtiradi, bo'lmasa qo'shadi
  if grep -qE "^$1=" "$APP/.env"; then sed -i "s|^$1=.*|$1=$2|" "$APP/.env"; else printf '%s=%s\n' "$1" "$2" >> "$APP/.env"; fi
}

# ---------------------------------------------------------------- 1. Aniqlash
say "1/7 Bot papkasini aniqlash"
APP="${1:-}"
if [ -z "$APP" ]; then
  # Ishlayotgan jarayondan
  PID="$(pgrep -f 'python[0-9.]* .*(main\.py|run_with_tunnel\.py)' | head -1 || true)"
  [ -n "$PID" ] && APP="$(readlink -f /proc/$PID/cwd 2>/dev/null || true)"
fi
if [ -z "$APP" ] || [ ! -f "$APP/main.py" ]; then
  APP="$(find "$HOME" /opt /srv -maxdepth 4 -path '*/core/tasks/reminder_worker.py' 2>/dev/null \
        | grep -v -E 'bot_backups|_old_' | head -1 | sed 's|/core/tasks/reminder_worker.py||' || true)"
fi
[ -n "$APP" ] && [ -f "$APP/main.py" ] || die "Bot papkasi topilmadi. Yo'lini ko'rsating: bash -s -- /yo'l/papka"
APP="$(readlink -f "$APP")"
ok "Papka: $APP"
[ -f "$APP/.env" ] || die "$APP/.env topilmadi"

MODE="process"
if command -v docker >/dev/null 2>&1 && docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^multiple_bot_app$'; then
  MODE="docker"
fi
if [ "$MODE" != "docker" ] && command -v docker >/dev/null 2>&1; then
  OTHER="$(docker ps --format '{{.Names}}' 2>/dev/null | grep -i -E 'bot|multiple' || true)"
  [ -n "$OTHER" ] && die "Docker'da bot konteyneri bor ($OTHER), lekin nomi kutilganidan boshqa. Ikki bot ishlab qolmasligi uchun to'xtatildi."
fi
EXISTING_UNIT=""
if [ "$MODE" != "docker" ]; then
  for u in $(systemctl list-units --type=service --all --no-legend 2>/dev/null | awk '{print $1}'); do
    wd="$(systemctl show -p WorkingDirectory --value "$u" 2>/dev/null || true)"
    if [ -n "$wd" ] && [ "$(readlink -f "$wd" 2>/dev/null)" = "$APP" ]; then EXISTING_UNIT="$u"; MODE="systemd"; break; fi
  done
fi
ok "Ishlash usuli: $MODE ${EXISTING_UNIT:+($EXISTING_UNIT)}"

ENTRY="main.py"
if pgrep -af 'run_with_tunnel\.py' >/dev/null 2>&1; then ENTRY="scripts/run_with_tunnel.py"; fi
[ -n "$EXISTING_UNIT" ] && systemctl show -p ExecStart --value "$EXISTING_UNIT" | grep -q run_with_tunnel && ENTRY="scripts/run_with_tunnel.py"

DB_URL="$(env_get DATABASE_URL)"
case "$DB_URL" in postgres*) DB_KIND="postgres";; *) DB_KIND="sqlite";; esac
ok "Baza: $DB_KIND"

# Shifrlash kaliti bo'lmasa — to'xtatamiz (aks holda parollar yo'qoladi)
if [ -z "$(env_get ENCRYPTION_KEY)" ] && [ ! -s "$APP/.secret_key" ]; then
  die "ENCRYPTION_KEY ham, .secret_key ham yo'q. Hech narsa o'zgartirilmadi."
fi
ok "Shifrlash kaliti joyida (qiymati ko'rsatilmaydi)"

# ---------------------------------------------------------------- 2. Zaxira
say "2/7 Zaxira: $BACKUP"
mkdir -p "$BACKUP"
for f in .env .secret_key bot.db; do [ -e "$APP/$f" ] && cp -a "$APP/$f" "$BACKUP/"; done
tar czf "$BACKUP/code.tgz" -C "$(dirname "$APP")" --exclude='node_modules' --exclude='venv*' --exclude='.venv' \
    --exclude='__pycache__' "$(basename "$APP")"
if [ "$MODE" = "docker" ] && [ "$DB_KIND" = "postgres" ]; then
  docker exec multiple_bot_db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$BACKUP/db.sql.gz" \
    && ok "PostgreSQL dump olindi" || warn "pg_dump bajarilmadi"
fi
chmod 700 "$BACKUP"
ok "Zaxira tayyor"

# ---------------------------------------------------------------- 3. Kod
say "3/7 Yangi kodni olish (GitHub main)"
if [ -d "$APP/.git" ]; then
  cd "$APP"
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    git stash push -m "deploy_$TS" >/dev/null && warn "Serverdagi lokal o'zgarishlar 'git stash' ga saqlandi (deploy_$TS)"
  fi
  git fetch -q origin main
  git checkout -q main 2>/dev/null || git checkout -q -B main origin/main
  git pull -q --ff-only origin main
else
  NEW="$APP.new_$TS"
  git clone -q "$REPO_URL" "$NEW"
  for f in .env .secret_key bot.db; do [ -e "$APP/$f" ] && cp -a "$APP/$f" "$NEW/"; done
  [ -d "$APP/venv" ] && mv "$APP/venv" "$NEW/venv"
  mv "$APP" "$APP._old_$TS"
  mv "$NEW" "$APP"
  warn "Eski papka: $APP._old_$TS"
fi
cd "$APP"
ok "Versiya: $(cat VERSION 2>/dev/null || echo '?')  ($(git log -1 --format='%h %s'))"

# ---------------------------------------------------------------- 4. Sozlamalar
say "4/7 .env tekshiruvi"
if [ "$(env_get ENVIRONMENT)" != "production" ]; then
  env_set ENVIRONMENT production; warn "ENVIRONMENT=production qilib qo'yildi"
else ok "ENVIRONMENT=production"; fi
if grep -qE '^API_CORS_ORIGINS=\*$' .env; then sed -i '/^API_CORS_ORIGINS=\*$/d' .env; ok "API_CORS_ORIGINS=* olib tashlandi"; fi
chmod 600 .env; [ -f .secret_key ] && chmod 600 .secret_key

# ---------------------------------------------------------------- 5. Ishga tushirish
say "5/7 Botni yangilab ishga tushirish ($MODE)"
if [ "$MODE" = "docker" ]; then
  if [ -z "$(env_get POSTGRES_PASSWORD)" ]; then
    env_set POSTGRES_PASSWORD 'ChangeThisSecureDbPassword2026!'
    warn "POSTGRES_PASSWORD .env ga eski standart qiymat bilan yozildi (baza shu parol bilan yaratilgan)"
  fi
  if docker port multiple_bot_app 2>/dev/null | grep -q '0.0.0.0:8080' && [ -z "$(env_get API_BIND)" ]; then
    env_set API_BIND 0.0.0.0; warn "8080 port avvalgidek tashqariga ochiq qoldirildi (API_BIND=0.0.0.0)"
  fi
  DC="docker compose"; $DC version >/dev/null 2>&1 || DC="docker-compose"
  $DC up -d --build --no-deps bot
else
  PY=""
  for c in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)'; then PY="$(command -v $c)"; break; fi
  done
  if [ -z "$PY" ]; then
    warn "Python 3.10+ topilmadi, python3.11 o'rnatilmoqda"
    sudo dnf install -y python3.11 python3.11-pip >/dev/null || sudo yum install -y python3.11 >/dev/null
    PY="$(command -v python3.11)" || die "python3.11 o'rnatilmadi"
  fi
  if [ ! -x venv/bin/python ] || ! venv/bin/python -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)'; then
    rm -rf venv; "$PY" -m venv venv
  fi
  venv/bin/pip install -q --upgrade pip
  venv/bin/pip install -q -r requirements.txt
  ok "Kutubxonalar o'rnatildi ($(venv/bin/python --version))"
  command -v ffmpeg >/dev/null 2>&1 || { sudo dnf install -y ffmpeg >/dev/null 2>&1 || sudo dnf install -y ffmpeg-free >/dev/null 2>&1 || warn "ffmpeg o'rnatilmadi: ovozli xabarlar ishlamasligi mumkin"; }

  # Eski usulni to'xtatish
  if [ -n "$EXISTING_UNIT" ] && [ "$EXISTING_UNIT" != "$SERVICE.service" ]; then
    sudo systemctl disable --now "$EXISTING_UNIT" && warn "Eski xizmat o'chirildi: $EXISTING_UNIT (fayli saqlanib qoldi)"
  fi
  for p in $(pgrep -f 'python[0-9.]* .*(main\.py|run_with_tunnel\.py)' || true); do
    [ "$(readlink -f /proc/$p/cwd 2>/dev/null)" = "$APP" ] || [ "$(readlink -f /proc/$p/cwd 2>/dev/null)" = "$APP._old_$TS" ] || continue
    systemctl status "$p" 2>/dev/null | grep -q "$SERVICE.service" && continue
    kill "$p" 2>/dev/null && warn "Eski jarayon to'xtatildi (PID $p)"
  done
  sleep 2

  sudo tee /etc/systemd/system/$SERVICE.service >/dev/null <<UNIT
[Unit]
Description=Multiple-Service Telegram Bot va Mini App API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$(id -un)
WorkingDirectory=$APP
ExecStart=$APP/venv/bin/python $APP/$ENTRY
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
UNIT
  sudo systemctl daemon-reload
  sudo systemctl enable -q $SERVICE
  sudo systemctl restart $SERVICE
  ok "systemd xizmati: $SERVICE (server qayta yoqilsa ham avtomatik ishga tushadi)"
fi

# ---------------------------------------------------------------- 6. Kunlik zaxira
say "6/7 Kunlik zaxira (cron)"
if [ "$DB_KIND" = "sqlite" ] && [ -f "$APP/bot.db" ]; then
  mkdir -p "$BACKUP_ROOT"
  LINE="30 3 * * * cp $APP/bot.db $BACKUP_ROOT/bot_\$(date +\\%F).db && find $BACKUP_ROOT -name 'bot_*.db' -mtime +14 -delete"
  if crontab -l 2>/dev/null | grep -q "$BACKUP_ROOT/bot_"; then ok "Kunlik zaxira allaqachon bor"
  else (crontab -l 2>/dev/null; echo "$LINE") | crontab - && ok "Har kuni 03:30 da bot.db zaxirasi (14 kun saqlanadi)"; fi
  command -v crond >/dev/null 2>&1 || command -v cron >/dev/null 2>&1 || warn "cron o'rnatilmagan: sudo dnf install -y cronie && sudo systemctl enable --now crond"
else
  ok "PostgreSQL uchun: scripts/backup_db.sh ni cron'ga qo'shishingiz mumkin"
fi

# ---------------------------------------------------------------- 7. Tekshiruv
say "7/7 Tekshiruv"
HEALTHY=0
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8080/api/health 2>/dev/null | grep -q '"ok"'; then HEALTHY=1; break; fi
  sleep 2
done
if [ "$HEALTHY" = 1 ]; then ok "API ishlayapti: /api/health = ok"; else warn "API javob bermadi"; fi
LEAK="$(curl -s --path-as-is 'http://127.0.0.1:8080/..%2f.env' | grep -c BOT_TOKEN || true)"
[ "$LEAK" = "0" ] && ok "Path traversal yopiq (.env o'qib bo'lmaydi)" || warn "DIQQAT: .env tashqaridan o'qilmoqda!"

echo
if [ "$MODE" = "docker" ]; then docker logs --tail 25 multiple_bot_app 2>&1 | tail -25
else sudo journalctl -u $SERVICE -n 25 --no-pager; fi

if [ "$HEALTHY" = 1 ]; then
  printf '\n\033[1;32m🎉 Tayyor! Versiya %s ishlayapti. Zaxira: %s\033[0m\n' "$(cat VERSION)" "$BACKUP"
  if [ "$MODE" != "docker" ]; then
    echo "Loglar: sudo journalctl -u $SERVICE -f    Qayta ishga tushirish: sudo systemctl restart $SERVICE"
  fi
else
  printf '\n\033[1;31mBot to'"'"'g'"'"'ri ishga tushmadi. Yuqoridagi loglarni Claude ga yuboring.\033[0m\n'
  echo "Ortga qaytarish:  cd $(dirname "$APP") && mv $APP $APP._failed_$TS && tar xzf $BACKUP/code.tgz && cp -a $BACKUP/bot.db $APP/ 2>/dev/null; cp -a $BACKUP/.env $APP/"
  exit 1
fi
