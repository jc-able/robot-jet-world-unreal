# lambo_moves: the car robot's real moves on foot (Lambo finish round, wave 1, role "moves")

Mon 2026-11-30 10:10-11:40 (JC's P68 "Go ahead and complete the project."). Brief: the lead's role message +
`docs/briefs/lambo_finish/{BASE,PLAN}.md`. Owns (PLAN.md): `Tools/blender/car/p12_retarget/**`, `Tools/blender/car/export/**`,
`SourceArt/car/p12_retarget/**`, `SourceArt/car/export/r8B/loco/**`, `Tools/ue/content/import_car_robot.py`,
`Tools/ue/content/make_config_car.py`, Unreal `/Game/RobotJet/Car/Character/` (clips) and `/Game/RobotJet/Data/Car/` except
`DA_AudioCues_Car`. No C++, no jet content.

## Verdict: PASS on the goal, PARTIAL on the 2.9 table
Every clip role of `URJGameConfig` now plays the car robot's own clip (26 P12 retargets + the fold master's 5): missing-role log
= only the 5 roles the jet leaves empty (PivotL/R, KickFront, StrafeL/R); UnfoldFall keeps v0's filler A_UnfoldRun_L until fold9's
A_UnfoldFall is exported (contract 3: `make_config_car.py` takes it automatically). Smoke runs (hidden, `-rjchar=car`) played
FallPose, FallLoop, LandRoll, LandHeavy, LandLight, Run, Walk, Idle, KnockBack, LandBack, GetUpBack, the three punches, the
blaster, FoldDrive_L/R, CarPose, UnfoldRun_L/R. Open: the 2.9 self-intersection row is over 3 cm in 12 clips (numbers below;
none visible at review size on the contact sheet, the side-by-sides or the in-game shots), the inherited blaster row, look items.

## 1. P12 audit and fixes (Sunday's stopped run: 21 of 26 clips failed a row)
| Found (Sunday's outputs, commit fa261e2) | Fix (tools in `Tools/blender/car/p12_retarget/`) | Now |
|---|---|---|
| Air clips grounded: A_FallPose pulled down 167 cm, 376 IK clamps, 532 mm ankle error; A_FallLoop down to -214 cm | air keys of non-supine clips: no ground logic; legs = the jet's hip->ankle vector x the car / jet leg-length ratio; where the jet holds its centroid at 400 cm the car's visible (exporter) centroid is held at AirCentroidZ 244.55 (`CentroidAboveRoot()` assumes it) | 0 clamps, 0.49 mm; centroid 244.55 exact (also after the FBX round trip) |
| Loop seams 1.05-1.79 cm (A_Walk, A_CrashFallBack, A_FallLoop) | periodic smoothing over keys - 1, seam key = key 0 | 0.000 cm every loop |
| Hand plants under the ground: A_LandRoll -11.3 cm (P2: 0), Mirror -10.3, Tuck -4.5 | the pods' shoulder slide is part of the arm chain before the hand-ground IK; the slide is allowed on hand-ground keys | plants 0.00 cm; A_GetUpBack 23.1 -> 7.4 cm, A_LandBack 19.1 -> 1.7, A_LandHeavy 15.5 -> 1.6 |
| The fold seam: P12's hinged-pod A_Run popped 44 / 70 cm against the r8B fold's key 0 (the game CUTS into the fold) and 45 cm against the unfold's end | A_Run keeps P2's run (`pods_off`), its 0.26 cm seam closed over the last 8 keys (`seam_end_ramp`) | run <-> FoldDrive_L/R key 0, UnfoldRun_L/R end: 0.000 cm (also vs fold9's fix9D_final) |
| Lowest-vertex rows on a 500-vertex sample (A_TurnInPlace_L90 "53 airborne keys") | every vertex | 0 airborne keys |
| A_LandRoll_Mirror junction measured against A_Run key 0 (316 cm) | the game enters the run at phase 0.5 after it: target `A_Run@0.5` | 19.4 cm (the jet's own: 34.8; a >= 0.1 s crossfade in the game) |
| Run 1: tucked feet kept ground targets while the body was lowered 34 cm (Tuck: 173 mm IK error, a 92 cm knee flip; LandBack 456 clamps) | airborne feet follow the contact lift (0 below 5 cm, 1 above 30 cm of the jet's foot height x s_r), never below the ground | Tuck 1.4 mm, 0 clamps |
| Run 1: junction ramps (the last / first 36 keys blend the pods to the neighbour clip) stopped clearing the arm | per-key least hinge / slide raise inside the ramp, weighted off toward the junction key | KnockBack 8.9 -> 8.4 cm |
| Run 2: the jet sidecars round phase ends (PunchHook t1 0.80833 < its last key): the last key fell into "air" (feet 15 cm under the ground; the Tuck ended 47 cm off A_Run) | key times clamped into [first t0, last t1] for the phase test | Tuck -> Run 0.99 cm (jet 1.73); PunchHook last key on the ground |
| Pod solver at its limits (hinge 60, slide 25 cm, arm 20 deg) in falls, guards | hinge 70, arm 30 / +-20 deg; per-clip ranges (`pods_clip`: flails 50 / +-30, guards and tucks 40 / +-30) | PunchJab 12.1 -> 1.6 cm (guard arm 40 deg out) |

### The 2.9 table, final (`SourceArt/car/p12_retarget/r8B/checks/risk_table.{json,md}`; cm unless noted)
Rows passing in all 26: arm direction outside the hand-plant / pod-correction keys 0.04 deg; foot slide (lock windows) <= 0.135;
lowest sole in ground phases >= -0.10; contact kept (0 airborne keys); IK ankle error < 5 mm except below; punch reach 0.98-1.11
of the jet's x s_r; turns end at the jet's yaw (+-90 / 180.0); supine set ROOF on z 0 (CrashFallBack -0.00/0.10, LandBack
-0.83/-0.64, GetUpBack -1.66, KnockBack -0.82); loop seams 0.000; junctions: GetUp -> Idle 0.04, Idle -> KnockBack 0.10,
KnockBack -> LandBack 0.001, LandHeavy / LandLight -> Idle 0.025 / 0.011 (xy free), LandRoll -> Run 0.34, Tuck -> Run 0.99 (jet
1.73), ShootAim <-> Recoil 1.15 (jet 1.95), Mirror -> Run@0.5 19.4 (jet 34.8).
| Clip | self-x (worst pair, keys > 3 cm) | other fails | why / status |
|---|---|---|---|
| A_Run | 14.0 FWHEEL/UPPERARM (all keys), HOOD 12.6 | - | P2's run kept for the r8B fold seam (pods at rest); the same as the fold's own lead-in |
| A_LandRoll, _Mirror, _Tuck | 13.5 / 12.6 / 13.5 | Tuck: UPPERARM_R 6.8 cm under the ground for 2 keys (shoulder roll), knee kink 2x the jet's | their last 0.3 s ramp into A_Run's pose |
| A_FallLoop, A_CrashFallBack | 16.6 FWHEEL_L/FOREARM_L (51 keys) / 15.9 | CrashFallBack knee kink 3.8 (jet 0.07) | flailing arms cross the shoulder wheel; reads as the jet's fall on the sheets |
| A_PunchHook_R, A_PunchCross_R | 10.0 HOOD/HAND_L (15 keys) / 4.3 (2 keys) | arm corrections 40 / 15 deg | the guard hand sinks into the bulkier chest |
| A_KnockBack, A_GetUpBack | 8.4 / 7.4 SHOULDER/UPPERARM | GetUpBack 56 IK clamps (19.5 mm) | arms overhead / pushing off |
| A_HurtFlinch_R, A_LandLight | 3.9 (3 keys) / 3.6 (1 key) | - | negligible |
| A_LandBack | 1.7 | 456 IK clamps (32 mm: legs fully stretched), knee | look item |
| A_ShootAim_R / Recoil | 1.3 | blaster axis 12.02 deg off forward at frame 0 | = the jet's own 12.02 (the literal row fails on the jet) |
Tripo fallback: not needed (0 credits): the remaining rows come from the car's bulkier chest / shoulder wheels, not the motion source.

### Media (`SourceArt/car/p12_retarget/r8B/media/`)
26 side-by-sides `<clip>_side_by_side.mp4` (960x540 H.264, jet left, car right, 5.0 MB), `contact_sheet.jpg` (6 keys per clip,
the car framed to its height, the jet inset; local, *.jpg is ignored), in-game sheets `ingame_*.jpg` (local). Looked at: every
contact-sheet page, the falls / get-up / hurts / punches / rolls / turns side-by-side frames, in-game knockdown, turns, blaster,
folds, melee, landings. Nothing pokes through at review size; each move reads as the jet's move on the smaller robot. LOOK ITEM
for JC: the shoulder pods hinge up visibly in most moves (shoulder-armour look, up to 50-70 deg in hurts, punches and falls).

## 2. Export (26 clips, r8B skeleton) - `Tools/blender/car/export/export_loco_car.py` (P12 mode, default) + `verify_loco_car.py`
- FK = the retarget's own incl. `loc_offsets_chain` (pod hinge SHOULDER_L/R, shoulder slide UPPERARM_L/R); body = RIG_WORLD;
  ik_foot keyed rigidly to FOOT; root identity; 120 fps; stages robot-only; jet-schema sidecars (phases incl. the air phases,
  events, foot_flat / foot_contact, layer / supine / roll_type / chain (x k') / end_body / can_move_t / hit_*, boundaries from the
  jet's: touchdown [AirCentroidZ 244.55, the car's centroid], LandBack continuous [c, c]); area-weighted centroid every 5 keys.
- Fresh factory Blender (`loco/verify_loco.json`), EVERY key: robot vertices vs the P12 clip by an independent numpy FK: worst
  0.0007 cm (<= 0.02); bind match 0.00006 cm; A_Run seam 0.00019 cm (< 0.01); junctions as above; lowest sole >= -2 in ground
  phases and equal to P12's within 0.05 cm on all 26; ik foot slide equal to P12's (<= 0.002 cm apart); ik_foot rigid to FOOT
  (5e-4); air hold 244.55 / 244.55.
- What changed vs P2's five (v0): A_Run = P2's run except its last 8 keys (seam closed, <= 0.26 cm); A_Idle / A_Walk /
  A_PunchCross_R / A_LandRoll gained the pod rule (hinge + slide; arm corrections in the punch), the roll ends on A_Run.

## 3. Unreal (`Tools/ue/content/`)
- `import_car_robot.py` (sockets + clips; RJ_STEPS=sockets,clips RJ_CLIP_SET=loco): 26 clips, keys and skeleton OK; Muzzle_R's
  relative scale 0.61138 = blaster_scale (spec 2.9 BlasterScale = H/8; the combat code attaches the arm blaster there; in-game shot
  shows it on the car's forearm). New: export tag as an argument or RJ_CAR_TAG, RJ_LOCO_TAG, RJ_CLIP_SET, RJ_CLIPS.
- `clipcheck_prep_car_robot.py` + `clipcheck_ue_car_robot.py` (new): 12 clips x 6 keys, RAW and COMPRESSED: worst part bone
  0.0099 cm (<= 0.1).
- `make_config_car.py` step car: every role to its car clip (table above), missing roles = the jet's 5 empty; AudioCues =
  `/Game/RobotJet/Data/Car/DA_AudioCues_Car` whenever it exists (contract 1; else the jet's, as v0); clip-derived tuning from the
  car clips: PunchLength 0.733 / 0.467 / 0.625, PunchHitT 0.187 / 0.198 / 0.258 (the clips' "hit" events), RollChainLoopStart /
  End 0.2305 / 0.5302, RollBlendRange 0.077 / 0.123, RollChainOutJitter 0.023, WallStaggerTime 0.422, CrashLandTime 0.692,
  WalkPhaseOffset 0.0833 (111 scalars + 8 vectors in DA_Car). Reports `_out/{import_car_robot,make_config_car,clipcheck_*}.json`.

## 4. Smoke runs (hidden render, L_Test, `-rjchar=car -rjenemies=0`, shots every 0.5 s; log `Saved/RJTest/moves_<bot>.*`)
| Bot | Clips played (CSV `clip`) | Seen |
|---|---|---|
| landings (70 s, 8 cases) | FallPose -> FallLoop -> FallPose -> LandRoll -> Run, LandHeavy x2, LandLight | falls, roll, get-up running, heavy crouch with dust |
| knockdown | KnockBack -> LandBack -> GetUpBack -> Idle | lies on its back, gets up |
| melee_combo | punch steps 1-2-3 (jab, cross, hook) | the punches and the pod hinge; 0 hits (below) |
| blaster_static | ShootAim layer, 46 shots / 10 hits | the right arm aims, the scaled blaster on the forearm |
| turns | Run (hard right, reversal, circle), Walk, Idle | runs, turns, walks, stops |
| street_folds | Run -> FoldDrive_L/R -> CarPose -> UnfoldRun_R/L -> Run, x3 | fold, car, sparks, unfold, runs on |
No crash; the only ensure is the known QualityLevel one of every baseline run.

## 5. The jet is untouched
`git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` = empty. Jet runs (`run_scenarios.sh moves_jet
street_folds:45 melee_combo:20`): street_folds identical to the golden set (golden_diff: SAME, 2701 frames, cues SAME);
melee_combo identical over the golden's 781 frames (13 s) apart from the actor id (normalised by golden_diff), cues SAME (my run
was 20 s long, so golden_diff reports the frame count).

## For fold9 / transforms / the C++ owner / the lead
- fold9: A_FallPose key 0 is UNCHANGED since 10:30 (`clips/A_FallPose.json` sha256 f2dc9a3fa2e8b285..., the one your A_UnfoldFall
  ends on). The game's A_Run is P2's run (pods at rest): any fold round's lead-in must start from it (seams measured against
  `master/fix9D_final`: fold L / R key 0 = A_Run key 80 / 34 at 0.000 cm, unfold R / L end = A_Run key 28 / 74 at 0.000 cm;
  `p12_report.py --master <master dir>`; `checks/master_seams_fix9D_final.json`). fix9D's robot rig.json = the P12 snapshot's
  (sha256 c8c68c64...), so the 26 clips export onto r9D unchanged.
- transforms (wave 2 re-import, one command): `Tools/ue/content/reimport_car.sh r9D` = the 26 loco clips exported onto r9D's
  skeleton (needs fold9's `configs/car_r9D.json`) + fresh-Blender verify + UE import of r9D (character, transform clips incl.
  A_UnfoldFall, loco) + look_car.py + make_config_car.py r9D (UnfoldFall mapped automatically) + set_car_cues.py + clipcheck.
  For a NEW tag the look role's Blender / python3 prep modes of look_car.py run first (its docstring).
- C++ owner (world now, transforms later), requests with evidence:
  1. melee_combo: the dummy stands at 10 m (the jet's distance); the car robot finds no target (`target_id` -1 all run, hits 0;
     the jet's golden run: 3 hits on its dummy). A car-scaled bot distance or the melee target range for the car.
  2. Optional: a short car-only pose blend (~0.1 s) at the fold entry (`StartFold` PlayClip(.., 0.f) cuts) would let A_Run take
     the pod rule (remove `pods_off` / `seam_end_ramp` from `config/r8B.json`, re-run A_Run + the rolls); without it the run keeps
     its 14 cm arm / shoulder-wheel intrusions (hidden at review size).
  3. FYI: TurnL90 / R90 / L180 / R180 are registered roles but no C++ path plays them.
- Lead / JC: the pods' hinge look (above); the 12 clips over the 3 cm self-intersection row (table); the blaster row (the jet's
  own barrel is 12 deg off forward).

## Re-run
    cd ~/RobotJetWorld/Tools/blender/car/p12_retarget
    /opt/homebrew/bin/python3 run_all.py retarget selfx report media -j 4        # all 26 (~25 min loaded); -- A_X ... for some
    cd ~/RobotJetWorld
    RJ_CHAR_CONFIG=car_r8B.json Tools/memgate_opt.sh run --need 6 -- \
      /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 \
      SourceArt/car/export/r8B/_input/car_master_p10.blend --python Tools/blender/car/export/export_loco_car.py   # [-- A_X ...]
    RJ_CHAR_CONFIG=car_r8B.json Tools/memgate_opt.sh run --need 6 -- \
      /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 --python Tools/blender/car/export/verify_loco_car.py
    RJ_STEPS=sockets,clips RJ_CLIP_SET=loco Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/import_car_robot.py moves_import
    RJ_MAKE_CONFIG_CAR=1 RJ_CAR_STEPS=car Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/make_config_car.py moves_config
    /opt/homebrew/bin/python3 Tools/ue/content/clipcheck_prep_car_robot.py && Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/clipcheck_ue_car_robot.py moves_clipcheck
    # or all of it for one tag: Tools/ue/content/reimport_car.sh <tag>
    # smoke: Tools/ue/run_game.sh moves_<bot> render "-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test" \
    #   -rjchar=car -rjenemies=0 -rjbot=<bot> -rjlog=moves_<bot>.csv -rjquit=<s> -rjshots=moves_<bot>_shots -rjshotevery=0.5
