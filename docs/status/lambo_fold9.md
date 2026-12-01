# lambo_fold9: round 9 decided (B vs C vs D) + A_UnfoldFall - Mon 2026-11-30

Role fold9 of the Lambo finish round (`docs/briefs/lambo_finish/PLAN.md`, contracts 3 and 4; rules `BASE.md`).
Owned: `~/MiamiBlueTransformer/07_chain/car/fix9*/**`, `Tools/blender/car/master/**`, `SourceArt/car/master/fix9*/**`, export tag
`SourceArt/car/export/r9D/` (+ `07_chain/export_tools/configs/car_r9D.json`); `07_chain/car/judge9.md`, `recheck9.md`.

**Verdict: PASS for the role, the look PARTIAL.** Winner **D** (robot 43 -> mid3 34 -> car 32), approved by its independent Opus
re-check ("switch the game to D: yes"; "D visibly better than B at real speed from the chase camera: yes") -> per contract 4
the game's fold tag is now **r9D** (exported, verified). Not for JC yet (send_to_jc false): a short grey mid3 frame and a
black leg slab remain (below). A_UnfoldFall is in the master and the r9D export (contract 3).

## 1. State found (round 9 stopped at JC's P64, Sun 11-29 ~14:45)
- **C** (43 -> 32, one swap): 8 plan variants `07_chain/car/fix9C/plan_{a..h}`, 5 master tries `SourceArt/car/master/fix9C/try_*`.
  Every try fails SWAPC (43>32 silhouette p95 46.8-47.3 cm, limit 25), COMP (119-157), TUCKMOVE (3.6-4.9 deg), unfold F3.
- **D** (43 -> 34 -> 32): chain `07_chain/car/fix9D` (43>34 meet lab 52, 34>32 lab 73.25; chain gates 19 / 74 FAIL, B 20 / 74),
  master copy with a 3-stage patch; fold failed FEETUP (-13.2 cm) and F11 (1.07); no renders.

## 2. What I did
1. **D finished** (all rules pass on all clips). FEETUP: the robot's own long legs rode round 8's mid1 -> mid3 leg path (made for
   mid1's short legs) and hung under the pitching body (a black slab, k82-k94). New fold option `leg_real_meet=1` (the legs'
   one move ends just before the REAL 43>34 meeting, into the chain's pose at L 50) + `knee_lag=0.35`: FEETUP margin +0.2 cm
   (k105, mid3's own legs; B +1.3). F11: mid3's right door-blade fold tidy in its 6-key solo window -> `fold:0.5`: F11 0 overs
   (worst 0.992). Trials `07_chain/car/fix9D/r9w/try_fold.py` (t0-t20 logs).
2. **D's master patches merged into the live master**, option-gated (`fold_jump.py`: 3-stage meeting floors `vf1_L` / `vf2_L`,
   `leg_real_meet`; `unfold_hop.py`: `leg_chain=3`). **B regression: bit-identical** (`car_master.py` on fix8B with the
   round-8b command -> `SourceArt/car/master/fix9B_regress`: every clip npz array max |diff| 0.0, every json byte-identical).
3. **Judge** `07_chain/car/judge9.md`: D 6.8 > B 5.0 > C 4.8 (weights 4 / 2 / 2 / 2). Real speed, chase: torn chassis fold
   m21-m27 (B) -> m26-m27 (D); unfold m15-m21 -> m15-m17; no pop at any D swap (B fold m27>28 1.30; C m28>29 1.27, unfold
   1.38-1.48). **C dropped**: its one swap cannot meet SWAPC (the robot's plates cannot cover the car body: 47 cm p95 in all 8
   variants) and it reads as a dark robot heap + a pop at real speed.
4. **Finisher**: leg-slab trials (knee_lag 0.4 / 0.45 / 0.55, move_ramp 0.35, hold_min 0.06): the feet must travel ~2.5 m in the
   0.22 s the robot owns its legs; nothing slowed them (fastest leg step 27-39 cm per 120 fps key) without failing TUCKMOVE /
   F11 / TUCK or slowing the fold -> kept. **Render fix** (re-check item 5): `write_master.py` makes every rotation track (groups
   and parts) hemisphere-continuous key to key; the white shin flash at quarter speed (fold k81-82, unfold j103-j133) is gone
   (pop scan k80-83 1.40 / 1.37 -> none). **`--rules-only` fix** for A_UnfoldFall (no `act` needed).
5. **A_UnfoldFall** (contract 3, SPEC 2.11): `Tools/blender/car/master/unfold_fall.py` (new), rules kind `unfoldfall`
   (`clip_rules_car.unfoldfall_rules`: F1, F2 (starts on A_CarPose, ends on A_FallPose key 0 at 0.0 cm, shape with the
   centroid aligned), AIR (stored centroid over the root = (0, 0, 244.55 cm) exactly, the root never rotates), F11, SWAP, SWAPC,
   COMP (before the protected end; the fall pose's own 2 gaps of 2.7 cm CR_016 / CR_025 reported for P12), QUICK, LEGMOVE),
   sidecar (`air` phase, boundary at t 0 `[c_car 58.38, AIRZ 244.55]`, events unfold_start 0.0 / switch_t 0.267 / tuck = reach
   0.55 s, stages, stage_fade, `end_pose` with the A_FallPose sha256), `car_master.py --fall default|k=v,...` (game master
   marker, preview CARFALL -> UNFOLD_FALL -> FALLHOLD, renders `unfoldfall` chase + side). D: 0.567 s, robot alone 0.267 s,
   F11 worst 0.95, SWAPC 9.7 / 8.1 cm. It ends on `SourceArt/car/p12_retarget/r8B/clips/A_FallPose.json` key 0, sha256
   f2dc9a3f... (moves: unchanged since 10:30).
6. **Independent Opus re-check** `07_chain/car/recheck9.md` (+ fold9's addendum): PARTIAL; switch the game to D: yes; D visibly
   better than B at real speed: yes (in-between on screen 0.125 s vs 0.325 s; fold 3 frames vs 7; unfold 4 vs 7); rules re-run
   on copies byte-identical.
7. **Export r9D** (contract 4; the committed P11 tools unchanged, `07_chain/car/fix9D/r9w/export_r9D.sh`, snapshot from
   `SourceArt/car/master/fix9D_final`, master sha256 in `_input/SHA256SUMS`): 351 bones (root + body + 22 groups + 325 part bones
   + 2 ik), meshes SK_CarRobot43 39,148 / SK_CarStage34 38,560 / SK_Car32 37,730 tris, slots MS_Car43 + MS_CarLamp, MS_Car34 +
   M_Graphite_Mech_34, MS_Car32 + MS_CarLamp; clips A_FoldDrive_L/R, A_CarPose, A_UnfoldRun_R/L, **A_UnfoldFall** (no spec role
   missing). Fresh-Blender verify: round trip worst 0.0147 cm (all 6 clips), junctions pass, shape with the centroid aligned
   (A_Run k80 / k34 -> folds 0.003 cm, folds -> A_CarPose 0.009 / 0.103, A_CarPose -> unfolds and -> A_UnfoldFall 0.62 (r8B
   0.36), unfolds -> A_Run k28 / k74 0.005 / 0.009; the 186 cm root-space steps are the ground <-> air rule, by design),
   wheels on circle 0.0006 cm,
   contact z pass, CarGun sockets pass. `visibility_6keys` false = A_UnfoldFall key 27, the first key of the 34>43 hand-over
   (master 34, sidecar 34 + 43 at fade 1/3): the known exporter rule (r8B's note), the runtime uses intervals + stage_fade.
   Centroid sign: key 0 sidecar y -3.65 = FBX UE y -3.648 (bSidecarYIsUE = true stands); later rows differ by D's D46 offset
   (x 4.9, y 5.0 cm, constant from take-off), by design.

## 3. What JC would still see (D, real speed, chase; recheck9)
1. [blocker for showing JC] mid3's grey open chassis: fold m25-m27 (k95-k105; m26 with the black tyre slab C3_023w + C3_033),
   unfold m15-m18, A_UnfoldFall m10-m12. Same mid3 mesh as B, now ~half as long.
2. [major] the robot's left lower leg (SHIN_L CR_010, tyre CR_001, feet CR_012 / CR_009) swings back at the camera as a black
   slab, fold m24-m25 (feet 19-27 cm per 120 fps key).
3. [minor] black shin tyres under the robot in the unfold (m18-m30); the arm blade flares from behind (m18-m19, as B).
Next-round ideas (recheck9): hold 43 over the mid3 window so mid3 never shows alone; close mid3's teal skin; route the left
lower leg up and over.

## 4. Game-side re-import (for transforms / moves; never done here: no Unreal)
- New skeleton: 351 bones (r8B 424); stage meshes 43 / 34 / 32 (SK_CarStage41 and M_Graphite_Mech_41 / MI_Graphite41 go);
  the runtime stage list comes from the sidecars (`stages`, `stage_fade`).
- Clips: the 6 transform clips of r9D; the role UnfoldFall -> A_UnfoldFall (`make_config_car.py` maps it automatically).
- The 26 loco clips must be exported onto r9D's skeleton: moves' one command `Tools/ue/content/reimport_car.sh r9D` (needs
  `configs/car_r9D.json`, now present); moves measured the run seams against fix9D_final at 0.000 cm.
- DA_Car: AirCentroidZ 244.55, bSidecarYIsUE true; the fold's take-off vz from the sidecar (`takeoff_vz_cms`).
- A_UnfoldFall -> A_FallPose: shapes match at 0.0 cm; A_UnfoldFall ends with the visible centroid at (0, 0, 244.55) over the
  root (spec 2.11), the loco A_FallPose sidecar has it at (0.91, -4.93, 244.55): a 5 cm xy root-space step at that switch
  unless the game re-anchors on the centroid or P12 zeroes A_FallPose's xy (moves / transforms to decide).
- If the lead keeps r8B instead: build fix8B + `--fall default` (the regression command) and export A_UnfoldFall additively.

## 5. Review videos (960x540 H.264)
- **Final D (the game's r9D)**: `SourceArt/car/master/fix9D_final/review/`: fold_chase, fold_quarter_{chase,side}, landing_*,
  unfold_* (R), unfoldL_*, unfoldfall_{chase,side} (real speed), unfoldfall_quarter_{chase,side}, sheet_*.jpg.
- D before the render fix (same clips): `SourceArt/car/master/fix9D/review/` (all segments).
- C (try_e, dropped): `SourceArt/car/master/fix9C/try_e/review/fold_*`, `unfold_*`.
- B (round 8, unchanged): `SourceArt/car/master/fix8B/review/`.
- Montages / pop scans: `07_chain/car/fix9_judge/img/`, re-check evidence `07_chain/car/fix9_recheck/img/`.

## 6. How to re-run
    zsh ~/MiamiBlueTransformer/07_chain/car/fix9D/r9w/p10_d9.sh                       # D -> SourceArt/car/master/fix9D (with renders)
    P10_OUT=~/RobotJetWorld/SourceArt/car/master/fix9D_final \
      zsh ~/MiamiBlueTransformer/07_chain/car/fix9D/r9w/p10_d9.sh --fall default --no-render   # + A_UnfoldFall (~25 min loaded)
    cd ~/RobotJetWorld/Tools/blender/car/master && python3 car_master.py ~/MiamiBlueTransformer/07_chain/car/fix9D \
      --out ~/RobotJetWorld/SourceArt/car/master/fix9D_final --render-only                    # every review segment
    zsh ~/MiamiBlueTransformer/07_chain/car/fix9D/r9w/export_r9D.sh                          # snapshot config character clips verify
If P12 changes A_FallPose key 0: the --fall line, then `export_r9D.sh snapshot config character clips verify` (deterministic;
the other clips do not change). Probes: `fix9D/r9w/try_fold.py`, `try_fall.py`, `legprobe.py`, `armprobe.py`.

## 7. Notes
- Disk: the Mac sits at 25-30 GB free from old data waiting for JC (lead: stop under 25 GB); my outputs ~1.5 GB.
- Commits: `0543ff5` (tools, D / D-final / regression / C outputs, review videos, export r9D json, this file); this line in
  the commit after it. Jet guard: `git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` untouched (no
  Unreal, no C++, no jet content, no shared export code changed).
