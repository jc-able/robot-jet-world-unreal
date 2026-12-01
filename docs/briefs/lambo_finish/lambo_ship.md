# Role "ship" (wave 4): the packaged app with both characters, the capture videos for JC

Lead: the Mon Nov 30 2026 session (JC's P68 "Go ahead and complete the project."). Status file: `docs/status/lambo_ship.md`.
Rules: `docs/briefs/lambo_finish/BASE.md` (all of it); the plan: `PLAN.md`. Start only on the lead's go (after the final check).

## Owns
`Build/` (git-ignored), `Saved/PackageLogs/`, a new `Saved/Capture/lambo/` (its README), new car-only capture tools
`Tools/capture/*_car*` (copies of the v11 tools, the jet's untouched), `HOW_TO_PLAY.md` (a Lamborghini section). No C++, no content,
no data assets: a problem in the game goes into your status for the lead.

## 1. Package
- `Tools/package/package_mac.sh <tag>` (background; poll `Saved/PackageLogs/<tag>.status` under 2 minutes a poll for `DONE rc=0`).
  It needs >= 30 GB free (`df -g ~`). If there is less, STOP and tell the lead: never set `RJ_MIN_FREE_GB` yourself.
- Before `Tools/package/finish_app.sh --clean`: rename the app JC tested, `Build/RobotJetWorld.app` -> `Build/RobotJetWorld_p55.app`
  (same volume, no copy). Delete it only after the new app passed every check below; if the new one fails, put the old one back.

## 2. Check the packaged app (INVISIBLY and SILENTLY: never `open` it, never `Tools/package/open_app.sh`; nothing may appear on JC's screens, nothing may be heard: `ue_hidden.sh` adds `-nosound`, JC P69)
Run the app's own binary through `Tools/ue/ue_hidden.sh` (the window is invisible; the app is ad-hoc signed without the hardened
runtime, so the injection works) with the test arguments of `Tools/ue/run_game.sh`, under `ue_lock.py` and memgate. Each run:
a CSV, a cue log, shots every 2 s, a log scanned for `Error`, `Failed to load`, `Missing` and crashes.
1. First launch: `-rjfirstlaunch -rjsettings=<an empty scratch file>` -> the car robot at `DA_Car.StreetStart`, the 5 s hint.
2. The car: `-rjchar=car` with the `street_folds` bot, 30 s -> fold, Drive, unfold; the shots show the textured Miami Blue robot
   and car (no grey or missing textures), the sparks at the touchdown; the cue log holds the car's cues, no `jet_*` loop.
3. The jet: a jet bot run (no `-rjchar`), 30 s -> the jet robot, its fold and flight as before.
4. The switch: the `car_switch` bot -> 10 swaps, both characters textured, the dip.
5. Settings untouched: JC's real `URJUserSettings` file (find where the game saves it) has the same hash before and after.

## 3. Captures for JC (each a 1440p master + a phone copy < 30 MiB; method = `Saved/Capture/README.md` v11/v12: the real game
`-game -FPS=60 -Deterministic`, bots, a shot every 2nd frame, `-rjnocard`; `-ResX=2560 -ResY=1440`; ONE run at a time: encode, then
delete its frames before the next run (a 1440p frame is several MB; stop if free space drops under 25 GB))
- **Take L1, the transformation** (~45-60 s): the chase camera; a run -> the jump fold on each foot (tug, tuck, fold in the air,
  the ~3 m fall, sparks, rolling on) -> a drive -> the ground unfold at 15 and 40 m/s -> the air unfold off a ramp; then the same
  fold once from a fixed side camera (`-rjdbgcam`).
- **Take L2, the world** (~60-90 s): the switch jet <-> car, a city drive at speed (a drift, a ramp jump), the car's guns against
  enemies, the car robot fighting (punch, blaster), a crash at 60 m/s.
- **Sound**: the soundtrack is rebuilt from the cue logs (the v11 method, `Tools/capture/build_soundtrack_v11.py`); make a car
  copy `build_soundtrack_car.py` that reads DA_AudioCues_Car's waves (`SourceArt/car/sound/`) and renders the V12 from the run's
  CSV (rpm, throttle, gear, speed, slip) with the sound role's Python mirror `Tools/audio/engine_car.py` (`Model`), tyre loops by
  speed and slip. Master at -16 LUFS, true peak <= -1 dBTP.
- **Look sheet**: JC's two sheets beside the game's car and robot (grey box and street) with the paint numbers (the look role's
  tools in `~/MiamiBlueTransformer/12_game/look/tools/`).
- `Saved/Capture/lambo/README.md`: every file (length, size), the take timings (video t -> run, game t), the method.

## 4. HOW_TO_PLAY.md
A Lamborghini section: how to start as either character, the switch (Tab / D-pad Up, on foot), the car's controls (SPEC_LAMBO 3.4),
the transform on foot and in Drive (ground and air), the guns. Plain words, JC's style of the jet's section.

## Final message (<= 250 words)
Verdict, the app checks (1-5) with numbers, the capture files with sizes and lengths, what is left, anything the lead must decide.
