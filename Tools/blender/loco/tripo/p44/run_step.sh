#!/bin/zsh
# P44 Tripo purchase step runner (lead's go, cap 230 credits total). Usage: run_step.sh <name> <tripo args...>
# Writes <name>.json (final JSON, URLs stripped), <name>.err, <name>.status in this folder.
cd ${0:A:h}
name=$1; shift
echo "START $(date '+%F %T') balance=$(tripo balance --json 2>/dev/null)" > $name.status
tripo "$@" --json --yes 2> >(python3 ../../strip_urls.py > $name.err) | python3 ../../strip_urls.py > $name.json
rc=$pipestatus[1]
echo "DONE rc=$rc $(date '+%F %T') balance=$(tripo balance --json 2>/dev/null)" >> $name.status
