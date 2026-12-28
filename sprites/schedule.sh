#!/bin/sh
# The nightly run, New York time, December 29 to 31, always with Pip's invented year.
#   ORG=my-org sh sprites/schedule.sh            show the three automations
#   ORG=my-org sh sprites/schedule.sh --apply    create them
# 2:00 the vault draws 24 weeks again from Box. 2:10 the elf makes one bet. 2:20 the vault files the page in Box.
# Cron has no year, so the scripts themselves stop after December 31, 2026. $APP.env holds connector ids, never a key,
# and on the elf the limits: HF_DAY_USD=0.25 a night, HF_MAX_USD in all.
set -eu
ORG=${ORG:?set ORG to the Fly.io organization}; APP=${APP:-/home/sprite/app}
case "${1:-}" in "") RUN=echo ;; --apply) RUN= ;; *) echo "usage: schedule.sh [--apply]" >&2; exit 2 ;; esac
add() { $RUN fly sprites automations create -o "$ORG" "$1" "$2" --cron "$3 2 29-31 12 *" --timezone America/New_York \
  --exec --after sleep_if_woken --timeout 5m -- sh "$APP/$4" ${5:-}; }
add vault night-read 0 vault/night.sh read
add elf night-bet 10 elf/night.sh
add vault night-file 20 vault/night.sh file
[ -z "$RUN" ] || echo "Nothing was created. Add --apply to create these three."
