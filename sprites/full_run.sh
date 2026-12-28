#!/bin/bash
# The whole loop on the real Sprites, from a clean start, with Pip's invented year from the real Box and bets
# picked by the real model. $APP.env on each Sprite holds connector ids, never a key. bash sprites/full_run.sh NAME
set -euo pipefail
export FLY_NO_PROMPT=1; N=${1:?give this run a new name}; APP=/home/sprite/app; O="-o personal"
on(){ s=$1; shift; fly sprites exec $O -s "$s" --no-port-forward --no-stdin --timeout 90s -- sh -c "$1"; }
on elf "! grep -q '\"real\": true' ~/state/current/state.json" || { echo "a real person is on the page; stopping"; exit 1; }
echo "== $N: Pip's invented year is read from Box and 24 weeks are sealed, drawn again"
on vault "set -e; cd $APP; test ! -e ~/runs/$N; mkdir -p ~/runs/$N/set; ln -sfn ~/runs/$N/set ~/vault; ln -sfn ~/runs/$N/set ~/peek; export VAULT_ROOT=\$HOME/vault
  set -a; . $APP.env; set +a; python3 vault/nightly.py read; cat ~/vault/current/vault.json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(len(d[\"rows\"]), \"days from Box\")'
  wc -l < ~/sealed-reached.log > ~/runs/$N/reached-before"
echo "== five bets, then a sixth"
on elf "set -e; cd $APP; test ! -e ~/state/$N; mkdir -p ~/state/$N; ln -sfn ~/state/$N ~/state/current; export STATE=\$HOME/state/current/state.json VAULT_URL=http://doors--vault.sprite.internal
  export HF_SPEND=\$HOME/state; set -a; . $APP.env; set +a
  python3 elf/agent.py --first-belief; for i in 1 2 3 4 5; do python3 elf/agent.py; done; echo model counter so far: \$(cat ~/state/spend.json)
  echo '== a second try, straight to the vault'; curl -sS -X POST -d '{\"habit\":\"walk\",\"outcome\":\"pages read\",\"direction\":\"less\",\"timing\":\"same day\"}' \$VAULT_URL/bet; echo
  echo '== the real server'; for i in 1 2 3 4 5 6 7 8 9 10; do curl -sf -o /dev/null localhost:8080/ && break; sleep 1; done
  curl -sS localhost:8080/api/state | python3 -c 'import json,sys; s=json.load(sys.stdin); print(\"page shows\", len(s[\"bets\"]), \"bets, left\", s[\"bets_left\"], \"|\", s.get(\"waiting\"))'
  curl -sS -X POST -d '{\"choice\":\"walk-sleep\"}' localhost:8080/api/now | python3 -c 'import json,sys; s=json.load(sys.stdin); print(\"now you:\", s[\"belief\"], s[\"yes\"], \"of 24, planted\", s[\"planted\"])'
  curl -sS -X POST localhost:8080/api/peek"
echo; echo "== result page filed, and nobody reached the sealed service"
on vault "set -e; cd $APP; export VAULT_ROOT=\$HOME/vault; set -a; . $APP.env; set +a
  python3 vault/nightly.py file; grep -c 'NOT PROVEN\|PROVEN' ~/vault/result.html
  echo reached the sealed service during this run: \$((\$(wc -l < ~/sealed-reached.log) - \$(cat ~/runs/$N/reached-before)))"
