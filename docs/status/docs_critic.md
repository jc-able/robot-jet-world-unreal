# docs_critic (P52 docs workflow): independent check of the devlog and the skill

Updated: Sat Nov 28 2026, ~8:05 AM EST. State: DONE. Verdict: FAIL (no high findings; fix the medium items, they are text edits).
Read only. No engine runs. Nothing outside this file was changed.

## What passed
- Prompts: a fresh extraction of the lead session from 02:37 UTC (14 owner messages, 3 mid-task) matches PROMPTS.md P39-P52 word
  for word. Mid-task marks are right. The four questions Claude asked (6:53 AM, 7:05 PM, 7:22 PM, 1:50 AM) are quoted exactly as
  Q01-Q04. The extractor found no other questions and no multiple-choice answers.
- check_devlog.py with the private-word list: OK (77 links, 34 media files, 9 clips, 0 unlinked). Extra grep: no /Users/, user
  name, email, UUID, wf id, IP or key in docs/devlog. The 9 clips: 1280x720, H.264 + AAC, 9-28 s, 1.4-7.3 MB, only an encoder tag.
  The 9 posters (one montage) show nothing private.
- Time and tokens: all 7 TIMELINE rows rerun with session_stats (UTC windows). Ch1-Ch6 match exactly. The whole-project row
  matches within the snapshot (34.16 h, 77 agents, 2,408.8 M).
- 20 numbers checked against their sources, all found: 22/33/44 m and 156-328 m (Capture README v12, p47_repair); unfold
  0.268-0.272 s (cpp_interfaces 839); 58 headless + 22 rendered, rule 27 11/11 (recheck_v12); poses 2 cm before, 43-47 cm after
  (Capture README v12, line 47); paths 11/18/26 deg; slides 0.7/1.5/2.7 m; probe_pad 51.7 -> 12.1 cm; 0 of 24 clangs (v11 73 of
  97); b = 0.144 |v_n|^0.77; ElevenLabs 293 + 42 = 335; 3,332 + 600 = 3,932 (HANDOFF 90); 28 GB free (recheck_v12, HANDOFF 126);
  app 1.2 GB (du); v10 52 headless + 17 renders; punch pop 132 -> 9.1 cm; chest roll +-10 -> +-5 deg; jet 60/48 deg/s, bank 65,
  wings level 0.55 s (README_v8); get-up 3.5-8.3 s (Capture README 59).
- Skill: the skill and the robot repo's copy match (diff -rq empty); the .skill zip unpacks to an identical tree (104 files);
  robot repo master = origin/master = d186c30 after a fetch; description 999 characters; no user name, email, path, ID or key.
  Crash physics shipped in code, no ragdoll, gun sounds in the game, and "not yet played / not yet heard" are all stated.

## Findings
1. MEDIUM, devlog Ch6 overstates the crash fix. DEVLOG Ch6 says "a repair fixed it" and "the poses now differ by 43-47 cm". The
   v12 re-check (recheck_v12.md, Capture README v12 "Open problems" 2) keeps a residual for JC's eye: from about +2 s the pose at
   145 and 234 m/s still looks much alike. Also open there: the old crash_terrain case has limbs trailing on 0 % of frames, take D
   AAC peak -0.2 dBFS, and the v11 carry-overs. Ch6 has no "still open" list. The skill (07 section 14) does state the residual.
2. MEDIUM, the ragdoll story is told as the brief's fallback "on time". The brief (briefs/p47_crash.md item 4) made the ragdoll
   the preferred option and allowed the kinematic version only if a ragdoll was "not working by 10:30 PM". The crash agent never
   prototyped one and committed at 9:25 PM, before that time (p47_crash.md, cpp_interfaces 831). D28 ("under the brief's fallback
   rule"), DEVLOG Ch6 ("as the brief allowed") and skill 07 section 12 ("The fallback shipped on time and passed") read as if the
   time-box ran its course. It did not: the preferred option was skipped. The kinematic version also failed its first check (v11)
   and passed only after the repair. This is an AI-shortcut moment the devlog skill asks to record.
3. MEDIUM, chapters do not carry Claude's questions. Q01-Q04 exist in PROMPTS.md, but DEVLOG.md never names them: Ch2-Ch6 have no
   "What Claude asked back" section (only the P52 side note lists "Q01-Q04"). Q01 (Ch3 end / Ch4 answer), Q02 + Q03 (Ch5-6) and
   Q04 (Ch6, the ragdoll offer passed over) belong in their chapters.
4. MEDIUM, Chapter 4 is thin. No "In one minute", no "Decisions", no "Problems hit". DECISIONS.md has no chapter-4 row: JC's P40
   overturning D10 / Q1 (brake first -> no braking) and the lead's choice to generate the jet loops with ElevenLabs (the videos
   hold only 3.2 s of steady jet) are not logged as decisions. The failed first check (braking bot, inaudible boom) appears only in
   talking points. Chapters 2-3 also have no Decisions section (all of D01-D19 are tagged Chapter 1).
5. LOW, D24 / D25 chapter tags disagree. DECISIONS.md tags D24 and D25 as chapter 5; DEVLOG Ch5 lists "D24" for both P46 and
   P49; Ch6 lists D24 and D25 separately.
6. LOW, no motion before/after for the crash. Saved/Capture has v10_takeE_crash_rolls (old crash) and v11_takeE_crash_physics
   (the "every fall looks the same" version). A v11 vs v12 clip pair at the same scripted moment would show the D29 story
   (talking point 2 of Ch6) on screen; MEDIA_INDEX says no "before" exists.
7. LOW, small time and number mismatches. v8 videos were sent at 1:54 PM (transcript; PROMPTS says 1:54) but TIMELINE says 13:58.
   The gun demo was sent at 7:48 PM (TIMELINE / PROMPTS / HANDOFF say 7:49). The P44 spec took "17 minutes" (DEVLOG Ch5, skill 13)
   vs "18 minutes" (VIDEO_OUTLINE Ep4); the design round was 10:28-10:44 (16 min). "Within 0.2 % of the formula" (Ch6, Ep5, skill)
   was measured on the first crash version (cpp_interfaces 835: 234 -> 11.3 m/s, old constants), not after the repair. "Back-first
   on 92-100 % of falling frames" is the v11 figure for the 100 m cases; the terrain skim is 37 % after the repair.
8. LOW, two whole-project totals. At a glance: 34.2 h, 77 agents, 2,409.5 M (to 7:47 AM). VIDEO_OUTLINE Ep5 / Option B and skill
   13: 28.2 h, 75 agents, 2,388 M "to the final app" (the 1:50 AM chat report). session_stats to 06:50 UTC gives 28.21 h, 75,
   2,392.5 M (9.08 M output). Use the session_stats figure and name the window.
9. LOW, the robot devlog Chapter 15 still says "The crash physics and the gun sounds are marked as still in progress" (DEVLOG.md
   line 2938 of the robot repo); the line below gives the final state. A viewer reads a contradiction. The writer reported this.
10. LOW, the game devlog is committed (75859f5) but not pushed: the repo has no remote. devlog-skill section 2 step 8 expects a
    push. Creating a remote is JC's call; say so in the final report.

## Not checked
- The 9 clips were checked by poster only (one montage), not frame by frame. The other 25 images were not opened again.
