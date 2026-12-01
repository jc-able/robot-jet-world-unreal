# check_2b status (phase-2 checker, Opus; default FAIL)

Sat Nov 28 2026, 19:49-20:20 EST. **State: DONE, verdict FAIL (close)** (JSON: `~/MiamiBlueTransformer/12_game/spec/check_2b.json`).
Role: check_2b. Branch `lambo` at 08b5646 (2A fix b7afc01/73784df, 2B1 5e170bb/abde6e3, 2B2 0defa22/08b5646; dylib 19:48 = build
l2b2_b10, no Source/Config file newer, Source/Config clean). Wrote ONLY this file, the JSON and run outputs under
`Saved/RJTest/check_2b/` + `Saved/RJTest/chk2b*`. No source, config or content change; nothing committed.

## Done
- Chain `Saved/RJTest/check_2b/chain.sh` (pid 49946, finished; log `chain.log`, markers `*.done`, disk `disk.txt`):
  - Car suite `chk2bc` (29 + car_steer_probe): rules_car v4 **609 results, 0 FAIL, 42 PENDING**, identical text to the builder's
    `l2b2/l2b2g2c_rules_car_final.txt` (sorted diff empty); check_rules on the car CSVs 0 FAIL; car_model_check **30/30 PASS**.
  - Renders `chk2br` car_crash_97 (541 frames), car_crash_drop (481), car_ram_60 (781), 1280x720 every 2nd frame: rules_car 0 FAIL +
    model PASS on each; frames deleted at once; MP4s, stills every 0.2 s (`render/fr_*`), grids `render/g97_*`, `gdrop_*`, `gram_*`.
  - Rule J: jet `chk2bj` **58/58 identical exact** (56 cue logs, MANIFEST sha256 OK, dated 12:50 = not re-made), check_rules 0 FAIL;
    jetdef `chk2bd` **5/5 identical exact**, 0 FAIL.
- Own tools (`sim/`): `drift_sim.py` (open-loop handbrake drifts on the mirror), `still_edges.py` (cyan body vs all 4 frame edges),
  `grid.py` (labelled still grids), `write_json*.py` (the JSON).
- check_2a items: all 8 fixed (camera, drift, rule 36 x2, strobe + blur rim, HUD 6.9 %, ramps 20 / 35 deg, 35d / 36s / reverse).
- Jet-path diff 5d16d0a..HEAD incl. Config: guarded or exact (profiles parsed and compared field by field).
- rules_car.py / rules_car_crash.py vs 3.1 / 3.2 / 3.9 / 4.3 / A4 / A7 / A13 / A17 / A18 and the jet's P47 code: formulas match.

## Verdict: FAIL (9 problems: 2 medium, 4 minor, 3 nit; details, evidence and fixes in the JSON)
1. medium: steep terrain (> 30 deg) is a vertical wall to the car (box probe passes the HORIZONTAL normal to the 3.9 table):
   35 deg face at 18.93 m/s -> 2.84 m/s + wall_hit; >= 25 m/s into any steep hill = the crash; lower nose ~15-20 cm inside the
   face; rules 34 / 35d / 39f still exclude the climb window ("corner probes are 2B").
2. medium: lamps / traffic lights / signs not RJ_PropSolid (3.2 deviation, lead + collision content).
3. minor: crash frames not framing-checked; the tumbling car runs off the bottom edge (97 t 2.8 s, ram_60 t 7.8 s).
4. minor: full-throttle handbrake drift accelerates at the straight-line rate with locked rear wheels; no-throttle drift at 20 m/s
   loses 21.9 %/s.
5-6. minor: levitating end-over-end proxy recover (lead); untested 15-25 m/s nose-down landing (nose under the ground).
7-9. nit: rule 40 / 4.4 items for the lead (2 s clause, graze wording, crash strip); post-run rule changes (friction budget vs D50,
   loose kerb body check); dust translucency, HUD gear in a crash, tumble-rate numbers in the 2B2 status.

## Left
- Nothing for this role. Fix owner: RJMovement.cpp CarProbe / CarWallResponse (3D normal on slopes, nose probe), rules_car.py
  (climb window, crash framing 39f), TickVehicleCamera (crash framing), FRJCarModel + car_model.py (handbrake drive, lead feel),
  content (pole collision, lead). Then re-check both suites + renders.

## How to resume
- Re-run: `bash Saved/RJTest/check_2b/chain.sh` (same prefixes chk2bc / chk2br / chk2bj / chk2bd); JSON:
  `python3 Saved/RJTest/check_2b/sim/write_json.py && python3 Saved/RJTest/check_2b/sim/write_json2.py`.
