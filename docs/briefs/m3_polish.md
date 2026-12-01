# Brief: m3_polish (last gameplay fixes before JC plays)

You own, for this pass, the C++ side (`Source/` EXCEPT `Private/RJCharacterCamera.cpp`, which m3_look owns this pass;
`Config/DefaultGame.ini`, `DefaultInput.ini`; NOT the rendering section of DefaultEngine.ini), `Tools/test/`,
`docs/build/cpp_interfaces.md`, and in content only `Tools/ue/content/make_config.py` + its DA_GameConfig. m3_look works in
parallel on the look (lighting, post-process, materials, camera); the build is shared: compile only through
`Tools/ue/build_editor.sh`, never leave it broken, and if it breaks in a file you do not own, wait and retry. Read `docs/SPEC.md`
v2.1, `docs/INTERFACES.md`, `docs/build/cpp_interfaces.md`, git log, and the open items below. Work through them in order;
compile/run only through the `Tools/ue` helpers; commit after each working item (only your files).

## Items (lead's list + the capture check's findings; m3_look owns lighting/post/materials/camera this pass)
1. **Default spawn:** without `-rjspawn`, the game must start on the launch-tower roof (PlayerStart tag `Roof`), never a random one of
   the 7 L_World starts (pressing Play started on the Coast).
2. **Ground wall hit:** a robot running into a wall at 20.5 m/s stops dead in 2 frames, snaps A_Run -> A_Walk and stays pressed into
   the wall. Natural response: a stagger/stumble (short body kick + absorb), sparks + `wall_hit`, keep some speed (bounce ~0.3 along the
   normal, slide along the wall at shallow angles), then let the player turn away; no instant freeze, no standing pressed into walls.
3. **Spawn pre-warm visible:** dust, debris chunks and a white puff stay around the robot ~1-1.5 s after the fade at every start, even in
   mid-air. Pre-warm off-screen (far below the ground / at zero scale / hidden) or hold the fade until they are gone.
4. **Character grey after load:** the robot showed untextured (grey) briefly ~3 s after load: force the 36 character textures resident
   and keep the fade until the character materials are ready.
5. **NS_FootGrass in DA_GameConfig** (`foot_grass` slot via make_config.py + its WANT list); spawn foot/land dust, debris and chips with
   yaw = travel direction (now ZeroRotator); `NS_SnowPuff` landing size (pass Scale or scale the spawn).
6. **Lean while sliding along a wall:** compute the visible lean from the actual lateral acceleration of the velocity (the robot held a
   19.6 deg lean for 1.4 s while its path was straight along a wall).
7. **No-room landing at >= 12 m/s forward:** braking to 0 in 0.25 s reads as a slam stop against JC's "land and roll with forward
   momentum": make it a forward stumble that sheds the speed over ~1 s / a few steps (feet planted, no skid), then run or idle.
8. **Vista start:** `ground: false` in test_starts.json must be an AIR start (spawn as a jet), not a robot in free fall.
9. **Film bot path on L_World:** after the street landing the film bot runs into roadside trees/buildings and its level fold hits a
   building: adjust the film scenario's steering on L_World so the capture shows the clean film sequence (test-only).
10. **Hitch check:** print `n/a` instead of 0.0 when every frame was skipped (shots every 2nd frame).

## Verify
Headless suite + check_rules (all rules pass); rendered film on L_World with a contact sheet; one rendered forest_run sheet; a
rendered ground-wall-hit sheet. Structured report with numbers and paths.
