# lambo_phase1 status (Lambo game phase 1: character-agnostic C++ seams, jet bit-identical)

Updated Sat Nov 28 2026 ~13:06 EST. State: **DONE, gate met** (SPEC_LAMBO v2.2 6.2 phase 1 + 4.6). Spec:
`~/MiamiBlueTransformer/12_game/spec/SPEC_LAMBO.md` (3.10, 3.6 item 2, 4.2). The full seam list with jet values and the routed / not
routed sites: `docs/build/cpp_interfaces.md`, section "Lambo phase 1 seams".

## Done (each seam returns the jet's value when `ARJCharacter::Def` is null) — commits 7effff9, 405d337, 5a2f0cf, 915b68e
1. Def hook: new `URJTransformerDef` (`Public/RJTransformerDef.h`, `Private/RJTransformerDef.cpp`): config, tuning / vector overrides
   (applied by reflection onto a `DuplicateObject` of the URJTuning CDO), air centroid 400, capsule (160, 400), `bSidecarYIsUE`,
   `bFoldRateOneAfterLowerStart`, `bPlaceholderClips`. `ARJCharacter::Def` (null = jet); `ApplyDef()` in BeginPlay only with a def
   (re-applies capsule, mesh offset, boom, FOV, braking, jump, step, walkable); `LoadConfig` takes `Def->Config`.
2. `Tu()`: 68 call sites (RJCharacter / Modes / Crash / Camera, URJMovement, URJCombatComponent) read the per-pawn tuning; the 18
   enemy / director / game-mode / missile / controller calls stay on the CDO (spec 3.10).
3. `AirZ()` / `CapsuleHalf()` / `CapsuleRadius()` / `GroundStartZ()` at the player-body 400 / 405 sites (character, clip
   fallback `URJClipData::NoCentroidZ`, game-mode EdgeDistance / ClearAhead / street probe / FindTestStart, director fallback).
4. Virtual hooks: `SwitchToVehicle`, `TickVehicle`, `TickVehicleLoops`, `TickVehicleCamera`, `TestPlaceVehicle` (Revive),
   `IsVehicleForm` (3 punch target tests, C2), plus `CanHopFold`, `AirFoldEntry`; `Drive` in the camera's jet-rig list (C3).
5. `ERJMode::Drive` = 10 appended after `Dead`.
6. TickFold rate seam `FoldGroundRate` (1.0 from `lower_start` only for a def with `bFoldRateOneAfterLowerStart`).
7. `SidecarY()` at the 4 sidecar-Y sites. It is double: the first build passed FVector's double Y through a float (caught before the
   suite; rebuilt `p1_seams2`).
8. Inert wheel pose input `FRJPoseInput::Wheels[4]` + `NumWheels`; the proxy's early return is gated on `NumWheels == 0`.
9. Inert switch edge `FRJInput::bSwitchCharEdge` (kept / cleared with the other edges; nothing sets or reads it).
10. CSV: 21 columns after `kills` (`char` = jet, the rest 0). **Spec fix:** the car pedal column is `car_throttle`; spec 4.2 says
    `throttle`, which already exists (the jet's, P44), and a second `throttle` header would shadow it in csv.DictReader
    (check_rules, golden_diff). SPEC 4.2 / rules_car.py should use `car_throttle`.
11. **Bot-run burst seed (found by the gate):** the first suite `p1a` was 57/58: player_death_respawn's dead parts-burst pose differed
    from frame 182 on. Cause: `Die()` seeded the burst with `GetUniqueID()`, and the new def UClass shifted every object id by 2
    (raw target ids 77403 -> 77405 in melee_combo). Fix (5a2f0cf): in bot runs (`-rjseed=` / non-empty `-rjbot=`, the rule of the
    roll / spawn / FX streams) the seed hashes the actor name; normal play keeps `GetUniqueID()`. Phase 2's car class would have
    hit the same thing.

## Gate (all on build `p1_seams3`, 12:41)
- Editor builds `p1_seams` / `p1_seams2` / `p1_seams3`: rc 0, no compile warnings (only the engine's Fab plugin notice).
- Suite `p1b` (12:41-12:50): 58/58 rc 0, `check_rules` 0 FAIL (`Saved/RJTest/p1b_rules.txt`).
- Against the PREVIOUS golden set (p0b_a): 57/58 identical exact (per-frame CSV + 56 cue logs); player_death_respawn differs only
  in `torso_yaw`, `torso_roll`, `chest_up` and the p46p / p46f / p46d bone-debug tokens of `events`, frames 182-481 (mode 9 Dead and
  the respawn frame); every other column, the gameplay event tokens and its cue log are identical
  (`Saved/RJTest/p1/p1b_golden_old.txt`). `p1c` (player_death_respawn again) = p1b raw, row for row.
- Golden set **re-made from p1b** (`golden_diff.py --make-golden p1b --backup ~/MiamiBlueTransformer/12_game/golden_jet_backup`, with
  a note in MANIFEST.txt); the previous set is kept unchanged in `~/MiamiBlueTransformer/12_game/golden_jet_p0b_a`. Now:
  `golden_diff.py p1b` 58/58 identical (both the golden and the backup), p1c 1/1. The new golden also carries the 21 car
  columns (a later run without them fails).
- p1a (before the seed fix) vs the new golden: 57/58, only player_death_respawn's burst, i.e. the seed fix changed nothing else.
- Rendered runs (1280x720, -FPS=60 -Deterministic, a shot every 2nd frame, frames deleted after encoding):
  `p1r_probe_pad` (2122 frames), `p1r_first_minutes` (L_World, 3032), `p1r_unfold_speed` (1222): check_rules 0 FAIL
  (`Saved/RJTest/p1/p1r_render_rules.txt`; rule 24 worst 12.1 / 18.0 / 3.3 cm, the 18.0 in first_minutes is the known standing
  pivot contact of the baseline). Review MP4s `Saved/RJTest/p1/p1r_*.mp4` (2-4.5 MB, 960 px) + contact sheets `sheet_*.jpg`.
  Rendered CSVs are not comparable to the headless golden (more frames: the renderer's look-ready wait), as before.
- Disk 20 GB free before and after; RAM 106 GB available.

## Left (later phases, not phase 1)
`UnfoldOnGround()`, the camera blend at a ground fold, `bCarDrive` / `CalcVelocityCar`, the wheel post-pass, `-rjchar`, `RJ_RULES`,
the controller `bCar` branch and the switch mapping, the HUD Drive branch, any car class or content. Lead: HANDOFF section 8 /
devlog entry for phase 1; SPEC 4.2 `throttle` -> `car_throttle`. B2 / B7 briefs: keep the bot-run seed branches (burst, spawn, FX).

## How to resume / re-check
Build `Tools/ue/build_editor.sh <tag>`; suite `Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_jet.txt)`;
`Tools/test/golden_diff.py <prefix>` exit 0; `grep -c "rule [0-9]*: FAIL" Saved/RJTest/<prefix>_rules.txt` = 0. Renders: a run
through `Tools/ue/run_game.sh <tag> render ... -rjshots=<tag> -rjshotevery=0.03333`, encode, delete the frames.
