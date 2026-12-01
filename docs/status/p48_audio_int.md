# p48_audio_int — status (crash round, Fri Nov 27 2026)

Role: import the P48 gun sounds into Unreal and hook them up (brief `docs/briefs/p47_crash.md` section p48_audio_int,
`docs/briefs/p48_sound.md`). JC P48: high-caliber gunshots; a round hitting a robot = a bullet hitting metal.

## State: DONE (items 1-5), committed in `a0ca079` (58 files: Source audio/combat blocks, Content/RobotJet/Audio, Tools/audio, Tools/ue/content/import_audio.py, Tools/capture/build_soundtrack_v11.py, SourceArt/audio, cpp_interfaces P48 section)

0. Offline P48 sound work was finished before this role started (`7ab8962`, `demo_p48_guns.txt`, SOURCES.json p48 = 293 credits).
1. **Import**: `Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/import_audio.py p48a_import1` -> 245 waves (31 re-imported),
   53 cue keys incl. `bullet_hit_metal` (8 variants), 0 missing keys / waves, P48 runtime fields read back
   (`Tools/ue/content/_out/import_audio.json`). 38 stale, unreferenced, untracked SoundWaves were pruned by the importer (none
   named by the current or pre-P48 cues.json). 15 old P44 plasma waves stay (importer: "still referenced").
2. **Hit cue** (`RJCombatComponent.cpp`, `// P48-audio`): a blaster / jet-gun round on any character -> `bullet_hit_metal` at the
   hit point (<= one per 0.05 s per shooter, jet guns x0.6, enemies x0.708); world hits keep `blaster_impact` / `gun_impact`.
   Enemy `blaster_fire` at -3 dB.
3. **Offline soundtrack carries enemy fire + metal hits**: the game writes a cue log `<take>_cues.csv` next to every `-rjlog=`
   CSV (all characters' cues + enemy loops); `Tools/capture/build_soundtrack_v11.py` uses it (byte-identical to v7 when no log).
   CAPTURE AGENTS: use `build_soundtrack_v11.py` instead of v7 (same arguments).
4. **P48 review fixes**: random pitch per trigger in `RJAudioComponent` (blaster +-3 %, metal +-6 %; measured 0.973-1.014 and
   0.942-1.060); echo duck (C++ + offline); jet-gun metal hits 0.6 + 0.05 s gap; ricochet variants 6 + 8 = generated real
   ricochets (ElevenLabs `ricochet_e` / `ricochet_d`; `ricochet_f` (one strong harmonic glide) and `ricochet_g` (no whine)
   rejected; 42 credits; P48 total 335 / 2,500); metal variant 7 over full scale fixed (+0.6 -> every variant <= -1.8 dBFS at
   gain, `build_audio.py play_peak_cap`); `jet_guns_tail` spin-down made mechanical (pulsed barrel whir over a -10 dB tone: the
   lone descending tone after 0.8 s is gone, flatness 0.000 -> 0.351). `build_audio.py`: p44 + p48 checks PASS, 245 files, 0 bad.
   Metal hits at 20/s valley 8.0 -> 6.6 dB (limit >= 4; the real ricochets ring longer).
5. **Render run** `Saved/RJTest/p48a_fm` (L_World first_minutes -rjseed=7, 1280x720, 101 s): CSV cue triggers + cue log numbers
   in `docs/build/cpp_interfaces.md` "P48 audio integration"; demo `SourceArt/audio/demo_p48_ingame.m4a` (t 5-15 s, -16.4 LUFS)
   + `.txt` + `_report.json`.

## Not verified / open
- Nobody heard anything: the ricochet picks, the tail rework and the in-game mix rest on measurements + spectrograms only.
  Riskiest for JC's ear: the two new ricochets (k 5, 7) and whether 20/s metal hits from enemy jets read as hits (they are
  -7.4 dB at the player).
- The echo duck runs in C++ but no test observes the faded voice (no audio capture from the engine); the offline builder applies
  the same rule.
- The enemy `jet_guns_distant` loop for jets beyond 300 m (rules.p44.jet_guns) is still not used by the C++ (pre-existing).
- 15 old P44 plasma SoundWaves remain in Content (the importer found referencers; harmless, ~unused).

## How to resume / re-run
- Sounds: `/opt/homebrew/bin/python3 Tools/audio/build_audio.py` (24 s, rewrites SourceArt/audio/wav + cues.json + demos), then
  `Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/import_audio.py <tag>` (needs the editor built with the P48 fields).
- Verification run: `RJ_RES=1280x720 Tools/ue/run_game.sh <tag> render -rjnocard -rjmap=/Game/RobotJet/Maps/L_World -rjbot=first_minutes -rjquit=100 -rjseed=7 -rjlog=<tag>.csv`
  -> `Saved/RJTest/<tag>.csv` + `<tag>_cues.csv`; soundtrack: `python3 Tools/capture/build_soundtrack_v11.py out.wav --seg Saved/RJTest/<tag>.csv 5 10 --report out.json`.
