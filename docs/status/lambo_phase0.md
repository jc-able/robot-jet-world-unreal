# lambo_phase0 status (Lambo game phase 0: the jet baseline)

Updated: Sat Nov 28 2026 ~12:20 EST (corrected by lambo_phase0b after the verifier's review,
`~/MiamiBlueTransformer/12_game/spec/phase0_review.json`). Spec: `~/MiamiBlueTransformer/12_game/spec/SPEC_LAMBO.md` (v2)
4.3 rule J, 4.6 items 1-2, 6.2 phase 0.
State: the first builder's step (11:15-11:45, runs base_a / base_b, no code change) left the gate OPEN: the respawn RNG made
enemy_jet_duel differ, and the no-op rebuild run was missing. **lambo_phase0b closed it: phase-0 gate MET** (details and
commands in `docs/status/lambo_phase0b.md`): the three unseeded `FMath` draws are seeded for bot runs only (normal play
unchanged), then two suite runs (p0b_a, p0b_b) and a run after a no-op rebuild (p0b_c) are 58/58 identical, 0 FAIL each, and
the golden set is re-made from p0b_a with no CUTOFF.

## Result (current)
- Jet suite with the seeded build (dylib 11:44:15): **58/58 scenarios ran (rc=0), check_rules 0 FAIL in all three runs**
  (rules 1-27, incl. the rules_p44/p46/p47 modules check_rules.py imports itself).
- Rule 24: **43 PASS + 15 N/A**; worst slide **18.0 cm first_minutes_W**, then crash_p47_stick_T 17.0 cm and
  enemy_ground_assault_T 15.1 cm (each PASS with one contact over 15 cm); probe_kb 12.7 cm, probe_pad 12.1 cm (0 over 15 cm).
  (The first version of this doc said "43/43, worst probe_pad 12.1 cm": wrong, 12.1 cm is only probe_pad's own worst.)
  Rule 27: 11 PASS. Same numbers in base_a and p0b_a.
- **Determinism: 58/58 bit-identical** between p0b_a and p0b_b, and p0b_a vs p0b_c (after the no-op rebuild): every per-frame
  CSV column except `real_ms` (checked raw, without the id normaliser) and all 56 cue logs byte for byte; the three rules
  reports are identical too. No tolerance diff and no CUTOFF needed: the gate is the exact diff.
- Golden set = p0b_a, in `Saved/RJTest/golden_jet/` (git-ignored) + a copy in `~/MiamiBlueTransformer/12_game/golden_jet_backup/`:
  58 CSVs + 56 cue logs + rules txt/json + `MANIFEST.txt` with a sha256 per file (golden_diff.py checks them before comparing).
- Old golden (base_a, unseeded build) vs p0b_a: 56/58 identical; enemy_jet_duel_T (frame 1381 on) and the
  enemy_ground_assault_T cue log (row 151 on) differ, i.e. only after the respawns, which now draw from the seeded stream.
- Bonus (first step): base_a against the v12s re-check run (before P55) was identical in 57/58 (same respawn exception), so the
  P55 camera flip changed no bot run.

## The respawn RNG (found in the first step, fixed in lambo_phase0b)
- `ARJEnemyDirector::PickSpawn` falls back to the auto layout on L_Test (no `EnemyAir` PlayerStart) and picked the angle with
  `FMath::FRandRange`, the global unseeded RNG; also `FMath::FRand()` as the tie-break between tagged PlayerStarts (the L_World
  path) and `URJFxComponent::Land` the crack decal yaw (`FMath::FRandRange(0, 360)`).
- Two scenarios respawn an enemy, both on L_Test, both were affected in base_a / base_b:
  - **enemy_jet_duel_T**: respawn at t = 23.02 s (frame 1381); the player CSV then differed by metres (positions up to 88 m,
    cam_yaw up to 49 deg, hits / shots / kills up to 3).
  - **enemy_ground_assault_T** (the first version said "identical": wrong): respawn at about t = 76-77 s (cue row 151) 2531 m
    from the player at a different point each run (base_a (-375283, -49774), base_b (-290969, -160738)); only the enemy's
    state diverged (its cue rows differ by ~1 km), the player CSV stayed identical because the respawned enemy did not reach
    the player before the scenario quits at 90 s. If a later DIFF shows up here after the respawn, check this first.
- Fix (lambo_phase0b, C++): bot runs (`-rjbot=<scenario>` or `-rjseed=N`, the same test as the roll stream `RollRng`) draw
  these three values from an `FRandomStream` seeded once per owner (`rjseed`, else 4646, hashed with the actor name):
  `ARJEnemyDirector::UseSpawnRng` / `SpawnRng`, `URJFxComponent::UseFxRng` / `FxRng`. Normal play (no -rjbot / -rjseed, i.e.
  JC's game and the packaged app) still calls `FMath::FRand` / `FMath::FRandRange` exactly as before.
- Respawn points are now the same every bot run: enemy_jet_duel (-327989, -308514), enemy_ground_assault (-389063, 2061)
  (Z 40000; same in p0b_a, p0b_b, p0b_c logs).

## What the first step ran (base_a / base_b, exactly as the v11 / v12 re-checks ran it)
| Step | Command | Time |
|---|---|---|
| disk / RAM / lock | `df -h /` 21 GB free; `memgate.py status` 105 GB available; `.ue.lock` free; dylib 09:31:20 newer than every Source / Config file, Source clean | |
| suite list | `cp Saved/RJTest/v11s_list.txt Tools/test/suite_jet.txt` (58 `scenario:quit:map` items, unchanged) | |
| run A | `Tools/test/run_scenarios.sh base_a $(cat Tools/test/suite_jet.txt)` | 11:15:42-11:24:24 (8 min 42 s) |
| run B | `Tools/test/run_scenarios.sh base_b $(cat Tools/test/suite_jet.txt)` | 11:24:24-11:33:06 (8 min 42 s) |
| rules | done by run_scenarios.sh: `check_rules.py <58 csv> --json Saved/RJTest/<prefix>_rules.json > <prefix>_rules.txt` | seconds |
| diff | `Tools/test/golden_diff.py base_b` (golden = run A) | ~1.3 s |

Each scenario goes through `Tools/ue/run_game.sh <tag> null` (project lock + memgate 8 GB, `-nullrhi -nosound -FPS=60
-Deterministic`), about 9 s each (first_minutes 13 s, the first one 19 s). Outputs: `Saved/RJTest/base_{a,b}_<scenario>_<T|W>.{csv,log,status}`,
`base_{a,b}_rules.{txt,json}`. Rule reports A vs B differ only in the enemy_jet_duel section (rule 13 largest-step time, rule 18 bank 85 vs 84).
These base_a / base_b files stay in `Saved/RJTest/`, but the golden set is no longer base_a: lambo_phase0b replaced it with
p0b_a (seeded build); for the lambo_phase0b runs see `docs/status/lambo_phase0b.md`.

## golden_diff.py (Tools/test/golden_diff.py; hardened by lambo_phase0b)
```
Tools/test/golden_diff.py <prefix> [--golden DIR] [--run-dir DIR] [--suite FILE] [--only s1,s2] [--tol] [--full] [--json OUT] [--max-lines N]
Tools/test/golden_diff.py --make-golden <prefix> [--golden DIR] [--backup DIR] [--note TEXT]
```
- First checks the golden set against its `MANIFEST.txt` (a sha256 per file); a missing or changed file = exit 2, nothing compared.
- Then, for every item of `Tools/test/suite_jet.txt`, compares the run's per-frame CSV `Saved/RJTest/<prefix>_<scenario>_<T|W>.csv`
  with `golden_jet/<scenario>_<T|W>.csv` AND its cue log `<prefix>_<scenario>_<T|W>_cues.csv` with `golden_jet/<scenario>_<T|W>_cues.csv`
  (rows in firing order; a cue log on one side only is a DIFF; jet_release_inverted and rt_hold write none). An item without an
  explicit map is looked up without the `_<T|W>` suffix in the run, as run_scenarios.sh names it.
- Exit 0 = all identical, 1 = a difference, 2 = a file missing / bad MANIFEST / an option without its value. One line per
  scenario and per cue log (`SAME`, or `DIFF` with, per column, the count, the largest difference and the first frame / cue row)
  plus the first N differing values.
- Ignored: `real_ms`, and every column the run has that the golden set does not (the car columns phase 1 appends are listed as
  "extra run columns ignored"). A golden column missing from the run, or a different frame / cue-row count, is a DIFF.
- Id normaliser (rule J): `target_id` and every token that STARTS with `hit:` map to their first-seen order per file (`IdOf` =
  `GetUniqueID() % 100000` moves when any UObject is added); `melee_hit:N` is the combo step and is compared as is.
- Default = exact, strictly: equal text or numbers of equal value (1.50 == 1.5), events / cues tokens IN ORDER token by token,
  angles NOT wrapped (0 vs 360 is a DIFF). `--tol` = the spec 4.6 fallback, only to size a difference (the gate is exact):
  positions 0.1 cm, speeds 0.1 % (0.01 cm/s floor), angles 0.01 deg wrapped at 360, cue x/y/z 0.1 cm, dist_m 0.001 m,
  vol_db 0.01, pitch 1e-4 (tables `TOL`, `CUE_TOL`); events / cues tokens stay exact and in order ("events identical").
- `CUTOFF` table: empty (the respawn is seeded); `--full` ignores any entry. Add one only with the lead's / JC's OK.
- Tests (lambo_phase0b, synthetic copies in the scratchpad): p0b_b vs p0b_a 58/58 SAME; base_b vs base_a finds enemy_jet_duel
  (frame 1381) and the enemy_ground_assault cue log (row 151); reversed event order in one frame = DIFF in both modes; yaw
  0 vs 360 = DIFF exact, SAME --tol; cue pitch +0.0001 = DIFF exact, SAME --tol; target ids +1234 plus an extra column = SAME;
  one changed golden byte = exit 2 (sha256); a map-less suite item finds `<prefix>_<scenario>.csv`; `--json` without a value = exit 2.

The gate for every car round (4.6): `Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_jet.txt)`, then
`grep -c "rule [0-9]*: FAIL" Saved/RJTest/<prefix>_rules.txt` must print 0, then `Tools/test/golden_diff.py <prefix>` must exit 0.
Re-make the golden set (only when the jet is MEANT to change, with the lead's OK): two fresh runs, golden_diff of one against the
other must be 58/58 SAME, then `Tools/test/golden_diff.py --make-golden <prefix> --backup ~/MiamiBlueTransformer/12_game/golden_jet_backup`.

## Open items
1. Devlog (CLAUDE.md rule): the lambo_phase0b fix is not yet in `docs/devlog/` (Chapter 7); left to the lead, who owns those files.
2. Cue-log `owner` names (`RJEnemy_0`, `RJCharacter_0`) are compared as text: if a car round spawns extra actors of these classes
   before the jet's, names could shift; normalise them like the ids if that happens (not needed today).
3. A respawn is still the most sensitive point: any car change that moves the jet player at a respawn changes the seeded draw's
   result (the angle is relative to the player's camera), so a DIFF in enemy_jet_duel / enemy_ground_assault after t = 23 s /
   77 s means "the player state at the respawn changed" first.
