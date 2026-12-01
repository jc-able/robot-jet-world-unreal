# Interfaces between builders (contract v2; change only through the lead)

Paths are absolute under `R = ~/RobotJetWorld`. UE asset paths start at `/Game/RobotJet/`. Spec: `docs/SPEC.md` v2.

## A. Ownership (write only your own paths)
| Agent | Owns (writes) | Reads |
|---|---|---|
| char_export | `Tools/blender/char/`, `SourceArt/character/` (except `loco/`) | master v5_rev5, film scripts, `Tools/reference/char_*` |
| char_locomotion | `Tools/blender/loco/`, `SourceArt/character/loco/` | `Tools/blender/char/rj_skeleton.py` (import, never edit), Tripo CLI |
| world_export | `Tools/world/`, `SourceArt/world/` | city.blend (read only), film scripts, `~/CretaceaBlackout/assets` (copy CC0 files) |
| audio | `Tools/audio/`, `SourceArt/audio/` | `~/RobotUltraBlender/sfx_orig`, `sfx/`, `sound/v5/orig_map.json` |
| fx | side project `~/RobotJetWorld_fx/` (Blueprint-only), `Tools/fx/` | engine templates, MegaJam fx tools (read only) |
| cpp_gameplay | `Source/`, `Config/DefaultEngine.ini`, `DefaultGame.ini`, `DefaultInput.ini`, `Tools/test/`, `docs/build/cpp_interfaces.md` | everything |
| ue_content | `Tools/ue/content/`, `Content/` (FX copied in from the side project) | every `SourceArt/` folder, C++ classes |
| lead | `docs/` (except cpp_interfaces.md), `Config/DefaultEditorPerProjectUserSettings.ini`, `Tools/ue/*.sh|py`, the robot project's devlog | all |

## B. Engine use
- Every compile / commandlet / -game run on the main project goes through the helpers, which take the exclusive lock and run
  in the BACKGROUND: `Tools/ue/build_editor.sh <tag>` (-> `Saved/BuildLogs/<tag>.{log,status,pid}`),
  `Tools/ue/run_py.sh <abs script> <tag>` (-> `Saved/PyLogs/`), `Tools/ue/run_game.sh <tag> render|null [args]`
  (-> `Saved/RJTest/`). Poll the `.status` file (`RUNNING` / `DONE rc=N`) with short calls. `Tools/ue/ue_lock.py --wait N cmd`
  for anything else (exit 75 = busy). Keep each run <= 10 min. Stop only PIDs from your own .pid files.
- Memgate gates are inside the helpers. Blender: headless, `--factory-startup`, gated. `df` >= 30 GB before imports/cooks.

## C. Character files (char_export, char_locomotion -> ue_content, cpp)
`SourceArt/character/`:
- `RJ_Character.fbx` — skeleton (691 bones: `root`, `body`, 17 group bones, 670 part bones, `ik_foot_l`, `ik_foot_r`) + 5 meshes
  (`SK_Robot43`, `SK_Stage41`, `SK_Stage42`, `SK_Stage34`, `SK_Jet32`) + `NoseBend` shape key on the robot mesh. Centimetres,
  axes per SPEC 1.1. Material slots `MS_Robot_0`..`MS_Robot_7`, `MS_S41`, `MS_S42`, `MS_S34`, `MS_Jet32`.
- `clips/<Clip>.fbx` animation-only, same skeleton, exported from a 120 fps scene, frame 0 = clip time 0 (no duplicated first
  frame), held poses as 2 identical keys over 0.5 s. Clip names (SPEC 1.3): `A_Run`, `A_FoldLevel_L`, `A_FoldLevel_R`,
  `A_FoldDive_R`, `A_FoldDive_L`, `A_JetPose`, `A_UnfoldFall`, `A_FallPose`, `A_LandRoll`.
- `clips/<Clip>.json` sidecar:
```json
{"clip": "A_FoldLevel_L", "fps": 120, "duration": 0.958, "frames_film": [522, 545], "carrier_speed": 20.5, "loop": false,
 "push_foot": "L", "takeoff_time": 0.343, "switch_t": 0.958,
 "phases": [{"t0": 0.0, "t1": 0.343, "kind": "ground"}, {"t0": 0.343, "t1": 0.958, "kind": "air"}],
 "boundaries": [{"t": 0.343, "kind": "takeoff", "centroid_above_root_cm": [452.0, 400.0]}],
 "end_body": {"pitch_deg": 0.0, "roll_deg": 0.0, "yaw_deg": 0.0},
 "stages": {"43": [[0.0, 0.6083]], "41": [[0.5667, 0.6917]], "42": [[0.65, 0.775]], "34": [[0.7333, 0.9417]], "32": [[0.9, 0.958]]},
 "events": [{"t": 0.083, "name": "footstep", "side": "L"}, {"t": 0.343, "name": "takeoff"}, {"t": 0.427, "name": "fold_start"},
            {"t": 0.843, "name": "lock"}, {"t": 0.885, "name": "ignite"}],
 "morph": {"NoseBend": [[0.0, 0.0], [0.14, 1.0]]},
 "centroid": [[0.0, 0.0, 0.0, 412.0], [0.0417, 0.0, 1.2, 415.0]],
 "foot_flat": {"L": [[0.0, 0.25]], "R": []},
 "notes": "..."}
```
  Stage intervals [on, off) in clip seconds from the fade edges (half frames). `centroid` rows = [t, x, y, z] cm relative to
  root every 1/24 s. Event names (fixed): `footstep`, `pushoff`, `takeoff`, `fold_start`, `lock`, `ignite`, `unfold_start`,
  `tuck`, `reach`, `touchdown`, `hand_plant`, `shoulder_hit`, `roll_contact`, `getup`, `plant`.
- `burner_sockets.json` — per socket: bone, location (cm, bone space), rotation (deg) with socket +X along the exhaust.
- `textures/` (basecolor / normal / mask R rough, G metal, B coat per stage) + `materials.json`; `verify/` sheets + verify.json.

`SourceArt/character/loco/`: `A_Idle`, `A_Walk`, `A_FallLoop`, `A_LandHeavy`, `A_LandLight` FBX + sidecars (same format).

## D. World files (world_export -> ue_content)
ALL files in FINAL UE world metres (Blender (x, y, z) -> UE (x, -y, z), then the city offset; nothing is offset later).
`SourceArt/world/terrain.json`:
```json
{"size": 4065, "quad_m": 4.0, "heightmap": "heightmap_4065.png", "z_min_m": -60.0, "z_max_m": 1600.0,
 "water_level_m": -1.5, "layers": {"Grass": "w_grass.png", "Rock": "w_rock.png", "Snow": "w_snow.png", "Sand": "w_sand.png"},
 "city_offset_m": [0.0, -950.0, 0.0], "spawn": {"loc_m": [0, 0, 0], "yaw_deg": 0},
 "water": [{"name": "Sea", "polygon_m": [[x, y], ...], "z_m": -1.5}, ...], "notes": "UE metres, X fwd, Y right, Z up"}
```
- Heightmap: 16-bit grey PNG, 0 = z_min, 65535 = z_max (linear). Column i = UE X -8128 + 4 i m; row j = UE Y -8128 + 4 j m.
- `city/` — FBX static meshes (metres) + `city_instances.json`:
  `[{"proto": name, "fbx": file, "collision": "RJ_World|RJ_Prop|RJ_Parapet|None", "cull_m": 0, "transforms": [[m00,m01,m02,tx, m10,m11,m12,ty, m20,m21,m22,tz], ...]}]`
  (3x4 matrices, UE metres, rotation+scale in the 3x3) + `city_meshes.json` (each static FBX with its collision class and
  Nanite flag) + `city_materials.json` (facade style table and simple material constants; vertex colours are LINEAR: R =
  variation, G = style index / 10) + `README.md`.
- `textures/` — CC0 textures with LICENCES.md.

## E. Audio (audio -> ue_content, cpp)
`SourceArt/audio/wav/*.wav` (48 kHz, 16-bit, pre-trimmed) and `SourceArt/audio/cues.json`:
```json
{"events": {"fold_air": [{"wav": "transform_5.wav", "delay": -0.042, "gain_db": 4.0, "pitch": 1.0}], "...": []},
 "loops": {"jet_roar": {"wav": "loop_jet_roar_cruise.wav", "gain_db": -12}, "...": {}},
 "rules": {"engine_pitch": [0.92, 1.12], "attenuation_inner_m": {"robot": 25, "jet": 25}}}
```
Cue keys (fixed): `footstep_hard`, `footstep_soft`, `footstep_snow`, `footstep_water`, `pushoff_ground`, `pushoff_roof`,
`jump`, `ack_fold`, `fold_ground`, `fold_air`, `lock_ground`, `lock_air`, `ignite_ground`, `ignite_air`, `ack_unfold`,
`airbrake`, `unfold`, `unfold_lock`, `engine_cut`, `landing`, `landing_heavy`, `landing_light`, `splash`, `roll`,
`roll_contact`, `skid_scrape`, `getup`, `wall_hit`, `flyby`.
Mapping (clip event, context) -> cue key, owned by cpp: `footstep` -> footstep_<surface>; `pushoff` -> pushoff_roof if a
dive variant else pushoff_ground; `fold_start` -> fold_air if the fold began in the air (ledge/jump) else fold_ground;
`lock` -> lock_air / lock_ground (same rule); `ignite` -> ignite_air / ignite_ground; `unfold_start` -> unfold;
`reach` -> unfold_lock; `touchdown` -> landing / landing_heavy / landing_light / splash by the landing branch, PLUS `roll`
at the same touchdown on the roll branch (the roll cue has its shoulder hit and contacts baked in); `shoulder_hit` -> nothing
(already in `roll`); `roll_contact` -> roll_contact only if more than 2 film frames (0.083 s) from the shoulder hit; `getup` ->
getup; the press -> ack_fold / ack_unfold; brake phase start -> airbrake; engine stop at the unfold -> engine_cut; `jump` on a
jump take-off; `wall_hit` on a jet or robot wall impact; `skid_scrape` on the jet scraping a surface (never a robot skid);
`flyby` at the predicted closest approach of the jet to the camera (its layers run up to 1.255 s ahead).
Layers play at event_t + delay on clip time (negative delays scheduled ahead, clamped at the clip start). cues.json may carry
extra keys (`variants`, `tag`, `anchors`, loop `drive` notes): parsers must ignore unknown keys.

## F. FX (fx -> ue_content, cpp)
`/Game/RobotJet/FX/`: `NS_Afterburner` (user `Level` 0..2.6, `Throttle` 0..1), `NS_FootDust`, `NS_SnowPuff`, `NS_Splash`,
`NS_Wake`, `NS_LandDust` (`Scale`), `NS_Debris` (`Scale`), `NS_Sparks` (`Rate`), `NS_ScrapeSparks`, `NS_JetWash`
(`Strength`, `bWater`), `NS_WindLines` (`Speed`; default off in game), decal material `M_Crack`. Built in
`~/RobotJetWorld_fx`; every material they use lives under `/Game/RobotJet/FX/`. ue_content copies them in.

## G. C++ classes (cpp_gameplay defines FIRST, compiles, documents in docs/build/cpp_interfaces.md; then ue_content fills)
- `URJClipData : UPrimaryDataAsset` — `Anim`, `Duration`, `CarrierSpeed`, `bLoop`, `PushFoot`, `TakeoffTime`, `SwitchT`,
  `Phases` (TArray<FRJPhase{T0,T1,bAir}>), `Boundaries` (TArray<FRJBoundary{T, Kind, CentroidBefore, CentroidAfter}>),
  `StageOn` (TArray<FRJStageInterval{Stage, T0, T1}>), `Events` (TArray<FRJClipEvent{T, Name, Side}>), `NoseBend`
  (TArray<FVector2D>), `Centroid` (TArray<FVector4f> or TArray<FRJCentroidKey{T, Loc}>), `FootFlat`, `EndBodyRot`.
  One per clip at `/Game/RobotJet/Data/Clips/DA_<Clip>`.
- `URJGameConfig : UPrimaryDataAsset` at `/Game/RobotJet/Data/DA_GameConfig` (path fixed in C++; cooked via
  DirectoriesToAlwaysCook=/Game/RobotJet/Data) — meshes, clip assets by role, audio cues, FX systems, tuning numbers.
- `URJAudioCues : UPrimaryDataAsset` — `Events` (name -> layers `FRJSoundLayer{Sound, Delay, GainDb, Pitch}`), `Loops`.
- `ARJInstanceActor : AActor` — HISM components; `AddMeshInstances(UStaticMesh*, TArray<FTransform>, FName CollisionProfile,
  float CullDistance)` callable from Python.
- `URJEditorLib : UBlueprintFunctionLibrary` — WITH_EDITOR `SetWorldPartitionStreaming(UWorld*, bool)` (and anything else
  the content build needs that Python cannot reach), callable from editor Python.
- Collision profiles in DefaultEngine.ini: `RJ_World`, `RJ_Prop`, `RJ_Parapet`, `RJ_Water` (SPEC 2.8), and trace channels
  for the robot/jet/camera as cpp chooses (documented in cpp_interfaces.md).
All UPROPERTYs `EditAnywhere, BlueprintReadWrite`; structs `BlueprintType`.
