# Robot Jet World · Video outline

A suggested way to turn the devlog into videos. Every number listed is one the devlog sources (chapters in [DEVLOG.md](DEVLOG.md),
times in [TIMELINE.md](TIMELINE.md), quotes in [PROMPTS.md](PROMPTS.md)). Clips are test-bot recordings unless marked otherwise.

**Through-line:** "I asked for an open world where I play my transforming robot. A team of AI agents built it in Unreal overnight,
I played it with an Xbox controller, and they rebuilt it from my notes."

## Two ways to cut it
| Option | Shape | When to pick it |
|---|---|---|
| A. Series | 5 episodes of 8–15 min + Shorts | each milestone has its own before → after payoff |
| B. One long devlog | 25–30 min with chapter markers | one "I turned my AI film into a playable game in 28 hours" video |

## Series at a glance
| Ep | Working title | Chapters | Length | The payoff |
|---|---|---|---|---|
| 1 | The Robot Has No Skeleton | 1–2 | 10–12 min | the film's robot runs, folds, flies and rolls in Unreal |
| 2 | My AI Made the Game Sepia | 3 | 8–10 min | sepia before → the film's cool city after, in motion |
| 3 | Mach 1 Transformer | 4 | 8 min | a 200 m/s unfold with no braking, the sonic boom |
| 4 | I Played It, and It Was Hard to Fly | 5 | 12–15 min | JC's notes → normal controls, combat, enemies, a visible crash |
| 5 | Make the Crash Mathematically Right | 6 | 10–12 min | physics crashes, heavy guns, the final app |
| 6 | My AI Called the Reference Video Unnatural | 7 | 12–15 min | JC's sheets -> Tripo -> a Lamborghini that jumps, folds in the air and lands driving |
| 7 | One Sentence: "Complete the Project" | 8 | 10–12 min | a V12 built from a rotary engine, the air unfold, jet <-> car in one session, the finished app |

## Episode 1 · The Robot Has No Skeleton
**Chapters:** 1–2 · **Covers:** Thu Nov 26, 9:37 PM – Fri Nov 27, 1:40 AM
**Hook (first 15 seconds):** the approved film's robot folding into the jet, then the words of P39 on screen ("make an open world in
the Unreal ... game engine ... switch between the flying fighter jet and the humanoid robot") and the catch: "The film's robot has
no skeleton: 670 rigid pieces on 19 animated empties."
**Beats:**
1. P39 verbatim; D01 (dictation: "the Unreal and game engine" = Unreal).
2. The catch: no armature. Six reader agents + a gaps critic (9:46–10:36 PM); the test export matched the film within 0.57 mm.
3. The plan attacked before any code: three Opus critics, 80 findings (fidelity 19, engineering 34, play feel 27), all confirmed (D09).
4. JC is asleep: six choices built as defaults and saved as questions (D17, Q01).
5. Six builders in parallel (D19); the first in-game frame at 12:21 AM (show `media/02_first_playable/01_after_first_ingame_run.jpg`),
   the fold off the tower at 74 km/h (`02_after_first_ingame_fold.jpg`), the avenue run (`03_after_world_street_run.jpg`).
6. The bug the bots could not see: holding back made the robot run across the screen; Claude caught it on held-input screenshots
   (`06_pair_camera_follow_fix.jpg`, before | after).
**Numbers on screen:** 670 parts / 19 empties → 691 bones; 0.57 mm; 80 findings; 107 min for the build wave; 16.3 km world;
32,915 city objects; 107,804 trees; 145 sounds; 114 fps median in the city (2560×1440); Ch1+Ch2: 4.04 h, 28 agent runs, 690.6 M tokens.
**Clips to record fresh:** the film and the Blender scene (the empties and parts) for the "no skeleton" beat; the workflow view with
the reader and critic agents running; a fresh bot run of the first playable on the tower roof (none was kept from Chapter 2).
**Ends on (next episode's problem):** it moves like the film, but put it next to the film and the game is sepia.

## Episode 2 · My AI Made the Game Sepia
**Chapters:** 3 · **Covers:** Fri Nov 27, 1:40–7:00 AM
**Hook (first 15 seconds):** the before/after clip pair as a wipe: `media/03_film_look/04_before_film_look_motion.mp4` →
`05_after_film_look_motion.mp4` (the same scripted moment), with "The AI judged its own game against the film."
**Beats:**
1. The independent checker's side-by-side sheet: film vs game, sepia and a near-black robot (`01_before_film_look.jpg`).
2. The cause: a white-balance setting of 6800 plus a default cloud layer → 5600, no cloud layer, the film's fill lights on the robot.
3. The after sheet at 12 matching moments (`02_after_film_look.jpg`); the clip pair again, full length.
4. The world fills in: mountains to 40 km, 311,371 trees, 13,363 rocks; the robot bounces off walls instead of freezing.
5. The Mac app (`03_after_final_app_run.jpg`): 1.15 GB, 92 s to build; the Shipping build that failed on one editor-only call.
6. Delivery at 6:53 AM with Q01: "Do you want to keep these six defaults, or change any of them?"
**Numbers on screen:** sky hue 66 → 209 (film 200); robot backlit luma 34 → 63 (film 86); 13 rule checks, 0 failures; the app
~107 fps; the forest at 1440p ~55 fps (the open performance item); Ch3: 5.23 h, 14 agents, 529.4 M tokens.
**Clips to record fresh:** none needed; optionally a fresh run of the forest flight to show the 55 fps item.
**Ends on (next episode's problem):** JC wakes up and answers one question: "The plane should not slow down to transform."

## Episode 3 · Mach 1 Transformer
**Chapters:** 4 · **Covers:** Fri Nov 27, 8:39–10:10 AM
**Hook (first 15 seconds):** `media/04_afterburner/01_clip_afterburner_sonic_boom.mp4` from the afterburner to the boom (the vapor
collar at about 9 s into the clip), then P40 on screen: "It should transform while going at speed".
**Beats:**
1. P40–P42 verbatim (mid-task messages: ElevenLabs and Higgsfield allowed; "It just sounds like it's a Transformers movie.").
2. The first round's check fails: the test bot still braked, and the sonic boom could not be heard on a phone speaker.
3. The fix: no braking at all (overturns the Q1 default); `02_clip_unfold_at_200.mp4`: 200.0 m/s from the press to the ground, then
   12 rolls.
4. Sound: every effect cut from the original videos; the jet loops generated because the videos hold only 3.2 s of steady jet sound.
**Numbers on screen:** 200.0 m/s held; 5 / 12 / 16 rolls from 80 / 200 / 300 m/s; 12 rolls in 3.3 s; 343 m/s = Mach 1; afterburner
30 m/s² to 400 m/s; ElevenLabs 3,332 credits, Higgsfield 0; 15 rule checks, 0 failures; Ch4: 1.49 h, 7 agents, 146.4 M tokens.
**Clips to record fresh:** a phone-speaker test of the boom (JC listening) if he wants the "can you hear it" moment.
**Ends on (next episode's problem):** "Open it on this device so I can play" (P43): the first time a person plays it.

## Episode 4 · I Played It, and It Was Hard to Fly
**Chapters:** 5 · **Covers:** Fri Nov 27, 10:12 AM – 8:21 PM
**Hook (first 15 seconds):** JC's own playtest footage (to record) under his P44 line "It's very hard to control the fighter jet at
the moment", then the crash-camera before/after card (`media/05_playtest_combat/03_pair_crash_camera.jpg`).
**Beats:**
1. P43: the Xbox controller found switched off, the app opened full screen. P44 in full (the long list), read as nine items.
2. A 702-line spec by 10:44 AM, 16 minutes after the design round started (10:28 AM); Tripo: 19 presets for 215 credits, the get-up and back fall made in
   Blender because Tripo has none (D21).
3. The check fails the build: every animation blend had run backwards since the first playable (the robot glided at run starts).
4. The waving blaster arm (`04_before_blaster_aim.jpg` → `05_after_blaster_aim.jpg`) and the crash camera that lost the robot.
5. Fix round 2: one continuous run blend, over-the-shoulder aim, attacking enemy jets; `07_clip_new_controls.mp4` and
   `08_clip_first_minutes.mp4`.
6. P45 "How much longer until it's done?" and Q02; JC chooses which items stay open.
**Numbers on screen:** corners 0.27 s, reversals 0.25 s, start 0.65 s, stop 0.58 s; sway 0 on every frame; jet 60 deg/s at 80 m/s,
wings level in 0.55 s; nose guns 20 rounds/s; a 9-roll chain using all 3 roll types; suite 52 scenarios, 0 failures; Ch5: 9.04 h,
20 agents, 698.0 M tokens.
**Clips to record fresh:** JC playing with the Xbox controller (his own phone or screen recording; none exists yet); the new jet
controls by hand.
**Ends on (next episode's problem):** "the crash fall looking the same at any speed" and "ragdoll physics might be even better".

## Episode 5 · Make the Crash Mathematically Right
**Chapters:** 6 · **Covers:** Fri Nov 27, 7:15 PM – Sat Nov 28, 1:50 AM (plus the 7:38 AM documentation round)
**Hook (first 15 seconds):** `media/06_crash_physics/02_clip_crash_headon_75_vs_234.mp4` (75 m/s, then 234 m/s from the side), with
P46's "fall towards the direction that makes sense mathematically".
**Beats:**
1. P46–P48 verbatim; Q03 and "No, wait for all" (P49).
2. The physics in plain words (D26): bounce back a little, friction along the wall, then gravity and air drag.
3. The ragdoll question: not built, and why (D28); JC's "if possible" stays open (Q04).
4. The checker catches the AI's shortcut: an extra sideways brake made every fall the same (2 cm apart); removed (D29), 43–47 cm apart.
5. Heavy guns and metal hits: `04_clip_combat_gun_sounds.mp4`; the 56-second old-vs-new demo.
6. Running out of usage: P50, the handoff document, status files, the skill update (P51); the app packaged at 1:45 AM (D30).
**Numbers on screen:** head-on 75 / 145 / 234 m/s lands 22 / 33 / 44 m out; 60 deg hits land 156–328 m away; unfold 0.27 s; the bounce
within 0.2 % of the formula (first version); back-first on 92–100 % of falling frames (100 m cases); v12: 58 headless + 22 rendered runs, 0 failures; ElevenLabs
335 credits for the guns; weekly usage 91 % → 94 %; whole project to the final app (to Sat 1:50 AM, session_stats): 28.2 h wall clock, 75 agent runs, 2,392 M tokens (9.08 M output).
**Clips to record fresh:** JC playing the final app (crashes at different angles, the guns with sound) — no person has played this
build yet; the handoff document scrolling on screen.
**Ends on:** the open question for the next episode: a real ragdoll (Q04), and the three items JC chose to leave open.

## Episode 6 · My AI Called the Reference Video Unnatural
**Chapters:** 7 · **Covers:** Sat Nov 28, 9:55 AM - Sun Nov 29, 2:55 PM
**Hook (first 15 seconds):** the in-game v0 strip (`media/07_lambo/01_ingame_v0_run_fold_drive_unfold.jpg`) as motion from wave 4's
capture, with P61's "The reference video doesn't do a good job of making it a natural transformation."
**Beats:**
1. P56 verbatim: a second transformer from JC's two sheets; Seedance drafts, "Pick the best one and continue" (D34).
2. P58: "in stride"; four drafts, the ground fold and the ground unfold picked (D36); five stages, five Tripo models (200 credits).
3. The impossible fold: the planted-leg version needed a 1.75 g brake; P61's jump fold instead (D53): real ballistics.
4. "It should happen really fast" (D57): the fold done ~0.65 s after take-off, the car falls 3.2 m and lands at 7.9 m/s.
5. The weak link: in-between models rebuilt from blurry video frames read as a jumble at full speed (rounds 6-8).
6. Usage runs out: P64, v0 goes in as it is (D59); the private GitHub repo (D60).
**Numbers on screen:** 0-100 km/h in 2.88 s, 349 km/h top speed, 100-0 in 31.2 m (the box car first); the jet's 58 runs identical
throughout; 131 agents, 68.0 agent-hours, 3,346 M tokens; Tripo 400, Higgsfield ~304 credits.
**Ends on:** the open list (round 9, the other 21 moves, sound, look, switching) -> Episode 7.

## Episode 7 · One Sentence: "Complete the Project"
**Chapters:** 8 · **Covers:** Mon Nov 30, 9:59 AM - (end of the round)
**Hook (first 15 seconds):** `media/08_lambo_finish/04_clip_fold_middle_side_by_side_slow.mp4` (the fold's middle, before | after
at 0.25x), with P71 on screen: "Focus only on this issue".
**Beats:**
1. One sentence -> a plan in waves, every agent owning its own files (`docs/briefs/lambo_finish/PLAN.md`); D62's two readings.
2. No V12 in the library: the RX-8 rotary turned into a V12 with a comb filter; the phone demo (`SourceArt/car/sound/demo/`).
3. Round 9: three models beat four at real speed (D67); the tyres that wobbled and the windows that were holes (D66).
4. Tests that lie: the bot's double trigger, the car's head behind its back, the jet passing a test only by a sign bug.
5. The jet must not change: 58 runs identical after every change; the one deliberate change, the jump, told to JC (D70).
6. The independent check fails one thing JC would see; P71 narrows the round to it; the colour pass (`03_clip_fold_middle_side_by_side.mp4`).
**Numbers on screen:** the fold lands 16.03 -> 16.03 m/s; tyre wobble 5.3-7.2 deg -> 0.006 deg; the engine within 0.66 % of its
model; 66 car scenarios 0 FAIL; light-grey pixels in the fold's middle 1.03 % -> 0.09 %; 8.2 h, 12 agents, 1,961 M tokens.
**Clips to record fresh:** JC switching jet <-> car with the pad, a fold at a sprint, and driving off a roof into the air unfold (no
Mac app this round: the dev-build launcher or `-rjchar=car`).
**Ends on:** what is still open (Chapter 8, "What is left"): eleven smaller findings with a parked patch, a new Mac app.

## Option B · One long video (25–30 min)
Chapter markers, in order: 0:00 cold open (the sonic boom clip + the crash clip) · The robot has no skeleton (Ch1) · Six builders
and the first playable (Ch2) · Sepia vs the film (Ch3, the clip pair) · Mach 1 and the 200 m/s unfold (Ch4) · I play it (Ch5, JC's
own footage + the controls clip) · Every blend ran backwards (Ch5) · Crash physics and heavy guns (Ch6) · Running out of usage: the
handoff (Ch6) · What is still open (ragdoll, three items) and the numbers (28.2 h, 75 agent runs, 2,392 M tokens to the final app, Tripo 255 credits,
ElevenLabs 4,267 credits).

## Shorts ideas
1. **Sepia → film** (15–20 s): the before/after clip pair as a wipe; text "My AI made my game sepia".
2. **Mach 1 transformer** (20 s): the afterburner and sonic boom clip, then the 200 m/s unfold clip; text "It never slows down".
3. **Backwards since day one** (20–30 s): the gliding run start, then the fix; "every animation blend ran backwards and nobody noticed".
4. **Physics crash** (15 s): the head-on 75 vs 234 m/s clip from the side; text "faster hit, farther bounce".
5. **Six questions while I slept** (20 s): Q01's six defaults on screen, JC answered one ("The plane should not slow down").
6. **It falls 10 feet and keeps driving** (15 s): the jump fold landing with sparks (record from the game); text "16.03 m/s in, 16.03 m/s out".
7. **No V12? Make one** (20 s): the RX-8 take vs the V12 loop from the phone demo; text "a rotary engine, turned into a V12 with math".
8. **5 frames nobody would notice?** (15 s): the fold's middle before | after at 0.25x (`04_clip_fold_middle_side_by_side_slow.mp4`); text "the AI checker flagged 5 frames; a colour pass fixed them"
