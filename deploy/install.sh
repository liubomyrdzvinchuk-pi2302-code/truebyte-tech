#!/bin/bash
# Ставить сайт, базу і бота на чистий сервер Ubuntu 24.04.
# Запуск:  sudo bash deploy/install.sh
# Скрипт: ставить Caddy (він сам робить HTTPS), копіює сайт у /opt/truebyte,
# питає домен, пароль і токен бота, вмикає автозапуск.
set -e

if [ "$(id -u)" != "0" ]; then
  echo "Запустіть через sudo: sudo bash deploy/install.sh"
  exit 1
fi

SOURCE="$(cd "$(dirname "$0")/.." && pwd)"
TARGET=/opt/truebyte

echo "1/5 Встановлюю Python і Caddy..."
apt-get update -q
apt-get install -y -q python3 caddy

echo "2/5 Копіюю сайт у $TARGET..."
id truebyte >/dev/null 2>&1 || useradd --system --no-create-home truebyte
mkdir -p "$TARGET"
cp -r "$SOURCE"/index.html "$SOURCE"/status.html "$SOURCE"/css "$SOURCE"/js "$SOURCE"/fonts "$SOURCE"/bot "$TARGET"/
mkdir -p "$TARGET/bot/data"
chown -R truebyte:truebyte "$TARGET"

echo "3/5 Домен і пароль..."
if [ ! -f "$TARGET/bot/data/settings.json" ]; then
  sudo -u truebyte python3 -B "$TARGET/bot/main.py" server
fi
DOMAIN=$(python3 -c "import json; print(json.load(open('$TARGET/bot/data/settings.json'))['domain'])")

echo "4/5 Telegram бот..."
if [ ! -f "$TARGET/bot/secret.py" ]; then
  # secret.py створюється від імені того ж користувача, що запускає сайт
  (cd "$TARGET/bot" && sudo -u truebyte python3 -B -c "import telegram_bot; telegram_bot.setup()")
fi
[ -f "$TARGET/bot/secret.py" ] && chmod 600 "$TARGET/bot/secret.py"

echo "5/5 Автозапуск і HTTPS..."
cat > /etc/systemd/system/truebyte.service <<UNIT
[Unit]
Description=TrueByte Tech website and Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
User=truebyte
WorkingDirectory=$TARGET
ExecStart=/usr/bin/python3 -B -u $TARGET/bot/main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT

[ -f /etc/caddy/Caddyfile ] && cp /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.backup-$(date +%s)"
cat > /etc/caddy/Caddyfile <<CADDY
$DOMAIN {
    encode gzip
    reverse_proxy 127.0.0.1:8000
}

www.$DOMAIN {
    redir https://$DOMAIN{uri}
}
CADDY

systemctl daemon-reload
systemctl enable truebyte caddy
systemctl restart truebyte caddy

echo
echo "Готово!"
echo "Сайт:    https://$DOMAIN"
echo "Адмінка: https://$DOMAIN/admin   (логін admin, пароль ваш)"
