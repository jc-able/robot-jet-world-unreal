#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "RJCharacter.h"
#include "RJGameMode.generated.h"

/** Game mode + test harness (SPEC 8). Command line:
 *   -rjbot=<scenario>   scripted player (film, street_folds, standstill, blocked_dash, ledge_fold, jet_tour, unfold_low,
 *                       unfold_high, landings, turns, slopes, water, probe_kb, probe_pad, relatch, idle, wall_hit (m3),
 *                       unfold_speed, afterburner (P40), afterburner_unfold (P41)); a bot run never reads the real mouse,
 *                       keyboard or (outside the Slate pad paths) pad (P41)
 *   -rjat=x,y,z,yaw     ad-hoc start / press point (UE m, deg; the whole comma list is read since P41)
 *   -rjspeeds=a,b,c     unfold_speed cases (m/s)
 *   -rjlog=<file>       per-frame CSV (absolute, or relative to Saved/RJTest/)
 *   -rjshots=<dir> -rjshotevery=<s>   screenshots (needs a real RHI)
 *   -rjquit=<s>         quit after s game seconds
 *   -rjspawn=<name>     PlayerStart tag / name to spawn at
 *   -rjmap=<map>        open this map first (e.g. /Game/RobotJet/Maps/L_Test)
 *   -rjtestfloor        placeholder floor + tower + wall even on a real map
 *   -rjspawn=water      start at the L_Test water strip edge (38000, 0, 405) cm when no PlayerStart carries that tag
 *   -rjslatepad         pad-path scenarios (probe_pad, padtest) feed a synthetic controller through FSlateApplication
 *                       (the path a real pad takes: Slate -> viewport -> PlayerInput -> ARJPlayerController), not bot input
 *   scenario padtest    synthetic pad through Slate, one check per step, logged as PADTEST <name> OK|FAIL
 *   -rjchar=<name>      the player's character def at spawn (lambo_phase1b, SPEC_LAMBO 3.10 / 4.5): none or "jet" = today's
 *                       path exactly (no def); "jetdef" = a transient def with ZERO overrides (the jet's config, clips, air
 *                       centroid 400, capsule 160 / 400: the def path's jet test); "car" = /Game/RobotJet/Data/Car/DA_Car;
 *                       a /Game/... object path = that def; "carproxy" = /Game/RobotJet/Data/Car/DA_CarProxy (the C7 proxy car,
 *                       Lambo phase 2). The def's PawnClass is spawned (null = the default pawn class). An unknown name or a
 *                       def that does not load logs an error and spawns the jet
 *   car scenarios       (Lambo phase 2, RJGameModeBotsCar.cpp; RJ_EXTRA="-rjchar=carproxy"): car_launch, car_brake (suite_car.txt); car_steer_probe (model check only)
 *  On /Engine/Maps/Entry the placeholder test layout is always built (2 km floor, 240 m tower with a parapet, a wall). */
UCLASS()
class ROBOTJETWORLD_API ARJGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	ARJGameMode();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual AActor* ChoosePlayerStart_Implementation(AController* Player) override;
	/** Lambo finish (transforms): the scenarios that drive the real pad path through Slate (car_unfold_* and car_fold_run_R) */
	static bool IsCarTfPadScenario(const FString& S);
	/** lambo_phase1b: -rjchar picks the player's def (deferred spawn, the def set before BeginPlay); without it (or "jet",
	 *  "none") the engine's spawn runs unchanged */
	virtual APawn* SpawnDefaultPawnAtTransform_Implementation(AController* NewPlayer, const FTransform& SpawnTransform) override;

	// ---- Lambo finish (world role; SPEC_LAMBO 0.3 A5 / A15 / A19, 3.9; RJGameModeSwitch.cpp): two characters in one session ----
	/** the switch's full-screen dip (0..1, black) the HUD draws over everything (0 outside a switch) */
	float SwitchDipAlpha() const;
	/** the A19 control hint ("D-pad Up / Tab: switch robot - Y / F: transform") is on: HintSeconds at spawn and after each switch */
	bool HintOn() const;
	/** a second character exists (the HUD's JET / CAR badge) */
	bool SwitchAvailable() const { return OtherChar.IsValid(); }
	/** the second pawn warms up behind the spawn fade (the HUD holds the fade) */
	bool IsSwitchWarming() const { return bOtherWarming; }
	/** the car def (DA_Car; loaded once; null without the car content): the switch's numbers */
	class URJTransformerDef* CarDef() const;
	class URJAudioCues* SwitchCues() const;

private:
	FString DecideStartCharacter();
	bool ReadSavedCharacter(FString& Out) const;
	void SaveCharacter(const FString& Ch);
	ARJCharacter* SpawnSecondPawn(bool bCar, const FTransform& At);
	bool WantSecondPawn(ARJCharacter* C) const;
	void TickCharSwitch(ARJCharacter* C, float Dt);
	bool OtherFits(ARJCharacter* From, ARJCharacter* To, FVector& OutAt) const;
	void DoSwap(ARJCharacter* From, ARJCharacter* To, const FVector& At);
	/** the CSV's world columns (after the car model's): hint_on, dip, switch_n, other, other_vis, other_ticks, other_parked, car_card,
	 *  jolt_hit_p, jolt_hit_r, warm */
	FString WorldLogCols(ARJCharacter* C) const;
	TWeakObjectPtr<ARJCharacter> OtherChar;
	/** the switch's camera hand-over: a camera actor at the old robot's last view (the camera manager blends from it) */
	TWeakObjectPtr<class ACameraActor> SwitchCamActor;
	UPROPERTY(Transient) TObjectPtr<URJTransformerDef> CarDefCache;
	bool bCarDefTried = false;
	double SwitchRealT0 = 0.0;   // the real time the swap frame started (the first switch's frame cost, <= 33 ms)
	FString RealSettingsMd5;     // car_first_launch: the real GameUserSettings.ini's hash at BeginPlay
	int32 PrevOtherTicks = -1;   // rule 41: the parked pawn's tick count on the last row
	bool bOtherWarming = false;
	int32 OtherWarmFrames = 0;
	bool bSwitchPending = false, bSwitchSwapped = false;
	float DipT = 0.f, DipLen = 0.2f;
	TWeakObjectPtr<ARJCharacter> SwitchFrom;
	float LastSwitchT = -100.f, HintT0 = -100.f;
	int32 SwitchCount = 0;
	FString StartWhy;
	bool bStartAtStreet = false;    // A19 / a saved car: the car robot starts at DA_Car.StreetStart (no -rjspawn)
	bool bFirstLaunchTest = false;  // -rjfirstlaunch (test only: the first-launch path in a bot run)
	FString SettingsFile;           // -rjsettings=<file> (test only: URJUserSettings::Character is read and written there)
	/** car_switch / car_first_launch bot state */
	int32 SwBotCase = 0;
	float SwBotT = 0.f;
	float DummyUpT = 0.f;   // Lambo finish car_enemies: the dummy's time on its feet (its get-up invulnerability is 1.5 s)
	bool RunBotSwitch(ARJCharacter* C, float Dt, FRJInput& I);
	/** Lambo finish: car_relatch (the pad path; RJGameModeSwitch.cpp) */
	void RunBotRelatch(ARJCharacter* C, float Dt, FRJInput& I);
	/** Lambo finish: car_guns, car_enemies (RJGameModeBotsCar.cpp) */
	void RunBotCarFight(ARJCharacter* C, float Dt, FRJInput& I);
	/** Lambo finish (transforms role, RJGameModeBotsCarTf.cpp; SPEC_LAMBO 4.5): car_fold_run_L / _R, car_fold_stand, car_unfold_15 / _40 /
	 *  _97, car_unfold_air, car_cycle, car_jump, car_slow_roll (-rjchar=car); false = not one of them */
	bool RunBotCarTf(ARJCharacter* C, float Dt, FRJInput& I);
	int32 TfCase = 0;
	float TfT = 0.f, TfV = 0.f, TfThr = 0.f;
	FVector TfP0 = FVector::ZeroVector;
	ARJCharacter* Pawn() const;
	void BuildPlaceholderLevel();
	AActor* SpawnBox(const FVector& Center, const FVector& HalfExtent, FName Profile);
	void LogFrame(ARJCharacter* C, float Dt);
	void Shot(const FString& Tag);
	void Note(const FString& S);
	void RunBot(ARJCharacter* C, float Dt);
	void RunPadTest(ARJCharacter* C, float Dt);
	/** send this frame's pad intent through Slate (sticks / triggers every frame, buttons as edges) */
	void FeedSlatePad(ARJCharacter* C, const FRJInput& I, float Dt);
	bool bSlatePad = false;
	bool bSlateY = false, bSlateView = false;
	int32 SlateYFrames = 0, SlateViewFrames = 0;
	// pad test state
	int32 PadStep = 0, PadPass = 0, PadFail = 0;
	float PadT = 0.f;
	FVector PadP0 = FVector::ZeroVector;
	float PadYaw0 = 0.f, PadV0 = 0.f, PadPitch0 = 0.f;
	bool bPadDid = false;
	// hitch report: the max real frame time around the first fold / ignition / landing of the process
	TMap<FString, float> FirstEventT;
	TMap<FString, float> FirstEventMaxMs;
	TMap<FString, int32> FirstEventN;   // frames measured (m3 brief 10: all skipped -> n/a)
	TArray<float> ExpSweep;   // exposure scenario: fixed EV steps
	// bot helpers
	void SteerAim(ARJCharacter* C, FRJInput& I, float PitchDeg, float YawDeg, float Gain = 6.f) const;
	float EdgeDistance(ARJCharacter* C) const;
	/** m2: a test start by tag (Roof / Street / Forest / Mountain / Canyon / Coast): a PlayerStart with that tag, else
	 *  SourceArt/world/test_starts.json. Ground starts are snapped so the capsule stands on the ground (z = feet + 405). */
	bool FindTestStart(const FString& Tag, FVector& OutLoc, float& OutYaw, bool& bOutAir) const;
	float GroundZ(const FVector& P, float Up = 5000.f, float Down = 200000.f) const;
	/** P41: clear, rollable ground ahead of a ground point along Dir (cm, up to MaxCm): slope steps <= 8 deg per 25 m and no
	 *  blocking hit of the robot capsule swept just above the ground (RJ_RobotPawn profile) */
	float ClearAhead(const FVector& FromGround, const FVector& Dir, float MaxCm) const;
	/** P41 afterburner_unfold: the press point (ground), heading, the run-in from the air start to it (cm), boom time */
	FVector AbuPress = FVector::ZeroVector;
	float AbuYaw = 0.f, AbuBoomT = -1.f;
	bool AbuPressed = false;
	static constexpr float AbuRunIn = 430000.f;
	/** m3 brief 9 (film on L_World): lateral distance (cm, + = right of the travel heading) from the pawn to the middle between
	 *  the facades left and right (RJJet traces, props ignored); false when a side is open */
	bool StreetOffset(ARJCharacter* C, float& OutOff, float& OutWidth) const;
	float StreetLogT = 0.f;
	float StreetYaw = 0.f;
	float StreetOff = 0.f;
	float StreetWidth = 0.f;
	bool bStreetOff = false;
	/** jet bot: hold ~AglM over the terrain ahead and steer toward the most open heading (canyon walls); keeps 120-200 m/s */
	void TerrainFollow(ARJCharacter* C, FRJInput& I, float AglM);
	int32 ShotFrame = -100;   // hitch report skips the frame that took a screenshot and the next one
	FVector BotStart = FVector::ZeroVector;
	float BotYaw = 0.f;

	FString Scenario, LogPath, ShotDir, SpawnName;
	float ShotEvery = 0.f, NextShot = 0.f, QuitAt = -1.f, T = 0.f;
	bool bPlaced = false, bPlaceholder = false;
	/** m3: the bot starts once the character look is ready (render runs; at once without a renderer); -rjquit moves with it */
	bool bBotGo = false;
	bool bWallSeen = false;   // wall_hit scenario
	FVector TowerRoof = FVector(-4000.f, 0.f, 24000.f);
	FVector StreetStart = FVector(-150000.f, 60000.f, 0.f);
	// bot state
	int32 Step = 0, Sub = 0;
	float StepT = 0.f;
	FVector PrevCentroid = FVector::ZeroVector;
	bool bHavePrev = false;
	FString LogBuffer;
	int32 FrameNo = 0;

	// ---- P44 scenario dispatch (Step 0): each returns true when it owns Scenario and has filled I for this frame ----
	// P44-controls (RJGameModeBotsControls.cpp, cpp_controls): corner90_run, reversal_run, start_stop, stick_wiggle, side_hold,
	// analog_bands, jet_standard_turn, jet_release_inverted, jet_release_bank, rt_hold, rt_full, jet_loop_pad, kbm_aim_flick,
	// pad_mouse_noise
	bool RunBotControls(ARJCharacter* C, float Dt, FRJInput& I);
	/** CSV columns bank,jet_scheme,throttle (cpp_controls) */
	FString ControlsLogCols(ARJCharacter* C) const;
	// P44-combat (RJGameModeBotsCombat.cpp, cpp_combat): crash_*, melee_*, blaster_*, aim_mode_walk, jet_guns_*, enemy_*,
	// player_death_respawn, roll_types
	bool RunBotCombat(ARJCharacter* C, float Dt, FRJInput& I);
	/** CSV columns hp,fire,aim,melee_step,target_id,enemies_alive,crash_phase,roll_type (bTail: chest_up,heat,hits,shots,kills) */
	FString CombatLogCols(ARJCharacter* C, bool bTail) const;
	/** P46-cam (RJGameModeBotsCombat.cpp, p46_cam_ai): blaster_aim, blaster_hip, first_minutes */
	bool RunBotP46Cam(ARJCharacter* C, float Dt, FRJInput& I);
	/** Lambo phase 2 (RJGameModeBotsCar.cpp, SPEC_LAMBO 4.5): car_launch, car_brake. Never reads the real mouse or pad; starts the
	 *  car with TestPlaceVehicle; marks its phases in the events column (tokens car_<name>) for Tools/test/rules_car.py */
	bool RunBotCar(ARJCharacter* C, float Dt, FRJInput& I);
	int32 CarCase = 0;
	float CarCaseT = 0.f;
	/** P44-combat: the enemy director (spawned at BeginPlay unless 0 enemies) */
	UPROPERTY(Transient) TObjectPtr<class ARJEnemyDirector> Director;
	void SpawnDirector();
	/** combat scenario state */
	TWeakObjectPtr<ARJCharacter> Dummy;
	int32 CombatCase = 0;
	float CombatT = 0.f;
	float GaFightT = -1.f;   // P46-repair: enemy_ground_assault, the player's fight-back clock
	FVector CombatP0 = FVector::ZeroVector;
};
