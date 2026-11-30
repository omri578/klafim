#!/usr/bin/env bash
# Installs "גביע האלופות של יהלי" as a service on a Raspberry Pi (starts automatically on every boot).
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
PORT="${PORT:-8080}"
command -v python3 >/dev/null || { echo "python3 is missing: sudo apt install -y python3"; exit 1; }
mkdir -p "$DIR/data"
sudo tee /etc/systemd/system/yahli-cup.service >/dev/null <<EOF
[Unit]
Description=Yahli Champions Cup (local game server)
After=network-online.target
Wants=network-online.target

[Service]
User=$(whoami)
WorkingDirectory=$DIR
ExecStart=/usr/bin/python3 $DIR/server.py $PORT
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable yahli-cup >/dev/null
sudo systemctl restart yahli-cup
sleep 1
systemctl is-active --quiet yahli-cup && echo "✔ The game server is running."
IP=$(hostname -I | awk '{print $1}')
echo ""
echo "  Game:          http://$IP:$PORT"
echo "  Game:          http://$(hostname).local:$PORT"
echo "  Parent panel:  http://$IP:$PORT/parent.html"
echo ""
echo "  Progress is saved in: $DIR/data"
