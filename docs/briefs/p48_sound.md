# Brief: P48 gun sounds — role p48_sound (offline sound preparation; the engine is busy with a check right now)

JC, P48 (Fri Nov 27 2026, ~7:20 PM, verbatim): "And gunshots should sound like high caliber rounds being shot, and then when it
makes contact with the enemies, with the target of humanoid robots, it should sound like a bullet going and hitting metal."
(Standing permission, P41: "You have access to 11 labs and Higgsfield for sound effects.")

Owns: `Tools/audio/` (new `gen_p48.py`, build changes), `SourceArt/audio/` (WAVs, `cues.json`, `generated/SOURCES.json` "p48",
demos). **Not in this step:** no engine runs, no Unreal import, no `Source/` edits, no `Content/` writes — the import
(`Tools/ue/content/import_audio.py`) and the C++ hook happen in the next round. Leave `cues.json` valid for the current importer.

## What to make
Current: `blaster_fire` = a sci-fi plasma shot (3 variants), `blaster_impact` = plasma bolt impact, `jet_guns` = a generated
gatling loop (`loop_jet_guns.wav`), `jet_guns_tail`, `gun_impact` = cannon round impacts. Fire rates (RJTuning): the arm gun
`BlasterRate` 6 shots/s held (enemy robots 3/s, same cue), jet nose guns `JetGunRate` 20 rounds/s (enemy jets use the same loop).
1. **`blaster_fire` -> a high-caliber gunshot** (the robot's arm gun; .50-cal anti-materiel rifle / heavy single-shot autocannon
   outdoors): a sharp supersonic crack, a heavy low body you feel (40-120 Hz), a short mechanical action, a short outdoor
   slap-back / echo tail. 5-6 variants. At 6 shots/s the shots must stay distinct (a short-tail set for held fire, or tails that
   duck under the next shot — test it: render 2 s of held fire at 6/s and at 3/s).
2. **`jet_guns` loop -> a heavy autocannon at the game's 20 rounds/s** (each round a distinct heavy report, like a 30 mm cannon,
   not a thin buzz); seamless loop whose length is an exact multiple of 0.05 s with the rounds on that grid (no click, no level
   dip at the seam); a matching `jet_guns_tail` (last rounds, barrels spinning down, echo). Keep the key names.
3. **NEW `bullet_hit_metal`** (a bullet hitting a robot or a jet): a heavy round striking thick metal armour — a sharp metallic
   TANG / clank with an inharmonic ring (roughly 2-6 kHz) over a short low thud; about half the variants carry a short ricochet
   whine ("a bullet going and hitting metal"). 8 variants, mono, short (0.3-0.9 s). It must still read when it repeats at 20 hits/s
   from the jet guns (rotate variants, small pitch spread) and at 6/s from the arm gun.
4. **World impacts that match bullets:** `blaster_impact` (now a plasma impact) -> a heavy bullet impact on concrete / ground
   (crack + debris), 4 variants; check `gun_impact` (cannon rounds) still fits next to the new gunshots, refine if not.
5. Keep as they are: `hit_taken` (the player's armour hit — already metal, from the original videos), `hitmarker`, `enemy_down`,
   `punch_*`, every transformation / movement sound (the original-video rule).

## How
- Generate with the ElevenLabs sound-effects API exactly like `Tools/audio/gen_p44.py` (key from the Keychain helper, never
  printed; log every call and its `character-cost` in `SourceArt/audio/generated/SOURCES.json` under "p48"); cap 2,500 credits.
  Higgsfield `seed_audio` (higgsfield CLI) is allowed when ElevenLabs results are weak; report its credits too.
- Process: trim, de-click, high-pass < 30 Hz, mono, loudness by the existing cue hierarchy (a gunshot is loud but stays under
  explosions and the crash / landing impacts; metal hits sit under the gunshot; check `cues.json` `rules`).
- Measure every pick and report the numbers: attack (ms), low-band (40-120 Hz) and crack-band (2-5 kHz) energy, phone-band
  (300 Hz-7 kHz) share, the metal ring's decay, loop seam (sample-level diff, level step, period error), held-fire overlap.
- Make `SourceArt/audio/demo_p48_guns.wav` + `demo_p48_guns.m4a` (AAC, phone-playable): old plasma shot vs new gunshot (single,
  6/s held), old vs new jet guns (2 s burst + tail), metal hits single and at 6/s and 20/s, concrete impacts — with 0.5 s gaps
  and a spoken-free layout described in a short `demo_p48_guns.txt` (what plays when).
- Nobody here can hear: say which picks rest only on measurements, and name the riskiest one for JC's ear.
