#pragma once
#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "RJCarModel.h"
#include "RJMovement.generated.h"

class URJTuning;

UENUM()
enum class ERJCustomMove : uint8
{
	None = 0,
	JetFlight = 1,
};

UENUM()
enum class ERJThrottle : uint8
{
	Neutral,   // eases to cruise
	Boost,     // P40: the afterburner stage, toward AfterburnerMaxSpeed at AfterburnerAccel
	Brake,     // toward min at JetBrakeAccel
	Hold,      // no thrust change (fold hand-off before ignition / switch)
	Idle,      // engines idle: gravity (and the slow-back above JetMaxSpeed) only
	Target,    // P44-controls: analog throttle toward ThrottleTarget (cruise .. JetMaxSpeed; RT 0..0.85 / W)
};

/** Robot = walking/falling with a custom CalcVelocity (SPEC 2.1) and fall shaping (2.4/2.5). Jet = MOVE_Custom/JetFlight
 *  with a quaternion attitude written by the pawn and an energy model (2.2). The pawn writes the inputs every frame. */
UCLASS()
class ROBOTJETWORLD_API URJMovement : public UCharacterMovementComponent
{
	GENERATED_BODY()
public:
	URJMovement();

	// ---------------- robot on the ground (written by the pawn) ----------------
	bool bRobotDrive = true;
	FVector DesiredDir = FVector::ZeroVector;   // horizontal unit vector or zero
	float DesiredSpeed = 0.f;                   // cm/s
	float LockedSpeed = -1.f;                   // >= 0: horizontal speed held exactly (fold ground phase, roll)
	float SteerScale = 1.f;                     // 0..1 steering authority (roll fades it back from the plant)
	bool bZeroBraking = false;                  // landing roll: no braking at all
	// outputs (for lean, logs)
	float LateralAccel = 0.f;                   // cm/s^2, + = turning right
	float LongAccel = 0.f;                      // cm/s^2 along the path
	float TurnRateDeg = 0.f;
	/** turn-first cornering (m2): input > CornerDeg off the velocity -> brake toward CornerSpeed and turn; cleared within
	 *  CornerExitDeg (then re-accelerate). From rest / walk speed: a walk-speed pivot first. */
	bool bCornering = false;
	bool bPivoting = false;
	/** P44-controls (Normal scheme): a reversal at run speed (> PivotEnterDeg off the velocity above PivotEnterSpeed) sheds
	 *  speed to PivotKeepFrac in PivotShedTime while the velocity turns at PivotRateDeg; PivotSign +1 = turning right */
	bool bRunPivot = false;
	float PivotSign = 0.f;
	float PivotV0 = 0.f;
	float PivotT = 0.f;
	int32 PivotStage = 0;   // P46-repair: 0 plant (shed speed, keep the heading), 1 turn at the plant speed
	/** P44-controls: s the velocity has been turning one way faster than ~20 deg/s (the optional tiny run lean waits for it) */
	float TurnHeldT = 0.f;
	/** the robot's own heading below PivotSpeed (a slow robot pressed against a wall keeps turning toward the input
	 *  instead of taking the wall-slide direction of its velocity); zero = the actor's facing */
	FVector HeadingDir = FVector::ZeroVector;

	// ---------------- falling (written by the pawn) ----------------
	float FallGravityScale = 1.f;
	bool bFallDrag = false;                     // quadratic drag on the VERTICAL velocity (terminal speed; P40: never horizontal)
	/** P47-crash: the crash fall's air drag instead of bFallDrag: quadratic along the whole velocity (terminal CrashDragTerminal)
	 *  + linear horizontal damping CrashDragH (1/s) (the spread body; RJTuning "P47 Crash") */
	bool bCrashDrag = false;
	FVector FallSteer = FVector::ZeroVector;    // cm/s^2 horizontal air steering
	bool bSteerKeepsSpeed = false;              // P40: air steering only turns the horizontal velocity (after an unfold)
	float LandLead = 0.f;                       // cm: touch down when the capsule bottom is this high above the swept ground
	// outputs
	float LastLandOvershoot = 0.f;              // s of the landing frame left after the sub-frame touchdown
	FVector LastImpactVelocity = FVector::ZeroVector;
	bool bLandedThisFrame = false;
	float LastLeadDrop = 0.f;                   // cm the early touchdown snapped down this frame (0 = normal landing)
	// airborne wall hit (m2): the velocity is reflected with restitution instead of the engine's slide (which zeroes the
	// normal part and leaves the robot sliding down the wall); the pawn reads these for sparks / cue / tumble and clears it
	bool bAirWallHit = false;
	FVector AirWallNormal = FVector::ZeroVector;
	FVector AirWallPoint = FVector::ZeroVector;
	FVector AirWallVelIn = FVector::ZeroVector;
	float AirWallImpactSpeed = 0.f;             // cm/s into the wall
	// ground wall hit (m3 brief 2): a walking robot meeting a wall bounces (restitution along the normal on hard hits) and
	// keeps most of its tangential speed, instead of the engine's slide that kills it dead; the pawn reads and clears it
	bool bGroundWallHit = false;
	/** the pawn allows the bounce (robot on foot / landing); folds and dashes keep the engine's slide */
	bool bWallBounce = true;
	FVector GroundWallNormal = FVector::ZeroVector;
	FVector GroundWallPoint = FVector::ZeroVector;
	FVector GroundWallVelIn = FVector::ZeroVector;
	float GroundWallImpactSpeed = 0.f;          // cm/s into the wall
	static bool IsTrunk(const FHitResult& Hit);
	double TrunkGraceUntil = -1.0;              // m4: swerve back after a trunk deflection without the cornering brake
	FVector InputDir = FVector::ZeroVector;     // m4: the player's own move direction this frame (before the wall filter)
	bool bTrunkSwerve = false;
	double LastTrunkHitT = -10.0; int32 TrunkHitsRecent = 0;   // m4: pocket detection (trunk hits 0.25 s apart)
	FVector LastTrunkN = FVector::ZeroVector;
	double TrunkHoldUntil = -1.0;
	float TrunkSwerveSign = 0.f;                // m4: +1 = round the trunk to the right of the input, -1 = left                  // m4: swerving back onto the input after a trunk (until within CornerExitDeg)
	bool bGroundWallTrunk = false;              // m4: the obstacle is a tree trunk (collision profile *Trunk*): slide around it

	// ---------------- jet (written by the pawn) ----------------
	FQuat Attitude = FQuat::Identity;           // world attitude of the jet (X = nose)
	ERJThrottle Throttle = ERJThrottle::Neutral;
	bool bDiveEntry = false;                    // velocity bends toward the nose under thrust + gravity (fold dive)
	bool bStallFloor = false;                   // min speed applies (from max(ignite, switch_t))
	float AirBrakeDecel = 0.f;                  // cm/s^2 (> 0 = brake phase, nose on path)
	float AssistLift = 0.f;                     // cm/s^2 upward (pull-up assist)
	float ThrottleTarget = 0.f;                 // P44-controls: cm/s for ERJThrottle::Target
	float HighGBleed = 0.f;                     // P44-controls: cm/s^2 bled by the high-G turn (LT + stick back)
	// outputs
	bool bJetHit = false;                       // set on a collision this frame (pawn clears it)
	FVector JetHitNormal = FVector::ZeroVector;
	FVector JetHitPoint = FVector::ZeroVector;
	float JetHitSpeedLoss = 0.f;
	bool bJetHitBounce = false;
	// P44-combat (J9): the hit was steep (>= CrashMinAngleDeg into the surface, >= CrashMinNormalSpeed along its normal) on a
	// building / parapet (or terrain with bCrashOnTerrain): the pawn starts the crash instead of the deflect; the velocity
	// before the hit is kept here (the slide-along still ran this frame)
	bool bJetCrash = false;
	FVector JetCrashVelIn = FVector::ZeroVector;
	// P44-combat end

	// ---------------- car: Drive on the ground (Lambo phase 2, SPEC_LAMBO 3.1; written by ARJCarCharacter) ----------------
	/** the car model drives the ground velocity (tested BEFORE the robot's early-out in CalcVelocity; the jet: always false) */
	bool bCarDrive = false;
	FRJCarModel Car;
	/** pedals 0..1, steer -1..1 (+ = right), handbrake (the pawn writes them every frame; the next movement step uses them) */
	float CarTh = 0.f, CarBr = 0.f, CarSt = 0.f;
	bool bCarHb = false;
	/** per wheel FL, FR, RL, RR: radius (m) and spin_sign_ue */
	float CarRadius[4] = { 0.37f, 0.37f, 0.38f, 0.38f };
	float CarSpinSign[4] = { -1.f, -1.f, -1.f, -1.f };
	/** the last model step (logs, car_model_check.py): inputs used, the floor terms, the step count / dt */
	struct FCarStepLog { float Th = 0.f, Br = 0.f, St = 0.f; bool Hb = false; float Dt = 0.f, GL = 0.f, GT = 0.f, SlopeDeg = 0.f; int32 Water = 0; float Scrape = 0.f; };
	FCarStepLog CarLast;
	int64 CarStep = 0;          // model steps since the pawn entered Drive the first time
	uint64 CarFrame = 0;        // GFrameCounter of the last step
	int32 CarStepsFrame = 0;    // steps in that frame (normally 1)
	float CarDtFrame = 0.f;     // their dt sum

	// ---------------- car: collisions, kerbs, ramps, water (Lambo 2B1, SPEC_LAMBO 3.2 / 3.9) ----------------
	/** the environment inputs of the next model step (FRJCarModel::Step Water / Scrape; written by the pawn, logged as car_water /
	 *  car_scrape): Water 0 dry, 1 on a water surface, 2 deeper than the unfold depth (push-back); Scrape 0..1 */
	int32 CarWater = 0;
	float CarScrape = 0.f;
	/** the model state the last step STARTED from (VL / VT read from Velocity, the yaw rate): logged (car_vl0 / car_vt0 / car_yr0)
	 *  so the mirror replays each step from what it really got (a wall, a landing or a kerb rewrites Velocity between two steps) */
	float CarVL0 = 0.f, CarVT0 = 0.f, CarYR0 = 0.f;
	/** the body box probe (3.2 "an oriented box sweep at the car's yaw", the equal alternative to the four corner spheres): half
	 *  extents (cm), its centre above the capsule bottom, and the chassis tilt it takes on the ground (the pawn writes them) */
	FVector CarBoxHalf = FVector(240.f, 117.7f, 37.5f);
	float CarBoxZ = 82.5f;
	FQuat CarBoxTilt = FQuat::Identity;
	/** one contact per frame for the 3.9 wall table: the capsule's own blocking hit or the box probe's, the first in the move */
	struct FCarContact
	{
		bool bHit = false; bool bProbe = false; bool bTrunk = false; bool bPawn = false; bool bAir = false;
		FVector N = FVector::ZeroVector; FVector Point = FVector::ZeroVector; FVector VelIn = FVector::ZeroVector;
		float Time = 1.f; FName Profile = NAME_None; TWeakObjectPtr<AActor> Actor;
		/** 2B repair (critic_2b_drive 3): the share of this frame's move the box probe took back (0..1: the move from the box's first
		 *  touch on); the wall response spends it along the surface in the same frame */
		float Rest = 0.f;
		/** 2B repair (check_2b 1): the probe's 3D contact normal (a non-walkable slope's normal has z > 0): the 3.9 table classifies by
		 *  the TRUE vn = -V.n3 (a 35 deg face met square: vn = v sin 35); zero = the horizontal N */
		FVector N3 = FVector::ZeroVector;
	};
	FCarContact CarHitNow;            // being gathered during this frame's move
	FVector Velocity0Car = FVector::ZeroVector;   // the velocity this frame's move set out with (the box probe's contact VelIn)
	/** the last applied contact (the pawn reads it for FX / cue / jolt / the log, then clears bCarContactNew) */
	FCarContact CarContact;
	bool bCarContactNew = false;
	int32 CarContactKind = -1;        // 0 slide (vn < 3 m/s or a trunk), 1 deflect, 2 crash (vn >= 25 and alpha >= 25 deg)
	float CarContactVn = 0.f;         // m/s into the surface
	float CarContactAlpha = 0.f;      // deg
	float CarContactLoss = 0.f;       // m/s of speed the response took
	float CarYawKick = 0.f;           // rad/s added to the model's yaw rate
	/** 2B repair: the response's same-frame slide along the surface (cm moved, cm wanted; logged car_hit_rest / car_hit_restw) and the
	 *  body's angle to the wall tangent before the response (deg, + = the nose into the wall; car_hit_into) */
	float CarRestMoved = 0.f, CarRestWant = 0.f, CarIntoDeg = 0.f;
	bool bCarSliding = false;         // a slide contact this frame (the next step's scrape loss)
	/** cm the step-ups and floor snaps moved the capsule this frame (the pawn's body heave absorbs it: no visual hop) */
	float CarStepDz = 0.f;
	/** the last walkable floor normal under the car (the take-off velocity off a ramp or an edge) */
	FVector CarFloorN = FVector::UpVector;
	/** 2B repair 2 (D52: slopes up to 60 deg are surfaces): the floor normal the car's velocity was last laid on (zero = none yet: the
	 *  next step lays it on the floor it finds); a crease between two floors re-lays it (CalcVelocityCar): the normal part into the
	 *  new floor is lost beyond the springs' soft 6 m/s (3.2's soft landing), |v'| = sqrt(v_t^2 + min(v_n, 6)^2); logged by the pawn */
	FVector CarVelN = FVector::ZeroVector;
	bool bCarCreaseNew = false;
	float CarCreaseVn = 0.f, CarCreaseDeg = 0.f, CarCreaseV0 = 0.f, CarCreaseV1 = 0.f;
	bool bCarCreaseCrash = false;
	FVector CarCreaseCrashV = FVector::ZeroVector, CarCreaseCrashN = FVector::UpVector;
	/** the take-off frame: walking -> falling kept the full velocity along the last floor (m/s up added; the pawn logs it) */
	bool bCarTookOff = false;
	float CarTakeoffVz = 0.f;
	/** 2B repair 3 (a crest at speed): the springs' droop (cm, the 3.1 travel) the wheels follow a floor falling away with; the last
	 *  crest (v_off away from the new floor m/s, the take-off limit sqrt(2 g n'z s) m/s, the crease angle, the lift undone cm, took off) */
	float CarCrestDroop = 12.f;
	bool bCarCrestNew = false, bCarCrestTook = false;
	float CarCrestVoff = 0.f, CarCrestLim = 0.f, CarCrestDeg = 0.f, CarCrestLift = 0.f;
	/** the body box swept from From to To (rotated by the yaw and CarBoxTilt): the first blocking, non-walkable hit (RJCar channel) */
	bool CarProbe(const FVector& From, const FVector& To, FHitResult& Out) const;
	/** the box overlaps a component of one of these profiles (the props scrape / the RJ_PropSolid checks), shrunk by Inset cm */
	bool CarBoxOverlaps(const FVector& At, float Inset, const TArray<FName>& Profiles, FName* OutProfile = nullptr) const;

	// ---------------- car: crashes and rams (Lambo 2B2, SPEC_LAMBO 3.2 / 3.9, A4 / A7 / A17) ----------------
	/** the car is in its crash (launch, flight, tumble, slide, recover; the pawn clears it): no model step, the jet's crash air drag
	 *  in the air, a friction slide on the ground (the jet's CrashSlideMu g + CrashSlideDragK v^2), contacts answered by the jet's
	 *  impact law (restitution + Coulomb friction, no new launch) */
	bool bCarCrash = false;
	/** a crash began in this movement step: the pawn reads CarCrashIn on its next tick and starts its crash state */
	bool bCarCrashNew = false;
	struct FCarCrashIn
	{
		FVector N = FVector::ZeroVector; FVector Point = FVector::ZeroVector; FVector VelIn = FVector::ZeroVector; FVector VelOut = FVector::ZeroVector;
		float Vn = 0.f; float Alpha = 0.f; float E = 0.f; float DVt = 0.f; float VzJet = 0.f; bool bDrop = false; bool bPawn = false;
	};
	FCarCrashIn CarCrashIn;
	/** the def's A17 / A7 / A4 numbers (the pawn writes them on entering Drive) */
	float CarCrashLaunchK = 0.15f;
	float CarFatalLandVz = 2500.f;
	bool bCarRam = true;
	float RamMinSpeed = 800.f, RamLossLo = 0.25f, RamLossHi = 0.60f, RamLossHiSpeed = 4000.f, RamWallSpeed = 2500.f;
	/** 2B repair 3 (lead D54): a ram never crashes the car; its loss (on the normal component) is capped at this share */
	float RamLossCap = 0.30f;
	/** D54: the rammed enemy's launch (cm/s, world): v_n' = (1 - loss + CarWallE) v_n along the contact normal (it leaves the car at
	 *  the 3.9 restitution, so the two bodies separate), up = CarCrashLaunchK v_n' (A17's dig-in, capped by the jet's CrashBounceUpMax) */
	FVector CarRamLaunch = FVector::ZeroVector;
	/** the car's contact normal of the last ram (horizontal, away from the enemy toward the car) */
	FVector CarRamN = FVector::ZeroVector;
	/** the enemy's answer (1 knocked, 0 not, -1 no character) and the ram's v_n (m/s, horizontal) */
	int32 CarRamKd = -1;
	float CarRamVn = 0.f;
	/** A7: the drop crash found by the landing (ProcessLanded would set Walking after the pawn's Landed): launched at the start of
	 *  the next walking step */
	bool bCarDropPending = false;
	/** A4: the last ram (the pawn logs it; the knocked-down enemy is ignored by the car's moves for RamIgnoreTime s) */
	bool bCarRamNew = false;
	float CarRamSpeed = 0.f, CarRamLoss = 0.f, CarRamWallLoss = 0.f;
	int32 CarRamKind = -1;            // the 3.9 kind that ALSO applied above RamWallSpeed (-1 = the ram alone)
	TWeakObjectPtr<AActor> CarRamActor;
	double CarRamIgnoreUntil = 0.0;
	/** the crash launch from a contact (or the drop landing): the jet's impact law v' = e' n + v_t - dv_t (bounce CrashBounceA
	 *  |v_n|^CrashBounceP, Coulomb dv_t = min(|v_t|, CrashFrictionMu (1 + e) |v_n|)), then A17 vz' = min(max(v'_z, k |v_n|),
	 *  CrashBounceUpMax); sets bCarCrash / bCarCrashNew / CarCrashIn and Velocity (the caller sets the movement mode) */
	FVector CarCrashLaunch(const FVector& N, const FVector& Point, const FVector& VelIn, bool bDrop);
	/** the A4 ram loss at a speed (cm/s): 0 below RamMinSpeed, RamLossLo .. RamLossHi linear to RamLossHiSpeed */
	float RamLossAt(float Speed) const;

	// ---------------- helpers ----------------
	void EnterJet();
	void ExitJetToFalling();
	bool IsJet() const { return MovementMode == MOVE_Custom && CustomMovementMode == uint8(ERJCustomMove::JetFlight); }
	/** sweep the capsule straight up/down by Dz (boundary steps); returns the distance achieved */
	float SweepVertical(float Dz);
	/** change the collision shape; returns false (and keeps the old one) if the new one would overlap. bLiftIfLow lifts
	 *  the actor first so the bottom stays above ground. */
	bool TryResize(float Radius, float HalfHeight, FName Profile);
	/** ground below the capsule centre along RJGround; returns distance from the capsule BOTTOM, or Max */
	float GroundDistance(float Max = 1000000.f, FVector* OutPoint = nullptr, FVector* OutNormal = nullptr) const;

	virtual float GetMaxSpeed() const override;
	/** Lambo phase 1: the owner's per-pawn tuning (ARJCharacter::Tu; the CDO without an owner, e.g. in the constructor) */
	const URJTuning& Tu() const;
protected:
	virtual void CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration) override;
	/** P44-controls: the Normal scheme's ground velocity (SPEC v3 1.2) */
	void CalcVelocityNormal(float DeltaTime);
	/** Lambo phase 2: the car's ground velocity and yaw (FRJCarModel, SPEC_LAMBO 3.1) */
	void CalcVelocityCar(float DeltaTime);
	/** Lambo 2B2: the crash slide on the ground (the jet's back-slide law: mu g + k v^2 along the velocity; no steering, no yaw) */
	void CalcVelocityCarCrash(float DeltaTime);
	virtual void PhysFalling(float DeltaTime, int32 Iterations) override;
	virtual void PhysCustom(float DeltaTime, int32 Iterations) override;
	virtual void ProcessLanded(const FHitResult& Hit, float RemainingTime, int32 Iterations) override;
	virtual void HandleImpact(const FHitResult& Hit, float TimeSlice = 0.f, const FVector& MoveDelta = FVector::ZeroVector) override;
	bool bAirWallPending = false;
	bool bGroundWallPending = false;
	virtual void PhysWalking(float DeltaTime, int32 Iterations) override;
	/** Lambo 2B1: the car's walking: the move, the box probe, the 3.9 wall table */
	void PhysWalkingCar(float DeltaTime, int32 Iterations);
	/** Lambo 2B1 (SPEC_LAMBO 3.9): the wall table on one contact (restores V from the contact's VelIn first) */
	void CarWallResponse(const FCarContact& C, float Dt);
	/** the box probe over a move from From to the current place: moves the capsule back to the first hit and records the contact */
	void CarProbeMove(const FVector& From, bool bAir);
	virtual bool StepUp(const FVector& GravDir, const FVector& Delta, const FHitResult& Hit, FStepDownResult* OutStepDownResult = NULL) override;
	virtual void AdjustFloorHeight() override;
	virtual void OnMovementModeChanged(EMovementMode PreviousMovementMode, uint8 PreviousCustomMode) override;
	void PhysJet(float DeltaTime, int32 Iterations);
	bool TryEarlyTouchdown(float DeltaTime, int32 Iterations);
	void JetCollide(const FHitResult& Hit, const FVector& Delta, float DeltaTime);
};
