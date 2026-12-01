# Review: transformer-character-animation skill update (P51)

Fri Nov 27 2026, ~8:15 PM EST. Read-only review. No engine runs; the only file written is this one.

**Verdict: FAIL (small fixes).** The mirror, the zip, the frontmatter, the links and privacy all pass, and 30+ figures match their
sources. Three medium problems need a short edit, then a re-mirror and a re-zip: (1) section 13 of reference 07 lists P44-P46
features as "proven" although the user has never played them (the app is still the P41 build) and fix round 2's last re-check
was still running; (2) movement rule 4 (roll >= 8°) contradicts the halved chest roll (±5°) in the same section, and the game
only reports rule 4, it never fails it; (3) step 12 has no bundled code, and the skill never says so.

## Structural checks
| Check | Result |
|---|---|
| `diff -rq` skill vs the shareable copy | no output (identical) |
| `.skill` zip | 104 files; unzipped into the scratchpad, `diff -rq` against the skill: identical; no .DS_Store or __pycache__ |
| Frontmatter | only `name` + `description`; name matches the folder; description 999 characters (limit 1024: 25 left) |
| Step 12 reachable | step table row, step 0 "how far", its own section, a link to references/07, a tool row, tool-routing section, STATE template row |
| Links | every relative markdown link and every `scripts/` / `references/` / `assets/` path in SKILL.md and references/ resolves |
| Privacy | no user name, email, account/device ID, key, signing identity, wf id, session UUID or user-specific path in the skill tree (grep over names, `/Users/`, `~/`, email/key/UUID patterns, project folder names). Only generic hardware remains (Apple M5 Max, 128 GB), which is fine. The skill says "the user" or "the original build's owner", never the name |
| `scripts/loop_seam_check.py` | ran it on synthetic 16-bit loops in the scratchpad: clean 100 Hz loop PASS (seam 1.41x); 101.3 Hz loop with a click FAIL (61x); -6 dB dip at the end FAIL; exit code 1 |

## Claims checked against their sources (all match unless listed under Findings)
- 670 rigid parts on 19 empties; 691 bones; 0.57 mm export match; C++ compile 23 s; 8 km landscape in 10 s; bot loop at 20.5 m/s (game DEVLOG ch. 1)
- 80 spec problems, all confirmed, from 3 critics + verifiers (DEVLOG ch. 1)
- Bone-scale hiding: 41 ms of shrink + spin (DEVLOG ch. 1, char_export_test.md)
- 120 fps because keys sit at 1/6 frames, 24 fps loses up to 0.24 m (DECISIONS D08); 256 m loading range, 128 GB (D15)
- Largest clip export error 0.011 cm; 32,915 placed objects; 311,371 trees (DEVLOG ch. 2-3)
- White balance 6800 -> 5600, cloud layer; robot luma backlit 86 / 34 / 63 (DEVLOG ch. 3)
- City median 8.8 ms, forest p95 18.2 ms, `r.Nanite.MaxPixelsPerEdge=2`; perf gate p95 <= 16.7 / p99 <= 25 in four scenes (DEVLOG ch. 3, SPEC.md)
- App 1.15 GB, 92 s; `GetComponent` -> `GetLightComponent`; Info template key + `bAllowHighDPIInGameMode`; staged app (DEVLOG ch. 3, briefs/m3_package.md)
- Five check-and-fix rounds, last one 13 rule checks on 5 logs (DEVLOG ch. 3)
- 200.0 m/s press to touchdown; 5 / 12 / 16 rolls from 80 / 200 / 300 m/s; afterburner 30 m/s² to 400 m/s; Mach 1 at 343 m/s (DEVLOG ch. 4)
- Roll friction 30 m/s² + 0.25/s x v (SPEC_V3_P44.md 8.2)
- Roll variation ±12 % rate, ±6° yaw, crossfade 0.10-0.16 s; first-dive cap, 0.18 s at 200 m/s (cpp_interfaces.md P46)
- Controls 720 / 300 °/s; stick speeds 3.5 / 11.4 / 20.5 m/s; corners 0.27, start 0.65, stop 0.58 s; jet bank 65°, level in 0.55 s, 60 °/s at 80 m/s (DEVLOG ch. 5)
- Locomotion weight change at most 9 % per 60 fps frame (DEVLOG ch. 5); rate cap 1.6x; foot slide 5.7 cm in 31 contacts, before ~45 cm (cpp_interfaces.md)
- Upper-body layer: a punch start snapped both thighs, a 2-3 m foot jump (cpp_interfaces.md)
- Lean atan(a_lat/g) up to 20°, head 2.7 m sideways; fall loop sub-cycles 2.1 / 2.6 / 3.3 s; Froude x2.11 (SPEC_V3_P44.md)
- Crash >= 25° and >= 15 m/s; unfold at rate 1.8; crash camera 20 m / 28° / 30° (SPEC_V3_P44.md, cpp_interfaces.md, DEVLOG ch. 5)
- Tripo: v2.5 rig's 11 presets (char_motion.md); 215 = 19 presets + a v1.0 rig (DEVLOG ch. 5); 40 for idle/walk/fall/jump (DEVLOG ch. 2); the film's run 35 credits, 1,190 -> 1,155 (film LOG v5). So the skill's 255 for the game is right
- Engine pitch 0.92-1.12; landscape 4,065 vertices at 4 m (INTERFACES.md); 3.2 s of steady jet sound; boom double crack with 250 Hz-4 kHz (DEVLOG ch. 4, briefs/p41.md); gun loop on a 0.05 s grid (briefs/p48_sound.md)
- Leg snap 1.6 m in one frame (briefs/p46.md); controller reconnected 9 s after the app opened (PROMPTS.md P43); 30 GB free disk (SPEC.md)
- 39 Opus agents in 8 workflows, 21.2 agent-hours, Thu 9:37 PM - Fri ~7 AM (robot devlog ch. 15)
- Film: body slid 1.7-1.9 m back in the folds, 18.5 -> 3.8 m/s for a frame (15.1 average), street fold 10.8 (robot devlog ch. 14); low hop 4.5 instead of 7 m/s; ignition 1 frame after the roof fold / on the street fold's last frame; centroid pass 94-113 frames, worst 0.18-0.126 m (film LOG v5-v5.3)
- Film: parapet >= 0.46 m, arm cap 28° in the torso frame at 0.42 of the preset, earlier left arm 45.9°, knee 1.3-2.1 m a frame -> <= 0.58 m, planted knee 27 cm into the street, lift-until-clear jump 1.1 m, shin reach ~1.8 m (film LOG v5.1-v5.3)
- Film: review render 960x540, 16 samples, 1,005 frames in ~28 min with three processes (film LOG review renders 3-5); Seedance 720p 70 credits for 10 s (robot devlog)
- traps.md: 85 traps (counted)

## Findings
1. **MEDIUM: "Proven" claims features the user has never played.** references/07 section 13 lists as proven "the movement rules,
   the roll chain, the falls, the controls, the easy jet". HANDOFF section 3 (7:50 PM): "The app `Build/RobotJetWorld.app` is STILL
   THE P41 BUILD (none of P44-P48 is in it)", and fix round 2's last re-check (`recheck:v10`) was still running. They passed agent
   checks, not the user's play test. Fix: split section 13 into "proven and played by the user" (skeleton/clips, runtime basics,
   unfold at speed, roll friction, afterburner/boom, world/look, bot tests, app, controller) and "built and passed agent checks, not
   yet played by the user" (P44-P46 controls, no sway, easy jet, roll types, fall loop, crash, combat). The SKILL.md step 12 text
   should then not imply more.
2. **MEDIUM: rule 4 contradicts the chest-roll change, and it is report-only.** references/07 section 6 rule 4: "torso yaw >= 17° and
   roll >= 8° per cycle at a sprint". The same section later says "the run's chest roll was halved to ±5°" (true: cpp_interfaces.md
   "Run chest roll ... torso_roll swings +-5 deg instead of +-10"). With ±5° the 8° rule can never pass. In the game,
   Tools/test/check_rules.py says "rule 4 is reported, never failed", while the skill says "Each became a rule that every test run
   checks". Fix: give rule 4 the shipped value (or say it is reported only and the roll was halved after the no-sway note).
3. **MEDIUM: step 12 ships no code and never says so.** Steps 8-11 point to `scripts/reference/chain` and `scripts/reference/shot`,
   and reference 06 says which later changes are "described, not included as code". Reference 07 has no such line. The skeleton
   export, the sidecar writer, the `FAnimInstanceProxy` runtime, the bot scenarios, `check_rules.py` and the capture/soundtrack
   tools all exist in the game project but are not bundled. A new user would look for them. Fix: one line at the top of 07 (and in
   SKILL.md step 12) saying that step 12 is a method with no code, and that the riskiest step to prototype first is the skeleton
   export test (section 2).
4. **LOW: three different ElevenLabs figures.** The SKILL.md cost table says "3,332 ElevenLabs credits" (loops + boom, P40-P41 only),
   the step 12 text says "about 3,900", and references/07 says 3,932 (3,332 + 600 for P44 combat). Each is correct for its scope,
   but readers will see a contradiction. Also the gun sounds are now known: 293 credits (HANDOFF section 3, item 2).
5. **LOW: the gun-sound status is out of date.** references/07 section 8 says the gun sounds "were being generated". At 7:47 PM they
   were done (commit `7ab8962`), passed review by measurement only, were not imported, and nobody had heard them. "In progress" still
   fits, but the reason is now integration and the user's ear, not generation.
6. **LOW: two different slide figures.** traps.md and references/07 say the rig's empty slides "1.6 m" in a transform (DECISIONS D07).
   references/05 section 12 says the body slid "1.7-1.9 m" (robot devlog ch. 14). These are different measurements (export-time
   vs the film's fv2 tracks), but the skill does not say so.
7. **LOW: the open-items list is incomplete.** references/07 section 13 names two items the user left open. HANDOFF section 6 lists
   more: enemy jets can wait 38 s between attack runs, standing-punch footwork slides 48-61 cm, the get-up-to-walk hand-off slides
   ~0.5 m, and windowed 3456x2234 runs at p95 17.9 ms. The 48-61 cm punch slide matters most here, because section 5 presents the
   foot lock as solved.
8. **LOW: step 12 pre-flight gaps.** The SKILL.md tool check lists `tripo doctor`, `higgsfield account status`, Blender and ffmpeg, but
   it has no check that a sound-effects API key is available (ElevenLabs) and no note on where to keep the key. `loop_seam_check.py`
   reads 16/24/32-bit PCM WAV only, while sound APIs usually return MP3. Add "convert to PCM WAV with ffmpeg first" in 07 section 8 or
   in the script's usage text.
9. **LOW: description headroom.** 999 of 1024 characters. Any later trigger word needs a trim elsewhere.
10. **LOW (source, not the skill): the game devlog's Tripo total is wrong.** The game DEVLOG at-a-glance row says "Tripo 290 credits
    in this game". The game spent 40 + 215 = 255 (balance 1,155 -> 900). The other 35 (rig + `preset:run`, 1,190 -> 1,155) were
    spent for the film (film LOG v5). The skill's 255 is right; the game devlog needs the fix.

## Actionability for a new user (step 12)
Good: ordered steps, five capture checkpoints, costs in credits, the disk/RAM needs, traps grouped by step, numbered user rules
with thresholds, a STATE row, and a habit list (one engine at a time, never kill by name). Missing: the "no code bundled" warning
(finding 3), a sound-API pre-flight (finding 8), and a time estimate per checkpoint (only "one night" for the whole first playable).
