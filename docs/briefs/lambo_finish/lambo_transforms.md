# Role "transforms" (wave 2): the car's transformations finished in the game, the V12 in Drive

Lead: the Mon Nov 30 2026 session (JC's P68 "Go ahead and complete the project."). Status file: `docs/status/lambo_transforms.md`.
Rules: `docs/briefs/lambo_finish/BASE.md` (all of it), the plan and contracts: `PLAN.md`.

## Read first (in this order)
1. The wave-1 status files: `docs/status/lambo_world.md` (+ the "Lambo finish" section of `docs/build/cpp_interfaces.md`),
   `lambo_moves.md`, `lambo_fold9.md` (+ `~/MiamiBlueTransformer/07_chain/car/judge9.md`, `recheck9.md`), `lambo_sound.md`
   (sections "The engine model" and "Events"), `lambo_look.md` (section "For transforms").
2. `~/MiamiBlueTransformer/12_game/spec/SPEC_LAMBO.md` 2.10-2.11, 3.3, 3.4 (cruise-hold, run-hold), 3.6-3.8, 4.3 (rules 28-44),
   4.4, 4.5; and `spec_v23_notes.md` items 18-22 (D53-D57). THE JUMP FOLD OVERRIDES THE SPEC'S GROUND-FOLD TEXT: the push foot's
   toe-off is the take-off, legs tucked, the fold done in the air within ~0.5-0.65 s of take-off, then the complete car falls
   ~3 m and lands level with sparks and "rolls on at the run's speed (no slowing)". There is no `lower_start` in the jump fold
   clips; rule 44's 0.5 s reads as D57's take-off -> fold-complete time, whatever rules_car.py does today (say what it checks).
3. `docs/status/lambo_ingame_v0.md` (v0: what works, the stand-ins, the re-run commands).

## Owns
All C++ (`Source/**`) from the world agent's final commit on, `Config/*.ini`, `Tools/test/**`, the "Lambo finish" section of
`docs/build/cpp_interfaces.md`. After the carmesh agent's final commit (`docs/status/lambo_carmesh.md`: round tyres and window glass, a patch step inside
`reimport_car.sh`) you may also edit `Tools/ue/content/import_car_robot.py`, `reimport_car.sh` and `make_config_car.py`; after the look agent's final commit you may re-run `Tools/ue/content/look_car.py` (never change its values;
a look problem goes into your status for the lead). Unreal content: the car's only (`/Game/RobotJet/Car/**`, `/Game/RobotJet/Data/Car/**`).

## Work (each item: build, the headless scenario, a rendered run you LOOK at, numbers, commit)
Order: items 6-10 first (they do not depend on the fold's export), then item 1 once `docs/status/lambo_carmesh.md` says "r9D is
in Unreal" (the carmesh agent re-imports round 9 with its tyre / glass patch), then items 2-5 on r9D.
1. **The fold's export tag is r9D** (lead, 12:30: `recheck9.md` approved round 9's D and says it is better than round 8 at real
   speed; contract 4 met). r9D: 351 bones, 3 stage meshes (robot 43, mid3 34, car 32: no 41), 6 transform clips incl.
   `A_UnfoldFall`. The carmesh agent puts it into Unreal with `Tools/ue/content/reimport_car.sh r9D` (the 26 on-foot clips
   re-exported onto r9D's skeleton). You verify it in the game: the run <-> fold / unfold seams (<= 0.5 cm; moves measured 0.000
   against fix9D_final), the missing-role log over every `URJGameConfig` role (only the jet's 5 empty roles; UnfoldFall =
   A_UnfoldFall), the wheels (three stages now), the sockets (CarGun_L / _R, Muzzle), and everything the C++ took from r8B by
   name or by stage count. **Known 5 cm step** (fold9): `A_FallPose` holds its centroid 5 cm off the root sideways (0.91, -4.93
   cm) while `A_UnfoldFall` ends at (0, 0): blend or re-anchor at that switch (car only) so the body does not jump.
2. **The fold lands and rolls on (A14, D53)**: v0 lost speed at the fold's touchdown (16.0 -> 13.1 m/s in the smoke run). Find
   where (the switch, the Drive landing's Kind / Keep law at `RJCarCharacter.cpp` ~1118-1148, air drag) and make the fold's own
   touchdown keep the entry speed within 2 % (`bFoldLandKeepsSpeed` as a C++ default in `URJTransformerDef`, A14). That
   touchdown plays `car_fold_land` (volume 1) INSTEAD of `landing_*`, throws sparks along the underbody / tyre line (the scrape
   sparks of `URJFxComponent::Sparks`, rate from the vz; JC P61: "lands with sparks flying") and keeps the hard-landing shake.
   Rules 28 and 29, car_fold_run_L / _R, car_fold_walk_*, car_cycle.
3. **The air unfold (contract 3)**: F / Y in Drive while airborne (a ramp jump, off a roof edge) plays `A_UnfoldFall` from the car
   pose into the falling robot (`A_FallPose`), then the robot's own air and landing path (rolls by jet rule 20). A press during
   the fold's own fall stays the queued reverse of 3.8. If `A_UnfoldFall` is missing, build the fallback (the hop unfold from its
   `liftoff` key, then the fall pose) and say so. New scenario `car_unfold_air` (ramp at 40 m/s, press at the apex; a drive off a
   roof edge, press 0.3 s after leaving it). Rules 30-33 and 43, no pop on the render.
4. **Stage hand-over fades in the game** (DEVLOG Ch 7 open item; the master's round-8 'handover' fade,
   `Tools/blender/car/master/car_master.py` `fade_weights` / `stage_fade_sidecar`): over each swap overlap of the clip's `stages`
   intervals the incoming stage fades IN under the fully opaque outgoing one, both are fully opaque on at least one RENDERED frame
   at 60 fps at any clip rate (rule 31), then the outgoing one fades OUT under the opaque incoming one; the two opacities add up to
   >= 1 at every time (no see-through, no ghost). Drive look's dithered `StageFade` scalar (`lambo_look.md`, "For transforms")
   per stage mesh through dynamic material instances (the sidecar's `stage_fade` if the export carries it, else computed from
   `stages` with `fade_weights`' rule). Render check: a 4x4 sheet of the fold and of the unfold, 3 frames around each swap.
5. **Camera at fold and unfold** (3.3 + D57 "the chase camera follows the jump"): from take-off to the first Drive frame the robot
   rig blends into the car chase rig in REAL time (smoothstep), the pivot on the clip's visible centroid, so the falling car
   never leaves the frame; the unfolds (ground hop and air) blend back the same way. Rule 39: no step over 6 deg / frame, pivot
   height step <= 15 cm / frame at 60 fps, never inside a prop.
6. **The V12 in Drive** (contract 2; the model, numbers and keys in `lambo_sound.md` "The engine model"; the numbers of
   `SourceArt/car/sound/engine_bands.json` become C++ defaults: a packaged game cannot read SourceArt): through
   `ARJCarCharacter::TickVehicleLoops` (loops fade in 0.3 s on entering Drive, out 0.4 s at the unfold start; low-pass on
   throttle off), `tyre_roll`, `tyre_squeal`, the wind (`air_rush`); one `gear_shift` per gear change (never two within 0.35 s);
   `car_land_light` / `car_land` / `car_land_heavy` for Drive touchdowns other than the fold's; `car_wall_hit` instead of
   `wall_hit` in Drive; the parked pawn plays no loop and no cue (rule 41). Rule 42 on the cue log; no `jet_*` loop on a car run;
   the CSV `rpm` follows the model (car_launch: 0 -> 97 m/s).
7. **Clip events that never fire** (`lambo_sound.md` item 4): the fold's `lock` sits on the clip's last key (t = switch_t = the
   end), so it never plays: fire the events at t >= the end when the fold completes, CAR ONLY (the jet's event loop is unchanged:
   rule J). The unfold clips have no `reach`: play `unfold_lock` when the robot stage is fully in (the end of the clip's last
   swap) unless the clip has a `reach`. Check the winner's sidecars for the same.
8. **Deny cue** (3.6 item 5; `deny` in DA_AudioCues_Car, fallback `ack_fold`): at the `CanHopFold()` false exit (blocked dash,
   standing hop, `RJCharacterModes.cpp` ~416) and a fold pressed on a slope over 30 deg; car_fold_stand checks the cue log and
   that no Fold / Falling frame follows. Use the world agent's switch-cue helper if it built one.
9. **Lamps per form**: the look agent's request in `lambo_look.md` "For transforms" (head and tail lamps in Drive, the robot's
   eye glow on foot, ...) through dynamic material instances; never the jet's materials.
10. **Cruise-hold (A2) and run-hold (A16)** on the pad (3.4, 3.8 table): not in the code yet (`bCruiseAfterFold`,
    `bRunHoldAfterUnfold`: C++ defaults on); car_relatch, car_unfold_15 / _40 / _97 (pad feeds of 4.5).

11. **Found by the world and carmesh roles** (`lambo_world.md` "Findings for other roles", `lambo_carmesh.md`):
    - The jump's take-off pops the limbs for one frame (the jet's shared path: the jet's foot_l 437 cm, hand_l 174 cm; the car
      robot's foot_l 224 cm, rule 23). No jet bot jumps, so the golden never saw it. Fix it for the car robot; if the cause is the
      shared path, fix it there ONLY if rule J stays identical, and report that the jet's jump changed (the lead tells JC).
    - The car robot's falls: `TickFall`'s loop literals are the jet's times (hold 0.15 s, the loop when >= 0.7 s of fall remain,
      the reach back under 0.4 s), so the car robot's 1.2 s jump never reaches the loop and holds A_FallPose 1.18 s (rule 22
      "static fall"): scale them by f for the car (Tu()), the jet's untouched; add a car jump scenario.
    - Rule 8 at A_FoldDrive_L -> A_CarPose: +22 cm at ~16 m/s (car_enemies t ~31.7) on r8B: re-measure on r9D, fix if it stays.
    - The crash's emergency unfold (rule 27 f, J17: <= 0.30 s; JC P46 "very quick ... during a crash") now plays r9D's
      `A_UnfoldFall` (0.567 s; the robot alone from 0.30 s): the world role saw 27 (f) fail after the r9D import. Play it fast
      enough in the crash path (rate or entry key), car only.
    - World's last suite run stopped at 21 of 51 items (disk): run the whole car suite early (`Tools/test/gate_world.sh`) so you
      know the baseline you start from.
    - `-rjdbgcam` does nothing while the car drives (the captures need a fixed side camera on the fold and the drive), and a
      slow-roll scenario (the car at 0.3-1 m/s, under the spin-blur threshold) shows the round tyres.
    The clips role (`docs/briefs/lambo_finish/lambo_clips.md`) fixes the car robot's clip faults (rules 8 at Idle -> Walk, 23 in
    the standing punch, 27 g in the crash fall) at the same time and RUNS `reimport_car.sh r9D` (you own the script; it never
    edits it): its C++ findings reach you through the lead.

## Gates before your final commit
Rule J (58 scenarios + golden diff exact), the WHOLE car suite 0 FAIL (world's rows and yours; rule 6 / 27 (g)(h) included, which
needed the real clips), and rendered runs you looked at: car_fold_run_L / _R, car_unfold_15 / _40 / _97, car_unfold_air, car_cycle,
car_drift_L, car_switch. Numbers in your status. An independent Opus check judges the renders after you: never call a look you
did not see a pass.

## Final message (<= 250 words)
Verdict, commits, the key numbers (speed kept at the fold touchdown, seams, swaps, camera steps, rule 42), what is left, what the
lead must decide.
