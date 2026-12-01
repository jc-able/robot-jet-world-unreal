# Status: tca_skill (JC's P51 skill update) — DONE

Fri Nov 27 2026, ~8:00 PM EST. No engine runs, no edits in this project except this file.

## What was done
- Skill `transformer-character-animation` updated:
  - `SKILL.md`: new optional **step 12 "Playable in a game engine"** (when to use, six-part method, checkpoints, costs); step table
    and "how far" question include it; step 8 fold rules gain "in stride, no nose-up"; steps 9-11 gain the low-res review with the
    final look before 4K; two new time-saving rules (review before heavy work; the user's notes as numbered rules judged on
    rendered output); cost rows (review render, Tripo rigs/presets, ElevenLabs loops, the Unreal game); description now also
    triggers on playable / game / Unreal (999 characters, under 1024).
  - NEW `references/07-playable-in-unreal.md` (13 sections: plan, skeleton from the rigid fold, 120 fps carrier-root clips +
    sidecars, runtime incl. the pose-blend weight trap and the upper-body layer trap, movement rules as numbers, Tripo for game
    clips, sound, world, testing on rendered runs, Mac packaging + Xbox pad, habits, proven vs in progress). Crash physics / ragdoll
    and the P48 gun sounds are marked IN PROGRESS, not proven.
  - `05-transformation-chain.md`: fold rule "in stride"; new section 12 momentum (visible centroid as the physical point, ignition
    at fold end, low hop, one-foot take-offs); section 15 pointer to 07.
  - `06-shot-and-render.md`: v5-v5.3 motion (core rotation from Tripo's preset run, arm cap in the torso frame, one-foot take-offs,
    no nose-up descent, unfold low at speed, one-foot landing, dive roll, get-up as the run's first stride, knee pole + planted-knee
    clamp, short-shin reach), cameras (aim at body centre, keys past shot ends, cut on a plant), sound (original-video cuts, air rush,
    lock ducking, -1.3 dBTP for AAC), critic rounds and "no fix claim before a checker".
  - `traps.md`: 43 -> 85 traps (film v5 traps + a new "Step 12" section); `tool-routing.md`: game-engine section;
    `assets/STATE_TEMPLATE.md`: step 12 row + numbered user rules; NEW generic `scripts/loop_seam_check.py` (seam jump, level step,
    grid error; tested on synthetic good / click / dip loops).
- Shareable copy mirrored: `docs/devlog/skill/transformer-character-animation` in the robot project (`diff -rq` prints nothing);
  `transformer-character-animation.skill` rebuilt (104 files, same layout as before, unzipped copy matches the skill exactly).
- Privacy: skill tree scanned with the devlog checker's patterns + the private-word list + names/paths: 0 hits. Robot devlog
  `check_devlog.py --extra .devlog_tools/private_literals.txt`: OK.
- Robot devlog Chapter 15: a short "skill updated" note (+ the at-a-glance "Last updated" cell).
- Committed and pushed in the robot repo (docs/devlog only): `727107b`, `98e1df7` ("Skill: transformer-character-animation update
  (film v5 + playable in Unreal)").
- Memory: the author's memory note (update block, 11-27) and its line in the author's memory index.

## Open
- When the crash round (ragdoll) and the P48 gun sounds are checked, update `references/07-playable-in-unreal.md` sections 6, 8 and
  13 (marked IN PROGRESS), re-mirror, re-zip, push.
- The skill has still never had a live end-to-end test (unchanged).
