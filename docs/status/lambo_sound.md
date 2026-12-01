# lambo_sound: the Lamborghini's V12, tyres and transformation sounds (Lambo finish round, role "sound")

Mon 2026-11-30, wave 1. Brief: `docs/briefs/lambo_finish/BASE.md`, `PLAN.md` (contracts 1 and 2), SPEC_LAMBO 5.1 / rule 42.
Owns: `SourceArt/car/sound/**`, `Tools/audio/*_car*`, `/Game/RobotJet/Car/Audio/**`, `/Game/RobotJet/Data/Car/DA_AudioCues_Car`,
`Tools/ue/content/set_car_cues.py`, and the new car-only `Tools/ue/content/import_audio_car.py`. No C++ written.

## Verdict
Built and checked by measurement; NOBODY HAS HEARD ANY OF IT. JC picks on the phone demo (G1s):
**`SourceArt/car/sound/demo/lambo_sound_demo.m4a`** (72.0 s, -16.1 LUFS, -1.1 dBTP, 1.74 MB). The engine is the riskiest sound
(see "The V12" below). In the game the car still sounds like v0 until the transforms agent builds the engine model and the new
event keys below (C++); what already changes now: DA_GameConfig_Car.AudioCues -> DA_AudioCues_Car, so the car's fold / lock /
unfold / crash cues are the car's, ignite_air and the jet engine loops are silent.

## Sources (Epidemic ids in `SourceArt/car/sound/epidemic/index.json`; the FLACs there are the committed sources)
- Epidemic Sound has NO V12, V10 or Lamborghini recording (searched: Lamborghini, V12, V10, supercar, Ferrari, Aston Martin, Audi R8,
  Jaguar, exotic sports car; the "Supercars" files are track pass-bys with Doppler, the "Powerful Engines, Los Angeles" files are
  unnamed revs). Its one complete steady-RPM set of a high-revving engine: the Mazda RX-8 Renesis "Onboard, Designed" takes 07-15
  (idle, 1k ... 8k RPM, dual mono, 8-10.5 s loops). Measured rotor rpm (harmonic-sum fit, 24 harmonics): 812, 968, 2326, 3095, 4277,
  5033, 6168, 6998, 7903 (steady: 1 s windows sd 0.08-1.14 %).
- Tyres: Epidemic "Brake, Car, Tire Squeal, Brake Skid" 01, 04, 05 (squeal loop), 06 (chirp). Gear shift: "Porsche 911 1970 Ext Gear
  Shift Multiple" (4 single clacks). Impacts: "Car Crash, Heavy 02 / 04", "Car Wreck, Slam Door", "Suspension, Car, Heavy Rattle",
  "Door, Car, Exterior, Hatchback Close 01" (JC's SFX Library copy). 19 sounds, 0 extra cost (JC's subscription).
- The jet's original-video cuts: the jet's processed layers (`SourceArt/audio/wav`, from `~/RobotUltraBlender/sfx_orig`: transform_2
  / 4 / 5 / 1, lock_1 / 3 / 4 / 5, the unfold and crash-unfold layers) pitched x1.08 for the smaller body; `sfx_orig` impact_1 / 3;
  the jet's spark scrape + spark drag. No ElevenLabs, no Higgsfield.
- LAYERED BUILDS (not on Epidemic): the V12 itself (from the RX-8, below); tyre roll (shaped noise: Epidemic's tyre recordings are
  gravel, snow, dirt or interior); the sub thumps under impacts; the rev limiter's fuel-cut bounce.

## The V12 (Tools/audio/engine_car.py)
A twin-rotor Wankel fires twice per shaft turn; a V12 six times per crank turn. An n-tap comb y(t) = (1/n) sum_k x(t + k/(n f1))
(f1 = the rotor's shaft frequency) keeps only the multiples of n x f1: n = 6 turns the take recorded at rpm R into the V12 firing
pattern AT THE SAME rpm R, with the take's own timbre; n = 4, 5, 8 fill the gaps (V12 rpm = 10 n f1). 12 % of the dry take (relative
to the comb output) keeps some grit; a high shelf from 300 Hz of clip(13 - 4.5 log2(rpm / 1000), 0, 13) dB (+13 at idle, 0 from
7300; continuous so neighbours match) and a 70 Hz high-pass under 1500 rpm, for phone speakers.
Applied circularly on a seamless loop (splice by best correlation, 60 ms cross-fade, start rotated to the quietest seam).

`SourceArt/car/sound/engine_bands.json` (contract 2): 12 bands; adjacent recorded rpms differ by <= x1.334 (< 1.18 / 0.85), so
823-9325 rpm is covered with every loop pitched only 0.85-1.18.

| key | recorded rpm | pitch track of the built loop | take (rotor rpm) | comb taps | s |
|---|---|---|---|---|---|
| car_idle | 968 | 968 | 1k (968) | 6 | 7.85 |
| car_e1291 | 1291 | 1290 | 1k (968) | 8 | 7.85 |
| car_e1551 | 1551 | 1550 | 2k (2326) | 4 | 10.44 |
| car_e1938 | 1938 | 1938 | 2k (2326) | 5 | 10.44 |
| car_low | 2326 | 2326 | 2k (2326) | 6 | 10.44 |
| car_e3095 | 3095 | 3102 | 3k (3095) | 6 | 7.94 |
| car_e3564 | 3564 | 3560 | 4k (4277) | 5 | 9.92 |
| car_mid | 4276 | 4296 | 4k (4277) | 6 | 9.92 |
| car_e5033 | 5032 | 5034 | 5k (5033) | 6 | 9.92 |
| car_e6168 | 6168 | 6185 | 6k (6168) | 6 | 8.44 |
| car_e6998 | 6998 | 6997 | 7k (6998) | 6 | 8.44 |
| car_high | 7904 | 7906 | 8k (7904) | 6 | 8.77 |
| car_limiter | 7904 | | car_high + 11.97 Hz fuel cuts (on 62 %, -14 dB cut, rpm sags 3 %) | | 8.77 |
| car_offload | 3500 (pitch ref.) | | the 2k take's dry burble, 40-700 Hz, 9 dB under the bands | | 10.44 |

Gear table in the same file (FRJCarParams defaults, DA_Car sets none): 7 gears, GearTop 25.8 / 38.1 / 50 / 61.5 / 72.7 / 85.1 / 100
m/s, up at 0.98, down at 0.55, idle 1,000, redline 8,500, VMax 97. With it the forward rpm never passes 8,350 (upshift) and is 8,275
at 97 m/s, so the limiter only plays in reverse at 8.3 m/s (or wherever C++ lets rpm reach 8,400: say so if a free-rev is added).

## The engine model I propose (transforms writes it in C++; the numbers are C++ defaults; Python mirror `engine_car.Model`)
Per frame in Drive (TickVehicleLoops), from FRJCarModel (Rpm, Gear, ShiftT, bReverse, speed) and the pedals Th, Br:
1. Drive = bReverse ? Br : Th. rpm target = Rpm; launch floor: (Gear == 1 or bReverse) and Drive > 0 -> max(Rpm, 1000 + 2800 x Drive).
2. rpmS += (target - rpmS)(1 - exp(-Dt / tau)), tau 0.05 s rising, 0.11 s falling (an upshift's drop is heard as a ~0.15 s fall).
3. Load L += (Lt - L)(1 - exp(-Dt / 0.05)), Lt = 0 while ShiftT > 0 (the 0.06 s shift cut = an off-load dip), else Drive.
4. Gain (dB): G_on = -3 + 3 x clamp(log2(rpmS / 1000) / log2(8.5), 0, 1); G_off = G_on - 9; G = G_off + (G_on - G_off) L; g = 10^(G/20).
5. Bands (ordered by rpm R_i): rpmS <= R_0 -> band 0 alone; >= R_last -> last alone; else between R_i and R_i+1: lo = max(R_i,
   0.85 R_i+1), hi = min(R_i+1, 1.18 R_i), x = clamp(ln(rpmS / lo) / ln(hi / lo), 0, 1), w_i = cos(x pi/2), w_i+1 = sin(x pi/2), all
   others 0. SetLoop(key_i, w_i g, clamp(rpmS / R_i, 0.85, 1.18)).
6. Limiter: want = rpmS >= RpmRed - 100 and Drive >= 0.9; lim moves to want at 1 / 0.05 s; car_high x sqrt(1 - lim); car_limiter
   volume sqrt(lim) g, pitch clamp(rpmS / 7903.5, 0.85, 1.18).
7. Throttle off = the bands at G_off AND low-passed: each band's UAudioComponent (Audio->LoopComps) SetLowPassFilterEnabled(true),
   SetLowPassFilterFrequency(1800 + 18200 L^2); plus car_offload volume (1 - L) x window(rpmS) x 10^(G_on/20), pitch clamp(rpmS /
   3500, 0.85, 1.18), window 0 below 2200, up to 1 at 2975, 1 to 4130, down to 0 at 5500, 0 above.
8. Loop gains are in the asset (FRJLoopCue.GainDb -8 dB on every engine loop: files at -16 LUFS -> -24 LUFS at volume 1).
9. Entering Drive (switch_t): the car loops fade in over 0.3 s; leaving it (unfold start): out over 0.4 s; parked pawn: none (rule 41).
10. gear_shift: PlayCue once per change of Gear (skip a second within 0.35 s: rule 42); PitchSpread gear_shift 0.04 is in the asset.
11. tyre_roll: volume clamp((v - 1.5) / 40, 0, 1)^1.5 while a wheel is on the ground (v m/s), pitch clamp(0.85 + 0.33 v / 97, 0.85,
    1.18). tyre_squeal: s = |Slip| deg; clamp((s - 8) / 20, 0, 1) x clamp(v / 10, 0, 1); wheelspin (Gear 1, Drive > 0.9, v < 6):
    max with 0.6 (1 - v / 6); one-pole 0.08 s; 0 airborne; pitch clamp(0.9 + 0.006 (s - 8), 0.85, 1.18) (squeal only while slip > 8
    deg or wheelspin: rules 38 / 42). Wind: the jet's air_rush (kept in the asset), volume clamp((v - 30) / 67, 0, 1)^2.
12. Doppler stays jet-only (5.1). Never call the jet loop keys for the car (they are silent in the asset anyway).

C++ defaults to copy (numbers from engine_bands.json; a packaged game cannot read SourceArt):

    // lambo_sound engine_bands.json: band key, recorded rpm (ascending); limiter / offload: key, rpm
    static const TPair<FName, float> CarEngineBands[] = { { FName("car_idle"), 968.1f }, { FName("car_e1291"), 1290.8f }, { FName("car_e1551"), 1550.6f }, { FName("car_e1938"), 1938.2f }, { FName("car_low"), 2325.9f }, { FName("car_e3095"), 3095.1f }, { FName("car_e3564"), 3563.8f }, { FName("car_mid"), 4276.5f }, { FName("car_e5033"), 5032.5f }, { FName("car_e6168"), 6168.3f }, { FName("car_e6998"), 6997.8f }, { FName("car_high"), 7903.5f } };
    // car_limiter 7903.5 rpm, car_offload 3500.0 rpm (window 2200 / 2975 / 4130 / 5500),
    // pitch 0.85-1.18, launch floor 3800, tau 0.05 / 0.11 s, load tau 0.05 s, gain idle -3 dB -> red 0 dB, off -9 dB, LPF 1800 Hz

## Events (`SourceArt/car/sound/cues_car.json`; M_max = 400 ms momentary max of the cue at its gains, `build_report_car.json`)
| key | what | trigger | M_max LUFS | TP dBTP |
|---|---|---|---|---|
| fold_ground / fold_air | jet transform_2 (air: transform_5) + ka-chunk detail x1.08 + car rattle (the jet's long fold body dropped: the car's fold is 0.65 s) | fold_start (unchanged) | -15.5 | -3.9 / -3.3 |
| lock_ground / lock_air | jet lock_3 (air: lock_1) + ring x1.08 + car body thunk | lock (unchanged) | -20.5 | -3.3 / -2.2 |
| ignite_ground | wheels down, glued: impact_1 + suspension thump + sub + tyre chirp + springs + V12 blip | ignite, when a fold clip has one at wheels down (r8B has none) | -16.0 | -1.1 |
| ignite_air, afterburner_ignite | SILENT (no layers) | | | |
| unfold | jet transform_1 + whoosh-clank + plateau x1.08 + rattle | unfold_start (unchanged) | -14.5 | -2.0 |
| unfold_lock | jet lock_4 + ring + servo x1.08 + light thunk | reach (the car's unfold clips have none) | -20.5 | -5.0 |
| crash_unfold / crash_impact | jet emergency unfold x1.08 / two car crashes (variants) | crash path (unchanged) | -16.5 / -14.0 | |
| car_fold_land NEW | the fold's touchdown, glued: impact + thump + slam + sub + sparks + chirp + debris + V12 blip (+0.12 s) | C++: first Drive touchdown <= 2.5 s after a fold's switch_t with no ignite_ground in that fold, volume 1, INSTEAD of landing_* | -15.1 | -1.1 |
| car_land_light / car_land / car_land_heavy NEW | Drive landings (thump, slam, chirp, springs; heavy + impact, sparks, debris) | C++: every other Drive touchdown, in place of landing_light / landing / landing_heavy at RJCarCharacter.cpp:1123 (same Kind, same volume) | -21.0 / -17.0 / -14.0 | <= -1.1 |
| car_wall_hit NEW | short car crash + thunk | C++: in place of wall_hit at RJCarCharacter.cpp:1005 | -16.5 | -1.7 |
| gear_shift NEW | 4 drivetrain thunks (variants) + a mechanical click (high-passed 1 kHz) + a 0.14 s V12 bark | C++: per gear change | -23.1 | -2.4 |
| tyre_chirp, car_blip NEW | chirp; the blip alone | optional | -21.0 / -16.0 | |
| char_switch NEW (lead, A5) | energy-burst whoosh, glued: the jet's servo whoosh x1.15 + swing air + servo whir up x1.2 + thin metal shimmer; 0.45 s, peak at 0.10 s (the middle of the 0.2 s dip), centroid 3.3 kHz, phone 83 % | the switch code at the press, from the CAR's asset in both directions (RJGameModeSwitch.cpp:298, scale 0.8 today) | -18.0 | -6.0 |
| deny NEW (lead) | soft negative clunk, glued: the jet's hydraulic tick x0.85 (4 ms fade-in) + servo winding down x0.85 + low-passed car body; 0.22 s, 44 ms rise, centroid 600 Hz | a refused switch (RJGameModeSwitch.cpp:292, scale 0.5 today) and the car's CanHopFold() false exit (SPEC 3.6 deny pip) | -22.0 | -6.2 |
Rule 42 order: car_land_heavy -14.0 > car_fold_land -15.1 > ignite_ground -16.0 > lock -20.5 (wheels-down loudest in its 0.3 s,
quieter than a ramp landing). Every cue's true peak <= -1.1 dBTP; every cue >= 41 % of its energy above 250 Hz. The skill's
sfx_probe.py phone_pct (300 Hz-7 kHz): every glued stack and engine band >= 29.5 % (idle 29.5, the lowest), except the off-load
burble (11.8 %, an undertone by design: the filtered bands carry the off-load sound on a phone).
Everything else (footsteps, punches, blaster, bullet_hit_metal, rolls, robot landings, guns, missiles, wind, city) is the jet's,
unchanged (42 / 42 unchanged events identical to the jet's asset).
For rule 42b (world / check): `build_report_car.json` `cue_loudness` holds all 63 event keys of DA_AudioCues_Car in the jet
report's format (19 car, 42 jet, 2 silent = None); level of a trigger = M_max_lufs + its cue_db (as the jet's rule 15). The
switch code's scales (char_switch 0.8, deny 0.5) put them at about -19.9 / -28 LUFS as heard; world may set 1.0 now that the
keys exist (the scales were for the ack_* fallbacks).

## Unreal (done: imports 10:45, 10:52, 11:09 (21 waves re-imported: the phone shelf, the new gear shift), 11:11 (0 re-imported),
11:18 (+ char_switch and deny: 2 waves, 63 events, content check PASS); set_car_cues 10:53, 10:55)
- `/Game/RobotJet/Car/Audio/Waves`: 57 SoundWaves (16 loops looping), 11.9 MB. The 11:11 run's prune reported the 5 old gear-shift
  waves deleted but the commandlet left the files: they had no referencer left (DA_AudioCues_Car and every other uasset
  searched), so I removed them with git rm. `/Game/RobotJet/Data/Car/DA_AudioCues_Car`: a duplicate
  of the jet's DA_AudioCues, every jet property re-copied on each run, then cues_car.json applied: 63 events (jet 53), 35 loops (jet 19).
- Content check (`Tools/ue/content/_out/import_audio_car.json`) PASS: no jet key missing; no slot references the jet's engine-ignition
  waves (SW_ignite_*, SW_afterburner_ignite_*) or a jet ENGINE loop wave; ignite_air 0 layers; the 8 contract-2 loops have sounds;
  jet_idle / jet_roar / jet_roar_bright / jet_afterburner (+ turbine_whine, whistle_*, jetbed_original, engine_sub) have Sound None.
  Kept on purpose: the jet's gun loops (jet_guns, jet_guns_distant: the car's guns are the jet's, A9) and missile_launch (its wave is
  named "...launch_ignition": a rocket motor; spec 5.1 keeps the missile keys). Lead's decision (Nov 30): kept; the no-ignition check
  covers the jet's ENGINE ignition waves (SW_ignite_*, SW_afterburner_ignite_*), not a missile's rocket motor.
- `set_car_cues.py`: DA_GameConfig_Car.AudioCues jet's DA_AudioCues -> DA_AudioCues_Car (pass); a second run: "unchanged: already
  DA_AudioCues_Car" (idempotent).
- Hidden headless game run `sound_cuelog` (null, -rjchar=car -rjspawn=Street -rjbot=street_folds -rjquit=30 -rjlog=sound_cuelog.csv,
  10:54, the built binary of that moment): the car loads DA_AudioCues_Car; the CSV `cues` column played footstep_hard x9,
  pushoff_ground + fold_ground (t 3.25), unfold (6.48), the Drive touchdown as `landing` (4.55) and Drive wall hits as `wall_hit`
  (the C++ still calls the jet keys there: item 1 below); no jet_* key anywhere (rule 42a). lock_ground did NOT fire: r8B's fold has
  its `lock` event at t = 1.0 = switch_t = the clip's end, so the clock never crosses it (transforms / check: rule 42 wants every
  lock to play its cue). The cue log (`_cues.csv`) holds only PlayCue cues; clip-event cues go to the CSV's cues / cue_db columns.

## Checks
- Loop seams (the skill's loop_seam_check.py, PCM WAV): all 16 loops PASS, seam jump <= 0.06x, level step <= 0.02 dB.
- Reproducible: a rebuild of the 14 engine loops into a scratch folder is bit-identical to the committed build (fixed dither seeds).
- Offline sweep (`engine_car.py sweep`, `checks/sweep_report.json`): the 0 -> 97 m/s launch through the car model (40.6 s, shifts at
  2.58 / 3.92 / 5.67 / 8.03 / 11.3 / 17.19 s): 3 cross-fades crossed away from a shift; a slow 900 -> 8500 rpm on-load ramp through all 11
  cross-fades: max dip 0.79 dB (limit 2; the launch: -0.32, no dip at all); pitch used 0.85-1.18. PASS.

## Phone demo (`SourceArt/car/sound/demo/`, `lambo_sound_demo.txt` lists every event)
| time | what |
|---|---|
| 0:00.6-0:06.6 | idle 1,000 rpm, two throttle blips (played +6 dB in the demo only, so a phone shows it; in the game the idle sits ~10 dB under full throttle) |
| 0:07.2-0:23.2 | launch from a standstill, full throttle, 1st -> 6th (shifts 0:09.8, 0:11.1, 0:12.9, 0:15.2, 0:18.5), wheelspin chirp + squeal |
| 0:23.6-0:28.6 | the same launch at 36-41 s: 7th gear to the 97 m/s cap |
| 0:28.6-0:37.2 | lift-off at 97 m/s (4 s coasting, filtered and quieter), then hard braking with 5 downshifts (0:35.0-0:37.1) |
| 0:38.0-0:42.8 | reverse at full pedal: the rpm hits 8,500, rev limiter from 0:40.4 |
| 0:43.6-0:49.0 | drift: 35 m/s, handbrake + full steer 2 s (slip to 25 deg), released on the throttle; squeal |
| 0:49.8-0:53.8 | ramp jump at 40 m/s, landing 0:51.7 (car_land_heavy) |
| 0:54.6-1:01.0 | fold: robot run (footsteps), press 0:56.2, take-off + fold_ground 0:56.5, lock 0:57.1, touchdown with sparks + V12 0:57.8, drives on |
| 1:01.8-1:06.3 | unfold: Drive at 15 m/s, press 1:03.3, unfold 1:03.4, the robot running (footsteps from 1:04.7) |
| 1:06.9-1:11.5 | car guns: a 2 s burst (P48 30 mm, 20 rounds/s) at 1:07.8 + tail, metal hits on a robot 40 m away |

## For the lead / transforms (open; the lead's decisions of Nov 30 in brackets)
1. transforms: the engine model above + the new keys car_fold_land, car_land_*, car_wall_hit, gear_shift (C++). Until then the car
   is silent in Drive (as v0) and its Drive landings play the robot's landing_* keys. [lead: the engine model goes to transforms]
2. The riskiest sound for JC's ear: the V12 (a rotary recording made into a V12 firing pattern; no real V12 exists on Epidemic). If he
   rejects it, SPEC 5.1's fallback is ElevenLabs loops (his OK + a credit cap; estimate 1,500-3,500 credits for every loop).
   Also unheard: the synthesized tyre roll, the off-load burble, the limiter bounce.
3. `Content/RobotJet/Data/Car/DA_GameConfig_Car.uasset` is modified by set_car_cues.py but owned by moves (contract 1: both scripts set
   AudioCues); I did not commit it. [lead: moves commits it]
4. The car's unfold clips have no `reach` event, so unfold_lock never fires; fold r8B has no `ignite`, so ignite_ground never fires
   (car_fold_land covers the touchdown); r8B's `lock` sits on the clip's last key (t = 1.0) and did not fire in the smoke run.
   [lead: the last-key lock and the missing reach go to transforms (C++, car-only); no data change from sound]
5. The rev limiter is reachable only in reverse with the current gear table. [lead: fine, as a real car]

## Re-run
    cd ~/RobotJetWorld
    # sources (only after a fresh download into <dir>/<key>/a.wav): /opt/homebrew/bin/python3 -P Tools/audio/ingest_epidemic_car.py <dir>
    /opt/homebrew/bin/python3 -P Tools/audio/engine_car.py build      # 12 bands + limiter + offload, engine_bands.json (~10 s)
    /opt/homebrew/bin/python3 -P Tools/audio/engine_car.py sweep      # sweep_report.json (+ checks/*.wav to listen)
    /opt/homebrew/bin/python3 -P Tools/audio/build_audio_car.py       # cues, tyres, shifts, cues_car.json, build_report_car.json (~15 s)
    /opt/homebrew/bin/python3 -P Tools/audio/build_demo_car.py        # demo/lambo_sound_demo.m4a (~25 s)
    Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/import_audio_car.py <tag>   # waves + DA_AudioCues_Car + content check
    Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/set_car_cues.py <tag>       # DA_GameConfig_Car.AudioCues (idempotent)
WAVs are gitignored (rebuilt by the scripts above; the jet's layers in SourceArt/audio/wav come from Tools/audio/build_audio.py).
Measure any file: `/opt/homebrew/bin/python3 -P Tools/audio/engine_probe_car.py <file> [--track]`.
