#!/bin/bash
# v10 check: wait up to ~100 s for new finished render runs, then run post_v10.sh on each finished run not yet analysed
# (POP=1 for the L_Test control runs). Prints the queue and suite progress.
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; Q="$R/Saved/Capture/v10_queue_progress.txt"; A="$R/Saved/Capture/v10/analysis"
for i in $(seq 1 20); do
  NEW=0
  for t in $(grep -o "^v10r_[a-z]*" "$Q"); do [ -f "$A/$t.txt" ] || NEW=1; done
  [ $NEW = 1 ] && break
  grep -q QUEUE_DONE "$Q" && break
  python3 -c "import time; time.sleep(5)"
done
for t in $(grep -o "^v10r_[a-z]*" "$Q"); do
  if [ ! -f "$A/$t.txt" ]; then
    case $t in v10r_start|v10r_rev|v10r_wiggle|v10r_pad) P=1;; *) P=0;; esac
    "$R/Tools/capture/post_v10.sh" "$t" $P > /dev/null; echo "analysed $t"
  fi
done
cat "$Q"; tail -1 "$R/Saved/RJTest/v10s_progress.txt"; uptime
