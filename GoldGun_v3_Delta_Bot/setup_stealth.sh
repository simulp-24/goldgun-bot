#!/bin/bash
# GoldGun Stealth Setup - Run as root or sudo

BOT_DIR="/opt/.sysmonitor"
SERVICE_NAME="systemd-network-monitor"

echo "[*] Installing stealth algo..."

mkdir -p $BOT_DIR /tmp/.cache
pip3 install pandas numpy requests flask setproctitle -q 2>/dev/null

cp config.py delta_client.py strategy.py database.py bot.py $BOT_DIR/ 2>/dev/null || {
    echo "[!] Copy files manually to $BOT_DIR first!"; exit 1
}

chmod 600 $BOT_DIR/config.py
chmod 700 $BOT_DIR/bot.py

cat > /etc/systemd/system/${SERVICE_NAME}.service << 'EOF'
[Unit]
Description=Network Monitoring Daemon
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/.sysmonitor
ExecStart=/usr/bin/python3 /opt/.sysmonitor/bot.py
Restart=always
RestartSec=10
StandardOutput=null
StandardError=null

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable $SERVICE_NAME
systemctl start $SERVICE_NAME

echo "[+] Done! Process hidden as: systemd-journald"
echo "[+] Logs: tail -f /tmp/.cache/.syslog"
echo "[+] Status: systemctl status $SERVICE_NAME"
