# lambo_phase2b_repair2_cont status (C7 proxy car, `-rjchar=carproxy`: the brief's item 3 left open by lambo_phase2b_repair2)

Sat Nov 28 2026, 23:22 - Sun Nov 29 00:05 EST. Role: lambo_phase2b_repair2_cont, the only C++ / Config writer of this step. Branch `lambo`.
Inputs: `docs/status/lambo_phase2b_repair2.md` (state "partial": the gate met, crash_30's body never left the ground),
`MiamiBlueTransformer/12_game/spec/recheck_2b.json` (problem 3), spec 3.9 / A17, lead decision 17 (D52).
Scripts and logs: `Saved/RJTest/l2bR2c/` (gate.sh = a copy of `l2bR2/gate.sh` for this round, hooks.sh). No Config change.
Final build `c2b1` (one C++ change on top of l2bR2_b8). State: **DONE, gate met**.

## Done
**Item 3: crash_30's body leaves the ground in an arc** (recheck_2b 3; open in lambo_phase2b_repair2). Cause, from the formulas: the
edge tumble w0 = vn h / (k^2 + r^2) = 0.0771 vn rad/s turns the dig-in (nose) corner down at w0 a = 0.185 vn (a = 2.40 m), faster than
A17's launch vz0 = 0.15 vn lifts the centre of mass (ratio 1.23 at every speed). At 60 / 97 m/s the turn's own centripetal lift
(w^2 h ~ vn^2) frees the nose; at 30 m/s it is under g, so the corner contact held the nose on the ground (a 59 deg vault on it).

Fix (`RJCarCharacter.cpp` BeginCarCrash, wall crashes only): A17 says the body is THROWN, so the tumble is at most the fastest turn
whose dig-in corner clears the ground through the CoM's rise:

  vz0 t - g t^2 / 2 - (z_low(th0) - z_low(th0 + w t)) >= Band t / T   for 0 < t <= T = vz0 / g,

z_low = the lowest corner of the (+-a, +-h) box turned about the tumble axis, a = the body's half extent along the dig-in direction D
(|X (F.D)| + |Y (R.D)|), th0 = the body's pitch at the hit, Band = 2.5 cm (the contact band `bTouchNow` uses, `CrashClearBand`).
w = w0 when w0 clears, else the bisection on [0, w0] (40 steps, 128 samples). Logged `car_crash_w:<w_edge>:<w>:<a>:<th0>:<vz0>:<g>`.
A drop crash starts on the ground (its contact is the dig-in) and keeps w0. The launch velocity (A17 / the jet law) is unchanged.

Results (suite c2g1c): crash_30 tumble 133.5 -> 58.6 deg/s; the body leaves the ground on the frame after the hit, rises with the
CoM to the law's apex (1.10 m, 0.463 s) tilting nose-down to 28 deg, its nose touches back at 0.467 s (one corner impulse 0.88 m/s),
it pivots back onto its wheels and rests at 1.50 s, drives on at 2.00 s (0 pushes). crash_60 265 -> 214 deg/s, crash_97 426 -> 347,
angle_60 229 -> 164, props sedan-40 177 -> 110, ram_60 265 -> 214 (all thrown: body air 1.68 / 2.75 / 1.22 / 0.70 / 1.68 s).

New rule **40v** (`Tools/test/rules_car_crash.py`, written before the first run): every wall crash logs car_crash_w; w_edge = the
edge formula within 0.5 deg/s; w = the clearance formula (recomputed independently in Python, `thrown_wclear`) within 0.5 deg/s; the
body leaves the ground (car_cr_low > 2.5 cm) and its first touch back comes no earlier than the law's CoM apex minus 1 frame.

## Changes made after seeing a run (each with the reason)
- RULE 40v (after c2s1): the apex is the law's (launch + vz0 / g), not the az maximum: the touchdown's own corner impulse (+0.88 m/s
  at 0.467 s) moved the az maximum 6 frames later, after the rise the rule is about. Nothing in the C++ changed after a run.

## Gate (build c2b1; chain `Saved/RJTest/l2bR2c/gate.sh c2g1`, 23:29-23:57)
- Build rc 0, no compiler warnings (the engine's Fab plugin note only).
- **Car suite** `c2g1c` (31 scenarios + car_steer_probe = 32 CSVs): rules_car v6 + 40v **767 results, 0 FAIL, 45 PENDING**; check_rules
  (jet rules on the car CSVs) **0 FAIL**; car_model_check **PASS x 32**. 40n (rest on the wheels) PASS on every crash: 0 timeouts,
  0.00 deg/s on the last crash row, pushes 0 / 0 / 0 / 1 / 1 / 1 / 0 (30 / 60 / 97 / angle_60 / drop / props / ram_60). 40m: 2 distinct
  endings. 40e: apex 1.099 -> 4.166 -> 10.306 m (x3.79, x2.47), air 1.050 -> 2.183 -> 4.167 s (x2.08, x1.91), distance 2.071 -> 7.137 ->
  18.632 m (x3.45, x2.61), touchdown speed and slide grow. 40d crash_30: CoM flight 1.050 s (law 1.050), apex 1.099 m (law 1.099),
  distance 2.071 m (law 2.071), body air 0.467 s (was 0). slope35, launchcam, ram, D52 items: as in lambo_phase2b_repair2 (identical numbers:
  crease 19.740 -> 17.248 m/s, +96.1 cm launch camera, braking arm 703.2..864.7 cm).
- **Renders** `c2g1r` (1280x720 every 2nd frame; MP4 + sheets in `Saved/RJTest/l2bR2c/render/`; frames deleted after each encode;
  rules_car 0 FAIL and car_model_check PASS on all 5; frame edge 0 bottom-edge frames on all 5). Looked at (tiles in the session
  scratchpad, not kept):
  - car_crash_30: 109 km/h into the wall, sparks, the tail kicks up and the whole car hops clear (its shadow separates from it), the
    nose comes down first, it pivots back onto its wheels with a puff behind it, rests, drives off. No pillar, no roll. Dust check:
    longest stretch under 30 % of the reference 0.56 s; the reference (0.5 s before the touchdown) is the raised, nose-down body near
    the camera, and every frame of that stretch shows the whole car in front of the dust (the smaller count is the lowered pose).
  - car_crash_60: up off the wall, a full flip in the air, lands on its wheels, a puff behind, rests (dust 0.00 s).
  - car_slope_ramp (35 deg) and car_launch: as in the previous round (climb 52 -> 17 -> 10 -> 4 km/h, roll-back; the car shrinks in the
    frame up to 349 km/h and grows back under braking).
  - car_props (W): sedan hit at 145 km/h, the body is thrown up onto its nose, over onto its roof, one push back onto its wheels; dust
    0.06 s.
- **Rule J** (c2b1): jet suite `c2g1j` (58): golden_diff **58/58 identical exact** (per-frame CSV + 56 cue logs, ids normalised, golden
  MANIFEST sha256 OK, MANIFEST.txt 12:50 = not re-made), exit 0, check_rules **0 FAIL**; jetdef subset `c2g1d` (probe_pad,
  first_minutes W, unfold_speed, player_death_respawn, enemy_jet_duel; log "-rjchar=jetdef: def /Engine/Transient.DA_JetZero"):
  **5/5 identical exact**, exit 0, 0 FAIL.
- Disk: 21 GB free at the start, 15 GB at the end (never below 12).

## Open
- crash_30's arc is a short hop (body air 0.47 s, apex 1.10 m, 28 deg nose-down): A17's vz0 = 0.15 vn with the dig-in clearance gives
  no longer flight at 30 m/s without a larger k (lead's number).
- The 0.56 s dust-check stretch on crash_30 is the pose change, not dust (frames looked at); a reference taken with the body level
  would read it lower.
- As listed by lambo_phase2b_repair2: two-body square rams, W crash scenes at a corner / parked car / kerb, side camera + crash strip,
  kerb speed loss, overhang probe, speed vibration / upshift FOV kick, bus no-look pass. Devlog not written by this role.

## Commits
- 5c1ce2a Lambo 2B repair 2 cont (code = build c2b1, rule 40v, this file); this line: the next commit.
