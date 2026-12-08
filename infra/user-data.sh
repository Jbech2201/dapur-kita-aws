#!/bin/bash
# Dijalankan otomatis oleh setiap server baru. __BUCKET__ diisi oleh setup.sh / update.sh.
set -e
dnf install -y python3-boto3
mkdir -p /opt/shop
aws s3 cp s3://__BUCKET__/app.py /opt/shop/app.py
cat > /etc/systemd/system/shop.service <<UNIT
[Unit]
After=network-online.target
[Service]
ExecStart=/usr/bin/python3 /opt/shop/app.py
DynamicUser=yes
AmbientCapabilities=CAP_NET_BIND_SERVICE
Environment=HOME=/tmp
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now shop
