# lambo_transforms: the car's transformations finished in the game, the V12 in Drive (Lambo finish round, wave 2, role "transforms")

Started Mon 2026-11-30 13:15. Brief: `docs/briefs/lambo_finish/lambo_transforms.md` (+ BASE.md, PLAN.md). Owns: all C++
(`Source/**`) from world's final commit bb39db9 on, `Config/*.ini`, `Tools/test/**`, the "Lambo finish" section of
`docs/build/cpp_interfaces.md`; after carmesh's final commit (64ff031): `import_car_robot.py`, `reimport_car.sh`,
`make_config_car.py` (the clips role RUNS reimport_car.sh r9D, never edits it). Outputs: `Saved/RJTest/ltrans/`, runs `Saved/RJTest/tf*`.

## Status (15:58): DONE. Final build tf_b17 (15:29), commit 4798682; final gate tg3 PASS; renders rtf3 on tf_b17 looked at
Content: r9D as re-imported by clips at 14:07 (make_config_car 14:07:57; no import since). Every number below is on that content.
- [x] 6. **V12 in Drive** (RJCarCharacterTf.cpp TickVehicleLoops: 12 bands, limiter, off-load + LPF, launch floor, tyre_roll /
      tyre_squeal / air_rush, gear_shift once per change >= 0.35 s, car_land_* / car_fold_land / car_wall_hit with fallbacks; no robot
      hum in Drive). Rule 42e: sound rpm within 0.66 % of the model on every steady row (car_fold_run_R 303 rows), car_cycle 12 gear
      changes = 12 gear_shift cues; 42k PASS (the Drive landings' keys)
- [x] 7. **clip-end events**: the fold's `lock` fires with lock_ground at the switch (FlushClipEnd; layers on world time), the ground
      unfold's unfold_lock at the end of its last swap (0.604 s); rule 7 PASS on every fold / unfold
- [x] 8. **deny**: the blocked dash and a press on a > 30 deg face: `deny` cue + fold_deny:<why> (car_fold_stand rule 8 PASS)
- [x] 9. **lamps**: per-stage MIDs (StageFade / LampOn only where the car master has StageFade); LampOn 0 only when Dead (rule 9)
- [x] 10. **cruise-hold** (A2, pad) and **run-hold** (A16): rules 10c / 10r PASS (car_fold_run_R, car_relatch, car_unfold_*). The pad
      scenarios drive the real controller (Slate pad): their axes now go ONCE per frame into PlayerInput (Slate's route reports an
      unbound axis unhandled although it delivers it, so the old viewport fallback summed two samples: RT read 2.00). **A15 latch
      order fixed** (ARJPlayerController: the car-entry / foot-entry latches are set BEFORE the maps read RT / LT; set after them the
      first Drive frame took the held RT as throttle and ended the cruise-hold): car_relatch 10c FAIL -> PASS, a15 PASS (RT input 0
      over all 91 held rows; rule a15 now judges in_boost: under the cruise-hold the pedal is the cruise's own)
- [x] 1. **r9D in the game**: missing roles = the jet's 5 empty (pivot_l / _r, kick_front, strafe_l / _r), unexpected none, UnfoldFall
      = A_UnfoldFall (make_config_car 14:07 `checks.missing_roles`; the game logs no missing role); mesh_stage41 absent (r9D has 3
      stages); wheels ok (WB 2.7217 m, radii 36.3 / 37.3 / 38.7 / 38.8 cm, 4 spin-blur rims); sockets CarGun_L / _R, Muzzle_R and the 4
      WheelHub sockets added (import_car_robot.json), the car's guns fire from CarGun_L / _R (rule a9:muzzle). StageFade ramps from
      the stage intervals = the sidecar's stage_fade on all 6 clips. **Seams in the game** (the visible centroid's frame step outside
      the range of its two neighbours; a velocity change at the switch stays inside it): unfold -> run **0.00 cm** (car_unfold_15 x2),
      A_UnfoldFall -> A_FallPose **0.00** (the 5 cm sideways FallPose offset absorbed by PlayClip), car -> air unfold 0.00-0.10, fold
      start (A_Run -> A_FoldDrive) 0.5-1.7 cm = A_Run's own frame-to-frame variation (inside A_Run p95 1.7-1.9 cm, max 5.2: its
      1/24 s centroid grid), unfold -> roll chain 0.6-1.9 cm (A_LandRoll's own p95 5.7-20); rule 8 (1/24 s, 2 cm) PASS everywhere.
      Script: `Tools/test/tf_seams.py`
- [x] 2. **the fold's touchdown keeps the speed** (bFoldLandKeepsSpeed): car_fold_land:16.03:16.03 (0.0 %), sparks at the front axle /
      middle / rear axle, the shake kept; rules 14 / 28 / 29 PASS (car_fold_run_L / _R, car_cycle x3, car_fold_stand, car_relatch)
- [x] 3. **air unfold** (StartAirUnfold): car_unfold_air (ramp apex 40 m/s, a 12 m roof edge at 20 m/s): unfold_lock at the reach,
      the fall, the roll chain, the run; rules 30 / 31 / 39t PASS
- [x] 4. **StageFade hand-over**: both stages opaque on the frame that crosses the solid key; rule 31 PASS on every fold / unfold
- [x] 5. **camera**: TickTfCam blends the robot rig and the chase rig (pivot on the clip's centroid) in real time; rule 39t worst turn
      0.44 deg/frame, height step 13.4 cm/frame (the fold hop), PASS
- [x] 11. **jump** (shared path): the double take-off sweep is gone. **The jet's jump changed** (car_jump on -rjchar=jet, the old
      code rebuilt for the measurement, tf_b12old vs tf_b13): the take-off no longer lifts the capsule twice: apex of the centroid
      309 -> 283 cm (standing) / 311 -> 288 cm (running), air time 1.57 -> 1.53 s / 1.48 -> 1.45 s, the take-off frame's body step
      26 -> 12 cm (rule 23 spike 19.6 cm at the take-off -> none); feet / hands unchanged (the fall pose's crossfade). The car robot:
      apex 183 -> 173 cm, air 1.22 -> 1.20 s. No jet suite scenario jumps (rule J below). TickFall's hold / loop x f for the car;
      **crash (f)**: the limbs start on their trailing direction, ease 0.15 s: car_crash_60 41/41, angle_60 42/42, 97 124/124
- [x] **T1 (lead 14:25; clips' evidence): rule 8 A_Idle -> A_Walk** = the acceleration lean rotated about the ROOT. New seam
      `LeanPitchAboutCentroid()` (car only): the lean's pitch turns the body about the posed centroid (kicks and turn roll stay about
      the root). car_switch t 9.433: +3.36 -> **+1.76 cm** (limit 2.0; the clips model without the lean predicted +1.76), melee_combo
      t 1.783: +2.67 -> **+0.78**. **Rule 24 walk start** (tf3_car_jump t 4.28): 30 cm -> 21.5 cm with the car band below + the lean
      pivot -> **7.8 cm** with the car's foot lock 3 frames ahead (below)
- [x] **Rule 24 band for the car** (lead 14:32): `Tools/test/rules_p46_anim_car.py` (a car copy, loaded by check_rules_car.py; the
      jet's rules_p46_anim.py untouched, BASE.md rule J): 12 x s = 7.3 cm on car robot rows. On tf9_car_jump the jet file says 27.9 cm,
      the car copy 21.5 cm.
      Evidence (clips' Job 2): the car's walk / run foot_flat windows are the jet's in phase (walk L 0.065-0.369 vs 0.060-0.369; run
      0.076-0.304 vs 0.075-0.308); the car's feet are the jet's x s, so its lower swing foot entered the jet's 12 cm band at walk phase
      0.935 (0.13 of a cycle before its flat window), the jet's at 0.028 (0.03 before); with 12 x s the car's band starts where the
      jet's does. Jet rows keep 12 cm (check_rules.py unchanged)
- [x] **T3 (lead 14:25): rule 27 (g)**. (a) The car's HEAD row is judged against the TORSO's back surface (89.8 cm behind the torso
      pivot along the back: the head joint may not be lower; the joint itself is rigid 49.6 cm behind / 157 cm above the pivot, so
      flat on its back it always sat ~50-55 cm "below the torso"); the 4 limb rows keep 50 cm. (b) 30 m/s was a C++ fault: the head
      target flips to the far side of the back during the short A17 hop and TurnToward's fallback axis lay in the plane of head, target
      and back (the head never turned); plus the align window predicted the touchdown without gravity (0.93 s, really 0.36 s). New seams
      (car only): `CrashHeadAboutBack()` / `CrashHeadTurnMaxDeg()` (720 deg/s about the back axis), `CrashBallisticAlign()`. Touchdown
      rows: 30 m/s back.z -0.78 -> **-1.00**, head axis z -0.63 -> **+0.08**, hands -83 / -93 -> **+86 / +64**, head -137 -> **-36** (back
      surface -90); 60 / 97 / angle_60: head -44 / -46 / -43, hands and feet all above, back-first 41/41, 124/124, 42/42. Rule 27 PASS on
      all four. (c) (f) = item 11 above
- [x] **T4** (unfold -> landing-roll entry): kept the 3-frame (0.06 s) crossfade; my 960 px render rtf1 (every frame 10.85-11.28,
      MP4 frames 650-673) shows stride -> dive -> roll with no leg pop
- [x] `melee_combo:20:T:car` added to suite_car.txt (rule 8 PASS, rules_car drive gate skips it: on foot)
- [x] **renders** rtf2 on tf_b14 (14:51-14:59, hidden 960x540, `Saved/RJTest/ltrans/rtf2/`: MP4 + overview sheet + swap sheet each,
      frames deleted): car_fold_run_L / _R, car_unfold_15 / _40 / _97, car_unfold_air (every frame), car_cycle, car_drift_L,
      car_switch (20 fps); all looked at. Fold: the hop, the car lands with sparks + dust (68-69 km/h), accelerates (car_cycle through
      gear 5 to 253 km/h); the pad fold's cruise-hold at 57-58 km/h; unfolds at 54 / 144 / 349 km/h: the run, or the roll chain then
      the run; air unfolds off the ramp apex (145 km/h) and the 12 m roof edge (73 km/h): fall, roll, run; every swap shows both stages
      opaque on one frame (43+34 1.00 / 1.00, 34+32 1.00 / 1.00); the orange streaks over the robot at car_unfold_air 7.97-8.0 s are the
      roll chain's sparks (A_LandRoll_Tuck footstep_hard; checked frame by frame). rules_car on the rendered CSVs: 0 FAIL, except
      car_switch 41b / 41f = the render stops at 26 s (the 'room' case and swaps 3-10 come later; the 60 s headless run judges them)
- [x] **gate tg2** (tf_b14, 14:59-15:21): rule J **58/58 identical** (golden exact, `Saved/RJTest/ltrans/tg2_j_golden.txt`), jet rule FAIL
      rows 0, jetdef **5/5 identical**; the car suite (66 items) found: car_enemies rule 8 (below), car_fold_stand rules 8 / 28 / 29 (the
      lean pivot's offset was stored by TickPose from the fold clip's centroid and used with the car pose's after the switch: 3 cm at the
      switch; now computed from the centroid PosedCentroidLocal returns) and rule 24 (the standstill dash start, 28 cm, also on tf6),
      car_crash_drop rule 27 (f) 26/33 (item 11's limb start on a ground crash), car_fold_run_L 39t (the camera rule counted the body's
      take-off hop as a camera step: the camera moved -1.6 cm while the body rose 13.7 cm), and 42e / 42k on the 40 proxy items (no V12
      on DA_CarProxy: the rules now read the def from the game log). Fixed in tf_b15-b17 (below); tf13 (10 items) 0 FAIL
- [x] **car_enemies rule 8** (the world role's baseline finding): the car's body box spawned over an enemy at the fold's switch and its
      start-penetration push moved the car 44 cm in one frame. URJMovement::CarProbeMove (car only): a character the box starts inside
      is no wall: moving away no contact, moving into a ram without the push. Rule 8 PASS
- [x] **rule 24 car starts**: `FootLockAheadFrames()` 3 for the car (the jet 1): car_fold_stand's standstill dash 28 -> **14.3 cm**,
      car_jump's walk start 21.5 -> **7.8 cm**; car_cycle 0.9, car_fold_run_L 4.0, car_unfold_40 1.9 cm worst
- [x] crash seams of the car on WALL hits only (head about the back / 720 deg/s / ballistic align, and item 11's limb start): car_crash_drop
      back-first 28/33 again (= the b21 baseline), 30 / 60 / 97 / angle_60 unchanged (PASS)
- [x] **gate tg3 = the final gate** (tf_b17, 15:29-15:48): rule J **58/58 identical** (golden exact, jet rule FAIL rows 0;
      `Saved/RJTest/ltrans/tg3_j_golden.txt`), jetdef **5/5 identical** (`tg3_d_golden.txt`), the whole car suite **66 items: 0 FAIL**
      (rules_car 1585 results, 75 PENDING = the world role's 42b / proxy PENDING rows; check_rules_car 0 FAIL;
      `Saved/RJTest/tg3c_rules*.txt`)
- [x] **renders rtf3 on tf_b17** (15:48-15:56, the same 9 runs, `Saved/RJTest/ltrans/rtf3/`, frames deleted): looked at (fold_run_L,
      unfold_air, switch, cycle sheets; the rest by their rules): the same sequences as rtf2 (fold, the landing in dust at 77 km/h, gears
      to 245 km/h, unfold, roll with sparks, run; the switch cases incl. the downed crash and the get-up); rules_car on the rendered CSVs
      0 FAIL except car_switch 41b / 41f (the render stops at 26 s; the 60 s run of tg3 passes them). Rendered runs are paced by real
      frames, so a bot's press can land ~0.5 s apart from rtf2 (the fold at 6.0 vs 6.3 s)

## Findings for other roles
- clips: none open (A_LandRoll's first-dive foot jump was the game's entry, T4, fixed here; rule 24's walk start was T1 + the band)
- car_enemies rule 8 (baseline b21): A_FoldDrive_L -> A_CarPose 99.9 cm in 1/24 s = a ram contact (`car_hit:4 pawn`) on the switch
  frame moved the car 44 cm, not the fold (a flat fold's switch is 26.6 cm/frame = v dt)
- melee_combo (car) reports (not fails) in-place landing / punch contacts sliding 68-333 cm (A_LandLight crossfade + the punch lunge):
  the open P46-repair item, as on the jet

## For the lead
- The jet's jump changed (numbers in item 11): apex -26 cm (-8 %), air time -0.03 / -0.04 s, no take-off pop. JC should know.
- Rule 8's car margin at a walk start is now 0.24 cm (1.76 of 2.0): the rest is the capsule's start + the walk's mid-stance entry
  (clips: no clip lever); a jerk-limited end of the start acceleration (car only) is the next lever if it ever fails

## Re-run
    Tools/ue/build_editor.sh <tag>
    RJ_BASE_RULES=check_rules_car.py RJ_RULES=rules_car.py Tools/test/run_scenarios.sh <prefix> car_fold_run_L:32:T:car \
      car_fold_run_R:44:T:car car_fold_stand:24:T:car car_unfold_15:24:T:car car_unfold_40:26:T:car car_unfold_97:30:T:car \
      car_unfold_air:24:T:car car_cycle:66:T:car car_jump:14:T:car car_slow_roll:12:T:car car_relatch:20:T:car melee_combo:20:T:car
    (a 5th item field `render` runs that item as a hidden rendered run)
    Tools/test/render_tf.sh <prefix> <outdir> car_fold_run_L:16:T:car:0.0167 ...   (sheets + MP4, frames deleted)
    Tools/test/gate_tf.sh <prefix> all      (rule J + jetdef + the whole car suite; markers in Saved/RJTest/ltrans/)
