# Brief: m3_package (the Mac app JC can double-click)

You own the packaging config lines in `Config/DefaultGame.ini` / `DefaultEngine.ini` (packaging sections only), `Build/`, and
`Tools/package/` (your scripts). Read `docs/reference/ue_cpp.md` (the readers' verified BuildCookRun recipe and the ToolsetRegistry
cook trap), `~/SuperHorrorMario` and `~/NuketownFPS` packaging notes (read only; memory notes: Mac archive copies only the bare .app,
the playable one is Saved/StagedBuilds/Mac/<Project>-Mac-Shipping.app; Retina needs NSHighResolutionCapable in
Build/Mac/Resources/Info.Template.plist AND bAllowHighDPIInGameMode=True; Shipping compiles UE_LOG out).

## Do
1. `df` >= 30 GB free before cooking. Config: L_World + L_Test in MapsToCook; `+DirectoriesToAlwaysCook=/Game/RobotJet/Data`;
   `+DirectoriesToNeverCook=(Path="/ToolsetRegistry")`; editor-only plugins TargetAllowList Editor; `bSharedMaterialNativeLibraries=False`;
   GameDefaultMap L_World; MacRuntimeSettings VersionInfo 0.1.0.
2. BuildCookRun Mac Shipping (`-build -cook -stage -package -archive -pak -prereqs`), in the background under the project lock
   (`Tools/ue/ue_lock.py --wait 1800 ...`, gated by memgate `--need 24`), log to `Saved/PackageLogs/`. Poll with short calls.
3. Copy the staged app to `~/RobotJetWorld/Build/RobotJetWorld.app` (ditto), set CFBundleName/CFBundleDisplayName "Robot Jet World",
   CFBundleShortVersionString 0.1.0, Retina keys; re-sign ad hoc (`codesign --force --deep --sign -` with the staged entitlements);
   `codesign --verify --deep --strict` OK.
4. Launch the packaged app once (Shipping: pass `-rjquit=20` if the game mode reads it in Shipping; otherwise quit it by its own PID
   after ~25 s), confirm it reaches the tower roof (a screenshot via `screencapture -l <window id>` or the game's own -rjshots), then
   quit it. Report the app size, cook/package times, and anything missing (maps, sounds, FX) from its log or a short frame check.
5. Delete `Saved/Cooked`, `Saved/StagedBuilds` and the archive folder after copying (disk). Write `Build/README.md` (how to open the
   app: right-click > Open the first time on macOS; version; what is inside).

## Rules
Only your paths + the packaging config lines. Engine/cook runs under the project lock, background, polled. Never pkill. Structured
report.
