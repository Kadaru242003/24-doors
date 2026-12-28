#!/bin/bash
# Runs tests/machine.sh inside the elf, then checks the sealed service's own log.
# Writes no org name, org id or address: those are replaced on the way out.
# bash sprites/prove_refusal.sh > tests/MACHINE.txt
export FLY_NO_PROMPT=1
cd "$(dirname "$0")/.."
O="-o personal"
ADDR=$(fly sprites info $O -s vault -j | python3 -c 'import json,sys; print(json.load(sys.stdin)["url"].split("//")[1])')
hide(){ sed -E 's#[A-Za-z0-9-]+\.sprites\.app#SPRITE-ADDRESS#g'; }
inside(){ fly sprites exec $O -s vault --no-port-forward --no-stdin --timeout 30s -- "$@"; }
log(){ if ! D=$(inside sh -c 'touch ~/sealed-reached.log && cat ~/sealed-reached.log' 2>&1); then echo "   THE RECORD COULD NOT BE READ, so it proves nothing"; return; fi
  echo "   its own record on disk: $(echo "$D" | grep -c REACHED) callers"; [ -z "$D" ] || echo "$D" | sed 's/^/      /'
  if L=$(fly sprites services logs $O -s vault sealed --no-tail 2>&1); then echo "   the platform's service log: $(echo "$L" | grep -c REACHED) lines, last: $(echo "$L" | grep REACHED | tail -1)"
  else echo "   the platform's service log could not be read"; fi; }
{
echo "The record on disk is the evidence. The platform's log is shown beside it, but it can lose a line just after a wake:"
echo "on 2026-12-28 two controls that did reach the service never appeared in it. Its lines up to 10:01:30Z that day are all controls made inside the vault."
echo "Run $(date -u +%Y-%m-%dT%H:%M:%SZ). Invented data only. Rerun: bash sprites/prove_refusal.sh"
echo "=== who has reached the sealed service, BEFORE:"; log
echo "=== the elf tries"
fly sprites exec $O -s elf --no-port-forward --no-stdin --timeout 170s -e VAULT_ADDRESS="$ADDR" -e ORG_ID="${ORG_ID:-0}" -- sh -c "$(cat tests/machine.sh)" 2>&1
echo "=== who has reached it AFTER every try above (same count = no try reached it):"; log
echo "=== CONTROL: the same page asked for from inside the vault itself, to show the service is alive and the record works (count must go up by one)"
inside curl -sS -o /dev/null -w '   status %{http_code}\n' http://localhost:8701/
sleep 2; log
} 2>&1 | hide
