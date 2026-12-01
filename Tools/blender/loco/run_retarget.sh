#!/bin/zsh
cd ${0:A:h}
tripo anim retarget 91578ad7-b974-4303-a211-b6509d26a8cf --animation preset:idle preset:walk preset:fall preset:jump --out-format glb --json --yes -o tripo/retarget 2> >(python3 strip_urls.py > tripo/retarget.err) | python3 strip_urls.py > tripo/retarget.json
echo "DONE rc=$pipestatus[1]" > tripo/retarget.status
