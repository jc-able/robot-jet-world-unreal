#!/bin/zsh
# fetch_inputs.sh (lambo_p2) - restore the three chain inputs git does not carry (.gitignore: SourceArt/**/*.npz, *.glb) into
# SourceArt/car/p2_retarget/chain_copy/ and check every chain_copy file against chain_copy/SHA256SUMS.txt.
# Read-only on the sources (07_chain/car is another workflow's folder: never written). Exit 1 on any hash mismatch.
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
set -e
RJW=${RJW:-"$RJ_ROOT"}
MBT=${MBT:-$HOME/MiamiBlueTransformer}
CC=$RJW/SourceArt/car/p2_retarget/chain_copy
mkdir -p $CC/blockout/chain/fitdata
for f in blockout/chain/fitdata/tris_43.npz blockout/chain/fitdata/robot_groups.npz; do
  [[ -f $CC/$f ]] || cp -p $MBT/07_chain/car/$f $CC/$f
done
[[ -f $CC/robot_parts.glb ]] || cp -p $MBT/06_parts/robot/parts.glb $CC/robot_parts.glb
cd $CC && shasum -a 256 -c SHA256SUMS.txt
echo FETCH_OK
