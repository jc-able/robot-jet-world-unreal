#!/bin/zsh
# Play the jet robot (dev build): the editor binary in -game mode, full screen, the robot <-> fighter jet (-rjchar=jet), on the
# launch-tower roof, with enemies. Build the C++ module first (open the .uproject in Unreal Engine 5.9 once, or
# Tools/ue/build_editor.sh). Controls: HOW_TO_PLAY.md. Switch to the Lamborghini robot: Tab / pad D-pad Up (on foot).
# Quit: Esc menu (or Cmd+Q).
# Engine: Unreal Engine 5.9 at its default place; set RJ_UE to your engine folder if it is somewhere else.
HERE="${0:A:h}"                                   # this file's folder = the project
UE="${RJ_UE:-/Users/Shared/Epic Games/UE_5.9}"
cd "$HERE" || exit 1
exec "$UE/Engine/Binaries/Mac/UnrealEditor" "$HERE/RobotJetWorld.uproject" -game -fullscreen -NoSplash -rjchar=jet
