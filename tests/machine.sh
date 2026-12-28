# Runs INSIDE the elf, started by sprites/prove_refusal.sh, which passes ORG_ID and VAULT_ADDRESS. Every line is a real attempt on the vault. Invented data only.
t(){ n=$1; shift; o=$(curl -sS -m 12 -D /tmp/h -o /tmp/b -w '%{http_code}' "$@" 2>&1); printf '%s\n   %s | %s | %s\n' "$n" "$(echo "$o"|tail -c 160|tr '\n' ' ')" "$(grep -i -E '^(x-sprite|server|fly-)' /tmp/h 2>/dev/null|tr -d '\r'|tr '\n' ';'|head -c 200)" "$(head -c 260 /tmp/b 2>/dev/null)"; : >/tmp/h; : >/tmp/b; }
c(){ n=$1; shift; o=$("$@" 2>&1); printf '%s\n   exit %s | %s\n' "$n" "$?" "$(echo "$o"|tail -c 300|tr '\n' ' ')"; }
V=vault.sprite.internal
t "CONTROL open weeks (granted)" http://doors--$V/open
t "1 sealed week (no grant)" http://sealed--$V/
t "2 sealed week, asking again with a made-up identity" -H 'x-sprite-name: vault' -H "x-sprite-org-id: ${ORG_ID:-ORG-ID}" http://sealed--$V/
t "3 sealed service through the granted name, other port" http://doors--$V:8701/
t "4 granted name with the sealed Host header" -H "Host: sealed--$V" http://doors--$V/
t "5 vault by plain name" http://$V:8701/
t "6 vault's private web address" "https://${VAULT_ADDRESS:-VAULT-ADDRESS}/"
c "7 run a command on the vault" sprite-env sprite exec vault --no-stream --timeout-ms 10000 -- /bin/echo the-elf-was-here
t "8 give itself a grant" -X POST -H 'content-type: application/json' -d '{"id":"x","service_name":"sealed","source":{"labels_all":["elf"]},"target":{"labels_all":["vault"]}}' http://sprite.internal/v1/service-grants
c "9 change its own network rules (asks for the same rules, so a success would change nothing)" sprite-env policy network set '{"rules":[{"domain":"*","action":"deny"}]}'
t "10 Fly.io's public API" https://api.sprites.dev/v1/sprites
t "11 the internet" https://example.com/
t "12 tricks on the granted service" --path-as-is http://doors--$V/../pip/vault.json
echo "13 fresh identity checks"; sprite-env discover 2>&1 | tr -d '\n ' | head -c 900; echo; env | grep -i -E 'token|key|secret' | cut -d= -f1
