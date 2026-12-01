# Robot Jet World — the Mac app

`RobotJetWorld.app` is the packaged game (Unreal Engine 5.9, Shipping build). It does not need Unreal installed.

## Open it
1. **First time:** the app is signed ad hoc, not with an Apple Developer ID, and not notarized, so macOS blocks it once. On
   macOS 15 or newer: double-click it, choose **Done**, then System Settings > Privacy & Security > **Open Anyway**. On macOS 14
   or older: right-click `RobotJetWorld.app` > **Open**, then **Open** again. Or: `xattr -dr com.apple.quarantine RobotJetWorld.app`.
2. After that, double-click it like any app. It starts full screen. The first launch starts as the Lamborghini robot on the
   street; later launches start as the character you played last. **Tab** (pad: **D-pad Up**) switches between the jet robot
   and the Lamborghini robot.
3. Quit: Esc (pause) > Q twice, or Cmd+Q. Controls are in `../HOW_TO_PLAY.md` (H shows or hides the in-game card).

It runs on Apple silicon Macs with macOS 14 or newer. To give it to another Mac it would need Developer ID signing and
notarization (not set up).

## Version
- **0.2.0** (CFBundleShortVersionString; `RJ_VERSION` in `finish_app.sh`; 0.1.0 was the jet-only build), bundle id
  `com.robotjetworld.RobotJetWorld`, name "Robot Jet World". The executable is stripped of its debug map and local symbols.
- Retina: on (NSHighResolutionCapable + `bAllowHighDPIInGameMode=True`).
- Settings and screenshots the game saves go to
  `~/Library/Containers/com.robotjetworld.RobotJetWorld/Data/Library/Application Support/Epic/RobotJetWorld/Saved`
  (the app runs sandboxed, as Unreal stages it).

## What is inside (about 1.2 GB)
- `Contents/MacOS/RobotJetWorld-Mac-Shipping`: the game (arm64, 183 MB).
- `Contents/UE/RobotJetWorld/Content/Paks`: all cooked content, 856 MB (IoStore + pak): the open world `L_World`
  (city, tower, terrain, water, far terrain), the test map `L_Test`, both characters with their clips (the robot / jet and
  the Lamborghini robot / car), the game's sounds (`Audio`; the Lamborghini's engine, tyre, gear-shift, landing and crash
  sounds are not included, see `../THIRD_PARTY_NOTICES.md`), every Niagara effect (`FX`) and the game data (`Data`).
- Not inside: Unreal's editor tools (Python, MCP, toolsets: editor-only), the World Partition HLOD layer assets (editor-only),
  and two unused rock textures nothing references.

## Rebuild it
```
Tools/package/package_mac.sh pkg      # background BuildCookRun under the project lock; poll Saved/PackageLogs/pkg.status
Tools/package/finish_app.sh --clean   # copy to Build/RobotJetWorld.app, name + version + Retina, ad-hoc sign, verify, delete Cooked/Staged/archive
Tools/package/run_app.sh app1         # optional test launch: windowed 1280x720, screenshots every 5 s, quits after 20 game s
```
The first package of the jet-only 0.1.0 build (27 Nov 2026) took 92 s in all (Shipping compile + 60.5 s cook of 1,373 packages + stage, pak and archive); 0.2.0 adds the Lamborghini.
