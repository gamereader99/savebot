#!/bin/bash
set -e
cd "$(dirname "$0")"
apt-get update
apt-get install -y python3-venv ffmpeg git curl unzip
command -v deno >/dev/null || curl -fsSL https://deno.land/install.sh | DENO_INSTALL=/usr/local sh -s -- -y
python3 -m venv .venv
.venv/bin/pip install -U -r requirements.txt
if [ ! -f .env ]; then
  read -rp "BOT_TOKEN: " t
  read -rp "ADMIN_ID: " a
  (umask 077; printf 'BOT_TOKEN=%s\nADMIN_ID=%s\n' "$t" "$a" > .env)
fi
cat > /etc/systemd/system/savebot.service <<UNIT
[Unit]
Description=savebot
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=$PWD
EnvironmentFile=$PWD/.env
ExecStart=$PWD/.venv/bin/python bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable savebot
systemctl restart savebot
sleep 3
systemctl status savebot --no-pager
