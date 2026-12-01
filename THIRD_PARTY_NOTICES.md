# Third-party notices and disclaimer

Robot Jet World is an Unreal Engine 5.9 game built by its author with AI tools and a few outside sources. The project's own code is
under the MIT No Attribution licence ([`LICENSE`](LICENSE)) and the content made for the project is dedicated to the public domain
under CC0 1.0 ([`LICENSE-ASSETS.md`](LICENSE-ASSETS.md)). This file lists every outside source we know of: what was used, where it sits
in this repository, and whose terms apply. It ends with the disclaimer that applies to all of it.

## 1. Unreal Engine 5.9 (Epic Games): not included

- **What:** the game engine, editor and build tools. This repository holds a C++ game module and Unreal content that need the engine;
  the engine itself is not in this repository.
- **Get it:** install Unreal Engine 5.9 from the Epic Games Launcher (<https://www.unrealengine.com>). Its use is governed by the
  Unreal Engine End User License Agreement (<https://www.unrealengine.com/eula/unreal>).
- **The packaged Mac app** in the releases contains Unreal Engine code and engine content (the runtime, shaders, the engine's default
  fonts used by the in-game HUD). It is distributed under that EULA; anyone who ships a product built from this project must follow it,
  including its royalty terms.

- **One engine asset is in this repository:** `Content/RobotJet/Environment/Meshes/SM_TrunkCollider.uasset` is a copy of the
  engine's BasicShapes cylinder (`/Engine/BasicShapes/Cylinder`), used as the tree trunks' collider. It is Epic's engine content
  under the Unreal Engine EULA, not part of this project's CC0 dedication.

## 2. Tripo AI (<https://www.tripo3d.ai>): 3D models, rigging and animation

- **The jet robot:** the five 3D stages of the robot <-> fighter jet come from the author's robot transformation film, whose models were
  generated with Tripo and then fitted, rigged and animated in Blender. The robot's idle, walk, fall and landing clips and the P44 moves
  were made with Tripo's animation presets retargeted onto its rig (task records: `Tools/blender/loco/tripo/`,
  `SourceArt/character/loco/TRIPO_P44.md`). In this repository: `Content/RobotJet/Character/`, `SourceArt/character/`.
- **The Lamborghini robot <-> car:** the five 3D stages were generated with the Tripo CLI from the concept images (section 3), then
  fitted, rigged and animated in Blender. In this repository: `Content/RobotJet/Car/`, `SourceArt/car/`.
- **Terms:** Tripo's own terms of service decide what you may do with these generated models.

## 3. Higgsfield (<https://higgsfield.ai>): Seedance video and Nano Banana images

- **Seedance 2.5 videos** (ByteDance's video model, used through Higgsfield): the author's robot transformation videos and the
  Lamborghini's transformation reference video. The videos are not in this repository. Every sound of the jet robot's movements and
  transformations is cut from the videos' own audio (`Content/RobotJet/Audio/Waves/`; each cut's video and time window is listed in
  `SourceArt/audio/build_report.json` and `SourceArt/audio/README.md`), and the car reuses some of those cuts
  (`Content/RobotJet/Car/Audio/Waves/`).
- **Nano Banana Pro images** (Google's image model, used through Higgsfield): the cleaned in-between frames of the Lamborghini's fold,
  used as references for its 3D stages. Some of these pictures appear in the devlog (`docs/devlog/media/`).
- **Terms:** Higgsfield's terms and those of the underlying models decide what you may do with these outputs.

## 4. ElevenLabs (<https://elevenlabs.io>): sound effects

- **What:** 54 sound-effect generations (of 71 made; model `eleven_text_to_sound_v2`): the jet engine loops (idle, cruise, military power,
  afterburner), the sonic boom strikes, a fly-by, the wind and city beds, the combat and crash effects (P44) and the gun sounds (P48).
  They sit in `SourceArt/audio/generated/*.flac` (as received), with every prompt, length, setting and credit
  cost in `SourceArt/audio/generated/SOURCES.json`; they are built into the SoundWaves in `Content/RobotJet/Audio/Waves/` by
  `Tools/audio/build_audio.py`.
- **Terms:** ElevenLabs' terms decide what you may do with these generations.

## 5. Poly Haven (<https://polyhaven.com>): CC0 textures and rock scans

All Poly Haven assets are CC0 1.0 (public domain); credit is optional and given here with thanks. Details:
`SourceArt/world/textures/LICENCES.md`, `SourceArt/world/rocks/LICENCES.md`.

| Poly Haven asset | authors | link | in this repository |
|---|---|---|---|
| leafy_grass (texture) | Charlotte Baglioni (All) | https://polyhaven.com/a/leafy_grass | `Content/RobotJet/Environment/Textures/grass/` |
| rock_face_03 (texture) | Dario Barresi (Photography), Rico Cilliers (Processing) | https://polyhaven.com/a/rock_face_03 | `Content/RobotJet/Environment/Textures/rock/` |
| rocky_terrain_02 (texture) | Amal Kumar (All) | https://polyhaven.com/a/rocky_terrain_02 | `Content/RobotJet/Environment/Textures/rock_ground/` |
| coast_sand_rocks_02 (texture) | Rob Tuytel (All) | https://polyhaven.com/a/coast_sand_rocks_02 | `Content/RobotJet/Environment/Textures/sand/` |
| asphalt_02 (texture) | Rob Tuytel (All) | https://polyhaven.com/a/asphalt_02 | `Content/RobotJet/Environment/Textures/asphalt/` |
| concrete_floor_damaged_01 (texture) | Rob Tuytel (All) | https://polyhaven.com/a/concrete_floor_damaged_01 | `Content/RobotJet/Environment/Textures/concrete_sidewalk/` |
| concrete_wall_009 (texture) | Charlotte Baglioni (All) | https://polyhaven.com/a/concrete_wall_009 | `Content/RobotJet/Environment/Textures/concrete_wall/` |
| gravel_stones (texture) | Amal Kumar (All) | https://polyhaven.com/a/gravel_stones | `Content/RobotJet/Environment/Textures/roof_gravel/` |
| concrete_floor_worn_001 (texture) | Dimitrios Savva (Photography), Rico Cilliers (Processing) | https://polyhaven.com/a/concrete_floor_worn_001 | `Content/RobotJet/Environment/Textures/roof_concrete/` |
| boulder_01 (rock scan) | Rico Cilliers | https://polyhaven.com/a/boulder_01 | `Content/RobotJet/Environment/Rocks/` |
| namaqualand_boulder_02 (rock scan) | Greg Zaal, Rico Cilliers | https://polyhaven.com/a/namaqualand_boulder_02 | `Content/RobotJet/Environment/Rocks/` |
| namaqualand_boulder_04 (rock scan) | Jenelle van Heerden | https://polyhaven.com/a/namaqualand_boulder_04 | `Content/RobotJet/Environment/Rocks/` |
| namaqualand_boulder_03 (rock scan) | Jenelle van Heerden, Dario Barresi | https://polyhaven.com/a/namaqualand_boulder_03 | `Content/RobotJet/Environment/Rocks/` |
| mountainside (rock scan) | Dario Barresi, Rico Cilliers | https://polyhaven.com/a/mountainside | `Content/RobotJet/Environment/Rocks/` |

The snow texture set is generated by `Tools/world/copy_textures.py` (no third-party content).

## 6. Epidemic Sound (<https://www.epidemicsound.com>): credited, files NOT included

Epidemic Sound's licence lets subscribers use its recordings in their own productions; it does not allow passing the files on.
So the Epidemic recordings and every sound built from them are **left out of this public copy**, with credit. The game runs silently
where they were: their cue entries are still there, empty, so you can add your own sounds.

**What the author used (19 sound effects, from his own subscription):** the Lamborghini's V12 engine (built from the Mazda RX-8
Renesis "Onboard, Designed" RPM takes with a firing-order comb, `Tools/audio/engine_car.py`), its tyre squeal and chirp, gear shifts,
crash, landing and body sounds.

| # | file name (`SourceArt/car/sound/epidemic/<name>.flac`) | Epidemic Sound title | Epidemic Sound id | where it plugs in (cue keys of `DA_AudioCues_Car` / `cues_car.json`) |
|---|---|---|---|---|
| 1 | `eng_rx8_designed_0k_idle_f08b31` | Vehicles, Car, 8 231HP RENESIS, Take 07, Onboard, Designed, 0k RPM Idle, , Loop | `f08b3171-e152-406d-81a0-53ac54d0c35e` | downloaded with the set; no band is built from it (`car_idle` comes from the 1k take) |
| 2 | `eng_rx8_designed_1k_2b5791` | Vehicles, Car, 8 231HP RENESIS, Take 08, Onboard, Designed, 1k RPM, Loop | `2b5791a6-22d2-42cf-88f9-05a3a2639b27` | loops `car_idle`, `car_e1291`; event `car_blip` (the engine model) |
| 3 | `eng_rx8_designed_2k_82f150` | Vehicles, Car, 8 231HP RENESIS, Take 09, Onboard, Designed, 2k RPM, Loop | `82f1504f-e8d4-4936-884c-fc067cc8779f` | loops `car_e1551`, `car_e1938`, `car_low`, `car_offload`; `car_blip` |
| 4 | `eng_rx8_designed_3k_2c5575` | Vehicles, Car, 8 231HP RENESIS, Take 10, Onboard, Designed, 3k RPM, Loop | `2c55755b-4351-420b-8ce1-085cdfd0d419` | loop `car_e3095`; `car_blip` |
| 5 | `eng_rx8_designed_4k_359b4d` | Vehicles, Car, 8 231HP RENESIS, Take 11, Onboard, Designed, 4k RPM, Loop | `359b4d8e-0c3c-4ee3-a9e5-3eb284b99689` | loops `car_e3564`, `car_mid`; `car_blip` |
| 6 | `eng_rx8_designed_5k_243d2c` | Vehicles, Car, 8 231HP RENESIS, Take 12, Onboard, Designed, 5k RPM, Loop | `243d2cde-8975-4af4-9020-c3a9c99b389c` | loop `car_e5033`; `car_blip`; `gear_shift` (exhaust bark layer) |
| 7 | `eng_rx8_designed_6k_0e41a2` | Vehicles, Car, 8 231HP RENESIS, Take 13, Onboard, Designed, 6k RPM, Loop | `0e41a2ec-d76e-4d89-a05a-5bf651b02be7` | loop `car_e6168`; `car_blip` |
| 8 | `eng_rx8_designed_7k_814a28` | Vehicles, Car, 8 231HP RENESIS, Take 14, Onboard, Designed, 7k RPM, Loop | `814a2856-fc8b-4619-bb38-8299a989378b` | loop `car_e6998`; `car_blip` |
| 9 | `eng_rx8_designed_8k_028715` | Vehicles, Car, 8 231HP RENESIS, Take 15, Onboard, Designed, 8k RPM, Loop | `028715a7-9ad3-4bad-aba1-91ec5b075aa1` | loops `car_high`, `car_limiter`; `car_blip` |
| 10 | `tyre_squeal_brake_skid01_4b2086` | Vehicles, Brake, Car, Tire Squeal, Brake Skid 01 | `4b208695-6295-4bf5-b833-ee86a349eaa0` | loop `tyre_squeal` |
| 11 | `tyre_squeal_brake_skid04_950508` | Vehicles, Brake, Car, Tire Squeal, Brake Skid 04 | `950508b5-37fb-49b7-b9e8-11ee8083d1d2` | loop `tyre_squeal` |
| 12 | `tyre_squeal_brake_skid05_e225c0` | Vehicles, Brake, Car, Tire Squeal, Brake Skid 05 | `e225c005-4c18-4e8b-8347-d7ac0b162729` | loop `tyre_squeal` |
| 13 | `tyre_squeal_brake_skid06_171a6a` | Vehicles, Brake, Car, Tire Squeal, Brake Skid 06 | `171a6aed-6d88-45f4-b40b-2ca8792a7a82` | events `tyre_chirp`, `ignite_ground` (wheels down), `car_fold_land`, `car_land_light`, `car_land`, `car_land_heavy` |
| 14 | `shift_porsche911_ext_multiple_ef55e3` | Vehicles, Mechanism, Porsche, 911, 1970, Ext, Gear, Shift, Multiple | `ef55e3ed-499b-4bb8-9ba1-14d470272da5` | event `gear_shift` (thunk, 4 variants, and click) |
| 15 | `crash_car_heavy02_5390d6` | Destruction, Crash & Debris, Car Crash, Heavy 02 | `5390d6cc-687f-4aa0-8e0d-eae095ac2d4b` | event `crash_impact` |
| 16 | `crash_car_heavy04_9bb307` | Destruction, Crash & Debris, Car Crash, Heavy 04 | `9bb3077b-215d-491a-b575-94ce11e0d6e6` | events `crash_impact`, `car_wall_hit` |
| 17 | `body_car_wreck_slam_door_0243da` | Vehicles, Door, Car Wreck, Slam Door, Debris, MKH 50 | `0243da19-2e42-4737-8e72-7065283d590f` | events `car_fold_land`, `car_land`, `car_land_heavy` |
| 18 | `susp_car_heavy_rattle_f468ed` | Vehicles, Suspension, Car, Interior, Heavy Rattle | `f468ed0a-81f8-4693-ad91-b2bbfa9a45d2` | events `fold_ground`, `fold_air`, `unfold` (body rattle layer), `ignite_ground`, `car_land_light`, `car_land` |
| 19 | `body_car_hatchback_close_8b33e1` | Vehicles, Door, Car, Exterior, Hatchback Close 01 | `8b33e1ff-2b69-416b-82b6-e5464dd0d9de` | events `lock_ground`, `lock_air`, `unfold_lock` (body thunk layer), `ignite_ground`, `car_fold_land`, `car_land_light`, `car_land`, `car_land_heavy`, `car_wall_hit`, `deny` |

**What was removed from this copy:**
- the 19 recordings above (`SourceArt/car/sound/epidemic/*.flac`; the list with ids and measurements stays in
  `SourceArt/car/sound/epidemic/index.json`);
- the 38 car SoundWaves built from them in `Content/RobotJet/Car/Audio/Waves/`: the 12 V12 engine bands, the rev limiter and
  the off-throttle loop, the tyre squeal loop, the tyre chirp, the gear shift (thunk, click, exhaust bark), the engine blip, the
  wheels-down, fold-landing, landing (light / normal / heavy), wall-hit, crash and deny stacks, and the body rattle / body thunk
  layers of the fold, lock and unfold cues. Their entries in `Content/RobotJet/Data/Car/DA_AudioCues_Car` were emptied (events) or set to
  no sound (loops); the keys stay. Kept: the car's transformation layers cut from the jet's original videos, its character-switch sound
  and its tyre-roll loop (synthesised noise);
- the phone demo `SourceArt/car/sound/demo/lambo_sound_demo.m4a` (its timetable and report stay);
- 36 old jet SoundWaves in `Content/RobotJet/Audio/Waves/` that the game no longer played (since P40 every jet sound comes from the
  original videos, ElevenLabs or synthesis). They were cut from these library files of the author's earlier sound build:

| library file | SoundWaves | removed assets |
|---|---|---|
| `footsteps_large_robot01_9010e9.mp3` | 4 | `SW_footstep_hard_02_large_robot_footstep_slice_v1`, `SW_footstep_hard_02_large_robot_footstep_slice_v2`, `SW_footstep_hard_02_large_robot_footstep_slice_v3`, `SW_footstep_hard_02_large_robot_footstep_slice_v4` |
| `impact_heavy_stone_crackle_669ed4.mp3` | 4 | `SW_flyby_04_thump`, `SW_footstep_hard_03_step_sub`, `SW_footstep_snow_02_step_sub`, `SW_footstep_soft_02_step_sub` |
| `impact_junkyard_heavy_debris_8cd744.mp3` | 2 | `SW_footstep_hard_04_ground_rattle`, `SW_footstep_hard_06_armour_rattle` |
| `impact_metal_debris_stinger_9eba04.mp3` | 9 | `SW_ignite_air_03_crack`, `SW_ignite_ground_03_crack`, `SW_jump_02_stinger`, `SW_lock_air_02_stinger`, `SW_lock_ground_02_stinger`, `SW_pushoff_ground_02_push_stinger`, `SW_pushoff_roof_02_push_stinger`, `SW_unfold_lock_02_stinger`, `SW_wall_hit_02_metal_stinger` |
| `jet_engine_whistle_spool_fd40b5.mp3` | 2 | `SW_ignite_air_06_spool_up_whistle`, `SW_ignite_ground_06_spool_up_whistle` |
| `jet_fighter_pass_b2d19e.mp3` | 2 | `SW_ignite_air_04_roar_under`, `SW_ignite_ground_04_roar_under` |
| `jet_turbine_flyover02_7a6998.mp3` | 3 | `SW_flyby_02_turbine_flyover_peak_on_clos`, `SW_ignite_air_05_turbine`, `SW_ignite_ground_05_turbine` |
| `metal_drag_concrete_209799.mp3` | 1 | `SW_roll_03_roll_drag` |
| `robot_servo_rotation_6416ea.mp3` | 8 | `SW_fold_air_02_servo`, `SW_fold_ground_02_servo`, `SW_footstep_hard_05_body_servo_v1`, `SW_footstep_hard_05_body_servo_v2`, `SW_footstep_hard_05_body_servo_v3`, `SW_footstep_hard_05_body_servo_v4`, `SW_unfold_02_servo`, `SW_unfold_03_tuck_servo` |
| `scrape_heavy_metal_concrete_20933d.mp3` | 1 | `SW_skid_scrape_02_scrape` |

- the soundtrack of two devlog clips captured with that earlier sound build
  (`docs/devlog/media/03_film_look/04_before_film_look_motion.mp4`, `05_after_film_look_motion.mp4`): their audio track is now silence
  (the video is unchanged), and their captions say so.

**How to add your own sounds** (with your own licence for them, from Epidemic Sound or anywhere else):
1. Import your WAV files into `/Game/RobotJet/Car/Audio/Waves/` (any names).
2. Open `/Game/RobotJet/Data/Car/DA_AudioCues_Car` and fill the empty entries: `Events` (layers of sound, delay, gain, pitch, variants)
   and `Loops` (sound + gain). The keys above say where each sound belongs; `SourceArt/car/sound/cues_car.json` lists the original
   layers, gains and timings, and `SourceArt/car/sound/engine_bands.json` the engine bands (key, recorded rpm, gear table) the C++ engine
   model crossfades.
3. Or rebuild the original set: put the 19 recordings, downloaded with your own Epidemic Sound licence, into
   `SourceArt/car/sound/epidemic/<name>.flac` (mono, 48 kHz; `Tools/audio/ingest_epidemic_car.py` converts the downloads), run
   `python3 Tools/audio/build_audio_car.py`, then `Tools/ue/run_py.sh Tools/ue/content/import_audio_car.py <tag>`.

## 7. Other tools used to make the game (nothing of theirs is in this repository)

- **Blender** (<https://www.blender.org>): the character, car, city and terrain pipelines in `Tools/` are Blender scripts.
- **Python** with numpy and Pillow, and **ffmpeg** (<https://ffmpeg.org>): sound builds, checks, contact sheets and videos.
- **Claude Code** (Anthropic): most of the code, tools and documentation were written by Claude agents under the author's direction;
  the whole process is in `docs/devlog/`.
- Preview scripts draw labels with the fonts of the Mac they run on; no font files are included.

## 8. MouseFlight by Brian Hernandez (<https://github.com/brihernandez/MouseFlight>): reference code, MIT

- **What:** two C# files from the Unity project MouseFlight, kept as design references for the jet's mouse-flight controls:
  `Tools/reference/design_research/MouseFlightController.cs.txt` and `Tools/reference/design_research/Plane.cs.txt`. They are
  reference text only; nothing in the game is built from them.
- **Licence:** MIT, not this project's MIT No Attribution. Its notice:

```
MIT License

Copyright (c) 2018 Brian Hernandez

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Disclaimer

THE THIRD-PARTY AND AI-GENERATED CONTENT IN THIS REPOSITORY AND IN ITS RELEASES IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. The rights to use it, including any commercial use, are governed by each provider's own terms (Epic Games, Tripo,
Higgsfield and the models it runs, ElevenLabs, Poly Haven, Epidemic Sound and any other source named above). The authors do not
control those terms and make no representation about them, about the ownership of AI-generated content, or about whether any use is
permitted. You are responsible for checking the current terms of each provider before you use, change or distribute this content.
IN NO EVENT SHALL THE AUTHORS OR CONTRIBUTORS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,
TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THIS CONTENT OR ITS USE.
