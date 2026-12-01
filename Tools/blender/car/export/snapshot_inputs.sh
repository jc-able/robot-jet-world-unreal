#!/bin/zsh
# snapshot_inputs.sh <master_dir> <chain_dir> <tag>
# Copies the car game master (car_master_p10.blend + clips/ sidecars + npz + work/ chain dump) and the chain data the export
# reads (rig.json pivots, chain config, wheel seeds) into SourceArt/car/export/<tag>/_input/ and writes SHA256SUMS, so the
# export never reads a folder other agents keep writing. Never writes the source folders.
#   zsh snapshot_inputs.sh SourceArt/car/master/fix8B ~/MiamiBlueTransformer/07_chain/car/fix8B r8B
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
set -eu
setopt null_glob
M=${1:?master dir}; C=${2:?chain dir}; TAG=${3:?tag}
RJW="$RJ_ROOT"
S=$RJW/SourceArt/car/export/$TAG/_input
mkdir -p $S/clips $S/work
cp -p $M/car_master_p10.blend $M/p10_result.json $S/
cp -p $M/clips/*.json $M/clips/*.npz $S/clips/
cp -p $M/work/chain_src.json $M/work/chain.npz $M/work/timeline_master.npz $S/work/
# the master's rig.json (master_core.RIG_JSON) - pivots of the 22 car groups
cp -p $RJW/SourceArt/car/p2_retarget/chain_copy/blockout/chain/fitdata/rig.json $S/rig.json
cp -p $HOME/MiamiBlueTransformer/07_chain/car/configs/car.json $S/chain_car.json
cp -p $C/fit/wheels_p3.json $S/wheels_p3.json
cp -p $RJW/SourceArt/car/p2_retarget/clips/A_Run.json $S/A_Run_p2.json      # junction checks (verify_clips_car)
print -r -- "$M" > $S/master_dir.txt; print -r -- "$C" > $S/chain_dir.txt
cd $S
find . -type f ! -name SHA256SUMS ! -name master_dir.txt ! -name chain_dir.txt -print0 | sort -z | xargs -0 shasum -a 256 > SHA256SUMS
# the source must not have changed while we copied
cd $M
bad=0
while read -r h f; do
  case $f in
    ./rig.json|./chain_car.json|./wheels_p3.json|./A_Run_p2.json) continue;;
  esac
  h2=$(shasum -a 256 "$f" | cut -d' ' -f1)
  [[ $h == $h2 ]] || { print "CHANGED DURING COPY: $f"; bad=1; }
done < $S/SHA256SUMS
(( bad == 0 )) && print "SNAPSHOT OK $(wc -l < $S/SHA256SUMS) files -> $S"
exit $bad
