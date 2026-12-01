# C++ interfaces (cpp_gameplay -> ue_content, lead)

Module `RobotJetWorld` (`/Script/RobotJetWorld`). Headers in `Source/RobotJetWorld/Public/`. Python names: UE converts to
snake_case and drops the `b` of bools (`bLoop` -> `loop`, `bAir` -> `air`). These names are stable: later changes only ADD.

## Data classes (INTERFACES G)

### `URJClipData : UPrimaryDataAsset` (`RJClipData.h`) -> `unreal.RJClipData`
One per clip at `/Game/RobotJet/Data/Clips/DA_<Clip>` (e.g. `DA_A_FoldLevel_L`).
| C++ | Python | Type | From the sidecar |
|---|---|---|---|
| `Anim` | `anim` | UAnimSequence | the imported clip |
| `ClipName` | `clip_name` | Name | `clip` |
| `Duration` | `duration` | float s | `duration` |
| `Fps` | `fps` | float | `fps` (120) |
| `FramesFilm` | `frames_film` | Vector2D | `frames_film` |
| `CarrierSpeed` | `carrier_speed` | float **cm/s** | `carrier_speed` (m/s) **x 100** |
| `bLoop` | `loop` | bool | `loop` |
| `PushFoot` | `push_foot` | Name "L"/"R"/"" | `push_foot` |
| `TakeoffTime` | `takeoff_time` | float s, -1 = none | `takeoff_time` |
| `SwitchT` | `switch_t` | float s, -1 = none | `switch_t` |
| `Phases` | `phases` | Array[`RJPhase(t0, t1, air)`] | `phases` (`kind == "air"` -> air=True) |
| `Boundaries` | `boundaries` | Array[`RJBoundary(t, kind, centroid_before, centroid_after)`] | `boundaries` (`centroid_above_root_cm` = [before, after], cm) |
| `StageOn` | `stage_on` | Array[`RJStageInterval(stage, t0, t1)`] | `stages` (one row per interval; stage = int 43/41/42/34/32) |
| `Events` | `events` | Array[`RJClipEvent(t, name, side)`] | `events` (side "" when absent) |
| `NoseBend` | `nose_bend` | Array[Vector2D(t, weight)] | `morph.NoseBend` |
| `Centroid` | `centroid` | Array[`RJCentroidKey(t, loc=Vector(x,y,z))`] | `centroid` rows [t, x, y, z] (cm, sidecar axes as-is; C++ flips y) |
| `FootFlat` | `foot_flat` | Array[`RJFootFlat(side, t0, t1)`] | `foot_flat` (one row per interval) |
| `EndBodyRot` | `end_body_rot` | Rotator(pitch, yaw, roll) deg | `end_body` (`unreal.Rotator(roll=, pitch=, yaw=)` - pass by keyword) |
| `Notes` | `notes` | str | `notes` |

### `URJAudioCues : UPrimaryDataAsset` (`RJAudioCues.h`) -> `unreal.RJAudioCues`
| C++ | Python | Type |
|---|---|---|
| `Events` | `events` | Map[Name, `RJSoundLayers(layers=[RJSoundLayer(sound, delay, gain_db, pitch, variants)])`] keyed by the fixed cue keys |
| `Loops` | `loops` | Map[Name, `RJLoopCue(sound, gain_db)`] (cues.json loop keys, e.g. `jet_roar`) |
| `EnginePitch` | `engine_pitch` | Vector2D (rules.engine_pitch) |
| `AttenuationInnerRobotM` / `AttenuationInnerJetM` | `attenuation_inner_robot_m` / `..._jet_m` | float metres |
| `Attenuation` | `attenuation` | optional USoundAttenuation |
Loop keys: the cues.json loop names (listed under "Runtime expectations" below); missing = silent.
**m1fix (added):** `RJSoundLayer.variants` (Array[SoundBase]) = the cues.json layer's `variants` list (all of them, in order,
including the one in `wav`); C++ rotates them per trigger, per layer. Empty = `sound` every time. ue_content's import: set
`sound` = the `wav` file as now and `variants` = every file of the layer's `variants` list.

### `URJGameConfig : UPrimaryDataAsset` (`RJGameConfig.h`) -> `unreal.RJGameConfig`
FIXED path `/Game/RobotJet/Data/DA_GameConfig` (cooked by `+DirectoriesToAlwaysCook=(Path="/Game/RobotJet/Data")`).
Every slot may be empty (C++ uses placeholders).
- Meshes: `mesh_robot43`, `mesh_stage41`, `mesh_stage42`, `mesh_stage34`, `mesh_jet32` (USkeletalMesh).
- Clips (URJClipData): `run`, `walk`, `idle`, `fold_level_l`, `fold_level_r`, `fold_dive_l`, `fold_dive_r`, `jet_pose`,
  `unfold_fall`, `fall_pose`, `fall_loop`, `land_roll`, `land_heavy`, `land_light`.
- Audio: `audio_cues` (URJAudioCues), `master_submix` (USoundSubmix), `master_limiter` (USoundEffectSubmixPreset; added to
  the main submix at BeginPlay).
- FX (UNiagaraSystem): `afterburner`, `foot_dust`, `snow_puff`, `splash`, `wake`, `land_dust`, `debris`, `sparks`,
  `scrape_sparks`, `jet_wash`, `wind_lines`; `crack_decal` (UMaterialInterface).
- `surface_by_phys_mat`: Map[Name, `unreal.RJSurface.HARD|SOFT|SNOW|WATER`] keyed by physical material ASSET NAME.
- `tuning`: Map[Name, float] optional overrides (names = URJTuning property names, e.g. `JetCruise`).

### `ARJInstanceActor : AActor` (`RJInstanceActor.h`) -> `unreal.RJInstanceActor`
- `add_mesh_instances(mesh, transforms: Array[Transform] (world, cm), collision_profile: Name, cull_distance: float cm) -> int`
- `add_mesh_instances_flat(mesh, matrices_3x4_metres: Array[float] (12 per instance, city_instances.json rows as-is,
  UE metres), collision_profile, cull_distance) -> int`
- `clear_all_instances()`, `get_total_instance_count() -> int`.
One HISM per (mesh, profile, cull) on the actor, reused across calls; saved with the level. Profile `None` = NoCollision.

### `URJEditorLib` (`RJEditorLib.h`) -> `unreal.RJEditorLib`
- `set_world_partition_streaming(world, enable: bool) -> bool` (WITH_EDITOR; then save the level).
- `get_world_partition_streaming(world) -> bool`.
- `add_skeleton_socket(skeleton, socket_name, bone_name, relative_location (cm, bone space), relative_rotation (deg)) -> bool`
  (Burner_L / Burner_R / Burner_C; save the skeleton afterwards).
- `set_skeletal_mesh_bounds_scale(mesh, scale) -> bool` (1.5 per SPEC 1.2).

### `URJTuning` (`RJTuning.h`) - config section `[/Script/RobotJetWorld.RJTuning]` in `Config/DefaultGame.ini`
Switches: `bUnfoldAtAnySpeed` (Q1 b), `bStandingHopFold` (Q2 b), `bArcadeTurning` (Q5 b), `bJumpEnabled`, `bWindLines`,
`bPullUpAssist`. Plus the numbers of SPEC 2 (cm, cm/s, s, deg).

## Collision (Config/DefaultEngine.ini; SPEC 2.8)
| Channel | Kind | Use |
|---|---|---|
| `RJRobot` = ECC_GameTraceChannel1 | object | robot capsule (profile `RJ_RobotPawn`) |
| `RJJet` = ECC_GameTraceChannel2 | object | jet sphere (profile `RJ_JetPawn`); also traced for jet/camera height over land AND water |
| `RJCamera` = ECC_GameTraceChannel3 | trace | spring-arm probe |
| `RJGround` = ECC_GameTraceChannel4 | trace | robot ground, foot IK, AGL (ignores props, parapets, water) |
All four default to Block.

| Profile | Object type | Robot | Jet | Camera | Ground trace | Use |
|---|---|---|---|---|---|---|
| `RJ_World` | WorldStatic | block | block | block | block | terrain, buildings, tower, walls, big roof structures |
| `RJ_Prop` | WorldDynamic | overlap | overlap | ignore | ignore | cars, trees, lamps, signals, furniture, small roof props |
| `RJ_PropBig` | WorldDynamic | overlap | overlap | block | ignore | big props that should stop the camera |
| `RJ_Parapet` | WorldStatic | ignore | block | block | ignore | parapets |
| `RJ_Water` | WorldStatic | ignore | block | ignore | ignore | water surfaces (Visibility ignored too) |
| `RJ_WadeVolume` | WorldDynamic | overlap | ignore | ignore | ignore | box from the water surface down to the bed where <= 3 m deep |
| `RJ_RobotPawn`, `RJ_JetPawn` | RJRobot / RJJet | - | - | - | - | C++ only |
Static meshes / HISMs get these by `collision_profile` name (Python: `comp.set_collision_profile_name("RJ_World")`).
Prop overlaps need `generate_overlap_events` (ARJInstanceActor sets it).

## Classes and paths
- Game mode `/Script/RobotJetWorld.RJGameMode` (`GlobalDefaultGameMode` in DefaultEngine.ini; set it as the map's
  GameMode override too: `unreal.RJGameMode`). Pawn `ARJCharacter`, controller `ARJPlayerController`.
- `ARJCharacter` component tree (SPEC 3): `CollisionCylinder` (capsule 160/400) -> `MeshPivot` -> `CharacterMesh0`
  (= SK_Robot43 leader, (0,0,-400), yaw -90, AlwaysTickPoseAndRefreshBones) -> `Stage41`, `Stage42`, `Stage34`, `Jet32`
  (followers, identity, SetLeaderPoseComponent). `Boom` (spring arm on the capsule) -> `Cam`. Meshes come from DA_GameConfig at
  BeginPlay, so the map only needs a PlayerStart.
- Maps: GameDefaultMap = L_World since m2 (L_Test scenarios force it with `-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test`, done by run_scenarios.sh). On /Engine/Maps/Entry (or with -rjtestfloor) the game mode builds a placeholder layout.
- Burner sockets expected on the Skeleton: `Burner_L`, `Burner_R`, `Burner_C`.
- Audio master submix (DefaultEngine.ini, ON since m1fix): `MasterSubmix=/Game/RobotJet/Audio/SM_Master.SM_Master`; the game mode
  adds `master_limiter` at runtime only when the configured master submix is not DA_GameConfig's `master_submix` (no double limiter).

## Test harness (SPEC 8)
Flags (ARJGameMode): `-rjbot=<scenario>`, `-rjlog=<file>` (per-frame CSV; relative = `Saved/RJTest/`), `-rjshots=<dir>
-rjshotevery=<s>` (render runs), `-rjquit=<s>`, `-rjspawn=<PlayerStart tag or name>`, `-rjmap=<map>`, `-rjtestfloor`
(placeholder floor/tower/wall, also built automatically on /Engine/Maps/Entry), `-nowrite` (never save user settings; implied by
-rjbot). Deterministic with `-FPS=60 -Deterministic` (run_game.sh default).
m1fix: `-rjspawn=water` (no PlayerStart with that tag: start at (38000, 0, 405) cm on L_Test, facing +X, 20 m before the water
strip); `-rjslatepad` (probe_pad feeds a synthetic controller through FSlateApplication, the path a real pad takes, instead of
bot input); scenario `padtest` (always Slate: run, turn, Y fold, boost, pitch, right-stick look + recentre, Y unfold, View reset;
logged `RJTEST ... PADTEST <step> OK|FAIL` and `PADTEST PASS|FAIL n/N`). Hitch lines `RJTEST ... hitch first <fold_start|ignite|
touchdown>: max real frame X ms (limit 33)` (render runs; meaningless with -nullrhi).
Scenarios: `film`, `street_folds`, `standstill`, `blocked_dash`, `ledge_fold`, `jet_tour` (pad), `unfold_low` (3/5/8 m, -10 m/s),
`unfold_high` (10/50/150/500 m), `landings` (15/25/40 m/s down + < 50 m clear), `turns`, `water` (L_Test strip), `slopes`
(L_World), `probe_kb`, `probe_pad` (held-input probes; add `-rjshots=<dir> -rjshotevery=0.3` in a render run), `relatch`.
They use L_Test's layout (= the placeholder's): tower roof spawn (-40, 0, 240) m facing +X, street area around (-1500, 600) m,
wall at (-1500, 800) m, water strip x 400-440 m.
CSV columns: frame,t,dt,mode(0 Robot 1 Dash 2 Fold 3 Jet 4 JetBrake 5 Unfold 6 Fall 7 Land),clip,clip_t,stages(bit 1=43 2=41 4=42
8=34 16=32),cx,cy,cz (posed visible centroid, cm),c_speed_h,vz,pitch,roll,yaw (world attitude of the mesh pivot),agl,speed_h,speed,
in_mx,in_my,in_lx,in_ly,in_boost,in_brake,in_tf,pad,land(1 Roll 2 Light 3 Heavy 4 Water 5 Stagger),pitch_input,torso_yaw,torso_roll,
ax,ay,az (actor),mz (pivot offset z),events,cues, **m1fix (appended):** cam_yaw,cam_pitch (boom world rotation),vel_yaw (horizontal
velocity yaw, actor yaw when slow),lean_vis (visible lean deg),real_ms (wall-clock frame time),latched (move input latched).
Tools: `Tools/test/run_scenarios.sh <prefix> [scenario:quit ...]` (all of them in sequence, then the rule check),
`Tools/test/check_rules.py <csv...> [--json out]` (SPEC 4 rules 1-8; 4 is reported; rule 8 on the 1/24 s grid since m1fix),
`Tools/test/summarize.py <csv>`, `Tools/test/follow_report.py <probe.csv>` (camera-to-velocity yaw per held-input segment),
`Tools/test/contact_sheet.py <shots_dir> <out.png> --csv <log> [--t0 --t1 --every --cols]` (<= 1600 px, labelled tiles).

### m1fix tuning added to `URJTuning` (DefaultGame.ini section; defaults in the header)
`MaxVisibleLeanDeg` 20 (soft knee from 14; physics lean stays atan(a_lat/g) <= 31), `WalkPhaseOffset` 0.0833, `StopPlantSpeed` 440,
`FootLockMax` 60 cm (0 = stance-foot lock off), `DiveEdgeDist` 900 (was 300), `DiveSwitchPastEdge` 300, camera `FollowAfterMove`
0.5 s, `FollowAfterLook` 1.5 s, `FollowRateDeg` 90, `FollowEaseIn` 0.25 s, `FollowGain` 4.5 /s, `MoveRelatchDeg` 30.

## Runtime expectations on content (for ue_content / fx / audio)
- Burner Niagara components attach to sockets `Burner_L`, `Burner_R`, `Burner_C` on the skeleton (found on SK_Jet32); user
  floats `Level` (0..2.6) and `Throttle` (0..1). No sockets = no burners (logged as `burners=0`).
- FX user floats set by C++: `Scale` (FootDust, SnowPuff, Splash, LandDust, Debris), `Rate` (Sparks, ScrapeSparks),
  `Strength` + `bWater` (JetWash, as floats 0/1).
- Morph target name on SK_Robot43: `NoseBend`.
- Surfaces: `surface_by_phys_mat` keyed by physical material asset name; water = an RJ_Water hit above the RJGround hit.
- Loop keys read from URJAudioCues.Loops (= cues.json): `jet_roar`, `jet_roar_bright`, `turbine_whine`, `whistle_idle`,
  `whistle_high`, `engine_sub`, `jetbed_original`, `wind_fall`, `air_rush`, `robot_idle_hum`, `walk_servo`, `city_street`,
  `wind_gusts_high`. Event cue keys per INTERFACES E v2.1 (incl. `roll` at a roll touchdown, `engine_cut`, `flyby`,
  `wall_hit`, `skid_scrape`, `jump`).
- Maps (m2): GameDefaultMap/EditorStartupMap = `/Game/RobotJet/Maps/L_World.L_World`; MapsToCook L_World + L_Test (+ Entry).

## m2 additions (gameplay fixes after the M1 verification)
- **DA_GameConfig `foot_grass`** (UNiagaraSystem, optional): the PM_Soft footstep/landing puff. Empty = C++ loads
  `/Game/RobotJet/FX/NS_FootGrass` if it exists, else a small NS_FootDust. Surfaces: `surface_by_phys_mat` first, else the
  physical material's own name (`Snow`, `Water`, `Soft`/`Grass`/`Dirt`/`Sand` -> soft), else hard. Soft = grass puff + a light
  NS_LandDust (x0.3) on landings, never the full brown cloud; Snow = NS_SnowPuff; Water = NS_Splash (+ NS_Wake on landings);
  Hard = NS_FootDust / NS_LandDust (+ debris, crack decal on heavy).
- **Landing dust `Scale`** = sqrt(vz / 8 m/s) clamped 0.5-3, capped at min(DustMaxScale 2, 0.8 x camera height above the ground /
  DustRisePerScale 400 cm): fx's cloud should rise <= ~4 m per unit Scale. Dusty touchdowns (> 6 m/s down) pull the camera back /
  up by up to 25 % for ~1 s.
- **Landing branch (vertical speed first):** > 12 m/s down: heavy below 12 m/s forward (A_LandHeavy, the forward speed braked
  to 0 over `HeavyBrakeTime` 0.25 s, no steering), else the roll with impact effects scaled by vz (heavy if the roll has no room);
  <= 12 down: roll at >= 12 forward after an unfold or an impact >= 6 m/s down (light without room), else light.
- **Air wall hits:** a falling / folding / unfolding robot hitting a wall keeps `WallTangentKeep` 0.7 of the horizontal tangential
  speed and bounces off at `WallRestitution` 0.3 of the normal speed; NS_ScrapeSparks, `wall_hit`, camera kick, a body-roll tumble
  (spring) and A_FallLoop. Logged as event `wall_hit`.
- **Turn-first cornering:** input > `CornerDeg` 30 off the velocity -> brake (14 m/s^2) toward `CornerSpeed` 7.5 m/s and turn
  (>= 45 deg/s at 0.6 g), re-accelerate within `CornerExitDeg` 15; at <= `PivotSpeed` 4 m/s the turn is a walk-speed pivot at
  `PivotRateDeg` 240. From rest the robot turns from its facing (no instant flip). Lean fades in from `LeanFadeLo` 4 to
  `LeanFadeHi` 14 m/s. Reversals from a standstill (input > 120 deg from the facing): the camera follow starts after
  `FastFollowDelay` 0.1 s at `FastFollowRateDeg` 220.
- **Exposure** (camera post-process overrides): bias `ExposureBiasStreet` -> `ExposureBiasHigh` with altitude, auto-exposure
  brightness clamped to [`ExposureMinEV`, `ExposureMaxEV`] (EV100, extended range). Values in DefaultGame.ini.
- **Rendering** (DefaultEngine.ini): Lumen GI + reflections (software), `r.Shadow.Virtual.Enable=1`, mesh distance fields, Nanite.
- **Test starts:** `-rjspawn=<tag>` = a PlayerStart with that tag (Roof, Street, Forest, Mountain, Canyon, Coast), else a row of
  `SourceArt/world/test_starts.json` (`[{tag, loc_m: [x,y,z] (feet, UE metres), yaw_deg, air?}]`, `{"starts": [...]}` or
  `{tag: {...}}` all accepted). Ground starts are snapped (capsule centre = ground + 405 cm); `Canyon` (or `air: true`) starts
  the jet at 80 m/s.
- **Scenarios added:** `forest_run` (Forest start: run, turns, reversal, walk, stop on the hills), `mountain_pass` (jet 1.5 km
  before the Canyon / Mountain start, terrain-following ~70 m AGL at 140-190 m/s through the canyon; ~40 s), `exposure` (Street
  start: auto exposure 3 s, then fixed EV 0..11 in 1 s steps, `RJTEST exposure step EV x done`), `slopes` now starts on the Forest
  start. `landings` adds ~20 m/s-down cases at 5 and 10 m/s forward (heavy) and 8 m/s down at 15 m/s forward (roll).
  run_scenarios.sh: items `scenario:quit[:T|W]` (forest_run, mountain_pass, slopes default to L_World).
- **Hitch lines** skip the frame that requested a screenshot and the two after it.
- **check_rules.py**: rule 9 landing branch (+ heavy at < 0.5 m/s 0.30 s after touchdown), rule 10 air wall hit keeps >= 25 % of
  the speed, rule 11 report = longest |visible lean| > 15 deg below 12 m/s.
- On the ground, height changes beyond a ~31 deg slope at the current speed (step-ups, bumps) go into the eased mesh-pivot
  offset (no vertical pops on rough terrain).
- **Exposure numbers (measured, `-rjbot=exposure`):** L_World street frames auto-expose to ~EV -1 (sun 10 lux) and lift the
  sunlit asphalt to sRGB ~151-170; fixed EV 0 gives ~109, EV 1 ~69. Shipped: `ExposureMinEV=0`, `ExposureMaxEV=8`,
  `ExposureBiasStreet=0`, `ExposureBiasHigh=-0.5` (DefaultGame.ini). Film street frame t=21: asphalt 109-123, sidewalk 138
  (was 151-164 vs 169). The asphalt/sidewalk ratio itself is the street materials' (world).
- `-rjat=x,y,z[,yaw]` (UE metres, feet) overrides every test-start tag. test_starts.json `ground: false` = an air start.
- A slow robot (< PivotSpeed) turns from its own heading (`URJMovement::HeadingDir`), so pressing into a wall no longer locks
  the turn to the wall-slide direction.

## m3 polish additions (gameplay fixes before JC plays)
- **Default spawn:** without `-rjspawn` the game mode picks the PlayerStart tagged `Roof` (SPEC 5 spawn), never a random one of
  L_World's test starts. `-rjspawn=<tag>` is unchanged.
- **Air test starts:** test_starts.json is read for every tag, also when a PlayerStart carries it: `ground: false` (or
  `air: true`) = an AIR start (the jet at 80 m/s, e.g. `Vista`); the PlayerStart keeps the location and yaw.
- **Spawn:** a standing test start within 1.2 m of the ground is put on it and stands at once (idle, walking mode): no fall
  pose, no settle landing, no dust. A landing with < 3.5 m/s down and < 1.5 m/s forward within 0.5 s of a placement / fall start
  is a settle (no clip, cue or effect). The
  pre-warm effects spawn 500 m below the start at 1/100 scale and go back to the pool after 0.25 s (`URJFxComponent::PreWarmComps`).
- **Spawn look (render runs):** the 5 character meshes force their textures resident (`bForceMipStreaming`,
  `bForceMiplevelsToBeResident`, `PrestreamTextures`); `ARJCharacter::IsLookReady()` = every texture fully streamed and every
  material's game-thread shader map complete (or `LookWaitMax` 10 s real; always true without a renderer). The HUD fade holds
  black until then; bots start then and `-rjquit` moves by the wait (`RJTEST ... bot starts after the look is ready`). Logged:
  `RJTEST t=.. look ready after X s real (textures not streamed N, materials compiling M)`.
- **Ground wall hits** (`URJMovement::PhysWalking`): a walking robot meeting a wall keeps its tangential speed (head-on hits
  lose up to `GroundWallTangentKeep` 0.85 of it) and bounces at `GroundWallRestitution` 0.3 of the into-wall speed when that is
  >= `GroundWallStaggerSpeed` 6 m/s (robot / landing modes only; folds and dashes keep the engine slide). The pawn: from
  `GroundWallBrushSpeed` 2.5 m/s scrape sparks + `wall_hit` (volume by speed) + event `wall_hit`; a hard hit that leaves
  < 6.6 m/s along the wall = a **stagger** (Land mode, land kind 5 Stagger, A_LandLight's absorb from 0.002 s so no landing cue,
  facing held, body kick back + roll by the shoulder, the bounce brakes out, the player may turn away from `WallTurnAwayTime`
  0.3 s, ends after `WallStaggerTime` 0.55 s); a fast oblique hit runs on along the wall with a shoulder bump. While the capsule
  touches a wall the input part into it is dropped (`FilterWallInput`: along the wall at an angle, stand idle head-on; 4 m look
  for 2.5 s after a stagger): never running in place against a wall.
- **Body kick:** a damped spring (pitch + = forward, roll, z) on top of the lean, fed over 0.1 s (no velocity step of the
  visible centroid).
- **Visible lean** = atan(lateral acceleration of the ACTUAL horizontal velocity / g) (frame-to-frame turn of the velocity,
  smoothed 12/s), no longer the movement component's intended turn: a wall slide whose input turns into the wall does not lean.
- **Landings at speed without the roll** (`ERJLand::Stumble` = 6, new, appended): > 12 m/s down at >= 12 m/s forward without
  room = a forward stumble: the walk/run locomotion in phase (a foot plants at the touchdown), heavy impact effects, a body kick
  forward + dip, the speed shed linearly over `StumbleTime` 1.0 s (<= 20.5 m/s^2), then run (`StumbleExitSpeed` 7.5 m/s with
  input) or the planted stop. Light landings above 4.4 m/s forward run on in the locomotion with a dip (land kind 2, speed and
  steering kept) instead of the in-place A_LandLight. Their touchdown cue (`landing_light` / `landing` / `landing_heavy`) and
  event are emitted by the pawn (no clip event). Land leads for these use A_Run's footfall centroid. Only the roll takes
  RollPathClear's turned heading.
- **FX:** footstep / landing dust, debris and chips spawn with yaw = travel direction; NS_SnowPuff (no Scale input) is scaled
  as a component (steps 0.5-2, landings 0.75-3). `DA_GameConfig.foot_grass` is filled by make_config.py (`NS_FootGrass`).
- **Hitch lines:** `max real frame n/a (every frame was next to a screenshot)` when shots every 2nd frame skip them all; else
  the value plus the number of frames measured.
- **Test:** scenario `wall_hit` (L_Test blocked-dash wall: head-on at 20.5 m/s then forward held + turn left, 50 deg, 78 deg
  graze); `landings` case 7 = the stumble (16 m/s down at 20.5 forward, the wall 28 m past the touchdown). check_rules: rule 9
  accepts the stumble for > 12 down / >= 12 forward and checks it (<= 25 m/s^2 over 0.1 s, <= 50 % within 1.3 s, locomotion
  clips only); rule 12 ground wall hit (no dead stop: >= 15 % of the speed kept the frame after; never 0.5 s running in place
  with input); placements 10-30 m apart count as teleports.
- Tuning added (DefaultGame.ini section, defaults in RJTuning.h): `GroundWallStaggerSpeed` 600, `GroundWallBrushSpeed` 250,
  `GroundWallRestitution` 0.3, `GroundWallTangentKeep` 0.85, `WallStaggerTime` 0.55, `WallTurnAwayTime` 0.3, `WallKickPitch` 90,
  `StumbleTime` 1.0, `StumbleExitSpeed` 750, `LookWaitMax` 10.
- Build: the module now depends on `RHI` (GMaxRHIShaderPlatform for the material check).

## m4 additions (last round before JC sees the capture)
- **Facing never steps** (`ARJCharacter::TurnFacing`, `URJTuning::FacingMaxRateDeg` 540 deg/s = 9 deg per 60 fps frame): the
  body yaw turns toward the velocity heading at most this fast on foot above the walk-speed pivot (a wall graze turned it up to
  76 deg in one frame), in the fall / unfold (was = velocity heading every frame), in the landing roll and at the touchdown.
  Walk-speed pivots (< `PivotSpeed`) keep their `PivotRateDeg` 240 turn (well inside the limit).
- **Air wall hit keeps the facing:** `HandleAirWallHit` sets `bAirWallHold`; while it is set a rebound more than
  `BackDriftDeg` 100 off the facing is a backward drift and the body faces against it (toward the wall) instead of turning onto
  the reflected velocity (was a 180 deg flip in one frame, then a landing facing the camera). An oblique hit (rebound < 100 deg
  off) turns onto the new heading at the rate limit. Cleared at the landing, a placement, or entering Jet / Robot / Dash.
- **Backward-drift landing** (after an air wall hit, >= 0.5 m/s horizontal, > 100 deg off the facing): lands facing the wall
  (`bHoldFacing`: TickRobot leaves the yaw alone until the landing ends). > `HeavyMinVz` down = the heavy landing (the drift
  brakes to 0 over `HeavyBrakeTime`, land kind 3, rule 9 unchanged); else a wall stagger from the touchdown (land kind 5,
  A_LandLight from the overshoot so the `landing` cue plays, drift braked out, the player may turn away after
  `WallTurnAwayTime`). Water landings are unchanged.
- **Tree trunks** (collision profile containing `Trunk`, m4_world's `RJ_Trunk`: blocks RJRobot only): `URJMovement::PhysWalking`
  slides the robot around a trunk instead of the wall bounce / stagger: the speed is kept along the trunk's tangent, scaled
  from 1.0 (graze) to `TrunkSlideKeep` 0.85 (head-on), plus 0.6 m/s off the bark. The side: the player's own input direction
  (`URJMovement::InputDir`, set by TickRobot before the wall filter) first, the contact's tangent second; a further trunk
  during the swerve keeps the same side (left / right of the input). Then (`bTrunkSwerve`, until the velocity is within
  `CornerExitDeg` of the input after >= 0.3 s, at most `TrunkGraceTime` 1.2 s) the run swerves back onto the input at up to
  `TrunkRecoverRateDeg` 300 deg/s with no cornering brake, and the body faces the input meanwhile (a sidestep; not when the
  slide sent it more than 100 deg off the input).
  - **Pocket** (a 2nd / 3rd trunk hit within 0.25 s of the last: two trunks closer than the 3.2 m capsule, each tangent
    leading into the other): step out sideways, the same way across the input (+ a quarter of the two normals' bisector), at
    >= 5 m/s, held `TrunkPocketHold` 0.3 s (no turn, no brake), then the swerve. A 4th hit within 0.25 s = stuck: the plain
    wall response (bounce + stagger; the player turns away).
  - `FilterWallInput` turns input into a touched trunk along its tangent; if that way is blocked too (a trunk next to a wall)
    the robot stands. **Blocked fallback** (TickRobot, Robot mode): input held and a walk / run wanted but < 0.5 m/s ground
    speed for 0.3 s (whatever the sweeps miss) = stand idle until the input turns > 30 deg away or is released.
  - The pawn: a shoulder bump + light camera kick, `wall_hit` cue at 25-60 % volume, events `wall_hit trunk`; no stagger, no
    sparks.
  - forest_run (L_World, m4_world's forest efdaef0, 38 s, -FPS=60): 13 trunk hits; single trunks: deflected, back on the input
    heading at full speed within 0.20-0.32 s (min 12.6-17.0 m/s); pockets at 19.0 s and 21.2 s: min 6.9 / 4.3 m/s, 20.5 m/s
    again ~1.9 s later; a 3-trunk cluster at 29.9-30.3 s ends in the stuck fallback (min 1.1 m/s). 484 m covered (522 m before
    the trunks had collision), 0.6 s with input below 3 m/s (0.2 s before). check_rules 1-13 pass. Sheet:
    `Saved/RJTest/m4c_trunk_sheet.jpg`.
- **Walk / run label hysteresis** (TickLocomotionAnim): the dominant clip (events, centroid source) flips to A_Run at run
  weight >= 0.58 and back to A_Walk at <= 0.42 (was 0.5 both ways: cornering at ~9.6 m/s flipped it back and forth, a 5 cm
  centroid step each time, rule 8).
- **Walk-speed pivot facing** is rate limited too (`TurnFacing`, the pivot itself turns at `PivotRateDeg` 240): entering the
  pivot band with the facing elsewhere (after a trunk sidestep) turned the body up to 143 deg in one frame.
- **`-rjnocard`** (ARJHUD): hides only the control card. The spawn fade, speed / height readout, jet aim circle + nose cross,
  transform pip and TURN BACK stay (use it for captures instead of `showhud`, which also hid the fade, readout and aim circle).
- **Log:** a test placement / reset (`TestPlaceRobot`, `TestPlaceJet`, `R`) adds the event `teleport` to the next CSV row.
- **check_rules rule 13** (facing step): the forward vector of the logged world attitude may turn <= 30 deg between frames
  (a vector: a gimbal flip of the Euler yaw near +-90 deg pitch is no turn); skipped: walk-speed pivots (on foot, both frames
  < 4 m/s), `teleport` rows + 2 and position jumps, t < 0.25 s; across a switch between a clip-posed mode (Robot, Dash, Fold,
  Land: upright pivot, the body rotation is in the clip) and a pivot-posed one (Jet, JetBrake, Unfold, Fall) only the heading
  is compared. Old v2 logs: FAIL at landings 36.67 s (179 deg, the air wall hit) and the probe_kb / wall_hit grazes (46-76 deg).
- Tuning added (DefaultGame.ini section, defaults in RJTuning.h): `FacingMaxRateDeg` 540, `BackDriftDeg` 100,
  `TrunkSlideKeep` 0.85, `TrunkGraceTime` 1.2, `TrunkRecoverRateDeg` 300, `TrunkPocketHold` 0.3.

## P40 additions (JC's notes of Fri Nov 27, 8:39 AM: unfold at speed, the roll carries the friction, afterburner + sonic boom)
- **No brake phase:** the unfold press starts `A_UnfoldFall` at once at the jet's current speed (Q1's alternative is the only
  behaviour; `bUnfoldAtAnySpeed`, `UnfoldMaxSpeed`, `UnfoldBrakeG` are kept for old ini files and ignored; mode 4 `JetBrake`
  and the `airbrake` cue are no longer used). Nose pitch held to the reach pose as before (rules 2 / 7).
- **No horizontal air drag:** `URJMovement::bFallDrag` now drags the VERTICAL speed only (terminal `TerminalSpeed` 45 m/s);
  after an unfold the air steering only turns the path (`URJMovement::bSteerKeepsSpeed`): the horizontal speed is held through
  the unfold, the fall and the touchdown (measured: 80.0 / 147.5 / 292 m/s at the press = at the touchdown = at the first roll
  contact).
- **The roll carries the friction** (`TickLand`, roll branch): touchdown -> hand plant at rate v / carrier (<= `RollDiveRateMax`
  8: the planted landing foot does not skid up to ~165 m/s); a touchdown faster than `RollChainSpeed` 28 m/s decelerates from the
  first roll contact (the hand plant; event `roll_friction`) at `RollFrictionBase` 30 m/s^2 + `RollFrictionPerSpeed` 0.25 /s x v
  until run speed; while the roll is still faster than 28 m/s at `RollChainLoopEnd` 0.69 (before the get-up plant) it crossfades
  (`RollChainBlend` 0.12 s) back to `RollChainLoopStart` 0.30 (the dive) = the roll chain (event `roll_chain`; the `roll` cue
  per roll, its layers on clip time; dust + scrape sparks + a light camera kick at every shoulder hit; scrape sparks every ~9 m
  of slide, 0.03-0.09 s, while it slides); then the get-up into the run at run speed (rate <= 1.4 x 20.5 m/s: the feet never skid). Rolls from
  <= 28 m/s keep their touchdown speed exactly (as before). A hit taking > 30 % of the roll's CURRENT speed = stagger.
  Measured (L_Test, centroid 15 m up): 80 m/s -> 5 rolls, run speed 1.4 s after the first contact; 148 -> 9 rolls, 2.6 s;
  292 -> 16 rolls, 4.3 s.
- **Afterburner:** `JetMaxSpeed` 200 m/s = the top of normal flight; boost held (W / Shift / RT) = the afterburner stage toward
  `AfterburnerMaxSpeed` 400 m/s (Mach 1.17) at `AfterburnerAccel` 30 m/s^2 (80 -> 343 m/s in 8.8 s); released (or braking)
  above 200 m/s the jet slows back at `JetOverspeedDecel` 20 m/s^2, then eases to cruise. Burners: Level <= 1 in normal flight;
  afterburner `AfterburnerLevel` 2.3 -> `AfterburnerLevelMax` 2.8 with the speed (200 -> 400 m/s); the fold's ignition flash
  stays 2.6. Cue `afterburner_ignite` on the light-up (event `afterburner`); loop `jet_afterburner` (fades in at 8/s, out 3/s,
  the engine pitch). FOV: 83 -> 86.5 deg between 80 and 200 m/s, -> 88 deg (the film-range cap) at 400 m/s.
- **Sonic boom:** the speed crossing `SonicSpeed` 343 m/s upward in the jet (re-armed below `SonicRearmSpeed` 330): cue
  `sonic_boom`, `NS_VaporCone` spawned ATTACHED to `MeshPivot` (the jet's visible centroid, +X = nose, +Z = up; user `Scale` 1,
  `Intensity` 1; one-shot, auto-destroy), a camera kick + a decaying view shake (`BoomShakeDeg` 1.6 deg, `BoomShakeTime`
  0.7 s; camera relative rotation only), event `sonic_boom`.
- **DA_GameConfig `vapor_cone`** (UNiagaraSystem, ADDED, optional): empty = C++ loads `/Game/RobotJet/FX/NS_VaporCone` by path;
  DefaultGame.ini now always cooks `/Game/RobotJet/FX` so that path load works in a packaged build.
- **CSV (appended):** `roll_n` (roll-chain repeats so far), `roll_speed` (cm/s), `ab` (afterburner lit 0/1), `fov` (deg).
  Events added: `roll_friction`, `roll_chain`, `afterburner`, `sonic_boom`.
- **Scenarios:** `unfold_speed` (L_Test lanes y = -1.5 / -2.1 / -2.7 km from x = -4 km: the jet level 15 m up at 80 / 150 /
  300 m/s, press after 0.4 s, forward held after the touchdown; `-rjspeeds=80,150,300` overrides; elsewhere the Street start
  400 m back), `afterburner` (L_Test y = -3 km from x = -5 km, 50 m up: cruise 2 s, boost through Mach 1 to 400 m/s, 1.5 s,
  release, brake; the view held on the jet's left side by free look from 0.5 s into the afterburner to its release;
  elsewhere the Vista start).
- **Jet free look (hold C) now turns the view with the mouse** (it froze the view before); the aim is held meanwhile.
- **NS_VaporCone** is loaded and pre-warmed by `URJFxComponent` (`Fx->VaporCone`) with the other effects at spawn.
- **check_rules:** rule 3 rewritten (P40: held within 4 % from the unfold press to the first roll contact, then only falling,
  fast rolls end at run speed, no foot skid outside the dive + shoulder roll; slow rolls as before) and rule 14 (afterburner +
  sonic boom: one boom per upward Mach 1 crossing with its cue, > 200 m/s and accelerating only on the afterburner, the
  afterburner only with boost, <= 440 m/s, FOV <= 88).
- Tuning added (DefaultGame.ini section, defaults in RJTuning.h): `RollChainSpeed` 2800, `RollFrictionBase` 3000,
  `RollFrictionPerSpeed` 0.25, `RollChainLoopStart` 0.30, `RollChainLoopEnd` 0.69, `RollChainBlend` 0.12, `RollDiveRateMax` 8,
  `RollRateMin` 0.58, `RollRateMax` 1.4, `AfterburnerMaxSpeed` 40000, `AfterburnerAccel` 3000, `JetOverspeedDecel` 2000,
  `AfterburnerLevel` 2.3, `AfterburnerLevelMax` 2.8, `SonicSpeed` 34300, `SonicRearmSpeed` 33000, `VaporConeTime` 0.6 (reserved),
  `BoomShakeDeg` 1.6, `BoomShakeTime` 0.7.

## P41 additions (fix round after the P40 capture check)
- **Bots never read the real input:** with `-rjbot=<scenario>` `ARJPlayerController` reads no real keyboard / mouse (the P40
  film run read a 5.35 deg mouse delta on frame 1 from the cursor on the second display) and no real pad, except on the Slate
  pad paths (`-rjslatepad`, `padtest`), whose synthetic pad arrives through PlayerInput like a real one (a real pad moved
  during such a run would mix in). Log line `RJTEST bot run: real keyboard/mouse ignored, real pad ignored|read`. Fixes
  `bNoWrite` too (`FParse::Param` never matched `-rjbot=film`). Captures no longer need the `MouseSensitivity=0` ini override.
- **`-rjat=x,y,z,yaw` and `-rjspeeds=a,b,c` read the whole comma list** (`FParse::Value(..., false)`), quoted or not.
- **`film` bot: no brake before the unfold** (JC P40): the approach descends to ~9 m over the avenue at cruise speed and
  presses once low and level (|pitch| < 4 deg, vz -2.5..+0.5 m/s); measured on L_World: press at 80.0 m/s 10.2 m up, touchdown
  at 80.0, roll chain 5 rolls -> run speed 1.42 s after the first contact, level fold in stride 7.4 s after the press.
- **Scenario `afterburner_unfold`** (one continuous run, L_World default; `run_scenarios.sh` maps it to W): air start 120 m up,
  4.3 km before the press point on the SE plain line (5900, 1200) m heading 30 deg (`-rjat=x,y,z,yaw` = another press point +
  heading); cruise 1.5 s -> afterburner (boost held; side view by free look) -> Mach 1 (boom, vapor cone) -> +0.3 s -> ease off
  (neutral: 20 m/s^2 overspeed decel to 200 m/s, no brake) while descending (120 m -> a 15 m centroid between 2.0 and 0.8 km
  before the press point, over the highest ground of the next 2 s: the River_Lake bed crosses the run-in) -> press at the
  point (<= 200 m/s, low, level; or up to 400 m past it) -> forward held: roll chain -> run. Notes `clear ahead` (new
  `ARJGameMode::ClearAhead`: 25 m ground steps <= 8 deg and a robot-capsule sweep, profile RJ_RobotPawn) at the start and at
  the press. Measured: Mach 1 2.3 km before the point, press at 200.0 m/s 12.7 m up, clear ahead 1500 m (the probe's cap),
  touchdown 350 m past it at 200.0 m/s, 12 rolls, get-up 680 m past it at run speed.
- **Runtime audio (cues.json `rules`, values as new `URJAudioCues` properties whose defaults = the Nov 27 rules; ue_content
  may set them from `rules`, nothing breaks if not):** `jet_idle` loop driven (brake 0.9, neutral 0.35 -> 0.1 from cruise to
  200 m/s, boost 0; the spooling engine of a fold before the ignition 0.6; winding down through the unfold while the jet stage
  shows; pitch engine_pitch.min x Doppler); `jet_afterburner` linear fades `AfterburnerFadeIn` 0.35 / `AfterburnerFadeOut`
  0.6 s, pitch `AfterburnerPitch` lerp(0.96, 1.08, (v - 200) / 200) x Doppler, under it `jet_roar_bright` -> 0.6, `jet_roar`
  -> 0.3, `engine_sub` +3 dB (by the afterburner fade); `afterburner_ignite` not again within `AfterburnerRetrigger` 1.5 s;
  `sonic_boom` 2D (`URJAudioComponent::PlayCue2D`) and every loop ducked `BoomDuckDb` -8 dB, hold 0.5, release 1.0 s
  (`URJAudioComponent::Duck`); roll chain: the FIRST roll `roll` at + 6 log10(clamp(v, 20, 40) / 20) dB (`RollSpeedDbPerDecade`,
  `RollSpeedRangeMps`), every REPEAT plays `roll_repeat` instead (+ 6 log10(clamp(v, 20, 80) / 80) dB,
  `RollRepeatSpeedRangeMps`; its variants k = 1, 2, 3, 0 per repeat via `PlayLayerVariant`); without a `roll_repeat` cue the
  fallback = layers `RollRepeatFallbackLayers` {0, 1} of `roll` at `RollRepeatFallbackDb` -9 dB. The landing keeps its
  impact scale. Cue key `roll_repeat` added to the logs' cues column.
- **Burners:** the three NS_Afterburner components at relative scale 1 / 0.977 / 0.664 (Burner_L / Burner_R / Burner_C,
  nozzle R / 0.428 m, fx README).
- **CSV (appended):** `cue_db` = one `key@dB` token per cue trigger this frame (the trigger's extra gain over the layers'
  gain_db: landing impact scale, roll speed_db, repeat dB, ...).
- **check_rules rule 15:** per landing roll, level = cue_loudness M_max (SourceArt/audio/build_report.json) + the logged dB;
  the landing moment = touchdown cue + first roll (rules.roll_chain); every repeat >= 0.5 dB under the first roll and under
  the landing moment; the touchdown cue minus the first roll is reported (it is -0.9..+4.8 dB: slow-vertical rolls such as
  the street folds' put the first roll's +1.5 dB speed_db a little over the bare touchdown cue). Full suite p41s: 0 FAIL;
  repeats >= 10.5 dB under the first roll.
- **run_scenarios.sh:** an explicit map in an item gets its own tag suffix (`film:45:W` -> `<p>_film_W`); the default list adds
  `unfold_speed:40 afterburner:30 afterburner_unfold:45` (the last on L_World).

## P44 (SPEC v3: controls, combat, enemies, crash, falls, rolls) — Step 0 contract (cpp_combat)
Shared files carry marked blocks: `// P44-controls ...` (cpp_controls) and `// P44-combat ...` (cpp_combat). Names below only
ADD to the earlier sections.

### Modes, landing kinds, input
- `ERJMode` appended: `Crash` = 8 (J9 crash and enemy knockdowns), `Dead` = 9. `ERJLand` appended: `Back` = 7 (the back
  landing of a crash / knockdown).
- `FRJInput` appended: `Fire` (0..1), `bAim`, `bMeleeEdge`, `bMissileEdge`, `bEnemiesToggleEdge` (edges kept until the pawn
  reads them: `KeepEdges` / `ClearEdges`). Mapping (cpp_controls, `RJPlayerController.cpp`): on foot LMB / RT = Fire, RMB / LT
  held = bAim, V / MMB / pad X = bMeleeEdge; in the jet LMB / pad X = Fire (guns), RMB tap / pad B = bMissileEdge; N / d-pad
  down = bEnemiesToggleEdge.

### DA_GameConfig slots added (`RJGameConfig.h`; Python names)
- Clips (`URJClipData`): `pivot_l`, `pivot_r`, `turn_l90`, `turn_r90`, `turn_l180`, `turn_r180`, `punch_jab`, `punch_cross`,
  `punch_hook`, `kick_front`, `shoot_aim`, `shoot_recoil`, `hurt_f`, `hurt_l`, `hurt_r`, `knock_back`, `land_roll_mirror`,
  `land_roll_tuck`, `crash_fall_back`, `land_back`, `getup_back`, `strafe_l`, `strafe_r` (`fall_loop` = v2 replaces v1).
  Character roles (`ARJCharacter::ClipFor`): `PivotL` ... `GetupBack` (the C++ property names).
- Meshes (`UStaticMesh`): `arm_blaster` (SM_ArmBlaster), `missile` (SM_Missile).
- FX (`UNiagaraSystem`): `blaster_bolt`, `blaster_muzzle`, `blaster_impact`, `tracer_jet`, `jet_muzzle`, `gun_impact`,
  `punch_impact`, `crash_impact`, `explosion_big`, `damage_smoke`, `missile_trail`, `overheat_vent`; `scorch_decal`
  (UMaterialInterface). Empty = C++ loads `/Game/RobotJet/FX/NS_<Name>` (e.g. `NS_BlasterBolt`, `NS_Explosion_Big`) if it
  exists; else no effect (logic unchanged).
- Every slot may be empty: punches fall back to a procedural arm swing on the upper-body layer, the crash to the rotated
  A_FallPose (face-up) + A_LandHeavy + A_LandRoll get-up tail, the roll chain to R1 only.

### Clip conventions for the new clips (char_anims)
- Upper-body clips (`shoot_aim`, `shoot_recoil`, `hurt_*`): only the TORSO subtree (arms, hands, HEAD) is taken from them, at
  their own clip time, blended over the base pose (legs, `body`, `root` untouched). Facing +Y like every clip.
- Punches (`punch_jab/cross/hook`): played on the upper-body layer too (the legs keep the planted locomotion), length = clip
  length; the hit test runs at the clip event `hit` (side from the event's side "L"/"R"; fallback times 0.16 / 0.18 / 0.22 s).
- Roll types (`land_roll_mirror`, `land_roll_tuck`): same frame as `A_LandRoll` (touchdown at t = 0, the same
  `boundaries.touchdown`, carrier_speed); chain markers = events `chain_in` (the dive start: a repeat jumps here) and
  `chain_out` (before its get-up plant: a fast roll jumps from here to the next roll's chain_in); `roll_contact` events at the
  shoulder / back hits; the clip ends in its own get-up into the run at A_Run phase 0 (as A_LandRoll). Missing markers =
  `RollChainLoopStart` 0.30 / `RollChainLoopEnd` 0.69.
- Crash clips (`crash_fall_back`, `land_back`, `getup_back`, `knock_back`): authored in the NORMAL clip frame (root = the ground
  point under the pelvis, the pivot stays upright), the body FACE-UP in the clip itself: head toward -Y, feet toward +Y, back
  ~1 m above the root plane in `crash_fall_back` (looped, 6 s non-repeating) so its touchdown (the capsule bottom reaching the
  ground) is continuous with `land_back` frame 0; `land_back` = back slam + ~0.3 m bounce, event `touchdown` at 0;
  `getup_back` starts from land_back's end pose and ends standing at the root facing +Y in A_Idle's pose (event `getup` where
  the feet take the weight; optional `run_ok` = the frame from which a held stick may blend into the walk/run, default 80 %).
  `knock_back` = a standing stagger that falls onto the back, ending in land_back's frame 0. C++ faces the actor TOWARD the
  wall it hit (feet to the wall, head away from it).

### Sockets (ue_content via `add_skeleton_socket`, positions in SourceArt/props/sockets.json)
`Muzzle_R` (FOREARM_R; the blaster mesh attaches here, the bolts start here; fallback = HAND_R + 1 m along the forearm),
`Gun_L`, `Gun_R` (or `Gun_Nose`) on the jet stage (tracers / muzzle flashes; fallback = the nose 6 m ahead of the pivot),
`Missile_L`, `Missile_R` (phase 2).

### Collision (DefaultEngine.ini)
`RJWeapon` = ECC_GameTraceChannel5 (trace, default Ignore; C++ `RJ_ECC_WEAPON`): blocked by `RJ_World`, `RJ_PropBig` and the
new query-only `RJ_Hitbox` profile (object WorldDynamic, blocks RJWeapon only). Hitscans also stop at the first `RJGround` hit
(terrain / buildings whatever their profile). Each character has a `Hitbox` box on MeshPivot (jet 420x390x100 cm half extents,
robot 180x120x400; switched at the form switch).

### Cue keys (audio; all optional, missing = silent)
`crash_impact`, `crash_unfold`, `crash_land`, `getup_back` (events); `crash_fall` (loop bed while falling face-up);
`roll_tuck` (R3's roll; R2 uses `roll_repeat`); `punch_whoosh`, `punch_hit`, `blaster_deploy`, `blaster_fire`,
`blaster_impact`, `blaster_overheat`, `jet_guns_tail`, `gun_impact`, `missile_launch`, `missile_lock`, `missile_hit`,
`explosion_big`, `enemy_down`, `hit_taken`, `hitmarker` (events); `jet_guns` (loop while the guns fire).

### CSV columns appended (after `cue_db`)
`hp` (player HP), `fire` (0..1), `aim` (0/1), `melee_step` (0 none, 1-3 the combo hit), `target_id` (melee / aim target id, -1),
`enemies_alive`, `crash_phase` (0 none, 1 impact, 2 unfold, 3 fall, 4 land, 5 lie, 6 getup, 7 knock), `roll_type` (0, 1 R1,
2 R2 mirror, 3 R3 tuck; during a roll landing), `bank`, `jet_scheme` (0 Standard, 1 Expert), `throttle` (cpp_controls),
`chest_up` (world Z of the chest's forward: 1 = face-up), `heat` (blaster 0..100), `hits`, `shots`, `kills` (running counts).
Events added: `crash`, `crash_land`, `getup`, `knockdown`, `dead`, `respawn`, `shot`, `hit`, `kill`, `melee_hit`,
`overheat`, `guns`, `roll_type_<n>` (each roll), `hurt`.

### Bot scenarios and rules
`ARJGameMode::RunBotControls` (`RJGameModeBotsControls.cpp`, cpp_controls) and `RunBotCombat` (`RJGameModeBotsCombat.cpp`,
cpp_combat) are tried before the old scenarios. `check_rules.py` loads `rules_p44_controls.py` (rules 16-18) and
`rules_p44_combat.py` (19-22) from Tools/test when they exist (`check(rows) -> (results, fails)` keyed by rule number).
Flags: `-rjenemies=N` (default 4 in normal play, 0 in a bot run unless the scenario spawns its own), `-rjseed=N`,
`-rjgod` (the player cannot die), `-rjlogenemy`.

### P44 combat build notes (cpp_combat, after Step 0)
- **Crash (J9, `RJCharacterCrash.cpp`):** `URJMovement::JetCollide` flags `bJetCrash` when the hit is >= `CrashMinAngleDeg` 25
  into the surface with >= `CrashMinNormalSpeed` 15 m/s along its normal on `RJ_World` / `RJ_Parapet` / any non-prop profile
  (landscape with `bCrashOnTerrain`; `RJ_Water` never); TickJet hands it to `BeginCrash` the same frame. Impact: hit stop
  `CrashHitStop` 0.06 s (CustomTimeDilation 0.05), kick, `NS_CrashImpact` (+ sparks / debris), cue `crash_impact` (fallback
  `wall_hit`); velocity = a push off the wall <= 6 m/s + 30 % of the tangent, <= 8 m/s horizontal, vz in [-45, +3] m/s; the
  capsule is swept out to `CrashWallClear` 4.5 m from the wall and regrown to the robot capsule; facing = toward the wall.
  Emergency unfold = A_UnfoldFall at `CrashUnfoldRate` 1.8 (stage swaps as the film); the attitude slerps from the impact
  orientation to face-up (fallback) / upright (crash clips) over the twist (`CrashTwistTime` 0.6 s, fitted to the predicted
  fall, min 0.35). Face-up fall = `crash_fall_back` (or A_FallPose on a pivot pitched back 90 deg and lowered so the body
  lies on the ground at the touchdown), vertical drag to 45 m/s, no air steering. Touchdown (`Landed`) -> `land_back` at
  1.4 (fallback: the face-up pose + a 0.3 m bounce) + dust / crack / debris by vz + cue `crash_land` (fallback
  `landing_heavy`) + a back slide <= 2 m killed in 0.35 s; lie 0.4 s (a move / jump / transform press skips it); get-up
  `getup_back` (fallback: A_LandHeavy's rise while the pivot turns upright over ~1.4 s) 2.0 s, a held stick blends into the
  locomotion in the last 0.4 s; then 1.5 s invulnerable. Measured (L_Test tower, placeholder fallbacks): 100 m up at 80 / 200
  m/s, 30-90 deg: fall 4.85 s, touchdown -> idle 3.32 s, crash -> idle 8.2 s, 28-35 m from the wall; 4 m up: touchdown 0.05 s
  after the impact (the twist blends out on the ground); 10 deg graze at 150 m/s: no crash.
- **Knockdown:** `ARJCharacter::BeginKnockdown(FromDir)` (an enemy's 3rd punch, a missile >= 40 on foot): mode 8 phase 7,
  `knock_back` at 1.3 (fallback A_LandHeavy + the pivot tipping back over 0.55 s), slide back 4 m/s, then the back landing /
  lie / get-up above.
- **Death / respawn:** HP 0 -> `ARJCharacter::Die()`: mode 9, the capsule stops (MOVE_None), `NS_Explosion_Big` (fallback debris)
  + cue `explosion_big`, the anim proxy bursts every bone (8-25 m/s outward + spin + gravity, stopped at the ground) for 2.5 s,
  then hidden; the player respawns `RespawnDelay` 3 s later (5 s after the death) at the last safe ground point (>= 2 s on the
  ground, no enemy within 500 m; else the spawn), full HP, `RespawnInvuln` 3 s; the HUD fades to black from 2 s. Enemies are
  parked by the director and respawn 20 s later >= 1.5 km away.
- **Combat component (`RJCombatComponent.{h,cpp}`):** `HP` / `MaxHP`, `ApplyDamage(Dmg, From, FromDir, bKnockdown)` (team check,
  invulnerable while crashed / dead / after a get-up / respawn, regen 40/s after 4 s, `-rjgod` floors at 1), blaster (hitscan from
  the camera through the screen centre to 1500 m, then muzzle -> that point; magnetism 1 deg mouse / 3 deg pad; 12 dmg, 6/s,
  heat 9 / shot, cools 35/s after 0.4 s, overheat 1.5 s at 100 = the 12th continuous shot), punches (3-hit combo, one buffered
  press, lunge magnetism 12 m / 50 deg, a running punch brakes to 6 m/s, hit test = fist sphere sweep + the fallback sphere
  on RJWeapon, damage 10 / 15 / 30, the 3rd knocks robots down, hit stop 0.05 s), jet guns (20 rounds/s from `Gun_L/R`, 5 dmg,
  spin-up 0.12 s, overheat 2 s after 6 s, tracer every 3rd round, magnetism 3 deg, the aim within 4 deg of the nose else the
  nose; loop cue `jet_guns` + `jet_guns_tail`), missiles (phase 2, `bMissiles` default false: lock 20 deg / 2.5 km / 1 s, 2
  ready, 4 s reload, PN N=3, 35 deg/s, 70 dmg + 15 m splash, `ARJMissile` pool of 8). Bots / AI aim with `AIAimPoint` (world;
  the direction is taken from the muzzle / gun each shot) or `AIAimDir`, plus `AimErrorDeg`.
- **FX user parameters set by C++:** `NS_BlasterBolt` / `NS_Tracer_Jet`: `Speed` (m/s), `Distance` (m to the hit), `Enemy` (0/1:
  red bolts); `NS_BlasterImpact` / `NS_GunImpact`: `Scale`, `Surface` (0 hard, 1 soft, 2 snow, 3 water); `NS_CrashImpact`,
  `NS_Explosion_Big`, `NS_PunchImpact`, `NS_BlasterMuzzle`, `NS_JetMuzzle`, `NS_OverheatVent`: `Scale` (+ `Intensity`). All
  spawned through URJFxComponent::Spawn (rotation: +X = the shot / the surface normal).
- **Upper-body pose (`RJAnimInstance`):** `FRJPoseInput.Upper` / `UpperAlpha` (TORSO subtree blend), `TorsoTwistYaw` (aim twist
  <= +-70 deg, never a roll), `TorsoKick` (recoil / flinch), `ArmAimW` + `AimDirCS` (the blaster arm points at the aim when no
  `shoot_aim` clip), `PunchW` / `PunchSide` / `PunchKind` (procedural punches without the clips), `BurstT` / `BurstSeed` (death).
  Bones used: TORSO, UPPERARM_L/R, FOREARM_L/R, HAND_L/R.
- **Roll types (J8, TickLand):** the first roll R1; at a roll's `chain_out` (default `RollChainLoopEnd`) a fast roll jumps to the
  next type's `chain_in` (default `RollChainLoopStart`) from a shuffle bag of the available types (never twice in a row), rate x
  U(0.92, 1.08), crossfade U(0.10, 0.14) s, a +-4 deg eased facing micro-yaw; R3 plays cue `roll_tuck` (else `roll_repeat`).
  Events `roll_type_<n>`. Seeded per character (`ARJCharacter::Rng`).
- **Fall (J3, TickFall):** after an unfold the loop starts at once in Fall mode (the unfold clip already ends 0.44 s after
  robot-solo), ledge drops / jumps after 0.6 s, only when the predicted time to the touchdown is >= 1 s; < 0.5 s before the
  touchdown A_FallPose crossfades back (0.3 s) and the loop does not restart.
- **Enemies (`RJEnemy`, `RJEnemyController`, `RJEnemyDirector`):** `ARJEnemy` (team 1, `bAI`) gets MIDs on every stage:
  `PaintTint` (vector, gunmetal 0.16/0.17/0.19), `TintAmount` 0.85, `AccentTint` (crimson), `EyeGlow` (vector crimson x 6; a scalar
  of that name = 1 if the material has one) - ue_content: add these to M_RobotMaster (defaults white / 0 / black). The director
  pre-spawns N enemies parked (hidden, no collision, MOVE_None) on its first tick and activates them `EnemyActivateDelay` 30 s
  after the start or at the player's first transform: roles by index 2 jets (`EnemyAir` starts) + 2 roof robots
  (`EnemyRoof`), else an auto layout around the player (air 2.5 km out ~400 m up; ground 1.5 km out). Fire tokens: <= 2 shooters.
  AI states: JetPatrol (orbit 1.5 km at ~450 m AGL), JetEngage (lead pursuit, 1.2 / 1.5 s bursts within 8 deg / 900 m, break
  after 8 s on the tail or below 150 m), GroundAssault (the player on the ground > 6 s within 1.5 km: descend to ~13 m,
  press transform within 350 m: the unfold at speed + roll chain), RobotFight (run to < 60 m, circle at walk speed 25-60 m
  with blaster bursts, punch combo within 8 m), RobotToJet (stuck 2 s / the player in the jet > 4 s / > 400 m: run, fold,
  climb), RoofGuard (anti-air within 600 m; melee on the roof). Enemies run no camera / exposure / fill lights / look
  residency / pre-warm and tick their pose only within `EnemyAnimRange` 300 m when not rendered.
- **Combat scenarios (`-rjbot=`):** `crash_building` (3 cases), `crash_low`, `crash_graze`, `crash_terrain`, `crash_roof_edge`,
  `melee_combo`, `melee_running`, `blaster_static`, `blaster_running_strafe`, `aim_mode_walk`, `knockdown`, `jet_guns_target`,
  `jet_guns_overheat`, `player_death_respawn`, `enemy_jet_duel`, `enemy_ground_assault`, `enemy_roofguard`,
  `enemy_stuck_escape`, `enemy_full_4` (L_Test). Test dummies = `ARJEnemy` with `bDummy` (possessed, no AI input).
- **With char_anims' P44 clips (11:16 export):** punches play on the upper-body layer and, when the robot stands (< 0.5-3 m/s),
  their legs too (`FRJPoseInput.UpperFull`); hit times from each clip's `hit` event (0.24 / 0.26 / 0.33 s). `A_ShootAim_R` loops
  on the upper layer while aiming (+ the arm-aim pitch correction); `A_HurtFlinch_F/L/R` play ~1 s on the upper mask (side by
  the hit direction). `A_KnockBack` (rate 1) moves the actor backward at its carrier (2.14 m/s), `A_GetUpBack` forward (1.29
  m/s) until its `run_ok` / `can_move` event (then a held stick blends into the locomotion); `A_LandBack` plays at rate 1
  (`CrashLandRate`). After an R2 (mirror) last roll the run enters at A_Run phase 0.5. Measured (L_Test, the real clips):
  crash 100 m up -> face-up fall chest_up 0.95, touchdown -> idle 3.3 s, rules 6 / 8 / 13 / 21 PASS.
- **check_rules:** rule 8 now also skips the frames of a logged `teleport` (placements / respawns at the same spot).
- **AI:** RobotFight -> RobotToJet also after 2 s without a line of sight to the player (a wall between); GroundAssault = an
  entry point 1.2 km before the player at ~150 m AGL (afterburner to it), then a straight run-in descending to ~12 m, the
  unfold within 600 m before the player.

## P45 fix round (p45_fix, after the P44 independent check)
- **Pose blend (`FRJAnimProxy::Evaluate`):** UE 5.9 `BlendTwoPosesTogetherInPlace(PoseOne, PoseTwo, WeightOfPoseOne)`: pose one is
  the output (= layer B), so the weight passed is `Alpha` (v1-P44 passed `1 - Alpha`: every crossfade and the walk/run/idle blend
  ran backwards). `FRJPoseInput` semantics are unchanged (`Alpha` = weight of B); the CSV centroid model always assumed them, so
  the rules did not see the bug.
- **Upper-body layer mask:** on this skeleton THIGH_L/R are children of TORSO. The layer now gives the legs `UpperFull` only and
  re-expresses each thigh under the blended TORSO (base pose relative to `body`, blended to the clip's thigh by `UpperFull`): hip
  fire / hurt flinches while running keep the run's legs. `TorsoTwistYaw` / `TorsoKick` keep the thighs' component-space
  transforms (a waist twist, not a whole-body yaw). New `FRJPoseInput::bUpperKeepLeftArm`: the UPPERARM_L subtree stays on the base
  pose (set for `A_ShootAim_R`, whose left guard fist beside the head read as a waving open hand).
- **Blaster arm:** after `PointArm` (upper arm, then forearm along `AimDirCS`), HAND_R takes its reference-pose rotation relative
  to FOREARM_R (the hand straight on the forearm = along the barrel). Bolts still start at `Muzzle_R` (fist end + 25 cm).
- **Crash camera (SPEC v3 9 face-up fall):** `CrashCamA` (eased in 0.5 s from the impact, out 1.2 s after the get-up; not for
  knockdowns): the pivot moves onto `CentroidWorld()` (lag speed 20, clamp 1.5 m), the arm lerps to `CrashCamArm` (20 m), the view
  eases to pitch -28 and yaw `CrashYaw + 30` (look input still turns it). Melee: `MeleeCamA` while a combo plays (+0.8 s): the arm
  yaws 40 deg and shifts 3.5 m to the right shoulder (view only; the stick still reads `CamRot`).
- **Low / terrain crash (touchdown during the emergency unfold, phase <= 2):** the unfold finishes on the ground (slide, dust,
  `crash_land` cue, events `crash_ground touchdown`), then `A_KnockBack` (phase 7) tips the robot onto its back and the usual back
  landing (phase 4, `crash_land touchdown`), lie and get-up follow. `bCrashGroundUnfold`.
- **CSV:** events / cues raised in CharacterMovement's `Landed` (after the actor tick: the building crash's `crash_land
  touchdown` + cue `crash_land`) are carried into the next tick's row (`PendingEventNames` / `PendingCueNames`).
- **Crossfade start:** a crossfade started after this tick's clock update no longer advances the out-going clip twice
  (`bSkipPrevAdvance`). Roll -> run: the run crossfades in over the roll's last 0.15 s, started that much before its entry phase.
  The unfold press keeps last frame's attitude (`AttTickStart`; rule 2). `PosedCentroidLocal` includes the idle mixed into the
  locomotion (as TickPose's A layer).
- **Test hooks:** `-rjdbgcam=<yaw off>,<arm cm>,<pitch>` (fixed orbit camera on the body for evidence renders), `-rjarmdbg`
  (blaster arm directions), `-rjp45dbg` (fall / land / crash pivot + centroid log). check_rules rule 22: a logged teleport ends a
  fall segment (as rule 8).

## P46 anim (p46_anim; brief docs/briefs/p46.md items 1-6, v8 findings 1, 2, 5 + the low-crash cue)
- **One continuous locomotion blend (`TickLocomotionAnim`, `TickPose`, `FRJAnimProxy`):** the locomotion pose is ALWAYS the weighted
  blend of A_Idle / A_Walk / A_Run (`LocoW3`, sum 1; `FRJPoseInput.bLocoB` + `Loco[3]` / `LocoW[3]`, sampled by
  `FRJAnimProxy::SampleBlend`). Targets from the smoothed speed (`LocoSpeedS`, 25 /s): with input the idle share is gone at
  `LocoIdleOutSpeed` 40 cm/s (the walk steps from the first movement), without input it grows from `LocoStopIdleSpeed` 250 to
  `LocoIdleFullSpeed` 15 cm/s; walk -> run = smoothstep over WalkBandMax..RunBandMin. Every weight moves <= `LocoBlendRate`
  5.4 /s (9 % per 60 fps frame; the stop's settle into idle `LocoIdleInRate` 3 /s) with an eased approach (14 /s) and their rates
  acceleration-limited (180 /s^2): no kink in the centroid when the speed starts / stops changing (rule 8). A braking stop without input keeps its walk / run mix (a shifting mix drags a planted
  foot); the dash / a pending fold count as input. `LocoPhase` runs at v / (w_walk x stride_walk + w_run x stride_run) (stride = clip length x
  carrier), capped at `LocoMaxRateMul` 1.6 x the clips' own rate (x1.12 after a roll): a planted foot keeps its place at every
  speed (the old 0.8 rate floor slid the feet while braking); a locked foot drifting off the clip's along the travel trims the
  rate (P 6 /s, within 0.35-1.65 x, not while an idle share is in the pose). A start from a full idle sets the walk to a mid-stance (heel strike
  + 0.3 cycle) of the foot opposite the input side (`StartSwingFoot` = the other foot leaves its lock on a small arc (32 cm x 4 w(1-w) of the idle weight) and plants
  again by the walk / run vote). The clock clip is only the
  dominant label (events, visibility; a label switch is `Clock.Start`, no crossfade, no centroid step). `LocoIdleW` / `LocoRunW`
  set elsewhere (landings, the roll's get-up, placements) are taken as a snap (`SnapLocoW` / `EffLocoW`), always under a cut or a
  crossfade from the other clip. A crossfade OUT of the locomotion keeps the blend it started from (`bFadeFromLoco`, weights frozen,
  clips running; `FRJPoseInput.bLocoA` / `LocoA`). `PosedCentroidLocal` mirrors all of it (rule 8).
- **Stance feet (`TickFootLock` + the proxy):** a foot is planted when the weighted foot-flat vote of the shown clips says so
  (idle = both), looked up ONE FRAME AHEAD (the lock engages where the foot touches down); it stays locked until the clip lifts it
  > 9 cm above its height at the lock (`FootLockCSZ`), so heel rise / toe-off do not slide (the reference follows the lowest clip height while locked); a descending foot within
  14 cm of the learned planted height (`PlantRefZ`) engages too. The reference is the clip's foot BEFORE
  the IK (`URJAnimInstance::LastClipFeetCS`, no IK feedback). A locked foot's WORLD target is resolved in the proxy against this
  frame's mesh transform (`bLockWorld` / `LockWorld` / `LockA` / `LockCap`; no one-frame lag at a heel strike); the engage frame
  captures the exact shown position (`bLockCapture` -> `LastLockCaptured`) and a release fades out from the offset really used
  (`LastLockUsedCS`), lifted on an arc of 0.3 x the offset (<= 30 cm) so a far foot steps home instead of sliding. Caps: standing / a start's idle share `FootLockIdleMax` 260 cm, moving `FootLockLocoMax` 160 (a full-rate run
  turn moves a planted foot ~1 m off the clip's); past the cap the target is dragged; a smaller cap eases in at 300 cm/s (no pop); > 4x = a cut.
  Stop: below 1.5 m/s without input both feet hold where they are (`bStopHold`: a swing foot comes down in place); standing with a
  foot locked > `SettleStepMin` 20 cm from its idle place, a settle step carries it there on an arc (`SettleStepTime` 0.34 s +
  0.1 s/m, lift `SettleStepLift` 28 cm scaled by the distance, a quiet footstep cue at 0.55, event `settle_step`). Punch legs
  (the shown leg weight): no lock while it rises faster than 0.02 per frame; holding or fading, the feet lock where shown. `FootLockL/R.Z` = the step lift. The
  foot IK's ground offsets move <= 900 cm/s and ease to 0 in the air while the IK weight fades (a probe reaching a deep water
  bottom dropped the body 1.5 m for two frames; the take-off dropped that offset in one frame; a lock fading in the air no longer
  pulls the feet down).
- **Upper layer continuity (`URJAnimInstance::NativeUpdateAnimation`):** an upper clip that is cut (the next punch of a combo
  starting at alpha 0, an abrupt end) keeps playing as an outgoing layer fading at 7 /s (`UpperOut*`); the same clip's alpha drops
  <= 7 /s (a one-shot clip restarted from its start = a cut); the leg weight (alpha x UpperFull) moves <= 6 /s. The thigh re-expression blends to the clip's thigh by alpha x UpperFull (P45 used UpperFull
  alone: a punch start snapped both thighs, a 2-3 m foot jump).
- **Crossfades / landings:** every crossfade eases (smoothstep of the linear clock: `FadeEase`, pose, centroid and lift alike).
  A_FallPose -> heavy / light / stagger / water blends 0.12 s (was a cut: a foot 4 m in one frame); a touchdown during A_UnfoldFall
  blends 0.10 s into the roll (was a cut: a foot 5 m in one frame); FallPose -> roll keeps its cut (the roll's reach pose).
- **Roll variety (`PickRollType`, `TickLand`):** `RollRng` (normal play seeded from the clock, `-rjseed=N` in bot runs, else 4646;
  enemies hashed with their name; advancing across landings), the order of this landing in `RollHist` (first = R1): never the same
  type twice in a row, never the same 3-roll order twice in a row, never A-B-A-B, a type seen k times in the last 4 x 1 / (1 + k)^2
  (no R1-x-R1-y run). Per repeat: rate
  x U(1 +- `RollRateJitter` 0.12), micro-yaw +- `RollYawJitterDeg` 6, crossfade U(`RollBlendRange` 0.10, 0.16) s (ini P46-anim
  block), chain-out point +- `RollChainOutJitter` 0.03 clip s. A fast landing's first roll dives at <= `RollFirstDiveRateMax` 2.0
  (was 8: R1 lasted 0.18 s at 200 m/s); the faster touchdown skids into the dive with scrape sparks.
- **Low crash:** the ground hit during the emergency unfold plays `landing` at 0.35-0.6 with a lighter camera kick; the back landing
  keeps `crash_land` (the big one).
- **Pose log (rules 23 / 24; player, `-rjlog` runs):** events tokens `p46p=` capsule-space body (pelvis `body`), FOOT_L, FOOT_R,
  HAND_L, HAND_R (cm, x forward / y right / z up) and `p46f=` the same five in world space, of the last evaluated pose (one frame
  behind the row); `p46w=` Idle;Walk;Run weights (-1 = not the locomotion);crossfade alpha;lock L;lock R;settle steps;
  `p46d=` lock offsets L;R (cm);lock alphas;upper alpha;upper full;outgoing upper alpha;its full (debug).
- **check_rules (`Tools/test/rules_p46_anim.py`):** rule 23 pose continuity (world jumps: a frame jumping > 1.5 x the larger
  neighbour + 12 cm + 0.5 x the capsule travel = a pop; > 90 cm (hands 150) + 3 x travel = over the velocity bound; locomotion
  weights <= 0.10 per frame x the layer's share; teleports / modes 8-9 / respawns skipped); rule 24 planted-foot slide
  (foot_slide_v8 logic: down = within 12 cm of the log's planted height; FAIL > 25 cm, report > 15; contacts in a > 300 deg/s
  run pivot and in non-locomotion clips (landings, rolls, punches) are reported). Rule 23 skips the fold / jet (modes 2-4, a
  deliberate cut), reports steps inside a roll-chain crossfade (<= 0.2 s after `roll_chain`) and fails a frame only when it spikes
  in world AND capsule space (world-only = a capsule snap, reported).

- **Measured (Fri Nov 27, ~16:05):** headless suite p46a_s5: 49 scenarios, 0 FAIL (rule 23 PASS on all 49; rule 24 PASS on 34,
  N/A on 15; worst locomotion contact 15.1 cm, enemy_ground_assault). Render runs (1280x720, check_rules 8 / 16 / 23 / 24 all PASS):
  start_stop worst planted-foot slide 5.7 cm in 31 contacts (v8: ~45 cm per stop contact; foot_slide_v8.py finds no contact > 15 cm
  in any stop), reversal_run 0.9 cm (v8: 331 cm on the stop after the reversal), stick_wiggle 1.8, probe_pad 8.2 (+ 3 run-pivot
  contacts reported, 141 cm max), landings 5.4 (11 landing / roll contacts reported), unfold_speed 3.3, afterburner_unfold 3.9;
  rule 23 max spike 1.4-4.7 cm, locomotion weight step <= 0.09 per frame. Roll chains (render): 200 m/s R1 R3 R2 R1 R2 R3 R1 R2 R1 R3,
  first R1 0.40 s at every speed (v8: 0.18 s at 200 m/s). Strips: Saved/Capture/p46anim/strip_{start,stop,reversal}.png.

## P46 camera + AI (p46_cam_ai; brief docs/briefs/p46.md, v8 findings 3 + 4, P44 open item "enemy jets rarely shoot")
- **Aim camera (`RJCharacterCamera.cpp`, `TickCamera`):** RMB / LT on foot (`URJCombatComponent::bAiming`) eases `AimCamA` in over
  `AimCamEaseIn` 0.25 s (out 0.3 s): arm `AimCamArm` 13 m, the view shifted `AimCamSide` 4.5 m right and `AimCamUp` 2.5 m up
  (spring-arm socket offset = a parallel shift: the robot stands in the left third, the screen-centre reticle beside its right
  shoulder), FOV `AimCamFov` 62; an aim start below `AimCamPitch` -8 deg (no look input) eases the view up to it. Hip fire (a shot
  without aim): `HipCamA`, arm 13.5 m, 2.6 m right, 0.8 m up, held `HipCamHold` 1 s after the last shot, out over 0.5 s. Both are
  view only (CamRot = the stick's frame is untouched); the lazy / drone follow and the pitch recentre are off while either (or
  the melee two-shot) is on. Camera collision unchanged (own sweep; CamMin is capped at 80 % of the shorter arm).
- **Blaster aim (`RJCombatComponent.cpp`, `TickUpperPose`):** every armed frame `AimPoint` = the camera ray's first hit (RJWeapon /
  ground, `BlasterRange`), never closer than 15 m ahead of the fist along the ray; the arm (`AimDirCS`) and the shots go muzzle ->
  that point. Bots with `AIAimPoint` aim at it. A standing robot turns its body toward the aim beyond `AimBodyTurnDeg` 25 deg.
- **Melee two-shot:** a combo with a target (`Combat->MeleeTarget`) latches `MeleeCamTgt`; the view looks at the fighters'
  midpoint from `MeleeCamAngle` 70 deg off the player -> target line (side: nearer the current view, flipped when that arm is
  blocked within 70 %), pitch `MeleeCamPitch` -13, arm fitted to both bodies (`MeleeCamArm` 14-32 m), pivot / yaw / arm smoothed
  (4/s); held through the combo + the target's whole knockdown (knock-back, back landing, lie, get-up) + `MeleeCamHoldLie` 0.6 s
  (a kill 1.5 s; `MeleeCamMaxHold` 7 s; look input after the combo, > 30 m apart or a transform end it), in 0.35 s, out 0.8 s.
  View only: the stick keeps the pre-combo CamRot; the collision yaw push never turns CamRot while it is on. P45's 40 deg / 3.5 m
  shoulder swing (`MeleeCamA`) is retired (always 0).
- **Probes (bot runs with `-rjlog`, events column):** `p46ret:<c>` (aiming, the aim view fully in: signed clearance of the screen
  centre from the robot's projected bone box, half screen heights, + = clear) and `p46mv:<vis>:<a>` (the melee camera target's
  visible share of its projected box: on screen and not under the player's box when the player is nearer; a = two-shot weight).
  `ARJCharacter::P46ScreenBox` / `P46CamLoc` / `P46CamQ` / `P46CamFov` (this frame's view) / `SetBotCamRot` / `GetBotCamRot`.
- **Rules (`Tools/test/rules_p46_cam.py`, loaded by check_rules.py):** 25 = reticle off the robot on every aiming frame (FAIL c <= 0,
  or aim held >= 0.6 s without a probe); 26 = melee target visible (FAIL > 15 % of the full two-shot frames under 50 % visible, or
  a hold < 1.5 s after the combo's 3rd hit). Box tests (bone AABBs) are conservative. `rules_p46_cam.py --log <game.log>`:
  enemy-jet bursts per jet while the player is within 2 km (worst gap > 12.5 s = FAIL) and enemy crashes (`RJTEST enemy N CRASH`).
- **Enemy jet gun passes (`RJEnemyController.cpp`, `JetEngage`):** patrol -> engage when the player (jet OR robot) is within
  `EnemyEngageRange` 2 km. Stage 0 attack run: lead pursuit at `EnemyPassSpeed` 130 m/s (boost only; match a faster target beyond
  gun range; no brake: a braking jet sank into the ground), a ground target approached ~250 m over it until 1.3 km out, any dive
  <= `EnemyPassMaxDiveDeg` 22 deg and never aimed below `EnemyPassFloorAGL` 90 m over the ground / roofs; bursts
  `EnemyPassBurst` 0.9 on / 0.45 off within `EnemyGunRange` 800 m and `EnemyPassConeDeg` 12 deg (a jet target 21 deg, ahead);
  break at `EnemyPassBreakDist` 250 m / when passed (after the target was ahead) / below 72 m AGL / 14 s: a climbing turn away
  for `EnemyPassBreakTime` 2 s, then (ground target) extend to `EnemyPassExtendDist` 800 m (<= 4.5 s) or (jet target) straight
  into the next run. After `EnemyPassesBeforeAssault` 2 passes on a grounded player the extend stays low and the jet goes into
  the ground assault's pursuit run-in (strafing bursts on the way in, then the unfold at speed + fight on foot). All jet aims
  (except the low run-in) are clamped to <= 75 deg off the flight path and pitch [-27, +40] deg: no split-S into the city.
  RobotToJet escapes along the clearest of 8 headings. The director's tokens still cap shooters at `EnemyMaxShooters` 2. Log
  lines: `RJTEST enemy N burst k t= ... dist`, `RJTEST enemy N pass k t= closest / break reason`, `RJTEST enemy N CRASH`.
- **Scenarios (`RJGameModeBotsCombat.cpp`, `RunBotP46Cam`; bots aim THROUGH THE CAMERA: `SetBotCamRot` toward the target, no
  AIAimPoint):** `blaster_aim` (L_Test street: RMB aim at a robot 40 m ahead / 15 m right, fire, aim-walk right firing),
  `blaster_hip` (jog at a robot 60 m ahead firing from the hip 2.1 s, hip view eases back), `first_minutes` (L_World tower roof,
  4 enemies: 2 jets ~2 km out, a roof robot 36 m ahead / 18 m right (passive until 6 s after the punches), a ground robot 1.5 km
  out; run, turn, stop, aim + shoot, close in, 3-punch combo (knockdown), run off the roof edge (dive fold), guns on the nearest
  enemy jet <= 11 s, transit to the SE plain line, afterburner through Mach 1, unfold low at ~200 m/s, roll chain, run; the
  player's HP floored at 1 (`bGod`) so the script always completes; `-rjseed` for the AI). `enemy_ground_assault` now lasts
  88 s (passes first, then the assault). `RJGameMode.h` declares `RunBotP46Cam` (P46-cam comment).
- **Measured (build 7a613f3 + fixes, 14:30-14:56):** suite p46s1 52 scenarios: rules 25 / 26 PASS everywhere (aim clearance min
  0.17-0.25 half heights; melee target visible median 0.80, two-shot held 5.15 s after the 3rd hit). Renders 1280x720 (p46v_*):
  rules 25 / 26 PASS, first_minutes 78 s, rules 1-3, 8, 16, 18-20 PASS on the render. Frame time, first_minutes rendered (4
  enemies firing, a kill explosion, the city): 2048x1152 p50 12.6 / p95 15.6 / p99 17.2 ms (1.6 % > 16.7); 3456x2234 windowed
  p50 14.7 / p95 17.9 / p99 19.3 ms (13 % > 16.7; the city roof shots, not the jets: 8-11 ms in the sky). Enemy bursts:
  ground target 2.5 per 10 s while a jet within 2 km (worst gap 11.6 s); jet target 2-3 per 10 s, but gaps of 15-40 s while the
  player sits on its tail or outruns it (afterburner). No enemy-jet crash in the last runs (two before the flat-turn clamp).

## P46 repair (p46_repair; the v9 check `Saved/Capture/README.md` + the controls / combat critics; brief docs/briefs/p46.md)
Fixes, each verified on 1280x720 render runs (`-game -FPS=60 -Deterministic`, a shot every 2nd frame) with check_rules on the
render CSV, `Tools/capture/slide_audit_v9.py` / `foot_slide_v8.py`, `pose_pop_v9.py` (L_Test runs) and 30 fps strips:
- **Rule 23 pop at the end of the punch combo (HIGH):** the hand jump (132 cm) was a hurt flinch from a hit taken DURING the combo,
  shown from mid-clip at 0.85 the frame the combo ended. `URJCombatComponent::TickUpperPose`: a hit taken during a combo never
  resumes its flinch (`FlinchSkipHurtT`); `URJAnimInstance`: a NEW upper clip that enters past its start (or a loop entered at a
  high alpha) eases in over 0.2 s (`UpperAge` / `bUpperMidEntry`); punches / flinches from their own start keep their ramp.
- **The jet "falling apart" (HIGH):** the jet / fold / fall meshes follow the robot skeleton (leader pose), and a hit on the JET
  played the on-foot hurt flinch (upper clip on the TORSO subtree at 0.85 + the TORSO kick springs): the wing panels left the
  fuselage at every enemy-gun hit (v9 take F 20 / 25 / 26 / 41 s = HP drops at 20.53 / 25.17 / 26.32 / 41.90). The flinch clip and
  the TORSO kick are now on foot only (`ApplyDamage` + `TickUpperPose`); enemies' jets alike.
- **Static falls (HIGH, JC "instead of a static looking fall with one foot down"):** `TickFall`: A_FallLoop starts at once after an
  unfold and 0.15 s into a ledge drop whenever >= 0.7 s of fall remain (was 1.0 s; ledge hold 0.6 s), from a varied point of its
  6 s (`Rng`), and the reach pose returns only for the last 0.4 s (0.28 s crossfade); while A_FallPose shows in a fall, the loop's
  arms flail over it (upper layer 0.7, legs keep the reach; `FallArmT` continues the loop's clock). Rule 22 now judges falls
  > 0.9 s (was 1.2) and fails any A_FallPose hold > 0.6 s (it fails the v9 first_minutes: 0.97 s hold).
- **Run reversal = plant and push (HIGH):** `URJMovement::CalcVelocityNormal` run pivot: stage 0 sheds the speed along the old
  heading to `PivotPlantSpeed` 120 cm/s in ~`PivotPlantTime` 0.2 s (velocity turn <= `PivotPlantRateDeg` 60), stage 1 turns at
  `PivotTurnRateDeg` 420 at that speed until within `PivotPushDeg` 40 of the input, then the normal acceleration (rule 16:
  heading in 0.60 s). `TickFootLock`: during the pivot the feet hold at the standing cap and step one at a time (settle steps)
  to the turned stance. No A_Pivot clip exists (SPEC 1.3 fallback); A_TurnInPlace_* (1.7 s, root yaw in the clip) are unused.
- **Aim turn in 12 deg clicks:** the standing body follows the view smoothly (`bAimTurning`: rate = 6 x the remaining angle,
  <= 300 deg/s, its change <= 1500 deg/s^2, ends inside 3 deg) instead of the 720 deg/s facing switched on / off at 25 deg.
- **Melee view and controls:** two-shot `MeleeCamAngle` 65 (ini; was 70), in over 0.7 s / out 1.2 s (was 0.35 / 0.8: the view
  swung ~290 deg/s); while it shows, the stick reads the VIEW's yaw (`ARJCharacter::InputYaw`, blended by the two-shot weight):
  input stays screen-relative (bots' `StickToward` uses it). `MeleeDrive`: the drive speed drops <= 8000 cm/s^2 (a running punch
  brakes over ~0.26 s instead of 20.5 -> 10 m/s in one frame); a running punch at a target keeps the speed it can shed before
  the arrival point (5500 cm/s^2, 2 m in hand, the target's approach speed taken off). While a punch's legs blend in over the
  locomotion, each unlocked foot travels on an arc (0.3 x its distance from the root, <= 60 cm): a step, not a 2-3 m slide.
  A cut punch whose lock is let go under rising legs fades at 4 /s (`bSoftRelease`).
- **Knockdown clipping (NOT fixed):** `BeginKnockdown` (attacker position from `ApplyDamage` -> `KnockFromLoc`) asks the
  knock-back to carry the lying body >= 8.5 m from the attacker (up to 7 m/s); event `knock_gap:<cm>` on the victim. On the
  melee_combo render (rr_melee4, 4.4-7.4 s) the downed dummy still lies at the player's feet and gets up into him: the log shows
  `crash touchdown vh=0 slide=0 (phase was 7)`, i.e. the victim does not move at all during the knock-back phase (the push and
  the clip's own 2.1 m/s carrier both never reach its velocity). Open: find why phase 7's LockedSpeed does not move the victim.
- **Get-up with the stick held:** `CrashEnd` hands over to a WALK (the stale run weight from before the crash had A_Run show at
  once) and `GetUpEaseT` 0.7 s scales the turn toward the stick (35 % for 0.35 s, then back to 100 %); the get-up -> walk
  crossfade is meant to lift the feet on arcs like a landing (same open lift issue).
- **Heavy / light landings (partly):** an in-place landing (heavy, light, stagger) locks its feet from the end of the touchdown
  crossfade at the standing cap (`bInPlaceLand`): after it the feet hold to < 1 cm until the idle (render rr_land4); the
  FallPose -> landing crossfade is 0.2 s (was 0.12), `HeavyBrakeTime` 0.15 (ini; 0.25). NOT fixed: inside that crossfade the
  reach pose's forward foot is pulled ~2.1 m back under the body along the ground (rr_land4 foot R 212 / 119 / 76 cm net, the
  same as before); the arc lift coded for it (`bStepFade` / `LandStepH`) does not show in the evaluated pose - not found why.
  Rule 24: run-pivot contacts from > 5 m/s FAIL above 40 cm (were report-only); in-place landing contacts are now counted and
  reported apart ("IN-PLACE LANDING ... (open)") instead of being lumped with rolls.
- **Run chest roll:** `FRJPoseInput::TorsoRollCut` = run share x (1 - `RunTorsoRollScale` 0.5): the proxy turns TORSO about the
  facing axis by that share of the shoulder line's roll (thighs keep their transforms): the logged torso_roll swings +-5 deg
  instead of +-10 (stick_wiggle render: -5.2 / +4.7 vs v9 -10.3 / +9.3).
- **Combat stakes / enemies:** `RegenRate` 10 / `RegenDelay` 6 (ini; was 40 / 4). Enemy jets against a jet target open fire
  within 2.5 x `EnemyPassConeDeg` out to 1.25 x `EnemyGunRange` and break at 0.6 x `EnemyPassBreakDist` (~150 m); the director
  gives a jet that has not fired for 7 s the token of the shooter holding one longest (still <= `EnemyMaxShooters`). Crash:
  camera kick x1..1.8 and hit stop x1..1.6 with the impact speed (60..200 m/s); the <= 8 m/s drop beside the building stays
  (rule 21). An arm-flail overlay on A_CrashFallBack was tried and removed: it turned the TORSO off face-up (rule 21 0 %).
- **Bot scenarios:** first_minutes: the roof enemy's AI is on from the aim (it shoots back); the jet-gun chase keeps the aim
  within -20..+30 deg of the horizon, the throttle at 0.45, fires within 10 deg / 1.2 km of the target, up to 16 s (v9: never
  fired, climbed to 87 deg at 125-210 km/h). enemy_ground_assault: once the attacker is on foot within 250 m the player turns
  the view onto it, aims and fires bursts (`GaFightT`).
- **Measured (Fri Nov 27, 18:10-18:50; final build = HEAD + this commit; renders 1280x720, `-FPS=60 -Deterministic`):**
  first_minutes render (rr_fm4, L_World, -rjseed=7): check_rules 1-3, 8, 16, 18-20, 22-26 all PASS; rule 23 max spike 9.1 cm (v9:
  FAIL, hands 132 / 56 cm at the combo end); the fall after the unfold: A_FallLoop 76.47-77.09, the reach (with the arm overlay)
  only the last 0.47 s (v9: the reach held 0.97 s); jet pitch max 39.6 deg (v9 86.9), jet guns fire 47 frames, 12 hits (v9: 0
  rounds); jet frames under 6 enemy-gun hits (25.0-27.9 s) show an intact jet; min HP 160 / 300 (v9 261); punch from the run:
  speed drop <= 133 cm/s per frame (v9: 1050 in one frame), no punch contact over 15 cm (rr_fm: 308 cm before the leg-step lift);
  melee two-shot camera <= 131 deg/s (v9 ~290); aim body turn <= 5 deg per frame (v9: 12 deg clicks with 2-4 frame holds).
  probe_pad render (rp6 build): the reversal is 0.60 s (rule 16), no reversal contact over 15 cm (v9 116 / 130 / 141 cm);
  reversal_run render: 0 contacts over 15 cm, pose_pop_v9 no pop on the 3 reversals and the stop (its flag at the run's
  start 0.97 s is the scene fade-in, strip checked); start_stop render: pose_pop_v9 0 of 6 events, worst slide 5.7 cm;
  stick_wiggle render: torso_roll -5.2 / +4.7 deg (v9 -10.3 / +9.3); unfold_speed render: rule 22 PASS on 3 falls > 0.9 s;
  melee_combo render (rr_melee4): rules 23 / 24 / 26 PASS (visible median 0.74), punch contacts 48 / 61 cm reported (v9 48 / 55).
  Frame time, first_minutes rendered at 2048x1152 windowed, no shots (load average ~4.2): p50 12.6 / p95 15.8 / p99 17.3 ms,
  2.0 % of frames > 16.7 ms (v9 check under load 10-11: p95 19.2 / 20.6; the P46 cam measurement 15.6).
  Headless suite rs6 (52 scenarios, final build): check_rules 0 FAIL (rule 8 52/52, 23 52/52, 24 37 PASS / 15 N/A, worst
  locomotion contact 18.0 cm, 22 4/4, 21 5/5, 25 4/4, 26 3/3). `rules_p46_cam.py --log`: enemy_ground_assault PASS (worst gap
  11.6 s; the player now aims + fires back once the attacker is on foot); first_minutes still FAILs it (enemy 0 38.2 s from t=61.8
  while the player runs the Mach-1 transit and the unfold, enemy 1 25.2 s from t=74.1 after the player is on the ground and
  rolling): the token steal did not change these gaps (the jets are in break / extend or outrun, not token-starved). Open.
- **Open after this round:** knockdown bodies still overlap (victim never moves in the knock-back phase); the heavy-landing
  touchdown crossfade still drags the reach foot ~0.8-2.1 m (the arc lift does not show; suspect: the foot's distance is taken
  from the mesh origin, which the landing's pivot offset moves next to the reach foot); first_minutes enemy-jet burst gaps
  (above); the player's jet guns only open ~16 s into the dogfight (217 m, 10 deg; 47 firing frames, 12 hits, no kill); the
  enemy jets still break at ~150 m and pass fast (seen as jets only briefly); standing punches' own footwork slides 48-61 cm
  (reported); a fast corner at 9.9 m/s skids 30 cm (probe_pad 61.03, reported); the crash fall pose is unchanged (the arm
  overlay broke face-up; only the kick / hit stop scale with speed).

## P48 audio integration (p48_audio_int; brief docs/briefs/p47_crash.md section p48_audio_int, docs/briefs/p48_sound.md)
JC P48: gunshots = high-caliber rounds; a round hitting a robot (or a jet) = a bullet hitting metal. The offline sounds
(`7ab8962`) are imported (`Tools/ue/content/import_audio.py`, report `Tools/ue/content/_out/import_audio.json`: 245 waves, 53 cue
keys incl. `bullet_hit_metal` with 8 variants, 0 missing) and hooked up. Code blocks are marked `// P48-audio`.
- **`URJAudioCues` (DA_AudioCues) P48 fields** (defaults = cues.json `rules.p48.runtime`, set by the import): `PitchSpread`
  (key -> s: pitch x U(1-s, 1+s) per trigger, one factor for every layer: `blaster_fire` 0.03, `bullet_hit_metal` 0.06),
  `EchoDuckKeys` [`blaster_fire`] + `EchoDuckFade` 0.03 s, `MetalHitJetGunVolume` 0.6, `MetalHitMinGap` 0.05 s, `EnemyShotVolume`
  0.708 (-3 dB).
- **`URJAudioComponent`**: `RandPitch(Key)` (FRandomStream seeded by the owner's name: -Deterministic runs repeat), applied in
  `PlayCue` / `PlayCueIn` / `PlayCue2D` / new `PlayCueAt(Key, Loc, Vol)` (3D at a world point, ATT_RJ; logs cues / cue_db like
  PlayCue). Echo duck: a new trigger of an `EchoDuckKeys` key fades the previous trigger's delayed voices (the echo layer,
  +0.07 s) out over 0.03 s and drops its unstarted ones. `PlaySound` returns the spawned `UAudioComponent`. Existing signatures
  unchanged.
- **Cue log** (for the offline soundtrack; nothing without `-rjlog=`): with `-rjlog=<x>.csv` every cue of every character goes
  to `<x>_cues.csv` (`t,owner,player,src,key,vol_db,pitch,x,y,z,dist_m`; t = world seconds; src `self` / `at` / `2d` / `in`
  / `loop`; dist_m from the player camera = the listener), plus each enemy's sounding loops every 0.1 s. Flushed every 1 s of
  the player's tick, at 16 KB and at EndPlay.
- **`URJCombatComponent`**: `Impact()` on a character (robot or jet, enemy or player, dead or invulnerable: the round still hits
  armour) -> `MetalHit()` = `bullet_hit_metal` at the hit point, <= one per 0.05 s per shooter, jet-gun hits x0.6, enemy
  shooters x0.708; world hits keep `blaster_impact` (now <= one per 0.05 s per shooter) / `gun_impact` (x0.5, every 2nd round
  as before). The jet guns play a metal hit on EVERY round that hits a character (FX still every 2nd round). Enemy
  `blaster_fire` at -3 dB (rules.p44.blaster).
- **Audio (offline, P48 review fixes)**: `bullet_hit_metal` variants 6 and 8 now use generated real ricochets (ElevenLabs
  `ricochet_e`, `ricochet_d`; 42 credits, P48 total 335 of 2,500) instead of the owned pure-tone glides; every metal variant's
  true peak at its gain <= -1 dBFS (was +0.6 dBFS on variant 7; `build_audio.py` `play_peak_cap`, worst now -1.8);
  `jet_guns_tail` spins down as a pulsed mechanical whir over a -10 dB drive tone (0.8-1.4 s after the stop: was a lone
  harmonic tone at -46.6 dB, peak prominence 66 dB; now -58.8 dB, spectral flatness 0.35).
- **Offline soundtrack**: `Tools/capture/build_soundtrack_v11.py` = v7 + the cue log (enemy cues + world-point cues at their
  distance: ATT_RJ 25 m inner, -60 dB linear over 400 m, air LPF 18 kHz x exp(-d/350 m); the trigger's pitch; echo duck;
  player cues the CSV row missed, e.g. hit_taken from an enemy's shot; clock aligned by the player cues found in both). Without
  a `<take>_cues.csv` its output is byte-identical to v7.
- **Measured (render run `Saved/RJTest/p48a_fm`, L_World first_minutes -rjseed=7, 101 s)**: CSV `cues`/`cue_db`: player
  blaster_fire 4 x 0.0 dB, bullet_hit_metal 4 x 0.0 dB (arm gun on the roof enemy) + 5 x -4.4 dB (jet guns); cue log: enemy
  blaster_fire 4 x -3.0 dB, enemy metal hits on the player 63 x -7.4 dB (jet guns) + 4 x -3.0 dB (arm gun), smallest gap per
  shooter 0.050 s, enemy gun_impact 121, hit_taken 61 (the CSV row carries 0 of them: other actors' ticks); pitch
  blaster_fire 0.973-1.014, bullet_hit_metal 0.942-1.060. Demo from this run: `SourceArt/audio/demo_p48_ingame.m4a` (t 5-15 s,
  -16.4 LUFS) + `.txt`.

## P47 crash physics (p47_crash; brief docs/briefs/p47_crash.md items 1-8; JC P46 / P47)
JC P46: a crash into a building bounces off the way the impact physics says (head-on: back a little and straight down; at an angle:
deflected along the wall), turns humanoid very quickly, and falls back first with face, chest, arms and legs pointing away from
the travel. P47: "if possible, ragdoll physics". Code blocks are marked `// P47-crash`; tuning `RJTuning.h` category "P47 Crash"
(`bCrashPhysics` = false restores the P44 crash). Punch knockdowns keep their P44 path (`bCrashP47` false).
- **Architecture shipped: kinematic physics, not a Chaos ragdoll.** The capsule flies the item 1 trajectory (CharacterMovement
  falling + the spread body's drag), the mesh pivot holds the TORSO bone on the item 3 back-first frame turning about the posed
  centroid, and the four limbs are simulated as damped rotational pendulums pushed by the air (stiffness and turbulence grow
  with the airspeed, the hit throws them by its normal speed), applied in the anim proxy (`FRJPoseInput::CrashLimbW /
  CrashLimbDirCS`: each limb root UPPERARM_L/R, THIGH_L/R turns root -> HAND / FOOT toward the simulated direction; the
  elbow / knee keep the clip's bend; every stage mesh follows as a leader-pose follower). Ground impact = A_LandBack +
  friction slide + A_GetUpBack. Why no PhysicsAsset ragdoll: 691 bones (17 group bones, 670 part bones), the native proxy
  poses the leader and four leader-pose followers, a ragdoll -> get-up blend needs a pose-snapshot layer in the proxy; the
  kinematic version met every rule-27 measurement and the rendered checks, the ragdoll was not prototyped (open).
- **Item 1, impact (`BeginCrash`).** n = the hit normal (3D), v_n = v.n, v_t = v - v_n n; bounce speed b = CrashBounceA
  |v_n|^CrashBounceP (m/s; 0.1825, 0.756), e = b / |v_n|; dv_t = min(|v_t|, mu (1 + e) |v_n|) (mu 0.4); v' = b n + v_t - dv_t
  v_t/|v_t|, upward part <= CrashBounceUpMax 15 m/s. Measured head-on: 75 m/s -> 4.8 m/s back (e 0.064), 145 -> 7.9 (0.054),
  234 -> 11.3 (0.048); the first frame's velocity equals the formula within 0.1 deg / 0.2 %. After the bounce
  `URJMovement::bCrashDrag`: a = -k|v|v (terminal CrashDragTerminal 45 m/s) - CrashDragH v_h (2.0 /s: horizontal ~10 % after
  1.15 s). Token `p47i=vin;n;v';e;mu;hit point` on the crash row.
- **Item 2, transform.** A_UnfoldFall (0.792 s) at length / CrashUnfoldTime (0.26 s): x3.05, stage swaps at their clip times;
  then A_CrashFallBack over CrashFallBlend 0.25 s. Measured 0.268-0.272 s after the hit stop in every case (token `p47u=`).
  The body turns from the jet's attitude to back-first during it (pivot slerp, <= 900 deg/s; the limb dynamics start at half
  the unfold).
- **Item 3, back-first frame (`CrashP47Air`).** back = the velocity direction (followed at 14 /s, <= 360 deg/s); the last
  CrashGroundAlignTime 0.6 s before the predicted touchdown it turns to straight down (and the limbs lift) so the back lands
  first; a ground / terrain hit (|n.z| >= 0.7) uses (v_x, v_y, -|v_z| - 15 m/s) (a bounce off the ground lands on the back).
  head = (n + up, wall) or (2 up - actor forward, ground) across the back, turned <= 200 deg/s, never through a flip. The
  torso rotation the pivot cancels is the clip's own, low-passed 0.08 s (no whirl from the x3 unfold). At the touchdown the
  actor yaw turns (relative values only, inside the scoped move) so A_LandBack's head lies where the body's head is.
- **Item 4, limbs.** w = min(7 + 0.12 v, 14) rad/s, zeta 0.35, turbulence min(0.7 v + 0.08 v_n(impact) e^(-t/0.8), 30)
  rad/s^2 (v m/s), swing <= 4 rad/s, trailing targets: arms chest + 0.75 side + 0.35 head, legs 0.8 chest + 0.45 side -
  0.8 head; weight 0.85, eased in over 0.25 s, out over 0.2 s at the touchdown.
- **Item 5, ground.** Slide v_h (<= 18 m/s) decelerating at mu g (0.6): length v^2 / (2 mu g); the get-up waits for the slide to
  stop. A get-up with the stick held hands over as a start from the idle stance (velocity 0, the start-step logic plants a foot)
  and turns at 20 % steer for 0.5 s, eased back over 0.7 s (`GetUpEaseLong`): crash_p47_stick left-foot slide at the hand-off
  222 cm -> 37 cm, turn 225 -> 120 deg/s.
- **Item 6, camera.** The crash framing turn is capped at 45 deg/s around `CrashCamYaw` (the impact's yaw), the jet view no
  longer chases the bounced velocity while it blends out (now over 1.2 s). Measured <= 58 deg/s (0.25 s windows) on all cases.
- **Item 7, sounds.** `crash_impact` gain 0.55 (<= 60 m/s) .. 1 (>= 250 m/s); `crash_land` once at the back touchdown; a lighter
  `landing` (0.2-0.45) at A_LandBack's bounce (clip 0.30 s) when the touchdown vz > 12 m/s; the `crash_fall` loop while airborne
  (in 0.3 s, out 0.15 s, x clamp(v, 15, 45) / 45).
- **Item 8, tests.** Scenarios `crash_p47_a0` / `_a30` / `_a60` (80 / 150 / 250 m/s at 0 / 30 / 60 deg from head-on, 100 m up,
  L_Test tower -X face), `crash_p47_low` (150 m/s head-on 25 m), `crash_p47_terrain` (150 m/s, -35 deg into the ground),
  `crash_p47_stick` (head-on, stick held from the lie). CSV token `p47=` every crash frame (player, -rjlog): phase; torso xyz;
  velocity; back; head; HAND_L / HAND_R / FOOT_L / FOOT_R / HEAD relative to the torso; ground z; limb weight; unfold progress.
  `p47td=` torso + impact velocity at the touchdown. **Rule 27** `Tools/test/rules_p47_crash.py` (a)-(j) (docstring), hooked in
  check_rules.py; rule 21 defers its <= 8 m/s / face-up-fall / 3.3 s checks to rule 27 on a P47 crash. Stand-alone per-case
  table: `python3 Tools/test/rules_p47_crash.py <csv>`. Renders: `Tools/test/p47_renders.sh <prefix>` (game camera + fixed side
  camera `-rjdbgcam=90,4500,-8`, shots every 0.1 s).
- **Measured (build p47b12/13, suite p47s10):** touchdown distance from the hit point (m) by speed 80 / 150 / 250 m/s: head-on
  8.3 / 9.8 / 11.7 (along-wall drift 0.0); 30 deg 7.8 / 11.7 / 17.6 (drift 2.8 / 7.7 / 14.6); 60 deg 20.3 / 39.2 / 61.1 (drift
  19.4 / 38.6 / 60.6). Back-first + limbs trailing on 95-100 % of the airborne frames after the unfold (258/258, 261/270,
  263/270, 257/270, 262/270, 266/271, 267/271, 267/273, 267/274; low 101/110). Fall from 100 m 4.85-4.95 s, touchdown vz 34.9
  m/s, crash -> get-up 7.0-7.1 s (low 4.35 s). Hand / foot speed over the torso's after the unfold <= 30 m/s; joints <= 20 cm
  under the ground while lying; settled 0.05-0.07 s after the touchdown on the 100 m cases (no horizontal speed left), 1.9 s on
  the terrain skim (11.7 m/s slide, ~11.6 m).

## P47 repair (p47_repair; check v11 `Saved/Capture/README.md` "Open problems (v11)"; JC P46 "only include the crash fall looking the same at any speed", P47, P48)
Code blocks marked `// P47-repair`. Tuning in the `// ==== P47-crash` block of `RJTuning.h` (category "P47 Crash").
- **The fall depends on the impact speed (finding 1).** `CrashDragH` 2.0 -> **0**: after the bounce only the spread body's
  quadratic air drag acts (terminal 45 m/s; the extra linear horizontal damping had braked the horizontal speed to ~0 in ~1.2 s,
  41 g on the 60 deg 234 m/s case, so every 100 m crash became the same vertical drop). Restitution at the brief's lower end
  (`CrashBounceA` 0.144, `CrashBounceP` 0.77: 80 m/s head-on -> 4.2 m/s back, 200 -> 8.5, 250 -> 10.1) so a head-on hit still
  falls mostly down. The hit's shock on the limbs is stronger (`CrashLimbShock` 0.08 -> 0.14 rad/s^2 per m/s of |v_n|) and decays
  over `CrashLimbShockTau0 + CrashLimbShockTauV |v_n|` (0.4 + 0.008 s per m/s: 1.0 / 1.56 / 2.27 s at 75 / 145 / 234 m/s head-on;
  was a fixed 0.8 s): limb motion relative to the torso +1.5 .. +2.5 s head-on 1.40 / 1.77 / 2.41 m/s (v11 1.24-1.36), the travel
  1.5-2.5 s after a head-on hit is 12 / 19 / 26 deg from vertical (v11 0-1). Measured (suite r47m9/12, the check's own
  `crash_v11.py`): horizontal speed 1 s after the hit head-on 3.9 / 6.4 / 9.2 m/s (v11: 0.7 / 1.2 / 1.8), 30 deg 10.2 / 19.0 /
  29.2, 60 deg 40.3 / 66.8 / 91.5 (v11 6.8 / 12.6 / 19.0); horizontal deceleration beyond the quadratic drag <= 0.3 m/s^2 (v11:
  up to 406 m/s^2 total); touchdown out from the wall foot head-on 22.2 / 32.7 / 44.3 m (along-wall drift 0.0), 30 deg 19.4 / 27.7
  / 35.1 m out and 38 / 73 / 113 m along, 60 deg 12.1 / 14.8 / 16.7 m out and 156 / 248 / 328 m along; touchdown horizontal
  speed head-on 2.5 / 4.0 / 5.7, 30 deg 6.3 / 11.0 / 15.3, 60 deg 19.0 / 24.4 / 26.9 m/s (v11: 0 in every 100 m case).
- **The slide grows with the speed (finding 3).** Deceleration `CrashSlideMu` g + `CrashSlideDragK` v^2 (0.6 g + 0.03 /m: a fast
  touchdown ploughs off speed quickly), the 18 m/s cap removed (`CrashSlideSpeedMax` 100 m/s = safety only). Slides head-on 0.6 /
  1.4 / 2.6 m, 30 deg 3.0 / 7.9 / 12.9 m, 60 deg 17.2 / 22.8 / 25.3 m, terrain 50.7 m (v11: 0.21-0.24 m in every 100 m case).
  Crash -> get-up 7.0-10.3 s (<= 12).
- **Terrain skim lies back (finding 4).** After a ground / terrain hit (|n.z| >= 0.7) the back reference is the travel tilted
  `CrashGroundBackTiltDeg` 22 deg below the horizontal (was 15 m/s down = ~10 deg: an upright glide); the ground align before the
  touchdown turns it to 50 deg below the travel (back.z ~ -0.77, the back lands first) instead of straight down; the spine turns
  across the travel (`CrashHead` lateral + 0.25 up: with the spine along a horizontal travel the shoulders or hips always lead);
  a fast skim (`CrashSkimS` 0 at <= 10 m/s horizontal .. 1 at >= 30) drives the limbs at weight 1 and pushes them downstream
  (-v x 2.5; walls -v x 0.6, which a fall straight down already had through the chest term). The limb sideways spread is
  projected across the travel. The TORSO reference low-pass is 0.02 s once the unfold is done (0.08 s during it: the torso lagged
  its frame up to ~40 deg in the fall-clip crossfade). Terrain 140 m/s (r47m9): back vs travel median 36.5 deg (v11 49), all four
  limbs behind the torso on 37 % of the skim frames (v11 8 %; the leading shoulder's hand stays within ~0.6 m of the torso plane),
  rule 27 (f) 30/30 on the tilted reference.
- **Rule 27 (h) leg whip.** The limbs hand over to A_LandBack by smoothstep over `CrashLimbOutTime` 0.4 s (was linear 0.2 s):
  the largest hand / foot speed over the torso is 24-25 m/s in every matrix case (v11 29.8 headless / 30.0 rendered).
- **Rule 27 (i), side camera.** `-rjdbgcam` orbits at `CrashCamYaw` during a P47 crash (the touchdown re-expresses the actor yaw by
  up to 180 deg; the debug camera swung 709 deg/s with it).
- **probe_pad rule 24 (finding 2, regression).** `TickFootLock`: after a pad reversal the stance foot was still locked 2.6 m from
  the turned body (pivot cap `FootLockIdleMax`); when the walk started the cap shrank at 300 cm/s and dragged that foot 52 cm along
  the ground. Now a locked foot that the shrinking cap would drag (offset > the new cap + 25 cm, body moving) takes a lifted
  catch-up step to the clip's foot (0.2-0.32 s, lift 0.2 x distance, 15-50 cm; a start does not cancel it; token
  `catch_step=<L|R>;<cm>`) and lets go at its end. probe_pad: worst locomotion contact 12.1 cm (v11 51.7; v10 12.1).
- **Dead targets (finding 5).** `URJCombatComponent::Hitscan` ignores dead / hidden characters in both traces: rounds fly on to
  the world behind. jet_guns_target: 24 metal hits, 0 after the kill (v11: 73 of 97 after it); blaster_aim 0 after the kill.
- **Rule 27 updates** (`Tools/test/rules_p47_crash.py`): (a) uses the new restitution constants; (c) head-on: drift <= 3 m and the
  touchdown no farther out than the torso's start + 1.25 x the air-drag-only path from v' + 3 m (the old "<= 15 m" needed the
  extra brake); (f) ground hits use the tilted reference and judge the align window too, "n/j" marks < 20 judged frames; (h)
  settle <= max(3 s, slide time + 1.5 s); new **(k)**: on a wall hit from >= 50 m the horizontal speed 2 s after the hit is >= 60 %
  of the air-drag prediction, and per angle the speed at +2 s, the touchdown speed and the slide grow with the impact speed.
- **Ragdoll (P47): not built.** See docs/status/p47_repair.md.
- **Verification (final build r47b12, a1e3cc7):** headless suite `r47s3` 58 scenarios, check_rules 0 FAIL (rule 24 43/43, rule 27
  11/11). Rendered runs (1280x720, real renderer, a shot every 0.1 s; `Tools/test/r47_renders.sh`): `r47r2` crash matrix from the
  game camera and the side camera (a0 / a30 / a60 / terrain / low) + crash_p47_stick, and `r47r` (build r47b11, identical code
  outside the crash limb shock) probe_pad, jet_guns_target, blaster_aim, blaster_hip: check_rules 0 FAIL on every render CSV;
  game camera <= 46 deg/s, side terrain camera 0 deg/s; probe_pad worst contact 12.1 cm; 0 metal hits after a kill. Sheets in
  `Saved/Capture/r47/` (head-on / 30 deg / 60 deg by speed, terrain game + side, pad catch step).

## P55 (JC, Sat Nov 28 9:29 AM): camera up/down flipped
`ARJPlayerController`: the right stick's look Y is negated (stick up = camera pitch down) and the mouse look Y is negated on foot and
in the jet's free look (C); the jet's mouse aim (steering) and the jet's left-stick pitch keep their signs. `ARJGameMode::FeedSlatePad`
negates `RightAnalogY` so pad-path bots keep their intended look. Verified: probe_pad + probe_kb (p55) 0 FAIL.

## Lambo phase 1 seams (lambo_phase1; SPEC_LAMBO v2.2 3.10 / 6.2 phase 1) — the jet unchanged (null def = jet)
Every seam returns today's jet value when `ARJCharacter::Def` is null (the jet robot, the enemies, the packaged app). Gate: the
58-scenario jet suite identical to the golden set (`golden_diff.py`, exact) + 0 rule FAIL + 3 rendered runs.
- **Def hook**: `URJTransformerDef : UPrimaryDataAsset` (`RJTransformerDef.h`, -> `unreal.RJTransformerDef`): `config`
  (URJGameConfig, null = DA_GameConfig), `tuning` (TMap<FName,float> overrides of URJTuning float / int / bool fields), `tuning_vec`
  (TMap<FName,FVector>; FVector2D fields take X, Y), `air_centroid_z` 400, `robot_capsule` (160, 400), `sidecar_y_is_ue` false,
  `fold_rate_one_after_lower_start` false, `placeholder_clips` true. `ARJCharacter::Def` (UPROPERTY, set before BeginPlay; no
  setter / spawn path yet: the car class comes in phase 2). With a def, BeginPlay calls `ApplyDef()` first (per-pawn tuning,
  then capsule, mesh offset, boom arm, FOV, braking, jump vz, step height, walkable angle again) and `LoadConfig` takes
  `Def->Config`; `placeholder_clips` false logs each missing role instead of the jet's placeholder clips, and every loaded clip's
  `URJClipData::NoCentroidZ` (runtime, default 400) = `AirZ()`.
- **`Tu()`**: `ARJCharacter::Tu()` = `TuningOwned` (a `DuplicateObject` of the URJTuning CDO + the def's overrides) or the CDO.
  All 68 `URJTuning::Get()` calls in RJCharacter / Modes / Crash / Camera .cpp, `URJMovement` (`URJMovement::Tu()` through
  CharacterOwner) and `URJCombatComponent` (private `Tu()` through Owner) now read `Tu()`; enemies (no def) get the CDO. The other
  18 calls (enemy controller / director, game mode + bots, missile, player controller) stay on the CDO.
- **Body sizes**: `AirZ()` (400), `CapsuleHalf()` (400), `CapsuleRadius()` (160), `GroundStartZ()` (= CapsuleHalf + 5 = 405) replace
  the player-body literals: `CentroidAboveRoot`, `ClipCentroid` (now a member), `RJClipData::CentroidAt` (NoCentroidZ), the jump
  sweep and the ground -> fall sweep in `OnMovementModeChanged` (`SweepVertical(... - AirZ())`), `FoldTakeoff` (fallback `AirZ() + 52` = 452, After = AirZ()),
  `UpdateLandLead` (x2), the landing fade `LandFadeZ`, the roll-chain centroid lambda; game mode `EdgeDistance`, `ClearAhead`
  (capsule), the street-width probe, `FindTestStart` (x2, 405 -> `GroundStartZ()` of the player pawn, 405 without one); director
  `PickSpawn` ground fallback (the player's AirZ; the enemy's own +405 stays). Not routed (unrelated or enemy body): the
  placeholder clips, enemy controller 175 / 310 / 327, crash slide speeds, trace lengths, the jet scenarios' +405 start literals.
- **`bSidecarYIsUE`**: `SidecarY(y)` (= -y for the jet) at RJCharacter `ClipCentroid`, Modes `LandFadeXY` and the roll-chain lambda,
  Crash `CrashCT` (the 4 sites of SPEC 3.10).
- **Virtual hooks** (base = the jet's code): `SwitchToVehicle()` (= SwitchToJet; TickFold's two calls), `TickVehicle(Dt)` (TickModes
  `Jet` and `Drive` cases; base: TickJet in Jet), `TickVehicleLoops(Dt)` (false = TickLoops keeps the jet branch; true makes every
  jet loop silent, incl. jet_idle), `TickVehicleCamera(Dt)` (true = TickCamera returns at once), `TestPlaceVehicle(Loc, Yaw, Speed)`
  (= TestPlaceJet level; used by `Revive`), `IsVehicleForm()` (Jet || Drive; the three punch target tests in RJCombatComponent,
  C2), `FoldGroundRate(C, V)` (TickFold rate seam, below), `CanHopFold()` (true; gates the standing hop-fold and the blocked-dash
  hop-fold: false stays on foot), `AirFoldEntry(C)` (= max(TakeoffTime, 0)). Camera: `Drive` joins the jet rig list (C3).
- **`ERJMode::Drive` = 10** appended after `Dead` (CSV `mode` 10). Never entered by the jet.
- **TickFold rate seam**: `FoldGroundRate` = `clamp(V / carrier, 0.6, 1.6)`; with a def whose `fold_rate_one_after_lower_start` is
  true it returns 1.0 from the clip's `lower_start` event on (SPEC_LAMBO 3.6 item 2). StartFold's entry rate is unchanged.
- **Wheel pose input (inert)**: `FRJPoseInput::Wheels[4]` (`FRJWheelPose`: Bone, SpinRad, SteerRad, Axis) + `NumWheels` (0); the proxy's
  early return is gated on `NumWheels == 0`; the post-pass itself is phase 2 (B2).
- **Switch edge (inert)**: `FRJInput::bSwitchCharEdge`, kept / cleared with the other edges; nothing sets or reads it yet.
- **CSV**: 21 columns appended after `kills` (`ARJCharacter::VehicleLogHeader()` / virtual `VehicleLogCols()`): `char` (jet), then
  `car_throttle` (SPEC 4.2 says `throttle`, which is already the jet's column at index 57: a second `throttle` would shadow it in
  csv.DictReader, so the car's pedal is `car_throttle`), `brake, handbrake, steer, steer_deg, slip, yaw_rate, gear, rpm, wheel_w,
  wheel_step_deg, wheel_blur, gap_fl, gap_fr, gap_rl, gap_rr, susp_pitch, susp_roll, cam_dist, cam_occl` (jet: all 0).
- **Bot-run burst seed** (RJCharacterCrash.cpp `Die`): with `-rjseed=` / non-empty `-rjbot=` the parts-burst seed hashes the actor
  name (`GetTypeHash(GetName()) + seed`) instead of `GetUniqueID()`: the def class shifted every object id by 2 (target ids 77403 ->
  77405) and so changed player_death_respawn's burst pose; any later UClass (the car class) would do it again. Normal play keeps
  `GetUniqueID()`. The golden set was re-made from `p1b` (old set kept in `~/MiamiBlueTransformer/12_game/golden_jet_p0b_a`).
- Left for later phases (SPEC 3.10): the camera blend at a ground fold, `bCarDrive` / `CalcVelocityCar`, the wheel post-pass, the
  controller's `bCar` branch, HUD Drive branch. (`UnfoldOnGround()`, `-rjchar`, `RJ_RULES`: lambo_phase1b, below.)

### Lambo phase 1b (lambo_phase1b; SPEC_LAMBO 6.2 rows 0.5 and 1) — the jet unchanged
Supersedes two lines above: `URJClipData::NoCentroidZ` is GONE (it was state on shared clip assets), and the tuning copy is no
longer a `DuplicateObject`.
- **`-rjchar=<name>`** (`ARJGameMode::SpawnDefaultPawnAtTransform_Implementation`): none / `jet` / `none` = `Super` (engine spawn);
  `jetdef` = transient `DA_JetZero` (all defaults, `Config` = the jet's `URJGameConfig::Get()`); `car` = `/Game/RobotJet/Data/Car/DA_Car`;
  `/Game/...` = that def. With a def: deferred spawn, `Def` set, `FinishSpawning`. Unknown / unloadable: `LogRJ` Error + the jet.
- **`RJ_RULES`** (`Tools/test/run_scenarios.sh`): extra `<script> <csv ...> --json <out>` per run after check_rules; reports
  `<prefix>_rules_<name>.txt/json`; unset = unchanged.
- **`UnfoldOnGround()`** (virtual, jet false) + **`StartGroundUnfold()`** (virtual, base false = not handled): `StartUnfold` opens with
  `if (UnfoldOnGround() && StartGroundUnfold()) return;`.
- **One capsule source**: `URJTransformerDef::MakeTuning` = `NewObject<URJTuning>(Outer, NAME_None, RF_Transient, CDO as template)`
  + overrides, then `RobotCapsule` written into `CapsuleRadius` / `CapsuleHalfHeight` (a Tuning entry for them is ignored, logged).
  `Tu()` and `CapsuleRadius()` / `CapsuleHalf()` agree for every def.
- **`CentroidAt(T, NoCentroidZ = 400)`**: the no-track fallback is an argument; every C++ caller passes `AirZ()`.
- More player-body sites routed: `RJCombatComponent` melee fist fallback (`- O->CapsuleHalf()`), the `-rjspawn=water` / placeholder
  roof starts (`C->GroundStartZ()`). The bots' `RunBandMin` reads go through `C->Tu()` (per-character in
  `docs/status/lambo_tuning_table.md`); every other CDO read outside the character stays (jet-only, shared or enemy).
- Bot-run test in `UseSpawnRng()` / `UseFxRng()`: an empty `-rjbot=` counts (as RollRng); Die()'s burst seed unchanged.
- Tables: `docs/status/lambo_tuning_table.md` (379 URJTuning fields), `docs/status/lambo_400_table.md` (97 literal hits), generated by
  `Tools/lambo/tuning_table.py` / `body_table.py`.

### Lambo phase 2A1 (lambo_phase2a1; SPEC_LAMBO 3.1, 3.4, 3.10, 4.2, 4.5) — Drive on the proxy car, the jet unchanged
- **`URJTransformerDef::PawnClass`** (`TSubclassOf<ARJCharacter>`, Python `pawn_class`): the class `-rjchar` spawns with the def;
  null = the game mode's default pawn class (`-rjchar=jetdef` stays exact). The Display line is now
  `-rjchar=%s: def %s on %s (class %s)`. A class that is not an `ARJCharacter` logs an error and spawns the jet. New name
  `-rjchar=carproxy` = `/Game/RobotJet/Data/Car/DA_CarProxy`.
- **Wheel data on the def** (`Car`, `FRJCarDef`): `Model` (`FRJCarParams`, the 3.1 numbers), `Wheels` (`FRJWheel` x 4 in the order FL,
  FR, RL, RR: `Bone`, `HubBoneCm`, `AxleBone`, `SteerAxisBone`, `RadiusCm`, `bSteer` (Python `steer`), `SpinSignUE`, `KSpokes`
  (rim_symmetry, 0 = 40), `StageHubs` = `FRJWheelPart {Stage, PartBone, PartHubCm, PartAxle}` per visible stage), `Capsule` (Drive
  capsule, radius = half the measured track, half height = radius), `MaxStepHeight` 30, `WalkableDeg` 30. `CheckWheels()`: a def
  with wheels but no stage_hubs (or not 4 wheels, a radius <= 1 cm, an empty part bone / axle) is an error, logged by
  `ARJCarCharacter::BeginPlay` (`def X: car wheels load error: ...`).
- **`FRJCarModel`** (`RJCarModel.h`, header-only; `FRJCarParams` USTRUCT): one `Step(Th, Br, St, Hb, Dt, GL, GT, SlopeDeg, Radius[4],
  SpinSign[4])` in SI units: direction switch (pedal held 0.25 s near 0), slope gravity / auto hold, drive `Th min(ATrac, PM / vL)`
  (x `GearShiftCutMul` during `GearShiftCut` s after an upshift), resistance + brake toward 0, steer lock and 140 deg/s slew, bicycle
  yaw capped by the grip + handbrake yaw + 0.12 s lag, the body turning under the velocity, lateral grip (handbrake 0.35, drift 0.6),
  slip cap 55, the 97 m/s cap, gears / rpm, the UNCAPPED wheel spin per wheel. Line-for-line Python mirror:
  `Tools/test/car_model.py` (also prints the 3.1 targets). Tuned on the model (start values were 3.1's): ATrac 10.5 -> 10.0,
  ABrake 12.5 -> 11.0 (with 3.1's resistance terms the start values gave 0-100 km/h 2.75 s and 100-0 km/h 27.6 m).
- **`URJMovement`** Drive: `bCarDrive` (tested FIRST in `CalcVelocity`, before the robot's early-out; the jet never sets it),
  `Car` (the model), inputs `CarTh / CarBr / CarSt / bCarHb`, `CarRadius[4]` (m) / `CarSpinSign[4]`, logs `CarLast` (inputs + floor
  terms of the last step), `CarStep` (total), `CarFrame / CarStepsFrame / CarDtFrame`. `CalcVelocityCar`: body axes from the actor
  yaw, `VL / VT` from `Velocity`, floor gravity from `CurrentFloor`'s normal, one model step, `Velocity` rebuilt on the body axes,
  the capsule's yaw = the body yaw (`SetWorldRotation`). Ground following = PhysWalking (existing channels; RJCar is phase 2B).
- **`ARJCarCharacter : ARJCharacter`** (`RJCarCharacter.h/.cpp`): overrides `TestPlaceVehicle` (Drive on the ground under Loc at a
  speed), `SwitchToVehicle` (Drive at the current speed; the 3.6 ground hand-over is phase 4), `TickVehicle` (Drive: In.Boost =
  throttle, In.Brake = brake, In.Move.X = steer, **In.Yaw > 0.5 = handbrake**; `Att` / `Aim` = the body yaw), `TickVehicleLoops`
  (true: never a jet loop), `CanHopFold` (false), `AirFoldEntry` (the clip's `fold_start`), `UnfoldOnGround` (true;
  `StartGroundUnfold` stays the base's false until phase 4), `VehicleLogCols` (char=car + the 4.2 columns), `Tick` (keeps
  `bCarDrive` = Mode Drive; `LeaveDrive` restores step height / walkable angle / mesh offset). `IsVehicleForm()` is the base's
  (Jet || Drive). Drive body: the def's Drive capsule on profile `RJ_RobotPawn`, the leader at `-Capsule.Y`. A config without a
  Run clip (the proxy) starts straight in Drive at BeginPlay. In Drive the camera is the jet rig (CamBlend 1, following Aim);
  the 3.3 car rig is later.
- **Controller (C8)**: `bCar` (Mode Drive) branch: keyboard W / Up throttle, S / Down brake-then-reverse, A D / arrows steer, Space
  handbrake (Yaw), LMB / RMB guns / missile; pad RT throttle, LT brake, left stick X steer, RB handbrake (Yaw), X / B; the look is
  always the flipped one; RT in Drive never arms the jet's fire re-latch. The jet's and on-foot maps are unchanged.
- **CSV**: the 4.2 car columns are filled on a car pawn (`char=car`; gap_* / cam_* are `nan` and wheel_step_deg / wheel_blur /
  susp_* 0 until 2A2 / 2B measure or show them). The game mode appends `ARJCarCharacter::CarLogHeader()` after them on every
  run (jet: zeros): `car_vl, car_vt` (cm/s), `car_yawdeg, car_lock_deg, car_dt, car_n, car_step, car_gl, car_gt, car_slope, car_rev,
  car_shift, car_drift, car_ang_fl/fr/rl/rr` (uncapped spin, deg), `car_wr_cm, car_wf_cm`. golden_diff ignores run-only columns.
- **Bots** (`RJGameModeBotsCar.cpp`, `RunBotCar` after the controls / combat dispatch): `car_launch` (0 -> 97 m/s, coast, brake),
  `car_brake` (placed at 97 / 40 / 28 m/s, full brake), `car_steer_probe` (model-check probe, not in the suite); L_Test y = -2 km
  straight facing +X; any other map: the Street test start. A car scenario on a jet pawn logs `RJTEST unsupported`.
- Tools: `Tools/test/suite_car.txt`, `rules_car.py` (v0: drive / launch / brake / 35a-b / 36 / 37 / 42a; 34, 35c, 42b PENDING),
  `car_model_check.py` (one-step + open-loop replay), `Tools/lambo/render_car.sh` (rendered car runs, frames deleted).
- Content: `/Game/RobotJet/Data/Car/DA_CarProxy` (def), `DA_GameConfig_CarProxy`, `ProxyClips/DA_A_CarPose` (+ the 3 check clips) by
  `RJ_MAKE_CONFIG_CAR=1 Tools/ue/run_py.sh .../make_config_car.py <tag>` (step `proxy`, the default of `RJ_CAR_STEPS`).

### Lambo phase 2A2 (lambo_phase2a2; SPEC_LAMBO 2.7, 3.1, 3.3, 3.5, 3.10, 4.2, 4.5) — wheels, chase camera, HUD; the jet unchanged
- **Wheel pose input** (`RJAnimInstance.h`): `FRJWheelPose` = group `Bone`, `HubBoneCm`, `Axis` (axle), `SteerAxis`, `SteerRad`
  (+ = the wheel's front toward the car's right), `TravelCm` (+ = up along the steer axis), `SpinRad` (SHOWN, strobe-capped,
  wrapped), `UncRad` (UNCAPPED, wrapped; readback only, never shown), `Parts` (`FRJWheelPartPose {Bone, HubCm, Axle}` = the
  `stage_hubs` part bones of the VISIBLE stages). `FRJPoseInput::WheelFrame` echoes the fill frame.
- **Who fills it**: `URJAnimInstance::NativeUpdateAnimation` calls `ARJCarCharacter::FillWheelPose(Pose)` first (a cast: the jet and
  the enemies are no car). The mesh ticks after the movement component, so the posed angles are this frame's model state
  (measured: `car_eval_lag` 0 on every row). Outside Drive `NumWheels` = 0 (the jet path and the proxy early return untouched).
- **Post-pass** (`FRJAnimProxy::WheelPostPass`, last in `EvaluatePose`, only when `NumWheels > 0`): group bone `T1 = Dg * T0`,
  `Dg = (Qsteer(SteerAxis, SteerRad), HubBoneCm - Qsteer HubBoneCm + SteerAxis TravelCm)` in bone space (children follow);
  then each part bone `P1 = (Qspin(Axle, SpinRad), HubCm - Qspin HubCm) * P0` in its own space. Readback `FRJWheelOut[4]`
  (`URJAnimInstance::LastWheelOut`): hub before / after steer + travel, axle, steer axis (component space), the first part's
  posed shown angle and the uncapped copy's angle (twist about its axle from the transforms), the uncapped input, the group
  bone's posed steer (yaw of its axle about component up, + = right), the worst part-hub drift; plus that evaluation's mesh
  transform and fill frame.
- **Spin** (`FillWheelPose`): uncapped = `FRJCarModel::Spin` (the model's, from vL); shown step = the same step capped at
  `0.35 x 360 / k` deg per frame (k = `FRJWheel::KSpokes`, 0 -> 40), 0 on a rear wheel while the model step's handbrake is held;
  `BlurA` = smoothstep of |step| / cap from 0.6 to 1.0 (logged as `wheel_blur`; no blur-rim asset exists yet). `EnterDrive`
  keeps the shown angle and restarts the step from the model's reset spin (no jump at a placement or a fold).
- **Suspension** (3.1): per wheel a ground trace (`RJ_ECC_GROUND`) under the hub (readback hub before travel, this frame's mesh
  transform), target travel = ground + r_eff - hub along the steer axis, clamped +-12 cm, spring 4 Hz / 0.7 with the target's
  rate fed forward (no lag on slopes or on the chassis' own pitch); snapped on the first traces after a placement.
- **Chassis** (`TickChassis`, after the base tick, Drive only): `MeshPivot` relative rotation = (ground-plane pitch + weight
  transfer pitch, 0, ground-plane roll + weight transfer roll); ground plane through the four traced contacts (eased 12 /s, snapped
  at a placement); weight transfer [A8]: pitch +1.6 deg per g of aLong (nose up accelerating, UE sign), roll -2.2 deg per g of
  aLat (body to the outside), clamp 3 deg, 1.6 Hz / 0.6. `Att` = body yaw x that rotation (3.1).
- **Chase camera** (`ARJCarCharacter::TickVehicleCamera`, Drive only; else the robot rig): 3.3 table values (arm 650, pivot +100,
  -8 deg, location lag 10 clamped at 250 cm, follow after 1.0 s without look input at <= 120 deg/s: the velocity heading driving
  forward above 2 m/s, else the body heading; drifting 0.6 body + 0.4 velocity; FOV 70 -> 84 by smoothstep(v / 97 m/s); look back
  C / R3 held = 180 deg in 0.15 s via `FRJInput::bFreeLook` (the pad's R3 is mapped in the controller's car branch); horizon roll 0;
  sphere-swept collision from the true pivot). Base helper `ARJCharacter::SetLookCamAt(CamAt, LagPivot)` keeps the leaf cone and
  the robot rig's lag pivot continuous.
- **Robot-form camera literals** (3.3, phase1b_review minor 2): `URJTuning::CamLenScale` (jet 1.0) multiplies every body-sized literal
  of `RJCharacterCamera.cpp` (CamMin, HideDist, leaf cone, FollowGateLen, the 20 m fall, pivot heights 120 / 150, lag clamps 300 /
  500 / 150, enclosure 150, HideDist + 150 / + 400, hide segment -300 .. +330); the car robot's def sets s (table:
  `docs/status/lambo_tuning_table.md`, re-run at H 4.891).
- **HUD** (C9, `RJHUD.cpp`): on an `ARJCarCharacter` in Drive: big km/h, gear (R in reverse) inside a 270 deg RPM arc (red above
  0.88 of RpmRed), no AGL; a CAR badge on the car pawn only (the jet's HUD unchanged); the car's own control card.
- **CSV**: 4.2 columns filled: `wheel_step_deg` (rear-left shown step, + = rolling forward), `wheel_blur`, `gap_*` (posed tyre bottom
  minus the ground under it, latest readback), `susp_pitch / susp_roll` (weight transfer only), `cam_dist / cam_occl`; pedals and
  stick at 6 decimals. Tail after `car_wf_cm`: `car_pang_*` (posed UNCAPPED part-bone angle, wrapped), `car_vang_*` (posed SHOWN
  angle), `car_pin_rl`, `car_steer_pose`, `car_hubdrift`, `car_eval_lag`, `car_trav_*`, `car_gpitch / car_groll`, `car_kspk`,
  `car_vstep_fl / car_vstep_rr`, `car_tstep_rl`.
- **Bots**: `car_corner_20/40/80`, `car_slalom`, `car_drift_L/_R`, `car_reverse`, `car_slope` [W], `car_steer_sweep` (all in
  `suite_car.txt`); `rules_car.py` v1 (34, 35p, 35c, 36s, 38, 39, corner, slalom, slope, reverse; 38b / 42b PENDING).

### Lambo 2A fix (lambo_phase2a_fix; check_2a.json; SPEC_LAMBO 3.1, 3.3, 3.5, 4.3-4.5, D50) — the proxy car only; the jet unchanged
- **Model** (`FRJCarModel` + `Tools/test/car_model.py`, together): `FRJCarParams::HbSlipTargetDeg` (32) and `AlignK` (2.5 /s). Under
  the handbrake the yaw target (steer + handbrake yaw) is scaled by `max(0, 1 - |slip| / HbSlipTargetDeg)` when it grows the slip;
  after the release (`bDrift`, no handbrake) `WTarget += FSign x AlignK x slip` (slip before this step's yaw). The grip step's cap
  is `max(AGrip x GripF - ADrive x sin(slip), 0) x Dt` (the forward drive's lateral share comes out of the same budget, rule 37).
  Auto hold `SlopeDeg <= HoldSlopeDeg + 0.01`.
- **Chase camera** (`TickVehicleCamera`): pivot = actor + `CarCamPivotZ()` (c_car - capsule half: the car pose clip's centroid
  height above the root) + 100 cm; arm 700 cm at -8 deg + `CarCamSlope` (the ground plane's slope along the camera heading, eased
  3 /s); the camera component 6 deg below the arm (`Cam` relative pitch; the robot rig resets it each tick); the lag offset's
  component toward the car is removed (the camera never closes in). Logged: `CarCamAt`, `CarCamRot` (the camera's own rotation).
- **Floor checks in Drive**: `URJMovement::bUseFlatBaseForFloorChecks` false in `EnterDrive` (round base: the sphere-capsule sits
  right on slopes), true again in `LeaveDrive`.
- **Shown rim**: cap `0.35 x 360 / k / CapDiv`, `CapDiv` = round(-rjshotevery / frame dt) while `-rjshots` is on, else 1;
  per-wheel `BlurW[i]` (0 on a handbrake-locked rear). Spin-blur rims: `SetupBlurRims()` (BeginPlay, wheels ok) attaches one
  engine cylinder per wheel (radius 1.01 r, length 1.2 r along the first `stage_hubs` part's axle, at its hub, on that part bone of
  `GetMesh()`), no collision / shadow, `M_WheelBlur` (/Game/RobotJet/Car/Proxy/Materials, `Blur` = opacity) as a dynamic instance;
  `TickBlurRims()` sets `Blur` = 0.95 x `BlurW[i]` and hides a rim at 0.
- **HUD** (car branch only): bold Roboto (`FSlateFontInfo(GetMediumFont(), size, "Bold")`) sized by screen height: km/h cap 7 %,
  gear 4 % (centred in the arc), km/h label 2.2 %, CAR badge 3 %; the arc radius 7.5 %, 1.2 % thick.
- **CSV tail** after `car_tstep_rl`: `car_cam_x/y/z` (world cm), `car_cam_pitch/yaw` (the camera's own), `car_cam_fov`, `car_root_z`
  (actor z - Drive capsule half), `car_steer_pose_fr/rl/rr` (posed group-bone steer), `car_hub_rl_x/y/z` (posed rear-left hub,
  world), `car_cap_div`. The jet writes the neutral row (nan / 0).
- **Bots**: `car_drift_kb_L/_R` (open-loop keyboard drifts at 35 and 20 m/s), `car_slope_ramp` (spawned 10 + 20 deg and 35 deg
  ramps on L_Test), `car_wheel_speeds` (5 / 20 / 60 / 97 m/s, the camera turned to the left side by look input; not in the suite:
  rendered every frame for the 4.4 wheel crop). `rules_car.py` v2 (docstring).

### Lambo 2B1 (lambo_phase2b1; SPEC_LAMBO 3.2, 3.9, 4.3, 4.5, 6.4 B3) — the RJCar channel, kerbs, props, water, ramps; proxy car only, the jet unchanged
- **Collision config** (`Config/DefaultEngine.ini`): object channel `RJCar` = `ECC_GameTraceChannel6` (`RJ_ECC_CAR`, DefaultResponse
  Ignore). `RJ_CarPawn` (object RJCar; RJ_RobotPawn's responses), `RJ_PropSolid` (= RJ_Prop + Block RJCar), `RJ_PropBigSolid` (=
  RJ_PropBig + Block RJCar). RJCar responses: RJ_World / RJ_Trunk / RJ_RobotPawn Block; RJ_Prop / RJ_PropBig / RJ_Water /
  RJ_WadeVolume Overlap; RJ_Parapet / RJ_Hitbox Ignore; RJ_JetPawn untouched (Ignore by default). `TryResize(..., "RJ_CarPawn")`
  tests on RJ_ECC_CAR. `EnterDrive` sets RJ_CarPawn; `LeaveDrive` puts RJ_RobotPawn back if the capsule still has RJ_CarPawn.
- **Content**: `Tools/ue/content/assign_prop_solid.py` sets RJ_PropSolid on the car_bus / sedan / suv / taxi / van HISMs of L_World
  (streetlight, trafficlight and the sign tiles stay RJ_Prop: their only collision is one bounds-sized box, see its docstring).
- **Model** (`FRJCarModel::Step(..., Water, Scrape)` + `car_model.py`): `WaterDragA` 2 m/s^2, `WaterDragK` 0.02 /m (Water >= 1),
  `WaterPushA` 40 m/s^2 while VL > 0 (Water 2), `ScrapeLoss` 0.05 /s x v (Scrape); all in the resistance `Dec` toward 0.
- **URJMovement (bCarDrive)**: `PhysWalkingCar` (Super walk, then the box probe `CarProbeMove` over the move: a level box =
  `CarBoxHalf` (body half length / width, from MaxStepHeight - 0.5 cm to 6 cm under the roof), swept on RJ_ECC_CAR; walkable faces
  and faces the move runs along are skipped; the capsule goes back to the box's first touch), then one contact through
  `CarWallResponse` (3.9: slide vn < 3 m/s or a trunk, deflect e 0.15 with the tangential loss 0.3 (1 + e) vn and a yaw kick
  (r x J n)_z / k^2 capped by the grip yaw cap, r = the body box's corners nearest the surface, crash row (vn >= 25, alpha >= 25)
  = the deflect's numbers + `car_crash_req` until 2B2); `HandleImpact` records the capsule's own wall hits; `PhysFalling` car
  branch (gravity only, the probe in the air); `OnMovementModeChanged` walking -> falling puts V on the last floor's plane;
  `StepUp` / `AdjustFloorHeight` hand their dz to `ARJCarCharacter::AbsorbStep`. Logged state the step started from:
  `CarVL0 / CarVT0 / CarYR0`.
- **ARJCarCharacter**: `TickContacts` (kerb kick, take-off token, contact FX / cues / jolt / shake, RJ_Prop / RJ_PropBig box
  overlap = scrape (sparks, skid_scrape, next step's Scrape), water depth (RJJet over RJGround traces) -> splash, wake, Water 1/2,
  `car_water_deep` + push-back (phase 4: auto-unfold), the RJ_PropSolid checks); `Landed` (3.2 table, A13 speed loss, the heave's
  compression, cues via PendingCueNames); `TickChassis` (fresh tyre contacts with `TyreProfile` - 9 samples + bisected step edges
  - the plane eased 12 /s, heave = base (eased to the contacts) + dyn (2 Hz / 0.7, bump stop 10 cm), bump-stop push, air pitch
  toward the path with a 0.4 s lag, 30 /s after a landing); wheels follow the ground on it (travel = want), droop on the spring in
  the air; shown rims keep rolling in the air. Camera: `CamSolidArm` (sphere sweep against RJ_PropSolid / RJ_PropBigSolid
  components), a deterministic shake.
- **CSV tail** after `car_cap_div`: `car_vl0, car_vt0, car_yr0, car_water, car_scrape, car_wdepth, car_air, car_heave, car_stepdz,
  car_hit_kind, car_hit_vn, car_hit_alpha, car_hit_loss, car_yawkick, car_land_kind, car_land_vz, car_land_keep, car_solid_pen,
  car_cam_solid, car_box_pitch, car_bump`; `car_n` / `car_dt` are 0 on a frame with no model step (the air). The jet writes the
  neutral row.
- **Bots**: `car_steps` [T], `car_kerbs` [W], `car_props` [W], `car_water` [W], `car_ramp_jump` [T] (spots for [W]:
  `Tools/lambo/pick_2b1_spots.py`). `rules_car.py` v3, `car_model_check.py` (start state, Water / Scrape, yaw kick, resyncs).

### Lambo 2B2 (lambo_phase2b2; SPEC_LAMBO 3.2, 3.9, 4.3 rule 40, 4.5; A4, A7, A17) — walls, the crash launch, rams; proxy car only, the jet unchanged
- **FRJCarDef** (RJTransformerDef.h, appended): `CarCrashLaunchK` 0.15 (A17), `CarFatalLandVz` 2500 cm/s (A7), `bCarRam`,
  `RamMinSpeed` 800, `RamLossLo` 0.25, `RamLossHi` 0.60, `RamLossHiSpeed` 4000, `RamWallSpeed` 2500 (A4), `CrashLieTime` 0.5 s,
  `CrashRecoverTime` 1.0 s, `CrashSettleHz` 1.0 (the proxy tumble).
- **URJMovement** (car only; every new branch behind `bCarDrive`): `bCarCrash` / `bCarCrashNew` / `FCarCrashIn CarCrashIn`;
  `CarCrashLaunch(N, Point, VelIn, bDrop)` = the jet's P47 impact law (bounce CrashBounceA |v_n|^CrashBounceP, Coulomb
  dv_t = min(|v_t|, CrashFrictionMu (1 + e) |v_n|)) + A17 vz' = min(max(v'_z, k |v_n|), CrashBounceUpMax); `CarWallResponse`: in a
  crash every contact = that law again (kind 3, no launch, no yaw kick); a character hit at >= RamMinSpeed = the ram (kind 4: loss
  `RamLossAt(v)` on the speed, direction kept; above RamWallSpeed also the table on the capsule normal, the larger loss on the
  deflected direction; the enemy ignored by the car's moves for 1 s), the crash row (kind 2) = `CarCrashLaunch` + Falling;
  `PhysFalling` in a crash: the jet's crash air drag (k = g / CrashDragTerminal^2) before the engine's fall step; `CalcVelocityCarCrash`
  on the ground (CrashSlideMu g + CrashSlideDragK v^2, no model step); A7: `bCarDropPending` (the pawn's Landed sets it; the next
  walking step restores `CarCrashIn.VelOut` and falls); `OnMovementModeChanged` keeps a crash launch's vz; `CarProbe` ignores the
  rammed actor while `CarRamIgnoreUntil`.
- **ARJCarCharacter**: `BeginCarCrash` (THE HOOK: `RobotCrashReady()` = the def has UnfoldFall / CrashFallBack / LandBack /
  GetupBack and a Run clip -> the robot's quick-unfold crash, phase 4 / 6, NOT built: logs `car_crash_robot_todo`; the proxy:
  `car_crash_path:proxy`, the tumble w0 = vn h / (k^2 + r^2) about Up x (toward the wall / along the drop's travel), FX, cue
  `crash_impact` (fallback wall_hit)); `TickCarCrash` (1 flight: constant w; 2 ground: critically damped settle onto the flat rest
  nearest angle + w / wn (multiples of 180 deg), sparks + skid_scrape while sliding; 3 lie; 4 recover: the last half turn about the
  same axis (heading kept); the pose on MeshPivot about the body centre, lifted so the rotated box's lowest corner stays on the
  ground; the rotated box (inset 5 cm) overlap -> `CrashPenLog` / `SolidPen`); `CarCrashTouchdown` (from Landed in a crash:
  dust, sparks, `crash_land` once); `EndCarCrash` (model state VL / VT / yaw rate 0, chassis re-init, `car_crash_end`); `TickRam`
  (the enemy's `BeginKnockdown`, `car_ram:v:loss:kind:wallloss:kd`); the chase camera in a crash holds its yaw, follows at <= 45
  deg/s for 6 s after it, trails the pivot height (1.5 /s) and tilts up to keep the body framed; `CrashPhaseNow()` (bots).
- **CSV tail** after `car_bump`: `car_crash, car_cr_t, car_cr_ang, car_cr_w, car_cr_lift, car_cr_low, car_cr_pen, car_body_upz,
  car_body_cz` (the jet writes the neutral row). Events: `car_crash:vn:alpha:vz0:vh_out:w0:drop`, `car_crash_v:` (v_in, v' cm/s),
  `car_crash_n:`, `car_crash_e:e:dvt:vzjet`, `car_crash_at:x:y:z`, `car_crash_td:vz:vh:ang:rest:x:y:t`, `car_crash_rest:`,
  `car_crash_recover`, `car_crash_end:t`, `car_hit:3|4:...`, `car_ram:...`; `car_crash_req` is gone (the crash happens).
- **Bots** (L_Test x +2 km): `car_wall_graze`, `car_wall_30`, `car_crash_30` / `_60` / `_97`, `car_crash_angle_60`, `car_crash_drop`,
  `car_ram_15` / `_40` / `_60` (a dummy ARJEnemy); car_props waits for its 40 m/s crash; its end-step bug fixed. Rules:
  `Tools/test/rules_car_crash.py` (40a-k, 40r PENDING, wall, ram; 40e across the three head-on crashes) in `rules_car.py` v4.

### Lambo 2B repair (lambo_phase2b_repair; check_2b, critic_2b_drive, critic_2b_world) — proxy car only, the jet unchanged
- `FRJCarParams`: `DriftLatK` (1.4: the slide's lateral budget x aGrip turns the velocity at constant speed), `DriftCost` (0.08 /s: the
  slide's speed cost, never a gain), `WaterStopM` (0.3 m: the deep push-back also stops the car); `FRJCarModel::bDriftNow` (the step used
  the slide law). Mirror: `Tools/test/car_model.py` (same statements).
- `FRJCarDef::ChassisClearCm` (10.8: the chassis floor after a landing).
- `URJMovement::FCarContact`: `Rest` (the share of the frame's move the box probe took back; the wall response spends it along the
  surface in the same frame), `N3` (the probe's 3D normal: a non-walkable slope is classified by the true vn); `CarRestMoved`,
  `CarRestWant`, `CarIntoDeg` (logged). The deflect's yaw kick = the corner impulse (uncapped); a body nosed into the surface is turned
  1.5 deg past its tangent (<= 120 deg/s).
- `ARJCarCharacter`: the chase camera (`CarCamDodge`, `CarCamAccX/V`, `JumpCamZ`, `CrashArmB`, `CarCamLookUp`, `bCamHoldAfterCrash`),
  the shown front steer `SteerVis`, the air-pitch nose clamp (`bNoseClamp`), the crash as a rigid box (`CrashRoll`, `CrashMode`,
  `CrashGroundStep`, `CrashGravAlpha`, `CrashCorners`, `CrashFaceNow`), `SpawnCarPoles` (post-sized RJ_PropSolid boxes for the
  streetlight / trafficlight instances in a car run, tag `RJCarPole`).
- CSV columns appended (car runs): `car_driftnow, car_hit_rest, car_hit_restw, car_hit_into, car_arm, car_dodge, car_arm_acc,
  car_steer_vis, car_cam_lookup, car_body_low, car_nose_clamp, car_chassis_push`; events `car_crash_corner`, `car_crash_face`,
  `car_crash_restface`, `car_crash_push`, `car_crash_heading`, `car_droproof`. Bots: `car_drift_turn`, `car_drop_roof`.

## Lambo finish (world role, Mon Nov 30 2026; SPEC_LAMBO 0.3 A4 / A5 / A7 / A9 / A15 / A17 / A19, 3.3, 3.8, 3.9, 4.5) — both transformers in one session, the car in the fights; the jet's paths unchanged (rule J)
- **`URJTransformerDef`** (the car def's values rule the switch; C++ defaults = the spec defaults, PLAN contract 5): `bCharSwitch` (true),
  `bRememberCharacter` (true), `SwitchCooldown` (1.0 s), `SwitchDipTime` (0.2 s), `SwitchCamBlend` (0.4 s), `bFirstLaunchCar` (true),
  `StreetStart` ((780, -91300, 0) cm, feet) / `StreetStartYaw` (90; test_starts.json "Street"), `HintSeconds` (5), `bAutoCarCard` (true),
  `CarCardSeconds` (5), `bCarWeapons` (true), `HitJoltDeg` (1.5) / `HitJoltTime` (0.15 s), `UnfoldMinDriveTime` (0.25 s), `bTriggerRelatch`
  (true), `bMeleeHeightMatch` (true).
- **`URJUserSettings::Character`** (Config, "jet" / "car"; empty = never switched): written on a switch (normal play only; a bot run
  never; the test hook writes its scratch file).
- **Startup** (`ARJGameMode::SpawnDefaultPawnAtTransform` -> `DecideStartCharacter`, RJGameModeSwitch.cpp): `-rjchar` > the saved choice >
  the first launch with the car content (DA_Car loads) = the car robot at `StreetStart` > the jet. A `-rjbot` run without `-rjchar` and
  without `-rjfirstlaunch` is the jet at once (nothing read or loaded). Test hook: `-rjfirstlaunch -rjsettings=<file>` (the scratch file
  is the only settings source / sink; without `-rjsettings` an error and the jet).
- **The second pawn** (normal play, the first-launch hook, `car_switch*` bots only; never in a jet bot run): spawned deferred at the first
  game-mode tick at the player's transform with collision off, `ARJCharacter::SetWarmup()` (every stage visible, no tick: shaders and
  textures warm behind the spawn fade, which holds while it warms), then `SetParked(true)` once `IsLookReady()` (>= 3 frames).
- **`ARJCharacter`** (RJCharacterSwitch.cpp): `SetParked(bool)` (hidden, no collision, MOVE_None, actor + component ticks off and restored,
  `URJAudioComponent::ParkAudio` (loops stopped, scheduled layers dropped), `URJCombatComponent::OnParked`, look lights off; the first park
  runs the exposure pass once so the grade / lights exist), `IsParked()`, `SetWarmup()`, `PlaceForSwitch(Loc, Yaw, VelH, CamRot)` (Robot mode
  on the ground, the locomotion snapped to the speed, the camera rotation inherited, `teleport` logged), `CanSwitchNow(Why)` (Robot or
  Land in locomotion on the ground; else `parked / dead / downed / vehicle / transform / air / landing / mode`), `LastTransformT` (written
  by `SetMode` on any change into or out of Dash / Fold / Jet / JetBrake / Unfold / Drive; a write only on the jet's path), `TickCount`,
  `OnHitTaken(FromDir)` (virtual, no-op; the car's jolt), `PendingInput()`, `IsBotDriven()`, `GetCamRot()`, `FirstFoldT`,
  `NoteNextRow(Tok)`, `InheritFrameClock(From)`. `BeginCrash(N, P, VelIn, const FVector* LaunchOverride = nullptr)` (the car's launch;
  null on every jet call).
- **The switch** (`ARJGameMode::TickCharSwitch`): the possessed pawn's `In.bSwitchCharEdge` (the controller: Tab / pad D-pad Up; bots set
  it) -> allowed? (`CanSwitchNow`, `SwitchCooldown` since the last switch AND since the pawn's `LastTransformT`, the other capsule fits
  bottom-to-bottom: `OverlapBlockingTestByProfile` RJ_RobotPawn) else `char_switch_deny:<why>`; the dip (`SwitchDipAlpha()`: 0 -> 1 over
  40 %, black 20 %, 1 -> 0 over 40 % of `SwitchDipTime`; the HUD draws it over everything) and the swap on its first black frame
  (`DoSwap`: the old pawn parked, `Possess` with `bAutoManageActiveCameraTarget` off, then `PlaceForSwitch` (APawn::Restart's stop comes
  first), HP share copied, the bot's pending input handed over; the camera: an `ACameraActor` (`SwitchCamActor`, reused) holds the view
  the player saw (the camera manager's cached POV + the old pawn's post-process), `SetViewTarget(it)` then
  `SetViewTargetWithBlend(new, SwitchCamBlend, VTBlend_Cubic)`: the manager blends from that view onto the new pawn's arm (a hidden
  parked pawn as the blend's source falls back to its eyes: a view from inside the new robot, lw_cam1), the choice saved, the hint
  restarted; a press the state no longer allows on the black frame = `char_switch_abort:<why>`. Cues: `char_switch` (the press) and
  `deny` play at volume 1.0 from the car def's config's cue asset in both directions (`ARJGameMode::SwitchCues()`,
  `URJAudioComponent::PlayCueFrom(URJAudioCues*, Key, Vol)` on the outgoing pawn: its attenuation, its cue-log owner; `HasKey(asset,
  key)`); an asset without the key: the pawn's own `ack_unfold` (0.8) / `ack_fold` (0.5). The parked pawn plays nothing. HUD: the hint line, JET / CAR badge, the car robot's on-foot card, the car card for
  `CarCardSeconds` after the first fold of a session (`FirstFoldT`, set in `ARJCarCharacter::SwitchToVehicle`).
- **Controller** (A15, car robot only): `bCarRTLatched` / `bCarLTLatched` (an RT that fired / an LT that aimed within FireRelatchTime
  before entering Drive is not throttle / brake until released), `bFootRTLatched` / `bFootLTLatched` (RT / LT held out of Drive neither
  fire nor aim until released).
- **Car guns** (A9, `URJCombatComponent::InCarGuns()`: Drive, the def's `bCarWeapons`, no car crash): `TickJetGuns` fires from
  `CarGun_L` / `_R` along `MeshPivot` (yaw + chassis pitch / roll) with the jet's numbers, cues and FX (`car_gun:<socket>:x:y:z` tokens on
  the first rounds); `TickMissiles` launches off the intakes (needs `URJTuning::bMissiles`, false for the jet too); the car's hitbox =
  `Def->Car.BodyHalfCm` on the car stage, centred BodyHalf.Z over the root; `ARJCarCharacter::OnHitTaken` = a half-sine MeshPivot jolt
  of `HitJoltDeg` over `HitJoltTime` (pitch from a hit ahead / behind, roll from the side; `car_jolt:p:r`), never the TORSO kick.
- **Enemies vs the car** (B7): `ARJEnemyController` never punches a Drive target (it shoots, also within 25 m); a Drive target is aimed
  at its hitbox centre led by one frame of its velocity (`CarAimPoint`; the robot / jet aim points unchanged); `lead_miss:<cm>:<v>:<d>`
  on the player's row for every 4th AI round at it. Melee between robots of different heights (3.9 playfeel-13, `bMeleeHeightMatch`):
  the fallback sphere on the target's chest (its capsule bottom + its MeleeFallback.Z); a rate-limited FORWARD torso lean into the
  punch (`MeleePitchNow` on TorsoKick.X, + = forward / down): a bigger robot down onto the smaller chest (atan(|gap| / 0.6 reach),
  <= 40 deg), a smaller one into the bigger one's hips (atan(gap / reach), <= 30 deg; an 8 m chest is above a 5 m robot's reach); the
  melee arrival distance x r = min/max of the two capsule halves for the smaller attacker, x r^2 for the bigger one (its fallback
  sphere comes in with it: ahead x r^2, radius x r, so a punch that ends metres from a smaller robot that walked away does not score);
  `ARJEnemyController` walks in to its capsule radius + arrival x r + 60 cm (never under both capsules + 40 cm) and does not start a
  combo on a downed robot of another height. `melee_fist:<fist to the nearest bone segment>:<gap>:<ratio>:<nearest joint>:<capsules
  dh>:<fist ahead>:<fist above the target's feet>:<side>` (cm; a bone = joint -> child joint: pelvis-torso, torso-head, upper arms,
  thighs; logged only between robots of different heights) / `melee_fist_in:` (an enemy's hit on the player). Equal heights (jet vs jet) = the old path, nothing added (jetdef melee_combo /
  knockdown / melee_running for reference: 328-561 cm fist to the nearest joint, the jet's punches score through the fallback sphere).
  The melee bots `melee_combo` / `melee_running` scale their punch distances by the pawn's `MeleeMagnetRange` / the CDO's (the car's
  magnet range is x s by the tuning table; the jet: x 1.0).
- **The car crash on real art** (A7 / A17): `ARJCarCharacter::BeginCarRobotCrash` when `RobotCrashReady()`: the movement's launch (the jet
  law + A17) into `BeginCrash(..., &VelOut)` after the robot capsule / `LeaveDrive`, the visible centroid re-anchored (`AbsorbJump`);
  `car_crash_path:robot` + the proxy's crash tokens + `car_crash_k:` (`CrashLawToken`: A, P, mu, upmax m/s, drag m/s, slide mu, slide k,
  A17 k, s; also on every `TestPlaceVehicle`). The crash starts from the body's attitude as shown (`Att` = actor x the chassis
  GPitch + SuspP + JoltP / GRoll + SuspR + JoltR of the last frame; this frame's MeshPivot set to it, a plain set: the P47 air step owns it after). `URJMovement::CarCrashLaunch`
  (A17, 3.9): vz' = max(min(the jet law's vz, the pawn's CrashBounceUpMax), min(CarCrashLaunchK |v_n|, the JET's CrashBounceUpMax)); with
  equal caps (the proxy) = the old min(max(..), cap) exactly. The crash's contact token (`car_hit:2:...`) is logged on the robot path too (the proxy's
  `TickContacts` no longer runs once the robot owns the body), and a drop crash that went to the robot (`TickDropContact` ->
  `BeginCarCrash`) skips the frame's ram / contact / chassis steps. The proxy keeps its tumble.
- **CSV** (after the car model's columns, every pawn): `hint_on, dip, switch_n, other, other_vis, other_ticks, other_parked, car_card,
  jolt_hit_p, jolt_hit_r, warm, pov_x, pov_y, pov_z, cam_x, cam_y, cam_z` (pov = the camera manager's cached view, i.e. the previous
  frame's final camera; cam = the pawn's own camera component). Events: `hint_start`, `char_switch_req`, `char_switch_deny:<why>`, `char_switch_abort:<why>`,
  `char_swap:<from>:<to>:<from name>:<to name>`, `char_in:<to>:<name>:<v>:<hp%>:<v before>`, `car_first_fold`, `car_unfold_early`.
- **Bots**: `car_switch` (RJGameModeSwitch.cpp: 10 swaps + the held-input probe, `sw_case:<name>:<expect>`; the air case walks off a
  3 m ledge, the room case stands the car robot under a slab 7 m up), `car_first_launch` (`fl_*` tokens), `car_guns`, `car_enemies`
  (RJGameModeBotsCar.cpp `RunBotCarFight`: ~12 s of the car robot's combos on a standing 8 m dummy (each once the dummy is >= 2 s on its
  feet, past its get-up invulnerability), then the dummy leaves and a fighting 8 m enemy comes from ahead: 7 s of its combos on the
  standing car robot, 5 s of the car robot's blaster, a walking turn, a 2.5 s run, the fold, 9 s driving at the nearest robot with the
  guns, 16 s at up to ~85 m/s while two enemy jets shoot it); the crash scenarios wait for the robot's crash (mode 8).
- **Tests** (Tools/test): `rules_car_world.py` (41, 19f, a9, b7, 40r + growth) called by `rules_car.py` (which now reads each run's four
  wheel radii from its log, skips non-Drive rows in the drive rules and takes the run's crash law from `car_crash_k`); `check_rules_car.py`
  + `rules_p47_crash_car.py` (the jet's rules 1-27 with rule 27's car constants / A17 law; on char=car rows rule 23's
  locomotion-weight step limit 0.101 / f; PENDING, never pass: rule 6 on the stand-in crash unfold A_UnfoldRun_*, rule 22 on a car fall
  with no A_Fall* clip, rule 27 (g) / (h) on a crash still on A_LandRoll; the jet's files unchanged);
  `switch_dip_check.py` (the swap frame >= 95 % dark, dip strips); `render_world.sh`; `run_scenarios.sh`: `RJ_BASE_RULES`, a 4th item
  field (`car` / `carproxy` / `jet` / `firstlaunch`, own tag suffix). `suite_car.txt`: the proxy items + the real-car items.

## Lambo finish (transforms role, Mon Nov 30 2026; SPEC_LAMBO 2.11, 3.3, 3.4 A2 / A16, 3.6-3.8, 4.3 rules 28-33 / 39 / 41-44, 5.1, D53-D57) — the car's transformations finished, the V12 in Drive; the jet's paths unchanged (rule J)
- **New `URJTransformerDef` switches** (C++ defaults = the spec's, PLAN contract 5): `bFoldLandKeepsSpeed` (A14, true), `bCruiseAfterFold`
  (A2, true) / `CruiseHoldTime` (3 s), `bRunHoldAfterUnfold` (A16, true) / `RunHoldTime` (2 s), `FoldMaxSlopeDeg` (30), `UnfoldRollFactor`
  (1.1: an unfold faster than this x the run speed hands its first foot strike to the roll chain), `CrashUnfoldSoloTime` (0.25, reserved).
- **Base seams** (`ARJCharacter`; the jet answers with today's behaviour): `FoldDeniedHere(Why)` (RequestFold, before the ack: the car = a
  face steeper than FoldMaxSlopeDeg under the capsule or a wall within 3 m of a slow press), `OnFoldDenied(Why)` (TickDash's
  CanHopFold-false exit and the refused press: the car plays `deny`, fallback `ack_fold`, token `fold_deny:<why>`), `FallTimeScale()`
  (sqrt(AirZ / 400): TickFall's hold and loop threshold x f; the reach's 0.4 s unscaled; a smaller robot also counts the rise in the
  time to touchdown), `LandRollBlendFrom(PrevC)` (the jet's 0.10 s from A_UnfoldFall; the car 0.06 s from its A_UnfoldRun),
  `CrashLimbEaseTime()` / `CrashLimbStartTrailing()` (the crash's limb dynamics: the jet 0.25 s from the posed limbs; the car 0.15 s on
  each limb's trailing direction, eased in from the clip's pose: r9D's A_UnfoldFall ends on the air unfold's reach pose). TickLoops:
  `air_rush` is left to a vehicle form with its own loops, no robot hum in Drive. **The jump (shared path)**: `SetMovementMode(Falling)`
  already runs OnMovementModeChanged's ledge branch (sweep, EnterFall, AbsorbJump); the second sweep + EnterFall that followed are gone
  (a one-frame limb pop: the car robot's foot 2.3 m, the jet's 4.4 m in car_switch; no jet suite scenario jumps).
- **More base seams (lead 14:25 / 14:32; the jet answers with today's behaviour, rule J)**: `LeanPitchAboutCentroid()` (the
  acceleration lean's pitch turns the body about the posed centroid instead of the root: PosedCentroidLocal computes `LeanPivotOff` =
  `LeanPivotOffAt(Pc)` = Qk (Pc - Qa Pc) from the centroid it returns (consistent within a frame across a clip change, e.g. the fold's
  switch), TickPose adds the same offset to the pose input's BodyOffset; kicks and the turn roll stay about the root; the car: true: its
  255 cm centroid no longer surges 4-5 cm at a walk start, rule 8 car_switch +3.36 -> +1.76 cm, melee_combo +2.67 -> +0.78),
  `FootLockAheadFrames()` (TickFootLock engages a walk / run foot's lock this many frames before the clip's foot-flat: the jet 1, the
  car 3: its flatter heel approach hovered 2-7 cm over the floor for 4 frames while a standstill dash ran on: rule 24 28 -> 14 cm),
  `CrashHeadTurnMaxDeg()` / `CrashHeadAboutBack()` (CrashP47Air's head: the jet 200 deg/s on the shortest arc; the car, on a WALL hit,
  720 deg/s about the back axis, so a head target on the far side of the back is reached through the side: TurnToward's fallback axis
  lay in the plane of head, target and back and the car's 30 m/s hop landed head-down), `CrashBallisticAlign()` (a wall hit of the car:
  the back's align window counts down the touchdown time with gravity, also while rising; the jet: height / sink speed when sinking
  > 1 m/s). The car's crash-limb seams (item 11) also act on wall hits only (a ground / terrain crash keeps the jet's: car_crash_drop
  back-first 28/33). **URJMovement::CarProbeMove** (car only): a character the car's body box STARTS inside (the car appeared over an
  enemy at a fold's switch) is no wall to climb out of: moving away from it no contact, moving into it a ram without the push-out (the
  box pushed the car 44 cm in one frame: car_enemies rule 8).
- **The pad (A15)**: ARJPlayerController sets the car-entry / foot-entry trigger latches BEFORE its maps read RT / LT (set after them,
  the first Drive frame took the held RT as throttle and ended the fold's cruise-hold); the car map's RT / LT are clamped to 0..1.
- **`URJAudioComponent::PlayLayerIn(Layer, Seconds, Vol)`**: one cue layer on world time (the car's clip-end events).
- **The V12** (`ARJCarCharacter::TickVehicleLoops`, RJCarCharacterTf.cpp; lambo_sound "The engine model", engine_bands.json as C++
  constants): 12 bands at their recorded rpm (equal-power cross-fade inside the 0.85-1.18 pitch window), `car_limiter` replacing car_high
  at the red line with the pedal >= 0.9, `car_offload` (window 2200-2975-4130-5500 rpm) + each band's low-pass 1800 Hz .. 20 kHz on
  the load^2; rpm smoothing 0.05 s up / 0.11 s down from the model's Rpm with the launch floor 1000 + 2800 x pedal (gear 1 / reverse),
  load 0.05 s (0 in the 0.06 s shift cut), gain -3 dB idle -> 0 dB red, off-load -9 dB; master fade in 0.3 s / out 0.4 s on the
  world clock; `tyre_roll`, `tyre_squeal` (slip > 8 deg or the launch wheelspin, one-pole 0.08 s, 0 airborne), the wind (`air_rush`);
  `gear_shift` once per gear change (>= 0.35 s apart; `car_gear:<from>:<to>:<cue>`); the loops stopped when the fade reaches 0. Cue
  keys: `car_land_light` / `car_land` / `car_land_heavy` (Drive landings), `car_fold_land` (the fold's touchdown), `car_wall_hit`; each
  falls back to the robot's key when the cue asset lacks it.
- **Clip events at a clip's end** (`FlushClipEnd`): at the fold's switch_t the base's event pass runs on the fold clip before the car
  pose replaces it (r9D's `lock` sits on the last key), the layers after the clip's end go on world time (`clip_end:<clip>:<t>:<n>`);
  the ground unfold plays `unfold_lock` when its robot stage is fully in (the end of its last swap) unless the clip has a `reach`.
- **Stage meshes' MIDs** (`SetupStageMids`, `TickStageLook`): one MID per material slot carrying the car master's `StageFade` (none
  on a jet material); the hand-over ramps of a clip from its stage intervals by car_master.py's fade_weights rule (= the sidecar's
  stage_fade; logged `car stage_fade <clip>`); the frame that crosses a solid key, and the last frame that still shows both stages,
  show both fully opaque (rule 31 at any clip rate); `LampOn` 0 when Dead.
- **The fold** (`SwitchToVehicle`): the visible centroid kept (sweep + AbsorbJump); `bFoldLandPending`: the first Drive touchdown
  <= 2.5 s after the switch keeps the speed (A14), plays `car_fold_land` at 1, throws scrape sparks at the front axle / middle / rear
  axle back along the travel (rate from the vz), keeps the hard-landing shake (`car_fold_land:<entry>:<after>:<vz>`); the chase rig's
  first ground slope after it eases (no 2 deg arm snap). **Cruise-hold** (A2): on the pad after a fold the throttle that cancels drag,
  rolling resistance and the engine brake (+ 0.5 x the speed error) until a trigger press (a latched trigger reads 0) or 3 s
  (`car_cruise_end:<why>:<t>`).
- **The ground unfold** (StartGroundUnfold / TickUnfold): the press speed is held (J2 / J3) to the first foot strike, the clip at
  clamp(v / carrier, 0.6, 1.6); above 1.1 x the run speed the foot strike enters the jet's friction roll chain (BeginLanding, 0.06 s
  blend); else the run at run_ok with the locomotion snapped to the speed's walk / run mix; the press attitude (suspension) eases out at
  2.4 deg/s; one press during it queues the in-stride fold at run_ok. **Run-hold** (A16, `TickRunHold`): from the robot's first run
  frame (after the unfold, the roll or the air unfold's landing) the robot keeps min(entry, run speed) along the car's heading until
  the raw stick has been centred once and pushed, or 2 s (`car_runhold_end:<stick|time|mode>`); a switch's hand-over clears it.
- **The air unfold** (`StartAirUnfold`, contract 3): F / Y in Drive airborne (not in a crash): A_UnfoldFall from the car pose with the
  robot capsule centred on the car's visible centroid, gravity on (no jet hop), the press attitude: roll out at 120 deg/s, a nose-up
  pitch down at 60 deg/s, a nose-down pitch held to the reach; then EnterFall(true) (the A_FallPose 5 cm root offset absorbed by
  PlayClip), the robot's fall and landing (rolls, jet rule 20); a press during it queues the air fold.
- **The transform camera** (`StartTfCam`, `TickTfCam`, after the base camera): the robot rig blends with the chase rig in REAL time
  (smoothstep), pivot on the clip's visible centroid: the fold from its first frame to the switch (the chase rig's rest pose: 100 cm
  over the centroid, 720-900 cm at -8 deg, the camera 6 deg under its arm), the unfolds from the chase rig's last pose (relative to the
  centroid) back to the robot rig over the press -> the first foot strike (ground) / the clip (air); arm and camera rotations blended
  apart (the boom continuous at the hand-over); the base camera stays on the robot rig meanwhile. `-rjdbgcam` works in Drive too.
- **CSV** (after `car_ram_gap`): `car_eng_rpm, car_eng_load, car_eng_db, car_eng_band, car_eng_lim, car_eng_fade, car_eng_lpf,
  car_roll_vol, car_squeal_vol, car_wind_vol, car_off_vol, car_fade43, car_fade34, car_fade32, car_lamp, car_cruise, car_runhold,
  car_tfcam_w` (neutral on a jet: 0 .. 1 1 1 1 0 0 -1). Events: `car_fold_switch:<v>:<entry>:<air>`, `car_fold_land:...`,
  `car_unfold_start:<clip>:<v>:<roll>:<lock t>`, `car_unfold_roll:<v>:<t>`, `car_unfold_air:<vh>:<vz>`, `unfold_lock`, `car_tfcam:...`,
  `car_gear:...`, `car_cruise_end:...`, `car_runhold_end:...`, `fold_deny:<why>`, `clip_end:...`.
- **Bots** (RJGameModeBotsCarTf.cpp, `-rjchar=car`, L_Test): `car_fold_run_L` (keyboard), `car_fold_run_R` (the pad through Slate:
  cruise-hold, run-hold), `car_fold_stand` (standstill dash; a wall: deny; a 35 deg face: deny), `car_unfold_15 / _40 / _97` (the
  pad: 'stick centred + RT held', 'stick X 0.6 held'), `car_unfold_air` (ramp apex 40 m/s, a 12 m roof edge at 20 m/s), `car_cycle`
  (x3), `car_jump` (also on -rjchar=jet: the shared take-off), `car_slow_roll` (0.4 m/s). The Slate pad scenarios run headless: the controller reads the pad for them
  (`ARJGameMode::IsCarTfPadScenario`): their analog samples go once per frame straight into PlayerInput (Slate reports an unbound axis
  "not handled" although it delivers it: a second delivery summed to RT 2.00) and a button into PlayerInput when the viewport has no size
  (-nullrhi drops keys); every other Slate pad scenario keeps the Slate route alone, as before this round. car_switch holds the car near 15 m/s before its unfold (its after_unfold probe needs the run,
  not the roll chain).
- **Tests**: `rules_car_tf.py` (42e V12, 42k cue keys, 7, 8, 9, 10c, 10r, 14, 28, 29, 30, 31, 32, 33, 39t, 44; called by rules_car.py),
  `check_rules_car.py`: rule 3 on car runs with the car robot's run / chain speeds and its roll's dive window (0.2305 s);
  `run_scenarios.sh`: a 5th item field `render`; `gate_tf.sh` (rule J + the whole car suite), `render_tf.sh` + `tf_sheets.py` (rendered
  runs, swap / window sheets). `suite_car.txt` gains the transforms' items and `melee_combo:20:T:car`. Lead 14:25 / 14:32:
  `rules_p46_anim_car.py` (a car copy of the jet's rules_p46_anim.py, loaded by check_rules_car.py; the jet's file untouched): rule 24's
  "foot down" band on car robot rows is 12 x s (7.3 cm: the car's feet are the jet's x s; its swing foot entered the 12 cm band 0.13 of
  a walk cycle before its flat window, the jet's 0.03); `rules_p47_crash_car.py` (g): the car's HEAD row is judged against the TORSO's back
  surface (89.8 cm behind the torso pivot along the back: the head joint, rigid 49.6 cm behind the pivot, may not be lower), the 4 limb
  rows keep 50 cm; `rules_car_world.py` a15 judges the latched RT on in_boost (the pedal under the cruise-hold is the cruise's);
  rule 10r judges a run-hold cut by the log's end on the rows it has; 42e / 42k are N/A on the proxy car (its game log says
  `def DA_CarProxy`: no car cue asset, no V12), 42e's tyre roll skips a test placement's frame; 39t counts the camera's height step
  beyond the body's move in the same direction (a camera easing while the body hops is no camera step).
