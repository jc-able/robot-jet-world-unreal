# Lambo finish round: the plan (lead, Mon Nov 30 2026; JC's P68 "Go ahead and complete the project.")

"Complete" = SPEC_LAMBO phases 3-7 on top of v0 (`docs/status/lambo_ingame_v0.md`), the open list of DEVLOG Chapter 7
"Wrap-up", and the "full version (sound, look, world, enemies, switching)" promised in the P62 answer: every car-robot move real
(no stand-ins), the round-9 fold look decided, the air unfold, sparks and stage cross-fades in the game, V12 sounds, the car's
look against JC's sheets, jet robot <-> car robot switching in one session, enemies and car guns, the checks, a packaged app,
`lambo` merged into `master`. Not in scope: the jet's own open items of HANDOFF section 6 (JC's P46 exclusion) and the jet's
centroid-Y finding (reported to JC, never changed silently: SPEC_LAMBO section 7).

## Waves
| Wave | Role (status file) | Depends on |
|---|---|---|
| 1 | **moves** (`lambo_moves.md`), **fold9** (`lambo_fold9.md`), **sound** (`lambo_sound.md`), **look** (`lambo_look.md`), **world** (`lambo_world.md`) | v0 |
| 1b | **carmesh** (`lambo_carmesh.md`, added 12:05 after the look role's findings): round tyres + side-window glass as a patch step every export goes through | look, moves done |
| 2 | **clips** (`lambo_clips.md`, added 1:05 PM after the world role's suite): the car robot's clip faults (rules 8, 23, 27 g; the visible intersections), next to transforms | moves done, r9D in Unreal |
| 2 | **transforms** (`lambo_transforms.md`): the second C++ owner | world done (C++), fold9 (A_UnfoldFall, the winner's export), sound (cue keys), moves (import / config scripts) |
| 3 | **check** (`check_lambo_final.md`, Opus, independent): FAIL at 5:13 PM (12 items) | wave 2 |
| 3b | **repair_cpp** (`lambo_repair_cpp.md`: every C++ / test item of the check) next to **midlook** (`lambo_midlook.md`: the fold's and unfold's middle, stage 34's look); then the **re-check** (the check role again) | wave 3 |
| 4 | **ship** (`lambo_ship.md`): package, captures; the lead merges, pushes, writes the devlog | wave 3 |

## Who owns what (never two writers on one file; read anything)
| Role | Owns (writes) |
|---|---|
| moves | `Tools/blender/car/p12_retarget/**`, `Tools/blender/car/export/**` (the loco export; fold9 may ADD its own config files there but changes no shared code while moves runs), `SourceArt/car/p12_retarget/**`, `SourceArt/car/export/r8B/loco/**`, `Tools/ue/content/import_car_robot.py`, `Tools/ue/content/make_config_car.py`, Unreal `/Game/RobotJet/Car/Character/` (clips) and `/Game/RobotJet/Data/Car/` except `DA_AudioCues_Car` |
| fold9 | `~/MiamiBlueTransformer/07_chain/car/fix9*/**`, `Tools/blender/car/master/**`, `SourceArt/car/master/fix9*/**`, a NEW export tag folder `SourceArt/car/export/r9<W>/` (+ its config in `07_chain/export_tools/configs/`), additive clips for A_UnfoldFall; judge / re-check notes in `07_chain/car/judge9.md`, `recheck9.md`. No Unreal. |
| sound | `SourceArt/car/sound/**`, `Tools/audio/*_car*`, Unreal `/Game/RobotJet/Car/Audio/**` and `/Game/RobotJet/Data/Car/DA_AudioCues_Car`, `Tools/ue/content/set_car_cues.py` (sets only `DA_GameConfig_Car.AudioCues`). No C++. |
| look | `Tools/ue/content/look_car.py` (car material values, applied after every import), Unreal car material instances / `M_CarLamp`, `~/MiamiBlueTransformer/12_game/look/**`. No C++. |
| world | all C++ in wave 1 (`Source/**`), `Config/*.ini`, `Tools/test/**` (scenarios, `rules_car.py`, suites), `docs/build/cpp_interfaces.md` (a "Lambo finish" section) |
| carmesh | `Tools/blender/car/export/patch_tyres_glass.py` (+ its checks), `SourceArt/car/export/<tag>/patched/**`, from the moves role's end until its own final commit: `Tools/ue/content/reimport_car.sh` and `import_car_robot.py`; in `look_car.py` only the two new instances (glass, tyre) and their slots |
| clips | `Tools/blender/car/p12_retarget/**`, `SourceArt/car/p12_retarget/**`, the loco export (`export_loco_car.py`, `verify_loco_car.py`), `SourceArt/car/export/r9D/loco/**`; RUNS `reimport_car.sh r9D` (never edits it) |
| transforms | all C++ in wave 2 (after world's final commit), the wave-2 re-import (moves' scripts) if fold9's winner is not round 8; the import scripts only after carmesh's final commit |
| repair_cpp | all C++ in wave 3b (`Source/**`), `Config/*.ini`, `Tools/test/**`, the "Lambo finish" section of `docs/build/cpp_interfaces.md` |
| midlook | stage 34's look (its textures / material values; in `look_car.py` only stage 34's entries), the patch step `patch_tyres_glass.py` (+ a stage-34 patch), `SourceArt/car/export/<tag>/patched/**`, `reimport_car.sh` + `import_car_robot.py` in wave 3b; the master (`Tools/blender/car/master/**`) and a new tag `r9E` only after telling the lead |

## Contracts between roles (fixed now, so roles can work in parallel)
1. **Cue asset:** `/Game/RobotJet/Data/Car/DA_AudioCues_Car` (sound creates it: a FULL copy of the jet's cue asset, then the car's
   overrides of SPEC_LAMBO 5.1). `DA_GameConfig_Car.AudioCues` points to it: set by sound's `set_car_cues.py` (idempotent), and by
   moves' `make_config_car.py` whenever the asset exists at run time (else it keeps the jet's asset, as in v0).
2. **Car loop keys** in that asset's `Loops` (sound names them exactly so; transforms' engine model reads them; a missing key
   plays nothing): `car_idle`, `car_low`, `car_mid`, `car_high`, `car_limiter`, `car_offload` (throttle off), `tyre_roll`,
   `tyre_squeal`. Each engine loop's recorded RPM and the gear table go to `SourceArt/car/sound/engine_bands.json`; transforms
   copies those numbers into C++ defaults (a packaged game cannot read SourceArt). The jet loop keys (`jet_idle`, `jet_roar`,
   `jet_roar_bright`, `jet_afterburner`) map to silence in the car asset.
3. **A_UnfoldFall** (the car in the air unfolds into the falling robot; role `UnfoldFall`): fold9 adds it to the chosen master and
   its export (sidecar + FBX like the other transform clips). moves' `make_config_car.py` maps the role when the clip exists.
   transforms builds the air-unfold path with it; if it never comes, transforms builds the runtime fallback (the hop unfold
   played from its lift-off key, then the fall pose) and says so.
4. **The fold's export tag** the game uses: `r8B` until fold9's winner is approved by its own Opus re-check AND is better than
   round 8 at real speed from the chase camera; then `r9<W>` (same layout as `r8B`, loco clips included).
5. **New DA_Car switches** (A5 character switch, A9 car guns, A19 first launch + hints, ...) get their spec defaults as C++
   property defaults in `URJTransformerDef` (world), so no data asset write is needed for them.

## Gates (every C++ change)
rule J (jet 58 scenarios + golden diff exact) and the car suite (`Tools/test/suite_car.txt`, 0 FAIL), plus rendered runs for
anything that moves. Final: the Opus check judges the RENDERED runs against JC's words, a held-input probe of the car robot and
the car (every direction held several seconds, change direction, transform, punch, shoot), perf on an idle machine
(SPEC_LAMBO 5.5).
