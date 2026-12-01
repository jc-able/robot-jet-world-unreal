# check_2a status (phase-2A checker, Opus; default FAIL)

Sat Nov 28 2026, 16:16-16:45 EST. **State: DONE, verdict FAIL** (JSON: `~/MiamiBlueTransformer/12_game/spec/check_2a.json`). Role: check_2a. Branch `lambo` at 36e89d1 (build l2a2_b6; no Source/Config file newer than the
dylib, working tree clean for Source/Config). Writes ONLY this file, `~/MiamiBlueTransformer/12_game/spec/check_2a.json` and run
outputs under `Saved/RJTest/check_2a/` + `Saved/RJTest/chk2a*`. No source, config or content change.

## Plan
1. Car suite (11, `-rjchar=carproxy`, rules_car.py) + car_steer_probe + car_model_check on every CSV + wheel-angle (35p) log check.
2. Two rendered car runs (my choice): car_launch (0 -> 97 m/s: wheel rate / strobe at every speed, HUD, chase camera at speed)
   and car_reverse (steer direction in reverse, camera behind the body, R gear).
3. Rule J: 58-scenario jet suite + golden_diff exact (cue logs) + check_rules; jetdef subset (5) + golden_diff.
4. Read the diff 2353793..HEAD for jet-path changes; check rules_car.py against the 3.1 / 4.3 formulas.

## Done (16:18-16:35)
- Car suite `chk2ac` (11) + probe `chk2ap`: rules_car 144 results, 0 FAIL, 13 PENDING (identical text to the builder's l2a2c2:
  deterministic); check_rules 0 FAIL; car_model_check PASS x 12. Probe: rule 36 FAIL 78/78 (the open 3.1 yaw-cap conflict).
- Independent wheel check (`Saved/RJTest/check_2a/wheel_ground_check.py`, own script): uncapped wheel arc vs the ACTOR's travel
  along the body (not the model's vL): cumulative worst 0.11 cm over every run, 0 wrong-direction frames.
- Renders `chk2ar` car_launch (1861 frames) + car_reverse (541): rules_car 0 FAIL, model check PASS; MP4s in
  `Saved/RJTest/check_2a/render/` (960 px + a 1280 crf 18 copy), frames deleted at once; stills in `render/fr/`.
  Seen: wheels turn the right way forward AND in reverse (white tyre mark moves up / down on the rear face); reverse steer turns
  the nose the real-car way; HUD km/h / gear / R readable but small; **at rest, braking to a stop and in reverse the car's rear
  and rear tyres are cut off by the bottom frame edge** (also on the builders' own drift_R / slalom sheets).
- Full-lock handbrake (probe): slip pinned at the 55 deg cap in 0.65 s, release -> < 5 deg after 2.08 s, 26 %/s speed loss
  (rule 38: 1.5 s, 15 %/s); the suite's drift bot holds ~22 deg with a closed-loop stick, so it never shows this.
- rules_car rule 36's yaw check evaluates 0 rows on car_slalom, car_drift_L/R, car_steer_sweep (its 1 s "steady" filter) and
  still prints PASS.
- Diff 2353793..HEAD: jet-path changes are guarded (bCarDrive, Cast<ARJCarCharacter>, Mode == Drive, CamLenScale 1.0 = exact
  literals); no Content / Config change outside Car/ and Data/Car; no jet test tool changed.

- Rule J (16:25-16:35): `chk2aj` 58/58 identical exact (56 cue logs, golden MANIFEST sha256 OK, golden set not re-made),
  golden exit 0, check_rules 0 FAIL; jetdef `chk2ad` 5/5 identical exact, 0 FAIL. Disk 21 GB free at start/end, 19 GB lowest.
- Edge check (`check_2a/edge_check.py`): car touches the bottom frame edge in 34/366 sampled launch frames (all 0-7.5 m/s)
  and 102/102 reverse frames.

## Verdict: FAIL (8 problems: 2 major, 3 medium, 2 minor, 1 nit; details + fixes in the JSON)
1. major: chase camera framing, car cut off at the bottom at rest / slow / reverse (3.3 never tuned on screen; pivot on the
   capsule centre, not c_car).
2. major: full-lock handbrake (keyboard / full stick) pins slip at 55 deg, 2.08 s recovery, 26 %/s loss (rule 38); the drift
   bot's closed-loop stick hides it.
3. medium: rule 36 yaw check is "0 of 0" PASS on slalom, drifts, sweep.
4. medium: rule 36 vs the 3.1 yaw cap (open lead decision; 0.845 ratio at full lock).
5. medium: wheel-strobe render check not done; every-2nd-frame captures show the proxy's wheels backward above ~36 m/s; no
   blur rim.
6-8. minor/nit: HUD sizes; car_slope not the steepest slope; rules_car details (35a identity, 36s FL only, reverse yaw print).

## Left
- Nothing for this role. Fix round owner: camera (RJCarCharacter TickVehicleCamera), model (RJCarModel.h + car_model.py),
  rules_car.py, suite_car.txt; then re-check both suites + renders.

## How to resume
- Chain: `Saved/RJTest/check_2a/chain.sh` (pid in `chain.pid`, log `chain.log`); markers `*.done`.
