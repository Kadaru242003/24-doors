#!/bin/bash
# Proves both Sprites sleep and wake with files and services intact, and that the
# sealed week is refused both when the vault is awake and when it is asleep.
# Reads only: GET /open and refused requests. Never POST /bet. Invented data only.
# Run from anywhere: bash sprites/sleep_proof.sh | tee tests/SLEEP.txt
export FLY_NO_PROMPT=1
O="-o personal"
now(){ date -u +%Y-%m-%dT%H:%M:%SZ; }
say(){ echo "$(now)  $*"; }
state(){ fly sprites info $O -s "$1" | awk '/^Status:/{print $2; exit}'; }
run(){ s=$1; shift; fly sprites exec $O -s "$s" --no-port-forward --no-stdin --timeout 40s -- sh -c "$1"; }
wait_sleep(){ # polls without waking anything
  want="$*"; for i in $(seq 1 30); do all=1; line=""
    for s in $want; do x=$(state "$s"); line="$line $s=$x"; [ "$x" = running ] && all=0; done
    say "poll:$line"; [ $all = 1 ] && return 0; sleep 6; done
  say "GAVE UP: still running after 3 minutes"; return 1; }
SNAP='cd ~; echo "   files: $(find app pip state -type f -not -path "*__pycache__*" 2>/dev/null | sort | xargs -r sha256sum | sha256sum | cut -c1-16) over $(find app pip state -type f -not -path "*__pycache__*" 2>/dev/null | wc -l) files"; echo "   bets in ledger: $(cat pip/ledger.json 2>/dev/null)"; for p in $(pgrep -f "[a]pp/(vault|sealed|elf)"); do echo "   process $p: $(tr "\0" " " </proc/$p/cmdline)"; done; echo "   $(uptime)"'
ASK='curl -sS -m 30 -o /tmp/b -w "%{http_code} in %{time_total}s" http://doors--vault.sprite.internal/open; echo "  first bytes: $(head -c 60 /tmp/b)"'
NO='echo "   sealed name  -> $(curl -sS -m 20 -w " status %{http_code}" http://sealed--vault.sprite.internal/ 2>&1)"; echo "   granted name, sealed Host -> $(curl -sS -m 20 -w " status %{http_code}" -H "Host: sealed--vault.sprite.internal" http://doors--vault.sprite.internal/ 2>&1)"'

REC='touch ~/sealed-reached.log; grep -c REACHED ~/sealed-reached.log; true'

echo "== 1 before sleep"
for s in vault elf; do say "$s"; run $s "$SNAP"; say "$s is $(state $s)"; done
echo "== 2 nobody asks for anything; both fall asleep"
wait_sleep vault elf || exit 1
echo "== 3 the elf asks the sleeping vault for open weeks"
say "vault is $(state vault)"; echo "   elf says: $(run elf "$ASK")"; say "vault is $(state vault), elf is $(state elf)"
echo "== 4 after waking: same files, same processes"
for s in vault elf; do say "$s"; run $s "$SNAP"; done
echo "== 5 sealed week, vault awake"
BEFORE=$(run vault "$REC")
say "vault is $(state vault)"; run elf "$NO"
echo "== 6 sealed week, vault asleep"
wait_sleep vault || exit 1
run elf "$NO"; say "vault is $(state vault) after the refused requests"
echo "== 7 who reached the sealed service (its own record on disk; one line per caller)"
AFTER=$(run vault "$REC"); echo "   before these tries: $BEFORE   after: $AFTER"
[ -n "$BEFORE" ] && [ "$BEFORE" = "$AFTER" ] && echo "   no elf request reached it" || echo "   NOT PROVEN: the counts differ or could not be read"
echo "   control, asked from inside the vault: $(run vault 'curl -s -o /dev/null -w "status %{http_code}" http://localhost:8701/'), record now: $(run vault "$REC")"
echo "== 8 back to sleep"
wait_sleep vault elf
