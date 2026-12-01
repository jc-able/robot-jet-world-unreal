#!/bin/zsh
# Play the Miami Blue Lamborghini robot <-> car (dev build): the editor binary in -game mode, full screen, the car character
# (-rjchar=car = /Game/RobotJet/Data/Car/DA_Car), on the street, no enemies. Build the C++ module first (open the .uproject in
# Unreal Engine 5.9 once, or Tools/ue/build_editor.sh).
# Transform: the transform button folds the running robot into the car and unfolds the car back into the running robot.
# Switch to the jet robot: Tab / pad D-pad Up (on foot). Quit: Esc menu (or Cmd+Q).
# Engine: Unreal Engine 5.9 at its default place; set RJ_UE to your engine folder if it is somewhere else.
HERE="${0:A:h}"                                   # this file's folder = the project
UE="${RJ_UE:-/Users/Shared/Epic Games/UE_5.9}"
cd "$HERE" || exit 1
exec "$UE/Engine/Binaries/Mac/UnrealEditor" "$HERE/RobotJetWorld.uproject" \
  -game -fullscreen -NoSplash -rjchar=car -rjspawn=Street -rjenemies=0
