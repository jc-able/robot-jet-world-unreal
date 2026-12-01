#!/bin/bash
# Launch Build/RobotJetWorld.app the way a double-click does (LaunchServices `open`, app activated, no window flags)
# IN THE BACKGROUND under the project lock + memgate; screenshots every 5 s, quit after RJ_QUIT game seconds (default 15).
# Usage: Tools/package/open_app.sh <tag> [extra args]  -> Saved/PackageLogs/<tag>.{log,status,pid,app.pid}
# The app's own PID (found by its unique -rjshots=pkg_<tag> argument) goes to <tag>.app.pid; a watchdog stops only that
# PID (TERM, then KILL) after RJ_WATCHDOG seconds (default 120).
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
TAG=${1:-open}; shift; R="$RJ_ROOT"; WD=${RJ_WATCHDOG:-120}; Q=${RJ_QUIT:-15}; L="$R/Saved/PackageLogs"
cat > "$L/$TAG.sh" <<EOS
#!/bin/bash
open -n -W "$R/Build/RobotJetWorld.app" --args -rjshots=pkg_$TAG -rjshotevery=5 -rjquit=$Q -rjlog=pkg_$TAG.csv $* &
O=\$!
for i in \$(seq 1 40); do P=\$(pgrep -f -- "RobotJetWorld-Mac-Shipping.*-rjshots=pkg_$TAG( |\\\$)" | head -1); [ -n "\$P" ] && break; sleep 0.5; done
echo "\$P" > "$L/$TAG.app.pid"; echo "app pid \$P"
# a double-click activates the app (Finder hands over focus); a launch from a background shell does not, and the first
# native-fullscreen transition then never completes (FMacWindow::WaitForFullScreenTransition spins forever)
for i in 1 2 3 4 5 6; do osascript -e 'tell application id "com.robotjetworld.RobotJetWorld" to activate' >/dev/null 2>&1; sleep 0.5; done
T0=\$(date +%s)
while kill -0 \$P 2>/dev/null; do
  if [ \$(( \$(date +%s) - T0 )) -gt $WD ]; then echo "watchdog: TERM \$P"; kill \$P; sleep 10; kill -0 \$P 2>/dev/null && { echo "watchdog: KILL \$P"; kill -9 \$P; }; break; fi
  sleep 1
done
wait \$O; echo "app ran \$(( \$(date +%s) - T0 )) s"
EOS
chmod +x "$L/$TAG.sh"
"$R/Tools/ue/_bg.sh" "$L" "$TAG" python3 "$R/Tools/ue/ue_lock.py" --wait 1800 \
  "$RJ_ROOT/Tools/memgate_opt.sh" run --need 16 -- "$L/$TAG.sh"
