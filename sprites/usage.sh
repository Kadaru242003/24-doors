#!/bin/bash
# Status, spend against limit, and who may open the web address, for both Sprites.
# Reads only and wakes nothing. Prints no address. bash sprites/usage.sh
export FLY_NO_PROMPT=1
O="-o personal"
for s in vault elf; do
  echo "$s"
  fly sprites info $O -s $s | grep -E '^(Status|Last running|Spend limit|This month):' | sed 's/^/  /'
  fly sprites info $O -s $s -j | python3 -c '
import json,sys
u=json.load(sys.stdin)["url_settings"]
print("  Web address:     " + ("private, signed-in org admins only" if u["auth"]=="sprite" and u.get("private_access")=="admins" else "NOT AS EXPECTED: %s" % u))'
done
echo "last 24 hours (records lag a little)"
fly sprites usage $O --group-by sprite | tail -n +3 | sed 's/^/  /'
