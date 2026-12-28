#!/bin/sh
# One night on the vault, always with Pip's invented year from Box. Safe to run twice.
#   night.sh read   draws 24 weeks again into a folder of their own      night.sh file   files the page in Box
set -eu
case "$(TZ=America/New_York date +%F)" in 2026-12-*) ;; *) echo "the nightly run ended on December 31, 2026"; exit 0 ;; esac
cd "$(dirname "$0")/.."; set -a; . /home/sprite/app.env; set +a
D=/home/sprite/runs/night-$(TZ=America/New_York date +%F)/set; export VAULT_ROOT="$D"
case "${1:-}" in
  read) mkdir -p "$D"; python3 vault/nightly.py read; ln -sfn "$D" /home/sprite/vault ;;
  file) python3 vault/nightly.py file ;;
  *) echo "usage: night.sh read | file" >&2; exit 2 ;;
esac
