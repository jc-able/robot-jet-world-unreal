# Role "clips" (wave 2, next to transforms): the car robot's clip faults the world role's suite found

Lead: the Mon Nov 30 2026 session (JC's P68 "Go ahead and complete the project."). Status file: `docs/status/lambo_clips.md`.
Rules: `docs/briefs/lambo_finish/BASE.md` (all of it); the plan: `PLAN.md`. Start from `docs/status/lambo_moves.md` (the P12
retarget, its tools, the 2.9 table, how to re-run) and `docs/status/lambo_world.md` ("Findings for other roles").

## Owns
`Tools/blender/car/p12_retarget/**`, `SourceArt/car/p12_retarget/**`, the loco export `Tools/blender/car/export/export_loco_car.py`
+ `verify_loco_car.py` (not the carmesh patch), `SourceArt/car/export/r9D/loco/**`. You RUN `Tools/ue/content/reimport_car.sh r9D`
(owned by the transforms role: never edit it; it re-exports the 26 clips onto r9D's skeleton, imports, applies the look, the config,
the cues and the clip check). No C++: when a fault's cause is in C++ (a blend, a cut, a literal), write it under "For transforms" in
your status with the evidence; the lead forwards it.

## The faults (car suite on the real clips, the world role's runs; rules from `Tools/test/check_rules_car.py`)
1. **Rule 8, A_Idle -> A_Walk**: the visible centroid steps 3-5 cm at the switch (limit 2 cm beyond v dt): car_switch t 9.43,
   car_enemies t 15.97 / 24.17. moves never measured this junction (its list: GetUp -> Idle, Idle -> KnockBack, ...). Find whether
   it is the clips (centroid / pose mismatch at the phases the game blends) or the game's blend, and fix the clips' side.
2. **Rule 23, A_PunchCross_R standing**: foot_l moves 24 cm in one frame (car_enemies t 2.83). A pop: find the key or the entry
   phase that does it (the jet's own clip passes) and fix it.
3. **Rule 27 (g), A_CrashFallBack**: a limb joint is 137 / 55 / 54 cm below the torso at the touchdown of the 30 / 60 / 97 m/s
   crashes (limit 50; the back is down: back.z -0.78 / -1.00 / -1.00 passes). The body must land on its back with the limbs
   trailing, as the jet's does (JC P46: "arms and legs should point away from the direction at which the character is falling").
4. **What a player sees most**: A_Run's 14 cm FWHEEL / UPPERARM intersection on every key, the falls' 16.6 cm, PunchHook's 10 cm
   (moves' 2.9 table). Look at them in the game at 1440p from the game camera (hidden render runs); fix the ones that show
   (per-clip pod / arm offsets), keeping the run <-> fold / unfold seams at 0.000 cm (the game cuts into the fold) and every
   junction of moves' table.

## Proof
For each fault: the number before / after from the same scenario (`Tools/test/run_scenarios.sh` with `RJ_EXTRA="-rjchar=car"`,
the rule's checker), the clip check of the reimport (<= 0.1 cm), the seams, and a rendered run you looked at (a contact sheet of
the moment). The jet's content stays untouched (`git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips`).
The transforms role builds C++ in the same engine at the same time: hold the engine lock only as long as a step needs.

## Final message (<= 250 words)
Verdict, commits, before / after per fault, what went to "For transforms", what is left.
