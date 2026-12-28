#!/bin/sh
# One night on the elf: one bet of his own about invented Pip, picked by the model. No model, no bet.
set -eu
case "$(TZ=America/New_York date +%F)" in 2026-12-*) ;; *) echo "the nightly run ended on December 31, 2026"; exit 0 ;; esac
cd "$(dirname "$0")/.."; set -a; . /home/sprite/app.env; set +a
D=/home/sprite/state/night-$(TZ=America/New_York date +%F); export STATE="$D/state.json" VAULT_URL=http://doors--vault.sprite.internal
[ ! -e "$STATE" ] || { echo "tonight's bet is already made"; exit 0; }
mkdir -p "$D"; python3 elf/agent.py
[ -e "$STATE" ] || exit 1          # no bet tonight: say so, and leave the page as it was
ln -sfn "$D" /home/sprite/state/last-night
