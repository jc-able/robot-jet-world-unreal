#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "RJTypes.h"
#include "RJCharacter.generated.h"

class USpringArmComponent; class UCameraComponent; class URJMovement; class URJAnimInstance; class URJClipData;
class URJAudioComponent; class URJFxComponent; class UNiagaraComponent; class URJGameConfig;
class URJTransformerDef; class URJTuning;

UENUM(BlueprintType)
enum class ERJMode : uint8
{
	Robot,      // walking locomotion (idle / walk / run)
	Dash,       // automatic dash into the run band before a fold (Q2 default)
	Fold,       // fold clip: ground phase (walking, speed locked) -> take-off -> air phase (free fall) -> switch_t
	Jet,        // JetFlight
	JetBrake,   // (unused since P40: the unfold starts on the press at any speed; the value stays for the CSV numbering)
	Unfold,     // A_UnfoldFall from the current attitude (falling, gravity ramp)
	Fall,       // robot falling (after the unfold, ledges, jumps)
	Land,       // landing clip (roll / light / heavy / water / stagger)
	// P44-combat (appended; CSV numbering 8 / 9)
	Crash,      // J9: a jet hit a building: impact -> emergency unfold -> face-up fall -> back landing -> lie -> get-up
	Dead,       // J7: 0 HP (burst + explosion), respawn after 3 s (player) / parked (enemy)
	// P44-combat end
	// Lambo phase 1 (appended; CSV numbering 10): the car robot's vehicle form (driving on its wheels); never entered by the jet
	Drive,
};

UENUM(BlueprintType)
enum class ERJLand : uint8 { None, Roll, Light, Heavy, Water, Stagger, Stumble, Back };   // m3: Stumble = fast landing without room (6); P44: Back = crash / knockdown landing on the back (7)

/** One frame of player intent (filled by ARJPlayerController or the test bot). */
USTRUCT(BlueprintType)
struct FRJInput
{
	GENERATED_BODY()
	UPROPERTY() FVector2D Move = FVector2D::ZeroVector;   // x right, y forward (WASD / left stick)
	UPROPERTY() FVector2D Look = FVector2D::ZeroVector;   // degrees this frame (mouse already scaled; pad already rate * dt)
	UPROPERTY() float Boost = 0.f;    // 0..1 (Shift / RT; W in the jet on keyboard)
	UPROPERTY() float Brake = 0.f;    // 0..1 (S in the jet on keyboard / LT)
	UPROPERTY() float Yaw = 0.f;      // -1..1 (Q/E, LB/RB)
	UPROPERTY() float Roll = 0.f;     // -1..1 (A/D in the jet on keyboard)
	UPROPERTY() bool bWalk = false;   // Ctrl / Alt (pad: stick < 0.5)
	UPROPERTY() bool bFreeLook = false;
	UPROPERTY() bool bPad = false;    // the last input came from the pad
	// edges (true for one frame)
	UPROPERTY() bool bTransform = false;
	UPROPERTY() bool bJump = false;
	UPROPERTY() bool bReset = false;
	// P44-combat: combat input (SPEC v3 5.1; the controller maps the buttons, cpp_controls)
	UPROPERTY() float Fire = 0.f;     // 0..1 (LMB / RT on foot; LMB / pad X in the jet = guns)
	UPROPERTY() bool bAim = false;    // RMB / LT held (on foot: over-the-shoulder aim)
	UPROPERTY() bool bMeleeEdge = false;      // edge: V / MMB / pad X on foot (punch; up to 3 = combo)
	UPROPERTY() bool bMissileEdge = false;    // edge: RMB tap / pad B in the jet (phase 2)
	UPROPERTY() bool bEnemiesToggleEdge = false;   // edge: N / d-pad down (enemies on/off, playtest)
	/** Lambo phase 1: edge for the character switch (SPEC_LAMBO 3.4: Tab / d-pad up, on foot only). Inert: nothing sets or
	 *  reads it yet (kept / cleared with the other edges) */
	UPROPERTY() bool bSwitchCharEdge = false;
	/** edges stay pending until the pawn has read them (OR the old ones in) */
	void KeepEdges(const FRJInput& Old)
	{
		bTransform |= Old.bTransform; bJump |= Old.bJump; bReset |= Old.bReset;
		bMeleeEdge |= Old.bMeleeEdge; bMissileEdge |= Old.bMissileEdge; bEnemiesToggleEdge |= Old.bEnemiesToggleEdge;
		bSwitchCharEdge |= Old.bSwitchCharEdge;
	}
	void ClearEdges() { bTransform = bJump = bReset = bMeleeEdge = bMissileEdge = bEnemiesToggleEdge = bSwitchCharEdge = false; }
	// P44-combat end
	// P44-controls: held (pad A / Shift in the jet): the afterburner at once (RT lights it only above AfterburnerTrigger held
	// AfterburnerHold s; Boost is the analog throttle in the jet: 0 = cruise .. ThrottleMaxStick = JetMaxSpeed)
	UPROPERTY() bool bAfterburnerHeld = false;
	// P44-controls end
};

/** Clip clock on the game thread (SPEC 3: visibility, NoseBend and events use the pose's own clip time). */
struct FRJClipClock
{
	URJClipData* Clip = nullptr;
	float T = 0.f;
	float PrevT = 0.f;
	float Rate = 1.f;
	bool bLoop = false;
	bool bWrapped = false;
	bool bFinished = false;
	void Start(URJClipData* C, float At, float InRate, bool bInLoop);
	/** T += Dt * Rate; PrevT stays at the last consumed time (events/visibility read (PrevT, T]) */
	void Advance(float Dt);
	void Consume() { PrevT = T; bWrapped = false; }
	float Length() const;
};

UCLASS()
class ROBOTJETWORLD_API ARJCharacter : public ACharacter
{
	GENERATED_BODY()
public:
	ARJCharacter(const FObjectInitializer& OI);
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual void Landed(const FHitResult& Hit) override;
	virtual void OnMovementModeChanged(EMovementMode PrevMode, uint8 PrevCustomMode) override;

	// ---- SPEC 3 component tree: Capsule -> MeshPivot -> Robot43 (leader = ACharacter::Mesh) -> 4 followers ----
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<USceneComponent> MeshPivot;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<USkeletalMeshComponent> Stage41;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<USkeletalMeshComponent> Stage42;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<USkeletalMeshComponent> Stage34;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<USkeletalMeshComponent> Jet32;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<USpringArmComponent> Boom;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<UCameraComponent> Cam;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<URJAudioComponent> Audio;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<URJFxComponent> Fx;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<class UPointLightComponent> FillLight;
	USkeletalMeshComponent* GetRobot43() const { return GetMesh(); }

	// ---- API (bot, HUD, logs) ----
	UFUNCTION(BlueprintCallable, Category = "RJ") void PressTransform();
	/** a press now would pick a dive fold (edge rule) - for the test bot */
	bool WouldDive() const;
	UFUNCTION(BlueprintPure, Category = "RJ") ERJMode GetMode() const { return Mode; }
	UFUNCTION(BlueprintPure, Category = "RJ") float GetSpeed() const { return GetVelocity().Size(); }
	/** edges (transform / jump / reset) stay pending until the pawn has read them */
	void SetBotInput(const FRJInput& NewIn)
	{
		const FRJInput Old = BotInput;
		BotInput = NewIn; BotInput.KeepEdges(Old); bBotDriven = true;
	}
	void SetPlayerInput(const FRJInput& NewIn)
	{
		if (bBotDriven) return;
		const FRJInput Old = PlayerInput;
		PlayerInput = NewIn; PlayerInput.KeepEdges(Old);
	}
	void ResetToSpawn();
	void SetSpawn(const FVector& Loc, float Yaw) { SpawnLoc = Loc; SpawnYaw = Yaw; }
	/** teleport + state for test scenarios: robot standing / running, or jet flying at a speed */
	void TestPlaceRobot(const FVector& Loc, float Yaw, float Speed);
	void TestPlaceJet(const FVector& Loc, float Yaw, float Speed, float PitchDeg = 0.f);

	// readouts
	const FRJInput& GetInput() const { return In; }
	URJMovement* RJMove() const;
	URJAnimInstance* RJAnim() const;
	FString ClipName() const;
	float ClipTime() const { return Clock.T; }
	int32 StageMask() const { return VisibleMask; }
	FVector CentroidWorld() const;
	float AGL() const { return LastAGL; }
	FRotator WorldAttitude() const;
	FVector AimDirection() const { return Aim; }
	bool IsTransformPending() const { return bFoldPending || bReverseQueued; }
	float PipTime() const { return PipT; }
	bool ShowControls() const { return bShowControls; }
	void ToggleControls() { bShowControls = !bShowControls; }
	bool IsBoundaryCue() const { return bBoundaryCue; }
	ERJLand GetLandKind() const { return LandKind; }
	/** P40: the afterburner stage is lit (boost held in the jet) */
	bool IsAfterburner() const { return bAfterburner; }
	/** P40: rolls so far in this landing's roll chain (0 = the first roll) and the roll's current speed (cm/s) */
	int32 GetRollCount() const { return RollCount; }
	float GetRollSpeed() const { return RollSpeed; }
	FRotator TorsoLocalRot() const;
	/** m3 brief 4: the character's textures are fully streamed and its materials compiled (the spawn fade holds until then,
	 *  at most LookWaitMax s); always true without a renderer */
	bool IsLookReady();
	float LookReadyAt = -1.f;
	/** camera (boom) world yaw / pitch actually applied this frame, velocity yaw (logs: drone-follow checks) */
	/** Lambo phase 2A2: a vehicle form's camera (TickVehicleCamera) reports where it is (leaf cone, robot-rig lag pivot) */
	void SetLookCamAt(const FVector& CamAt, const FVector& LagPivot);
	float CameraYaw() const;
	float CameraPitch() const;
	float VisibleLean() const { return LeanRoll; }
	float RealFrameMs = 0.f;
	/** test hook: fixed exposure (EV100) instead of the clamped auto exposure; NaN = off */
	float TestFixedEV = NAN;  // wall-clock time of the last frame (hitch checks; -FPS=60 fixes dt, not the real time)
	bool IsMoveLatched() const { return bMoveLatched; }
	FString LastEventNames;   // events fired this frame (log)
	bool bTeleportLog = false; // m4: a test placement / reset happened since the last log row (check_rules skips those frames)
	FString LastCueNames;     // cue keys played this frame (log)
	FString LastCueDb;        // P41: "key@dB" per cue trigger this frame (log column cue_db)
	int32 TransformCount = 0;
	float FrameTime = 0.f;
	float ModeTime = 0.f;
	float EntrySpeedH = 0.f;  // fold entry speed (rule 1) / touchdown speed (rule 3)
	float PressPitch = 0.f;   // nose pitch at the unfold press (rule 2)
	bool bPlayerPitchInput = false;

	// placeholders when DA_GameConfig is missing (logic runs headless with real timings from the spec)
	UPROPERTY(Transient) TMap<FName, TObjectPtr<URJClipData>> Clips;
	URJClipData* ClipFor(FName Role) const;

	// ---- P44-combat (cpp_combat: combat, enemies, crash, roll types; SPEC v3 5-9) ----
	friend class URJCombatComponent;
	friend class ARJEnemyController;
	friend class ARJEnemy;
	friend class ARJMissile;
	/** health, blaster, melee, jet guns, aim, hitbox (RJCombatComponent.h) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components") TObjectPtr<class URJCombatComponent> Combat;
	/** 0 = the player's side, 1 = enemies (no friendly fire) */
	uint8 Team = 0;
	/** an AI-driven character (ARJEnemy): no camera / exposure / fill lights / look residency / spawn pre-warm, reduced loops,
	 *  3D boom, no CSV row unless -rjlogenemy */
	bool bAI = false;
	bool IsAI() const { return bAI; }
	/** J9: a steep jet hit on a building / terrain: impact -> emergency unfold -> face-up fall -> back landing -> lie -> get-up.
	 *  Lambo finish (A17, world role): LaunchOverride = the car's crash launch (the jet's impact law + the dig-in vz, already computed by
	 *  URJMovement::CarCrashLaunch) used as the crash velocity instead of the jet law from VelIn; null on every jet path */
	void BeginCrash(const FVector& WallN, const FVector& Point, const FVector& VelIn, const FVector* LaunchOverride = nullptr);
	/** J5 5.4: knocked down (enemy 3rd punch, missile >= 40 on a robot): A_KnockBack -> back landing -> lie -> get-up */
	void BeginKnockdown(const FVector& FromDir);
	/** Lambo 2B repair 3 (lead D54): rammed by the car: the knockdown (BeginKnockdown) with the body thrown at Launch (cm/s), its first
	 *  LeadDt of flight taken at once (the car moves on in the same frame order); again while it is down = a re-launch. Returns 1 when
	 *  the body is knocked (down), 0 when it could not be (another mode). Never called on the jet's paths */
	int32 CarRamKnock(const FVector& Launch, const FVector& FromDir, float LeadDt);
	/** J7: 0 HP: explosion + parts burst; the player respawns after RespawnDelay, an enemy is parked for its director */
	void Die();
	/** put a dead / parked character back (full HP, robot standing or jet flying) */
	void Revive(const FVector& Loc, float Yaw, bool bJet, float JetSpeed = 9000.f);
	bool IsDead() const { return Mode == ERJMode::Dead; }
	/** crash / knockdown / dead: invulnerable, input locked */
	bool IsDowned() const { return Mode == ERJMode::Crash || Mode == ERJMode::Dead; }
	/** CSV crash_phase: 0 none, 1 impact, 2 unfold, 3 fall, 4 land, 5 lie, 6 getup (7 knock = A_KnockBack stagger) */
	int32 GetCrashPhase() const { return CrashPhase; }
	/** CSV roll_type: 0 none, 1 R1 right-shoulder (film), 2 R2 left-shoulder mirror, 3 R3 forward tuck */
	int32 GetRollType() const { return Mode == ERJMode::Land && LandKind == ERJLand::Roll ? RollType : 0; }
	/** world Z of the chest's forward direction (TORSO rotation applied to the mesh forward; 1 = face-up) - rule 21 */
	float GetChestUp() const;
	/** enemies: the MouseFlight aim (In.bPad = false) points at this world point; the camera yaw for camera-relative moves */
	void SetAimTarget(const FVector& WorldPoint);
	void SetBotCamYaw(float Yaw) { CamRot.Yaw = Yaw; MoveLatchYaw = Yaw; }
	float GetBotCamYaw() const { return CamRot.Yaw; }
	/** last ground point where the player stood >= 2 s with no enemy within 500 m (respawn) */
	FVector LastSafeGround = FVector::ZeroVector;
	float LastSafeYaw = 0.f;
	bool bHaveSafeGround = false;
	/** seeded per character (-rjseed): roll variation, AI */
	FRandomStream Rng;
	/** J8: the roll types available (1 = R1 always; 2 / 3 when DA_GameConfig has land_roll_mirror / land_roll_tuck) */
	URJClipData* RollClipFor(int32 Type) const;
	/** the pose's current clip and the anim instance (combat component, enemies) */
	const FRJClipClock& GetClock() const { return Clock; }
	FQuat GetJetAttitude() const { return Att; }
	float GetWorldTime() const { return WorldTime; }
	void PlayCueKey(FName Key, float Vol = 1.f);
	void KickCamera(float Pitch, float Down, float Rumble) { Kick(Pitch, Down, Rumble); }
	/** a body kick (deg/s pitch, roll, cm/s z) for hit reactions */
	void HitKick(float PitchVel, float RollVel, float ZVel) { BodyKick(PitchVel, RollVel, ZVel); }
	/** time dilation on this actor for Dur real-ish seconds (hit stop) */
	void HitStop(float Dur);
	/** melee: the robot turns toward this yaw at FacingMaxRateDeg and lunges at Speed (cm/s) along Dir for this frame */
	void MeleeDrive(const FVector& Dir, float Speed, float FaceYaw);
	/** a missile hit on the jet: an attitude jolt of about Deg (never a forced transform) */
	void JetJolt(float Deg);
	bool bMeleeDrive = false;
	// ---- P44-combat end ----

	// ---- P44-controls (cpp_controls: SPEC v3 1, 2, 4) ----
	/** jet pad scheme: 0 = Standard (stick = turn, auto bank, wings level on release), 1 = Expert (the old roll-rate mapping).
	 *  The user setting (RJUserSettings JetScheme), -rjjetscheme=standard|expert, or this override (>= 0, test bots) */
	int32 JetSchemeOverride = -1;
	int32 GetJetScheme() const;
	/** on-foot camera follow: 0 = Lazy, 1 = Off (user setting OnFootCameraFollow, -rjcamfollow=lazy|off, or this override) */
	int32 CamFollowOverride = -1;
	int32 GetCamFollow() const;
	/** CSV bank (deg, + = right wing down; atan2 of the right / up axes' world Z) and throttle (the jet's commanded target:
	 *  0 = cruise .. 1 = JetMaxSpeed, 2 = afterburner; -1 = brake) */
	float GetJetBank() const { return JetBankDeg; }
	float GetThrottle() const { return ThrottleNow; }
	/** a reversal pivot at speed is running (Normal scheme) */
	bool IsRunPivot() const;
	// ---- P44-controls end ----

	// ---- P46-cam (p46_cam_ai: RJCharacterCamera.cpp): shoulder aim / hip-fire camera, melee two-shot framing, bot camera
	// aim, the rule 25 / 26 screen probes ----
	/** bots: turn the view like a mouse would (CamRot); the stick keeps mapping through the live camera yaw */
	void SetBotCamRot(float Yaw, float Pitch) { CamRot.Yaw = FRotator::NormalizeAxis(Yaw); CamRot.Pitch = FMath::Clamp(Pitch, -70.f, 15.f); }
	FRotator GetBotCamRot() const { return CamRot; }
	/** P46-repair: the yaw the stick is read in (the view's yaw while the melee two-shot is on: input stays screen-relative) */
	float InputYaw() const;
	float ViewYawNow = 0.f;   // the camera arm's yaw as shown (TickCamera)
	/** this frame's camera (world location, rotation, horizontal FOV deg) as TickCamera placed it (probes, bots) */
	FVector P46CamLoc = FVector::ZeroVector;
	FQuat P46CamQ = FQuat::Identity;
	float P46CamFov = 69.f;
	/** a character's projected bone box from this frame's camera: x / y in units of the half width / half height (centre = 0,
	 *  +y = up); false when the character is behind the camera */
	bool P46ScreenBox(const ARJCharacter* Who, FBox2D& Out) const;
	float P46Aspect() const;
	/** 0..1 eased: aim (RMB / LT) over-the-right-shoulder view, hip-fire shoulder offset, melee two-shot */
	float AimCamA = 0.f, HipCamA = 0.f, MeleeFrameA = 0.f;
	float HipShotT = -10.f, AimHeldT = 0.f;
	/** melee two-shot: the punched target (kept through its knockdown), the latched side, the smoothed view */
	TWeakObjectPtr<ARJCharacter> MeleeCamTgt;
	float MeleeLieT = 0.f, MeleeDeadT = 0.f, MeleeHoldLeft = 0.f, MeleeViewYaw = 0.f, MeleeViewLen = 0.f;
	FVector MeleeViewPivot = FVector::ZeroVector;
	bool bMeleeViewInit = false;
	float CamFovBase = 69.f;          // the rig's FOV before the aim view narrows it
	// ---- P46-cam end ----

	// ---- Lambo phase 1 (SPEC_LAMBO 3.10): character-agnostic seams. Each returns the jet's value when Def is null ----
	/** the character definition (null = the jet robot: today's code and numbers, bit for bit). Set before BeginPlay. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RJ") TObjectPtr<URJTransformerDef> Def;
	/** per-pawn tuning: the def's copy of the URJTuning CDO with its overrides; the CDO itself without a def (the jet, enemies) */
	const URJTuning& Tu() const;
	/** the air centroid above the root = the capsule centre in the air (jet 400 cm) */
	float AirZ() const;
	/** the robot capsule's half height / radius (jet 400 / 160 cm) */
	float CapsuleHalf() const;
	float CapsuleRadius() const;
	/** a ground test start: the capsule centre this far above the ground (jet 405 cm) */
	float GroundStartZ() const { return CapsuleHalf() + 5.f; }
	/** the sidecar centroid's Y in UE mesh space (the jet's sidecars: negated; a def with bSidecarYIsUE: as it is). Double, like
	 *  FVector's components (a float round trip would change the jet's values) */
	double SidecarY(double Y) const;
	/** in vehicle form: the jet (Jet) or the car (Drive) */
	bool IsVehicleForm() const { return Mode == ERJMode::Jet || Mode == ERJMode::Drive; }
	/** test placement in vehicle form (the jet: TestPlaceJet level at Speed) */
	virtual void TestPlaceVehicle(const FVector& Loc, float Yaw, float Speed) { TestPlaceJet(Loc, Yaw, Speed, 0.f); }
	/** CSV columns appended after `kills` (SPEC_LAMBO 4.2; the jet: char=jet and neutral values) */
	static const TCHAR* VehicleLogHeader();
	virtual FString VehicleLogCols() const;
	// ---- Lambo phase 1 end ----

	// ---- Lambo finish (world role; SPEC_LAMBO A5 / A9 / A15, 3.9): the character switch, the parked pawn, the hit jolt. Called only by
	// the game mode's switch code and the car's combat: the jet's paths never call them (rule J) ----
	/** the parked second pawn (A5, 3.9): hidden, no collision, MOVE_None, the actor and its components not ticking, its loops stopped
	 *  and its scheduled cue layers dropped, its look lights off (no double fill, 5.3) and no MPC_RJLook writes (TickExposure does not
	 *  run while the actor does not tick). false = back to play (the caller places it: PlaceForSwitch) */
	void SetParked(bool bPark);
	bool IsParked() const { return bParked; }
	/** the load warm-up of the second pawn (A5): every stage visible, no collision, no tick (its textures stream and its materials
	 *  compile behind the spawn fade); SetParked(true) ends it */
	void SetWarmup();
	/** the switch's hand-over (A5, 3.9): on the ground with the capsule centre at Loc, facing Yaw, moving at VelH (horizontal, cm/s; the
	 *  caller clamps it to this robot's run speed), the camera at CamRotIn; Robot mode with the locomotion snapped to the speed */
	virtual void PlaceForSwitch(const FVector& Loc, float Yaw, const FVector& VelH, const FRotator& CamRotIn);
	/** a switch may start now: on foot on the ground (Robot, or Land in locomotion), not knocked down, crashing or dead; else false and
	 *  Why = the reason (the CSV token) */
	bool CanSwitchNow(FString& Why) const;
	/** world time of the last change into or out of a transform mode (Dash, Fold, Jet, JetBrake, Unfold, Drive): the A15 switch cooldown */
	float LastTransformT = -100.f;
	/** actor ticks so far (rule 41: a parked pawn never ticks) */
	int32 TickCount = 0;
	/** A9: a hit landed on this character (the combat component, after the damage): the car jolts MeshPivot in Drive; the jet: nothing */
	virtual void OnHitTaken(const FVector& FromDir) {}
	/** the input the next tick will read (the switch hands the bot's / player's pending input to the other pawn) */
	const FRJInput& PendingInput() const { return bBotDriven ? BotInput : PlayerInput; }
	bool IsBotDriven() const { return bBotDriven; }
	FRotator GetCamRot() const { return CamRot; }
	/** the A5 hint and the A19 car card are drawn by the HUD from the game mode's clock; this pawn's first fold of the session (car) */
	float FirstFoldT = -1.f;
	/** the switch: this pawn's frame clock continues the other's (its first real_ms after an unpark is the swap frame's, not the
	 *  time since it was parked) */
	void InheritFrameClock(const ARJCharacter* From) { if (From) LastRealTime = From->LastRealTime; }
	/** an event token for this pawn's NEXT CSV row (raised outside its tick, e.g. by the game mode's switch) */
	void NoteNextRow(const FString& Tok) { PendingEventNames += Tok + TEXT(" "); }

protected:
	// ---- core ----
	void LoadConfig();
	void MakePlaceholderClips();
	void GatherInput(float Dt);
	void ReLatch();
	/** world-space move direction (x right / y forward of the LATCHED camera yaw; SPEC 2.6 drone follow) */
	FVector MoveWorld() const;
	void UpdateMoveLatch(float Dt);
	/** walk clip phase that keeps its footfalls on the run's (phase_walk = phase_run - WalkPhaseOffset) */
	float WalkPhase() const;
	void SetMode(ERJMode M);
	void TickModes(float Dt);
	void TickRobot(float Dt, bool bAllowTransform);
	void TickLocomotionAnim(float Dt);
	void TickDash(float Dt);
	void TickFold(float Dt);
	void TickJet(float Dt);
	/** lambo_ingame_v0: virtual so the car can run its ground unfold in the Unfold mode (the base = the jet's air unfold, unchanged) */
	virtual void TickUnfold(float Dt);
	void TickFall(float Dt);
	void TickLand(float Dt);
	void TickJetAttitude(float Dt, bool bSteer);
	void TickPose(float Dt);
	void TickVisibility();
	void TickEvents();
	void TickLoops(float Dt);
	void TickCamera(float Dt);
	void TickExposure();

	// ---- transforms ----
	void RequestFold();
	bool ChooseFold(URJClipData*& OutClip, float& OutEntryT, float& OutWait) const;
	bool DiveAllowed(URJClipData* C, float EntryT, float Wait = 0.f) const;
	void StartFold(URJClipData* C, float EntryT, bool bInAir);
	void FoldTakeoff();
	void SwitchToJet();
	// ---- Lambo phase 1 virtual hooks (the base = the jet's code) ----
	/** at the fold's switch_t (and a fold without a clip): the jet = SwitchToJet */
	virtual void SwitchToVehicle() { SwitchToJet(); }
	/** the vehicle mode's tick (TickModes: Jet and Drive): the jet = TickJet in Jet mode, nothing in Drive */
	virtual void TickVehicle(float Dt);
	/** the vehicle form's engine loops: true = handled here (the base TickLoops then keeps every jet loop silent); the jet:
	 *  false (its loops stay in TickLoops, bit for bit) */
	virtual bool TickVehicleLoops(float Dt) { return false; }
	/** the vehicle form's camera: true = handled here (TickCamera returns at once); the jet: false */
	virtual bool TickVehicleCamera(float Dt) { return false; }
	/** the ground fold's clip rate at horizontal speed V (TickFold; SPEC_LAMBO 3.6 item 2) */
	virtual float FoldGroundRate(const URJClipData* C, float V) const;
	/** a standing / blocked-dash hop-fold is allowed (the jet: true; the car folds only in stride) */
	virtual bool CanHopFold() const { return true; }
	/** the clip time an air fold starts at (the jet: the take-off point, max(TakeoffTime, 0)) */
	virtual float AirFoldEntry(const URJClipData* C) const;
	/** lambo_phase1b (SPEC_LAMBO 3.10 C5, 3.7): the vehicle form unfolds on the ground (the car rolling -> A_UnfoldRun into the
	 *  run) instead of into the fall; the jet: false (StartUnfold's air path, bit for bit) */
	virtual bool UnfoldOnGround() const { return false; }
	/** the ground unfold's start, called by StartUnfold when UnfoldOnGround(): true = started; false = not handled (StartUnfold
	 *  then runs the air unfold). The base never starts one */
	virtual bool StartGroundUnfold() { return false; }
	// ---- Lambo finish (transforms role, wave 2): seams the jet answers with today's behaviour (rule J) ----
	/** a fold press refused before it starts (the car: a floor steeper than its FoldMaxSlopeDeg, 3.6 item 7): true = refused, Why = the
	 *  reason; the jet: false (RequestFold unchanged) */
	virtual bool FoldDeniedHere(FString& Why) const { return false; }
	/** a fold the character cannot do (the blocked dash of a character that cannot hop-fold, a refused press): the deny cue (3.6 item 5);
	 *  the jet never gets here (it hop-folds) */
	virtual void OnFoldDenied(const TCHAR* Why) {}
	/** TickFall's clip timing literals (hold, loop when >= 0.7 s remain, the reach back under 0.4 s) are the jet's seconds: x this for a
	 *  smaller robot (Froude time f = sqrt(AirZ / 400); the jet 1.0 exactly) */
	float FallTimeScale() const;
	/** BeginLanding's blend into A_LandRoll from the clip shown before it (the jet: 0.10 s from A_UnfoldFall, else a cut; the car adds its
	 *  ground unfold's foot strike into the roll chain) */
	virtual float LandRollBlendFrom(const URJClipData* PrevC) const;
	/** the crash's limb dynamics ease in over this (s; the jet 0.25: CrashP47Air) */
	virtual float CrashLimbEaseTime() const { return 0.25f; }
	/** the crash's limb dynamics start on each limb's trailing direction (eased in from the clip's pose) instead of the posed limb's (the
	 *  jet: false, they swing from the pose) */
	virtual bool CrashLimbStartTrailing() const { return false; }
	bool bCrashLimbToTau = false;
	/** Lambo finish (transforms T3 b): CrashP47Air's head turn (deg/s; the jet: URJTuning CrashHeadMaxDeg) and whether the head turns
	 *  about the BACK axis (it stays across the back: a target on the far side of the back is reached through the side; the jet: the
	 *  shortest arc, which never leaves the plane of a head and a target on opposite sides of a back in that plane) */
	virtual float CrashHeadTurnMaxDeg() const;
	virtual bool CrashHeadAboutBack() const { return false; }
	/** Lambo finish (transforms T3 b): the back's align window counts down the touchdown time WITH gravity, also while the body still
	 *  rises (the jet: height / sink speed, only when sinking > 1 m/s) */
	virtual bool CrashBallisticAlign() const { return false; }
	/** Lambo finish (transforms T1): the acceleration lean's pitch (LeanPitch) turns the body about its posed centroid instead of the
	 *  root, so a start does not surge the centroid (the jet: about the root, unchanged); the kicks and the turn roll stay about the root */
	virtual bool LeanPitchAboutCentroid() const { return false; }
	/** Lambo finish (transforms, rule 24): TickFootLock engages a walk / run foot's lock this many frames before the clip's foot-flat
	 *  begins (the jet: 1, the frame the shown pose lags the clock) */
	virtual float FootLockAheadFrames() const { return 1.f; }
	/** the body offset of that pivot (mesh space; zero for the jet): PosedCentroidLocal computes it from the centroid it returns, TickPose
	 *  hands it to the pose input */
	mutable FVector LeanPivotOff = FVector::ZeroVector;
	FVector LeanPivotOffAt(const FVector& Pc) const;
	/** the URJTuning copy owned by this pawn (null = the CDO) */
	UPROPERTY(Transient) TObjectPtr<URJTuning> TuningOwned;
	/** a def is set: per-pawn tuning, then the constructor-time body numbers again (capsule, mesh offset, boom, movement) */
	void ApplyDef();
	/** the visible centroid of clip C at T in UE mesh space (air / missing centroid = AirZ()) */
	FVector ClipCentroid(const URJClipData* C, float T) const;
	// ---- Lambo phase 1 end ----
	void RequestUnfold();
	void StartUnfold();
	void EnterFall(bool bFromUnfold);
	void BeginLanding(const FVector& ImpactVel);
	/** landing branch by vertical speed first (m2 brief 2) */
	ERJLand ClassifyLanding(float Vz, float Vh, bool bRollPossible) const;
	void HandleAirWallHit();
	// ---- P40: the roll carries the friction; afterburner + sonic boom ----
	float RollSpeed = 0.f;            // the roll's horizontal speed (cm/s): held to the first roll contact, then friction
	bool bRollFriction = false;       // touchdown faster than RollChainSpeed: friction + roll chain
	bool bRollContact = false;        // the first roll contact (hand plant) has happened
	int32 RollCount = 0;              // repeats of the shoulder roll so far
	float RollContactT = 0.417f;      // A_LandRoll hand_plant (clip s)
	float RepeatRollT0 = -1.f;        // clip time the repeated roll's `roll` cue layers are scheduled from (-1 = none)
	bool bRollJumpFrame = false;      // the frame of a roll-chain jump (layers up to now play at once)
	float NextScrapeT = 0.f;
	bool bAfterburner = false;
	float AbVol = 0.f;
	float JetIdleVol = 0.f;           // P41: jet_idle loop volume (eased)
	float LastAbCueT = -100.f;        // P41: afterburner_ignite retrigger guard (rules.afterburner.retrigger_s)
	/** P41 roll-chain mix (cues.json rules.roll_chain): dB on the first roll (speed_db) and on a repeat (repeat_speed_db with
	 *  the `roll_repeat` cue, else the fallback dB) */
	float RollFirstDb() const;
	float RollRepeatDb(bool bOwnCue) const;
	bool bSonicArmed = true;
	float PrevJetSpeed = 0.f;
	float BoomShakeT0 = -10.f;
	void SonicBoom();
	UPROPERTY(Transient) TObjectPtr<class UNiagaraSystem> VaporConeSys;
	float TumbleRoll = 0.f, TumbleRollV = 0.f, TumblePitch = 0.f, TumblePitchV = 0.f;
	float LastDustScale = 0.f;
	float DustPullT0 = -10.f, DustPullAmt = 0.f;
	bool bFastFollow = false;
	float LastCapZ = 0.f;
	bool bWasOnGround = false;
	bool RollPathClear(FVector& InOutDir, float Speed) const;
	void EndLandingToRobot(float Lead = 0.f);
	/** light / heavy / water / stagger end: straight into idle when standing (no walk frame in between), else walk/run */
	void EndLandingInPlace();
	// ---- m3 polish ----
	/** brief 2: a robot running into a wall on the ground: stagger (body kick + absorb), sparks, wall_hit, bounce / slide */
	void HandleGroundWallHit();
	/** brief 2: input pushing into a wall the robot touches slides along it (or stands when head-on): never pressed into it */
	void FilterWallInput();
	/** body kick spring (deg/s pitch + = forward, deg/s roll + = right, cm/s z) on top of the lean */
	/** the impulse is fed in over BodyKickRamp s (no instant velocity step of the visible centroid: SPEC rule 8) */
	void BodyKick(float PitchVel, float RollVel, float ZVel) { KickDrive += FVector(PitchVel, RollVel, ZVel); KickDriveLeft = BodyKickRamp; }
	FVector KickDrive = FVector::ZeroVector;
	float KickDriveLeft = 0.f;
	static constexpr float BodyKickRamp = 0.1f;
	float BodyKickP = 0.f, BodyKickPV = 0.f, BodyKickR = 0.f, BodyKickRV = 0.f, BodyKickZ = 0.f, BodyKickZV = 0.f;
	/** m4: facing turned toward TargetYaw at FacingMaxRateDeg (never a step) */
	float TurnFacing(float TargetYaw, float Dt) const;
	/** m4: facing in the air (fall / unfold): the travel heading, rate limited; after an air wall hit a backward drift keeps
	 *  the body facing the wall */
	float AirFacingYaw(float Dt) const;
	bool bAirWallHold = false;   // an air wall hit since the last take-off / landing
	bool bHoldFacing = false;    // a landing that keeps the facing against its drift (TickRobot leaves the yaw alone)
	float BlockedT = 0.f; FVector BlockedDir = FVector::ZeroVector;   // m4: blocked on foot (stand until the input turns away)
	bool bWallStagger = false;
	float StaggerYaw = 0.f;
	FVector StaggerWallN = FVector::ZeroVector;
	float WallMemoryUntil = -1.f;   // after a stagger the input filter looks further (no second bump into the same wall)
	/** landing that plays the walk/run locomotion (light landing at speed: run in phase with a dip; stumble) */
	bool bLandLoco = false;
	/** touchdown cue / event of a locomotion landing (no clip event): played in the next pawn tick */
	FName PendingLandCue;
	/** P45: events / cues raised outside the actor tick (CharacterMovement's Landed -> CrashTouchdown) would be wiped by the next
	 *  tick's reset before any CSV row saw them: they are carried into the next tick's frame strings */
	bool bInActorTick = false;
	FString PendingEventNames, PendingCueNames, PendingCueDb;
	float StumbleV0 = 0.f;
	bool LocoPose() const { return Mode == ERJMode::Robot || Mode == ERJMode::Dash || (Mode == ERJMode::Land && bLandLoco); }
	/** brief 6: lateral acceleration of the ACTUAL horizontal velocity (cm/s^2, + = turning right), drives the visible lean */
	float ActualLatAccel = 0.f;
	FVector PrevVelH = FVector::ZeroVector;
	/** brief 3: spawn pre-warm effects (hidden, released after a few frames) */
	void TickPreWarm();
	/** brief 4: force the character textures resident, collect the materials to watch */
	void InitLookResidency();
	TArray<TWeakObjectPtr<class UTexture>> LookTextures;
	TArray<TWeakObjectPtr<class UMaterialInterface>> LookMaterials;
	bool bLookReady = false;
	double LookStartReal = 0.0;

	// ---- anim helpers ----
	void PlayClip(URJClipData* C, float At, float Rate, bool bLoop, float Blend);
	void FireEvent(const struct FRJClipEvent& E, URJClipData* C);
	FName CueForEvent(const struct FRJClipEvent& E, URJClipData* C) const;
	ERJSurface SurfaceAt(const FVector& Loc) const;
	float CentroidAboveRoot() const;
	void Kick(float Pitch, float Down, float Rumble);

	// ---- state ----
	ERJMode Mode = ERJMode::Robot;
	ERJLand LandKind = ERJLand::None;
	FRJInput In, PlayerInput, BotInput, PrevRaw;
	bool bBotDriven = false;
	bool bSkipLoco = false;           // landing clips own the pose while TickRobot drives the movement
	bool bLatchMoveX = false, bLatchMoveY = false, bLatchYaw = false, bLatchRoll = false;
	FRJClipClock Clock;               // the pose's own clip (target)
	bool bClockFresh = false;         // started inside the movement tick (landing): skip this frame's Advance
	/** P45: this tick's clip clock update (TickModes) is done: a crossfade started after it copies an already advanced clock into
	 *  PrevClock, which TickPose then must not advance again (the out-going clip jumped two frames at every such crossfade start:
	 *  landings t=1.10 A_FallLoop->A_FallPose, a 2 cm centroid step) */
	bool bPoseClockDone = false;
	bool bSkipPrevAdvance = false;
	FRJClipClock PrevClock;           // crossfade source
	float Fade = 1.f, FadeDur = 0.f;  // crossfade alpha (1 = Clock only)
	float LocoPhase = 0.f;            // normalized run/walk phase
	float LocoRunW = 1.f;             // run weight in the walk/run blend
	float LocoIdleW = 0.f;            // idle weight
	float RateBoostUntil = -1.f;      // A_Run rate up to 1.4 after a landing
	int32 VisibleMask = 1;
	float NoseBendW = 0.f;
	FQuat LeanQ = FQuat::Identity;
	float LeanRoll = 0.f, LeanPitch = 0.f;
	float DipZ = 0.f;
	float LastAGL = 0.f;
	float WorldTime = 0.f;

	// transform state
	bool bFoldPending = false;        // waiting for the push foot (<= ~0.3 s)
	URJClipData* PendingClip = nullptr;
	float PendingWait = 0.f;
	bool bReverseQueued = false;      // one press during a transform queues exactly one reverse
	bool bFoldBeganInAir = false;
	bool bFoldTookOff = false;
	bool bFoldIsDive = false;
	bool bThrottleLive = false;
	float FoldIgniteT = -1.f;
	float DashBlockedT = 0.f;
	float DashPrevSpeed = 0.f;
	bool bUnfoldHopDone = false;
	bool bUnfoldRobotShape = false;
	float UnfoldReachT = 0.54f, UnfoldSoloT = 0.354f;
	FQuat UnfoldStartAtt = FQuat::Identity;
	float FallTime = 0.f;
	float FallArmT = 0.f;
	float GetUpEaseT = 0.f;
	float OutUpperLegW = 0.f;
	bool bLandStepSet[2] = { false, false }; float LandStepH[2] = { 0.f, 0.f };
	bool bLegStepSet[2] = { false, false }; float LegStepH[2] = { 0.f, 0.f };   // P46-repair: the punch-legs step lift   // P46-repair: the touchdown crossfade's step lift   // P46-repair: the outgoing upper layer's leg weight (alpha x full) shown last frame
	bool bSoftRelease[2] = { false, false };   // P46-repair: a lock let go under a rising punch leg weight (slower fade)   // P46-repair: the eased turn after a get-up with the stick held
	FVector KnockFromLoc = FVector::ZeroVector;   // P46-repair: the attacker's position at a knockdown (zero = unknown)   // P46-repair: the fall loop's clock as shown (the reach pose's arm overlay continues it)
	bool bFallFromUnfold = false;
	float FallStartZ = 0.f;
	float LandSpeedH = 0.f;
	float LandVz = 0.f;
	float FlybyCooldown = 0.f;
	FVector PivotOffset = FVector::ZeroVector;   // capsule-space visual offset that absorbs centroid steps (eased to 0)
	void AbsorbJump(const FVector& CentroidBefore);
	void UpdateLandLead();
	FVector PosedCentroidLocal() const;
	FVector LastCamPos = FVector::ZeroVector;
	float PrevGroundSpeed = 0.f;
	float WallHitCooldown = 0.f;
	float LandImpactScale(const struct FRJClipEvent& E) const;
	void TickFlyby(float Dt);
	float LandPlantT = 0.708f;
	// planted stop (SPEC 2.1): footfalls since the stop began below StopPlantSpeed (-1 = not stopping)
	int32 StopSteps = -1;
	float StopT = 0.f;
	FVector2D LandFadeXY = FVector2D::ZeroVector;   // m3: the same for the horizontal centroid (landings into the locomotion)
	float LandFadeZ = 0.f;            // body lift that keeps the centroid still while A_FallLoop crossfades into a landing
	void AirFold();
	// stance-foot lock while turning: world point of each planted foot, blend weight
	FVector FootLockW[2] = { FVector::ZeroVector, FVector::ZeroVector };
	bool bFootLocked[2] = { false, false };
	float FootLockA[2] = { 0.f, 0.f };
	FVector FootLockOffW[2] = { FVector::ZeroVector, FVector::ZeroVector };
	void TickFootLock(float Dt, struct FRJPoseInput& P, bool bGroundRobot);
	double LastRealTime = 0.0;
	float DopplerF = 1.f;
	float PreWarmT = 0.f;
	float PipT = -10.f;

	// jet
	FQuat Att = FQuat::Identity;      // jet attitude (world)
	FVector AngVel = FVector::ZeroVector;   // body rates deg/s (roll, pitch, yaw)
	FVector Aim = FVector::ForwardVector;   // MouseFlight aim direction
	float AimHoldT = 0.f;             // aim held after a wall hit
	float DiveEntryT = 0.f;
	bool bBoundaryCue = false;
	float ThrottleVis = 0.f;          // 0 idle .. 1 cruise .. 2.6 ignition flash (burner Level)
	float IgniteFlashT = -10.f;

	// camera
	FRotator CamRot = FRotator(-18.f, 0.f, 0.f);
	FRotator PadLook = FRotator::ZeroRotator;
	float CamWaterLift = 0.f;
	float CamBlend = 0.f;             // 0 robot rig, 1 jet rig
	float CamBlendFrom = 0.f, CamBlendTo = 0.f, CamBlendT0 = 0.f, CamBlendDur = 0.f;
	float LookIdleT = 10.f;
	// drone follow: move input latched in world space (re-latched on > 30 deg stick change / release / look input)
	bool bMoveLatched = false;
	float MoveLatchAng = 0.f;         // stick angle at the latch (deg, 0 = forward, + = right)
	float MoveLatchYaw = 0.f;         // camera yaw the stick is mapped through
	float MoveHeldT = 0.f;            // s of continuous movement input
	float FollowT = 0.f;              // s into the current follow swing (ease-in)
	float PadFollowT = 0.f;
	FVector KickPos = FVector::ZeroVector, KickVel = FVector::ZeroVector;
	float CamFov = 69.f;
	// m3_look (RJCharacterCamera.cpp): robot fill + kick (directional, lighting channel 1 only), camera collision, card timer
	UPROPERTY(Transient) TObjectPtr<class UDirectionalLightComponent> LookFill;
	UPROPERTY(Transient) TObjectPtr<class UDirectionalLightComponent> LookKick;
	float CamCollideLen = -1.f;       // arm length after the camera sweep (cm; < 0 = unset)
	float CamCollidePitch = 0.f;      // extra downward arm pitch when the arm is blocked (deg, eased)
	// P45: crash framing (follow the falling body: pivot on the centroid, ~20 m arm, looking down at the face-up body) and the
	// melee side offset (the punched target beside the robot, not behind it); 0..1, eased
	float CrashCamA = 0.f;
	float MeleeCamA = 0.f;
	float MeleeCamSide = 1.f;
	float MeleeCamHoldT = 0.f;
	float CardT = 0.f;                // s the control card has been up (auto-hide)
	bool bCardAutoHidden = false;
	bool bMeshNearCamHidden = false;
	bool bLookInit = false;
	bool bShowControls = true;
	FVector SpawnLoc = FVector::ZeroVector;
	float SpawnYaw = 0.f;

	// ---- P44-combat (cpp_combat): crash / knockdown / death state (RJCharacterCrash.cpp), roll-type picker (TickLand) ----
	void TickCrash(float Dt);
	void TickDead(float Dt);
	void CrashEnterFall();
	void CrashTouchdown(const FVector& ImpactVel);
	void CrashGetUp();
	void CrashEnd();
	void CrashPose(float Dt);
	void CrashSetPhase(int32 P);
	void TickSafeGround(float Dt);
	int32 PickRollType();
	int32 CrashPhase = 0;
	float CrashPhaseT = 0.f;
	FVector CrashWallN = FVector::ZeroVector;
	FVector CrashPoint = FVector::ZeroVector;
	FQuat CrashAtt0 = FQuat::Identity;   // world attitude at the impact
	FQuat CrashSupine = FQuat::Identity; // pivot attitude face-up (fallback clips) / upright (crash clips)
	float CrashTwistDur = 0.6f;
	float CrashFallStartZ = 0.f;
	float CrashLandVz = 0.f;
	float CrashYaw = 0.f;
	float CrashHitStopLeft = 0.f;
	bool bCrashClips = false;            // A_CrashFallBack + A_LandBack + A_GetUpBack present (else the fallback poses)
	/** P45: the crash reached the ground before the emergency unfold ended (a low / terrain crash): the unfold finishes on the
	 *  ground, then A_KnockBack tips the standing robot onto its back (phase 7) instead of A_LandBack from the jet pose */
	bool bCrashGroundUnfold = false;
	FQuat AttTickStart = FQuat::Identity;   // P45: the attitude shown last frame (the unfold press keeps it: rule 2)
	bool bKnockdown = false;
	/** 2B repair 3 (D54): this knockdown was a car ram's throw (ballistic flight, the P47 slide law on the back); in the air now */
	bool bKnockFly = false, bKnockAir = false;
	float CrashLowerZ = 0.f;             // fallback: pivot lowered so the face-up body lies on the ground
	float CrashUprightA = 0.f;           // fallback get-up: 0 = face-up, 1 = upright
	float CrashSlideV = 0.f;
	FVector CrashSlideDir = FVector::ZeroVector;
	float DeadT = 0.f;
	float SafeGroundT = 0.f;
	float HitStopLeft = 0.f;
	int32 RollType = 1;
	int32 LastRollType = 1;
	TArray<int32> RollBag;
	float RollYawOff = 0.f, RollYawGoal = 0.f;
	float RollChainOutT = -1.f;          // the current roll clip's chain_out (clip s)
	float RollRateMul = 1.f;             // J8: the repeat's rate jitter
	bool bRollTypeNoted = true;          // J8: the first roll's type event is logged
	bool bFallPrepped = false;           // J3: the reach pose is back for the touchdown (no loop again in this fall)
	float BounceZ = 0.f, BounceV = 0.f;  // fallback back-landing bounce (cm, cm/s)
	FQuat DeadRel = FQuat::Identity;     // the pivot at the death (held while the parts burst)
	FQuat CrashTdRel = FQuat::Identity;  // the pivot / lowering at the touchdown (blended out over 0.3 s)
	float CrashTdLower = 0.f;
	// ---- P44-combat end ----

	// ---- P47-crash (p47_crash): crash physics (RJCharacterCrash.cpp; docs/briefs/p47_crash.md items 1-7) ----
	/** phases 1-3 with the crash physics: the back-first frame (the back faces the velocity, the head turns away from the surface /
	 *  up), the mesh pivot that holds the torso on that frame about the posed centroid, the limb dynamics */
	void CrashP47Air(float Dt);
	/** p47 CSV token (player, -rjlog): torso, velocity, back / head vectors, hands / feet relative to the torso, ground */
	void CrashP47Log();
	/** world rotation of the TORSO bone whose chest faces -Back and whose spine points along Head */
	FQuat CrashTorsoFrameQ(const FVector& Back, const FVector& Head);
	bool bCrashP47 = false;               // this crash runs the P47 physics (bCrashPhysics and the crash clips present)
	FVector CrashBack = FVector::ZeroVector, CrashHead = FVector::ZeroVector;
	FVector CrashLimbD[4], CrashLimbU[4];  // limb directions (world, unit) and their rates (UPPERARM_L, UPPERARM_R, THIGH_L, THIGH_R)
	float CrashLimbA = 0.f;               // limb dynamics weight (eased in after the unfold, out at the touchdown)
	float CrashLimbTdA = 0.f;             // P47-repair: CrashLimbA at the touchdown (the smoothstep hand-over to A_LandBack)
	float CrashSkimS = 0.f;               // P47-repair: 0..1 fast ground skim (full limb weight, stronger downstream push)
	bool bCrashLimbInit = false;
	FVector CrashLimbCS[4];
	FVector CrashC0 = FVector::ZeroVector; // the centroid in capsule space at the impact (pivot offset excluded)
	FVector CrashCT = FVector::ZeroVector; // the fall clip's centroid in capsule space (pivot identity)
	FVector CrashTdLoc = FVector::ZeroVector;   // the pivot location (minus PivotOffset) at a touchdown (blended out)
	float CrashGuT = -1.f;                // s since the touchdown during the unfold (P47 pivot blend to upright)
	double CrashT0W = 0.0;                // world time of the impact
	float CrashHitStopDur = 0.f;          // the hit stop's world length
	float CrashUnfoldT = -1.f;            // measured transform time (s after the hit stop)
	float CrashUnfoldA = 0.f;             // 0..1 progress of the emergency unfold (the turn to back-first)
	bool bCrashAxes = false;
	FVector CrashAxC = FVector(0.f, 1.f, 0.f), CrashAxH = FVector(0.f, 0.f, 1.f);   // chest / spine axes in TORSO-local space
	float CrashFallVol = 0.f;             // crash_fall loop volume (eased)
	float CrashLandClipPrev = 0.f;        // A_LandBack clip time last frame (secondary thud)
	bool GetUpEaseLong = false;           // the get-up's eased turn is the crash one (1.2 s)
	FQuat CrashKref = FQuat::Identity;    // the TORSO rotation in pivot space the frame compensates (nominal supine, then the clip's)
	bool bCrashKref = false;
	FQuat CrashQpPrev = FQuat::Identity;  // the pivot rotation last frame (rate limit)
	bool bCrashQpPrev = false;
	float CrashAlignW = 0.f;              // the ground align weight (the last CrashGroundAlignTime s before the touchdown)
	float CrashImpactVn = 0.f;            // the impact's speed into the surface (m/s)
	float CrashCamYaw = 0.f;              // the crash camera's framing yaw (the impact's CrashYaw)
	// ---- P47-crash end ----

	// ---- P44-controls (cpp_controls) state ----
	/** TurnRate(v) of the jet (deg/s): JetTurnRateCurve 60 at 25-100 m/s, 45 at 200, 25 at 400 */
	float JetTurnRate(float Speed) const;
	/** the jet's bank (deg, + right wing down), short way through inverted */
	static float JetBankOf(const FQuat& Q);
	float JetBankDeg = 0.f;
	float JetBankPrev = 0.f;
	float JetPitchErrPrev = 0.f;
	float ThrottleNow = 0.f;
	float AbHoldT = 0.f;              // s the throttle trigger has been above AfterburnerTrigger
	FQuat JetCamQ = FQuat::Identity;  // smoothed jet camera (parallel-transported up: loops never flip)
	bool bJetCamInit = false;
	float LeanTurnT = 0.f;            // s of a sustained turn (optional tiny lean)
	float LazyFollowT = 0.f;          // on-foot lazy follow ease-in
	float AssistPitchRate = 0.f;      // deg/s the pull-up assist raises the nose this frame
	// ---- P44-controls end ----

	// ---- P46-anim (p46_anim): one continuous locomotion blend, stop / start feet, settle steps, roll variety, pose log ----
	/** Idle, Walk, Run weights of the locomotion pose (sum 1; every weight moves <= LocoBlendRate per s) */
	float LocoW3[3] = { 1.f, 0.f, 0.f };
	float LocoWV[3] = { 0.f, 0.f, 0.f };   // their rates (per s), acceleration-limited
	float LocoSpeedS = 0.f;              // smoothed horizontal speed (cm/s) the weights follow
	float LocoPhaseRate = 0.f;           // cycles/s of LocoPhase this frame (speed-matched: v / blended stride)
	float P46IdleSet = -1.f, P46RunSet = -1.f;   // the LocoIdleW / LocoRunW written last: other values = set elsewhere (snap)
	bool bP46WasLoco = false;            // last frame showed the locomotion (entry = snap the weights to the speed)
	/** a crossfade that starts from a mixed locomotion pose keeps that blend as its A layer (weights frozen, clips running) */
	bool bFadeFromLoco = false;
	float FadeLocoW[3] = { 0.f, 0.f, 0.f };
	float FadeLocoT[3] = { 0.f, 0.f, 0.f };
	float FadeLocoRate[3] = { 0.f, 0.f, 0.f };
	bool IsLocoClip(const URJClipData* C) const;
	void LocoTimes(float* Tm) const;   // clip times of Idle, Walk, Run in the blend
	void SnapLocoW(float IdleW, float RunW);
	void EffLocoW(float* W) const;
	FVector LocoCentroidLocal(const float* W, const float* Tm) const;
	/** settle steps (standing: a foot locked away from the idle stance steps there on an arc) */
	float StepT[2] = { -1.f, -1.f };
	float StepDur[2] = { 0.35f, 0.35f };
	float StepLiftH[2] = { 0.f, 0.f };
	bool bCatchStep[2] = { false, false };   // P47-repair: a lifted catch-up step (a shrinking lock cap), not cancelled by a start
	bool bCatchRelease[2] = { false, false };   // P47-repair: release the lock on the frame after a catch-up step ends
	float StepLiftZ[2] = { 0.f, 0.f };
	FVector StepFrom[2] = { FVector::ZeroVector, FVector::ZeroVector };
	float StepGapT = 0.f;
	bool bLockFresh[2] = { false, false };   // a lock engaged this frame (its target is captured at the evaluation)
	float PlantRefZ = -1e6f;             // component-space height of a planted clip foot (learned at foot-flat locks)
	float PrevClipCSZ[2] = { 0.f, 0.f };
	float UpperLegW = 0.f, PrevUpperLegW = 0.f;   // the punch clip's leg weight (alpha x full) last frame / the frame before
	float LockCapS = 0.f;                // the stance lock cap in use (eased down)
	int32 DbgLock[2] = { 0, 0 }; float DbgZ[2] = { 0.f, 0.f };   // lock decision flags for the p46d log token
	float ReleaseLiftH[2] = { 0.f, 0.f };   // a released lock's fade-out lift (cm)
	int32 StartSwingFoot = -1;           // a start from the idle: the foot that swings first (0 L, 1 R; -1 none)
	float FootLockCSZ[2] = { 0.f, 0.f };   // the clip foot's component-space height when its lock engaged (lifts > 9 cm release it)
	int32 SettleSteps = 0;
	/** roll variety (J8 / P46): its own stream (normal play: seeded from the clock; bots: -rjseed, else fixed), advancing across
	 *  landings; the order of this landing's rolls */
	FRandomStream RollRng;
	bool bRollRngInit = false;
	TArray<int32> RollHist;
	float RollChainOutJit = 0.f;         // this roll's chain-out offset (clip s)
	// ---- P46-anim end ----

	UPROPERTY(Transient) TObjectPtr<URJGameConfig> Cfg;
	UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> Burners;
	// ---- Lambo finish (world role): the parked state ----
	bool bParked = false;
	/** the components whose tick was on when the pawn was parked (turned back on when unparked) */
	TArray<TWeakObjectPtr<UActorComponent>> ParkedTicking;
};
