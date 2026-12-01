# char_export_test

## Summary
The riskiest step works, and it is proven in both Blender and UE 5.9. A headless script (<scratchpad>/wf1/char_export_test/export_test.py) turns the frozen v5.3 master (19 empties, 670 rigid parts) into one armature of 688 bones: root, 17 rig bones in the RIG parent chain, and 670 part bones. Each part is skinned rigidly to its own bone, the parts are joined into one skinned mesh per stage, frames 440-500 are baked, NoseBend becomes a shape key, and the result is written as FBX in centimetres in Unreal's own axis frame. The whole run took 3.3 s: FBX write 0.9 s, 13.9 MB, 419,680 bone keys, no warnings.

Blender check: a fresh factory Blender re-imported the FBX. At frames 445, 452 and 470 every visible part's vertices match the master within 0.57 mm. Every hidden part is collapsed (largest extent 0.08 mm with scale 0, 0.39 mm with scale 1e-4). Rendered coverage differs by 2-11 px out of 20-34k. Frame 455 differs by 4.7 cm on R_001 only: that is the NoseBend morph at mid-bend.

Unreal check: UnrealEditor-Cmd -run=pythonscript on my own small test project, using the Interchange importer (45 s, peak 2.1 GB, 0 errors). The 'Armature' dummy node was dropped, so the skeleton root is 'root' with 688 bones and unit scale. SK_Robot43 is 800 cm tall. With DoNotCombine, the five stage meshes share one skeleton; the default BySkeleton setting also works (one mesh, 83,956 verts, 12 slots). The NoseBend morph and its curve imported, and the animation is 2.5 s / 60 frames at 24 fps. Every bone at frames 445/452/470 matches Blender (Y mirrored) within 0.022 cm and 0.13 degrees raw, 0.024 cm and 0.2 degrees after ACL compression.

Two problems with the bone-scale-0 idea:
- With exact 0, the exporter writes an identity rotation on hidden frames, so in UE a part spins while it grows. A scale of 1e-4 fixes this.
- UE blends bone scale linearly between the 24 fps keys (scale 0.5 half a frame after a swap), so stages grow or shrink for 41 ms at game frame rates.

So I recommend one skeleton with five per-stage meshes, stage visibility driven by step curves on the components, and 1e-4 scale only as a fallback. Materials, burners, NoseBend, polygon/texture budget and the exporter rules are below.

## Findings
### Feasibility: armature build
One armature with 688 bones is exact. The bones are root (RIG_WORLD without its x8 scale), the 17 RIG_* empties in the same parent chain (no CHEST bone: waist_split.json is missing in v5.3), and 670 part bones, each parented to its group bone with its head at the part's centroid. Every part's scale is constant over time, and outside the 12-frame windows each part bone's local transform equals the chain rest, so part bones are identity outside transformations.

*Evidence:* export_report_scale0.json: bones total 688; part_scale_constancy_max_rel_dev 8.2e-7; part_local_vs_chain_rest_outside_window_max_dev 2.4e-5; pose_nonrigid_max_scale_dev 9.5e-7; edit_bone_rest_roundoff_max 1.1e-5 cm; stage scale k (8 x stage scale): robot 8.0, #41 5.948, #42 6.979, #34 7.814, jet 8.255

### Feasibility: export time, size, warnings
The full run (sample 61 frames, render 4 master frames, build armature and 5 meshes, bake, write FBX) takes 3.3 s. FBX write 0.89-0.94 s. Sizes: 13.9 MB (scale 0), 14.2 MB (scale 1e-4). No warnings in the Blender logs. The FBX contains 688 LimbNodes, 5 Skin deformers and 3,440 clusters (Blender writes one cluster per bone per mesh, empty ones included; UE accepted them), 1 blend shape channel 'NoseBend', 6,203 curves / 378,383 keys, and no NaN or inf values.

*Evidence:* export_scale0.log 'export finished in 0.8854 sec'; fbx_report_scale0.json model_kinds {Null:1, Mesh:5, LimbNode:688}, deformers {Skin:5, Cluster:3440, BlendShape:1, BlendShapeChannel:1}, curves_with_nan_or_inf 0

### Feasibility: Blender round trip (frames 445/452/455/470)
After re-import in a fresh factory Blender (anim_offset=0), every part's vertices match the master. Max error is 0.49 mm at 445, 0.40 mm at 452 and 0.57 mm at 470 (float32 precision at 820 m from the origin). Visible part counts match (250 at 445, i.e. jet plus #34 in the overlap frame; 117 at 452, #41 only; 169 at 470, robot only), and all 420-553 hidden parts are collapsed. Frame 455 is the only real difference: R_001 is off by 4.7 cm because the morph is a linear blend at value 0.648 instead of the true 25.9 degree arc. Pixel coverage differences: 2, 3, 98 and 11 px.

*Evidence:* reimport_report_scale0.json and reimport_report_eps0.0001.json; pixel_diff_scale0.json; sheet <scratchpad>/wf1/char_export_test/compare_scale0_sheet.png (master | re-import | diff x4)

### Blender importer trap
Blender's FBX importer adds 1 frame to imported animation by default (anim_offset=1.0). My first re-import was shifted one frame (action range 441-501, errors around 1 m). The FBX itself is correct: its animation stack runs LocalStart 440 to LocalStop 500.

*Evidence:* io_scene_fbx/__init__.py:134-138 anim_offset default=1.0; inspect_stack.py output 'LocalStart ... ->frame 440.0, LocalStop ... ->frame 500.0'; the re-import with anim_offset=0 gives range [440, 500]

### Unreal 5.9 import (headless, Interchange)
The FBX imports cleanly into UE 5.9.0 (0 errors, 45.4 s, peak 2,077 MB). The skeleton has 688 bones and root 'root' (UE drops a Blender null named 'Armature'). In the reference pose the root is at the origin with scale 1, TORSO is at (0, 16, 80) cm (Blender (0, -16, 80) mirrored in Y) and SK_Robot43's bounds are +-400 cm in Z, so the robot is 800 cm tall. DoNotCombine gives SK_Robot43 / SK_Stage41 / SK_Stage42 / SK_Stage34 / SK_Jet32 on ONE skeleton (LOD0 verts 21,938 / 15,120 / 16,134 / 16,161 / 14,603). BySkeleton gives one mesh with 83,956 verts and 12 slots. The NoseBend morph and its curve import (curve value 1.0 at 445/452, 0.0 at 470). The anim is 2.5 s, 60 frames, 61 keys, linear interpolation, root motion off.

*Evidence:* ue_import.out 'Success - 0 error(s), 3 warning(s)' (the 3 warnings are my own CHARTEST lines), 'Execution of commandlet took: 45.38 seconds, PeakPhysMemoryMB=2077'; ue_import_report.json; Interchange source FbxAPI.cpp:569-583 (Blender 'armature' dummy skipped)

### Unreal pose accuracy
Every bone of the UE AnimSequence, sampled in component space at frames 445, 452 and 470, matches Blender's armature-space pose with Y mirrored. Raw: max 0.022 cm and 0.13 degrees. ACL compressed: max 0.024 cm and 0.20 degrees. No bone differs in visible/hidden state. This confirms the axis, unit and hierarchy rules.

*Evidence:* ue_vs_blender.json: Robot0/RAW/f452 max_pos_err_cm 0.0217, max_rot_err_deg 0.114; Robot0/COMPRESSED/f452 0.0226 cm, 0.183 deg; visible_flag_mismatch 0 for all frames

### Bone-scale visibility artifacts in UE
(1) With exact scale 0, Blender's exporter decomposes a singular matrix and writes rotation (0,0,0) on hidden frames. In UE's raw data the part therefore rotates while it scales: S34_000 turns about 30 degrees as it grows in over 444-445, and J_000 rotates while it shrinks. With scale 1e-4 the rotation track stays continuous (J_000 rotation constant through the shrink). (2) In both cases UE lerps scale between the 24 fps keys (0.75, 0.5 and 0.25 at 445.25, 445.5 and 445.75), so at 60-120 fps parts visibly grow or shrink about their centroids for 41 ms. Animation blending would also blend these scales.

*Evidence:* fbx_report_scale0.json: J_000 Lcl Rotation X -72.14 at 445, then 0.0 from 446; S34_000 0.0 at 444, -110.57 at 445; ue_vs_blender.json Robot0/RAW/swap_S34_000 rotation 444.0 (0.446, 0.839, -0.168, -0.263) to 445.0 (0.568, 0.822, -0.003, -0.046); RobotEps swap_J_000 rotation constant

### Stage visibility timing (what to drive in game)
Visibility is per stage (all parts of a stage share one key signature). The effective state is the CONSTANT 'fade' property (fade=1 implies hide_render is off; 0 exceptions). Frames 440-500: jet 440-445, #34 445-449, #42 449-451, #41 451-453, robot 453-500, i.e. exactly one frame where both meshes are solid at each swap. Fade edges: jet off 445.5; #34 444.5-449.5; #42 448.5-451.5; #41 450.5-453.5; robot on 452.5. W1: robot off 77.74; #41 76.74-79.74; #42 78.74-81.74; #34 80.74-85.74; jet on 84.74. W3: same timing offset +459.

*Evidence:* probe_master.json stage_fade_keys and distinct_visibility_signatures_per_stage (all 1); export_report_scale0.json visibility and fade_on_but_hide_render 0

### Normals survive the round trip
All 670 parts carry custom normals. After the FBX round trip, the p99 corner-normal error is 0.016 degrees. 97 of 293,784 corners change by more than 5 degrees (8 on the robot by more than 90 degrees): invalid or degenerate source normals get replaced. Example: a #41 wing-tip cap renders black in the master and lit after the round trip. The FBX normals are worth keeping in UE (set recompute_normals=False; the Interchange class default is True).

*Evidence:* normals_roundtrip.json; compare sheet frame 452 diff panel; InterchangeGenericAssetsPipelineSharedSettings.h:129-131 bRecomputeNormals=true

### Sub-frame accuracy of a 24 fps bake
The chain is keyed every 1/6 frame. Linear/slerp interpolation between integer frames, compared with Blender's own half-frame poses (part bounding-box corners):
- W1 fold (70-90): median 2.2 cm, p95 7.8 cm, max 25 cm (S42_084 at 79.5).
- 440-500: median 1.8 cm, p95 10.8 cm, max 35 cm (S42_014 at 450.5).

*Evidence:* subframe_check.json

### FBX carries no textures
The FBX has 12 material slots but no textures. Every Tripo material routes its Principled BSDF through FADE_MIX (fade attribute mixed with a Transparent BSDF) before the output, and Blender's FBX exporter (PrincipledBSDFWrapper) then cannot see the textures.

*Evidence:* fbx_report_scale0.json textures [] with 12 materials; export_fbx_bin.py:1592 PrincipledBSDFWrapper; mat_probe output 'BSDF_PRINCIPLED:BSDF -> MIX_SHADER:Shader -> OUTPUT_MATERIAL:Surface'

### Materials: textures per stage
There are only basecolor and normal maps; no roughness, metal or AO maps exist.
- #32 jet, #34, #41, #42: final_palette_A/<s>/a_high-poly_game-ready_humanoid_robot_f…_#<s>.fbm/…_#<s>_basecolor.jpg at 4096x4096 (sRGB) and …_normal.png at 2048x2048 (Non-Color). One material per stage.
- #43 robot: 8 sets …_#43_tripo_part_<0-7>_basecolor.jpg and _normal.jpg (normals are JPG). Parts 0-2 are 1024 px, parts 3-7 are 512 px.
The master links exactly these files (probe image paths). All texture nodes use Linear interpolation and the single UV map; Blender normal maps are OpenGL (+Y) convention.

*Evidence:* sips measurements; probe_master.json stages.*.images; mat_probe output

### Materials: settings the film used (ultra_shading.py)
All 12 materials run the same rules; only the textures differ, and there is a 'jet skin' variant for #32 and #34. Specular IOR Level is 0.5 (Tripo had 1.0).
- Metal mask = grey (saturation 0.04-0.10, ramped 1 to 0) x lit (value 0.06-0.20) x dark (value 0.40-0.50, ramped 1 to 0) x 0.7. Bare metal gets metallic 0.7 and roughness 0.5.
- Canopy mask = hue 0.015-0.035 to 0.11-0.14 and saturation 0.45-0.65. Canopy gets roughness 0.08, coat 1.0, coat roughness 0.03.
- Paint roughness = 0.40 (jet skin 0.47) plus two noise layers (scale 3: +-0.07; scale 60: +-0.05).
- Coat = 0.22 (jet skin 0.06) x (1 - metal); coat roughness 0.14.
- Normal Map strength 0.45 (jet skin 0.2); bump strength capped at 0.4 / 0.2.
- Render method DITHERED, because of the fade mix.

*Evidence:* ultra_shading.py:52-111; mat_probe output (normal_strength 0.45 for #41 and the robot, 0.2 for jet #32)

### Materials: the robot's 8 slots
The 8 robot materials (tripo_part_0..7) are identical shaders and differ only in textures. Faces per slot: 0: 6,044, 1: 4,118, 2: 4,106, 3: 2,282, 4: 2,178, 5: 1,576, 6: 774, 7: 768.
- In UE they can all share one parent material, as 8 material instances.
- Merging them into fewer sections needs a texture atlas and UV repack. At native resolution that is 4.46 Mpx: one 4096x2048 atlas, or two atlases (parts 0-2 in 2048x2048, parts 3-7 in 2048x1024). A single 2048x2048 is about 6% too small.
- The other 4 stages already use one material each.

*Evidence:* export_report_scale0.json material_face_usage; texture sizes measured with sips

### Burners FX_burner_L/R/C (rebuild in Niagara)
Placement: the roots are parented to RIG_WORLD and sit at the jet's rear nozzles, exhaust along local +Y (aft; the root's +Z axis via rotation 90/0/180). Body frame in cm (Blender axes; UE mirrors Y): L (48.2, 392.5, -47.2), R (-48.2, 392.8, -29.4), C (0.6, 396.8, -35.2). The jet measures X -386..384, Y -422..404, Z -120..134 cm. Nearest nozzle part bones, with socket offsets in UE bone space (cm) and exhaust along bone -Y:
- L: J_036 (FOOT_L), offset (-22.7, -24.3, 18.4)
- R: J_017 (FOOT_R), offset (20.7, -32.3, 12.4)
- C: J_001 (FOOT_L; it is the ring around the hole, 28 cm = its radius), offset (-37.3, -34.6, 18.1)
Nozzle radius R: L 0.428 m, R 0.418 m, C 0.284 m.

Build:
- Plume: an emission-only volume on a cone from 0.9R to 0.45R over 6.5R (2.78 / 2.72 / 1.85 m), starting 0.25R inside the nozzle.
- Hot disc: radius 0.5R, recessed 0.4R, radial gradient (1.0, 0.85, 0.6) to (0.9, 0.35, 0.08), strength 2.6 x flicker x (1 down to 0.2 at the rim).
- Colour ramp along the plume: (1, 0.86, 0.66) at 0, (1, 0.62, 0.27) at 0.1, (1, 0.40, 0.13) at 0.3, (0.92, 0.30, 0.14) at 0.55, (0.80, 0.30, 0.35) at 0.72, (0.55, 0.35, 0.90) at 1. Over the first 1.3 m it mixes toward (0.62, 0.66, 1.0).
- Radial falloff (1 - r²)³. Shock diamonds |sin(z·pi/0.9 m)|^5 x exp(-u/0.5).
- End-on dimming 1 - 0.88|cos|^1.5. Emission strength 3.9.
- Point light at 0.25L, colour (1.0, 0.58, 0.28), 800 W x (R/0.5)² x flicker (L about 586 W), soft size 0.6R, invisible to camera, glossy and volume.

Timing:
- On ranges [(ignite1, brake), (ignite2, end)].
- Flicker: level x U(0.86, 1.12) per frame. Ignition: 2.6x flash rising over 2 frames, then settling to 1.0 by +7.
- Plume length scale (0.35 + 0.65·min(level, 1) + 0.12·max(level - 1, 0)) x U(0.93, 1.07); radial scale 1 + 0.15·max(level - 1, 0). Off: linear fade over 4 frames.
- ignite1 86.24 = W1 + 13 (1 frame after the fold ends); ignite2 543.24 = W3 + 11 (as the fold ends).
- Off at the brake (331, 114 frames before W2), so the burners are never lit in the unfold, fall or landing.
- Heat haze was removed from the final (refraction artifacts).

*Evidence:* probe_master.json fx_burners (root loc in chain units x 8; disc dims 0.4279 m = R); burner_sockets.json; ultra_fx.py:557-686 and 1569-1648; ultra_fxplan.py:88-101; timeline.json TL

### Jet wash and dust FX (ideas to port)
Jet wash fires as events: 415-451 (descent before the unfold, W2-30 to W2+6) and 543.24-573.24 (street take-off blast). It spawns only when the jet is under 32 m, every 3 frames (blast: 4). Intensity k = (1 - h/32)^1.5. Each spawn is a box volume behind the ground point: two counter-rotating vortex tubes, noise-eroded, with a dust skirt; length (6 + 8k) m, half-width (3.5 + 4k + 2·blast) m, height (1.6 + 2.6k)(1 + 0.8·blast) m, life (1.3 + 1.0k) s, colour (0.42, 0.40, 0.37), density 0.6 (blast 0.8). It lifts 50-70 paper/leaf cards on the swirl; the blast drives dust backwards. FX_BRIEF4: exclude the wash from the burner lights (light linking) or it glows orange.

Footstep: ground-hugging dust ring, radius 2.2 + 1.0i m, height 1.2 + 0.5i, kicked backwards (drift -1.5 x travel direction), life 1.5 + 0.5i s, expands over 12 frames. Intensity i: roof 0.55 with colour (0.42, 0.40, 0.37); street 1.0 with DUST (0.42, 0.385, 0.335). Plus 6 + 6i chips (4.5 cm) at 2.5 + 2i m/s thrown back.

Push-off: plant ring (1.8 m street, 1.5 m roof, life 0.7 s), toe-off kick (2.2 / 1.7 m, drift -7 m/s), 32 / 22 chips at 7 m/s, crack decal (r 1.3 m) on the street.

Landing: dust ring radius 9 + 3kk m (kk = clamp(speed/34, 1, 1.25)), peaks by +6 frames then is capped at 2.2 m height; crack r 4.6kk with 14 slabs; 40kk debris; 50kk chips; 2-frame flash (1.0, 0.52, 0.22); sparks from the landing sole only.

Roll: sparks and scrape marks gated to within 1.5 frames of a contact.

*Evidence:* ultra_fx.py:1527-1566 and 1797-1830; ultra_fxplan.py:111-200; events.json (jet_wash 415-451 and 543.24-573.24); FX_BRIEF4.md:29-31

### NoseBend
Part: R_001, the curved chest nose shell with the canopy (468 verts; the 4-face sliver R_044 is joined in), parented to RIG_CANOPY. Modifier: SIMPLE_DEFORM 'NoseBend', BEND, deform axis Z, origin RIG_NOSE_BEND (a child of RIG_CANOPY at the shell's top vertex, rotated 90 degrees about Y), limits 0-1. Angle 0 to -40 degrees over lab frames 13-33 of each window (3.33 frames, Bezier):
- W1: 73.24 (0) to 76.57 (-40)
- W2: 453.67 (-40) to 457.0 (0)
- W3: 532.24 (0) to 535.57 (-40)
It is visible while the robot is on screen: 74-77, 453-457 (454: -38.9, 455: -25.9, 456: -8.6) and 533-536. Max displacement at -40 degrees: 94 cm.
Recommended and tested: a morph target 'NoseBend' (shape key at -40 degrees taken from the base pose at frame 300) with curve value = angle / -40. It is exact at both ends, max 4.7 cm off at mid-bend, and imports into UE as a morph plus anim curve. A bone chain is not worth it.

*Evidence:* probe_master.json nosebend keys; ultra_lib.py:318-335; export_report nosebend_shape max_disp_cm 94.02; reimport frame 455 R_001 0.047 m; ue_import_report SK_Robot43 morphs ['NoseBend'], AnimSequence float_curves ['NoseBend']

### Poly and texture budget
Per stage: parts / Blender verts / UE LOD0 verts / tris / material slots / textures.
- Robot #43: 169 / 21,889 / 21,938 / 21,846 / 8 / 3 x 1024 + 5 x 512 px
- #41: 117 / 15,078 / 15,120 / 19,205 / 1 / 4K basecolor + 2K normal
- #42: 134 / 16,079 / 16,134 / 19,240 / 1 / 4K + 2K
- #34: 127 / 16,033 / 16,161 / 18,929 / 1 / 4K + 2K
- Jet #32: 123 / 13,897 / 14,603 / 18,708 / 1 / 4K + 2K
- Total: 670 parts, 82,976 Blender verts, 83,956 UE verts, 97,928 tris, 12 slots, 688 bones, 1 influence per vertex.
Only one stage is visible at a time (about 19-22k tris), two in each overlap frame.
Estimated UE texture memory with full mips (BC1 basecolor, BC5 normal): about 16 MB per 4K/2K stage x 4 = 64 MB, plus the robot at about 8.5 MB, about 73 MB in all.

*Evidence:* export_report_scale0.json meshes; ue_import_report.json lod0_verts; sips texture sizes

### Disk and process use
Everything sits in my folder (57 MB): two FBX at 14 MB each, the UE test project at 140 KB with nothing saved, and its local file-system DDC at 17 MB. No Zen server was started (-DDC=CharFS), and all my PIDs have exited. Side effect: my first UE run hit UE's 119-character DDC path limit and crashed at startup. UE's crash reporter then wrote a folder outside my area: ~/Library/Application Support/Epic/UnrealEngine/5.9/Saved/Crashes/CrashReport-UE-UEImport-pid-39696-4FABA14760481512A20C89814F99DF67. I left it in place.

*Evidence:* du -sh output; ue_import.out first run line 102 'Cache path ... is longer than 119 characters' (FileSystemCacheStore.cpp:3187)

## Recommendations
- **One skeletal mesh vs one per stage**: Use ONE skeleton (688 bones) with FIVE skeletal meshes, one per stage (SK_Robot43, SK_Stage41, SK_Stage42, SK_Stage34, SK_Jet32). Import with Interchange CombineSkeletalMeshesBehavior=DoNotCombine. In the Character, the robot mesh is the leader and the four other stage meshes follow it via SetLeaderPoseComponent, so only one animation is evaluated. Stage visibility is set per component from step curves (VIS_43, VIS_41, VIS_42, VIS_34, VIS_32 = the fade keys). The combined BySkeleton mesh also imports and works, but then visibility must live in the pose. (why: Hidden components cost nothing (no draw, no skinning), the visibility swap lands exactly on the frame, and blending clips never mixes visibility. LODs and texture budgets can be set per stage (the jet is seen far away; #41/#42/#34 are on screen 3-5 frames per transform). Verified in UE 5.9: one Skeleton asset shared by the 5 meshes, bone poses within 0.02 cm of Blender.)
- **Bind-pose rule**: Bind every part in the chain rest, never at a frame.
- Root bone at the origin with identity rotation.
- Rig bones at the rig pivots (rig.json x 8 m, identity rotation) = the robot rest. The robot's fitted pose is the identity, so the robot assembles exactly at rest.
- Each part bone at matrix_parent_inverse @ chain_mw relative to its group bone (where the part sits in its own stage's fitted pose), head at the part's centroid.
- Bake the uniform scale (8 x stage scale) into the vertices so every bone has unit scale.
- Re-sample poses against the actual edit-bone rests (bone.matrix_local), not the intended ones. (why: Every part gets a non-zero, consistent bind. Part bones are identity outside the 12-frame windows (measured 2.4e-5), so locomotion clips only need the 18 rig bones. Measured exactness: max 0.57 mm vertex error, 0 hidden parts leaking.)
- **Axis rule**: Blender FBX exporter: axis_forward='Y', axis_up='Z', bake_space_transform=False. This is the 'Blender system' row in fbx_utils.py:126; the file says Up +Z, Front -Y, Coord +X with the data unchanged. In UE keep Convert Scene on and Force Front X off (the defaults). The robot, which faces -Y in Blender, faces +Y in UE, so give the Character's mesh component a yaw of -90 degrees (the usual Mannequin setup). (why: That header equals UE's import axis (FbxConvert.cpp:86-90: Z up, -ParityOdd = -Y front, right-handed), so neither side converts. UE only mirrors Y (verified: component space = Blender armature space with Y negated). 'Forward -Y' or 'X' in exporter terms makes Blender rotate the data and UE rotate it back through FbxAxisSystem::ConvertScene on the root nodes, and Force Front X adds a -90/-90 joint orientation. That is an extra rotation layer on the Armature/root for no gain.)
- **Scale rule (Unreal centimetres)**: Build the export in centimetres:
- Set scene.unit_settings.scale_length=0.01 and create the armature and meshes at 100 units per metre (the robot is 800 units tall).
- Export with apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE', global_scale=1.0.
- Name the armature object 'Armature' and keep one root bone 'root' under it. (why: With the default unit scale of 1.0, Blender puts a x100 scale on the global-space nodes (export_fbx_bin.py:3542-3545 and fbx_utils.py:1816), i.e. the Armature dummy, which UE then has to fold into the root. Measured in the cm build: UnitScaleFactor 1.0, Armature Lcl Scaling 1, UE root reference scale 1, robot 800 cm. UE drops a Blender null named 'armature' (FbxAPI.cpp:569-583), leaving root 'root' with 688 bones.)
- **Clip export method in Blender 5.x**: Script it as export_test.py does:
1. frame_set over the clip range and read the evaluated matrix_world of RIG_WORLD, the 17 empties and the 670 parts. The source has no armature, and its keys sit in layered actions at 1/6-frame times.
2. Convert to armature-space bone matrices: root = RIG_WORLD without its x8 scale; part = Mf @ Mrest⁻¹ @ boneRest. Then convert to pose-bone locals.
3. Write keys with Action.fcurve_ensure_for_datablock plus keyframe_points.foreach_set (420k keys in 0.2 s; action.fcurves is empty on layered actions).
4. Export with bake_anim=True, bake_anim_step=1, bake_anim_simplify_factor=0, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, force start/end keys, add_leaf_bones=False, use_armature_deform_only=False, use_mesh_modifiers=False (keeps the NoseBend shape key), mesh_smooth_type='FACE'.
5. Write one FBX for meshes plus skeleton, then animation-only FBX per clip imported onto that Skeleton, plus a JSON sidecar per clip (stage fade intervals, burner on/off and ignition times, footstep/landing/roll/jet-wash events) for the UE Python content script to turn into curves and notifies.
6. Re-base each clip's root to start at the origin. RIG_WORLD is the body centre (soles at -400 cm) and carries pitch/roll/yaw, so for root motion consider a ground root (XY + yaw) plus a body bone (Z + pitch + roll). (why: Exact and fast: 3.3 s for 61 frames including the render pass, export 0.9 s. UE imports the stack's own time range ('Source Timeline' = LocalStart/LocalStop 440-500 gives 2.5 s / 60 frames). Optional: bake the 12-frame fold windows at 48-72 fps, because 24 fps keys miss the 1/6-frame chain by p95 8-11 cm and max 25-35 cm at half frames.)
- **How hidden parts are encoded**: Primary: per-stage component visibility from step curves or notifies (from the fade keys, which have half-frame edges). If bone scale is used at all, use 1e-4, never 0. (why: Measured. With scale 0 the exporter writes identity rotation on hidden frames, so in UE parts spin while scaling (S34_000 turns about 30 degrees over 444-445). In both cases UE lerps scale between 24 fps keys (0.5 at half a frame), so parts grow or shrink for 41 ms at game frame rates, and blending clips would blend the scales. 1e-4 keeps the rotation tracks continuous and leaves hidden parts at 0.04-0.4 mm.)
- **NoseBend in Unreal**: Use a morph target 'NoseBend' driven by its imported anim curve (value = angle / -40). Optional: add a second in-between morph at -20 degrees if the 4.7 cm mid-bend error ever shows. (why: Exact at 0 and -40, visible for only 3-4 frames per transform, and it imports cleanly with Interchange (morph on SK_Robot43 plus curve in the AnimSequence). A bone chain would need smooth weights on a part that is otherwise rigid.)
- **Interchange import settings (UE Python content script)**: Set these on an UInterchangeGenericAssetsPipeline passed in ImportAssetParameters.override_pipelines:
- combine_skeletal_meshes_behavior=DO_NOT_COMBINE
- import_morph_targets=True
- create_physics_asset=False (author a small physics asset on the 17 rig bones instead; auto-generation would make up to 670 bodies)
- common_meshes_properties.recompute_normals=False
- import_materials=False and import_textures=False (build materials separately)
- animation range Source Timeline
Run headless with UnrealEditor-Cmd -run=pythonscript -nullrhi and a local file-system DDC graph whose path is under 119 characters. (why: The class defaults would combine the meshes, discard the FBX normals (bRecomputeNormals=true) and build a 670-body physics asset. The FBX carries no textures anyway. This exact setup imported with 0 errors in 45 s (ue_import.py).)
- **Materials in Unreal**: One master material plus 12 material instances: 8 for the robot slots, plus #41, #42, #34 and #32, each with its palette-A basecolor (sRGB) and normal map (Flip Green Channel on). Reproduce ultra_shading by baking the HSV-derived masks per stage in Blender into a packed texture (roughness, metallic, coat mask) rather than computing HSV at runtime. Parameters: paint roughness 0.40 (jet/#34 0.47), metal 0.7 at roughness 0.5, canopy roughness 0.08 with coat 1.0 at 0.03, paint coat 0.22 (jet/#34 0.06) at 0.14, normal strength 0.45 (jet/#34 0.2), Specular 0.5 x 0.08. Rename the FBX material slots to readable names before export. Use 2K basecolor for #41/#42/#34 (saves about 24 MB) and keep 4K on the jet. Leave the robot's 8 slots as instances unless the atlas is worth it (one 4096x2048 atlas holds all 8 at native resolution). (why: The FADE_MIX hides the textures from Blender's FBX exporter, so the materials must be built by script anyway. Blender normal maps are OpenGL (+Y) and UE expects DirectX; this is inferred from the film rendering correctly in Blender, not checked pixel by pixel. The 8 robot slots share one shader and cost only draw calls.)
- **Burner rebuild**: Add three sockets: Burner_L on J_036, Burner_R on J_017 and Burner_C on J_001, at the offsets above, with socket +X pointing along the exhaust (UE bone -Y, i.e. yaw -90 degrees). Build one Niagara system: a cone mesh from 0.9R to 0.45R over 6.5R with an emissive translucent material (axial colour ramp, shock-diamond bands every 0.9 m, end-on dimming), a recessed hot disc at 0.5R with a radial gradient, and a point light (1.0, 0.58, 0.28). User parameters: Level (ignition 2.6 over 2 frames, settle to 1 by +7, 4-frame fade out), Flicker U(0.86, 1.12) per frame, Length jitter U(0.93, 1.07). Light 1 frame after the fold reaches the jet; turn off when braking or unfolding. (why: Part-bone sockets keep the flames exactly on the nozzles even in the last fold frame (W3 ignites 1 frame before its fold ends). The numbers come straight from ultra_fx.afterburner, so the look matches the approved film. Heat haze was dropped from the film and can be skipped.)

## Tests run
- Probe of the frozen v5.3 master (rig, parts, keys, NoseBend, visibility, burners): memgate run --need 4 -- Blender -b --factory-startup master.blend --python probe_master.py
  -> 19 RIG empties (no CHEST). RIG_WORLD scale 8, Euler YXZ, 623 keys. Group empties have 253 keys each, 693 of them at sub-frames, all Bezier. Parts key location, quaternion, scale, fade and hide_render; fade and hide_render are CONSTANT. One visibility signature per stage. R_001 NoseBend keys listed. Written to probe_master.json.
- Feasibility export (armature, rigid skin, per-stage join, bake 440-500, scale 0, FBX): memgate run --need 6 -- Blender -b --factory-startup master.blend --python export_test.py -- --eps 0
  -> FINISHED in 3.3 s. 688 bones, FBX 13.9 MB (write 0.89 s), 419,680 bone keys, no warnings. Same run with --eps 0.0001 --norender: 14.2 MB.
- FBX structure and NaN check: Blender -b --python inspect_fbx.py -- robot_scale0.fbx; inspect_stack.py
  -> Up +Z, Front -Y, Coord +X, UnitScaleFactor 1.0, 24 fps. Armature null scale 1. 688 LimbNodes, 5 meshes, BlendShape NoseBend. 0 NaN/inf. Stack LocalStart 440, LocalStop 500. No textures.
- Round-trip re-import in a fresh factory Blender, per-vertex compare and Workbench renders: Blender -b --factory-startup --python reimport_test.py -- robot_scale0.fbx scale0 (and the eps variant); compose.py
  -> Max vertex error 0.49 / 0.40 / 0.57 mm at 445 / 452 / 470. 4.7 cm at 455, NoseBend morph only. All hidden parts collapsed; 0 vertex-count mismatches; 0 bad weights. Coverage differs by 2-11 px (98 px at 455). Sheet: compare_scale0_sheet.png.
- Corner-normal round trip: normals_master.py on the master, then normals_reimport.py on the FBX
  -> p99 0.016 degrees. 97 of 293,784 corners above 5 degrees (degenerate source normals).
- Sub-frame interpolation error of a 24 fps bake: Blender -b master.blend --python subframe_check.py
  -> W1 fold: p50 2.2, p95 7.8, max 25 cm. Range 440-500: p50 1.8, p95 10.8, max 35 cm (half-frame part corners).
- UE 5.9 headless Interchange import of both FBX and pose comparison with Blender: memgate run --need 12 -- UnrealEditor-Cmd UEImport.uproject -run=pythonscript -script=ue_import.py -nullrhi -unattended -DDC=CharFS; compare_ue.py against blender_bone_ref.py
  -> 0 errors, 45 s, peak 2.1 GB. Skeleton 688 bones, root 'root', ref root identity with scale 1. 5 SK on one skeleton (DoNotCombine); 1 SK with 83,956 verts (BySkeleton). Morph 'NoseBend' plus curve; anim 2.5 s / 60 frames. Bone positions match within 0.022 cm and rotations within 0.13 degrees (raw), 0.024 cm / 0.2 degrees (compressed). Scale-0 variant spins parts during the swap; the 1e-4 variant does not. The first attempt crashed on UE's 119-character DDC path limit; fixed by shortening the path.
- Burner socket extraction: Blender -b master.blend --python burner_sockets.py
  -> L on J_036 (3.1 cm away), R on J_017 (2.0 cm), C on J_001 (28.4 cm = its radius). Offsets and the +Y exhaust axis written to burner_sockets.json.

## Risks
- Bone-scale visibility in UE interpolates between 24 fps keys: parts grow or shrink over 41 ms at 60-120 fps, and with exact 0 they also spin (identity rotation is written on hidden frames). | impact: Visible 'imploding' or spinning pieces at every stage swap. Blending a transform montage into locomotion would also blend part scales. | mitigation: Drive stage visibility per component from step curves or notifies. Keep part-bone scale at 1 (or 1e-4 as a fallback), never 0.
- Baking at 24 fps loses the chain's 1/6-frame keys (p95 8-11 cm, max 25-35 cm at half frames during the folds). | impact: Slightly different in-between paths at high frame rates; at 0.5 s per fold probably not noticeable. | mitigation: Bake the 12-frame fold windows at 48-72 fps (scene fps x2-3, frame_set with subframe) if a review shows popping.
- The FBX carries no texture links (FADE_MIX), and Interchange defaults would recompute normals, combine meshes and auto-build a 670-body physics asset. | impact: Grey or default materials, lost Tripo custom normals, a huge physics asset, wrong packaging. | mitigation: Build materials and textures by UE Python. Set recompute_normals=False, DoNotCombine and create_physics_asset=False explicitly (tested in ue_import.py).
- The root bone is RIG_WORLD: the body centre, 4 m above the soles, carrying world translation (around -815 m) plus pitch and roll. | impact: UE root-motion extraction and capsule alignment do not match the usual ground-root convention; absolute world offsets inside clips. | mitigation: Re-base clips to start at the origin. Either split root into a ground root and a body bone, or play clips in place and move the character in code.
- The robot's textures are 512-1024 px, against 4096 px on the other stages (JPG normal maps). | impact: The robot looks soft in close third-person views, which is the default camera on foot. | mitigation: Accept for now. A higher-resolution Tripo re-export is an open item, but it may cost credits: JC decides, nothing was spent here.
- The normal-map convention was not verified pixel by pixel (the green-flip conclusion is inferred). | impact: Inverted bumps on the panels if wrong. | mitigation: Check one stage in UE with Flip Green Channel on and off under a raking light before batch-importing.
- Leftover crash-report folder outside the work folder (~/Library/Application Support/Epic/UnrealEngine/5.9/Saved/Crashes/CrashReport-UE-UEImport-pid-39696-…), from the first UE run. | impact: Harmless clutter. UE's crash reporter may have sent an analytics/crash event for the DDC-path fatal error. | mitigation: The lead or JC can delete the folder. Keep DDC paths under 119 characters in every headless UE project.

## Open questions
- Does the lead accept five stage meshes on one skeleton with curve-driven visibility, or keep a single combined mesh with 1e-4 bone scale? Both import cleanly in UE 5.9.
- Root design for the game: keep RIG_WORLD as root (body centre with full attitude), or add a ground root plus a body bone so UE root motion works?
- Should the fold windows be baked at 48-72 fps instead of 24 fps (half-frame deviation p95 8-11 cm)?
- Robot textures (512-1024 px): accept, or ask JC about a higher-resolution Tripo re-export (possibly paid)?
- Is the per-part meet-in-the-middle motion wanted in every in-game transform? It is in the part bones now, which makes the fold clips use all 688 tracks.

## Files
- <scratchpad>/wf1/char_export_test/export_test.py
- <scratchpad>/wf1/char_export_test/reimport_test.py
- <scratchpad>/wf1/char_export_test/ue_import.py
- <scratchpad>/wf1/char_export_test/compare_ue.py
- <scratchpad>/wf1/char_export_test/burner_sockets.py
- <scratchpad>/wf1/char_export_test/probe_master.py
- <scratchpad>/wf1/char_export_test/subframe_check.py
- <scratchpad>/wf1/char_export_test/robot_scale0.fbx
- <scratchpad>/wf1/char_export_test/robot_eps0.0001.fbx
- <scratchpad>/wf1/char_export_test/compare_scale0_sheet.png
- <scratchpad>/wf1/char_export_test/export_report_scale0.json
- <scratchpad>/wf1/char_export_test/reimport_report_scale0.json
- <scratchpad>/wf1/char_export_test/fbx_report_scale0.json
- <scratchpad>/wf1/char_export_test/ue_import_report.json
- <scratchpad>/wf1/char_export_test/ue_vs_blender.json
- <scratchpad>/wf1/char_export_test/burner_sockets.json
- <scratchpad>/wf1/char_export_test/probe_master.json
- <scratchpad>/wf1/char_export_test/subframe_check.json
- <scratchpad>/wf1/char_export_test/normals_roundtrip.json
- <scratchpad>/wf1/char_export_test/UEImport/UEImport.uproject
