#!/bin/zsh
# C7 proxy car: build the master, self-test, export character + wheels + sockets, export the 4 clips, verify (FBX round
# trip), P5 wheel circle check. Fresh factory Blender 5.2 per step, under memgate. Logs in SourceArt/car/proxy/_run/.
#   zsh Tools/blender/car/proxy_car/run_all.sh [step ...]     steps: build selftest character clips verify p5 (default all)
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
set -e
T=${0:A:h}
R="$RJ_ROOT"
L=$R/SourceArt/car/proxy/_run
mkdir -p $L
export RJ_CHAR_CONFIG=$T/configs/proxy_car.json
export RJ_ALLOW_GAME_OUT=1
export PYTHONDONTWRITEBYTECODE=1
G=("$RJ_ROOT/Tools/memgate_opt.sh" run --need 4 --)
B=(/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup)
M=$R/SourceArt/car/proxy/src/ProxyCar_master.blend
steps=("$@"); (( $#steps )) || steps=(build selftest character clips verify p5)   # zsh: never ${@:-a b} (one word)
for s in $steps; do
  echo "== $s $(date +%T)"
  case $s in
    build)     $G $B --python $T/build_proxy_master.py > $L/build.log 2>&1 ;;
    selftest)  $G $B $M --python $T/selftest_skeleton.py > $L/selftest.log 2>&1 ;;
    character) $G $B $M --python $T/export_character.py > $L/character.log 2>&1 ;;
    clips)     $G $B $M --python $T/export_clips.py > $L/clips.log 2>&1 ;;
    verify)    $G $B --python $T/verify_clips.py > $L/verify.log 2>&1 ;;
    p5)        $G $B --python $T/check_wheels_p5.py > $L/p5.log 2>&1 ;;
  esac
  tail -2 $L/$s.log
done
echo "== done $(date +%T)"
