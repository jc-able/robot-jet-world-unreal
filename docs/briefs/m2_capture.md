# Brief: m2_capture (independent check of the fixed build on L_World + the capture video for JC)

READ ONLY for Source/, Config/, Content/ and other agents' tools. You write only `Tools/capture/` (your scripts) and
`~/RobotJetWorld/Saved/Capture/` (frames, logs, videos). Read `docs/SPEC.md` (section 0 = JC's words), `docs/build/cpp_interfaces.md`
(flags, scenarios, CSV columns), `SourceArt/world/test_starts.json`, `SourceArt/audio/cues.json` + `Tools/audio/` (build_demo.py).

## 1. Check (judge only against JC's words in SPEC 0 and SPEC 4's numbers)
Rendered runs on L_World through `Tools/ue/run_game.sh <tag> render -rjmap=/Game/RobotJet/Maps/L_World ...`: `film`, `mountain_pass`,
`forest_run`, `probe_kb`, and `landings` (where it has room). Contact sheets (<= 1600 px, <= 20 image Reads), `Tools/test/check_rules.py`
on the logs. Look for: the drone follow camera behind and slightly above; folds in stride with no slowdown; no nose-up before an
unfold; land and roll with forward momentum; natural physics (wall hits, falls, slopes); nothing appearing out of nowhere; dust/
smoke not covering the screen or turning black; exposure (dark asphalt like the film); horizon; stuck states.

## 2. Capture for JC (his phone; <= 30 MiB per file)
- Frames: `-rjshots=<dir> -rjshotevery=0.0333333` at 1920x1080 (add `-ResX=1920 -ResY=1080` after `render`; run_game's default is
  1280x720) with the deterministic fixed step (60 fps game, a shot every 2nd frame = 30 fps video). Two takes: (A) the `film`
  scenario (roof run -> dive -> flight -> unfold -> roll -> run -> level fold -> climb), (B) `mountain_pass` (low over the forest and
  through the canyon) or the best free-flight scenario available. Delete PNG frames once encoded (disk).
- Sound: the screenshots carry no audio. Build each take's soundtrack OFFLINE from its CSV (`cues` column: cue keys with times; mode,
  speed and throttle columns for the engine/wind loops) with cues.json and the WAVs (extend Tools/audio/build_demo.py's approach in
  your own Tools/capture/ script; never edit the audio agent's files): event layers at their delays and gains, loops pitched by
  throttle/speed, crossfaded by mode, mastered to about -16 LUFS / -1 dBTP.
- Encode with ffmpeg: H.264 (crf ~20, yuv420p, faststart) + AAC 192k, 1920x1080 30 fps; plus a phone copy <= 30 MiB
  (1280x720 if needed). Write `Saved/Capture/README.md` (what each take shows, its length, the soundtrack method, known gaps).

## Notes from the M3 look pass (read before capturing)
- `RJ_RES=1920x1080` windows are clamped by this display to 1440x1080 PNGs. Add UE's `-ForceRes` to the run arguments and CHECK the PNG
  size of the first frames; if it still clamps, capture at the largest true 16:9 size that fits (e.g. 1600x900) and say so. Never stretch
  4:3 frames to 16:9.
- The first ~10 s of a fresh -game run from the editor binary can be black while shaders compile (the look-ready fade times out): start
  each take after the picture is up (or run a short warm-up run first so the shader cache is filled), and trim black heads.
- The look changed (cool grade, robot fill/kick lights, rock, leaves, water, clouds off); judge the new look side by side with the film.

## Rules
Engine runs only through the helpers (lock + memgate, background, polled). Never pkill. Report findings with sheet paths and times,
and the video paths with sizes and durations. Default the check to pass=false if any of JC's rules visibly fails.
