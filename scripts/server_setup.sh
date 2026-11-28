#!/usr/bin/env bash
# ==============================================================================
# Multiple-Service Bot — Docker serverni yakuniy sozlash (deploy_aws.sh dan keyin)
#
#   curl -fsSL https://raw.githubusercontent.com/Abdulxadiy/Multiple-Service_bot/main/scripts/server_setup.sh | bash
#
# Nima qiladi:
#   1. 8080 portni tashqaridan yopadi (API faqat server ichida va tunnel orqali ochiq)
#   2. Mini App uchun doimiy HTTPS manzil: Caddy + bepul Let's Encrypt sertifikati.
#      Domen bo'lmasa, server IP'sidan bepul domen yasaladi: 13-221-119-103.sslip.io
#      O'z domeningiz bo'lsa: ... | DOMAIN=bot.example.com bash
#      (AWS Security Group'da 80 va 443 portlar ochiq bo'lishi kerak)
#      Domensiz va portlarsiz muqobil: ... | bash -s -- --tunnel  (Cloudflare quick tunnel,
#      manzil har reboot'da o'zgaradi, skript uni avtomatik yangilaydi)
#   3. Docker va cron'ni server yoqilganda avtomatik ishga tushadigan qiladi
#   4. PostgreSQL bazasining kunlik zaxirasi (03:30, 14 kun saqlanadi)
#
# Qayta-qayta ishga tushirish xavfsiz. Faqat tunnel manzilini yangilash: ... | bash -s -- --tunnel-only
# ==============================================================================
set -euo pipefail

APP="${APP:-$HOME/Multiple-Service_bot}"
BACKUP_ROOT="$HOME/bot_backups"
TUNNEL_ONLY=0; USE_TUNNEL=0
[ "${1:-}" = "--tunnel-only" ] && { TUNNEL_ONLY=1; USE_TUNNEL=1; }
[ "${1:-}" = "--tunnel" ] && USE_TUNNEL=1

say()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m  ✓ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m  ! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m  ✗ %s\033[0m\n' "$*"; exit 1; }

[ -f "$APP/docker-compose.yml" ] && [ -f "$APP/.env" ] || die "$APP topilmadi (APP=/yo'l bilan ko'rsating)"
cd "$APP"
DC="docker compose"; $DC version >/dev/null 2>&1 || DC="docker-compose"
env_set() { if grep -qE "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else printf '%s=%s\n' "$1" "$2" >> .env; fi; }

if [ "$TUNNEL_ONLY" = 0 ]; then
  say "1/4 Avtomatik ishga tushish (docker, cron)"
  sudo systemctl enable -q --now docker && ok "Docker server yoqilganda ishga tushadi"
  if ! command -v crontab >/dev/null 2>&1; then
    sudo dnf install -y -q cronie >/dev/null 2>&1 || sudo yum install -y -q cronie >/dev/null 2>&1 || warn "cronie o'rnatilmadi"
  fi
  sudo systemctl enable -q --now crond 2>/dev/null && ok "cron yoqildi" || warn "crond yoqilmadi"

  say "2/4 8080 portni tashqaridan yopish"
  if grep -qE '^API_BIND=' .env; then sed -i '/^API_BIND=/d' .env; ok "API_BIND olib tashlandi (port faqat 127.0.0.1 da)"; else ok "Port allaqachon yopiq"; fi
fi

if [ "$USE_TUNNEL" = 1 ]; then
  say "3/4 Cloudflare HTTPS tunnel va MINI_APP_URL"
  docker rm -f caddy >/dev/null 2>&1 || true
  $DC --profile tunnel up -d tunnel >/dev/null
  URL=""
  for i in $(seq 1 30); do
    URL="$(docker logs multiple_bot_tunnel 2>&1 | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -1 || true)"
    [ -n "$URL" ] && break; sleep 2
  done
  [ -n "$URL" ] || die "Tunnel manzili olinmadi: docker logs multiple_bot_tunnel"
else
  say "3/4 Doimiy HTTPS manzil (Caddy + Let's Encrypt)"
  if [ -z "${DOMAIN:-}" ]; then
    IP="$(curl -fsS --max-time 10 https://checkip.amazonaws.com | tr -d '[:space:]')"
    [ -n "$IP" ] || die "Server IP manzili aniqlanmadi"
    DOMAIN="$(echo "$IP" | tr . -).sslip.io"
  fi
  URL="https://$DOMAIN"
  docker rm -f multiple_bot_tunnel >/dev/null 2>&1 || true
  (crontab -l 2>/dev/null | grep -v 'server_setup.sh --tunnel-only' || true) | crontab - 2>/dev/null || true
  docker rm -f caddy >/dev/null 2>&1 || true
  BUSY="$(sudo ss -tlnpH '( sport = :80 or sport = :443 )' 2>/dev/null | grep -oE '"[^"]+"' | sort -u | tr -d '"' | tr '\n' ' ' || true)"
  if [ -n "$BUSY" ]; then
    die "80/443 port band: $BUSY. Avval uni tekshiring (masalan: sudo nginx -T | grep -E 'server_name|proxy_pass'), keraksiz bo'lsa: sudo systemctl disable --now nginx — so'ng skriptni qayta ishga tushiring."
  fi
  docker run -d --name caddy --restart unless-stopped --network host \
    -v caddy_data:/data -v caddy_config:/config \
    caddy:2.8.4 caddy reverse-proxy --from "$DOMAIN" --to 127.0.0.1:8080 >/dev/null
  ok "Caddy ishga tushdi: $URL"
fi
OLD="$(grep -E '^MINI_APP_URL=' .env | cut -d= -f2- || true)"
if [ "$OLD" != "$URL" ]; then env_set MINI_APP_URL "$URL"; ok "MINI_APP_URL=$URL"; else ok "MINI_APP_URL o'zgarmagan: $URL"; fi
# Port sozlamasi yoki URL o'zgargan bo'lsa botni qayta yaratamiz (.env qayta o'qiladi)
$DC up -d --no-deps --force-recreate bot >/dev/null
ok "Bot yangi sozlamalar bilan qayta ishga tushdi"

if [ "$TUNNEL_ONLY" = 0 ]; then
  say "4/4 Kunlik zaxira va reboot'dan keyin tunnelni yangilash (cron)"
  mkdir -p "$BACKUP_ROOT"; chmod 700 "$BACKUP_ROOT"
  PG_LINE="30 3 * * * docker exec multiple_bot_db sh -c 'pg_dump -U \"\$POSTGRES_USER\" \"\$POSTGRES_DB\"' | gzip > $BACKUP_ROOT/pg_\$(date +\\%F).sql.gz && find $BACKUP_ROOT -name 'pg_*.sql.gz' -mtime +14 -delete"
  BOOT_LINE="@reboot sleep 90 && APP=$APP bash $APP/scripts/server_setup.sh --tunnel-only >> $BACKUP_ROOT/tunnel.log 2>&1"
  CUR="$(crontab -l 2>/dev/null || true)"
  NEW="$CUR"
  echo "$CUR" | grep -q "pg_dump" || NEW="$NEW"$'\n'"$PG_LINE"
  if [ "$USE_TUNNEL" = 1 ]; then
    echo "$CUR" | grep -q "server_setup.sh --tunnel-only" || NEW="$NEW"$'\n'"$BOOT_LINE"
  fi
  printf '%s\n' "$NEW" | sed '/^$/d' | crontab -
  ok "Har kuni 03:30 da PostgreSQL zaxirasi: $BACKUP_ROOT/pg_YYYY-MM-DD.sql.gz"
  if [ "$USE_TUNNEL" = 1 ]; then ok "Server qayta yoqilsa tunnel manzili avtomatik yangilanadi"; fi
  # Birinchi zaxirani hozir olamiz
  docker exec multiple_bot_db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$BACKUP_ROOT/pg_$(date +%F).sql.gz" \
    && ok "Birinchi zaxira olindi ($(du -h "$BACKUP_ROOT/pg_$(date +%F).sql.gz" | cut -f1))"
fi

say "Tekshiruv"
for i in $(seq 1 30); do
  curl -fs http://127.0.0.1:8080/api/health >/dev/null 2>&1 && { ok "API ishlayapti (server ichida)"; break; }
  sleep 2
done
code=""
for i in $(seq 1 24); do
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 "$URL/api/health" || true)"
  [ "$code" = "200" ] && break; sleep 5
done
if [ "$code" = "200" ]; then ok "Mini App HTTPS orqali ochiladi: $URL"
elif [ "$USE_TUNNEL" = 1 ]; then warn "Tunnel hali tayyor emas, 1-2 daqiqadan keyin ochib ko'ring"
else
  warn "HTTPS ishlamadi. AWS Console → EC2 → Security Groups → Inbound rules: 80 va 443 (0.0.0.0/0) ni oching, so'ng skriptni qayta ishga tushiring."
  warn "Sertifikat loglari: docker logs caddy --tail 30"
fi
docker port multiple_bot_app | grep -q '0.0.0.0' && warn "8080 hali tashqariga ochiq" || ok "8080 tashqaridan yopiq"

printf '\n\033[1;32m🎉 Tayyor! Telegram botda /start bosing — "📱 Mini Appni ochish" tugmasi chiqadi.\033[0m\n'
