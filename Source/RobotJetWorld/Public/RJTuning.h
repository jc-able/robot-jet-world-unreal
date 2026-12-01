#pragma once
#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "RJTuning.generated.h"

/** Gameplay switches and numbers. Section [/Script/RobotJetWorld.RJTuning] in Config/DefaultGame.ini.
 *  Read with GetDefault<URJTuning>(). Units: cm, cm/s, s, deg unless the name says otherwise. */
UCLASS(Config = Game, DefaultConfig)
class ROBOTJETWORLD_API URJTuning : public UObject
{
	GENERATED_BODY()
public:
	static const URJTuning& Get() { return *GetDefault<URJTuning>(); }

	// ---- questions box (SPEC 0.1): defaults built, alternatives behind these switches ----
	/** Q1 (b): unfold at once at any jet speed. P40 (JC, Nov 27): this is now the ONLY behaviour (the brake phase is gone);
	 *  the switch is kept for old ini files and ignored */
	UPROPERTY(Config, EditAnywhere, Category = "Switches") bool bUnfoldAtAnySpeed = true;
	/** Q2 (b): standing hop-fold instead of the dash (the hop-fold is always used when the dash is blocked) */
	UPROPERTY(Config, EditAnywhere, Category = "Switches") bool bStandingHopFold = false;
	/** Q5 (b): arcade turning (tight turns at full speed) */
	UPROPERTY(Config, EditAnywhere, Category = "Switches") bool bArcadeTurning = false;
	/** jump [lead addition, switchable] */
	UPROPERTY(Config, EditAnywhere, Category = "Switches") bool bJumpEnabled = true;
	/** wind lines above 100 m/s [lead addition, default off] */
	UPROPERTY(Config, EditAnywhere, Category = "Switches") bool bWindLines = false;
	/** pull-up assist [lead addition] */
	UPROPERTY(Config, EditAnywhere, Category = "Switches") bool bPullUpAssist = true;

	// ---- robot (SPEC 2.1) ----
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float RunSpeed = 2050.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WalkSpeed = 350.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float RunBandMin = 1480.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WalkBandMax = 440.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float Accel = 1000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float Braking = 1400.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float LateralAccelG = 0.6f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float ReversalDeg = 120.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float MaxLeanDeg = 31.f;
	/** VISIBLE lean cap (soft knee from 14 deg): an 8 m robot banking 30 deg reads as falling; the physics keeps 0.6 g */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float MaxVisibleLeanDeg = 20.f;
	/** walk phase = run phase - this (run L footfall at 0.0833 of its cycle, walk L footfall at 0) */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WalkPhaseOffset = 0.0833f;
	/** planted stop: below this speed with no input the robot finishes two steps, then idles */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float StopPlantSpeed = 440.f;
	/** stance-foot lock while turning: max horizontal correction of a planted foot (cm) */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float FootLockMax = 60.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float CapsuleRadius = 160.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float CapsuleHalfHeight = 400.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float StepHeight = 150.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WalkableDeg = 30.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float JumpVz = 750.f;
	// ---- m2: turn-first cornering ----
	/** input more than this off the velocity -> corner: brake (Braking) toward CornerSpeed and turn */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float CornerDeg = 30.f;
	/** back within this of the input -> re-accelerate */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float CornerExitDeg = 15.f;
	/** cornering speed: 0.6 g gives >= 45 deg/s here */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float CornerSpeed = 750.f;
	/** at or below this speed a corner is a walk-speed pivot at PivotRateDeg */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float PivotSpeed = 400.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float PivotRateDeg = 240.f;
	/** lean fades in between these speeds (low-speed corners and pivots stay nearly upright) */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float LeanFadeLo = 400.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float LeanFadeHi = 1400.f;
	// ---- m2: airborne wall hits ----
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WallRestitution = 0.3f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WallTangentKeep = 0.7f;
	/** body roll kick of the impact tumble (deg/s), decays on a spring */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WallTumbleRollKick = 240.f;
	/** m4: the body's facing never steps: it turns toward its target (velocity heading) at most this fast (deg/s) outside the
	 *  walk-speed pivots (9 deg per 60 fps frame; check_rules 13 fails steps > 30 deg per frame) */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float FacingMaxRateDeg = 540.f;
	/** m4: after an air wall hit a rebound more than this off the facing is a backward drift: the robot keeps facing the wall
	 *  (turns against the drift) and lands facing it (heavy, or a wall stagger) */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float BackDriftDeg = 100.f;
	/** m4: a tree trunk (collision profile containing "Trunk") deflects the robot around it: the speed kept along the trunk's
	 *  tangent (head-on: the side the contact is off-centre to), never a stagger or a stop */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float TrunkSlideKeep = 0.85f;
	/** ... then (until the velocity is within CornerExitDeg of the input, at most this long, s) the run swerves back onto the
	 *  input at up to TrunkRecoverRateDeg (deg/s) without the cornering brake; the body keeps facing the input meanwhile */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float TrunkGraceTime = 1.2f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float TrunkRecoverRateDeg = 300.f;
	/** two trunks closer than the capsule (a pocket: a second trunk within 0.25 s): the robot steps out sideways (the same way
	 *  across the input) and holds that step this long (s) before the swerve back */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float TrunkPocketHold = 0.3f;
	// ---- m3: ground wall hits (brief 2) ----
	/** into-wall speed (cm/s) above which a ground hit staggers the robot; below it the robot slides along (sparks + cue
	 *  from GroundWallBrushSpeed) */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float GroundWallStaggerSpeed = 600.f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float GroundWallBrushSpeed = 250.f;
	/** bounce off the wall: this fraction of the into-wall speed, back along the normal (staggering hits only) */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float GroundWallRestitution = 0.3f;
	/** tangential speed kept by a head-on hit (grazes keep ~all of it) */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float GroundWallTangentKeep = 0.85f;
	/** stagger length (s, A_LandLight's absorb) and when the player may turn away from the wall (s) */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WallStaggerTime = 0.55f;
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WallTurnAwayTime = 0.3f;
	/** body kick of a staggering hit: backward pitch (deg/s) per m/s into the wall, + a base */
	UPROPERTY(Config, EditAnywhere, Category = "Robot") float WallKickPitch = 90.f;

	// ---- transforms (SPEC 2.3 / 2.4) ----
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float DashAccel = 1000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float DashBlockedTime = 0.3f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float TakeoffVzLevel = 450.f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float TakeoffVzDive = 620.f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float DiveEdgeDist = 900.f;   // one stride: each foot has take-off points ~9 m apart
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float DiveClearance = 6000.f;
	/** the dive fold's switch point (the jet centroid) must be at least this far past the roof edge */
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float DiveSwitchPastEdge = 300.f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float AirDiveFallSpeed = 500.f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float AirDiveClearance = 3000.f;
	/** P40: unused (no brake phase before the unfold any more; kept so old ini lines still parse) */
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float UnfoldMaxSpeed = 2800.f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float UnfoldBrakeG = 5.f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float UnfoldMinCentroidAGL = 490.f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float FallAirAccel = 250.f;
	/** P40: terminal speed of the VERTICAL fall only (no horizontal air drag: the horizontal speed is held through the
	 *  unfold, the fall and the touchdown) */
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float TerminalSpeed = 4500.f;
	UPROPERTY(Config, EditAnywhere, Category = "Transform") float RightingTime = 0.4f;

	// ---- landing (SPEC 2.5) ----
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float LightMaxVz = 600.f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float HeavyMinVz = 1200.f;
	/** heavy landing only below this horizontal speed (SPEC 2.5 v2.1); 8-12 m/s forward -> light */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float HeavyMaxSpeedH = 800.f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollMinSpeedH = 1200.f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollClearPath = 5000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollMaxSlopeDeg = 8.f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float WadeMaxDepth = 300.f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float WadeMaxSpeed = 900.f;
	/** heavy landing: the remaining forward speed brakes to 0 over this time, feet planted (an impact, not a skid) */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float HeavyBrakeTime = 0.25f;
	/** m3 brief 7: a fast landing (>= RollMinSpeedH forward) without room for the roll is a forward stumble: the run in phase,
	 *  the speed shed linearly over this time (feet planted, no skid), then run or idle */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float StumbleTime = 1.0f;
	/** the stumble ends (back to the normal run / planted stop) below this speed with input held, or WalkBandMax without */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float StumbleExitSpeed = 750.f;
	/** m3 brief 4: the spawn fade waits at most this long (real s) for the character textures / materials */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float LookWaitMax = 10.f;
	// ---- P40: the roll carries the friction ----
	/** a roll landing faster than this (cm/s) decelerates DURING the roll (friction from the first roll contact, the
	 *  hand plant) and repeats the shoulder roll while it is still faster at the end of a roll (the roll chain); at or below
	 *  it the roll keeps its touchdown speed exactly (as before). 28 m/s = A_LandRoll's top rate 1.4 x 20.5: the get-up's
	 *  planted feet never skid */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollChainSpeed = 2800.f;
	/** roll friction (cm/s^2) = RollFrictionBase + RollFrictionPerSpeed x speed: 80 m/s -> run speed in ~1.4 s of
	 *  rolling, 150 m/s in ~2.6 s, 300 m/s in ~4.4 s; it stops at RunSpeed (the run continues at run speed) */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollFrictionBase = 3000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollFrictionPerSpeed = 0.25f;
	/** the repeated part of A_LandRoll (clip s): at LoopEnd (the roll done, before the get-up plant 0.708) a roll still
	 *  faster than RollChainSpeed crossfades back to LoopStart (the dive toward the hand plant 0.417) over RollChainBlend */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollChainLoopStart = 0.30f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollChainLoopEnd = 0.69f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollChainBlend = 0.12f;
	/** touchdown -> hand plant plays at v / carrier up to this rate: the planted landing foot does not skid up to ~165 m/s;
	 *  above, it slides for < 2 frames (a higher rate drops the body > 1 m in one frame: SPEC rule 8) */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollDiveRateMax = 8.f;
	/** the roll segments play at v / carrier clamped to [RollRateMin, RollRateMax] (the old 0.58-1.4) */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollRateMin = 0.58f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float RollRateMax = 1.4f;
	/** landing dust: assumed cloud top per unit of the NS_LandDust Scale (cm); Scale is capped so the cloud stays below the camera */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float DustRisePerScale = 400.f;
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float DustMaxScale = 2.f;
	/** dusty touchdowns pull the camera back / up by this fraction for ~1 s */
	UPROPERTY(Config, EditAnywhere, Category = "Landing") float DustCamPull = 0.25f;

	// ---- jet (SPEC 2.2) ----
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetMinSpeed = 2000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetCruise = 8000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetMaxSpeed = 20000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetBoostAccel = 1800.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetBrakeAccel = 1200.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetCruiseEase = 600.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetTurnRateDeg = 50.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetRollRateDeg = 200.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetSphereRadius = 300.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float NoseSphereRadius = 160.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float NoseSphereAhead = 400.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float DiveThrust = 1800.f;
	// ---- P40: afterburner + sonic boom ----
	/** JetMaxSpeed (200 m/s) is the top of normal flight; boost held (W / Shift / RT) = the AFTERBURNER stage, accelerating
	 *  toward AfterburnerMaxSpeed (400 m/s = Mach 1.17) at AfterburnerAccel; released above JetMaxSpeed the jet slows back at
	 *  JetOverspeedDecel, then eases to cruise */
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float AfterburnerMaxSpeed = 40000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float AfterburnerAccel = 3000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float JetOverspeedDecel = 2000.f;
	/** NS_Afterburner Level on the afterburner stage: AfterburnerLevel at <= JetMaxSpeed rising to AfterburnerLevelMax at
	 *  AfterburnerMaxSpeed (normal flight stays <= 1) */
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float AfterburnerLevel = 2.3f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float AfterburnerLevelMax = 2.8f;
	/** sonic boom when the speed crosses this upward (cm/s); re-armed below SonicRearmSpeed */
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float SonicSpeed = 34300.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float SonicRearmSpeed = 33000.f;
	/** NS_VaporCone around the jet's mid-body for this long (s) */
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float VaporConeTime = 0.6f;
	/** sonic boom camera shake: peak amplitude (deg) and length (s), on top of a camera kick */
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float BoomShakeDeg = 1.6f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float BoomShakeTime = 0.7f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float SoftCeiling = 300000.f;
	UPROPERTY(Config, EditAnywhere, Category = "Jet") float SoftEdge = 780000.f;

	// ---- camera (SPEC 2.6) ----
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float RobotArm = 1400.f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float RobotHeight = 480.f;
	/** Lambo phase 2A2 (SPEC_LAMBO 3.3): the scale of the body-sized camera literals of RJCharacterCamera.cpp (CamMin, HideDist,
	 *  the leaf cone, FollowGateLen, the 20 m fall arm, the pivot heights 120 / 150, the lag clamp 300 / 500 / 150, the enclosure
	 *  probes 150, the HideDist + 150 / + 400 margins, the hide-body segment -300 .. +330). Jet 1.0 (today's literals exactly);
	 *  the car robot's def sets s = H / 8 (0.6114 at H 4.891). The RJLook test overrides (-rjlook=cammin=...) are scaled too */
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float CamLenScale = 1.f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float RobotFovH = 69.f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float JetArm = 1200.f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float JetHeight = 400.f;
	/** drone follow: swing the camera yaw behind the velocity after this much movement input ... */
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float FollowAfterMove = 0.5f;
	/** ... and this long without look input (mouse / right stick always wins while used) */
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float FollowAfterLook = 1.5f;
	/** peak swing rate (deg/s), eased in over FollowEaseIn s and out with FollowGain (1/s) near the target */
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float FollowRateDeg = 90.f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float FollowEaseIn = 0.25f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float FollowGain = 4.5f;
	/** the move input is latched in world space; it re-latches when the stick turns more than this (or is released) */
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float MoveRelatchDeg = 30.f;
	/** reversal from a standstill (input > ReversalDeg from the facing): the follow swing starts after this and runs at
	 *  FastFollowRateDeg, so the camera is behind the robot after ~1.3 s */
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float FastFollowDelay = 0.1f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float FastFollowRateDeg = 220.f;
	// ---- m2: exposure (camera post-process overrides; EV100 with the extended luminance range) ----
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float ExposureBiasStreet = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float ExposureBiasHigh = -0.5f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float ExposureMinEV = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float ExposureMaxEV = 8.f;

	// ==== P44-controls (SPEC v3 1, 2, 4; stubbed by cpp_combat's Step 0 with the spec's numbers; cpp_controls owns this
	// block and wires / changes it) ====
	// Existing keys the P44 default changes are set in Config/DefaultGame.ini (P44-controls block): Accel 3000, Braking 4000,
	// FacingMaxRateDeg 720, PivotRateDeg 720, MaxVisibleLeanDeg 0, JetCruise 7000, JetMaxSpeed 18000, JetMinSpeed 2500,
	// JetArm 1500. The Heavy scheme reads the Heavy* copies of the old values below.
	/** 0 = Normal (P44 default: velocity turns toward the input at TurnRate(v), pivots on reversals), 1 = Heavy (the old SPEC 2.1
	 *  turn-first cornering, LateralAccelG / CornerDeg / CornerSpeed / ReversalDeg) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") int32 MoveScheme = 0;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float TurnRateWalkDeg = 720.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float TurnRateRunDeg = 300.f;
	/** from a standstill (below PivotSpeed): face-and-go at this rate with the acceleration already on */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float StandTurnRateDeg = 600.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PivotEnterDeg = 135.f;
	/** a reversal is a run pivot only above this speed (cm/s); slower it is a plain fast turn */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PivotEnterSpeed = 800.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PivotKeepFrac = 0.45f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PivotShedTime = 0.15f;
	/** the last part of a stop (below StopSoftSpeed, cm/s) brakes at StopSoftBraking (cm/s^2): an 8 m robot does not slam to
	 *  a stop from a walk (run -> stop stays ~0.58 s; landings rule 9: <= 25 m/s^2) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float StopSoftSpeed = 480.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float StopSoftBraking = 2400.f;
	/** corners 60-135 deg: the target speed dips by at most this fraction */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float CornerLossMax = 0.1f;
	/** Normal scheme: 0 = brake straight to a stop at Braking (run -> stop ~0.5 s; rule 16 wants <= 0.6 s incl. any creep);
	 *  > 0 = the old two-footfall creep capped at this long (s). Heavy keeps its two footfalls / 1.2 s */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float StopPlantMaxTime = 0.f;
	/** visible lean (J2): 0 by default (MaxVisibleLeanDeg 0 in the ini); when set, only above LeanMinSpeed on turns lasting
	 *  longer than LeanMinTurnTime (s), eased at LeanEaseRate (1/s) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float LeanMinTurnTime = 0.3f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float LeanMinSpeed = 1500.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float LeanEaseRate = 3.f;
	/** the small pitch into acceleration / braking (deg) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float LeanPitchMaxDeg = 3.5f;
	/** 0 = Live (the stick through the live camera yaw every frame), 1 = Latched (the old SPEC 2.6 latch) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") int32 OnFootInputFrame = 0;
	/** pad analog speed bands on the dead-zone-rescaled stick (0.47 / 0.88 = raw 0.55 / 0.9 with the 0.15 radial dead zone):
	 *  below PadWalkStick = walk PadWalkSpeeds.X..Y, up to PadRunStick = jog PadJogSpeeds.X..Y, above = RunSpeed */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PadWalkStick = 0.47f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PadRunStick = 0.88f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") FVector2D PadWalkSpeeds = FVector2D(250.f, 440.f);
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") FVector2D PadJogSpeeds = FVector2D(800.f, 1400.f);
	/** on-foot lazy follow (OnFootCameraFollow = Lazy): yaw only, at most this rate, after this long without look input, only
	 *  while the stick is within the cone of straight forward (never while a sideways / back input is held) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float OnFootFollowRateDeg = 50.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float OnFootFollowDelay = 2.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float OnFootFollowConeDeg = 10.f;
	// Heavy scheme (the old SPEC 2.1 numbers)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float HeavyAccel = 1000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float HeavyBraking = 1400.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float HeavyPivotRateDeg = 240.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float HeavyMaxVisibleLeanDeg = 20.f;
	// jet (Standard scheme, throttle, camera, assists)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float StandardBankDeg = 65.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float StandardBankMaxDeg = 75.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float LevelRateMaxDeg = 150.f;
	/** bank servo gain (1/s): roll rate = gain x bank error (first order: no overshoot), capped at LevelRateMaxDeg */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float BankGain = 5.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PadYawRateDeg = 15.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PitchCurveExp = 1.6f;
	/** TurnRate(v): deg/s at 25-100 m/s, 200 m/s, 400 m/s */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") FVector JetTurnRateCurve = FVector(60.f, 45.f, 25.f);
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float HighGTurnScale = 1.4f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float HighGBleed = 1500.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PitchLevelOffDeg = 12.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PitchLevelOffRate = 10.f;
	/** RT 0..ThrottleMaxStick = target speed cruise .. JetMaxSpeed; above AfterburnerTrigger held AfterburnerHold s = afterburner */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float ThrottleMaxStick = 0.85f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float AfterburnerTrigger = 0.9f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float AfterburnerHold = 0.25f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float ClimbBleedScale = 0.5f;
	/** an RT used for firing within this long before a fold does not carry over as throttle (s) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float FireRelatchTime = 0.5f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float KbmBankPerDeg = 6.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float KbmBankMaxDeg = 80.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float KbmBankDeadDeg = 2.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") FVector KbmRollPD = FVector(5.f, 0.35f, 180.f);
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") FVector KbmPitchPD = FVector(4.f, 0.3f, 60.f);
	/** the mouse aim's small rudder correction (1/s, cap deg/s) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") FVector2D KbmYawP = FVector2D(1.5f, 10.f);
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float AimMaxOffNoseDeg = 40.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float MouseModeSwitchDeg = 2.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float JetCamTau = 0.15f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float JetCamRollFrac = 0.3f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PullUpSweepRadius = 300.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PullUpHorizon = 2.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PullUpMaxG = 3.f;
	/** the assist also acts with the stick neutral from this sink rate down (cm/s, negative) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Controls") float PullUpNeutralVz = -800.f;
	// ==== P44-controls end ====

	// ==== P44-combat (SPEC v3 5-9; cpp_combat) ====
	// health (7.1)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float PlayerMaxHP = 300.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyMaxHP = 120.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float RegenRate = 40.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float RegenDelay = 4.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float GetUpInvuln = 1.5f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float RespawnInvuln = 3.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float RespawnDelay = 3.f;
	/** Q4: the player can die (burst + respawn); -rjgod turns it off */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") bool bPlayerCanDie = true;
	// blaster (5.3)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BlasterDamage = 12.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BlasterRate = 6.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BlasterRange = 150000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BlasterHeatPerShot = 9.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BlasterCoolRate = 35.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BlasterCoolDelay = 0.4f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BlasterOverheatTime = 1.5f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BlasterDeployTime = 0.15f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BlasterTracerSpeed = 60000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MagnetMouseDeg = 1.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MagnetPadDeg = 3.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float AimSnapDeg = 8.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float AimSnapTime = 0.15f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float AimFriction = 0.5f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float AimArm = 900.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float AimFovH = 55.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float AimSensScale = 0.6f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float TorsoTwistMaxDeg = 70.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float RecoilDeg = 0.3f;
	// melee (5.2)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") FVector PunchDamage = FVector(10.f, 15.f, 30.f);
	/** fallback timing when the clips are missing: length / hit event (s) per hit */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") FVector PunchLength = FVector(0.45f, 0.5f, 0.6f);
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") FVector PunchHitT = FVector(0.16f, 0.18f, 0.22f);
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float ComboRecover = 0.35f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float ComboReset = 0.8f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MeleeSweepRadius = 140.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") FVector MeleeFallback = FVector(250.f, 450.f, 550.f);   // radius, ahead, up
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MeleeMagnetRange = 1200.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MeleeMagnetConeDeg = 50.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MeleeLungeSpeed = 1000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MeleeArriveDist = 375.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MeleeBrakeSpeed = 600.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MeleeBrakeTime = 0.2f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float HitStopTime = 0.05f;
	// jet guns (6.1)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float JetGunRate = 20.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float JetGunDamage = 5.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float JetGunRange = 150000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float JetGunSpinUp = 0.12f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float JetGunOverheatAfter = 6.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float JetGunOverheatTime = 2.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float JetGunAimConeDeg = 4.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float JetGunMagnetDeg = 3.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") int32 JetTracerEvery = 3;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float JetTracerSpeed = 120000.f;
	// missiles (6.2, phase 2)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") bool bMissiles = false;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileLockDeg = 20.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileLockRange = 250000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileLockTime = 1.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileNav = 3.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileTurnDeg = 35.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileAccel = 1500.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileMaxSpeed = 45000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileLife = 6.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileFuse = 1200.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileDamage = 70.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileSplash = 1500.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float MissileReload = 4.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") int32 MissileReady = 2;
	// hitbox (6.3): half extents (cm) on MeshPivot, channel RJWeapon only
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") FVector JetHitbox = FVector(420.f, 390.f, 100.f);
	/** robot: half depth (forward), half width, half height; the 8 m robot's shoulders are ~4 m wide (spec ~180 x 120 x 400) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") FVector RobotHitbox = FVector(180.f, 200.f, 400.f);
	// crash (9)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashMinAngleDeg = 25.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashMinNormalSpeed = 1500.f;
	/** Q5: steep terrain (landscape) hits crash too */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") bool bCrashOnTerrain = true;
	/** Q6: a transform press may re-fold during the face-up fall */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") bool bCrashRefoldInAir = false;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashDamage = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashHitStop = 0.06f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashKickDeg = 2.5f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashOutNormalFrac = 0.2f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashOutNormalMax = 600.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashTangentKeep = 0.3f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashTangentMax = 800.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashHorizMax = 800.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashVzMax = 300.f;
	/** the capsule is pushed out to at least this far from the wall at the impact (cm; the face-up body's feet reach ~4 m) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashWallClear = 450.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashUnfoldRate = 1.8f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashTwistTime = 0.6f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashTwistMin = 0.35f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashAirAccel = 100.f;
	/** A_LandBack play rate (the clip is already the 0.9 s of SPEC v3 9.3: x1.4 is in it) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashLandRate = 1.0f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashLandTime = 0.9f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashSlideMax = 200.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashSlideTime = 0.35f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashLieTime = 0.4f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashGetUpTime = 2.0f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashGetUpInputT = 0.4f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashCamArm = 2000.f;
	/** fallback poses: the face-up body's back this high above the capsule bottom (cm) */
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float CrashBackHeight = 100.f;
	// roll types (8)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float RollRateJitter = 0.08f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float RollYawJitterDeg = 4.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") FVector2D RollBlendRange = FVector2D(0.10f, 0.14f);
	// enemies (7)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") int32 EnemyCount = 4;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyActivateDelay = 30.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyBlasterDamage = 8.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyBlasterRate = 3.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyAimErrDeg = 2.5f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyAimErrPer100 = 3.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyJetGunDamage = 3.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") int32 EnemyMaxShooters = 2;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyRespawnDelay = 20.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyRespawnMinDist = 150000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyPatrolSpeed = 9000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") FVector2D EnemyPatrolAGL = FVector2D(30000.f, 60000.f);
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyEngageRange = 200000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyFireConeDeg = 8.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyFireRange = 90000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") FVector2D EnemyBurst = FVector2D(1.2f, 1.5f);   // on, off (s)
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyFloorAGL = 8000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyBreakAGL = 15000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyTailTime = 8.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyGroundAssaultAfter = 6.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyRoofGuardRange = 60000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float EnemyAnimRange = 30000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P44 Combat") float BurstRange = 60000.f;
	// ==== P44-combat end ====
	// ==== P46-anim (p46_anim): one continuous locomotion blend, stop / start feet, settle steps, first-roll pace ====
	/** with input held the idle share is gone at this smoothed speed (cm/s): the walk cycle runs from the first movement */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float LocoIdleOutSpeed = 40.f;
	/** without input the idle share grows from LocoStopIdleSpeed down to LocoIdleFullSpeed (cm/s) */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float LocoStopIdleSpeed = 250.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float LocoIdleFullSpeed = 15.f;
	/** largest change of any locomotion weight per second (5.4 = 9 % per 60 fps frame); IdleIn = the stop's settle into idle */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float LocoBlendRate = 5.4f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float LocoIdleInRate = 3.f;
	/** the walk / run phase runs at v / blended stride (planted feet keep their place), at most this x the clips' own rate */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float LocoMaxRateMul = 1.6f;
	/** standing: stance lock cap (cm); a locked foot farther than SettleStepMin from the idle stance steps there (lift, time) */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float FootLockIdleMax = 260.f;
	/** moving (the locomotion blend): the stance lock cap (cm; a full-rate run turn moves a planted foot ~1 m off the clip's) */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float FootLockLocoMax = 160.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float SettleStepMin = 20.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float SettleStepLift = 28.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float SettleStepTime = 0.34f;
	/** the first roll of a fast (> RollChainSpeed) landing: dive rate cap, so R1 plays to its chain point at a visible pace */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float RollFirstDiveRateMax = 2.0f;
	/** each repeat's chain-out point jitters by +- this (clip s) */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Anim") float RollChainOutJitter = 0.03f;
	// ==== P46-anim end ====

	// ==== P46-cam (p46_cam_ai): aim / hip-fire shoulder camera, melee two-shot, enemy jet gun passes ====
	/** aim (RMB / LT): over-the-right-shoulder view: arm length, right / up shift of the view (cm), FOV, ease in / out (s) */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float AimCamArm = 1300.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float AimCamSide = 450.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float AimCamUp = 250.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float AimCamFov = 62.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float AimCamEaseIn = 0.25f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float AimCamEaseOut = 0.3f;
	/** aim start without look input: a view lower than this pitch eases up to it (the reticle off the ground) */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float AimCamPitch = -8.f;
	/** while aiming, a standing robot turns its body toward the aim beyond this yaw (the twist takes the rest) */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float AimBodyTurnDeg = 25.f;
	/** hip fire (no aim): a lighter shoulder offset while firing, back HipCamHold s after the last shot */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float HipCamArm = 1350.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float HipCamSide = 260.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float HipCamUp = 80.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float HipCamHold = 1.0f;
	/** melee two-shot: view angle to the player -> target line (deg), pitch, arm range (cm), the hold after a knocked-down target
	 *  stands again (s), the longest two-shot (s) */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float MeleeCamAngle = 70.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float MeleeCamPitch = -13.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") FVector2D MeleeCamArm = FVector2D(1400.f, 3200.f);
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float MeleeCamHoldLie = 0.6f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Camera") float MeleeCamMaxHold = 7.f;
	/** enemy jet gun passes (SPEC v3 7.3 / P46): gun range, attack speed, fire cone, burst on / off, break distance and time,
	 *  extend distance before the next run, the lowest pass height (AGL) and steepest dive, passes before a ground assault */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") float EnemyGunRange = 80000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") float EnemyPassSpeed = 13000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") float EnemyPassConeDeg = 12.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") FVector2D EnemyPassBurst = FVector2D(0.9f, 0.45f);
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") float EnemyPassBreakDist = 25000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") float EnemyPassBreakTime = 2.0f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") float EnemyPassExtendDist = 80000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") float EnemyPassFloorAGL = 9000.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") float EnemyPassMaxDiveDeg = 22.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Enemies") int32 EnemyPassesBeforeAssault = 2;
	// ==== P46-cam end ====
	// ==== P46-repair (p46_repair: the v9 check / critic findings) ====
	/** run pivot as a plant and push (critic_controls: a 0.23 s spin at 720 deg/s with the planted foot skidding 1.2-1.4 m):
	 *  the velocity keeps its heading (<= PivotPlantRateDeg) while it sheds to PivotPlantSpeed in ~PivotPlantTime (the stance
	 *  foot holds, as on a stop), then turns at PivotTurnRateDeg at that speed until within PivotPushDeg of the input, then
	 *  pushes off with the normal acceleration */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Repair") float PivotPlantSpeed = 300.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Repair") float PivotPlantTime = 0.2f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Repair") float PivotPlantRateDeg = 60.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Repair") float PivotTurnRateDeg = 420.f;
	UPROPERTY(Config, EditAnywhere, Category = "P46 Repair") float PivotPushDeg = 40.f;
	/** the run's own torso roll is scaled by this (critic_controls: the run clip rolls the chest +-10 deg each stride, which
	 *  reads as the side-to-side rocking JC called unnatural; SPEC v3 Q8's lever 9.4 -> ~5 deg) */
	UPROPERTY(Config, EditAnywhere, Category = "P46 Repair") float RunTorsoRollScale = 0.5f;
	// ==== P46-repair end ====
	// ==== P47-crash (p47_crash: crash physics, JC P46 / P47; docs/briefs/p47_crash.md) ====
	/** the P47 crash physics (impact bounce by restitution + Coulomb friction, back-first fall, limb dynamics, friction slide);
	 *  false = the P44 crash (fixed push-off) */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") bool bCrashPhysics = true;
	/** restitution of the crumpling robot: the bounce speed off the surface = CrashBounceA * |v_n|^CrashBounceP (m/s), i.e.
	 *  e = bounce / |v_n| (P47-repair, the brief's lower end now that the air drag alone carries the bounce: 80 m/s head-on ->
	 *  4.2 m/s back, 200 -> 8.5, 250 -> 10.1; monotonic; was 0.1825 / 0.756 = 5.0 / 10.0 / 11.8) */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashBounceA = 0.144f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashBounceP = 0.77f;
	/** Coulomb friction at the hit: the tangential speed loses min(|v_t|, mu (1 + e) |v_n|) */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashFrictionMu = 0.4f;
	/** the upward part of the post-impact velocity is capped (cm/s; a climbing hit does not hop over the building) */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashBounceUpMax = 1500.f;
	/** the spread body's air drag after the bounce: quadratic along the velocity (terminal speed, cm/s) + an optional linear
	 *  horizontal damping (1/s). P47-repair (check v11: CrashDragH 2.0 braked the horizontal speed to ~0 within ~1.2 s, so every
	 *  crash from 100 m became the same vertical drop at any impact speed; the 60 deg 234 m/s case braked at 41 g): 0 = the air
	 *  drag alone (a 234 m/s 60 deg hit now carries ~330 m along the wall and lands at ~26 m/s, head-on 75 / 145 / 234 m/s lands
	 *  ~20 / 32 / 45 m out, with 3 / 5 / 6.5 m/s left for the slide) */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashDragTerminal = 4500.f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashDragH = 0.f;
	/** the emergency unfold's length after the hit stop (s; A_UnfoldFall played at its length / this, stage swaps kept) and the
	 *  crossfade into the fall clip */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashUnfoldTime = 0.26f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashFallBlend = 0.25f;
	/** back-first frame: the back follows the velocity direction (exponential rate 1/s, <= max deg/s); the head turns about the
	 *  velocity toward "away from the surface / up" (<= deg/s: no flips); the last CrashGroundAlignTime s before the predicted
	 *  touchdown the back turns toward straight down (the back lands first) */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashBackRate = 14.f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashBackMaxDeg = 360.f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashHeadMaxDeg = 200.f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashGroundAlignTime = 0.6f;
	/** limb dynamics (arms / legs as damped pendulums pushed to trail by the air): natural frequency w = W0 + Wv * speed (rad/s,
	 *  speed in m/s, <= WMax), damping ratio, turbulence (rad/s^2 per m/s, <= max), weight of the trailing pose over the clip */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbW0 = 7.f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbWv = 0.12f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbWMax = 14.f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbZeta = 0.35f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbFlail = 0.7f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbFlailMax = 30.f;
	/** the hit's shock on the limbs: extra turbulence (rad/s^2 per m/s of the impact's normal speed), decaying with the time
	 *  constant CrashLimbShockTau0 + CrashLimbShockTauV * |v_n| (s, |v_n| in m/s; P47-repair: a harder hit throws the limbs harder
	 *  and keeps them flailing longer: 75 / 145 / 234 m/s head-on -> 1.0 / 1.56 / 2.27 s; was 0.08 and a fixed 0.8 s) */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbShock = 0.14f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbShockTau0 = 0.4f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbShockTauV = 0.008f;
	/** P47-repair (check v11: a terrain hit skimmed UPRIGHT ~1 m over the ground for 1 s, back to the nearly horizontal travel):
	 *  after a ground / terrain hit the back faces the travel tilted this far below the horizontal (deg): the robot skims on its
	 *  back, limbs up and trailing, instead of standing in the air */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashGroundBackTiltDeg = 22.f;
	/** P47-repair (rule 27 h, check v11: a foot 30 m/s over the torso 0.2 s after the touchdown): the trailing limbs hand over to
	 *  A_LandBack over this time (s, smoothstep; was 0.2 s linear) */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbOutTime = 0.4f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashLimbWeight = 0.85f;
	/** the slide on the back after the touchdown: friction deceleration mu * g plus a ploughing / tumbling loss CrashSlideDragK v^2
	 *  (1/cm; P47-repair: no hard speed cap any more (18 m/s cut every fast touchdown to the same slide); 0.0003 = 0.03 /m:
	 *  6.6 / 27 / 63 m/s -> ~3.3 / 26 / 51 m in ~1.1 / 2.6 / 3.2 s), safety cap (cm/s) */
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashSlideMu = 0.6f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashSlideDragK = 0.0003f;
	UPROPERTY(Config, EditAnywhere, Category = "P47 Crash") float CrashSlideSpeedMax = 10000.f;
	// ==== P47-crash end ====
};
