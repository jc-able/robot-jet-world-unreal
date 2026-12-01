# Brief: cpp_gameplay (all C++: character, movement, transform, animation runtime, camera, input, HUD, audio/FX hooks, tests)

Read first: `docs/SPEC.md` v2 (all; sections 2-4 and 8 are yours), `docs/INTERFACES.md` (B, E mapping, G are yours),
`docs/reference/ue_cpp.md` (your predecessor's probe), `docs/reference/gaps.json` and the critiques in
`docs/reference/spec_critics_v1.md` (B1 boundary steps, M5 quaternion attitude, M6/PF-05 mouse-aim rig, M7 component tree and
capsule resize, M8 low unfold, M11 CalcVelocity, M12/PF-11 foot IK, M13 collisions, PF-01 phase-matched fold entry and
acknowledgement, PF-02 input re-latch, PF-08 dive entry, PF-13 jet collisions, PF-14 roll path check, PF-16 camera, PF-19 pre-warm).
`Source/RobotJetWorld/` holds the probe classes (Probe*), which compile. Rename to the RJ prefix and grow them.
Prior art (read only): `~/SuperHorrorMario` (native anim proxy, HUD, test flags), `~/NuketownFPS/unreal` (pad tests, packaging),
`Tools/reference/design_research/MouseFlightController.cs.txt`.

## Order
1. FIRST (aim for < 45 min; compile; commit; write `docs/build/cpp_interfaces.md` with exact names): INTERFACES G data
   classes (`URJClipData`, `URJGameConfig`, `URJAudioCues`, `ARJInstanceActor` with the CollisionProfile parameter,
   `URJEditorLib::SetWorldPartitionStreaming` WITH_EDITOR, the structs), the collision profiles/channels in DefaultEngine.ini
   (SPEC 2.8), the fixed config path `/Game/RobotJet/Data/DA_GameConfig` + `DirectoriesToAlwaysCook=/Game/RobotJet/Data`, the
   renamed game mode path in DefaultEngine.ini, and the SPEC 3 component tree on `ARJCharacter` (empty mesh slots are fine).
   Then create the marker file `docs/build/CPP_INTERFACES_READY`. Keep these stable afterwards (add, don't rename).
2. Robot movement (SPEC 2.1): real size, step 150 cm, walkable 30 deg, custom CalcVelocity turning (0.6 g lateral cap, brake to
   turn, reversals), default input = run, walk modifier, stick snapping, rate rules, lean about `root`, planted stop.
3. Animation runtime (SPEC 3): native proxy, locomotion blend with phase sync, transform clips CUT in from matching poses,
   per-stage visibility + NoseBend + events from the pose's own clip time, boundary capsule sweeps, foot IK (two-bone on
   THIGH/SHIN/FOOT to `ik_foot_*` projected on the ground), leader AlwaysTickPoseAndRefreshBones, followers attached to the
   leader, pre-warm at spawn.
4. Transforms (SPEC 2.3, 2.4): fold variants L/R level/dive with phase-matched entry, edge rule, acknowledgement on the press,
   re-press lockout, one queued reverse, dash 10 m/s^2 (+ blocked-dash hop-fold behind a switch), air fold, take-off vz,
   switch_t hand-off with end_body attitude, dive entry bending, throttle from max(ignite, switch_t), input re-latch; unfold:
   acknowledgement, brake phase above 28 m/s (5 g cap, nose on path, engines idle), unfold from the current attitude, no
   nose-up, roll-out of bank, low-unfold hop after the jet stage hides, righting by roll, fall with air steering and terminal
   speed, fall loop. Q1/Q2 alternatives behind config switches (`[/Script/RobotJetWorld.RJTuning]` in DefaultGame.ini).
5. Landing (SPEC 2.5): sub-frame swept touchdown, branches roll / light / heavy / water, roll path check, rate clamp, zero
   braking, steering back from 482, stagger on a big hit, NO skid.
6. Jet (SPEC 2.2): quaternion attitude, energy model, neutral throttle to cruise, MouseFlight rig + pad layout, collisions with
   the nose sphere, pull-up assist rules, ceiling/edge, reset key.
7. Camera (SPEC 2.6), HUD (2.7), settings (2.9), audio player (INTERFACES E incl. the event->cue mapping, loops pitched by
   throttle/speed, surfaces by physical material or trace), FX spawner (INTERFACES F, surfaces), exposure by altitude, the
   limiter config line, camera kicks and pad rumble on impacts.
8. Test harness (SPEC 8): `-rjbot=<scenario>`, `-rjlog=<file>` (per-frame CSV: t, mode, clip, clip_t, stages visible,
   centroid world pos, centroid speed_h, vz, pitch, roll, AGL, input), `-rjshots=<dir> -rjshotevery=<s>`, `-rjquit=<s>`,
   `-rjspawn=<name>`, `-rjmap=<map>`; every scenario of SPEC 8 incl. the film replay and the held-input probes;
   `Tools/test/check_rules.py` checks SPEC 4 rules 1-8 from the logs. Deterministic with `-FPS=60 -Deterministic`.

## Rules
- Compile ONLY with `Tools/ue/build_editor.sh <tag>` (background; poll `Saved/BuildLogs/<tag>.status`). Never leave a broken
  build: fix a failed build before anything else. Game runs with `Tools/ue/run_game.sh <tag> null|render ...`.
- Commit after each working milestone (`git add Source Config/DefaultEngine.ini Config/DefaultGame.ini Config/DefaultInput.ini
  Tools/test docs/build/cpp_interfaces.md docs/build/CPP_INTERFACES_READY && git commit -m ...`); never touch others' files.
- Until the real assets exist, test logic headless with placeholders. When `Content/RobotJet/Data/DA_GameConfig` appears
  (ue_content), switch to it and test with the real clips.
- MCP server stays off (project setting); pass nothing for it. Stop only PIDs from your own .pid files.
- Write a simple complete version early, then iterate in small compiled steps. Structured report at the end.
