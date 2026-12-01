# Brief: m1fix_cpp (fix pass on the C++ gameplay before Milestone 1 goes to JC)

You own `Source/`, `Config/DefaultEngine.ini`, `DefaultGame.ini`, `DefaultInput.ini`, `Tools/test/`,
`docs/build/cpp_interfaces.md` (same as cpp_gameplay, which has finished; read its report in `docs/build/cpp_interfaces.md` and
the git log). Read `docs/SPEC.md` v2.1 and `docs/INTERFACES.md` (E is v2.1). The lead looked at the rendered runs
(`Saved/RJTest/rprobe_shots`, `rfilm2_shots`): the film run reads right; the held-input probe does not.

## Fixes, in priority order (compile with `Tools/ue/build_editor.sh`, commit after each working step)
1. **Drone follow camera (JC P26/P30: "A drone follow camera ... slightly higher").** Holding A/D/S (or any stick direction)
   must not leave the robot running across or toward the camera for long. Latch the move direction in WORLD space when the input
   starts (re-latch only when the input direction changes by > 30 deg or is released), so the camera can turn without turning the
   input; after 0.5 s of steady movement input and no look input for 1.5 s, swing the camera yaw behind the velocity at up to
   ~90 deg/s (eased), for ANY input direction (replace the 45-deg-only rule). Mouse/right-stick look always wins while used.
   The result: hold A -> the robot turns left and runs, and within ~1-1.5 s the view is behind it again. Same for the jet's pad rig.
2. **Lean:** keep the physics (0.6 g cap, brake for sharp turns), but cap the VISIBLE lean at 20 deg (an 8 m robot banking 30 deg
   reads as falling); lean pivot about `root` as now.
3. **Dive edge window:** `URJTuning::DiveEdgeDist` default 900 cm (one stride: each foot's take-off points are ~9 m apart), keep the
   rule that a dive fold never finishes over the roof (fall back to the level fold or the air fold after leaving the edge).
4. **Small items from the build:** walk/run phase sync `phase_walk = phase_run - 0.0833`; heavy landing only when horizontal
   < 8 m/s (SPEC 2.5 as amended; fast falls with forward speed roll with impact FX scaled by vz); A_FallLoop -> landing crossfade
   0.15-0.2 s; audio mapping exactly per INTERFACES E v2.1 (roll at the roll-branch touchdown; shoulder_hit -> nothing;
   roll_contact > 0.083 s after the shoulder hit; engine_cut, jump, wall_hit, skid_scrape, flyby triggers); `FRJSoundLayer`
   gains a `Variants` array (rotate per trigger) and tell ue_content's import in your report; a test start for the water strip
   (`-rjspawn=water` -> (38000, 0, 405) cm on L_Test); rule 8 checked on the sidecar's 1/24 s grid (or interpolate the centroid
   from the posed bones instead of the rows).
5. **Not yet built:** the two-step planted stop; stance-foot locking while turning (pivot about the stance foot); Doppler on jet
   sounds; pre-warm at spawn + a check that the first fold, ignition and landing in a fresh process have no frame > 33 ms (log the
   max frame time per event in the -rjlog CSV); a synthetic pad test through Slate (NuketownFPS NkPadTest approach) so the pad path
   is tested like a real controller, not only through the bot input.
6. Map defaults: keep `L_Test` as GameDefaultMap/EditorStartupMap for now (ue_content will report when L_World is ready);
   enable the MasterSubmix line (`/Game/RobotJet/Audio/SM_Master` exists).

## Verify yourself before finishing
Run `Tools/test/run_scenarios.sh` (headless) + `check_rules.py`, then RENDERED runs of the keyboard and pad held-input probes and
the film scenario (`Tools/ue/run_game.sh <tag> render -rjbot=... -rjshots=... -rjshotevery=0.3`). Make contact sheets
(<= 1600 px; at most 15 image Reads) and confirm with your own eyes that holding each direction ends with the camera behind the
robot within ~1.5 s, that the lean looks natural, and that the film run still reads right. Report numbers (camera-to-velocity yaw
angle over time per probe segment from the CSV) and the sheet paths.

## Rules
Engine runs only through the helpers (lock + memgate, background, poll). Another agent (ue_content, world stage) uses the same
lock for long commandlets: be patient (use `ue_lock.py --wait` if you need your own commands). Commit only your own files. Never
pkill. Images <= 1600 px. Write early, iterate in small compiled steps. Structured report at the end.
