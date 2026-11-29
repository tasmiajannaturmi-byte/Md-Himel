#!/bin/bash
# ব্যবহার: bash run.sh
set -a
[ -f .env ] && source .env
set +a
python bot.py
