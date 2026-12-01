# Robot Jet World · Devlog

> The story of the build, chapter by chapter. Prompts are quoted word for word (see [PROMPTS.md](PROMPTS.md)); decisions are in
> [DECISIONS.md](DECISIONS.md); screenshots are in [MEDIA_INDEX.md](MEDIA_INDEX.md).

## Project at a glance

| | |
|---|---|
| Started | Thu Nov 26 2026, 9:37 PM EST |
| Last updated | Mon Nov 30 2026, 6:20 PM EST |
| Engine / platforms | Unreal Engine 5.9 (C++), macOS (Apple silicon), Xbox controller + keyboard / mouse |
| Where it stands | Lamborghini finished to this stage (JC's P71, Mon 5:53 PM: "Focus only on this issue and then wrap it up"): `lambo` merged into `master` (both on GitHub). The car: every robot move real, the round-9 jump fold with the in-between model recoloured, the air unfold, sparks, the V12, switching with the jet, car guns, enemies. Open: the independent check's eleven smaller findings (a patch is parked), a new Mac app (the current app is the jet's P55 build), the jet's own items (Chapter 6 "Still open") |
| Time so far | Jet game (Ch 1-6): wall clock 34.3 h, active 26.8 h (Thu 9:37 PM to Sat 7:57 AM; the final app was ready at Sat 1:45 AM). Lamborghini v0 (Ch 7): wall clock 28.9 h, active 27.5 h (Sat 9:56 AM to Sun 2:50 PM). Lamborghini finish (Ch 8): 8.2 h (Mon 9:59 AM to 6:15 PM). Together ~62.5 h active; the short Saturday play test between the jet and the car (P53-P55) and the devlog fix (P66-P67) are in none of the windows |
| Agents / tokens | Jet game: 78 agent runs, 44.0 agent-hours, 2,428.8 M tokens (9.22 M output). Lamborghini v0: 131 agents, 68.0 agent-hours, 3,346 M tokens (14.1 M output). Lamborghini finish: 12 agents, 17.75 agent-hours, 1,961 M tokens (4.43 M output). Together 221 agent runs, 129.8 agent-hours, ~7,736 M tokens (27.8 M output). One `session_stats.py` run per window, all Opus 5.5 |
| Money / credits spent | Jet game: Tripo 255 credits (40 + 215 in P44); ElevenLabs 3,932 + 335 (gun sounds). Lamborghini: Tripo 400, Higgsfield ~304 (Sat); the finish round none (sounds from JC's Epidemic Sound subscription) |

## Chapters
- [Chapter 1 · Reading the film and planning the game](#chapter-1) — six readers and three critics turn one sentence into a spec (9:37–11:43 PM)
- [Chapter 2 · Six builders and the first playable](#chapter-2) — the robot runs, folds, flies, unfolds and rolls in Unreal (11:43 PM–1:40 AM)
- [Chapter 3 · Making it look like the film](#chapter-3) — the sepia game turns into the film's cool city; walls, trees and the Mac app (1:40–7:00 AM)
- [Chapter 4 · Unfold at speed, afterburner and sonic boom](#chapter-4) — JC's P40-P42: no braking, friction only in the roll, the original videos' sounds, a natural jet loop, afterburner and Mach 1 (Fri 8:39-10:10 AM)
- [Chapter 5 · JC plays it](#chapter-5) — normal controls, no sway, easy jet, combat, enemies, three roll types, crashes; two fix rounds (Fri 10:12 AM-8:21 PM)
- [Chapter 6 · Crash physics, gun sounds and a handoff](#chapter-6) — physics bounce and back-first falls, high-caliber guns and metal hits, the takeover document, the skill update, the final app (Fri 7:15 PM-Sat 1:50 AM)
- [Chapter 7 · A second transformer: the Miami Blue Lamborghini](#chapter-7) — JC's P56: a Lamborghini that turns into a robot, from his sheets through Seedance, Tripo and Blender into the game (Sat 9:55 AM-Sun 2:55 PM; in the game as v0)
- [Chapter 8 · Finishing the Lamborghini](#chapter-8) — JC's P68 "Go ahead and complete the project.": the V12, the round-9 fold, the air unfold, sparks, switching, guns and enemies, an independent check; P71 narrowed the end to the fold's middle, fixed by a colour pass (Mon Nov 30, 9:59 AM-6:15 PM)
<!-- one line per chapter: - [Chapter N · Title](#chapter-n) — one-sentence summary -->

<a id="chapter-1"></a>
## Chapter 1 · Reading the film and planning the game

### In one minute
JC asked for an open world in Unreal where he can play the robot from his approved film and switch between robot and jet with
the film's own transformation. Before building anything, Claude checked the machine and found the catch: the film's robot has no
skeleton at all. It is 670 rigid pieces hanging on 19 animated empties, the way the fold was built in Blender. Six reader agents
studied the character, the clips, Unreal 5.9, the film's city and sounds, and game design; a test export proved the pieces can become
one Unreal skeleton (0.57 mm from the film). Claude wrote a build spec, three critic agents found 80 problems in it (all confirmed),
and the fixed spec went to the builders.

### What JC asked
> "Great. Now make an open world in the Unreal and game engine to let me use this animation with this character when I switch between the flying fighter jet and the humanoid robot. I should be able to travel around the world and switch between the two." — P39, Thu Nov 26, 9:37 PM

### What Claude asked back
Nothing yet: JC was likely asleep, so the choices that are his (how the jet slows before it lands, a standing transform, Tripo
credits, world size, turning, sharing) were built as defaults with switches and saved as questions Q1–Q6 for the first video.

### Decisions
D01–D19 ([DECISIONS.md](DECISIONS.md)): Unreal only; C++ gameplay with Python content scripts; one 691-bone skeleton with five stage
meshes; stage swaps from timing tables; clips anchored to the visible body centre at constant speed; 120 fps clips; no ground skid
(brake first, then unfold); four fold clips so either foot can fold; the film's run as the default; Tripo presets for the missing
clips; a 16 km world with streaming off; a grey-box milestone first.

### What was built (plain English first)
Nothing playable yet, but every risky step was tested first: a C++ project compiled in 23 s, a bot ran the whole robot→jet→robot loop
headless at the film's 20.5 m/s, an 8 km landscape imported in 10 s, and the character's unfold exported to Unreal and matched the
film within 0.57 mm. Then the spec: JC's words quoted at the top, every rule he gave this motion turned into a number the tests check.

### The numbers
- Readers: 6 agents + 1 gaps critic, 9:46–10:36 PM.
- Spec critics: 3 critics + 3 verifiers, 10:44–11:34 PM: 80 findings (fidelity 19, engineering 34, play feel 27), all confirmed.
- The film's run repeats exactly every 24 frames (18.5 m stride per second); a robot 8.0 m tall; a jet 8.26 m long.

### Time and tokens
9:37-11:43 PM (`session_stats.py`): 2.09 h, 13 agents, 5.42 agent-hours, 247.9 M tokens in total (2.06 M output).

### Problems hit and how they were solved
- No armature in the film → one bone per rigid part (691 bones) and five stage meshes that share them.
- "Hide parts by scaling bones to zero" looked easy but shrinks parts over 41 ms and spins them → stage visibility from exact timing tables.
- The first spec slowed the robot after an unfold and let it skid on landing — the exact slide JC rejected in the film → removed.

### Talking points for the video
1. "The robot has no skeleton": 670 pieces on 19 empties, and how they became one Unreal character.
2. The AI checked its own plan: 80 problems found before a single line of game code.

<a id="chapter-2"></a>
## Chapter 2 · Six builders and the first playable

### In one minute
Six builder agents worked in parallel, each owning its own files: the character and its nine film clips, five new clips made from
Tripo presets (idle, walk, fall, heavy and light landings), the terrain and the film's whole city, the C++ gameplay, the sounds from
the original videos, and the effects. Three content stages put it all into Unreal. Within two hours the robot ran along the film's
tower roof, dove off the edge, folded into the jet, flew down the avenue between the towers, unfolded, landed in the shoulder roll and
ran on — in a 16 km open world. A fix pass then made the camera follow from behind like the film's drone camera.

### What was built (plain English first)
- **Character:** the film's robot in Unreal with all five stages, 14 clips (9 from the film, 5 new) at 120 fps; every clip checked
  against the film (largest error 0.011 cm).
- **World:** a 16.3 km landscape with mountains (peak 1,439 m), a canyon, hills, rivers and a sea; the film's city with 32,915 placed
  objects; 107,804 trees.
- **Gameplay:** run (the film's run, with the core rotation), walk, turn, fold on either foot, dive off roofs, fly with the mouse or a
  pad, brake and unfold with the nose on the path, land and roll, all at the film's speeds.
- **Sound:** 145 sound files; every transformation sound is a cut from JC's original videos.

### Before → after
![The first rendered frame of the robot running in Unreal](media/02_first_playable/01_after_first_ingame_run.jpg)
![Mid-fold off the tower at the film's speed](media/02_first_playable/02_after_first_ingame_fold.jpg)
![The robot running down the film's avenue in L_World](media/02_first_playable/03_after_world_street_run.jpg)
![Camera follow fix: before and after](media/02_first_playable/06_pair_camera_follow_fix.jpg)

### The numbers
- Builders 11:43 PM–1:31 AM (wave of 9 agents, 107 min); the first in-game frames at 12:21 AM.
- JC's rules, checked on every bot run: no slowdown in the folds, no nose-up before an unfold, the roll keeps its speed, the run's chest
  turn 17.3° yaw and 9.8° roll (film ~18.8° / 9.4°), no frame without a stage.
- Tripo: 40 credits (idle, walk, fall, jump presets); balance 1,155 → 1,115.
- Speed on the M5 Max at 2560×1440 (Claude's measurement, no other jobs running): 114 fps median in the city, worst frame 14.6 ms.

### Time and tokens
11:43 PM-1:40 AM (`session_stats.py`): 1.95 h, 15 agents, 6.14 agent-hours, 442.7 M tokens in total (1.63 M output).

### Problems hit and how they were solved
- Holding left or back left the robot running sideways across the screen, leaning 30° → the input is held in world space and the camera
  swings behind within about 1.5 s; the visible lean is capped at 20°.
- A 12 cm pop between the roof run and the street clips → a small lift baked into the joining frames (now 0.000 cm).
- The roof dive happened only on one of three approaches → a 9 m take-off window that still never folds over the roof.
- Still open after this chapter (the next pass): landing dust that covers the screen at fast landings, a robot that slides down walls it
  hits in the air, black-looking dust when backlit, a bright street, the forest and mountains not yet tested for speed.

### Talking points for the video
1. "Six AIs, each with its own job" — and the first time the film plays live in a game.
2. The camera problem the bots could not see: Claude looked at held-input screenshots and caught it.

<a id="chapter-3"></a>
## Chapter 3 · Making it look like the film

### In one minute
The game played the film's moves, but it did not look like the film: an independent checker put the two side by side and the game
was warm sepia with a near-black robot, black shaded streets and black water, while the film is a cool blue-grey city with a bright
steel-blue robot. Three more rounds of agents fixed the look (white balance, the film's two robot fill lights, exposure, rock,
leaves, water), made the world fuller (distant mountains, a lake and mesas, 311,371 trees, rocks), taught the robot to bounce off walls
and trunks instead of freezing, and packaged a Mac app. Every round ended with an independent agent that judged only the game against
JC's words.

### What was built (plain English first)
- **The film's look:** the cause of the sepia was a white-balance setting that warms the picture (6800) plus a default cloud layer that
  greyed the sky; now 5600, no cloud layer, the film's fill and kick lights on the robot only, scaled by the camera's exposure so the
  robot stays navy in the street and readable when backlit.
- **The world:** a mountain ring out to 40 km on the horizon, an east with mesas, a lake, a ridge with a pass and a river valley,
  311,371 trees that read as forest from the air, 13,363 rocks, canyon rock without tiling.
- **Natural physics:** a robot that hits a wall in the air bounces off (19 m/s in, 9.4 m/s out) and keeps facing it; on the ground it
  staggers and slides along; it swerves around tree trunks; a fast landing with no room to roll becomes a forward stumble, never a skid.
- **The camera:** behind and slightly above like the film's drone camera; it no longer jams into the robot next to buildings; leaves
  between it and the robot fade out.
- **The Mac app:** `Build/RobotJetWorld.app` (1.15 GB, Shipping, 92 s to build); the whole film loop ran in it.

### Before → after
![Film vs game: before (sepia)](media/03_film_look/01_before_film_look.jpg)
![Film vs game: after, 12 matching moments](media/03_film_look/02_after_film_look.jpg)
![The final Mac app playing the film loop](media/03_film_look/03_after_final_app_run.jpg)

The same in motion (test-bot clips, 15 s each, the same scripted moment: avenue flight, unfold, roll, run):

[![BEFORE clip: the sepia game](media/03_film_look/04_before_film_look_motion.jpg)](media/03_film_look/04_before_film_look_motion.mp4)
[![AFTER clip: the film's look](media/03_film_look/05_after_film_look_motion.jpg)](media/03_film_look/05_after_film_look_motion.mp4)

*Public copy: these two clips play silently. Their soundtrack held library sound effects (Epidemic Sound) whose licence does not allow passing the files on; see THIRD_PARTY_NOTICES.md.*

### The numbers
- Robot brightness against the film (sRGB luma): backlit on the roof 86 film / 34 before / 63 after; in the street the robot came out
  3x too bright after the first fix and was brought back to 46-57 (film 29-47).
- Sky hue 200 film / 66 before (olive) / 209 after (blue); shaded streets 4-30 before / 39-158 after.
- Every bot run passes JC's rules (13 checks by the end), including "no turn faster than 30 degrees in one frame".
- Speed on the M5 Max: the final Mac app at 1280x720 runs the film loop at a median 9.3 ms (p95 11.5 ms, ~107 fps); the city at
  2560x1440 measured 8.8 ms median (p99 12.8); the forest flight at 1440p misses the 60 fps target at p95 18.2 ms (~55 fps), the
  one open performance item.
- Five check-and-fix rounds; the last independent check passed (Fri 6:48 AM): 13 rule checks, 0 failures on 5 logs.

### Time and tokens
1:40-7:00 AM (`session_stats.py`): 5.23 h active (to the 6:53 AM report), 14 agents, 9.58 agent-hours, 529.4 M tokens in total
(1.47 M output).

### Problems hit and how they were solved
- A Shipping build failed on one editor-only call (`GetComponent` on a light) → `GetLightComponent` (the packaging agent found it).
- The water got no sun or sky light at all in the game (cause still unknown) → its colour now comes from an emissive blue-grey with a sky
  sheen.
- 311k trees cost frame time (p95 17-19 ms) → a coarser Nanite raster (`r.Nanite.MaxPixelsPerEdge=2`).

### Talking points for the video
1. "The AI judged its own game against the film": the side-by-side sheets, sepia before and blue after.
2. Physics that feels right is a list of small rules: bounce, slide, stumble, never skid.

<a id="chapter-4"></a>
## Chapter 4 · Unfold at speed, afterburner and sonic boom

### In one minute
JC watched the first videos and overruled one of Claude's defaults: the jet must not brake before it unfolds. It keeps its speed
through the unfold, the fall and the touchdown, and only the landing roll takes the speed away, rolling again and again while the
speed is high. He also wanted every sound from his original videos, a jet engine that loops naturally, an afterburner and a sonic
boom. One round built it; its check failed (the test bot still braked, the boom vanished on a phone speaker), and a fix round passed.

### What JC asked
> "The plane should not slow down to transform. It should transform while going at speed and continue that same speed while transforming, then rolling, and then running." — P40, Fri Nov 27, 8:39 AM (also P41, P42: ElevenLabs and Higgsfield allowed; the original videos' transformation sounds "sound a lot better ... like a Transformers movie")

### What Claude asked back
- Q01 (Fri 6:53 AM, with the first delivery): six built-in defaults for JC to confirm or change (SPEC section 0.1) — **Q1 "brake
  before the unfold" was overruled by P40** ("The plane should not slow down to transform"); Q2-Q6 were passed over, so they stay
  as built (PROMPTS.md Q01).

### Decisions
- D31 · No braking before the unfold, speed held to the touchdown, friction only in the roll (JC, P40; overturns D10 / Q1).
- D32 · The jet engine loops are generated with ElevenLabs, everything else is cut from the original videos (Lead; the videos hold
  only 3.2 s of steady jet sound). See DECISIONS.md.

### What was built
- **No braking:** the jet unfolds the moment it is pressed, at its current speed; speed is held through the unfold, the fall and the
  touchdown (measured exactly, e.g. 200.0 m/s from press to touchdown). Friction happens only in the roll: the shoulder roll repeats
  while the speed is high (5 rolls from 80 m/s, 12 from 200 m/s, 16 from 300 m/s), then the robot gets up into the run at 20.5 m/s.
- **Sound:** every effect is cut from JC's original Seedance videos (fold and unfold layered from three original cuts each); the jet
  engine loops (idle, cruise, afterburner) were generated with ElevenLabs because the videos hold only 3.2 s of steady jet sound;
  the sonic boom is a double crack built from original impacts and ElevenLabs strikes. ElevenLabs: 3,332 credits; Higgsfield: 0.
- **Afterburner and Mach 1:** holding boost lights the afterburner (long plume, 30 m/s^2 to 400 m/s); crossing 343 m/s plays the
  sonic boom with a white vapor collar and a camera shake.
- Independent check of the v6 capture: passed against JC's words; 15 rule checks, 0 failures.

### Clips (v6 take C, one continuous bot run)
[![Afterburner and sonic boom](media/04_afterburner/01_clip_afterburner_sonic_boom.jpg)](media/04_afterburner/01_clip_afterburner_sonic_boom.mp4)
[![Unfold at 200 m/s and the roll chain](media/04_afterburner/02_clip_unfold_at_200.jpg)](media/04_afterburner/02_clip_unfold_at_200.mp4)

The first clip: the afterburner lights, 80 -> 343 m/s, the sonic boom with the vapor collar. The second: the unfold at 200.0 m/s
12.6 m up, touchdown at 200.0 m/s, 12 rolls down to the run in 3.3 s.

### Time and tokens
8:39-10:10 AM (`session_stats.py`): 1.49 h, 7 agents, 2.40 agent-hours, 146.4 M tokens in total (0.60 M output).

### Problems hit and how they were solved
- **The first check failed** (v5 capture): the scripted test flight still held the brake for 4.3 s before the unfold; the sonic
  boom was sub-bass only and inaudible on a phone; the roll chain was louder than the landing; the test bots read the real mouse;
  two start-position flags were cut at the first comma; the vapor cone looked like a striped ring. The P41 fix round fixed all six
  and the v6 check passed (15 rule checks, 0 failures).

### Talking points for the video
1. "Don't slow down": the speed counter reads 200.0 m/s from the press to the ground; only the rolls take it away.
2. The first sonic boom could not be heard on a phone speaker; the check caught it and the fix round rebuilt it.

<a id="chapter-5"></a>
## Chapter 5 · JC plays it: normal controls, easy flying, combat, enemies and crashes

### In one minute
JC played the Mac build with his Xbox controller and sent one long list: running felt "weird", the robot swayed left and right,
the fall looked frozen on one foot, and the jet was "very hard to control". He also asked for punches, a blaster, jet guns, enemy
transformers to fight, three kinds of landing roll, and a proper crash: hit a building, turn into the robot, fall on your back
and stand up. One design round and one build round of five builders added all of it. The independent check then failed the
build, and found that every animation blend in the game had been backwards since the first playable: the robot glided in its
standing pose for about a second each time it started to run. Two fix rounds followed. The first fixed the backwards blends, the waving arm and the crash camera; the second made starting and stopping smooth, gave aiming an over-the-shoulder camera and made the enemy jets attack, and two critic agents then found more (the jet looked like it came apart when hit, falls still froze, reversals spun) that a repair round fixed. JC then asked for real physics in crashes (a ragdoll if possible) and heavy gunshot sounds: Chapter 6.

### What JC asked
> "Open it on this device so I can play. Make sure it's available for me to play using my Xbox controller." — P43, Fri Nov 27, 10:12 AM

> "We want the controllers to feel like a normal game for when a person is running around. ... At the moment, the body of the
> humanoid is swaying left and right when controllers are moving, which is unnatural. ... It's very hard to control the fighter jet
> at the moment. Take inspiration from other flying games that are easy to maneuver ... Had some enemy humanoid fighter jets to play
> test the mechanics of everything. ... We should have 3 different types of rolls ... if the user hits a building while flying as a
> fighter jet, it should transform into a humanoid and fall downward to the ground with a falling animation, facing upward, falling
> down. And then once they fall on the floor, there should be a standing up animation as well." — P44, Fri Nov 27, 10:26 AM
> (full text in PROMPTS.md)

### Decisions
- D20 · Controls as schemes: the new "Normal" running and the "Standard" easy jet are the defaults; the old feel stays as "Heavy" / "Expert" (settings file) — chosen because JC asked for a normal game and easy flying, and the old tuning costs nothing to keep.
- D21 · Tripo for the punches: a second Tripo rig (v1.0, the only one with boxing presets) next to the robot's v2.5 rig; get-up, back fall and the new rolls made in Blender because no Tripo preset does them (cap 230 credits, spent 215).
- D22 · Jet guns now, missiles later: missiles are built but switched off; JC asked for jet shooting, and guns are the easy-to-read version.
- D23 · Checks judge rendered runs, not only headless rules: the leg snap passed every headless rule and showed on the renders.

### What was built (plain English first)
- **Running like a normal game.** The robot now turns toward the stick quickly (720 deg/s from a stop, 300 deg/s at full run),
  pivots on a reversal instead of running a wide loop, and the pad's stick has three speeds: a small push walks (3.5 m/s), half
  jogs (11.4 m/s), full runs (20.5 m/s). Measured: corners 0.27 s, reversals 0.25 s, start 0.65 s, stop 0.58 s.
- **No sway.** The left-right body lean is gone (0 on every frame); in a stick-wiggle test the head moves at most 36 cm sideways.
- **Easy jet ("Standard" pad scheme).** Stick sideways turns the jet and it banks by itself (65°); let go and the wings level the
  short way in 0.55 s; RT is an analog throttle, the afterburner needs RT all the way (or A). Full stick turns 60 deg/s at 80 m/s.
  The old roll-and-pull control stays as "Expert".
- **Combat.** An arm blaster (hold to fire, overheats on the 12th continuous shot), a 3-hit punch combo that lunges at the nearest
  enemy, and the jet's nose guns (20 rounds/s). Health regenerates; at zero the robot bursts apart and respawns 3 s later.
- **Enemies.** Enemy transformers with a gunmetal-and-crimson tint, on foot and in the air; a director lets at most two shoot at once.
- **Three roll types.** A long landing roll now mixes the film's shoulder roll with a mirrored roll and a tucked roll, never the
  same one twice in a row (a 9-roll chain at 200 m/s used all three).
- **Crashes.** Hitting a building steeply stops time for a split second, unfolds the robot, which falls face-up, slams onto its
  back and stands up. Glancing hits still scrape along the wall.
- **Natural fall.** A new fall loop (arms and legs moving) replaces the frozen one-foot pose.
- **Tripo animations.** 19 Tripo presets were bought for 215 credits: 4 on the robot's current rig (shoot, hurt, dive, turn) and
  15 on a second Tripo rig (v1.0), which is the only one with boxing moves. The jab, cross and hook punches and the hit flinches
  come from those. Tripo has no fall onto the back, no get-up from the back and no roll, so the fall, back landing, get-up,
  knock-back and the two new rolls were made in Blender (the Tripo dive roll was the model for the tucked roll).

### The numbers
- P44 check: 48 scenarios headless + 14 rendered runs; corners 0.27 s, reversals 0.25 s, start 0.65 s, stop 0.58 s; lean 0 on every frame (head moves <= 36 cm sideways in a stick-wiggle test); jet full-stick turn 60 deg/s at 80 m/s, 48 deg/s at 180 m/s, bank 65 deg, wings level 0.55 s after release; a 9-roll chain at 200 m/s used all three roll types.
- Fix round 1: full suite 49 scenarios, 0 failures (6 before). Fix round 2: the idle / walk / run weights change at most 9 % per 60 fps frame (measured 0.090); suite 52 scenarios, 0 failures after the repair.
- Credits: Tripo 215 (1,115 -> 900); ElevenLabs 600 (P44 sounds).

### Time and tokens
10:12 AM-7:15 PM (`session_stats.py`): 9.04 h wall clock, 20 agents, 12.63 agent-hours, 698.0 M tokens in total (2.29 M output; the
rest are cached re-reads). Fix round 2's last re-check ran on to 8:21 PM and is counted in Chapter 6's window.

### Problems hit and how they were solved
- **The robot glided at every run start.** The check saw the robot slide up to 20 m/s in its standing pose for about 1 s before
  the run cycle appeared. Cause: the call that mixes two animations was given the weight of the wrong pose, so every crossfade in
  the game ran backwards; it had been there since the first playable and hid behind short blends. Fix round 1 gave the blend its right weight (one line); fix round 2 replaced the idle / walk / run switching with one continuous blend and matched the step rate to the real speed, so the planted foot stays put.
- **Firing the blaster looked like waving.** The right arm went up beside the head with an open palm instead of pointing at the
  target. The waving hand was the LEFT arm: Tripo's shoot clip raises the left fist as a guard. The left arm now keeps its run swing, the right hand lines up with the aimed forearm, and fix round 2 added an over-the-right-shoulder aim camera so the crosshair is never on the robot.
- **You could not see the crash.** The camera stayed at the impact point, so for about 4 s of the face-up fall only the legs showed
  at the bottom of the frame. The crash camera now pulls back to 20 m, looks down 28 deg and turns 30 deg off the facing, so the whole fall, the back landing and the get-up stay in frame.

![BEFORE / AFTER: crash camera](media/05_playtest_combat/03_pair_crash_camera.jpg)

**Fix round 2's last re-check (v10, 8:21 PM):** 52 headless scenarios and 17 rendered runs, 0 rule failures, nothing regressed:
the punch-combo pop (132 cm -> 9 cm), the jet coming apart when hit, the frozen falls, the pad reversal skid (now a planted
stepping turn), the aim-turn clicks and the run's chest rocking (+-10 -> +-5 deg) were all fixed on the renders. Still open (JC
chose to leave them): the knocked-down enemy overlapping the robot, a foot dragging on hard landings, enemy jets waiting long
between attack runs.

![BEFORE / AFTER: shooting](media/05_playtest_combat/06_pair_blaster_aim.jpg)

Clips from the v10 re-check (test bot):

[![The new controls](media/05_playtest_combat/07_clip_new_controls.jpg)](media/05_playtest_combat/07_clip_new_controls.mp4)
[![The first minutes of the real game](media/05_playtest_combat/08_clip_first_minutes.jpg)](media/05_playtest_combat/08_clip_first_minutes.mp4)

The first: run reversals that pivot, starts and stops without the glide, a stick wiggle with no sway (grey test level). The second:
the real game from the tower roof: aim and shoot while the roof enemy fires back, a running punch, the 3-hit combo, a knockdown
(the enemy still overlaps the robot, an item JC left open), the fold into the jet.

### Talking points for the video
1. JC played his own game with an Xbox controller and gave one list of notes; the AI turned it into a 702-line spec in 16 minutes (10:28-10:44 AM).
2. A bug from the very first build: every animation blend ran backwards, and nobody noticed until the controls got fast.
3. Tripo had punches but no "fall on your back and get up", so the AI made those in Blender.

<a id="chapter-6"></a>
## Chapter 6 · Crash physics, gun sounds and a handoff

### In one minute
JC asked for real physics in a crash: the bounce off the building must follow the impact angle and speed, the robot must change
very fast, fall back first with its face, chest, arms and legs pointing away from where it travels, and a head-on hit must fall
straight down; "ragdoll physics might be even better". He also wanted the guns to sound like high-caliber rounds and the hits on
enemy robots like bullets on metal. Because the weekly usage limit was close, he asked for a handoff document so another agent could
take over at any moment, and for the transformer skill to learn everything built so far. One crash round built the physics (without
a ragdoll), the sounds went into the game, a check found that every fall still looked the same, a repair fixed it, and the app
was packaged at 1:45 AM.

### What JC asked
> "If there's momentum and the player hits the building at an angle, the robot should bounce off the wall and fall towards the
> direction that makes sense mathematically. ... If the player hits the building straight on, then should bounce and fall straight
> down . The transformation animation should be very quick when it comes to transforming during a crash" — P46, Fri Nov 27, 7:15 PM

> "If possible, ragdoll physics might be even better." — P47, 7:16 PM

> "And gunshots should sound like high caliber rounds being shot, and then when it makes contact with the enemies, with the target
> of humanoid robots, it should sound like a bullet going and hitting metal." — P48, 7:18 PM

> "No, wait for all" (P49, 7:29 PM); the handoff (P50, 7:30 PM) and the skill update (P51, 7:42 PM): full text in PROMPTS.md.

### What Claude asked back
- Q02 (7:05 PM): hand over the build after the running check, or one more fix round first? -> **P46: finish the checks, fix only
  the crash, with physics.**
- Q03 (7:22 PM): package an in-between build so JC can play while the crash work runs? -> **P49: "No, wait for all".**
- Q04 (Sat 1:50 AM): try a real ragdoll for the crash next? -> **passed over** (P52 asked for the documentation instead).

### Decisions
- D24 · Only the crash from the open list (JC). D25 · One build at the end (JC). D26 · The bounce by impact physics, a ragdoll only if
  stable by 10:30 PM. D27 · Gun sounds generated with ElevenLabs (the film has no guns). D28 · No ragdoll: the crash agent skipped
  it without trying one (see below). D29 · The extra sideways brake removed after the v11 check. D30 · Packaging with 28 GB free:
  the free-disk limit lowered from 30 to 20 GB for that run. See DECISIONS.md.

### What was built (plain English first)
- **Crash physics.** At the hit, the speed into the wall turns into a small bounce back (a low "restitution": the robot crumples)
  and friction against the wall takes speed off the part along it. Then only gravity and air drag act. A head-on hit at 75 / 145 /
  234 m/s bounces back and lands 22 / 33 / 44 m out from the foot of the building with no sideways drift; a 60 deg hit deflects
  along the wall and lands 156-328 m away. The change to the robot takes 0.27 s. The torso flies back first; arms and legs swing
  like damped pendulums pushed back by the air, harder after a harder hit. It lands on its back, slides 0.7-25 m depending on the
  speed and angle (about 50 m after skimming along the ground), and gets up.
- **No ragdoll — an AI shortcut.** The brief made a real physics ragdoll the preferred option and allowed the in-code version only if
  a ragdoll was not working by 10:30 PM. The crash agent never tried one: it judged it too risky for this robot (691 bones, a custom
  animation system driving one mesh that four others copy, a get-up that would have to start from any pose) and committed the
  in-code physics at 9:25 PM, an hour before that deadline. That version then failed its first check (every fall looked the same)
  and passed only after a repair. JC's "if possible" is still open.
- **Gun sounds in the game.** The arm gun is a heavy single shot with an outdoor echo, the jet guns a 30 mm-style cannon at 20 rounds
  per second, hits on any robot or jet play a bullet-on-metal clang (real generated ricochets on some), and every shot has its own
  small pitch change. ElevenLabs: 335 credits (293 + 42 for two real ricochets).
- **A handoff for a takeover** (`docs/HANDOFF.md`): state, running work, the next steps with commands, the rules, the open items, a
  progress log; every agent writes its own status file.
- **The transformer skill learned the game**: a new optional step "playable in Unreal" plus the film's v5 fixes; reviewed for
  accuracy and privacy, mirrored to the robot devlog and pushed.

![The crash physics take, one frame per second](media/06_crash_physics/01_after_crash_physics_sheet.jpg)

The same crash (head-on, 234 m/s, side camera) before and after the repair:
[![BEFORE: v11, the extra sideways brake](media/06_crash_physics/05_before_crash_234_before_repair.jpg)](media/06_crash_physics/05_before_crash_234_before_repair.mp4)
[![AFTER: v12, air drag only](media/06_crash_physics/06_after_crash_234_after_repair.jpg)](media/06_crash_physics/06_after_crash_234_after_repair.mp4)

Clips from the v12 re-check (test bot, test level):

[![Head-on crash at 75 and 234 m/s](media/06_crash_physics/02_clip_crash_headon_75_vs_234.jpg)](media/06_crash_physics/02_clip_crash_headon_75_vs_234.mp4)
[![A 60 degree crash at 234 m/s](media/06_crash_physics/03_clip_crash_angled_60.jpg)](media/06_crash_physics/03_clip_crash_angled_60.mp4)
[![Combat with the new gun sounds](media/06_crash_physics/04_clip_combat_gun_sounds.jpg)](media/06_crash_physics/04_clip_combat_gun_sounds.mp4)

Head-on at 75 then 234 m/s from a fixed side camera; a 60 degree hit at 234 m/s that deflects along the wall; aiming, hip fire,
the jet cannon and an enemy jet duel with the new high-caliber shots and metal hits.

### The numbers
- Crash bounce matched the impact formula within 0.1 deg and 0.2 % (first version; the repair changed the constants: a 250 m/s
  head-on hit now comes back at 10.1 m/s); unfold 0.268-0.272 s; back-first with limbs trailing on 92-100 % of the falling frames
  in the 100 m cases (v11 check; a skim along the ground: 37 % after the repair); the get-up starts 3.5-8.3 s after the hit.
- Final re-check (v12, 1:42 AM): 58 headless scenarios 0 FAIL, 22 rendered runs 0 FAIL; rule 27 (crash physics) 11 of 11.
- App: 1.2 GB, packaged in about 2 minutes, signature valid, a windowed test launch exited without errors (the screen was locked, so
  nobody watched it run).

### Time and tokens
7:15 PM-1:50 AM (`session_stats.py`, incl. fix round 2's last re-check): 6.58 h wall clock, 10 agents, 7.43 agent-hours, 323.9 M
tokens in total (1.02 M output).

### Problems hit and how they were solved
- **Every crash fall looked the same.** The first version added an extra sideways brake that stopped the body within about a second,
  so every fall from 100 m became the same vertical drop with the same pose (the v11 check measured a 2 cm pose difference between
  75 and 234 m/s). The repair removed it (air drag only): the poses now differ by 43-47 cm and the paths by 11-26 deg.
- **No slide after landing.** The same brake left no speed for the ground; now the slide grows with speed (head-on 0.7-2.7 m).
- **A foot slid 52 cm in a pad test after the crash change** (a regression found by the check): a stance lock was pulling a foot
  across the ground after a fast turn; fixed (12 cm).
- **Metal clangs on dead targets:** rounds still "hit" an enemy that had just exploded; fixed (0 of 24 after the kill).

### Side note: the documentation round (P52, Sat 7:38 AM)
JC: "Ok good make sure skill is updated and devlog is documented". A documentation workflow re-checked every prompt in this devlog
against the session transcript, added Claude's questions Q01-Q04 and decisions D28-D30, filled the per-chapter time table, wrote the
video outline and cut nine test clips from the bot captures; a second agent checked the transformer skill against the final game and
pushed it; a critic checked both. The app itself was not changed.

### Still open after this chapter
- From about 2 s after the hit, the pose at 145 and 234 m/s still looks much alike; the difference is in the distance, the path and
  the early limb flail (JC to judge on the v12 crash take).
- No ragdoll (JC's "if possible").
- A skim along the ground keeps the limbs trailing on only 37 % of frames; the older crash_terrain test has 0 %.
- The three items JC chose to leave: the knocked-down enemy overlapping the robot, a foot dragging on hard landings, enemy jets
  waiting long between attack runs.
- Capture only: the v12 combat take's audio peaks at -0.2 dBFS.

### Talking points for the video
1. "Make it mathematically right": the bounce is the textbook impact formula, and the first version measured within 0.2 % of it.
2. The checker caught the AI's own shortcut: an invisible brake that made every crash look the same.
3. Planning for running out of AI usage: the handoff document and status files.

<a id="chapter-7"></a>
## Chapter 7 · A second transformer: the Miami Blue Lamborghini (in the game as v0; concluded Sun Nov 29)

**Asked (P56, Sat 9:55 AM):** review the Miami Blue Lamborghini sheet and the jet game, then do the same for a Lamborghini that
transforms into a humanoid robot, with the transformer skill: Tripo CLI for the five 3D stages, Higgsfield for the transformation
video between his two sheets, animated in the game.

**So far:**
- His two Nov 22 sheets (robot and Lamborghini, front + side) pass the skill's layout check; in them the robot is about as tall as the
  car is long (~5 m robot, ~4.8 m car; the jet robot is 8 m).
- Two read-only agents mapped the game for a second character: the fold code already handles a fold that stays on the ground (a car
  fold), everything after the switch is flight code, the 8 m body size is hard-coded in about 12 places, and Tab / D-pad Up are free
  for switching characters. The character pipeline needs a config file, a small new Blender builder for the car's run and folds,
  wheel bones that spin in the game, and a fitter that copes with a torso tipping 90 degrees (the jet never tipped).
- Two Seedance 2.5 drafts (48 Higgsfield credits); JC: "Pick the best one and continue" -> draft B (D34), finished at 1080p
  (128 credits).
- With "ultracode" on, a spec workflow (drafts, three critics, adversarial verifiers) and four free proof tests run before any
  Tripo credits are spent.

- JC's P58 (10:43 AM): the transformation must happen in stride. A running clip cannot be played backwards, so each direction got
  its own video: four 480p drafts (96 credits). Picked (D36): the ground fold (the robot sprints, its front wheels touch down first,
  the legs fold up, the car rolls on) and the ground unfold (the car's legs drop out already running).
- The five stages: JC's two sheets plus three in-between frames from the fold (leaning in stride; nose formed with the legs
  trailing; doors up with the rear folding), sharpened with Nano Banana Pro. One clean-up drew robot legs under the car and was
  redone without the robot sheet as a reference.
- Tripo: five multiview models, 40 credits each (the first price seen for multiview), 38-39k triangles, 4K PBR textures. All came
  back facing +X instead of -Y. Each was rendered next to its sheet before going on.
- Palette match (D37): every stage now carries the car's Miami Blue; worst lightness band 11.27 -> 0.93 dE.
- Four free proof tests (an Opus verifier each) cleared the riskiest steps before more credits: the configurable fold scripts
  reproduce the jet bit for bit, the configurable export byte for byte, a fitter with a multistart recovers a torso tipped 90 degrees
  within 1.7 deg (the old one fails from 45 deg), and wheel bones spin about axles computed from the mesh with no measurable wobble.

- Spec (Chapter 1's method again): three drafts, an editor, three Opus critics (fidelity, engineering, play feel) with
  adversarial verifiers: 60 findings, all confirmed. The fidelity critic caught that the first draft still used the standing video
  JC had just replaced (P58). A cut-off in the workflow's hand-over meant only 33 reached the editor; the other 27 went into v2.1,
  whose checker then failed it on contradictions the edit itself introduced (a v2.2 pass follows). Lesson for the skill: hand long
  finding lists to the next agent as a file, never as a sliced string.
- Phase 0 (no code change): the jet's 58 bot scenarios twice, 8 min 42 s each: 57 bit-identical, 0 rule failures. The exception
  (enemy_jet_duel, and enemy_ground_assault's respawn point) comes from an unseeded random respawn angle in the enemy director.
- A finding for JC from the export proof: the jet's clip centroid has its Y sign flipped twice (sidecar + ClipCentroid()), up to
  1.38 m on turn-in-place; reported, not changed.
- Phase 0b: the two respawn differences came from unseeded random numbers. In bot runs only (never in JC's own play or the app)
  the enemy respawn and the ground-crack decal now draw from a seeded stream. Three full runs, the last after a no-op rebuild:
  58/58 identical, 0 rule failures. The test diff now also compares every sound cue in firing order and checks its saved results
  by checksum.
- Phase 1 (first C++ for the car): one hook per character (a definition asset; no definition = the jet exactly), per-character
  tuning at 68 call sites, the body sizes behind small functions, vehicle hooks the car overrides, a Drive mode slot and 21 new
  log columns. Gate: the jet's 58 bot runs identical and 3 rendered runs with 0 rule failures. One honest catch: adding a class
  shifted the seed of the death-burst pose in one scenario; it is now seeded from the actor's name in bot runs, and the saved
  results were re-made (D38; the old ones are kept).
- Fold build so far: the 68 robot parts sit in 22 hinge groups; the robot rig is fitted to the three in-between stages and the car
  (silhouette overlap 0.60-0.82 per view; the car's four wheel hubs land within 1.5 cm of the car's wheels). The in-stride stages
  have one leg planted and one trailing, so the rig got separate right-side limbs (93 parameters instead of 57).
- Phase 1b: a command-line switch picks the character; a definition with no overrides reproduces the jet exactly (5 of 5 test
  runs identical), and every jet number the car may change is in one table (379 fields; 97 body-size spots in the code).
- A stand-in car (boxes and four wheel discs placed on the real car's measured wheel hubs) is in Unreal next to the jet, so the
  driving code can be built before the real model. Its wheels spin and steer within 0.0002 cm of the planned motion.
- First try of the in-stride fold on a box robot: with the legs tucked in the air after the last push, it looked like a tuck
  jump and a forward tumble that lands nose-first, and the wheels would have to brake at 1.75 g. The approved video does it
  differently: the robot keeps one foot on the ground while it lowers, the front wheels touch, then that leg folds up. That is
  the plan now (D40); a planted leg can brake the drop early, so the 0.5 s fold stays.
- The jet's run, walk, idle, punch and landing roll were moved onto the Lamborghini robot without any paid animation
  (0 credits); the arms still clip into the big shoulder wheels and get an outward offset next.
- Driving before the real car (phase 2, Sat 3:23 PM - Sun 2 AM): the stand-in car launches 0-100 km/h in 2.88 s, tops out at
  349 km/h and stops from 100 km/h in 31.2 m; the handbrake drifts it, walls launch a crash, rams knock enemy robots flying
  (speed loss capped at 30 %, D54), and slopes are driven along the surface, never faster than on the flat. After every round the
  jet's 58 bot runs stayed identical; the car's own suite ended at 928 results with 0 failures.
- P60 (Sat 5:24 PM): the test runs' log window kept popping up on JC's screens while he worked. Logic runs now run without a
  renderer and without Unreal's log console; picture runs load a tiny library that keeps the game window fully transparent and
  click-through from its first frame (a screen monitor: 0 visible samples of 3,001; same frames, same numbers). Two easier tries
  failed first: hiding the app from outside (the window stayed on screen ~119 s of 125 s) and hiding it from the game's own code
  (Unreal opens the window ~1.6 s before the game code loads, so it blinked).
- P61 (Sat 11:18 PM): JC watched the work-in-progress fold and called it unnatural: "The reference video doesn't do a good job of
  making it a natural transformation." His version (D53): a quick running stride, a jump, legs and arms tugged in like the jet,
  the fold done in the air, then the Lamborghini lands level from about 10 ft with sparks and rolls on. The planted-leg build was
  stopped.
- The jump fold, rounds 6-8 (Sun 2:35 AM - 1:20 PM): the push off the last toe-off peaks at ~6.9 g, arms and legs tug in within
  ~0.13-0.18 s, the legs stay tucked, the fold is done 0.65 s after take-off (D57: "It should happen really fast"), and the
  finished car falls 0.65 s / 3.2 m, lands level at 7.9 m/s with 280 sparks and rolls on; airtime 1.30 s. The way back is a hop
  (D55): the car kicks up, unfolds in 0.55 s and the robot lands running. Dropping one in-between model (four stages instead of
  five) won round 6, 61.6 to 54.1. A work-in-progress clip went to JC at 11:25 AM.
- What still fails (round 8 re-check): every rule passes, but at real speed about a quarter of a second in the middle reads as a
  torn-apart grey chassis instead of one shape folding. The in-between models are 3D reconstructions of blurry AI-video frames;
  the robot and the car are clean. Round 9 (D58) tries two and three models instead of four.

### Wrap-up (P64, Sun 2:30 PM): the Lamborghini in the game as it is

> "Since we're about to run out of usage credits, go ahead and wrap it up and enter the Lamborghini with the existing
> transformations as best as it already is into the game. No additional checks needed." (P64)

![In the game (smoke run): the robot running, the jump fold finishing, the Lamborghini driving at 50 km/h, the robot running again after the hop unfold](media/07_lambo/01_ingame_v0_run_fold_drive_unfold.jpg)

- Round 8's fold went in as it is (D59). The export: 424 bones, the robot (39,148 triangles), the two in-between models
  (38,676 and 38,560) and the car (37,730), the wheels with a hub per stage. The shared exporter fix was checked against the jet:
  its export is still identical. The car sits next to the jet in Unreal and plays with `-rjchar=car`, or by double-clicking
  `Play Lamborghini (dev build).command` in the game folder.
- In the game: you start as the robot on the street. F / pad Y while running plays the jump fold (left or right foot); the car
  falls about 3 m, lands and drives. F / Y while driving plays the hop unfold, and the robot runs on at 16 m/s. One hidden 30 s smoke
  run went run -> fold -> drive -> unfold -> run with no crash; no other checks (JC checks it by eye).
- Stand-ins, because only five robot moves were retargeted (Saturday): falling uses the idle; every landing, knockback and get-up
  uses the landing roll; every punch and shot uses the right cross; turns and hit reactions use the idle. There is no unfold in the
  air (no clip), the fold's hard landing costs speed (16 -> 13 m/s), the unfold cannot steer for ~1.7 s, the car uses the jet's
  sounds, the graphite and lamp materials are plain, and the camera at the switches is not tuned.
- Stopped at P64, not done: round 9 (the mid-air jumble of ~0.25 s stays), the retarget of the other 21 moves with the shoulder-pod
  fix, landing sparks and the stage cross-fade in the game, the V12 engine sounds, the look pass against JC's sheets, switching
  between the jet and the car in one session, enemies vs the car, car guns, a packaged app. The jet's 58-scenario check was not
  re-run after the last two code changes (the ground-start fix and this round); both only add car branches.
- The game is on GitHub (private, D60): `master` = the jet game, `lambo` = the Lamborghini (not merged).

### Time and tokens (Lamborghini session, Sat 9:56 AM - Sun 2:50 PM)
28.9 h wall clock (27.5 h active); 131 agents, 68.0 agent-hours; 3,346 M tokens in total (cache reads 3,248 M, cache writes 83.4 M,
output 14.1 M; the lead 353 M, agents 2,993 M), all on Claude Opus 5.5. Paid credits: Tripo 400, Higgsfield ~304 (Saturday).

### Side note: the devlog fix (P66-P67, Sun 3:55-5:35 PM)
A new session, asked to find the project and say what its documentation tells (P66), found that this chapter had been written
inside the hidden chapter template at the end of the file: GitHub's page showed nothing after Chapter 6, and the Chapter 7 link
went nowhere (GitHub's own renderer confirmed it). The at-a-glance table, the README, the timeline's phase table and the hand-off
had also stopped at Saturday morning. With JC's yes (P67) the chapter came out of the template, those headers were brought up to
date and the fix went to `lambo` (D61); the game did not change. `master`, which GitHub opens first, keeps its older devlog until
`lambo` is merged. One session, no agents: about 10 minutes of work and 3 M tokens (mostly cached re-reads) up to the edit.

### Talking points for the video
1. JC's sheets -> five Tripo models -> a fold fitted to an AI video, then rebuilt as JC's jump when he called the video unnatural.
2. "An AI reference video is not physics": the planted-leg fold needed impossible forces; the jump fold is real ballistics.
3. The in-between models are the weak link: reconstructions of blurry video frames read as a jumble at full speed.
4. Driving was built on a box car first, so the real car dropped into finished physics.
5. Usage ran out: what shipped as v0, what is left, and why the jet stayed untouched the whole time.

<a id="chapter-8"></a>
## Chapter 8 · Finishing the Lamborghini (Mon Nov 30; concluded at P71)

### In one minute
JC answered one question with one sentence: "Go ahead and complete the project." Claude read it as: finish the Lamborghini to its
spec, then merge it into the main game (D62).

Agents worked in waves, each owning its own files, so no two ever edited the same thing:
- **Wave 1, five agents:** the robot's moves, the fold, the sound, the look and the world.
- **Two repair agents:** the tyres and glass, and the clip faults.
- **Wave 2:** the C++ that ties it together.
- **Wave 3:** an independent Opus check.

The car now:
- turns into the robot in mid-air, off a ramp or a roof;
- lands its fold with sparks and keeps its speed;
- sounds like a V12;
- drives and fights next to the jet in one session.

The check failed one thing JC would notice: for 5-9 frames in the middle of every fold, the in-between model showed a grey bare
chassis and a torn-looking car. JC narrowed the rest of the round to that one issue (P71). A colour pass fixed it without changing
any motion. The other findings were parked for a future session. The jet's 58 test runs stayed identical after every change; the
one deliberate jet change is a fix JC is told about (D70).

### What JC asked
> "Go ahead and complete the project." (P68, Mon Nov 30, 9:59 AM)

It was the answer to Q07 ("Should I copy the updated docs onto `master` too ...?"). The narrower reading, copying only the docs,
is named in D62; the docs reach `master` with the merge either way. Later the same day:

> "go ahead and test the game with low volume or no volume when the volume is not being tested or the audio is not being tested, so that I can still screen record on my end while you do your thing." (P69, 4:15 PM)

> "How much longer do we have?" (P70, 4:42 PM)

> "Focus only on this issue and then wrap it up, commit, push, so we can finish the project at this stage. And I can make the video edit for YouTube. Everything else is minor and can be fixed in the future. Right now, we're just focused mainly on the animation. Don't focus on anything else.: The fold's middle: for 5–9 frames" (P71, 5:53 PM)

### What Claude asked back
- Q08 (1:15 PM): may the old jet capture frames (73 GB) be deleted, or would JC rather free space himself? Not answered. The Mac
  app and the capture round that needed the space were later dropped (P71).
- P70 was answered in both of its readings. Usage was no concern: 28 % of the weekly limit. The work had about 3½-5½ hours left.

### Decisions
- **D62: what "complete the project" covers.** The whole open list of Chapter 7, not only the docs.
- **D63: the car's missile sound.** It keeps its rocket-motor launch sound. The spec bans the jet engine's ignition sounds, not a
  missile's.
- **D64: where the switch and "can't do that" sounds live.** Only in the car's sound set, played in both directions.
- **D65 and D69: the agents' free-disk floor.** Lowered to 15 GB so work went on while another project filled the disk.
- **D66: the look check's three defects** (wobbling tyres, open side windows, a grey windshield). Fixed at once.
- **D67: which fold the game uses.** Round 9's three-model fold. No round 10 until the in-game look had been seen.
- **D68: the car robot's clip faults.** Fixed by their own agent, next to the C++ round.
- **D70: the jump's take-off pop.** The body was lifted twice at take-off. It is fixed in the code the jet shares, so the jet now
  jumps 26 cm lower. JC is told.
- **D71: silent test runs (P69).** Every agent-started game run gets `-nosound`.
- **D72-D74: the repair plan after the check's FAIL.**
  - D72: what to repair.
  - D73: the switch camera cuts on the black frame.
  - D74: the fold's middle gets a colour pass first; no new model.
- **D75: P71 narrows the round to the fold's middle.** The code-and-test repairs stop, and their unfinished work is kept as a patch.
  No Mac app or capture round.
- **D76: the last step works down to 12 GB free.** The car spec's own floor, with minimal disk use while JC records.

### What was built (plain English first)
**Wave 1 (10:10 AM - 1:20 PM), five agents at once**
- **Sound.** Epidemic Sound has no V12, V10 or Lamborghini recording. Its one steady-rpm set of a high-revving engine is a Mazda
  RX-8 rotary, recorded at idle and every 1,000 rpm.
  - A comb filter keeps every sixth harmonic of the rotary's shaft frequency. That turns its firing pattern into a V12's at the same
    rpm, with the recording's own grit.
  - The result is 12 engine bands, each loop pitched only 0.85-1.18.
  - Around it: a rev limiter, tyre roll and squeal, gear-shift clacks, landing and wall-hit thumps, and the fold's touchdown.
  - In all, 19 Epidemic sounds at no extra cost, plus a 72 s phone demo for JC.
- **Moves.** All 26 of the car robot's on-foot moves were retargeted again from the jet's, with Sunday's faults fixed:
  - falls pulled 167 cm into the ground;
  - hands under the ground;
  - loop seams up to 1.8 cm;
  - a 44-70 cm pop where the run cuts into the fold.

  The seams are 0.000 cm now.
- **Look.** The car was measured in the game against JC's two sheets.
  - In the street the paint's hue, saturation and value match.
  - The car's red tail lamps were found on the texture and lit.
  - The in-between models' graphite had been drawn 2.8 times too light.
  - A dithered see-through fade (`StageFade`) was made for the stage swaps.
  - The check found three defects: tyres that wobble when they spin, open side windows, and a mottled grey windshield.
- **World.**
  - Switching between the jet robot and the Lamborghini robot in one session: Tab or D-pad Up, a 0.2 s dip to black, a camera
    blend.
  - The car's guns fire from its air intakes.
  - Enemies shoot the car and fight the 5 m car robot at its size: the 8 m robots lean down into the punch.
  - The car's crash on the real model.
- **The fold, round 9.** Three models (robot, one in-between, car) beat round 8's four at real speed. Torn-looking frames fell from
  7 to 3 in the fold and from 7 to 4 in the unfold, and no swap pops. The two-model try was dropped: the robot's plates cannot cover
  the car's body. The air unfold was made: a 0.57 s clip from the car into the falling robot. An independent Opus re-check approved
  the switch (D67).

**Repairs (12:10 - 2:30 PM)**
- **Tyres and glass.**
  - The AI-made tyres are not perfectly round, so they were replaced with tyres lathed around the real axle: wobble 5.3-7.2 deg ->
    0.006 deg.
  - The side windows got glass panels that move with the doors.
  - The windshield went from light grey to dark glass, darker than the paint: value 0.749 -> 0.329.
- **Clip faults.**
  - The punch's front foot rolled from toe to flat in 4 frames. The car's foot is longer than the jet's, so the ankle jumped 24 cm in
    one frame. The roll is now spread over 14 frames: under 1 cm.
  - The other faults the tests found were traced to the game's code and sent to the C++ role.

**Wave 2 (1:15 - 3:58 PM), the C++**
- **The air unfold.** F or pad Y while the car is airborne, off a ramp at 145 km/h or a 12 m roof edge at 73 km/h. The car unfolds,
  and the robot falls, rolls and runs on.
- **The fold's landing keeps its speed.** 16.03 -> 16.03 m/s, with sparks along the underbody and the camera shake. v0 "lost" speed
  only because the test bot let go of the throttle after the landing.
- **The swaps and the camera.**
  - Both stages are fully solid on at least one frame of every swap: never see-through.
  - The camera follows the jump. Its worst turn is 0.44 deg per frame.
- **The V12 in the game.** It follows the engine model within 0.66 %, with one shift sound per gear change.
- **Controls and cues.** Lamps per form, a "can't do that" sound, cruise-hold after the fold and run-hold after the unfold on the pad.
- **Fixes found by the tests.**
  - The walk start's forward lean.
  - The crash landing at 30 m/s.
  - The landing roll's 200 cm one-frame leg swing.
  - The car pushed 44 cm in one frame when its fold ended inside an enemy.
  - The jump's take-off pop (D70).

**Wave 3 (4:00 - 5:13 PM): the independent check.** It ran on Opus with its own build, runs and renders.
- **Passed:**
  - the build;
  - the jet's 58 runs, identical;
  - the whole car suite, 0 FAIL;
  - every one of JC's words on the renders except one: the push-foot take-off, the quick tug, legs tucked, done in the air, a 10.9 ft
    fall, sparks, rolling on at 16.03 m/s, the robot landing running.
- **Failed:** "natural" and "nothing pops". The middle of every fold and unfold showed 5-9 frames of a grey bare chassis and a
  torn-looking car (failure 1).
- **Eleven smaller findings:**
  - the wheels freeze as the unfold starts;
  - no tyre smoke;
  - the crash camera whips after a 240 m drop;
  - seven spec scenarios missing;
  - deep water stops the car dead;
  - two test changes that only made numbers pass;
  - the grey-box colour numbers;
  - a one-frame twist landing near a wall;
  - the switch camera;
  - invisible muzzle flashes;
  - performance not measured on an idle Mac.

**Wave 3b (5:20 - 6:13 PM): the fold's middle, and nothing else (P71)**
- **The cause.** The grey and white were the in-between model's own texture: a 3D reconstruction of a blurry AI-video frame, with
  the car's insides painted pale. At the moment the in-between model meets the car, 58 % of its triangles lie within 3 cm of the
  car's skin.
- **The fix.** Every texel of the in-between model takes the car's colour at that spot: Miami Blue where the car is painted, dark
  graphite elsewhere. Its pale and grey insides become dark graphite. No mesh, clip or timing changed; only two textures and two
  materials in the game.
- **The result.** The middle now reads as the car's blue panels and dark mechanics folding. Two frames still show blue lumps on the
  engine cover: that is the model's shape, not its colour.
- **The stopped repairs.** The code-and-test agent saved its unfinished work for the eleven smaller findings as one patch with notes
  (`docs/status/lambo_repair_cpp_wip.patch`, 22 files; not yet run against the jet's 58 test runs or rendered). The code is the
  checked version.

**Not done this round (P71):** the Mac app, capture videos and the how-to-play page for the car. The car still runs from the
dev-build launcher or with `-rjchar=car`.

### Before -> after
![The fold's middle at 16 m/s, every frame from the chase camera: rows 1 and 3 before (grey bare chassis, pale parts, a white chunk), rows 2 and 4 after the colour pass (blue panels, dark mechanics)](media/08_lambo_finish/01_after_fold_middle_before_after.jpg)

![The unfold's middle at 16 m/s, every frame: rows 1 and 3 before, rows 2 and 4 after](media/08_lambo_finish/02_after_unfold_middle_before_after.jpg)

Clips (left before, right after, same camera):
- [the fold at real speed](media/08_lambo_finish/03_clip_fold_middle_side_by_side.mp4) and [at 0.25x](media/08_lambo_finish/04_clip_fold_middle_side_by_side_slow.mp4);
- [the unfold at real speed](media/08_lambo_finish/05_clip_unfold_middle_side_by_side.mp4) and [at 0.25x](media/08_lambo_finish/06_clip_unfold_middle_side_by_side_slow.mp4).

The "before" of the whole car is v0 in Chapter 7.

### The numbers
- **The jet (rule J), after every C++ change and again in the check:** 58 of 58 test runs identical to the saved results, frame by
  frame and cue by cue, with 0 rule failures. The 5 "no-definition" runs are also identical.
- **The car suite:** 66 scenarios, 1,585 rule results, 0 FAIL. 75 more are pending; the check counted those as not passed.
- **Fold timing (check, rendered):**
  - take-off -> car alone: 0.55 s;
  - take-off -> Drive: 0.65 s;
  - airtime: 1.30 s;
  - fall: 3.31 m (10.9 ft);
  - landing speed: 7.83 m/s;
  - road speed: 16.03 -> 16.03 m/s.
- **The fold's middle, in the game, light-grey or white share of the car's pixels in every frame showing the in-between model:**

  | moment | before | after |
  |---|---|---|
  | fold | 1.03 % | 0.09 % |
  | unfold at 16 m/s | 0.83 % | 0.06 % |
  | unfold at 38 m/s | 0.80 % | 0.04 % |
  | unfold at 97 m/s | 0.70 % | 0.08 % |

  The robot alone and the car alone sit at 0.05-0.35 %. Mid-grey: 3.4-4.5 % -> 1.4-2.2 %.
- **The jet's jump after D70:** body apex 309 -> 283 cm standing, air time 1.57 -> 1.53 s, take-off body step 26 -> 12 cm.

### Time and tokens (this round, Mon 9:59 AM - 6:14 PM)
8.24 h wall clock, all active. 12 agents, 17.75 agent-hours. 1,961 M tokens in total: cache reads 1,945 M, cache writes 11.5 M,
output 4.43 M. The lead used 71 M; the agents used 1,890 M. All Claude Opus 5.5 (`session_stats.py` over this window). No paid
credits: the sounds came from JC's Epidemic subscription, with no Tripo or Higgsfield.

### Problems hit and how they were solved
- **Disk.**
  - Free space fell from 31 GB to 12 GB. Another project wrote ~47 GB, Blender's shader cache grew 8 GB, and JC was
    screen-recording.
  - Floors of 15 GB, then 12 GB for the last step (D69, D76). One render at a time, frames deleted as soon as they were read.
  - The Mac app, which needs ~30 GB, was dropped with P71.
- **Test runs JC could hear.** The hidden picture runs had no `-nosound`, while the headless ones did. Now every run is silent (P69,
  D71).
- **A test that lied about the controller.** The bots' simulated pad delivered the right trigger twice per frame (it read 2.0). It
  now delivers once; JC's real controller path is unchanged.
- **A silent stale clip.** Parallel Blender runs read a half-written cache file, and the clip quietly kept its old version. The cache
  is now written atomically, and a Blender error fails the run.
- **The car's head sits behind its back.** Flat on its back, its head joint is always ~50 cm "below the torso". The crash test's head
  row now measures against the back surface; the check accepted that change.
- **Test changes the check rejected.** A camera-height rule that subtracted the body's own step, a foot-slide band scaled for the car
  while its limit was not, and a skipped driving gate that hid the frozen wheels. They are in the parked patch's notes.
- **The jet passes one walk test only because of a sign bug.** It is the centroid Y sign reported in Chapter 7. Not changed; JC is told.

### What is left (for a future session)
- **The eleven smaller findings of the check** (`docs/status/check_lambo_final.md`). The parked patch
  (`docs/status/lambo_repair_cpp_wip.patch` + `lambo_repair_cpp.md`) has a first version of each. It must pass the jet's 58 runs and
  rendered runs before it goes in.
- **The fold's middle, geometry.** Two frames of blue lumps on the engine cover; a better in-between model would remove them.
- **Packaging.** A new Mac app with the car (~30 GB free disk), capture videos, and a Lamborghini section in HOW_TO_PLAY.
- **The jet's own open items** (HANDOFF section 6), and the jet's centroid Y sign.

### Talking points for the video
1. One sentence -> a plan of waves where every agent owns its own files, so a dozen agents never edit the same thing.
2. No V12 in the library: a rotary engine turned into a V12 with a comb filter.
3. Tests can lie: a bot pressing the trigger twice, a head behind the back, the jet passing a test only because of a sign bug, and a
   checker that caught two "fixes" that only moved a number.
4. The independent checker said JC would notice 5 frames, and JC agreed: the whole round narrowed to them. Grey and white texels from
   a blurry AI frame were the cause; recolouring them onto the car's paint fixed it without touching the motion
   (`03_clip_fold_middle_side_by_side.mp4`).
5. The jet must not change: 58 runs identical after every change, and the one deliberate change was told to JC.
6. A disk shared with another project and a live screen recording: the agents kept working under a floor and went silent on request.

<!-- CHAPTER TEMPLATE — copy for each chapter
<a id="chapter-N"></a>
## Chapter N · <title that says what changed>

### In one minute
<3–5 sentences a viewer could follow without any jargon>

### What JC asked
> "<verbatim prompt>" — P07, Tue Sep 29, 2:28 PM

### What Claude asked back
- Q03: <question> → **<answer>** (P08)

### Decisions
- D12 · <decision> — chosen because <why> (options: …)

### What was built (plain English first)
<what changed for the player; then a few technical details>

### Before → after
![BEFORE: …](media/NN_chapter/01_before_x.jpg) ![AFTER: …](media/NN_chapter/02_after_x.jpg)

### The numbers
<tests, soak/playtest results, FPS, sizes, costs — only from logs>

### Time and tokens
<from session_stats.py for this chapter's window>

### Problems hit and how they were solved
- <symptom> → <cause> → <fix>

### Talking points for the video
1. …
-->
