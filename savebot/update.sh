#!/bin/bash
set -e
cd "$(dirname "$0")"
git pull
.venv/bin/pip install -U -r requirements.txt
systemctl restart savebot
