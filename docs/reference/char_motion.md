# char_motion

## Summary
I probed the frozen v5.3 master.blend headless four times (gated, factory startup) and compared the results with the build scripts. The character's motion can become game clips cleanly, with a few film-only hacks to remove.

1) Visibility. It is binary and set per stage. The ['fade'] property (CONSTANT keys on half frames, driving a Mix(Transparent) node) decides visibility. hide_render is 1–2 frames wider and only a render filter. Part scale carries nothing. Each window has exactly one fully opaque overlap frame per swap:
- W1: frames 77, 79, 81, 85
- W2: frames 445, 449, 451, 453
- W3: frames 536, 538, 540, 544

Bone scale 0/1 can reproduce this on the film's own frames. At game frame rates it needs ≥120 fps samples, or (better) a timing table or thresholded curves. The NoseBend needs a morph target. There is also a hidden 0.345 m snap of 126 stage-34 parts inside the frame before they disappear, which must be held.

2) Sizes and axes. The robot is 8.0 m tall (wing tips; head top 7.91 m), faces and runs toward −Y, up is +Z, and its left is +X. The jet is 8.26 m long and 7.71 m wide, nose −Y, level when RIG_WORLD rotation is 0. The jet's visible centroid is 1.18 m behind and 0.42 m below RIG_WORLD.

3) Body track. tracks.json 'body' is the area-weighted visible-surface centroid. My per-part recomputation matches it within 1.9 cm over all 623 frames. The build held this centroid on a constant-speed line through every leap, fold, fall, landing, roll and get-up (≤0.06 m off in folds and unfold, ≤0.10 m in the landing clip). So in-place clips should be anchored to a constant-speed carrier under the centroid, not to RIG_WORLD.

4) Clips.
- Run: the roof run (frames 1–62) repeats exactly every 24 frames (≤0.042°, 0.000 m). Loop = roof frames 1–25: 18.5 m stride, 1.0 s, 18.5 m/s.
- Street: the street run never settles into a loop. But street frame 522 matches roof frame 25 to within 0.12° and 5 mm, so it is the natural junction.
- Clips to export: run loop 1–25; level fold 522–546 (left foot); dive fold 61–87 (right foot); jet pose (one frame); unfold and fall 445–464; landing, roll and get-up 465–522, which runs straight back into the run loop.

5) Tripo run. It came from rig v2.5 plus preset:run (25 + 10 credits) and is applied by ultra_motion._run_upper_gait (upper body only; the legs are our own planted IK). The same rig task can take preset:idle, preset:walk and preset:jump at 10 credits each. Nothing paid was run.

6) Game hazards. Everything is tied to flat ground and fixed speeds (18.5 and 20.5 m/s). There are one-frame snaps in the film at take-off, at the end of the descent, and at the roll-to-get-up hand-off. The fall and touchdown were solved to land exactly on frame 465. No camera-dependent tricks touch the robot.

No Unreal test project was created. My folder is 3.1 MB.

## Findings
### Q1 visibility: what fade, hide_render and scale do
['fade'] is the real switch. It is an object property read by a FADE_MIX node (Mix of a Transparent BSDF at 0 and the original surface at 1) added to every stage material, with render method DITHERED. It is keyed CONSTANT 1 at meet−0.5 and 0 at meet+0.5 (FADE = 0.5), so there are no partial dissolves. A hidden part is fully transparent and casts no shadow in Cycles.

hide_render is keyed CONSTANT on whole frames, at floor(on) and ceil(off)+1. It is 1–2 frames wider than fade, so it only removes hidden stages from the render and never decides a rendered frame.

scale is keyed with every correction key but always equals the part's chain_mw scale, so it carries nothing. location and rotation_quaternion carry the meet-in-the-middle moves, which are rigid. All parts of a stage share one identical fade/hide key set, so visibility is per stage, not per part.

*Evidence:* ultra_lib.py:38 (FADE = 0.5), 208-229 (visibility_intervals), 232-247 (FADE_MIX / Transparent / DITHERED), 264-282 (key_visibility), 285-315 (key_part_corrections; edge holds at line 303).
probe1: exactly 1 distinct fade+hide key set per stage (169 / 117 / 134 / 127 / 123 parts). Scale keys deviate from the chain_mw scale by at most 6e-8 across 2,010 scale curves.
blockout/chain/v4/meet_corrections.json: every one of the 1,060 A_out/B_in matrices has det 1.0 and singular values 1.0.

### Q1 stage swaps per window (whole film frames)
W1 (fold), t0 73.24, meetings at 77.24 / 79.24 / 81.24 / 85.24:
- robot ≤77, #41 77–79, #42 79–81, #34 81–85, jet ≥85
- overlap frames 77, 79, 81, 85 (both meshes fully opaque)
- solo frames: #41 78, #42 80, #34 82–84, jet from 86

W2 (unfold, chain reversed), t0 445, meetings at 445 / 449 / 451 / 453:
- jet ≤445, #34 445–449, #42 449–451, #41 451–453, robot ≥453
- overlaps 445, 449, 451, 453; robot solo from 454

W3 (fold again), t0 532.24:
- robot ≤536, #41 536–538, #42 538–540, #34 540–544, jet ≥544
- overlaps 536, 538, 540, 544; jet solo from 545

Exact fade edges:
- W1: robot off 77.74; #41 76.74–79.74; #42 78.74–81.74; #34 80.74–85.74; jet on 84.74
- W2: jet off 445.5; #34 444.5–449.5; #42 448.5–451.5; #41 450.5–453.5; robot on 452.5
- W3: robot off 536.74; #41 535.74–538.74; #42 537.74–540.74; #34 539.74–544.74; jet on 543.74

*Evidence:* probe1 fade key lists, e.g. Robot_Seg: [1.0:1, 77.74:0, 452.5:1, 536.74:0]; Jet_Seg: [1.0:0, 84.74:1, 445.5:0, 543.74:1].
an1.txt 'vis' column per frame.
Identical to visibility_intervals() with plan_timing TK {43:13, 41:41, 42:51, 34:65, 32:85} and MEET {37, 49, 61, 85}.

### Q1 can visibility be bone scale 0/1?
Yes on the film's own frames, but not naively at game frame rates.

Why it works: visibility is binary and set per stage. The part scale channel is otherwise constant (scale 0 can be added without touching any real motion). A scale-0 part collapses to a point and casts no shadow, which equals the film's Transparent fade.

Caveats:
- (a) Unreal samples bone tracks evenly and blends linearly between samples. A 1→0 step becomes a shrink over one sample: 42 ms at 24 fps, which is visible at 60 fps. Sample at ≥120 fps, and put each part bone at the part's own centroid so any residual shrink happens in place rather than sliding toward a distant group pivot.
- (b) Blender's FBX exporter writes every key as LINEAR, so a constant step cannot survive as a step anyway.
- (c) Cleaner option: drive the 5 stage toggles from the exact timing table, or from thresholded curves (keys on whole frames, threshold 0.5 → the switch lands on the half frame, at most 0.24 frame early). Apply them with ShowMaterialSection, since each stage has its own materials, or with 5 leader-pose mesh components.
- (d) NoseBend is a deformation and cannot be a rigid bone (see the NoseBend finding).

*Evidence:* probe1 visibility and scale results above.
Blender 5.2 io_scene_fbx/export_fbx_bin.py:2105-2106: keyattr flag 1<<2 (= FBX linear) for all keys.
UE 5.9 Interchange FbxAnimation.cpp:151-153 does map constant keys if they exist.
UE 5.9 BaseEngine.ini:3717 MaxSkinBones=(Default=65536, Mobile 256): about 690 bones is fine on desktop.

### Q1 NoseBend
R_001 (robot nose shell) carries a SIMPLE_DEFORM 'NoseBend' (BEND, axis Z, origin RIG_NOSE_BEND under CANOPY).

Angle keys (Bezier): 0 at 73.24 → −40° at 76.573; held until 453.667 → 0 at 457; 0 at 532.24 → −40° at 535.573, then held.

It is only seen while the robot stage is visible: W1 frames 74–77, W2 453–457, W3 533–536. Unreal needs a morph target (the −40° shape baked in the bind pose, weight = angle/−40).

*Evidence:* probe1 modifiers / nose_bend_keys; probe2 nosebend_interp ['BEZIER']; ultra_lib.py:318-332.

### Q1/Q6 hidden sub-frame snap at the 34>32 meeting
key_part_corrections puts an A_out correction key at the meeting and a base-pose hold 0.01 frame later (t0+12.01), or 0.01 frame before in the reversed window. At the #34→jet meeting, 126 of the 127 stage-34 parts therefore jump up to 0.345 m relative to their group within 0.02 frame.

#34 is still visible for another 0.5 frame: W1 85.245 → hidden at 85.74; W3 544.245 → 544.74; W2 parts appear at 444.5 in the base pose and snap at 445.0.

On the film's whole frames it is never seen (frame 85 is corrected, frame 86 has #34 hidden). A game sampling between frames would show it. The robot, #41, #42 and the jet have no such snap.

*Evidence:* probe4: 'W1 34>32 edge' 34: [0.345 m, S34_112, 126 parts]; 'W2 edge 444.99->445.0' 0.345 m; 'W3 34>32 edge' 0.345 m; all other stages 0.0.
probe1 part key times for stage 34: [..., 85.24, 85.25, ...], [444.99, 445.0, ...], [544.24, 544.25].
ultra_lib.py:303.

### Q2 sizes and axes
Robot (natural form = rest pose; poses['43'] is the identity):
- 8.00 m tall (soles z −4.0 m to wing tips +4.0 m relative to RIG_WORLD; the top is wing part R_173); head top 7.91 m
- 4.84 m wide (x), 2.74 m deep (y)
- joint heights above the soles: shoulders 6.37, TORSO pivot 4.80, hips 4.64, hands 4.65, knees 3.20, ankles 0.80 m

Robot while running:
- RIG_WORLD origin 3.29–3.50 m above the ground
- visible centroid 4.23–4.46 m above the ground, 0.36 m ahead of and 0.95 m above RIG_WORLD
- top ≈ centroid + 3.35 m (about 7.6–7.8 m); limbs reach ≤3.33 m horizontally from the centroid

Jet (stage 32 natural form = the held jet pose):
- length 8.26 m (nose y −4.22, tail +4.04)
- span 7.71 m (wing tips x ±3.85 at y +2.80, z −0.57)
- height 2.54 m (z −1.20..+1.34, fin top at y +3.14)
- visible centroid at (−0.01, +1.18, −0.42) m from RIG_WORLD, so the nose is 5.39 m ahead of it and the tail 2.87 m behind
- TORSO local in jet pose: +28.18° pitch, at (0, +1.69, −1.73) m

Axes:
- forward −Y; the robot runs toward −Y; up +Z; robot's left +X
- RIG_WORLD Euler 'YXZ' = Rz(yaw)·Rx(pitch)·Ry(roll); +pitch tips the top/nose forward-down
- the jet is level at pitch 0 with its nose at −Y, so robot and jet share one forward axis
- metres (unit scale 1.0), 24 fps; chain units × 8 = metres (RIG_WORLD scale 8)

*Evidence:* probe1 natural_sizes_m (43: extent [4.837, 2.74, 8.0]; 32: extent [7.706, 8.255, 2.536], min_y_point y −4.216, wingtips ±3.85); probe2 pivot heights, group z ranges, extents_rel_centroid (run rmax_xy 3.33, zmax 3.35); an3 offsets.
ultra_lib.py:6-8, 16, 128.

### Q3 body track
tracks.json 'body' is, per frame, the area-weighted visible-surface centroid of the parts on screen:
- centroid_data: area and centroid per (stage, group), computed in the group frame from chain_mw
- stage_weights: a stage counts 1 while on ≤ f < off, so both meshes count on overlap frames
- centroid: weighted sum through the evaluated empties after the keys are written
- it ignores the part corrections and the nose bend

The motion solvers (com_off) and the COM_LOOP closing pass (v5.3: 113 frames moved, worst 0.126 m) placed RIG_WORLD around this point. So the centroid moves smoothly and RIG_WORLD absorbs the mesh swaps.

*Evidence:* build_ultra.py:1168-1175 and 1249-1250 (BODY), 1140-1162 (COM_LOOP); ultra_lib.py:424-477.
My exact per-part recomputation (probe1, actual part matrices plus fade/hide keys) vs tracks.json body: max 0.019 m (frame 535), mean 0.005 m over 623 frames.

### Q3 constant-speed evidence for in-place clips
Visible centroid vs a constant-speed line along −Y:
- dive fold (frames 61–87, 18.5 m/s): ≤0.038 m off
- level fold (frames 522–546, 20.5 m/s): ≤0.060 m (the last frame is pushed by thrust)
- unfold and fall (frames 445–465, 20.5 m/s): ≤0.008 m
- landing, roll and get-up (frames 465–522, 20.5 m/s): ≤0.10 m
- run loop: a surge of 0..+0.17 m, with sway ±0.22 m and bob 4.23–4.46 m

RIG_WORLD itself is not steady relative to the centroid. It slides from (+0.08, +0.40, −0.91) to (+0.01, −1.18, +0.41) m across the level fold, and to (−0.11..+0.15, −0.38..+0.56, −1.42..−0.22) m in the roll. So anchor clips to the centroid line, not to RIG_WORLD.

*Evidence:* an3.txt per-clip 'centroid y residual vs line' and 'RIG_WORLD - centroid' rows; best-fit speeds 18.506 / 20.516 / 20.501 / 20.492 m/s.

### Q4a run loop
The roof run (frames 1–62) is perfectly periodic with a 24-frame cycle. Every pair (f, f+24) for f = 1..38 differs by ≤0.042° (rounding) and 0.000 m in pose. RIG_WORLD and the centroid advance exactly −18.5 m in Y with no x/z change. Frame 63 onward is the push-off.

Loop = roof frames 1–25 (25 keys, 1.000 s; 25 ≡ 1):
- stride (cycle) 18.5 m = 2 steps of 9.25 m; 18.5 m/s; 2 steps/s
- stance 6 frames, flight 6 frames per step; feet land at x ±0.81 m
- loop-local footfalls: L touchdown frame 2, R touchdown frame 14
- RIG_WORLD rotation is exactly 0
- TORSO world attitude: pitch 5.7–11.8°, roll ±9.4°, yaw ±18.8° (lean 10° plus the Tripo turn)
- the street run has no loop (next finding)

*Evidence:* an2 'roof' output (all 38 pairs ang ≤0.042°, pos 0.0, world_d [0, −18.5, 0]); events.json footsteps 3 L / 15 R / 27 L / 39 R / 51 L / 63 R at x ±0.8128, 9.25 m apart; probe1 feet_zmin (L planted 3–8, R 15–20); build_ultra.py:105 (18.5 m/s, STEP_T 0.50, T_C 0.22).

### Q4a street run vs roof
The street run (frames 482–524) is not steady. Get-up steps land at 482 L, 490 R, 500 L (8 and 10 frames apart); the only regular step is 512 R, and the push-off starts at 524 L. Comparing f with f+24: 482→506 168°, 488→512 79°, 500→524 24°.

Against the roof run at the same phase, street 512–523 differs from roof 15–26 by up to 8.2° / 0.32 m at the 512 touchdown (street gait 20.5 m/s, 10.25 m steps). At street 522 vs roof 25 (≡ 1) the difference is only 0.116° / 5 mm, with the street hip 0.12 m lower relative to its ground.

So frame 522 is the junction between the run loop's frame 0 and both the landing clip's end and the level fold's start.

*Evidence:* an2 'street' output: (25, 522) ang 0.116° pos 0.0053 m, world_d z −240.12 (ground 240 vs 0); (15, 512) 8.154°; (27, 524) 6.582°.
build_ultra.py:667-674 (get-up steps 8, 10, then 12 frames), 1028-1035 (K2 = 1 → push at 524).

### Q4b fold in stride, roof W1 (dive) and street W3 (level)
Roof W1, right-foot push (dive variant), frames 61–87, 1.083 s, 18.5 m/s:
- 61–62 are identical to the run loop (enter at loop frame 12)
- R touchdown 63, take-off 69.24 (vz 6.2 m/s), W1 73.24, robot last visible 77, jet first 85, ignition 86.24
- centroid height 4.40 → 4.20 (push stance) → 4.85 (take-off) → apex 6.75 (frame 84) → 6.63
- RIG_WORLD pitch 0 → 20.19° at frame 70 (a one-frame step; the torso's world pitch jumps +17.5°, then −8°, −6°) → 70.27° at 87 (head-first dive)

Street W3, left-foot push (level variant), frames 522–546, 1.0 s, 20.5 m/s:
- L touchdown 524, take-off 530.24 (vz 4.5 m/s), W3 532.24, robot last 536, jet first 544, jet only 545, ignition 543.24
- centroid 4.27 → 4.06 → 4.52 (take-off) → apex 5.54 (541) → 5.42 (545)
- RIG_WORLD pitch 0 → 7.92° at 531 (one-frame step, torso +7.2°) → 0.18° at 545, so the jet ends level

The chain alone turns the upright robot into a level jet when RIG_WORLD pitch is 0; RIG_WORLD's extra pitch exists only for the roof dive.

*Evidence:* an1.txt rows 61–100 and 522–546; an3 'B1' and 'B2' blocks (torso step 17.5° at 70, 7.2° at 531); build_ultra.py:171-177, 230 (pitch_dive0 = 20), 240, 1038-1043, 1081; timeline.json TL.

### Q4c jet held pose
After each fold the group empties hold LOC['32'] (the key at W+12.5): frames 86–444 and 545–623. The pose is constant within 0.13° (frames 90, 200 and 600 compared), with only stage 32 visible. There is no limb or control-surface animation in flight; all flight attitude is RIG_WORLD.

In the film, pitch ran from +84° (dive) to −22° (climb) and roll up to ±15°. Afterburners are separate FX objects parented to RIG_WORLD (not to bones). Nozzle roots relative to RIG_WORLD:
- C (0.006, 3.968, −0.352) m
- L (0.482, 3.925, −0.472) m
- R (−0.482, 3.928, −0.294) m

*Evidence:* an3 tail: 'max local rot diff 200 vs 600: 0.1331 deg'; jet TORSO local quat [0.9699, 0.2435, 0, 0]; probe2 burners; build_ultra.py:214, 1065.

### Q4d unfold, landing, roll, get-up
Unfold and fall, frames 445–464 (+465), 20.5 m/s, RIG_WORLD rotation 0 throughout:
- swaps: jet ≤445, #34 445–449, #42 449–451, #41 451–453, robot ≥453
- limbs ease 50% into a running reach over 451–457; the fall pose (458–464) is the reach: right leg forward under the body, left leg trailing, arms counter-swinging
- centroid height 8.00 → 4.90 m (lift fades during the window, then free fall; vz −1.5 → −7.4 m/s)
- TORSO pitch 28° (jet) → 0 (457) → 7° (464)

Landing, roll and get-up, frames 465–522, 2.375 s, 20.5 m/s:
- right-foot in-stride stance 465–470 (lean 7 → 44°, right hand reaching)
- dive roll 471–481, all on TORSO: a full 360° forward pitch, ramped 60° tilt, ±6° yaw, up to 30.8°/frame; contacts: right hand 475–476, shoulder 477, right wing 478–479
- get-up: left plant 482 (crouch), right 490, left 500, right 512 (regular), flight 518–523; ends at 522 ≡ run loop frame 0
- RIG_WORLD stays upright (eul 0)
- centroid height 4.90 → 1.92 (480) → 4.27; centroid x swings to +0.83 m (diagonal roll)

*Evidence:* an1.txt rows 445–524; an3 'D' and 'E' blocks; events.json (landing 465 R vz −7.43, hand_down 475, shoulder 477, roll 470–481, getup 482, footsteps 490 / 500 / 512); build_ultra.py:339-427, 429-467, 470-650 (fold() 621-627 puts the roll on TORSO), 652-991.

### Q4e other reusable pieces
- Running take-off without a fold: frames 522–532 (street) or 61–73 (roof). Leap poses 531–532 and 70–73 could feed a run-jump that lands through the fall hold (464) into the landing clip.
- Fall hold: frame 464 (the reach).
- Landing stance 465–470 and roll 471–481, if split from the get-up.
- Hand-authored key poses in build_ultra.py: STRIDE_REACH, STANCE_END, TUCK, GETUP, LEAP_TRAIL/LEAP_DRIVE.
- Brake/descent, cruise weave and climb are RIG_WORLD-only, i.e. actor-level flight behaviour.
- The film has no idle, walk, start, stop or turn clip.

*Evidence:* build_ultra.py:186-205, 345-349, 437-441, 478-489, 1047-1056.

### Q4 RIG_WORLD and TORSO roles, and mapping to the actor
RIG_WORLD rotation is exactly 0 in the run, the push-offs, the unfold and fall, the landing, the roll and the get-up. It is non-zero only in:
- the dive fold (0 → 70° pitch)
- the level fold (a 7.9° lean that returns to 0)
- flight

Whole-body roll motion lives on TORSO, so the robot actor never needs pitch or roll. The actor's yaw is the heading.

Flight attitude belongs to the jet actor and turns about the visible centroid. The film's convention is +pitch = nose down, which is the opposite of Unreal's sign.

*Evidence:* an1.txt world eul column (0.00 on all robot frames); build_ultra.py:621-627, 1081; flight 230-275.

### Q5 Tripo run: how it was made and applied
Made 2026-11-26 by a sub-agent in ~/RobotUltraBlender/tripo_run:
- exported the rest-pose robot as GLB facing glTF +X with soles on the ground (+Z front was 'riggable: false' in free checks)
- tripo anim check (free)
- tripo anim rig ... --rig-type biped --out-format glb (rig v2.5-20260210, 78 bones, 25 credits, task 91578ad7-...)
- tripo anim retarget <rig task> --animation preset:run --out-format glb (root motion, 38 keys at 30 fps, 10 credits, task a526a20d-...)
- extract_clip.py and analyze_run.py → gait_run.json, whose gait_table_48 (phase 0 = left touchdown) averages the partial cycles and loops cleanly
- blender_ultra/tripo_gait_run.json is that table's subset (identical values)

Applied by ultra_motion._run_upper_gait:
- loaded by load_gait() from build_ultra.py:47
- chosen by run_upper because GAIT is loaded and CHEST is off (no waist_split.json in blender_ultra)
- TORSO gets the preset CHEST's world yaw ×0.8 / roll ×0.5 / pitch ×0.3 (mean-subtracted), about ±18.6° yaw
- upper arms: preset locals, back half at 0.7, forward half at 0.42 capped at 28° (v5.3)
- forearms: 50% toward a fixed elbow (−88° back / −70° forward); hands fixed; head kept level; wings bounce
- legs stay ours (planted IK)
- played on the film's own 1.0 s phase, not Tripo's 0.638 s period
- used by run_segment (1–62, 482–523) and pushoff (63–69, 524–530; turn eased to 40%)

Credits: 25 + 10 = 35, balance 1,190 → 1,155 (9 rig checks free).

*Evidence:* ~/RobotUltraBlender/tripo_run/README.md ('What was bought', 'Reproduce'); tripo/tasks.json; ultra_motion.py:312-327, 347-352, 392-441; build_ultra.py:47; DEVLOG.md:16 ('Chapter 14: Tripo 35 credits (rig v2.5 25 + preset:run 10; balance 1,190 → 1,155)'); DECISIONS.md D140, D142; first table samples equal (CHEST yaw 17.34, 15.99, 14.64, 13.58).

### Q5 other Tripo presets (nothing paid was run)
Presets available on the existing v2.5 rig task: idle, walk, run, dive, climb, jump, slash, shoot, hurt, fall, turn. One retarget call takes up to 5 presets, billed per animation (10 credits each per the run's record). Rig v1.0 has 90+ preset:biped:* clips but needs a new rig (25 credits).

Exact steps:
1. tripo balance (free)
2. tripo anim retarget 91578ad7-b974-4303-a211-b6509d26a8cf --animation preset:idle preset:walk preset:jump --out-format glb --json --yes -o <dir> (add --animate-in-place for the idle; keep root motion on the walk to measure stride)
3. if the rig task has expired, re-rig with tripo anim rig export/robot_rest_rigin_faceX_ground.glb --rig-type biped --out-format glb (+25)
4. extract_clip.py <glb> clip.npz 30, then the analysis

Applying them the same way works for the upper body only. Pure FK of Tripo's legs on our pivots sinks the soles 0.71 m and slides them 0.3–0.4 m per stance, because the joints sit 0.17–0.44 m away from ours. Tripo clips are human-timed: Froude-scale time ×2.11 for 8 m.

Idle: feet planted at the rest stance with our IK. Walk: needs new root code, since run_segment assumes a flight phase (t_f = step_T − t_c > 0) and sprint swing knots.

*Evidence:* tripo anim retarget --help ('--animation <name...> ≤5, billed per animation', '--animate-in-place'); tripo docs --topic commands/process lines 66-81 (presets per rig version); tasks.json note ('re-download with: tripo task get <task_id> --download -o <dir>'); README FK check and Froude numbers; ultra_motion.py:456-458, 542-543.

### Q6 frame-specific snaps baked in the film
Largest one-frame jumps (all in the approved film):
- W1 take-off 69→70: RIG_WORLD pitch 0 → 20.19° (the leap starts at pitch_dive0 = 20 while the push-off frames were written at 0); torso world pitch +17.5°
- W3 take-off 530→531: 0 → 7.92°
- descent end 444→445: jet pitch 4.14° → 0, because dz is a forward difference clamped at u = 1
- roll → get-up hand-off 481→482: FOOT_R 88.5°, FOOT_L 65.4°, THIGH_R 40.2° in one frame
- the 0.345 m stage-34 snap (separate finding)

For scale: ordinary run frames already reach 41°/frame on the shin at touchdown.

*Evidence:* an1.txt (world eul 0 → 20.19 at 70; 0 → 7.92 at 531; 4.14 → 0.00 at 445); build_ultra.py:166, 230, 240, 321, 324, 1081; per-frame local-rotation ranking (FOOT_R 88.5 at 481→482, FOOT_L 65.4); timeline.json ik_clamps 27 (roof f63 stance 1.01, street f485 swing 0.25).

### Q6 world-contact dependencies
Ground contact is solved against fixed flat planes and fixed speeds:
- run feet are planted at absolute world soles, and the root is shifted along Y by the toe-pin residual (periodic, so it survives an in-place export at constant speed)
- roof at z 240, street at z 0
- the landing was solved so the right sole touches z = 0 exactly at frame 465 (the sub-frame error is spread over the fall as a w² z ramp)
- the roll's contact solver holds the lowest point on z = 0 every frame (sink ≤3 cm)
- the get-up has per-frame hip trims, hip lifts and knee-pole easing for this exact take
- speeds are 18.5 m/s (roof) and 20.5 m/s (street); the run has no yaw at all

No camera-dependent tricks touch the robot. render_frames.py only deletes FX haze, hides EEVEE plumes and hides cars near low cameras. Cameras aim at a smoothed centroid (x averaged ±8 frames over 459–498).

*Evidence:* ultra_motion.py:587-610; build_ultra.py:375-416, 596-602, 716-728, 901-937, 1193-1198; render_frames.py:16-62.

### Sample rate needed (measured)
Error of Unreal-style per-bone linear blending between samples vs Blender's true sub-frame motion (max visible-vertex error):
- run: 24 fps 0.24 m (foot at touchdown), 48 fps 0.08, 72 fps 0.04, 120 fps 0.016
- roll: 0.25 / 0.20 / 0.11 / 0.047
- fold/unfold windows: 0.23–0.32 / 0.20–0.29 / 0.17 / 0.17; the 0.17 floor is the stage-34 snap

The windows hold 2–4 chain keys per frame (RIG_TORSO has 253 keys, from 1/6-frame-spaced ones in the windows to one per frame elsewhere). RIG_WORLD has 623 keys. All are Bezier AUTO_CLAMPED.

*Evidence:* probe3.json (h = 1, 0.5, 1/3, 0.2 frames); probe2 torso_key_times_windows (W1 39, W2 45, W3 38 keys); probe1 rig fcurve summary.

### Film flight numbers (for arcade jet tuning)
- dive: thrust 18 m/s² along the nose, pull-out ramping to 6 g below 150 m, levelling near 40 m
- cruise: 72–79 m/s with a ±0.3 g weave (70-frame period, roll ±15°)
- brake: 76.1 → 20.5 m/s over 4 s (trapezoid, ≤1.5 g, nose on the path), then a 0.75 s glide at 20.5 m/s
- unfold: centroid 8 m up
- street climb: thrust 28 m/s², 18° climb

*Evidence:* build_ultra.py:230-275, 283-332, 1077-1097; events.json brake speed 76.1; an1.txt flight rows.

## Recommendations
- **Bind pose**: Bind on the rest rig, in metres.
- RIG_WORLD: at the origin, rotation 0, its ×8 baked into bone translations and vertices (all bone scales 1).
- Root bone: add one at the soles, 4.0 m below RIG_WORLD, as the skeleton root. RIG_WORLD becomes the 'body' bone under it.
- 17 group bones: at the rig.json pivots ×8 (e.g. TORSO (0, −0.16, 0.80) m), identity rotations. This is the robot's modelled pose and the pose Tripo rigged (poses['43'] is the identity).
- Part meshes: bake every part at its evaluated world matrix under that rest rig. Robot parts come out in natural form; the other stages sit 'un-posed' (G_rest·Ew_s⁻¹·chain_mw) and look right exactly when visible.
- Part bones: one per part (670), child of its group, head at the part's own area centroid, identity orientation.
- NoseBend: no bone for RIG_NOSE_BEND; bake the −40° bend as a morph target on R_001.
- Facing: keep the robot facing Blender −Y, like Unreal's mannequin, so the mesh component gets −90° yaw (verify on the first import). (why: This reproduces Blender's per-stage parent-inverse binding exactly with one skeleton. Group bones translate in the chain (TORSO moves 1.85 m back and 2.53 m down in the jet pose), so keep translation tracks and do not build a ragdoll physics asset from this rig. Part-centroid pivots keep any residual scale blend in place.)
- **Visibility in Unreal**: Drive 5 stage toggles from exact data instead of 24-fps bone-scale keys:
- a per-clip table of stage on/off times in clip seconds (W1/W2/W3 edges above), or
- per-stage curves keyed on whole frames and thresholded at 0.5

Apply them with ShowMaterialSection (each stage has its own materials: robot 8, the others 1 each) or with 5 leader-pose mesh components. If part-bone scale is preferred so the asset is self-contained, sample at ≥120 fps. (why: Visibility is binary and per stage. Blender's FBX exporter writes linear keys, so scale steps become visible shrinks. A threshold or table gives a hard switch with the one-frame overlap preserved at any frame rate.)
- **Root motion / in-place rule**: For each clip, the root bone is a carrier: the ground point under the visible centroid moving at constant speed v along −Y.
- carrier(t) = (x_C(t0), y_C(t0) − v·(t − t0), ground)
- v = 18.5 m/s for roof clips, 20.5 m/s for street clips
- the body bone = RIG_WORLD expressed relative to the carrier

The visible centre then stays over the actor origin: within 0.06 m in folds and unfold, 0.10 m in the landing clip, and a 0–0.17 m surge in the run. Lateral sway and the roll's swing stay in the clip.

The game moves the actor at its own constant speed. For ground clips (run loop, landing clip) set play rate = v_game / v_clip so the feet stay planted.

Vertical:
- ground phases keep z relative to the ground in the body bone
- air phases (after take-off 69.24 / 530.24, and during the unfold and fall) either keep the clip's arc (fixed-height version) or hand z_C(t) to the game's physics (take-off vz 6.2 / 4.5 m/s, g 9.81) (why: The build made the centroid, not RIG_WORLD, move at constant speed. RIG_WORLD slides up to 1.6 m against it in the folds and roll.)
- **Run speed policy**: Use 20.5 m/s for the robot in the game and play the run loop at rate 1.108. (why: The level fold and the landing clip were built at 20.5 m/s. The loop's stride and cadence scale together, so feet stay planted at any rate. A single speed avoids a 2 m/s step at every transition.)
- **Clips to export (film frames, inclusive) and loop points**: 1. RUN_Loop: roof frames 1–25, looping (frame 25 ≡ 1). L footfall at loop frame 2, R at 14.
2. FOLD_Level: street frames 522–546 (left foot). Enter from loop frame 0.
3. FOLD_Dive: roof frames 61–87 (right foot). Enter from loop frame 12; this match is exact.
4. JET_Pose: frame 300, one frame, stage 32 only.
5. UNFOLD_Fall: frames 445–464, then hold frame 464.
6. LAND_Roll_GetUp: frames 465–522. Exits to loop frame 0 with a 2–3-frame blend (0.12°, 5 mm, plus a 0.12 m hip offset), or chains straight into FOLD_Level, since both meet at 522.

Notifies:
- FOLD_Level: push touchdown +2, take-off +8.24, fold sound +9.24, lock +20.24, ignition +21.24
- FOLD_Dive: +2, +8.24, +11.24, lock +24.24, ignition +25.24
- UNFOLD_Fall: unfold sound on entry, lock +12, tuck +13, reach +16
- LAND_Roll_GetUp: impact 0, hand +10, shoulder +12, roll +5..+16, plants +17 / +25 / +35 / +47

Original sounds are in ~/RobotUltraBlender/sfx_orig, mapped by sound/v5/orig_map.json. (why: These cover every requested transition, use the only frame-exact junctions in the film (522 ≈ loop frame 0; 61 = loop frame 12), and keep JC's in-stride rule. With the dive variant allowed, the wait for a footfall is at most half a cycle.)
- **Sample rate and pre-export fixes (game clips only; the film stays untouched)**: Bake all clips at 120 fps, or at least 72.

Before baking:
- (a) Hold stage 34's A_out correction from the 34>32 meeting until #34 hides (and from #34's appearance at 444.5 in W2) instead of the 0.01-frame edge holds.
- (b) Ease the take-off pitch steps (frame 70: +20.19°; frame 531: +7.92°) over about 3 frames, or let the actor carry the dive fold's pitch.
- (c) Start the unfold from a level jet.
- (d) Optionally ease the 88°/65° foot snap at 481→482.

Re-pivot any rotation change about the visible centroid so the carrier rule still holds. (why: Measured chord errors are 0.24–0.32 m at 24 fps vs 0.016–0.05 m at 120 fps. At 60+ fps the one-frame snaps become visible 42 ms pops that the film's 24 fps and motion blur hid.)
- **Hand-offs between robot and jet**: Robot → jet: at the first jet-only frame, move the actor origin to the jet centroid. The jet mesh's RIG_WORLD sits (+0.01, −1.18, +0.42) m from it, i.e. 1.18 m forward and 0.42 m up. Rotate the jet about that point.

Jet → robot: allow the unfold only with the centroid about 8 m above ground (the film's value; the feet hang 4.6 m below the centroid by frame 457). Strip the clip's z-arc so the game owns the fall. Trigger the landing clip when the centroid is predicted 4.90 m above the ground (vz ≈ −7.4 m/s, right foot). (why: The film's jet turns about its centroid and the landing was solved to touch down exactly at frame 465. A game fall is variable, so the trigger must be predictive.)
- **Right-foot level fold (optional)**: Derive FOLD_Level_R from FOLD_Dive (61–87) by replacing RIG_WORLD's dive pitch with W3's 8° → 0 lean profile, re-pivoted about the visible centroid. Without RIG_WORLD pitch, the chain alone ends in a level jet.

Alternatively, rebuild the street take-off one stride later: build_ultra.py with ULTRA_K2=2 and PYTHONDONTWRITEBYTECODE=1, to a scratch --out. This is untested. (why: It halves the worst-case transform latency (from 1.0 s to 0.5 s of run) without breaking the in-stride rule.)
- **Idle / walk via Tripo (optional, costs credits)**: Only with JC's OK, spend 30 credits: tripo anim retarget 91578ad7-b974-4303-a211-b6509d26a8cf --animation preset:idle preset:walk preset:jump --out-format glb --json --yes -o <dir>. That is 10 credits each; failures are auto-refunded; +25 if the rig task has expired.

Use only the upper body (TORSO turn/rock, arms, head) through a variant of _run_upper_gait, with Froude time ×2.11. Keep our IK legs: feet planted for the idle; a new pendulum root model for the walk. (why: The film has no idle, walk, start or stop clip. Tripo's legs sink 0.71 m and slide on our pivots, as already measured for the run.)

## Tests run
- Probe 1: rig inventory, per-part fade/hide/scale keys, NoseBend keys, natural-form sizes, per-frame dump of RIG_WORLD and the 17 groups (1–623), visible centroid recomputed from evaluated parts: memgate run --need 4 -- Blender -b --factory-startup master.blend --python <scratchpad>/wf1/char_motion/probe1.py
  -> Ran in 6.4 s.
- 1 visibility key set per stage; scale constant (6e-8)
- body track matches my centroid within 0.019 m (mean 0.005 m)
- robot 8.0 m tall; jet 8.26 × 7.71 × 2.54 m
- Analysis 1: root attitude, torso world attitude, centroid speed, visible stages per frame: /opt/homebrew/bin/python3 an1.py out/probe1.json > an1.txt
  -> Found one-frame pitch steps at 70 (+20.19°), 531 (+7.92°) and 445 (−4.14°). Stage-swap frames confirmed. Centroid vy is constant through every fold (18.48–18.72 / 20.40–20.64 m/s).
- Analysis 2: run-loop search (full pose relative to RIG_WORLD, f vs f+24; street vs roof at matching phase): /opt/homebrew/bin/python3 an2.py out/probe1.json roof|street
  -> Roof frames 1–62 are periodic at 24 frames (≤0.042°, 0.000 m, exactly −18.5 m). The street run is not periodic. Street 522 matches roof 25 within 0.116° / 5 mm.
- Analysis 3: per-clip centroid residual vs a constant-speed line, RIG_WORLD offset from the centroid, attitude ranges, lowest point, torso rotation per frame; jet hold constancy: /opt/homebrew/bin/python3 an3.py out/probe1.json > an3.txt
  -> Residuals: dive fold ≤0.038 m, level fold ≤0.060, unfold/fall ≤0.008, landing clip ≤0.10. Roll torso up to 30.8°/frame. Jet pose constant within 0.13°.
- Probe 2: body landmarks, run/roll/jet extents relative to the centroid, chain key times in the windows, FX burner sockets, poses['43'] vs identity: probe2.py (same gated headless command)
  -> poses['43'] is the identity. Head top 7.91 m. Run reach ≤3.33 m. Burner roots on RIG_WORLD at y ≈ +3.93–3.97 m. W1 / W2 / W3 hold 39 / 45 / 38 TORSO keys.
- Probe 3: sampling-rate test (true sub-frame pose vs per-bone slerp/lerp of local transforms between samples): probe3.py (same gated headless command)
  -> Max vertex error at 24 / 48 / 72 / 120 fps: run 0.24 / 0.08 / 0.04 / 0.016 m; roll 0.25 / 0.20 / 0.11 / 0.047 m; windows 0.23–0.32 / 0.20–0.29 / 0.17 / 0.17 m (floor = the stage-34 snap).
- Probe 4: size of the parts' window-edge snaps (part relative to its group): probe4.py (same gated headless command)
  -> Stage 34: 0.345 m, 126 parts, at 85.245 / 444.995 / 544.245. All other stages 0.0.
- Tripo CLI help and bundled docs (local, free, no API call): tripo anim --help; tripo anim retarget --help; tripo anim rig --help; tripo docs --topic commands/process
  -> Retarget takes up to 5 presets, billed per animation, with --animate-in-place available. v2.5 presets: idle walk run dive climb jump slash shoot hurt fall turn. Rig v1.0 has 90+ biped presets.
- Unreal/Blender facts for the pipeline: grep MaxSkinBones UE_5.9/Engine/Config/BaseEngine.ini; grep eInterpolationConstant in UE 5.9 Interchange; sed export_fbx_bin.py:2098-2122
  -> MaxSkinBones Default=65536 (Mobile 256). Interchange keeps constant keys. Blender's FBX exporter writes every key as linear.

## Risks
- Sub-frame hacks that only work at the film's 24 fps whole frames (stage-34 0.345 m snap; half-frame fade edges) | impact: At 60+ fps the stage-34 parts visibly jump for about 20 ms just before vanishing, and scale-based visibility would shrink parts. | mitigation: Hold the correction until the stage hides. Drive visibility from exact data or thresholded curves. Bake at 120 fps.
- One-frame attitude and foot snaps baked in the approved film (take-off pitch +20.19° at 70 and +7.92° at 531; descent end −4.14° at 445; feet 88° / 65° at 482) | impact: Visible pops at game frame rates. Smoothing them changes JC's approved motion slightly. | mitigation: Ease each over about 3 frames in the game clips only, or keep them if JC prefers the film exactly. Ask.
- Foot planting and roll contacts assume flat ground and constant speed (18.5 / 20.5 m/s), with no yaw | impact: Feet slide when the speed changes or the actor turns. Feet float or clip, and the roll floats or sinks, on landscape slopes. | mitigation: Set play rate = speed / clip speed. Limit the yaw rate. Use 2-bone foot IK on THIGH/SHIN/FOOT with a TORSO height offset for the run. Only allow landing and the roll on near-flat ground, or tilt the root to the ground normal.
- Fixed-height air phases (unfold 8 m up, landing solved to touch down exactly at 465) | impact: Unfolding too low lands mid-transformation. A longer fall desyncs the landing. | mitigation: Set a minimum unfold altitude (centroid about 8 m), hold the fall pose, and trigger the landing predictively at centroid height 4.90 m.
- About 690-bone skeleton (670 part bones) with group-bone translations | impact: Heavier animation evaluation and a complex FBX build. Retargeting, IK chains or physics assets that assume fixed bone lengths will misbehave. | mitigation: Desktop limit is 65,536, so it is acceptable for one hero character. Part bones are constant outside windows and compress away. Use simple per-mode collision, no ragdoll.
- Gait mismatch at junctions (street gait vs roof loop: 0.12 m hip offset; up to 8.2° at a touchdown) | impact: A small hitch when chaining the landing clip or the level fold with the loop. | mitigation: Switch only at frame 522 ↔ loop frame 0 (0.12°, 5 mm) with a 2–3-frame inertial blend.
- The Tripo rig task 91578ad7 may have expired server-side | impact: Idle/walk would need a new rig (+25 credits) before the 10-per-preset retargets. | mitigation: Run the free tripo balance and check the task with tripo task get before spending. Get JC's OK first.

## Open questions
- Game run speed: 20.5 m/s (matches the level fold and the landing clip; run loop at rate 1.108) or the roof's 18.5 m/s? Does JC also want a slower run, a walk or an idle (none exist in the film)?
- May the game clips smooth the film's one-frame snaps (take-off pitch at 70 and 531, feet at 482), or must they match the approved v5.3 exactly?
- Should a transform request wait for the left foot (level fold only, ≤1 cycle), or also use a right-foot level variant derived from the dive fold (≤0.5 cycle)? Should running off a roof edge trigger the dive variant with its 70° nose-down pitch?
- Is JC OK spending 30 Tripo credits (more if the rig task expired) on preset:idle / preset:walk / preset:jump?
- Minimum altitude for the jet-to-robot unfold, and should landing on slopes be allowed (the roll was solved on a flat street)?

## Files
- <scratchpad>/wf1/char_motion/probe1.py
- <scratchpad>/wf1/char_motion/probe2.py
- <scratchpad>/wf1/char_motion/probe3.py
- <scratchpad>/wf1/char_motion/probe4.py
- <scratchpad>/wf1/char_motion/an1.py
- <scratchpad>/wf1/char_motion/an2.py
- <scratchpad>/wf1/char_motion/an3.py
- <scratchpad>/wf1/char_motion/an1.txt
- <scratchpad>/wf1/char_motion/an3.txt
- <scratchpad>/wf1/char_motion/out/probe1.json
- <scratchpad>/wf1/char_motion/out/probe2.json
- <scratchpad>/wf1/char_motion/out/probe3.json
- <scratchpad>/wf1/char_motion/out/probe4.json
