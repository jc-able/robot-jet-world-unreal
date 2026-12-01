# design_research

## Summary
I researched design best practice for the UE 5.9 robot/jet open world on JC's M5 Max. I wrote no project files and built no Unreal or Blender test project. The numbers come from three places: measurements of the approved v5.3 film, engine files under /Users/Shared/Epic Games/UE_5.9, and web sources.

**What the film sets (measured from tracks.json, timeline.json, events.json, ultra_lib.py, NOTES.md):**
- The robot is 8 m tall. It sprints at 18.5 m/s on the roof and 20.5 m/s on the street, with a 9.25 m step every 0.5 s.
- Every transformation lasts 12 frames (0.5 s) and happens at 16-32 m/s.
- The jet ignites 0.54 s after the fold starts, cruises at 71-81 m/s and brakes from 76 to about 20 m/s before it unfolds.
- It unfolds about 8 m up, lands 0.83 s later at 20.5 m/s forward and 7.4 m/s down, and rolls for 0.46 s.
- The follow camera sits 14-16 m behind the robot at a horizontal FOV of about 70°, and about 12 m behind the jet at about 83°.

**Engine and platform facts:**
- On Mac, only Metal SM6 has Nanite and hardware ray tracing (DataDrivenPlatformInfo.ini).
- Epic's macOS page lists Lumen hardware ray tracing as Experimental on Apple Silicon, and Nanite and Virtual Shadow Maps as Beta.
- Lumen "High" is the 60 fps budget, and Epic relies on TSR to upscale from about 1080p for 4K output.
- New World Partition maps load cells within 256 m, which a jet at 300 m/s crosses in 0.85 s.
- Epic's largest recommended landscape is 8129x8129 vertices, which is 8.1 km at 1 m per quad.
- The Water plugin, Nanite Foliage and Dynamic Wind, Mover and GameplayCameras are Experimental. PCG, Animation Warping, Pose Search and Enhanced Input are production plugins.

**Verdict on the plan:** Most of it holds up. I argue against four points:
- **300 m/s:** in an 8 km world it outruns streaming, so I suggest a boost of about 200 m/s at most.
- **16 km at 1 m per quad:** this is beyond the recommended landscape. 16 km needs 2 m quads.
- **The one-skeleton conversion:** it needs extra non-deforming bones (a root and IK foot bones) for stride warping.
- **Character Movement for the jet:** it only supports an upright capsule, so the jet needs its own movement code.

The film also has only a sprint cycle, so jog and walk cycles have to be made.

**Main recommendations:**
- An 8 km world.
- Mouse-aim flight (War Thunder / MouseFlight style) on keyboard and mouse, and Ace Combat 7's Standard layout on the Xbox pad.
- A transform key that acts on the frame it is pressed and keeps the character's speed.
- An automatic approach for jet to robot, so the jet never noses up and always lands into a forward roll.
- Robot locomotion scaled from human motion by leg length (Froude scaling).
- Speed sensation from FOV, low flying and wind lines rather than heavy motion blur.

## Findings
### 1 Mac rendering platform
On Mac only the Metal SM6 shader platform supports Nanite and hardware ray tracing; SM5 has no Nanite. The engine default still targets both SM5 and SM6 for Mac, so compiling only SM6 halves Mac shader work.

*Evidence:* /Users/Shared/Epic Games/UE_5.9/Engine/Config/Mac/DataDrivenPlatformInfo.ini:59 (METAL_SM5 bSupportsNanite=false), :77 (SM6 bSupportsLumenGI=true), :94 (SM6 bSupportsRayTracing=true), :103 (SM6 bSupportsNanite=true); Engine/Config/BaseEngine.ini:3434-3437 ([MacTargetSettings] +TargetedRHIs=SF_METAL_SM5, +TargetedRHIs=SF_METAL_SM6)

### 1 Mac feature maturity
Epic's UE 5.9 macOS requirements page lists support per feature on Apple Silicon:
- Lumen with software ray tracing: M1+.
- Lumen with hardware ray tracing, and MegaLights: Experimental, M2+.
- Nanite and Virtual Shadow Maps: Beta, M2+.
- TSR: M1+.
- Recommended RAM: 32 GB.
- Recommended Xcode: 26.1.1.
The page also warns that 'Xcode 26.4 is not compatible with Unreal Engine'. The engine's own SDK file accepts Xcode 15.2-27.9 and maps 26.4+ to LLVM 21.1.6 (JC has Xcode 26.6).

*Evidence:* https://dev.epicgames.com/documentation/unreal-engine/macos-development-requirements-for-unreal-engine?lang=en-US ; Engine/Config/Apple/Apple_SDK.json (MinVersion 15.2.0, MaxVersion 27.9.0, '26.4.0-21.1.6')

### 1 Lumen / TSR budgets
Epic's Lumen scalability targets:
- 'High' targets 60 fps (a 4 ms budget at 1080p on consoles); 'Epic' targets 30 fps.
- Lumen renders at about 1080p internally and relies on TSR to upsample for 4K output.
- Software ray tracing is Lumen's fastest tracing method. Hardware ray tracing needs fewer than about 100k ray-tracing instances.
- If the probe update budget is too low, lighting 'pops during fast camera movements'.
In the engine's scalability file:
- High GI downsamples probes 32x; Epic GI downsamples 16x.
- The resolution presets are 50% (Performance), 58.3% (Balanced) and 66.7% (Quality).

*Evidence:* https://dev.epicgames.com/documentation/unreal-engine/lumen-performance-guide-for-unreal-engine ; Engine/Config/BaseScalability.ini:382 ('High GI ... downsampled 32x'), :430 ('Epic GI ... 16x'), :44/:46/:48 (ResolutionPresets 50.0 / 58.328 / 66.662)

### 1 Lumen range at altitude
Lumen's GI covers about 200 m around the camera:
- Scene View Distance and Max Trace Distance both default to 200 m, so a high-flying jet sees distant terrain lit only by sun and sky.
- The new 5.9 Lumen World Cache is off by default and works only with hardware ray tracing.
- Far Field is off by default and also requires hardware ray tracing.

*Evidence:* Engine/Source/Runtime/Engine/Private/Scene.cpp:593 (LumenSceneViewDistance = 20000.0f), :598 (LumenMaxTraceDistance = 20000.0f); Engine/Source/Runtime/Renderer/Private/Lumen/LumenWorldCache.cpp:28 (r.Lumen.WorldCache.Supported default false), :38 ('When enabled Lumen hardware ray tracing samples the world cache'); Lumen/LumenScene.cpp:85-87 (r.LumenScene.FarField default 0)

### 1 M5 Max reference performance
Published M5 Max game results:
- Notebookcheck: Cyberpunk 2077 runs above 60 fps at 1440p ultra without FSR or MetalFX upscaling.
- Tom's Hardware: 30.8 fps at RT Ultra, 1920x1200, on the 14-inch model.
So a 1080-1260p internal resolution upscaled by TSR to 1440p-4K is a realistic 60 fps target, with Lumen in software mode.

*Evidence:* https://www.notebookcheck.net/Despite-emulation-Apple-M5-Max-brute-forces-its-way-to-smooth-AAA-Windows-gaming.1260498.0.html ; https://www.tomshardware.com/laptops/macbooks/apple-macbook-pro-14-inch-m5-max-2026-review (both via search summary)

### 1 World Partition defaults
Default streaming setup for new 5.9 maps:
- They use the RuntimeHashSet.
- The main partition loads cells within 256 m, and its cells are 128 m (minimum cell size 16 m).
- Each HLOD level gets a grid twice as coarse with twice the range: 512 m, then 1024 m, and so on.
The 256 m range is 3.4 s ahead of the jet at 75 m/s, 1.3 s at 200 m/s and 0.85 s at 300 m/s.

*Evidence:* Engine/Config/BaseEngine.ini:3955 (RuntimeHashDefaultClass=WorldPartitionRuntimeHashSet); Engine/Source/Runtime/Engine/Private/WorldPartition/RuntimeHashSet/RuntimePartition.cpp:27 (LoadingRange = 25600); RuntimePartitionLHGrid.cpp:178 (CellSize = LoadingRange / 2), :128 (min 1600); WorldPartitionRuntimeHashSet.cpp:295-296 (HLOD CellSize/LoadingRange * (2 << HLODIndex))

### 1 Forward streaming for the jet
A streaming source can have several shapes, each with a radius, loading-range scale, optional sector angle, and its own location and rotation. A streaming-source component on the jet can therefore stream a sphere ahead of the nose, plus a high priority.

*Evidence:* Engine/Source/Runtime/Engine/Public/WorldPartition/WorldPartitionStreamingSource.h:95-135 (FStreamingSourceShape: bUseGridLoadingRange, LoadingRangeScale, Radius, bIsSector, SectorAngle, Location, Rotation); Classes/Components/WorldPartitionStreamingSourceComponent.h:78-82 (Shapes, Priority)

### 1 HLOD
HLOD options in 5.9:
- Layer types: Instancing, Merged Mesh, Simplified Mesh, Approximated Mesh, Custom Builder and Custom HLOD Actor.
- A layer that is not spatially loaded stays loaded everywhere, so the whole city skyline can always be visible from the air.
- HLODs can be built headless (Setup, Build, Finalize and Delete steps) through the World Partition builder commandlet.

*Evidence:* Engine/Source/Runtime/Engine/Public/WorldPartition/HLOD/HLODLayer.h:31-39 (EHLODLayerType), :83-89 (IsSpatiallyLoaded; GetLoadingRange returns WORLD_MAX when not spatially loaded); Engine/Source/Editor/UnrealEd/Public/WorldPartition/WorldPartitionHLODsBuilder.h:13-19 (EHLODBuildStep); UnrealEd/Classes/Commandlets/WorldPartitionBuilderCommandlet.h

### 1 Landscape size
Epic's largest recommended landscape:
- 8129x8129 vertices, built from 127-quad sections, 2x2 sections per component and 32x32 = 1024 components.
- Epic recommends at most 1024 components.
At the default scale of 1 m per quad that is 8.13 km square. 16 km therefore needs 2 m quads (XY scale 200) or several landscapes. Landscapes also have a Nanite option.

*Evidence:* https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine (table row 8129 x 8129 / 127 / 2x2 / 1024; 'maximum of 1024 Landscape Components'); Engine/Source/Runtime/Landscape/Classes/LandscapeProxy.h:491 (bEnableNanite)

### 1 Large World Coordinates
An 8-16 km world fits easily: even the old UE4 limit is 20.97 km across, and Large World Coordinates (doubles, on by default) go up to about 88 million km. No origin rebasing is needed.

*Evidence:* Engine/Source/Runtime/Engine/Public/EngineDefines.h:37 (UE_OLD_WORLD_MAX 2097152.0), :41 (UE_LARGE_WORLD_MAX 8796093022208.0 'Approx 87,960,930.2 km across')

### 1 Virtual Shadow Maps
The sun's virtual shadow map covers clipmap levels 6 to 22, about 2^22 cm = 42 km from the camera, so the whole world is covered. Scalability uses separate resolution biases for lights that are moving.

*Evidence:* Engine/Source/Runtime/Renderer/Private/VirtualShadowMaps/VirtualShadowMapClipmap.cpp:58-67 (FirstLevel 6, LastLevel 22 'Each extra level doubles the maximum range'); Engine/Config/BaseScalability.ini:147-150 (ResolutionLodBias...Moving)

### 1 PCG status
PCG plugin status:
- PCG itself is version 1.0, not Beta, and on by default. Epic declared it production-ready in 5.7, with GPU processing and 'almost twice as fast as in 5.5'.
- PCG Python Interop is Beta.
- PCG Biome Core and the Procedural Vegetation Editor are Experimental.
- Shape-grammar nodes exist for building facades and blocks.

*Evidence:* Engine/Plugins/PCG/PCG.uplugin:13 (EnabledByDefault true), :15 (IsBetaVersion false); PCGInterops/PCGPythonInterop/PCGPythonInterop.uplugin:15 (IsBetaVersion true); Experimental/PCGBiomeCore/PCGBiomeCore.uplugin:16 (IsExperimentalVersion true); Engine/Plugins/PCG/Source/PCG/Public/Elements/Grammar/ (PCGSubdivideSpline.h, PCGSubdivideSegment.h, PCGDuplicateCrossSections.h, PCGSelectGrammar.h); https://www.unrealengine.com/news/unreal-engine-5-7-is-now-available

### 1 City Sample (PCG)
In August 2026 Epic rebuilt the City Sample city with PCG instead of Houdini, made for UE 5.8 with 5.9 docs:
- Districts, buildings and roads are generated by PCG graphs, with shape-grammar buildings.
- It is designed to be driven through the MCP server.
- It relies on several Experimental and Beta systems, and the PCG level omits the Mass traffic.
It could supply the city, but its disk size is not stated.

*Evidence:* https://dev.epicgames.com/documentation/unreal-engine/city-sample-pcg-and-mcp-server-interaction-in-unreal-engine ; https://www.unrealengine.com/learning/city-sample-gets-a-major-update-with-pcg-and-unreal-mcp-workflows (via search summary; the page returned 403 to fetch)

### 1 Foliage
Nanite Foliage is Experimental in 5.9 ('use caution when shipping'). The docs advise against masked materials and World Position Offset for it, and drive wind through skinned bones instead (about 0.1 ms of GPU per 100k bones). The Dynamic Wind plugin describes itself as 'Extremely experimental'.

*Evidence:* https://dev.epicgames.com/documentation/unreal-engine/nanite-foliage ; Engine/Plugins/Experimental/DynamicWind/DynamicWind.uplugin:6 ('Extremely experimental dynamic wind support for Nanite foliage'), :14 (IsExperimentalVersion true)

### 1 Water
The Water plugin is Experimental and off by default in 5.9. The Single Layer Water shading model is a core engine feature that needs no plugin.

*Evidence:* Engine/Plugins/Experimental/Water/Water.uplugin:13 (EnabledByDefault false), :15 (IsExperimentalVersion true); Engine/Source/Runtime/Engine/Classes/Engine/EngineTypes.h:719 (MSM_SingleLayerWater)

### 1 Sky and clouds
Default volumetric clouds start 5 km up and are 10 km thick, out of reach for a city game. Defaults:
- Tracing goes up to 50 km from where the view enters the cloud layer; shadow tracing reaches 15 km.
- Clouds are traced at quarter resolution and rebuilt over several frames.
Ace Combat 7 (UE4 with trueSKY): inside clouds visibility drops and air currents make control harder. Its turbulence was tuned to be noticeable but not too hard, which the team says was the most time-consuming balance.

*Evidence:* Engine/Source/Runtime/Engine/Private/Components/VolumetricCloudComponent.cpp:40-60 (LayerBottomAltitude 5.0, LayerHeight 10.0, TracingMaxDistance 50.0, ShadowTracingDistance 15.0); Engine/Source/Runtime/Renderer/Private/VolumetricRenderTarget.cpp:33-34 (r.VolumetricRenderTarget.Mode 0 = quarter-res trace + reconstruct); https://wccftech.com/ace-combat-7-gamescom-interview ; https://www.unrealengine.com/developer-interviews/ace-combat-7-soars-high-with-ue4-to-become-franchise-s-best-installment

### 2 Mouse-aim flight
In War Thunder's mouse aim, the mouse only says where to go and an AI 'Instructor' flies the plane there. Simulator mode drops it for that reason.

*Evidence:* https://wiki.warthunder.com/Instructor/How_the_instructor_works ; https://warthunder.com/en/news/4366-wiki-article-how-the-instructor-works (via search summary)

### 2 Mouse-aim reference implementation
MouseFlight (MIT-licensed, Unity) gives concrete mouse-aim values:
- The aim point is 500 m ahead; mouse sensitivity is 3.
- The camera rig turns smoothly toward the aim point with a damping rate of 5 per second.
- The autopilot steers proportionally toward the aim point (sensitivity 5) and rolls the wings level when the target is within 10°, banking fully beyond that.
- Keyboard pitch or roll takes over when the key input exceeds 0.25.
- The demo plane uses thrust 100 and turn torque (90, 25, 45).

*Evidence:* <scratchpad>/wf1/design_research/Plane.cs.txt:24-30, 61-72, 87-129 ; MouseFlightController.cs.txt:31-37, 145-149, 178-180 (fetched with gh api repos/brihernandez/MouseFlight/contents/...)

### 2 Gamepad layout
Ace Combat 7's default 'Standard' layout on Xbox:
- Left stick: pitch and turn.
- LB / RB: yaw.
- RT: accelerate; LT: decelerate.
- Right stick: look; right-stick click: change view.
In 'Expert', left-stick X becomes roll. War for Cybertron transforms with a left-stick click or Y.

*Evidence:* https://shacknews.com/article/109486/ace-combat-7-controls-playstation-4-and-xbox-one ; https://www.ludo.guide/guide/transformers-war-for-cybertron/transforming

### 2 Film flight numbers
Jet behaviour in the approved film:
- The fold happens at 16-31 m/s, and ignition comes 13 frames (0.54 s) after the fold starts.
- Thrust along the nose is 18 m/s², with a 6 g pull-out.
- Cruise is 71-81 m/s; braking takes it from 76.1 to 20.5 m/s over 4.75 s (about 11.7 m/s²).
- The final climb peaks at 83 m/s with up to 23 m/s vertical.
- A 6 g pull at 78 m/s turns about 43°/s.

*Evidence:* ~/RobotUltraBlender/master/v5_rev5/tracks.json 'robot' track measured per phase (python): W1 fold->ignite speed 16.3-31.0; pullout->level 71.3-80.8; level->brake 71.5-76.1; ignite2->end max 83.0, vz max 23.3; events.json brake frame 331 speed 76.1; blender_ultra/LOG.md:21-22 (thrust 18 m/s^2, 6 g pull-out)

### 2/3 Film camera
The approved follow camera (36 mm sensor):
- Robot run: 14-16 m behind the robot root and 5.4-6.8 m above it, at 25.8 mm, about 70° horizontal FOV.
- Transformation windows: about 15 m, about 70°.
- Jet cruise: about 12.4 m at 20.3 mm, about 83°.
- The film's camera needed velocity feed-forward because without it, it trailed the 78 m/s jet by about 50 m.
Unreal's spring arm defaults (lag speed 10, unlimited lag distance) would leave the camera about 0.083 x speed behind: about 6 m at 75 m/s and 25 m at 300 m/s. Unreal camera FOV is horizontal and defaults to 90°.

*Evidence:* tracks.json CAM_follow vs robot (python): roof run dist 14.3-16.2, height 5.4-5.6, lens 25.9; cruise dist 11.5-13.2, lens 20.3; blender_ultra/ultra_cams.py:21 (SENSOR = 36.0); LOG.md:23; Engine/Source/Runtime/Engine/Private/GameFramework/SpringArmComponent.cpp:40-43 (CameraLagSpeed 10, CameraRotationLagSpeed 10, CameraLagMaxTimeStep 1/60, CameraLagMaxDistance 0); Private/Camera/CameraComponent.cpp:78 (FieldOfView 90)

### 2/5 Speed perception
What makes speed feel fast, per studies:
- Widening the FOV raises perceived speed; strong motion blur lowers it (Holm, Skovhus & Kraus 2017). Simulated motion blur did not improve racing-game experience or perceived speed (Sharan et al. 2013).
- Perceived self-motion speed depends on edge rate plus global optical flow (Larish & Flach 1990), and the same speed feels faster at lower altitude (Flach et al. 2004).
- Marvel's Spider-Man raises both FOV and follow distance with speed (Sheahan, GDC 2019, via a summary).
Unreal's motion blur defaults (amount 0.5, max 5%, tuned for 30 fps) blur more than a 60 fps game needs.

*Evidence:* https://vbn.aau.dk/da/publications/increasing-the-perceived-camera-velocity-in-3d-racing-games-throu ; https://people.csail.mit.edu/lavanya/motionblur.html ; https://corescholar.libraries.wright.edu/psychology/367 ; https://corescholar.libraries.wright.edu/psychology/308 ; https://jbsiraudin.github.io/blog/spiderman-dolly ; Engine/Source/Runtime/Engine/Private/Scene.cpp:647-650

### 2 Mac gamepad and input
On Mac, Unreal reads gamepads through Apple's GameController framework, so an Xbox pad works as a standard extended gamepad. Enhanced Input is a production plugin and on by default.

*Evidence:* Engine/Source/Runtime/ApplicationCore/Private/Apple/AppleControllerInterface.cpp:21 (ExtendedGamepad), :149 ([GCController controllers]); Engine/Plugins/EnhancedInput/EnhancedInput.uplugin (VersionName 1.0, IsBetaVersion false, EnabledByDefault true)

### 3 Film transformation facts
How the approved film transforms:
- Each transformation lasts 12 frames (0.5 s). There are three windows: W1 robot to jet at f73.24, W2 jet to robot (reversed) at f445, W3 at f532.24.
- Robot to jet always happens in the air after a one-foot push-off. Takeoff comes 0.26 s after the push foot lands, and the hop gains 2.3-2.5 m by ignition (roof z 243.45 to 245.72; street 3.32 to 5.82).
- Jet to robot: the jet brakes to about 20 m/s and unfolds about 8.4 m up. Touchdown comes 20 frames (0.83 s) later at 20.5 m/s forward and 7.4 m/s down.
- After landing: an 11-frame (0.46 s) shoulder roll, then running from f482.

*Evidence:* blender_ultra/ultra_lib.py:37 (WIN = 12.0 '0.5 s'); timeline.json TL + POS + windows [[73.24,false],[445,true],[532.24,false]]; events.json landing {frame 465, vz -7.43, vy -20.5}; tracks.json phase speeds W2 unfold->touchdown 16.4-21.9 m/s

### 3 Transforming and momentum precedents
How other games handle switching forms:
- War for Cybertron: one press transforms 'instantly'. Every vehicle can hover, LT boosts, and jets climb and descend while hovering.
- Batman: Arkham Knight: the Batmobile eject 'launch[es] Batman up into the air, but taking all of your forward momentum into the glide'. Seamless switching was 'a key part of the design goal'.
- Celeste: keeps platform momentum for 'a few frames' after the platform stops, and uses coyote time and jump buffering. Fan sources put its coyote time at 5 frames; general rules of thumb are 5-8 frames of coyote time and 6-9 frames of input buffer at 60 fps.

*Evidence:* https://www.engadget.com/2010-05-05-hands-on-transformers-war-for-cybertron.html (via search) ; https://www.ludo.guide/guide/transformers-war-for-cybertron/transforming ; https://blog.playstation.com/2014/03/27/arkham-knight-building-the-ultimate-batmobile-on-ps4/ ; https://maddymakesgames.com/articles/celeste_and_forgiveness/ ; https://gamerant.com/celeste-coyote-time-mechanic-platforming-impact-hidden-mechanics/

### 3 Movement architecture limits
Unreal's Character Movement is built for an upright capsule, so a jet that pitches and rolls needs its own movement code. The Mover plugin and GameplayCameras are both still Experimental.

*Evidence:* Engine/Source/Runtime/Engine/Classes/GameFramework/Character.h:332 ('designed for a vertically-oriented player representation'); Engine/Plugins/Experimental/Mover/Mover.uplugin:15; Engine/Plugins/Cameras/GameplayCameras/GameplayCameras.uplugin:15

### 4 Robot scale and gait
The robot is 8 m tall:
- It runs 18.5 m/s on the roof and 20.5 m/s on the street.
- Footsteps fall every 12 frames (0.5 s), 9.25 m apart along the run.
- The gait was scaled by gravity from REF_1's sprint to an 8 m body (a 24-frame stride).
- Core rotation from the Tripo run table: chest yaw ±23.3°, chest roll ±15.2°, pelvis yaw ±15.2°, scaled by 0.8 (yaw), 0.5 (roll) and 0.3 (pitch).

*Evidence:* ~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/NOTES.md:110 ('the robot is 8 m tall'); timeline.json speed_roof 18.5 / speed_street 20.5; events.json footsteps f3,15,27,... at y 41.19, 31.94, 22.69; blender_ultra/LOG.md:27, :186-187

### 4 Froude scaling
Legged animals switch from walking to running at a Froude number (v²/(g x leg length)) of about 0.5. With a leg of about 3.75 m, the robot's walk-to-run speed is about 4.3 m/s. The film's sprint is Froude 9.3, which matches a human sprinting at 9 m/s (about 9.2). The film's run is a true sprint, and a jog (Froude 2-3) would be about 8.6-10.5 m/s.

*Evidence:* https://en.wikipedia.org/wiki/Transition_from_walking_to_running ; Donelan & Kram 1997 https://www.sfu.ca/locomotionlab/assets/dynsimwalk1997.pdf ; my calculation from the measured 18.5 m/s and the root height of about 3.5 m above the roof (tracks.json z 243.48 vs roof 240)

### 4 Engine locomotion defaults
Character Movement defaults:
- Walk speed 6 m/s, acceleration 20.48 m/s², braking equal to acceleration, ground friction 8, turn rate 360°/s.
Third Person template (sized for a 1.8 m mannequin):
- Walk speed 5 m/s, turn rate 500°/s, jump 5 m/s, air control 0.35, braking 20 m/s².
- Camera boom 4 m, about 2.2 body heights.

*Evidence:* Engine/Source/Runtime/Engine/Private/Components/CharacterMovementComponent.cpp:685-743 ; Templates/TP_ThirdPerson/Source/TP_ThirdPerson/TP_ThirdPersonCharacter.cpp:26-41

### 4 Warping and foot sliding
Animation Warping (stride, orientation and slope warping) is a production plugin. Stride warping:
- Needs per-leg IK foot, FK foot and thigh bones, plus pelvis and IK-foot-root bones.
- In Graph mode it computes stride scale = locomotion speed / root-motion speed, ignoring root motion below 10 cm/s.
Orientation warping needs spine bones plus IK foot bones. Pose Search (motion matching) and Chooser are version 1.0. The distance-matching library and Motion Warping are Beta.

*Evidence:* Engine/Plugins/Animation/AnimationWarping/AnimationWarping.uplugin:12-13 (beta false, experimental false); .../Runtime/Public/BoneControllers/AnimNode_StrideWarping.h:16-33, 54-61, 66-67, 70-77; AnimNode_OrientationWarping.h:84-92, 109, 114; Animation/PoseSearch/PoseSearch.uplugin (VersionName 1.0); Animation/AnimationLocomotionLibrary/AnimationLocomotionLibrary.uplugin:15 (IsBetaVersion true); Animation/MotionWarping/MotionWarping.uplugin (beta true)

### 5 Open-world travel design
Breath of the Wild's field design (CEDEC 2017 translation):
- 'Gravity': structures of varying visibility pull players in different directions.
- Triangle-shaped terrain lets the player go over or around and hides what is behind it.
- Landmarks come in three sizes: large ones as visual markers, medium ones that block the view, small ones that set the tempo.
- Chained sightlines (hill, then bridge, then tower) reveal things gradually.

*Evidence:* https://gist.github.com/idbrii/e39fe96279aa1670319bfa521d907399 (Matt Walker's translation) ; https://www.nintendolife.com/news/2017/10/zelda_breath_of_the_wilds_ingenious_design_is_all_about_triangles_apparently

### 5 Film's world and sound assets
The film's city is a procedural Manhattan-style city built from Python boxes: no downloads, no images, a 240 m roof on the district's tallest tower, and a hero zone from y -1250 to -600 m. The original videos' transformation sounds are already cut and mapped:
- 2 fold sounds, 1 unfold, 4 locks and 2 ignitions.
- Impact, roll, 4 steps, 2 push-offs, climb and jet pass.

*Evidence:* blender_ultra/build_city_v6.py:1-8, :14 (HERO_Y); LOG.md:13; ~/RobotUltraBlender/sound/v5/orig_map.json (fold1 transform_5_v2_4.71.wav, fold2 transform_2_d1_s3c_2.35.wav, unfold transform_1_v14_1.43.wav, ...); files in ~/RobotUltraBlender/sfx_orig/

## Recommendations
- **World size and landscape**: Build an 8 km x 8 km world:
- One 8129x8129 landscape at 1 m per quad (127-quad sections, 2x2 per component, 32x32 components), with Nanite on and World Partition streaming proxies.
- An ocean plane and far mountain meshes outside it to give a horizon, with a soft turn-back at the edge.
- Go to 16 km only if JC wants longer flights, and then at 2 m per quad (XY scale 200). (why: 8129² is Epic's largest recommended single landscape (1024 components). 8 km takes about 100 s at the film's 80 m/s cruise and about 40 s at a 200 m/s boost, which is plenty for a short demo, and it needs no origin rebasing (old UE4 limit 20.97 km).)
- **Jet speed band (argues against 300 m/s)**: Set the jet's speed band from the film:
- Minimum 20 m/s, the speed the transformation happens at.
- Default cruise 75-80 m/s, as in the film.
- Boost up to about 180-200 m/s on RT or Shift.
- Accelerate at about 18 m/s² (the film's thrust) and brake at about 12 m/s² (the film's 76 to 20.5 m/s in 4.75 s).
Use 300 m/s only in a 16 km world. (why: The film's jet cruises 71-81 m/s. At 300 m/s the default 256 m loading range is 0.85 s of look-ahead, and 8 km is crossed in 27 s.)
- **World Partition streaming for a fast jet**: Streaming setup:
- Keep the RuntimeHashSet. Raise the main partition's loading range to 512-768 m, with 256-384 m cells.
- Add a separate partition for landmarks (towers, supertalls, bridges) with a 4-8 km range.
- HLOD level 0: Instancing. HLOD level 1: Approximated Mesh, not spatially loaded, so it is always loaded and the skyline shows from anywhere.
- Give the jet a streaming-source component with a second shape placed forward by speed x 2-3 s, at high priority.
- Build HLODs headless with WorldPartitionBuilderCommandlet and the HLODs builder. (why: With the defaults (256 m range, 128 m cells, HLOD ranges doubling per level), a 200-300 m/s jet outruns streaming. Forward shapes and always-loaded HLODs exist for exactly this.)
- **Rendering preset for 60 fps at 1440p-4K on the M5 Max**: Rendering settings:
- Target Metal SM6 only.
- Lumen in software mode, with GI and Reflections on High; no Lumen World Cache and no Far Field.
- Shadows High with Virtual Shadow Maps and Nanite (both Beta on Mac), keeping cascaded shadows as a fallback.
- TSR at an internal 1080-1260p: 50-58% at 4K, about 75-100% at 1440p.
- In jet mode, raise Lumen's scene-lighting and final-gather update speeds through post-process settings.
Measure with stat unit and ProfileGPU only on an idle machine. (why: SM6 is the only Mac platform with Nanite and ray tracing. Lumen High is Epic's 60 fps budget, and Epic upscales from about 1080p with TSR for 4K. Lumen hardware ray tracing is Experimental on Apple Silicon, and too small an update budget makes lighting pop during fast camera moves.)
- **Forests and city content**: Forests: use PCG (production) to scatter Nanite static-mesh trees over the landscape, with no wind offset beyond a short distance; skip Nanite Foliage and Dynamic Wind for v1.
City: port the film's procedural city layout (build_city_v6.py) to a Python editor script that makes Nanite meshes per block, or use PCG shape-grammar nodes.
Try the City Sample PCG levels only if disk space and a free Fab download allow. (why: PCG is production and on by default. Nanite Foliage is Experimental and Dynamic Wind is 'Extremely experimental'. Reusing the film's city keeps the game consistent with the approved look.)
- **Water**: Use simple ocean and lake planes with a Single Layer Water material. Add the Water plugin only if rivers that carve the landscape become a must. (why: The Water plugin is Experimental and off by default in 5.9. Single Layer Water is a core shading model, and a jet flying over water needs no buoyancy.)
- **Sky and clouds you can fly through**: Use SkyAtmosphere plus VolumetricCloud:
- Cloud layer starting about 1.5 km up and 1.5-2 km thick, so a 75-150 m/s climb reaches it in about 15-30 s.
- Cloud tracing distance about 15-20 km.
- Keep the clouds' reduced-resolution render target. If clouds smear at boost speed, try r.VolumetricRenderTarget.Mode 1.
Inside clouds: lower visibility, gentle turbulence and canopy streaks, tuned like Ace Combat 7. (why: The defaults (5 km base, 10 km thick, 50 km tracing) are out of reach and costly. Ace Combat 7 shows clouds add value when they cut visibility and add mild turbulence, provided the turbulence stays manageable.)
- **Flight control model**: Keyboard and mouse: War Thunder-style mouse aim using the MouseFlight method.
- Aim point 500 m ahead; camera rig damped at about 5 per second.
- Proportional steering toward the aim point, or a PID controller as the MouseFlight author suggests.
- Wings level within 10° of the target; W/S and A/D override when input exceeds 0.25.
Xbox pad: Ace Combat 7 Standard layout.
- Left stick: pitch, plus turn with automatic bank. LB/RB: yaw.
- RT: throttle and boost. LT: brake. Right stick: look. Right-stick click: view.
For both:
- The jet levels its wings when the stick is released.
- No stall: below about 40 m/s, add lift so the jet holds altitude (like War for Cybertron's hover).
- Gentle ground-proximity pull-up. (why: Mouse aim is proven accessible: the player points and an autopilot flies. AC7 Standard is the genre's default pad layout. The film's street fold (W3) climbs immediately at about 20-30 m/s, which a realistic stall model would not allow.)
- **Jet turn feel**: Start from the film's 6 g pull-out, which gives about 43°/s at 78 m/s. Then:
- Keep the turn rate roughly constant across speed, about 45-60°/s, by capping turn rate rather than g.
- Use roll rates of about 180-270°/s as a starting point to tune by hand. (why: With constant g, the turn rate halves at double speed (about 22°/s at 150 m/s), which feels sluggish for travel. The film's own numbers fix the cruise-speed feel.)
- **Cameras**: Robot camera: spring arm 15-16 m, raised 5.5 m, 70° horizontal FOV (the film's framing).
Jet camera:
- About 12-14 m behind at cruise.
- FOV 83° at 75 m/s, rising linearly to about 95-100° at full boost.
- Velocity feed-forward or a 3-6 m lag cap, never raw spring-arm lag; rotation lag about 4-6.
During a transformation: hold about 70° and about 15 m, then blend to the other mode's rig over 0.5-1.0 s with no cut. Camera yaw follows velocity, not the moving parts. (why: These are the approved film's measured values. Raw spring-arm lag trails by about 0.083 x speed, the same trap that made the film's camera trail the 78 m/s jet by about 50 m. A wider FOV raises perceived speed (Holm 2017; Spider-Man).)
- **Transformation rules (one key in both modes)**: Use one transform key, F on keyboard and Y on the pad, in both modes.
- The transformation starts on the frame the key is pressed. The 0.5 s clip plays in place while the pawn keeps its velocity and steering.
Robot to jet:
- On the ground: a one-foot hop, the 0.5 s fold, and ignition 0.54 s after the fold starts.
- In the air, for example after running off a roof (the film's opening): fold immediately.
- Below about 15 m/s: an automatic 2-3 step dash first, so the fold stays in stride.
Jet to robot:
- Below about 15 m altitude and 30 m/s: unfold now.
- Otherwise, approach automatically: brake toward 20 m/s, keep the nose on the flight path (never nose up), and start the unfold when time to touchdown is about 0.8 s (about 8 m). Then land on one foot into the 0.46 s roll and run on.
- Buffer the key for 0.2-0.3 s. A second press during a window queues the reverse for afterwards. (why: These are JC's binding notes (in stride, forward momentum, consistent speed, no nose-up, roll with momentum) and the film's measured numbers. Arkham Knight's eject and Celeste's momentum storage show that keeping momentum through a form change feels right. War for Cybertron responds instantly.)
- **Robot locomotion numbers**: Speeds: walk up to about 4 m/s, jog 9-10 m/s, sprint 18.5-20.5 m/s (the film).
- Acceleration 8-12 m/s², so 0 to sprint takes 1.6-2.4 s, for a heavy but responsive feel; braking 12-16 m/s².
- Turn rate: the lower of 240°/s and (2-3 g)/speed, which is about 60-90°/s at sprint.
- Core: the chest twists and rolls per the film's table, plus a lean into turns in proportion to sideways acceleration. (why: Froude scaling from the 1.8 m template: the turn rate scales by about 0.47 (500 to about 240°/s) and accelerations stay the same. Walk-to-run happens at Froude 0.5 (about 4.3 m/s), and the film's sprint matches a human sprint. JC asked for core rotation.)
- **Avoid foot sliding**: Animation setup:
- Export the run cycle with root motion of 9.25 m per step (18.5 m/s).
- Add a ground-level root bone and non-deforming ik_foot_root, ik_foot_l and ik_foot_r bones to the one-skeleton conversion.
- Vary play rate within about 0.85-1.15, then let stride warping (Graph mode) cover the rest, with stride scale clamped to about 0.8-1.25.
- Make jog and walk cycles in Blender with the same procedural gait code.
- Put sync markers on the footsteps (events.json gives the frames).
Keep motion matching for later, since there are too few clips for it now. (why: Stride warping and orientation warping need these bones. The film has only a sprint cycle, so other speeds would slide or warp past their limits without new cycles.)
- **Make travel fun**: Layout:
- Start on the film's 240 m roof.
- Landmarks in three sizes (Breath of the Wild), with the tall ones on always-loaded HLOD so they read from 5-8 km.
- A 1-1.5 km mountain ridge, a canyon or gorge, bridges to fly under, a line of arches or rings through the avenues and the canyon, and a cloud deck to punch through.
- Coastline and ocean as the natural boundary.
Speed sensation:
- FOV widening, Niagara wind lines above about 100 m/s, and camera shake scaled with speed and closeness to the ground.
- Low motion blur: amount about 0.2-0.3, target fps 60.
Sound:
- Wind and engine pitch tied to speed, Doppler on flybys.
- The original-video sounds from orig_map.json on the fold and unfold windows, locks, ignition, roll and steps. (why: Flying low and near objects raises perceived speed (Larish & Flach 1990; Flach 2004). FOV raises it and heavy blur lowers it (Holm 2017; Sharan 2013). JC asked for the original videos' transformation sounds, which are already cut.)
- **Gameplay architecture**: Split the movement code:
- The robot uses an ACharacter with Character Movement.
- The jet uses its own pawn, or its own movement component with sphere or box sweeps, sharing the one skeletal mesh and swapping at the transformation.
- Use a custom PlayerCameraManager or spring-arm blend rather than the GameplayCameras plugin. (why: Character Movement is built for an upright capsule. Mover and GameplayCameras are Experimental in 5.9.)

## Tests run
- Maturity flags of the relevant UE 5.9 plugins: python3 over Engine/Plugins/**/*.uplugin (VersionName / IsBetaVersion / IsExperimentalVersion / EnabledByDefault), then grep -n for line numbers
  -> Production (1.0, not Beta or Experimental): PCG (on by default), AnimationWarping, PoseSearch, Chooser, EnhancedInput, Niagara, StateTree, WorldPartitionHLODUtilities.
Beta: PCGPythonInterop, MotionWarping, AnimationLocomotionLibrary, Landmass, CameraShakePreviewer.
Experimental: Water, WaterAdvanced, Mover, GameplayCameras, ChaosVehicles, DynamicWind, PCGBiomeCore, NaniteAssemblyEditorUtils, UAF, MeshPartition.
- Mac platform rendering capability: grep -n nanite|lumen|raytrac Engine/Config/Mac/*.ini; sed BaseEngine.ini 3425-3445
  -> METAL_SM6 has Nanite, ray tracing and Lumen GI; METAL_SM5 has no Nanite. The default Mac targets are SM5 and SM6.
- World Partition defaults in 5.9 source: grep and sed of RuntimePartition.cpp, RuntimePartitionLHGrid.cpp, WorldPartitionRuntimeHashSet.cpp, BaseEngine.ini, WorldPartitionStreamingSource.h, HLODLayer.h
  -> RuntimeHashSet is the default. Main loading range is 256 m with 128 m cells; HLOD grids double per level. Streaming sources support multiple shapes with location and sector options. HLOD layers can be always loaded.
- Film speeds per phase: python3 over ~/RobotUltraBlender/master/v5_rev5/tracks.json 'robot' at 24 fps, split by timeline.json TL
  -> Roof run 18.5 m/s; street 20.5 m/s. W1 fold 16-31 m/s; cruise 71-81 m/s; brake 76 to 20.5 m/s. W2 unfold 16-22 m/s; roll 15-29 m/s; final climb up to 83 m/s.
- Film follow-camera distance, height and lens: python3: CAM_follow position minus robot per frame, plus lens['CAM_follow'] converted to FOV with sensor 36 mm
  -> Robot run: 14.3-16.2 m behind, 5.4-6.8 m above the root, about 70° horizontal FOV. Jet cruise: 11.5-13.2 m, about 83°. Transformation windows: about 15 m, about 70°. Final climb: up to 37.6 m.
- MouseFlight reference tuning values: gh api 'repos/brihernandez/MouseFlight/contents/...' | base64 -d > Plane.cs.txt / MouseFlightController.cs.txt, then grep
  -> Aim distance 500, mouse sensitivity 3, camera damping 5 per second, autopilot sensitivity 5, wings level within 10°, keyboard override above 0.25, thrust 100, turn torque (90, 25, 45). Licence: MIT.
- Engine gameplay and camera defaults: grep -n in CharacterMovementComponent.cpp, TP_ThirdPersonCharacter.cpp, SpringArmComponent.cpp, CameraComponent.cpp, Scene.cpp
  -> Character Movement: walk 600 cm/s, acceleration 2048, turn 360°/s. Template: walk 500, turn 500°/s, boom 400 cm. Spring arm: lag speed 10, unlimited lag distance. Camera FOV 90. Lumen view and trace distance 200 m. Motion blur 0.5 / 5% / 30 fps.
- Sky, cloud, shadow and Lumen world-cache defaults: grep -n in VolumetricCloudComponent.cpp, VolumetricRenderTarget.cpp, VirtualShadowMapClipmap.cpp, LumenWorldCache.cpp, LumenScene.cpp
  -> Clouds: 5 km base, 10 km thick, 50 km tracing, quarter-res render target. Virtual shadow map clipmap levels 6-22. Lumen World Cache off by default and hardware-ray-tracing only; Far Field off.
- Disk use of my work (no Unreal or Blender test project was created): du -sh .../scratchpad/wf1/design_research/; df -h /Users
  -> My folder is 20 KB (two downloaded source files). Unreal test project size: 0, none made. Free disk 120 GiB.

## Risks
- Mac maturity: Lumen hardware ray tracing (and the 5.9 World Cache) is Experimental on Apple Silicon; Nanite and Virtual Shadow Maps are Beta | impact: Crashes, artefacts or slow frames on Metal if the project relies on them | mitigation: Ship v1 on software Lumen, SM6 only, and keep cascaded shadows plus distance-field shadows as a fallback switch (r.Shadow.Virtual.Enable 0). Profile early with stat unit and ProfileGPU.
- Epic's macOS page says 'Xcode 26.4 is not compatible with Unreal Engine'; JC has Xcode 26.6, which the engine's SDK file accepts (up to 27.9) and maps to the same LLVM 21.1.6 as 26.4 | impact: The C++ compile could fail or miscompile | mitigation: Have the build agent compile a minimal C++ module first (memgate --need 8) before writing gameplay code. If it fails, fall back to an Xcode version Epic lists (26.1.1).
- World Partition streaming cannot keep up with a 200-300 m/s jet | impact: Pop-in, or holes where cells have not loaded | mitigation: Raise loading ranges, add a forward streaming shape, use always-loaded HLOD for skyline and terrain, and cap the boost at about 200 m/s in an 8 km world. Verify with the World Partition runtime-hash debug view and stat streaming during a flight at maximum speed.
- Lumen and TSR lag at speed: radiance-cache and surface-cache updates catch up slowly, and TSR may ghost at high camera speed | impact: Lighting pops and smearing in jet mode | mitigation: Raise Lumen update speeds in jet mode. Use FOV and wind lines rather than heavy blur for speed. Test cloud render-target mode 1 if clouds smear.
- The spring-arm lag trap at jet speed (the camera trails about 0.083 x speed) | impact: The camera drifts 6-25 m behind and the framing changes with speed; the film hit the same trap (about 50 m behind at 78 m/s) | mitigation: Velocity feed-forward or a camera-lag distance cap of 3-6 m; keep lag on rotation only.
- The one-bone-per-part skeleton lacks the bones stride and orientation warping need | impact: Foot sliding at any speed other than the film's 18.5 m/s | mitigation: Add a ground-level root and ik_foot_root, ik_foot_l and ik_foot_r helper bones in the Blender-to-FBX conversion, export root motion, and create jog and walk cycles.
- The film only contains a sprint cycle and transformation clips, with no idle, walk or jog | impact: Slow movement and idle would look wrong, or the robot must always sprint | mitigation: Make extra cycles with the film's procedural gait code (ultra_motion.py with tripo_gait_run.json), or design the robot to auto-sprint and only idle when stopped.
- PCG in headless commandlets: a forum report says WaitForLandscape stalls in PCG commandlets (seen in 5.6) | impact: Python or commandlet content builds hang | mitigation: Place city blocks deterministically from Python, run PCG generation in the editor with timeouts, and keep forest scatter optional.
- Experimental features tempting for looks (Water plugin, Nanite Foliage/Dynamic Wind, Mover, GameplayCameras) | impact: Instability, and APIs that change between versions | mitigation: Use the core alternatives: Single Layer Water planes, Nanite static-mesh trees, Character Movement plus a custom jet pawn, spring arm plus a custom camera manager.
- Disk: about 120 GB free; City Sample PCG and Fab foliage packs are large (size not stated) | impact: The disk fills mid-build | mitigation: Prefer procedural Python content (as the film did). Check the download size before any Fab or City Sample pull and keep test projects minimal.

## Open questions
- World size and theme: an 8 km world with the film's Manhattan-style city (240 m roof start) plus mountains, canyon and coast, or a 16 km world at 2 m per quad for longer flights?
- Top jet speed: keep the film's 75-80 m/s cruise with a boost of about 200 m/s, or does JC want near-supersonic (300 m/s) travel, which needs the 16 km world?
- Keyboard and mouse flight: War Thunder-style mouse aim (recommended) or direct pitch and roll on the mouse?
- Transforming from a standstill: an automatic 2-3 step dash into the hop and fold (keeps 'in stride'), or allow a slow hop-fold?
- Jet to robot at altitude: automatic approach (brake, descend nose-on-path, unfold about 8 m up, land into the roll) as recommended, or allow an immediate unfold and a long fall, which the film has no landing clip for?
- City source: port the film's procedural city (build_city_v6.py) via Python, or download Epic's PCG City Sample (Fab, size unknown, Experimental/Beta systems)?

## Files
- <scratchpad>/wf1/design_research/Plane.cs.txt
- <scratchpad>/wf1/design_research/MouseFlightController.cs.txt
