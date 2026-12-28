#!/bin/bash
# Puts this repo's code on the two Sprites. Safe to run again: it sends only files that changed.
#   vault: vault/      elf: elf/, vault/vault.py, vault/invent.py, tests/years.py
#   Both go to ~/app/, in the same folders as here.
# Sends only what is listed here: never private/, .git, .env, records or elf/state. It deletes
# nothing, never touches the vault's data, and changes no URL, grant, limit or network rule.
# Usage: bash sprites/deploy.sh [vault|elf]     (both by default)
set -euo pipefail
export FLY_NO_PROMPT=1 COPYFILE_DISABLE=1
cd "${ROOT:-$(dirname "$0")/..}"
O="-o personal"
APP=/home/sprite/app STATE=/home/sprite/state/current/state.json SET=/home/sprite/vault/current VAULT_URL=http://doors--vault.sprite.internal
die(){ echo "STOP: $*" >&2; exit 1; }
run(){ s=$1; shift; fly sprites exec $O -s "$s" --no-port-forward --no-stdin --timeout 60s -- sh -c "$1"; }
private(){ # a Sprite whose web address is open to anyone gets nothing from this script
  fly sprites info $O -s "$1" -j | python3 -c 'import json,sys; sys.exit(json.load(sys.stdin)["url_settings"]["auth"] != "sprite")' || die "$1's web address is not private"; }
sums(){ python3 -c 'import hashlib,sys
for l in sys.stdin:
    p=l.rstrip("\n"); print(hashlib.sha256(open(p,"rb").read()).hexdigest(), p)'; }
send(){ # send <sprite> <local folder>; file list on stdin; sets CHANGED
  list=$(cat); [ -n "$list" ] || die "nothing to send to $1"
  here=$(cd "$2" && echo "$list" | sums | sort)
  there=$(run "$1" "cd $APP && find . -type f -not -path '*/__pycache__/*' -exec sha256sum {} + | sed 's#  \./# #' | sort")
  CHANGED=$(comm -23 <(echo "$here") <(echo "$there" | sort) | cut -d' ' -f2-)
  if [ -z "$CHANGED" ]; then echo "$1: code already up to date"; return; fi
  echo "$CHANGED" | sed "s/^/$1: sending /"
  (cd "$2" && echo "$CHANGED" | tar --no-xattrs -czf - -T -) |
    fly sprites exec $O -s "$1" --no-port-forward --stdin --timeout 60s -- tar -xzf - -C $APP
}
changed(){ echo "$CHANGED" | grep -qE "$1"; }

service(){ # service <name> <port> <file>: registers it only if it is not already set up like this
  now=$(fly sprites services list $O -s vault -j | python3 -c 'import json,sys; print(" ".join(json.load(sys.stdin)["services"].get(sys.argv[1],{}).get("process",{}).get("argv") or []))' "$1")
  if [ "$now" != "python3 $APP/$3 $SET $2" ]; then fly sprites services register $O vault "$1" --port "$2" -- python3 $APP/$3 $SET "$2" >/dev/null; echo "vault: $1 registered"
  elif [ -n "$CHANGED" ]; then fly sprites services restart $O -s vault "$1"; fi; }
vault(){
  private vault
  send vault . < <(find vault -type f \( -name '*.py' -o -name '*.sh' \) | sort)
  service doors 8700 vault/serve.py; SET=/home/sprite/peek/current service sealed 8701 vault/sealed.py     # always an invented year, never the owner's
}

answers(){ run elf 'for i in 1 2 3 4 5 6 7 8; do c=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/) && break; sleep 1; done; echo "elf: page answers $c"; [ "$c" = 200 ]'; }

elf(){
  [ -f elf/server.py ] || die "elf/server.py is not in this copy of the repo yet"
  private elf
  send elf . < <(find elf vault/vault.py vault/invent.py tests/years.py -type f \
    -not -path 'elf/state/*' -not -path '*/__pycache__/*' -not -path '*/.*' -not -name '*.csv' | sort)
  run elf "mkdir -p ~/state"
  now=$(fly sprites services list $O -s elf -j | python3 -c '
import json,sys
h=json.load(sys.stdin)["services"].get("http",{}); p=h.get("process",{}); e=p.get("env") or {}
same=(p.get("argv")==["python3","elf/server.py"] and e.get("VAULT_URL")==sys.argv[1] and e.get("STATE")==sys.argv[2]
      and (p.get("cwd") or p.get("dir"))==sys.argv[3] and h.get("endpoint",{}).get("port")==8080)
print(h.get("desired_state") if same else "different")' $VAULT_URL $STATE $APP)
  case "$now" in
    running|stopped) if [ -n "$CHANGED" ]; then fly sprites services restart $O -s elf http; else echo "elf: web server already set up"; fi ;;
    *) fly sprites services register $O -s elf http --port 8080 --cwd $APP \
         -e VAULT_URL=$VAULT_URL -e STATE=$STATE -- python3 elf/server.py >/dev/null; echo "elf: web server registered" ;;
  esac
  private elf
  answers || { fly sprites services start $O -s elf http; answers; } ||
    die "the elf's web server is not answering; see: fly sprites services logs -o personal -s elf http --no-tail"
}

case "${1:-both}" in vault) vault ;; elf) elf ;; both) vault; elf ;; *) die "say vault, elf or nothing" ;; esac
