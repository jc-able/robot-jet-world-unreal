# Brief: audio (game-ready cues and loops from the film's sounds)

Read first: `docs/SPEC.md` v2 sections 0, 6; `docs/INTERFACES.md` A, E (the fixed cue keys and the event mapping);
`docs/reference/world_sound.md` (sound findings and the game cue list with files, trims, delays and dB levels; it reproduces the
approved v5.3 mix). The reader's 9 proof-of-concept loops are in `SourceArt/audio/loops/` with `loops_report.json`.
Sources (read only): `~/RobotUltraBlender/sfx_orig/` (cuts from JC's original Seedance videos; README = picks),
`~/RobotUltraBlender/sfx/` (library sounds the film used), `~/RobotUltraBlender/sound/v5/orig_map.json`, the film's
`~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blender_ultra/build_sound.py` and `SOUND_BRIEF*.md`.

## Deliver
1. `Tools/audio/build_audio.py` -> `SourceArt/audio/wav/*.wav` (48 kHz, 16-bit PCM; mono one-shots unless stereo matters;
   pre-trimmed to the onset minus the film's pre-roll; peak <= -1 dBFS; short fades at every cut) and `SourceArt/audio/cues.json`
   with EVERY cue key of INTERFACES E (layers with delay / gain_db / pitch) and the loops. JC's rule (P37): every
   transformation cue (fold_ground, fold_air, lock_*, ignite_*, unfold, unfold_lock) leads with the ORIGINAL-video cut
   (orig_map picks); library sounds only as layers or beds. Acknowledgement cues (ack_fold, ack_unfold) short and clear
   (a servo/hydraulic tick from the originals if one fits); airbrake (a spool-down + air rush); landing_heavy bigger than
   landing; surface variants for footsteps (hard, soft, snow, water) and splash.
2. Loops: verify the 9 reader loops (seam click test, loudness) and add a robot idle hum, a walking servo layer, an air-rush
   loop (band-passed noise 1.5-8 kHz, synthesised), a low engine sub; each seamless, 4-20 s.
3. `SourceArt/audio/README.md`: cue key -> layers table, originals vs library files (licence note), durations, loudness.
4. A 40-60 s listening demo `SourceArt/audio/demo_sequence.wav` built from cues.json alone (run with footsteps 2.2/s, push-off,
   ack + fold + lock + ignition, engine loop rising, ack_unfold + airbrake + unfold + unfold_lock, landing, roll, get-up, run),
   mastered ~-16 LUFS / -1 dBTP; report loudness and peaks (nobody can listen).

## Rules
- ffmpeg / python only; no downloads, no paid calls. Write only your own paths. Structured report at the end.
