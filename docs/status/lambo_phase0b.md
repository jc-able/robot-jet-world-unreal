# lambo_phase0b status (Lambo game phase 0, finished: seeded bot RNG, determinism, golden_diff hardening)

Updated: Sat Nov 28 2026 ~12:20 EST. State: **DONE, phase-0 gate met** (SPEC_LAMBO 4.6 item 2 / 6.2 phase 0: two runs AND one
no-op rebuild diff clean, 0 FAIL). Builds on `docs/status/lambo_phase0.md` (now corrected) and the verifier's 7 problems in
`~/MiamiBlueTransformer/12_game/spec/phase0_review.json`.

## 1. Seeded RNG for bot runs (C++; normal play unchanged)
- `Source/RobotJetWorld/Private/RJEnemyDirector.cpp` `PickSpawn`: the PlayerStart tie-break (`FMath::FRand()`) and the auto-layout
  respawn angle (`FMath::FRandRange(-60, 60)`) now read `UseSpawnRng() ? SpawnRng.<same call> : FMath::<same call>`.
- `Source/RobotJetWorld/Private/RJFxComponent.cpp` `Land`: the crack decal yaw `UseFxRng() ? FxRng.FRandRange(0, 360) : FMath::FRandRange(0, 360)`.
- Bot-run test (once per object, cached): `-rjseed=N` -> seed N; else `-rjbot=` (any value; lambo_phase1b dropped the non-empty test, so an empty value counts too, as RollRng) -> 4646; else normal play (mode 0,
  the old FMath call). The same rule the roll stream (`ARJCharacter::PickRollType`, RollRng) already uses. Seed hashed with the
  director's / FX owner's name (one stream per owner). Members in `Public/RJEnemyDirector.h` (`mutable SpawnRng`, `SpawnRngMode`,
  `UseSpawnRng()`) and `Public/RJFxComponent.h` (private `FxRng`, `FxRngMode`, `UseFxRng()`).
- Why not `-Deterministic` itself: JC's editor test renders also pass `-Deterministic` (run_game.sh) while he may play by hand;
  `-rjbot` / `-rjseed` are what mark a scripted, repeatable run. The packaged app (no arguments) is normal play.
- No other unseeded `FMath::Rand*` / `FRand*` / `VRand` call exists in Source (grep).
- Build `Tools/ue/build_editor.sh p0b_seed` 11:43:59-11:44:16, rc 0, 4 actions (2 cpp + module + link), no compile warnings (only the engine's existing Fab plugin notice, in every build log); dylib 11:44:15.

## 2. Runs (each `Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_jet.txt)`, headless, -FPS=60 -Deterministic)
| Run | Time | rc | check_rules |
|---|---|---|---|
| p0b_a | 11:44:33-11:54:06 | 58/58 rc=0 | 0 FAIL |
| p0b_b | 11:54:06-12:03:57 | 58/58 rc=0 | 0 FAIL |
| no-op rebuild `build_editor.sh p0b_noop` | 12:04:20-12:04:23 | rc 0, "Target is up to date", dylib still 11:44:15 | |
| p0b_c | 12:04:29-12:14:15 | 58/58 rc=0 | 0 FAIL |

- p0b_b vs p0b_a and p0b_c vs p0b_a: **58/58 identical** with `golden_diff.py` (exact, per-frame CSV + 56 cue logs) AND raw
  (every CSV column except `real_ms`, no id normalising: 58/58 equal; cue logs 56/56 byte-identical); the rules reports are
  identical apart from the prefix. Respawn points now the same each run: enemy_jet_duel (-327989, -308514, 40000),
  enemy_ground_assault (-389063, 2061, 40000).
- Old golden (base_a, unseeded) vs p0b_a: 56/58; only enemy_jet_duel_T from frame 1381 and the enemy_ground_assault_T cue log
  from row 151 differ, i.e. exactly the two respawns (the seeded stream picks another angle than base_a's global RNG did).
  first_minutes_W (L_World, the tie-break path) is unchanged.
- Rule 24: 43 PASS + 15 N/A, worst 18.0 cm first_minutes_W, 17.0 crash_p47_stick_T, 15.1 enemy_ground_assault_T (one contact
  > 15 cm each), probe_kb 12.7, probe_pad 12.1. Rule 27: 11 PASS. Same as base_a.
- Disk 21 -> 20 GB free; RAM 106 GB available; run outputs `Saved/RJTest/p0b_{a,b,c}_*` (~239 MB, git-ignored).

## 3. golden_diff.py (Tools/test/golden_diff.py), per the verifier
- Cue logs (`*_cues.csv`) are compared too, row by row in firing order; a cue log on one side only = DIFF.
- Exact mode is strictly exact: event / cue tokens in order; no angle wrap (wrap only in `--tol`).
- `--tol` keeps the spec 4.6 tolerances (`TOL`, new `CUE_TOL`); event tokens stay exact there too ("events identical" in 4.6).
- `MANIFEST.txt` with a sha256 per file, checked before every compare (exit 2 on a missing / changed golden file).
- `--make-golden <prefix> [--backup DIR] [--note TEXT]` writes the set + MANIFEST and verifies it.
- Map-less suite items use run_scenarios.sh's naming (no `_<T|W>` in the run files); an option without a value = exit 2.
- `CUTOFF` table emptied (the respawn is seeded).
- Usage and the synthetic tests: `docs/status/lambo_phase0.md`, section golden_diff.py.

## 4. Golden set
`Saved/RJTest/golden_jet/` = p0b_a: 58 CSVs + 56 cue logs + `p0b_a_rules.{txt,json}` + `MANIFEST.txt` (62 MB), and the same set
in `~/MiamiBlueTransformer/12_game/golden_jet_backup/` (identical MANIFEST). `golden_diff.py p0b_b` and
`golden_diff.py p0b_c --golden ~/MiamiBlueTransformer/12_game/golden_jet_backup` both: 58/58 identical, exit 0.

## Left / open
- Devlog Chapter 7 entry for this fix: lead-owned (`docs/devlog/`), not written here.
- Verifier items now handled: 1 (gate: no-op run done, no CUTOFF), 2 (enemy_ground_assault), 3 (cue logs), 4 (rule 24 line),
  5 (strict exact, map-less items, opt guard), 6 (sha256 + backup). Item 7 (devlog, time/token stats) is the lead's.

## How to resume / re-check
`Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_jet.txt)`; `grep -c "rule [0-9]*: FAIL" Saved/RJTest/<prefix>_rules.txt`
= 0; `Tools/test/golden_diff.py <prefix>` exit 0. Builds only through `Tools/ue/build_editor.sh` (project lock).
