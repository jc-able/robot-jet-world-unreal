#pragma once
#include "CoreMinimal.h"
#include "RJCharacter.h"
#include "RJAnimInstance.h"
#include "RJCarCharacter.generated.h"

/** Lambo phase 2 (SPEC_LAMBO 3.10): the car robot. The jet robot's state machine and every phase-1 seam, plus the Drive mode
 *  (the car on its wheels; FRJCarModel inside URJMovement, SPEC 3.1). Spawned by `-rjchar=<car def>` through the def's
 *  PawnClass. Built in phase 2A1: Drive, the test placement, the car CSV columns; the fold / unfold into Drive (phase 4), the wheel
 *  post-pass and suspension (2A2), the RJCar channel, walls and crashes (2B) come later. */
UCLASS()
class ROBOTJETWORLD_API ARJCarCharacter : public ARJCharacter
{
	GENERATED_BODY()
public:
	ARJCarCharacter(const FObjectInitializer& OI);
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	/** test placement straight in Drive: on the ground under Loc, facing Yaw, rolling forward at Speed (cm/s) */
	virtual void TestPlaceVehicle(const FVector& Loc, float Yaw, float Speed) override;
	/** Lambo 2B1: URJMovement's step-up / floor snap moved the capsule by Dz (cm): the body heave takes it at once (the body keeps
	 *  its place on screen whichever of the actor and the movement ticks first) */
	void AbsorbStep(float Dz);
	/** Lambo 2B1 (SPEC_LAMBO 3.2): the Drive landing on the wheels (soft / hard / bottoming out; the drop crash is 2B2) */
	virtual void Landed(const FHitResult& Hit) override;
	/** SPEC_LAMBO 4.2: char=car and the car columns (gap / camera columns: nan until 2A2 / 2B measure them) */
	virtual FString VehicleLogCols() const override;
	/** the game mode's CSV tail after the 4.2 columns (car_model_check.py inputs and the model state); the jet writes the neutral row */
	static const TCHAR* CarLogHeader();
	static FString CarLogNeutral();
	FString CarLogCols() const;
	/** the four tyre gaps from the latest wheel readback (cm, nan = none) and that evaluation's frame */
	void GapsNow(float Out[4], uint64& Frame) const;
	/** Lambo 2B2: the crash phase (0 none, 1 flight, 2 ground, 3 lie, 4 recover; the bots read it) */
	int32 CrashPhaseNow() const { return CarCrashPhase; }
	/** Lambo finish (A9): a hit's MeshPivot jolt in Drive */
	virtual void OnHitTaken(const FVector& FromDir) override;
	/** Lambo finish: this frame's hit jolt (deg: pitch, roll; logged) */
	FVector2D HitJoltNow = FVector2D::ZeroVector;
	/** the def's wheels passed CheckWheels (else the load error is logged once at BeginPlay) */
	bool WheelsOk() const { return bWheelsOk; }
	/** Lambo phase 2A2 (SPEC_LAMBO 2.7, 3.1): called by URJAnimInstance::NativeUpdateAnimation after this frame's movement step:
	 *  the shown (strobe-capped) and uncapped spin, steer, suspension travel and the visible stages' wheel part bones into P.
	 *  Outside Drive: no wheels (NumWheels 0) */
	void FillWheelPose(FRJPoseInput& P);
	// HUD (SPEC_LAMBO 3.5, C9)
	int32 HudGear() const;
	float HudRpm() const;
	float HudRpmRed() const;
	/** 2B repair 3 (recheck_2b2 nit): the HUD speed (cm/s): on the ground the speed along the floor (the model's state), else the horizontal */
	float HudSpeedCm() const;

protected:
	// ---- phase-1 vehicle hooks (SPEC_LAMBO 3.10) ----
	/** the fold's switch_t: Drive at the locked speed (the full fold -> Drive hand-over of 3.6 item 3 is phase 4) */
	virtual void SwitchToVehicle() override;
	/** Drive: the pedals / steer / handbrake into URJMovement, the shown attitude (Att) = the body yaw */
	virtual void TickVehicle(float Dt) override;
	/** the car never plays a jet loop (rule 42): true = the base keeps every jet loop silent. Lambo finish (transforms, item 6): the V12
	 *  bands, the limiter, the off-load burble, tyre_roll, tyre_squeal and the wind (air_rush) in Drive, faded in over 0.3 s on entering
	 *  Drive and out over 0.4 s when it ends; gear_shift once per gear change (RJCarCharacterTf.cpp) */
	virtual bool TickVehicleLoops(float Dt) override;
	/** Lambo finish (item 8, 3.6 item 7): a fold pressed on a floor steeper than the def's FoldMaxSlopeDeg is refused */
	virtual bool FoldDeniedHere(FString& Why) const override;
	/** Lambo finish (item 8, 3.6 item 5): the deny cue (DA_AudioCues_Car `deny`, else ack_fold) and the event fold_deny:<why> */
	virtual void OnFoldDenied(const TCHAR* Why) override;
	/** Lambo finish (3.7): the ground unfold's first foot strike blends 0.12 s into the roll chain's A_LandRoll */
	virtual float LandRollBlendFrom(const URJClipData* PrevC) const override;
	/** Lambo finish (item 11, rule 27 (f)): the crash's limb dynamics ease in over 0.15 s (the jet's 0.25): r9D's A_UnfoldFall ends on the
	 *  air unfold's reach pose (arms ahead), and the limbs must trail from the first frame of the back-first fall */
	/** (a wall hit only: a ground / terrain crash keeps the jet's 0.25 s from the posed limbs, car_crash_drop back-first 28/33 with them) */
	virtual float CrashLimbEaseTime() const override { return FMath::Abs(CrashWallN.Z) < 0.7f ? 0.15f : Super::CrashLimbEaseTime(); }
	virtual bool CrashLimbStartTrailing() const override { return FMath::Abs(CrashWallN.Z) < 0.7f; }
	/** Lambo finish (T3 b, rule 27 (g) at 30 m/s): the car's A17 dig-in hop is short (0.65 s from the unfold to the touchdown): its head
	 *  turns about the back at up to 720 deg/s and the align window counts down the ballistic touchdown time (RJCarCharacterTf.cpp) */
	/** (a wall hit only, where the evidence was: a ground / terrain crash keeps the jet's head turn and align window) */
	virtual float CrashHeadTurnMaxDeg() const override { return FMath::Abs(CrashWallN.Z) < 0.7f ? 720.f : Super::CrashHeadTurnMaxDeg(); }
	virtual bool CrashHeadAboutBack() const override { return FMath::Abs(CrashWallN.Z) < 0.7f; }
	virtual bool CrashBallisticAlign() const override { return FMath::Abs(CrashWallN.Z) < 0.7f; }
	/** Lambo finish (T1, rule 8 A_Idle -> A_Walk): the acceleration lean pitches about the posed centroid (about the root the 255 cm-high
	 *  centroid surged 4.4-5.1 cm forward at every walk start) */
	virtual bool LeanPitchAboutCentroid() const override { return true; }
	/** Lambo finish (rule 24, car_fold_stand's standstill dash): the lock 3 frames ahead of the flat window (the car's heel approach
	 *  hovers 2-7 cm over the floor for 4 frames; the jet's comes down in 2) */
	virtual float FootLockAheadFrames() const override { return 3.f; }
	/** Lambo finish: the switch's hand-over also ends any run-hold / cruise-hold this pawn had when it was parked */
	virtual void PlaceForSwitch(const FVector& Loc, float Yaw, const FVector& VelH, const FRotator& CamRotIn) override;
	/** the car folds only in stride: no standing / blocked-dash hop-fold (3.6 item 5) */
	virtual bool CanHopFold() const override { return false; }
	/** an air fold enters at the clip's fold_start event (3.6 item 6) */
	virtual float AirFoldEntry(const URJClipData* C) const override;
	/** the car unfolds on the ground (3.7); StartGroundUnfold is phase 4 (base false: the air unfold path) */
	virtual bool UnfoldOnGround() const override { return true; }
	/** lambo_ingame_v0: the ground unfold from Drive: the robot capsule (bottom kept on the ground), A_UnfoldRun_L / _R in turn at
	 *  the speed's rate (the car's speed eased to the robot's run speed by switch_t), the Unfold mode; true = handled (also when the
	 *  robot capsule has no room: the car stays in Drive) */
	virtual bool StartGroundUnfold() override;
	/** lambo_ingame_v0: the ground unfold's tick (the base's air unfold otherwise); at the clip's run_ok the robot runs on */
	virtual void TickUnfold(float Dt) override;
	void EndCarGroundUnfold();
	bool bCarGroundUnfold = false, bCarUnfoldNextL = false;
	float CarUnfoldV0 = 0.f, CarUnfoldVRun = 0.f, CarUnfoldEndPhase = 0.f;
	/** SPEC_LAMBO 3.3: the chase camera in Drive (false elsewhere: the robot rig) */
	virtual bool TickVehicleCamera(float Dt) override;

	/** Drive from the current place: the Drive capsule (same profile), the car mesh offset, the model reset at Speed (cm/s) */
	void EnterDrive(float Speed);
	/** back to the robot's body numbers when the mode left Drive (capsule size and step height come from the leaving mode) */
	void LeaveDrive();
	bool bWheelsOk = false;
	bool bInDriveBody = false;
	float UnfoldNoteT = -10.f;

	// ---- Lambo phase 2A2: wheels (SPEC_LAMBO 2.7, 3.1) ----
	/** the chassis pose (ground plane + weight transfer) on MeshPivot, and the suspension state; after the base's tick */
	void TickChassis(float Dt);
	/** the stage bit (URJClipData::StageBit) of each wheel's stage_hubs entries, cached at BeginPlay */
	TArray<int32> PartStageBit[4];
	double SpinPrev[4] = { 0.0, 0.0, 0.0, 0.0 };   // the model's uncapped angle at the last fill (rad)
	double ShownRad[4] = { 0.0, 0.0, 0.0, 0.0 };   // the shown (capped) angle, unwrapped (rad, model sign)
	float ShownStepDeg[4] = { 0.f, 0.f, 0.f, 0.f };   // this frame's shown step (deg, + = rolling forward)
	float TrueStepDeg[4] = { 0.f, 0.f, 0.f, 0.f };    // this frame's uncapped step (deg, + = rolling forward)
	float BlurA = 0.f;                              // spin-blur weight 0..1 (rim cross-fade, SPEC 3.1)
	float CarShotEvery = 0.f;                       // -rjshotevery while -rjshots is on (s; 0 = no capture), read at BeginPlay
	float BlurW[4] = { 0.f, 0.f, 0.f, 0.f };         // per-wheel blur weight (the rims' opacity; 0 on a handbrake-locked rear)
	int32 CapDiv = 1;                               // the shown-rim cap divisor: game frames per captured frame (2A fix)
	/** the spin-blur rim (2A fix): one translucent disc per wheel on its part bone, opacity = BlurA (none without the asset) */
	UPROPERTY() TArray<TObjectPtr<class UStaticMeshComponent>> BlurRims;
	UPROPERTY() TArray<TObjectPtr<class UMaterialInstanceDynamic>> BlurMids;
	void SetupBlurRims();
	void TickBlurRims();
	bool bSpinInit = false;
	float Travel[4] = { 0.f, 0.f, 0.f, 0.f }, TravelV[4] = { 0.f, 0.f, 0.f, 0.f };   // suspension (cm, cm/s; + = up)
	float TravelWant[4] = { 0.f, 0.f, 0.f, 0.f }, TravelWantPrev[4] = { 0.f, 0.f, 0.f, 0.f };
	bool bTravelInit = false;
	float GapCm[4] = { NAN, NAN, NAN, NAN };       // tyre bottom - ground under it, from the posed hub (readback)
	float GroundZ[4] = { 0.f, 0.f, 0.f, 0.f };
	bool bGroundHit[4] = { false, false, false, false };
	FRJWheelOut LastOut[4];
	uint64 LastOutFrame = 0;
	bool bLastOut = false;
	float GPitch = 0.f, GRoll = 0.f;               // ground plane through the four contacts (deg, UE pitch / roll)
	float SuspP = 0.f, SuspPV = 0.f, SuspR = 0.f, SuspRV = 0.f;   // weight transfer (deg, deg/s)
	float PrevVL = 0.f;
	bool bChassisInit = false;
	// ---- Lambo phase 2A2: the chase camera (SPEC_LAMBO 3.3) ----
	float CarCamYaw = 0.f, CarCamPitch = -8.f, CarCamLookBack = 0.f, CarCamLen = -1.f, CarCamIdleT = 10.f, CarCamFovNow = 70.f;
	FVector CarCamLag = FVector::ZeroVector;
	bool bCarCamInit = false;
	float CamDist = NAN, CamOccl = NAN;
	FRotator CarCamRot = FRotator::ZeroRotator;   // the camera's own rotation (arm + the look-at offset; 2A fix)
	FVector CarCamAt = FVector(NAN, NAN, NAN);    // the camera's world location (logged for rule 39f)
	float CarCamSlope = 0.f;                      // the arm's tilt with the ground along the camera heading (deg, eased)
	bool bCarCamSlopeInit = false;
	/** 2B repair (critic_2b_drive 2 / 4 / 5 / 7): the arm's pitch dodge over a solid prop (deg, eased), the acceleration arm (a
	 *  spring-damper on the model's a_long: offset cm, rate cm/s, last VL), the jump pivot (the take-off height it lags from), the
	 *  crash / jump look-up (deg, rate-limited); logged car_arm / car_dodge / car_arm_acc */
	float CarCamDodge = 0.f, CarCamAccX = 0.f, CarCamAccV = 0.f, CarCamVLPrev = 0.f, CarCamLookUp = 0.f;
	float JumpCamZ = 0.f, JumpBaseZ = 0.f, CrashArmB = 0.f;
	bool bJumpCam = false, bCarCamAccInit = false, bCarCamPitchOut = false;
	float CarCamPitchOut = 0.f;
	/** the front wheels' SHOWN steer (rad: the model's d, widened to a visible lock at speed, counter-steer along the slide; logged
	 *  car_steer_vis; rule 36s compares the posed bones with it) */
	float SteerVis = 0.f, SteerSlideB = 0.f;
	bool bNoseClamp = false;   // 2B repair: the air pitch was limited this frame (logged car_nose_clamp)
	bool bInCarTick = false;
	FVector CarCamUpN = FVector::ZeroVector;   // 2B repair 2: the pivot's up (the ground normal, eased)
	bool bCamHoldAfterCrash = false;   // 2B repair: the chase rig holds its yaw after a crash until the car drives off (> 3 m/s)
	float ChassisPushLog = 0.f;   // 2B repair: cm the chassis floor pushed the body up this frame (car_chassis_push)   // 2B repair: inside the car's own Drive tick (cues / events go to this row)
	float RestMovedLog = 0.f, RestWantLog = 0.f, IntoLog = 0.f;   // 2B repair: the contact's same-frame slide and nose angle (logged)
	/** 2A fix (3.3): the pivot's base above the actor = c_car (the car pose's centroid height above the root) - capsule half */
	float CarCamPivotZ() const;

	// ---- Lambo 2B1: collisions, kerbs, props, water, ramps (SPEC_LAMBO 3.2, 3.9) ----
	/** contacts, overlaps (scrape), water and the take-off: FX, cues, jolt, the model's environment inputs, the events; after the base */
	void TickContacts(float Dt);
	/** the body heave (cm, + = up; MeshPivot): absorbs the capsule's kerb steps / floor snaps, follows the four wheels' mean, takes the
	 *  landing's compression; spring-damper 2 Hz / 0.7 with a bump stop at -HeaveMax */
	float Heave = 0.f, HeaveV = 0.f;
	float HeaveBase = 0.f, HeaveDyn = 0.f, HeaveDynV = 0.f;   // Heave = base (the contacts) + dyn (landing, kerb kick)
	float RamGapLog = NAN;              // 2B repair 3: the rammed enemy's clearance to the body box (cm; log car_ram_gap)
	float BumpPushLog = 0.f;             // the worst bump-stop push this row (cm; log)
	float LandEaseT = -1.f;              // s since a landing (the chassis plane eases to the floor in 0.1 s)
	float AirPitch = 0.f;                // the chassis pitch in the air (eased toward the path angle, 0.4 s lag)
	bool bWasAir = false;
	float LastLandVz = 0.f, LastLandLoss = 0.f;   // m/s, fraction (log)
	int32 LastLandKind = 0;              // 0 soft, 1 hard, 2 bottomed out, 3 drop crash (2B2: logged only)
	float ScrapeT = 0.f, NextScrapeFxT = 0.f, WallCueT = -10.f, SplashCueT = -10.f;
	bool bInWater = false, bWaterDeep = false, bUnfoldReqLogged = false;
	float WaterDepthM = 0.f;             // the water's depth at the car (m; 0 = dry)
	FName ScrapeProfile = NAME_None;
	int32 SolidPen = 0, CamSolid = 0;    // the body box (inset 5 cm) / the camera inside an RJ_PropSolid this frame (rule 39 / car_props)
	float CamShakeT0 = -10.f, CamShakeAmp = 0.f;
	float JoltP = 0.f, JoltPV = 0.f, JoltR = 0.f, JoltRV = 0.f;   // MeshPivot jolt from wall hits (deg, deg/s)
	FVector2D HitJoltAmp = FVector2D::ZeroVector;    // Lambo finish (A9): the last hit's jolt amplitude (deg) and its start
	float HitJoltT0 = -10.f;
	int32 ContactKindLog = -1; float ContactVnLog = 0.f, ContactAlphaLog = 0.f, ContactLossLog = 0.f, YawKickLog = 0.f;
	FString ContactWhatLog;
	float StepDzLog = 0.f, StepDzAcc = 0.f;
	float RawWantMean = 0.f;             // the four wheels' unclamped travel wants, mean (cm): the body's heave target is Heave + this
	bool bRawWantOk = false;
	int32 ContactSeq = 0, LandSeq = 0;   // contact / landing counters; the next CSV row logs the newest one (then marks it logged)
	mutable int32 LoggedContactSeq = 0, LoggedLandSeq = 0;
	// ---- Lambo 2B2: the crash (SPEC_LAMBO 3.9, A17 / A7) and the ram (A4) ----
	/** the movement launched a crash (M->bCarCrashNew): THE HOOK. A def that can play the robot's crash (RobotCrashReady: phase 4 /
	 *  6, the real clips) takes the robot's quick-unfold crash from the same launch (that branch is not built yet: logged); the
	 *  proxy (no robot clips) takes the car-shaped tumble: the body pitches over the dig-in edge at w0 = vn h / (k^2 + r^2) (the
	 *  angular momentum about the nose's ground edge; h the body centre's height, r its distance from that edge, k the box's
	 *  radius of gyration), flies with the movement's launch (gravity + the jet's crash air drag), touches down, slides (the jet's
	 *  friction law) while it settles on its nearest flat rest (wheels or roof), lies, turns the last half turn about the same axis back
	 *  onto its wheels (heading kept) and drives again */
	void BeginCarCrash();
	/** Lambo finish (world role): the robot's quick-unfold crash from the movement's launch (RobotCrashReady) */
	void BeginCarRobotCrash();
	/** the crash law's constants of this pawn's tuning as an events token (car_crash_k:A:P:mu:upmax m/s:drag terminal m/s:slide mu:slide k:A17 k) */
	FString CrashLawToken() const;
	/** the robot crash's camera hand-over: a camera actor left at the chase view of the crash frame (the camera manager blends from it) */
	TWeakObjectPtr<class ACameraActor> CrashCamActor;
	bool RobotCrashReady() const;
	void TickCarCrash(float Dt);
	/** the crash's touchdown (from Landed while bCarCrash): the slide and the settle begin */
	void CarCrashTouchdown(float Vz, float Vh);
	void EndCarCrash();
	/** the tumble's rotation relative to the actor (MeshPivot) and the body's centre relative to the actor */
	FQuat CrashRelQ() const;
	FVector BodyCentreRel() const;
	/** the lift that keeps the rotated body's lowest corner on / above the ground under the car (cm, >= 0) and that point's height
	 *  above the ground after the lift (cm, log) */
	float CrashLiftFor(const FQuat& Rel, float& OutLowAboveGround) const;
	float CrashPushOut(const FQuat& Wq, const FVector& Centre);
	FVector CrashDustAt(const FVector& Gp) const;
	void CrashDust(const FVector& At, ERJSurface Surf, float Scale);
	int32 CarCrashPhase = 0;            // 0 none, 1 flight, 2 ground (slide + settle), 3 lie, 4 recover
	float CarCrashT = 0.f, CarCrashPhaseT = 0.f;
	FVector CrashAxisW = FVector(0.f, 1.f, 0.f);   // world, horizontal: the top turns toward Up x ... (see BeginCarCrash)
	float CrashAng = 0.f, CrashW = 0.f, CrashRest = 0.f, CrashW0 = 0.f;   // deg, deg/s
	float CrashLift = 0.f, CrashLowLog = 0.f;
	int32 CrashPenLog = 0;
	/** 2B repair (critic_2b_world 3 / 5): the body as a rigid box on the ground. CrashRoll (deg) = the turn about the body's own long
	 *  axis (the recover's roll, applied after the tumble); CrashMode 0 = CrashW turns the tumble (CrashAxisW), 1 = the roll (the
	 *  body's long axis in the world); the lowest corner of the last step (a switch = a face lands: restitution), the body corner
	 *  in the air last frame (a new contact = the corner impulse), resting on a face (held until the recover pushes) */
	float CrashRoll = 0.f, CrashSlowT = 0.f;
	int32 CrashMode = 0, CrashLowIdx = -1, CrashPushDir = 0, CrashFaces = 0;
	bool bCrashBodyAir = true, bCrashResting = false;
	/** 2B repair 2 (recheck_2b 1, D52): the recover pushes only until the wheels are down (the first wheels-down pose ends the push
	 *  for good; gravity and the face restitution settle it); the crash push-out of city geometry this frame (cm, logged) */
	bool bCrashPushOff = false;
	float CrashPushOutCm = 0.f;
	/** the active turn axis (world, unit) and the gravity's angular acceleration about it through the lowest corner (rad/s^2;
	 *  OutLow = that corner's index, OutRc = the corner relative to the body centre, m, world) */
	FVector CrashAxisNow() const;
	float CrashGravAlpha(const FQuat& Rel, const FVector& Aw, int32& OutLow, FVector& OutRc, float& OutK2) const;
	/** the body's 8 corners relative to its centre (cm, world) for a relative rotation */
	void CrashCorners(const FQuat& Rel, FVector Out[8]) const;
	/** one rigid-body step on the ground (phases 2 and 4): gravity about the lowest corner + an optional push (rad/s^2), the face
	 *  impacts (restitution CrashFaceE); returns true when the body came to rest on a face this step */
	bool CrashGroundStep(float Dt, float PushRad);
	/** the rest face from the body's axes: 0 wheels, 1 roof, 2 nose, 3 tail, 4 left, 5 right */
	int32 CrashFaceNow() const;
	float CrashAfterT = 100.f;          // s since the last crash ended (the chase camera's 45 deg/s follow, rule 39)
	float CrashRecoverS = 0.f;          // the recover's progress 0..1 (smoothstep; the last half turn about the tumble axis)
	float CrashCamZ = 0.f;              // the crash camera's pivot height (eased, so the arc shows)
	float NextCrashFxT = 0.f;
	FVector CrashAt0 = FVector::ZeroVector;
	/** A7 on the body: a fast nose-down fall's lowest corner meets the ground before the capsule: the drop crash starts there */
	void TickDropContact();
	/** A4: the ram's knockdown and log (the movement found it; the enemy is ignored by the car's moves for 1 s) */
	void TickRam();
	/** the chase camera's own sweep against RJ_PropSolid / RJ_PropBigSolid (the camera channel ignores props: 3.2 "no frame inside a
	 *  bus"): the allowed arm length along Dir from the pivot (Arm if clear) */
	float CamSolidArm(const FVector& Pivot, const FVector& WantCam, float Arm, float Radius = 30.f) const;

	// ================================================================================================ Lambo finish (transforms role,
	// wave 2: RJCarCharacterTf.cpp). The car robot only: no jet path calls any of this (rule J)
	// ---- item 6: the V12 in Drive (lambo_sound "The engine model"; the numbers of engine_bands.json as C++ defaults) ----
	float EngRpm = 1000.f, EngLoad = 0.f, EngLim = 0.f, EngFade = 0.f, EngGainDb = -12.f, EngLpf = 20000.f;
	int32 EngBand = 0, EngLastGear = 0;
	float EngShiftCueT = -10.f, TyreRollVol = 0.f, TyreSquealVol = 0.f, WindVol = 0.f, OffloadVol = 0.f;
	bool bEngInit = false, bEngLoopsOn = false;
	/** the car loops of this pawn (stopped when the engine fade reaches 0) */
	void StopCarLoops();
	/** a car cue with its fallback (the key when the pawn's cue asset has it, else Fallback) */
	void CarCue(FName Key, FName Fallback, float Vol);
	// ---- item 7: the clip events at a clip's last key (the fold's lock at t = end) and the unfold's lock ----
	/** fire the events (and every layer of their cues, the ones after the clip's end on world time) the clock crossed this frame of a
	 *  clip it is about to leave: called at the fold's switch_t before the car pose replaces the clip */
	void FlushClipEnd();
	/** the ground unfold's lock moment (the robot stage fully in = the end of the clip's last swap; -1 = the clip has its own reach) */
	float UnfoldLockT = -1.f;
	bool bUnfoldLockDone = false;
	// ---- items 4 / 9: the stage meshes' dynamic material instances (StageFade dither hand-over, LampOn) ----
	UPROPERTY() TArray<TObjectPtr<class UMaterialInstanceDynamic>> StageMids;
	TArray<int32> StageMidBit;           // the stage bit (URJClipData::StageBit) of each MID
	UPROPERTY() TArray<TObjectPtr<class USkeletalMeshComponent>> StageMidComp;
	bool bStageMids = false;
	const URJClipData* LookPrevClip = nullptr;   // the clip and its time at the last TickStageLook (the solid-key crossing)
	float LookPrevT = 0.f;
	float StageFadeNow[5] = { 1.f, 1.f, 1.f, 1.f, 1.f };   // per stage bit index (43, 41, 42, 34, 32): the opacity set this frame
	float LampOnNow = 1.f;
	struct FFadeRamp { int32 Bit = 0; float T0 = 0.f, A0 = 0.f, T1 = 0.f, A1 = 0.f, TSolid = 0.f, TStart = 0.f, TEnd = 0.f; };   // TStart / TEnd: the swap's both-visible span
	TMap<const URJClipData*, TArray<FFadeRamp>> FadeRamps;   // the clip's hand-over ramps (fade_weights' rule over its stage intervals)
	const TArray<FFadeRamp>& RampsFor(const URJClipData* C);
	void SetupStageMids();
	void TickStageLook();
	// ---- item 10: cruise-hold (A2) after a fold, run-hold (A16) after an unfold ----
	bool bCruise = false, bRunHold = false, bRunHoldCentred = false;
	float CruiseT = 0.f, CruiseV = 0.f, RunHoldT = 0.f, RunHoldV = 0.f;
	FVector RunHoldDir = FVector::ForwardVector;
	void TickRunHold(float Dt);
	// ---- item 2: the fold's touchdown (A14) ----
	bool bFoldLandPending = false;       // a fold reached Drive in the air: its touchdown keeps the speed and plays car_fold_land
	float FoldLandV = 0.f, FoldSwitchT = -10.f;
	// ---- item 3: the air unfold (A_UnfoldFall from the car pose into the falling robot) ----
	bool StartAirUnfold();
	// ---- item 5: the fold / unfold camera (the robot rig <-> the car chase rig in real time, pivot on the clip's centroid) ----
	bool bTfCam = false;                 // a transform camera blend runs
	float TfCamT0 = 0.f, TfCamDur = 0.8f, TfCamFrom = 0.f, TfCamTo = 1.f, TfCamW = 0.f;
	FVector TfCamRel = FVector::ZeroVector;   // the car rig's camera relative to the clip's visible centroid (world axes)
	FRotator TfCamRot = FRotator::ZeroRotator;   // the car rig's arm rotation (the boom's)
	float TfCamRelPitch = -6.f;                    // the camera's own pitch under the arm (CarCamAim + look-up)
	bool bCamSlopeEaseNext = false;                // the chase rig's first ground slope after a fold's switch in the air eases
	float TfCamFov = 70.f;
	bool bTfCamFixed = false;            // the unfold: the car rig's last pose (relative); the fold: the chase rig's rest pose
	ERJMode LastTfMode = ERJMode::Robot;
	/** start a blend from the car-rig weight FromW to ToW over Dur s of real time (the base camera stays on the robot rig meanwhile) */
	void StartTfCam(float FromW, float ToW, float Dur, bool bFromCarRig);
	/** after the base camera (the robot rig this frame): the camera placed between the robot rig and the car rig (smoothstep weight) */
	void TickTfCam(float Dt);
	/** -rjdbgcam=<yaw off>,<arm cm>,<pitch> in Drive too (the base's P45 test hook runs only on the robot rig) */
	bool DbgCamDrive();
	bool bCarAirUnfold = false;
	// ---- item 3 / 10: the high-speed ground unfold hands its first foot strike to the roll chain ----
	bool bCarUnfoldRoll = false;
	float CarUnfoldStrikeT = -1.f;
	FRotator CarUnfoldPivot = FRotator::ZeroRotator;   // the chassis attitude of the unfold press, eased out (rule 32)
	// ---- item 11: the slow-roll / debug side camera in Drive (-rjdbgcam) ----
	bool bDbgCam = false;
	FString DbgCamSpec;
};
