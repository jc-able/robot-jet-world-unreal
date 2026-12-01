// ARJCharacter: camera rigs (SPEC 2.6) and exposure by altitude.
#include "RJCharacter.h"
#include "RobotJetWorld.h"
#include "RJMovement.h"
#include "RJTuning.h"
#include "RJCombatComponent.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Engine/LocalPlayer.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Engine.h"
#include "UnrealClient.h"
#include "GameFramework/PlayerController.h"
#include "SceneView.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"

// ---- m3_look: the film's look in the game (camera post-process, exposure, robot fill/kick). Defaults = the tuned values;
// -rjlook=key=value:key=value overrides them for tuning runs (keys below). World-light keys (sun, sky, fogd) are test-only:
// the shipped values live in the map (Tools/ue/content/build_world.py, step look).
namespace RJLook
{
	struct FLook
	{
		float WhiteTemp = 5600.f, WhiteTint = 0.f;               // measured: 6800 (old) -> sepia; 5600 matches the film's roof
		float Sat = 0.95f, Contrast = 1.04f, Gamma = 1.f;
		float ShadowR = -0.004f, ShadowG = -0.002f, ShadowB = 0.006f;   // ColorOffsetShadows (film ASC-CDL offset: blue shadows)
		float GainHiR = 1.f, GainHiG = 1.f, GainHiB = 1.f;
		float Bloom = 0.3f, BloomThr = 1.0f, Vignette = 0.25f, Fringe = 0.25f;
		// m4: EvMin -2 -> -0.75: a building's shade no longer auto-exposes ~1.5 EV up (the shaded robot read pale silver-blue,
		// luma ~75; -0.5 measured 34 with the scene mean 85-92 -> 45-56, the film's canyon frames are 41-64); sunlit
		// street / roof frames never reach the floor (film run unchanged at -0.5)
		float EvMin = -0.75f, EvMax = 8.f, BiasStreet = -0.1f, BiasHigh = -0.6f;
		float Fill = 11.5f, Kick = 5.75f;                // lux at full (backlit, open sky); sun = 10 lux in the map (film: sun 4.6, fill 2.3, kick 1.4)
		                                                 // m4: 8 / 4 -> 11.5 / 5.75 (roof robot luma 53-56 -> 63-65; film ~72)
		float FillPitch = -33.6f, KickPitch = -43.6f;
		float Indirect = -1.f;                           // PP IndirectLightingIntensity (< 0 = leave)
		float Sun = -1.f, Sky = -1.f, FogD = -1.f;       // test-only world overrides (< 0 = leave the map's value)
		float SunR = -1.f, SunG = -1.f, SunB = -1.f, SkyR = -1.f, SkyG = -1.f, SkyB = -1.f, Cloud = -1.f, FogStart = -1.f;
		float Mie = -1.f, SkyLum = -1.f, FogMaxOp = -1.f, FogInsc = -1.f, Rayleigh = -1.f, Aps = -1.f, FogFall = -1.f;
		float CamMin = 900.f;                            // camera collision: shortest arm before swinging up / turning away (cm; m4 650 -> 900)
		// m4_look: camera jam after landings next to walls
		float HideDist = 300.f;                          // hide the robot when the camera is closer than this to its body surface (cm)
		float YawPush = 1.f, YawPushRate = 110.f;        // turn the rig away from a wall that blocks the arm (deg/s)
		float CamDbg = 0.f;                              // 1 = per-frame camera collision log (RJTEST cam ...)
		// m4_look: street-level robot/jet light. The street auto-exposes ~2.5 EV above the roof (exposure 1.0-1.2 vs 0.2), so
		// the fixed fills read ~3x too bright there. Fallback scale (no exposure readback): the sky openness around the robot,
		// K = lerp(StreetMul, 1, smoothstep(OpenLo, OpenHi, openness)).
		// measured openness (film scenario): roof 1.0, tower dive 0.6-0.9, avenue 0.4-0.6
		float StreetMul = 0.1f, OpenLo = 0.65f, OpenHi = 0.95f;
		float SunSideMul = 1.f;                          // extra fill scale when the camera sees the robot's sunlit side (Back = 0)
		// m4_look (preferred, render runs): scale the fills by the ACTUAL auto exposure read back from the renderer, so their
		// on-screen strength stays what it is on the roof (ExpRef = the roof's exposure multiplier; K = (ExpRef / E)^ExpAlpha
		// clamped to [ExpKMin, 1]). Openness above is the fallback when no exposure is available (-nullrhi). ExpRef <= 0 = off.
		// measured (film scenario): roof 0.19-0.21, tower dive 0.5-1.0, avenue 1.0-1.2 -> K ~0.11 at street level (the
		// openness tuning's 0.1); forest_run robot luma 129-140 -> 39-77 (openness left the forest at K = 1)
		float ExpRef = 0.2f, ExpAlpha = 1.3f, ExpKMin = 0.06f;
		// m4_look: leaves between the camera and the robot fade (M_Leaves reads MPC_RJLook): cone radius near the camera /
		// at the robot (cm), soft edge (cm), how far in front of the robot centre the cone stops (cm)
		float LeafR0 = 150.f, LeafR1 = 480.f, LeafSoft = 160.f, LeafStop = 120.f;
		// m5_fix: the drone follow does not swing the arm into a wall (1 = on); a camera arm pulled in short of CamMin eases
		// back out at LenOutShort (1/s; 3 = the old rate everywhere)
		float FollowGate = 1.f, LenOutShort = 5.f;
		float FollowGateLen = 1250.f;                    // the follow holds rather than step the probe reach below this (cm)
	};
	static FLook GLook;
	static TWeakObjectPtr<ADirectionalLight> GSun;
	static float GShade = 0.f;
	static bool GParsed = false;
	// per-player camera state that the header does not carry (m4_look: one local player; reset when the pawn changes)
	static TWeakObjectPtr<const AActor> GOwner;
	static FVector GLagPivot = FVector::ZeroVector;  // own camera lag (the spring arm's lag is off): validated against geometry
	static FVector GCamAt = FVector::ZeroVector;     // this frame's camera position (leaf fade cone)
	static float GOpen = 1.f, GOpenNow = 1.f, GOpenNext = 0.f;
	static float GEnclosedT = 0.f;                   // time the pivot has been enclosed by geometry (camera holds its arm)
	static float GFollowHeldT = 0.f;                 // m5_fix: how long the drone follow has been held at a wall's edge
	static float GExp = -1.f;                        // smoothed auto-exposure multiplier read back from the renderer (< 0 = none)
	/** the player's last eye-adaptation exposure (the renderer reads it back for pre-exposure); <= 0 when not available */
	static float ReadExposure(const APawn* Pawn)
	{
		const APlayerController* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
		ULocalPlayer* LP = PC ? PC->GetLocalPlayer() : nullptr;
		UWorld* W = Pawn ? Pawn->GetWorld() : nullptr;
		if (!LP || !LP->ViewportClient || !LP->ViewportClient->Viewport || !W || !W->Scene) return -1.f;
		FSceneViewFamilyContext Family(FSceneViewFamily::ConstructionValues(LP->ViewportClient->Viewport, W->Scene, LP->ViewportClient->EngineShowFlags).SetRealtimeUpdate(true));
		FVector Loc; FRotator Rot;
		FSceneView* V = LP->CalcSceneView(&Family, Loc, Rot, LP->ViewportClient->Viewport);
		return (V && V->State) ? V->State->GetLastEyeAdaptationExposure() : -1.f;
	}
	static TWeakObjectPtr<UMaterialParameterCollection> GMPC;
	static bool GMPCTried = false;
	static void Parse()
	{
		if (GParsed) return;
		GParsed = true;
		FString Str;
		if (!FParse::Value(FCommandLine::Get(), TEXT("-rjlook="), Str, false)) return;
		TArray<FString> Items;
		Str.ParseIntoArray(Items, TEXT(":"));
		FLook& L = GLook;
		TMap<FString, float*> K = {
			{TEXT("wt"), &L.WhiteTemp}, {TEXT("tint"), &L.WhiteTint}, {TEXT("sat"), &L.Sat}, {TEXT("con"), &L.Contrast},
			{TEXT("gam"), &L.Gamma}, {TEXT("shr"), &L.ShadowR}, {TEXT("shg"), &L.ShadowG}, {TEXT("shb"), &L.ShadowB},
			{TEXT("hir"), &L.GainHiR}, {TEXT("hig"), &L.GainHiG}, {TEXT("hib"), &L.GainHiB},
			{TEXT("bloom"), &L.Bloom}, {TEXT("bthr"), &L.BloomThr}, {TEXT("vig"), &L.Vignette}, {TEXT("fringe"), &L.Fringe},
			{TEXT("evmin"), &L.EvMin}, {TEXT("evmax"), &L.EvMax}, {TEXT("bias"), &L.BiasStreet}, {TEXT("biashi"), &L.BiasHigh},
			{TEXT("fill"), &L.Fill}, {TEXT("kick"), &L.Kick}, {TEXT("fillp"), &L.FillPitch}, {TEXT("kickp"), &L.KickPitch},
			{TEXT("gi"), &L.Indirect}, {TEXT("sun"), &L.Sun}, {TEXT("sky"), &L.Sky}, {TEXT("fogd"), &L.FogD},
			{TEXT("cammin"), &L.CamMin}, {TEXT("sunr"), &L.SunR}, {TEXT("sung"), &L.SunG}, {TEXT("sunb"), &L.SunB},
			{TEXT("skyr"), &L.SkyR}, {TEXT("skyg"), &L.SkyG}, {TEXT("skyb"), &L.SkyB}, {TEXT("cloud"), &L.Cloud}, {TEXT("fogs"), &L.FogStart},
			{TEXT("mie"), &L.Mie}, {TEXT("skylum"), &L.SkyLum}, {TEXT("fogo"), &L.FogMaxOp}, {TEXT("fogi"), &L.FogInsc}, {TEXT("ray"), &L.Rayleigh},
			{TEXT("aps"), &L.Aps}, {TEXT("fogf"), &L.FogFall},
			{TEXT("hide"), &L.HideDist}, {TEXT("yawpush"), &L.YawPush}, {TEXT("yawrate"), &L.YawPushRate}, {TEXT("camdbg"), &L.CamDbg},
			{TEXT("street"), &L.StreetMul}, {TEXT("openlo"), &L.OpenLo}, {TEXT("openhi"), &L.OpenHi}, {TEXT("sunside"), &L.SunSideMul},
			{TEXT("expref"), &L.ExpRef}, {TEXT("expa"), &L.ExpAlpha}, {TEXT("expkmin"), &L.ExpKMin},
			{TEXT("leafr0"), &L.LeafR0}, {TEXT("leafr1"), &L.LeafR1}, {TEXT("leafsoft"), &L.LeafSoft}, {TEXT("leafstop"), &L.LeafStop},
			{TEXT("fgate"), &L.FollowGate}, {TEXT("lenout"), &L.LenOutShort}, {TEXT("fgatelen"), &L.FollowGateLen}};
		for (const FString& It : Items)
		{
			FString Key, Val;
			if (!It.Split(TEXT("="), &Key, &Val)) continue;
			if (float** P = K.Find(Key.TrimStartAndEnd())) **P = FCString::Atof(*Val);
			else UE_LOG(LogRJ, Warning, TEXT("RJTEST look: unknown key %s"), *Key);
		}
	}
}

void ARJCharacter::TickCamera(float Dt)
{
	if (TickVehicleCamera(Dt)) return;   // Lambo phase 1: a vehicle form's own camera (the jet: false)
	const URJTuning& T = Tu();
	// Lambo phase 2A2 (SPEC_LAMBO 3.3, phase1b_review minor 2): every body-sized camera literal below is x CamLenScale (the jet:
	// 1.0 = today's literals exactly, IEEE x * 1.0f == x; the car robot: s = H / 8 from its def's tuning overrides)
	const float Ls = T.CamLenScale;
	URJMovement* M = RJMove();
	const FVector V = GetVelocity();
	const float Speed = V.Size();
	const bool bLook = !In.Look.IsNearlyZero(0.01f);
	LookIdleT = bLook ? 0.f : LookIdleT + Dt;

	// ---- blend weight (robot -> jet from take-off to ignition; jet -> robot from the unfold start; smoothstep) ----
	if (CamBlendDur > 0.f)
	{
		const float A = FMath::Clamp((WorldTime - CamBlendT0) / CamBlendDur, 0.f, 1.f);
		CamBlend = FMath::Lerp(CamBlendFrom, CamBlendTo, A * A * (3.f - 2.f * A));
		if (A >= 1.f) CamBlendDur = 0.f;
	}
	else
	{
		const bool bJetRig = Mode == ERJMode::Jet || Mode == ERJMode::JetBrake || Mode == ERJMode::Drive;   // Lambo: Drive (C3)
		const bool bRobotRig = Mode == ERJMode::Robot || Mode == ERJMode::Dash || Mode == ERJMode::Land || Mode == ERJMode::Fall;
		if (bJetRig) CamBlend = 1.f; else if (bRobotRig) CamBlend = 0.f;
	}

	// ---- robot rig: 13-15 m back, +4.6..5 m above the centroid (~19 deg down), look input, recentre ----
	const bool bOnFoot = CamBlend < 1.f;
	float FollowStep = 0.f;   // m5_fix: this frame's drone-follow yaw step (the collision block may take it back)
	if (bOnFoot)
	{
		if (bLook) { CamRot.Yaw += In.Look.X; CamRot.Pitch = FMath::Clamp(CamRot.Pitch + In.Look.Y, -70.f, 15.f); }
		const float Heading = FVector(V.X, V.Y, 0.f).Size() > 200.f ? V.Rotation().Yaw : GetActorRotation().Yaw;
		float BasePitch = -19.f;
		if (Mode == ERJMode::Fall && FallStartZ - GetActorLocation().Z > 2000.f * Ls) BasePitch = -35.f;
		if (T.OnFootInputFrame != 1)
		{
			// P44-controls (SPEC v3 1.4, J1): the stick is read through the live camera yaw, so the camera must never swing
			// by itself while a sideways / back input is held (that ran the robot in circles). Lazy follow: only while the stick
			// is within OnFootFollowConeDeg of straight forward, after OnFootFollowDelay s without look input, at most
			// OnFootFollowRateDeg; its target puts the robot's ACTUAL heading under the stick (heading - stick angle), so it only
			// corrects drift (trunks, wall slides, rolls) and cannot spiral. The fast follow (a reversal from a standstill) swings
			// once the stick is released. OnFootCameraFollow = Off: no yaw follow. Pitch recentre as before.
			const bool bStick = In.Move.Size() >= 0.1f;
			const float StickAng = bStick ? FMath::RadiansToDegrees(FMath::Atan2(In.Move.X, In.Move.Y)) : 0.f;
			if (bLook) bFastFollow = false;
			float Err = 0.f, RateMax = 0.f, Gain = T.FollowGain, EaseT = T.FollowEaseIn;
			bool bSwing = false;
			if (bFastFollow && !bStick && !bLook)
			{
				Err = FRotator::NormalizeAxis(GetActorRotation().Yaw - CamRot.Yaw);
				RateMax = T.FastFollowRateDeg; Gain = 7.f; EaseT = 0.12f; bSwing = true;
				if (FMath::Abs(Err) < 4.f) { bFastFollow = false; bSwing = false; }
			}
			else if (bStick && bFastFollow) {}   // still holding the reversal: wait for the release
			// (and only while the robot already runs where the stick points: a corner in progress is never chased)
			// (P46-cam: never while the aim / hip-fire shoulder view or the melee two-shot is on: the player aims the view)
			else if (GetCamFollow() == 0 && bStick && AimCamA <= 0.f && HipCamA <= 0.f && MeleeFrameA <= 0.f && FMath::Abs(StickAng) <= T.OnFootFollowConeDeg && LookIdleT > T.OnFootFollowDelay
				&& MoveHeldT > T.FollowAfterMove && FVector(V.X, V.Y, 0.f).Size() > 200.f
				&& FMath::Abs(FRotator::NormalizeAxis(Heading - (CamRot.Yaw + StickAng))) < T.OnFootFollowConeDeg)
			{
				Err = FRotator::NormalizeAxis(Heading - StickAng - CamRot.Yaw);
				RateMax = T.OnFootFollowRateDeg; bSwing = true;
			}
			if (bSwing)
			{
				LazyFollowT += Dt;
				const float Ease = FMath::SmoothStep(0.f, 1.f, LazyFollowT / FMath::Max(EaseT, 0.01f));
				const float Rate = FMath::Min(RateMax, FMath::Abs(Err) * Gain) * Ease;
				FollowStep = FMath::Sign(Err) * FMath::Min(FMath::Abs(Err), Rate * Dt);
				CamRot.Yaw += FollowStep;
			}
			else LazyFollowT = 0.f;
			FollowT = LazyFollowT;
			if (!bLook && LookIdleT > T.FollowAfterLook && (BasePitch < -30.f || bStick) && AimCamA <= 0.f && HipCamA <= 0.f && MeleeFrameA <= 0.f)   // P46-cam: never under the player's aim
				CamRot.Pitch = FMath::FInterpTo(CamRot.Pitch, BasePitch, Dt, 1.5f);
		}
		else
		{
			// drone follow (JC P26/P30; brief m1fix 1): after FollowAfterMove s of movement input and FollowAfterLook s without
			// look input, swing the yaw behind the velocity for ANY input direction (the input is latched in world space, so the
			// swing does not turn it). Eased in over FollowEaseIn, capped at FollowRateDeg, eased out near the heading.
			// Mouse / right-stick look always wins while used.
			// m2: a reversal from a standstill swings behind fast (short delay, high rate): behind the robot in ~1.3 s
			const bool bFast = bFastFollow && bMoveLatched;
			const bool bFollow = !bLook && LookIdleT > T.FollowAfterLook && MoveHeldT > (bFast ? T.FastFollowDelay : T.FollowAfterMove) && bMoveLatched
				&& AimCamA <= 0.f && HipCamA <= 0.f && MeleeFrameA <= 0.f;   // P46-cam
			if (bFollow)
			{
				FollowT += Dt;
				const float Err = FRotator::NormalizeAxis(Heading - CamRot.Yaw);
				const float Ease = FMath::SmoothStep(0.f, 1.f, FollowT / FMath::Max(bFast ? 0.12f : T.FollowEaseIn, 0.01f));
				const float Rate = FMath::Min(bFast ? T.FastFollowRateDeg : T.FollowRateDeg, FMath::Abs(Err) * (bFast ? 7.f : T.FollowGain)) * Ease;
				if (bFast && FMath::Abs(Err) < 4.f && MoveHeldT > 0.5f) bFastFollow = false;
				FollowStep = FMath::Sign(Err) * FMath::Min(FMath::Abs(Err), Rate * Dt);
				CamRot.Yaw += FollowStep;
				CamRot.Pitch = FMath::FInterpTo(CamRot.Pitch, BasePitch, Dt, 1.5f);
			}
			else
			{
				FollowT = 0.f;
				if (LookIdleT > T.FollowAfterLook && (BasePitch < -30.f || !In.Move.IsNearlyZero()) && AimCamA <= 0.f && HipCamA <= 0.f && MeleeFrameA <= 0.f) CamRot.Pitch = FMath::FInterpTo(CamRot.Pitch, BasePitch, Dt, 1.5f);   // P46-cam
			}
		}
		CamRot.Yaw = FRotator::NormalizeAxis(CamRot.Yaw);
		// fold dive: rise toward top-down, >= 13 deg above the tail axis
		if (Mode == ERJMode::Fold && V.Z < -500.f)
		{
			const float PathPitch = V.Rotation().Pitch;
			CamRot.Pitch = FMath::FInterpTo(CamRot.Pitch, FMath::Min(CamRot.Pitch, PathPitch - 13.f), Dt, 3.f);
		}
	}
	// P45 (SPEC v3 9, face-up fall: "the camera pulls back to ~20 m and tilts to see the face-up body against the ground"): a
	// building / terrain crash frames the falling body: the pivot moves onto the body's centroid (it lies ~3 m below the capsule
	// centre, and the old lagged pivot sat ~3 m above it, so only the legs showed at the bottom edge), the arm goes to
	// CrashCamArm, the view tilts down to ~28 deg and turns ~30 deg off the facing (feet to the wall: the camera looks past the
	// head onto the chest). Eased in over ~0.5 s from the impact, out over ~1.2 s after the get-up. Look input still turns it.
	{
		const bool bCrashFrame = Mode == ERJMode::Crash && !bKnockdown && CrashPhase >= 1;
		CrashCamA = FMath::FInterpConstantTo(CrashCamA, bCrashFrame ? 1.f : 0.f, Dt, bCrashFrame ? 2.f : 0.8f);
		const float Ca = FMath::SmoothStep(0.f, 1.f, CrashCamA);
		if (bCrashFrame && !bLook)
		{
			const float K = 1.f - FMath::Exp(-2.5f * Dt);
			// P47-crash (item 6): the turn onto the crash framing is capped at 45 deg/s (an angled hit's camera came from up to 90 deg away;
			// the jet view's blend-out adds to it)
			const float MaxStep = 45.f * Dt;
			CamRot.Yaw = FRotator::NormalizeAxis(CamRot.Yaw + FMath::Clamp(FRotator::NormalizeAxis(CrashCamYaw + 30.f - CamRot.Yaw) * K * Ca, -MaxStep, MaxStep));
			CamRot.Pitch += FMath::Clamp((-28.f - CamRot.Pitch) * K * Ca, -MaxStep, MaxStep);
		}
	}
	// P46-cam (v8 findings 3 + 4; "the controllers to feel like a normal game"):
	// (a) AIM (RMB / LT on foot): a normal third-person-shooter over-the-RIGHT-shoulder view: shorter arm (AimCamArm), the view
	//     shifted right (AimCamSide) and up (AimCamUp) so the robot stands in the left third and the screen-centre reticle never
	//     sits on it, narrower FOV, eased in ~0.25 s; an aim start from the low default pitch eases the view up to AimCamPitch
	//     (the reticle off the ground). The blaster aims at what is under the reticle (RJCombatComponent: the camera ray's hit).
	// (b) HIP FIRE (no aim): a lighter shoulder offset while firing, back HipCamHold s after the last shot.
	// (c) MELEE: a two-shot of BOTH fighters: the view looks at their midpoint from ~MeleeCamAngle deg off the player -> target
	//     line (the side nearer the current view unless its arm is blocked), the arm fitted to both bodies, held through the combo
	//     and the target's whole knockdown (knock-back, back landing, lie, get-up) + MeleeCamHoldLie s (a kill: 1.5 s; at most
	//     MeleeCamMaxHold s), then eased back over 0.8 s.
	// All three are VIEW ONLY: CamRot (the stick's input frame) keeps the pre-combo / pre-aim yaw; the lazy follow is off meanwhile.
	{
		MeleeCamA = 0.f;   // P45's 40 deg / 3.5 m shoulder swing (still hid the dummy) is replaced by the two-shot
		const bool bFootRig = CamBlend < 0.5f && (Mode == ERJMode::Robot || Mode == ERJMode::Dash || Mode == ERJMode::Land);
		const bool bAimNow = bFootRig && Combat && Combat->bAiming;
		AimHeldT = bAimNow ? AimHeldT + Dt : 0.f;
		AimCamA = FMath::FInterpConstantTo(AimCamA, bAimNow ? 1.f : 0.f, Dt, 1.f / FMath::Max(bAimNow ? T.AimCamEaseIn : T.AimCamEaseOut, 0.01f));
		if (bAimNow && !bLook && AimHeldT < 0.45f && CamRot.Pitch < T.AimCamPitch)
			CamRot.Pitch = FMath::FInterpTo(CamRot.Pitch, T.AimCamPitch, Dt, 9.f);
		if (bFootRig && Combat && Combat->bFiring && !bAimNow) HipShotT = WorldTime;
		// melee target (kept through its knockdown)
		const bool bMeleeNow = bFootRig && Combat && Combat->MeleeStep > 0;
		if (bMeleeNow && Combat->MeleeTarget.IsValid() && MeleeCamTgt.Get() != Combat->MeleeTarget.Get())
		{
			MeleeCamTgt = Combat->MeleeTarget; MeleeLieT = 0.f; MeleeDeadT = 0.f; MeleeCamHoldT = 0.f; bMeleeViewInit = false;
		}
		if (bMeleeNow && !MeleeCamTgt.IsValid()) HipShotT = WorldTime;   // a punch at nothing: the light shoulder view
		MeleeHoldLeft = bMeleeNow ? 0.6f : FMath::Max(MeleeHoldLeft - Dt, 0.f);
		const bool bHip = bFootRig && !bAimNow && WorldTime - HipShotT < T.HipCamHold;
		HipCamA = FMath::FInterpConstantTo(HipCamA, bHip ? 1.f : 0.f, Dt, bHip ? 1.f / 0.3f : 1.f / 0.5f);
		bool bFrame = false;
		if (ARJCharacter* MT = MeleeCamTgt.Get())
		{
			bool bKeep = bMeleeNow || MeleeHoldLeft > 0.f;
			if (MT->IsDead()) { MeleeDeadT += Dt; bKeep = bKeep || MeleeDeadT < 1.5f; }
			else if (MT->GetMode() == ERJMode::Crash)
			{
				// held through the knockback, the lie and the get-up (render p46r4: released after 1.3 s of lying, the camera
				// swung back while the dummy got up and hid it again); MeleeCamMaxHold caps it
				if (MT->GetCrashPhase() == 5 || MT->GetCrashPhase() == 6) MeleeLieT += Dt;
				bKeep = true;
				MeleeHoldLeft = FMath::Max(MeleeHoldLeft, T.MeleeCamHoldLie);   // + this long once it stands again
			}
			MeleeCamHoldT += Dt;
			const float Sep = FVector::Dist2D(MT->GetActorLocation(), GetActorLocation());
			if ((bLook && !bMeleeNow) || Sep > 3000.f || !bFootRig || MT->IsHidden() || MeleeCamHoldT > T.MeleeCamMaxHold) bKeep = false;
			if (bKeep)
			{
				bFrame = true;
				const FVector Pc = CentroidWorld(), Tc = MT->CentroidWorld();
				const FVector Line(Tc.X - Pc.X, Tc.Y - Pc.Y, 0.f);
				const float LineYaw = Line.Size() > 50.f ? Line.Rotation().Yaw : GetActorRotation().Yaw;
				const FVector Mid = (Pc + Tc) * 0.5f + FVector(0.f, 0.f, 100.f);
				// arm fitted to both bodies (wings, a lying 8 m body): width across the view, ~11 m tall
				const float Hf = FMath::DegreesToRadians(FMath::Clamp(CamFov, 40.f, 100.f) * 0.5f);
				const float Vf = FMath::Atan(FMath::Tan(Hf) / 1.7778f);
				const float Wd = Line.Size() * FMath::Sin(FMath::DegreesToRadians(T.MeleeCamAngle)) + 1100.f;
				const float Len = FMath::Clamp(1.1f * FMath::Max(0.5f * Wd / FMath::Tan(Hf), 550.f / FMath::Tan(Vf)), T.MeleeCamArm.X, T.MeleeCamArm.Y);
				if (!bMeleeViewInit)
				{
					// the side nearer the current view; the other one if this one's arm is blocked within 70 %
					auto Clear = [&](float Yaw)
					{
						FHitResult H; FCollisionQueryParams Qp(SCENE_QUERY_STAT(RJMeleeCam), false, this); Qp.AddIgnoredActor(MT);
						const FVector End = Mid - FRotator(T.MeleeCamPitch, Yaw, 0.f).Vector() * Len;
						return !GetWorld()->SweepSingleByChannel(H, Mid, End, FQuat::Identity, RJ_ECC_CAMERA, FCollisionShape::MakeSphere(40.f), Qp) || H.Time > 0.7f;
					};
					const float Ya = LineYaw + T.MeleeCamAngle, Yb = LineYaw - T.MeleeCamAngle;
					MeleeCamSide = FMath::Abs(FRotator::NormalizeAxis(Ya - CamRot.Yaw)) <= FMath::Abs(FRotator::NormalizeAxis(Yb - CamRot.Yaw)) + 1.f ? 1.f : -1.f;
					if (!Clear(LineYaw + MeleeCamSide * T.MeleeCamAngle) && Clear(LineYaw - MeleeCamSide * T.MeleeCamAngle)) MeleeCamSide = -MeleeCamSide;
					MeleeViewYaw = FRotator::NormalizeAxis(LineYaw + MeleeCamSide * T.MeleeCamAngle);
					MeleeViewPivot = Mid; MeleeViewLen = Len; bMeleeViewInit = true;
				}
				const float K = 1.f - FMath::Exp(-4.f * Dt);
				MeleeViewYaw = FRotator::NormalizeAxis(MeleeViewYaw + FRotator::NormalizeAxis(LineYaw + MeleeCamSide * T.MeleeCamAngle - MeleeViewYaw) * K);
				MeleeViewPivot += (Mid - MeleeViewPivot) * K;
				MeleeViewLen += (Len - MeleeViewLen) * K;
			}
			else MeleeCamTgt = nullptr;   // eases out on the last view
		}
		if (!bFrame && MeleeFrameA <= 0.f) bMeleeViewInit = false;
		// P46-repair (critic_controls: the punch swung the view 69 deg in 0.35 s, ~290 deg/s at peak, and 46 deg back at the end):
		// in over 0.7 s, out over 1.2 s, from MeleeCamAngle 65 deg off the fighters' line (ini)
		MeleeFrameA = FMath::FInterpConstantTo(MeleeFrameA, bFrame ? 1.f : 0.f, Dt, bFrame ? 1.f / 0.7f : 1.f / 1.2f);
	}
	const float FallBack = (Mode == ERJMode::Fall && FallStartZ - GetActorLocation().Z > 2000.f * Ls) ? 2000.f * Ls : T.RobotArm;
	// dusty touchdown: pull back / up by DustPullAmt for ~1 s (rise 0.15 s, hold, ease out by 1.2 s)
	const float DustT = WorldTime - DustPullT0;
	const float DustE = DustT < 0.f || DustT > 1.2f ? 0.f : (DustT < 0.15f ? FMath::SmoothStep(0.f, 1.f, DustT / 0.15f) : (DustT < 0.7f ? 1.f : 1.f - FMath::SmoothStep(0.f, 1.f, (DustT - 0.7f) / 0.5f)));
	const float DustK = 1.f + DustPullAmt * DustE;
	const float RobotLen = FMath::Lerp(FMath::Sqrt(FMath::Square(FallBack) + FMath::Square(T.RobotHeight)) * DustK, T.CrashCamArm, FMath::SmoothStep(0.f, 1.f, CrashCamA));   // P45 crash framing
	const FQuat RobotQ = FRotator(FMath::Clamp(CamRot.Pitch, -89.f, 89.f), CamRot.Yaw, 0.f).Quaternion();

	// ---- jet rig: mouse = look along the aim; pad = behind the velocity + right-stick look; 15 m back, +4 m ----
	// P44-controls (SPEC v3 4.5): the view direction is smoothed (pad: time constant JetCamTau) and its up vector is
	// PARALLEL-TRANSPORTED (the previous up re-orthogonalised to the new direction; never a world-up switch at the vertical, so a
	// loop never flips the view); while the jet is upright the up eases back to the world-level up rolled by JetCamRollFrac of
	// the jet's bank (Standard pad scheme only); while the jet is inverted / vertical the camera's up never stays more than
	// 100 deg from the jet's own up
	FQuat JetQ;
	{
		const bool bPadRig = In.bPad || !In.Move.IsNearlyZero();
		FVector WantDir = bPadRig ? V.GetSafeNormal(UE_SMALL_NUMBER, Att.GetForwardVector()) : Aim.GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
		const bool bJetMode = Mode == ERJMode::Jet || Mode == ERJMode::JetBrake;
		if (!bJetCamInit || (!bJetMode && CamBlend <= 0.f))
		{
			const FVector U0 = FMath::Abs(WantDir.Z) > 0.98f ? Att.GetUpVector() : FVector::UpVector;
			JetCamQ = FRotationMatrix::MakeFromXZ(WantDir, U0).ToQuat();
			bJetCamInit = bJetMode;
		}
		const FVector PrevF = JetCamQ.GetForwardVector();
		FVector PrevU = JetCamQ.GetUpVector();
		// P47-crash (item 6): after a crash the jet view no longer chases the bounced velocity (a ground hit's bounce turned it
		// 110 deg up in 0.2 s while the view blended to the crash framing): it holds its last direction while it blends out
		if (Mode == ERJMode::Crash) WantDir = PrevF;
		const float Ka = bPadRig ? 1.f - FMath::Exp(-Dt / FMath::Max(T.JetCamTau, 0.01f)) : 1.f;
		FVector NewF = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(PrevF, WantDir), Ka).RotateVector(PrevF).GetSafeNormal(UE_SMALL_NUMBER, WantDir);
		// parallel transport: rotate the previous up by the same minimal rotation that took the old forward to the new one
		FVector Up = FQuat::FindBetweenNormals(PrevF, NewF).RotateVector(PrevU);
		Up = (Up - (Up | NewF) * NewF).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
		const FVector JU = Att.GetUpVector();
		const FVector JUp = (JU - (JU | NewF) * NewF).GetSafeNormal();
		const FVector WUp = (FVector::UpVector - (FVector::UpVector | NewF) * NewF).GetSafeNormal();
		auto RollToward = [&](const FVector& Target, float MaxDeg)
		{
			if (Target.IsNearlyZero()) return;
			const float Ang = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Up | Target, -1.f, 1.f)));
			if (Ang < 0.01f) return;
			const float Sgn = (FVector::CrossProduct(Up, Target) | NewF) >= 0.f ? 1.f : -1.f;
			Up = Up.RotateAngleAxis(Sgn * FMath::Min(Ang, MaxDeg), NewF);
		};
		if (JU.Z > 0.3f && FMath::Abs(NewF.Z) < 0.9f && !WUp.IsNearlyZero())
		{
			// upright: back toward the level horizon (+ the Standard bank share), eased (~3/s)
			FVector Level = WUp;
			if (bPadRig && GetJetScheme() == 0) Level = WUp.RotateAngleAxis(T.JetCamRollFrac * JetBankDeg, NewF);
			const float Ang = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Up | Level, -1.f, 1.f)));
			RollToward(Level, Ang * (1.f - FMath::Exp(-3.f * Dt)));
		}
		else if (!JUp.IsNearlyZero())
		{
			// inverted / vertical: follow the jet's own roll only as far as needed to stay within 100 deg of it
			const float Ang = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Up | JUp, -1.f, 1.f)));
			if (Ang > 100.f) RollToward(JUp, FMath::Min(Ang - 100.f + 120.f * Dt, Ang));
		}
		JetCamQ = FRotationMatrix::MakeFromXZ(NewF, Up).ToQuat();
		if (!bPadRig)
		{
			JetQ = JetCamQ * FRotator(-10.f, 0.f, 0.f).Quaternion();
			if (In.bFreeLook)
			{
				// P40: hold C = free look: the mouse now turns the view (it froze it before); the aim is held meanwhile
				if (bLook) { CamRot.Yaw = FRotator::NormalizeAxis(CamRot.Yaw + In.Look.X); CamRot.Pitch = FMath::Clamp(CamRot.Pitch + In.Look.Y, -80.f, 60.f); }
				JetQ = FRotator(CamRot.Pitch, CamRot.Yaw, 0.f).Quaternion();
			}
		}
		else
		{
			if (bLook) { PadLook.Yaw = FMath::Clamp(PadLook.Yaw + In.Look.X, -170.f, 170.f); PadLook.Pitch = FMath::Clamp(PadLook.Pitch + In.Look.Y, -60.f, 60.f); PadFollowT = 0.f; }
			else if (LookIdleT > T.FollowAfterLook)
			{
				// same drone follow as on foot: back behind the velocity at up to FollowRateDeg, eased in and out
				PadFollowT += Dt;
				const float Ease = FMath::SmoothStep(0.f, 1.f, PadFollowT / FMath::Max(T.FollowEaseIn, 0.01f));
				auto Swing = [&](float A) { const float R = FMath::Min(T.FollowRateDeg, FMath::Abs(A) * T.FollowGain) * Ease; return A - FMath::Sign(A) * FMath::Min(FMath::Abs(A), R * Dt); };
				PadLook.Yaw = Swing(PadLook.Yaw); PadLook.Pitch = Swing(PadLook.Pitch);
			}
			JetQ = JetCamQ * FRotator(PadLook.Pitch - 13.f, PadLook.Yaw, 0.f).Quaternion();
		}
		if (!bJetMode && CamBlend <= 0.f) bJetCamInit = false;
	}
	if (CamBlend >= 1.f) CamRot = JetQ.Rotator();   // keeps the robot rig continuous when the blend returns
	const float JetLen = FMath::Sqrt(FMath::Square(T.JetArm) + FMath::Square(T.JetHeight));

	// ---- blend + apply ----
	const float B = CamBlend;
	const FQuat Q = FQuat::Slerp(RobotQ, JetQ, B).GetNormalized();
	const float FovRobot = T.RobotFovH;
	float FovJet = FMath::GetMappedRangeValueClamped(FVector2f(2000.f, 8000.f), FVector2f(69.f, 83.f), Speed);
	// P40: the speed sensation keeps rising through the afterburner stage, capped at the film range's 88 deg
	if (Speed > 8000.f) FovJet = FMath::GetMappedRangeValueClamped(FVector2f(8000.f, T.JetMaxSpeed), FVector2f(83.f, 86.5f), Speed);
	if (Speed > T.JetMaxSpeed) FovJet = FMath::GetMappedRangeValueClamped(FVector2f(T.JetMaxSpeed, T.AfterburnerMaxSpeed), FVector2f(86.5f, 88.f), Speed);
	{
		// P46-cam: the aim view narrows the FOV (follows the aim ease directly; the 3/s ease would lag it)
		const float Sa0 = FMath::SmoothStep(0.f, 1.f, AimCamA) * (1.f - B) * (1.f - FMath::SmoothStep(0.f, 1.f, MeleeFrameA));
		CamFovBase = FMath::FInterpTo(CamFovBase, FMath::Lerp(FovRobot, FovJet, B), Dt, 3.f);
		CamFov = FMath::Lerp(CamFovBase, T.AimCamFov, Sa0);
	}

	// event-driven damped kicks (no continuous shake)
	const FVector Acc = -120.f * KickPos - 14.f * KickVel;
	KickVel += Acc * Dt;
	KickPos += KickVel * Dt;

	FRotator ArmRot = (Q * FRotator(KickPos.X, 0.f, 0.f).Quaternion()).Rotator();
	// P46-cam: melee two-shot / aim / hip-fire weights (view only; the shoulder views share the robot rig's pivot)
	const float Sm = FMath::SmoothStep(0.f, 1.f, MeleeFrameA) * (1.f - B);
	const float Sa = FMath::SmoothStep(0.f, 1.f, AimCamA) * (1.f - B) * (1.f - Sm);
	const float Sh = FMath::SmoothStep(0.f, 1.f, HipCamA) * (1.f - B) * (1.f - Sm) * (1.f - Sa);
	if (Sm > 0.f) ArmRot = FQuat::Slerp(ArmRot.Quaternion(), FRotator(T.MeleeCamPitch + KickPos.X, MeleeViewYaw, 0.f).Quaternion(), Sm).Rotator();
	ViewYawNow = Sm > 0.f ? MeleeViewYaw : ArmRot.Yaw;   // P46-repair: the stick's screen frame while the two-shot shows
	const float WantLen = FMath::Lerp(FMath::Lerp(FMath::Lerp(FMath::Lerp(RobotLen, JetLen, B), T.HipCamArm, Sh), T.AimCamArm, Sa), MeleeViewLen, Sm);
	// keep the camera >= 1 m above water (last frame's camera position; eased lift)
	{
		FHitResult WaterHit;
		FCollisionQueryParams WQ(SCENE_QUERY_STAT(RJCamWater), false, this);
		const FVector CP = Cam->GetComponentLocation();
		float Need = 0.f;
		if (GetWorld()->LineTraceSingleByChannel(WaterHit, CP + FVector(0.f, 0.f, 3000.f), CP - FVector(0.f, 0.f, 300.f), RJ_ECC_JET, WQ) && WaterHit.GetComponent()
			&& WaterHit.GetComponent()->GetCollisionProfileName() == FName(TEXT("RJ_Water")))
			Need = FMath::Max(WaterHit.ImpactPoint.Z + 100.f - (CP.Z - CamWaterLift), 0.f);
		CamWaterLift = FMath::FInterpTo(CamWaterLift, Need, Dt, 6.f);
	}
	const FVector Sock = FVector(0.f, T.AimCamSide * Sa + T.HipCamSide * Sh,
		FMath::Lerp(120.f * Ls, 150.f * Ls, B) + KickPos.Z + (DustK - 1.f) * (T.RobotHeight + 120.f * Ls) * (1.f - B) + T.AimCamUp * Sa + T.HipCamUp * Sh) * (1.f - Sm);   // P46-cam

	// ---- camera collision (m3_look 7): own sweep instead of the spring arm's probe. Whatever the pivot itself sits in
	// (a parapet the robot runs through, a big tree) is ignored, so the probe never starts inside geometry and snaps the
	// camera into the robot; when the arm is blocked short of CamMin, the arm swings UP (steeper pitch, robot stays
	// centred) before it pulls in; the length snaps in and eases back out; the robot is hidden when the camera is < ~3 m.
	// m4_look (camera jam after heavy landings next to buildings: a fully grey frame, then 1.3 s of the robot's back from
	// ~2 m): (a) the camera lag is our own and its lagged pivot is swept from the true pivot, so the lag can no longer drag the
	// camera into a wall the probe never saw (the spring arm lagged its ORIGIN up to 3 m behind a fast fall); (b) the minimum
	// arm is 9 m (was 6.5); when a modest pitch swing cannot reach it, the rig turns AWAY from the wall (yaw push) instead of
	// staying near top-down on a short arm; the swing rises fast when the arm is very short; (c) the robot is hidden when the
	// camera is within HideDist of its BODY (an 8 m tall segment), not of the capsule centre; (d) the arm eases back out.
	FVector OriginOut = Boom->GetComponentLocation();
	{
		RJLook::Parse();
		const RJLook::FLook& L = RJLook::GLook;
		UWorld* W = GetWorld();
		FCollisionQueryParams P(SCENE_QUERY_STAT(RJCamProbe), false, this);
		const float Probe = 40.f;
		auto ClearFrac = [&](const FVector& A, const FVector& E) -> float
		{
			FHitResult H;
			for (int32 I = 0; I < 6; ++I)
			{
				if (!W->SweepSingleByChannel(H, A, E, FQuat::Identity, RJ_ECC_CAMERA, FCollisionShape::MakeSphere(Probe), P)) return 1.f;
				UPrimitiveComponent* C = H.GetComponent();
				// m4: whatever the PIVOT starts inside is ignored, RJ_World too (the landings test's fall puts the pivot inside a
				// building's collision: the old rule returned 0 -> the camera snapped onto the hidden robot = grey frames)
				if (H.bStartPenetrating && C)
				{
					if (RJLook::GLook.CamDbg > 0.f && C->GetCollisionProfileName() == FName(TEXT("RJ_World")))
						UE_LOG(LogRJ, Display, TEXT("RJTEST cam t=%.3f pivot inside %s (%s)"), WorldTime, *GetNameSafe(C->GetOwner()), *C->GetName());
					P.AddIgnoredComponent(C); continue;
				}
				return H.Time;
			}
			return 1.f;
		};
		// (a) own lag of the pivot (same speeds as the spring arm's), clamped, then kept out of geometry
		FVector TruePivot = Boom->GetComponentLocation() + FVector(0.f, 0.f, CamWaterLift);
		// P45 crash framing: the pivot on the falling / lying body's centroid
		if (CrashCamA > 0.f) TruePivot = FMath::Lerp(TruePivot, CentroidWorld() + FVector(0.f, 0.f, CamWaterLift), FMath::SmoothStep(0.f, 1.f, CrashCamA));
		if (Sm > 0.f) TruePivot = FMath::Lerp(TruePivot, MeleeViewPivot + FVector(0.f, 0.f, CamWaterLift), Sm);   // P46-cam two-shot
		if (RJLook::GOwner.Get() != this || FVector::DistSquared(RJLook::GLagPivot, TruePivot) > FMath::Square(3000.f))
		{
			RJLook::GOwner = this;
			RJLook::GLagPivot = TruePivot;
		}
		FVector LagOff = (FMath::VInterpTo(RJLook::GLagPivot, TruePivot, Dt, FMath::Lerp(FMath::Lerp(8.f, 10.f, B), 20.f, CrashCamA)) - TruePivot).GetClampedToMaxSize(FMath::Lerp(FMath::Lerp(300.f * Ls, 500.f * Ls, B), 150.f * Ls, CrashCamA));
		const float LagLen = LagOff.Size();
		if (LagLen > 1.f)
		{
			const float FL = ClearFrac(TruePivot, TruePivot + LagOff);
			if (FL < 1.f) LagOff *= FMath::Max(FL - 30.f / LagLen, 0.f);
		}
		RJLook::GLagPivot = TruePivot + LagOff;
		const FVector Origin = RJLook::GLagPivot;
		auto EndAt = [&](const FRotator& R, float Len) { return Origin + R.RotateVector(FVector(-Len, 0.f, 0.f) + Sock); };
		const float Full = WantLen + Sock.Size();
		const float CamMinE = FMath::Min(L.CamMin * Ls, Full * 0.8f);   // P46-cam: the shorter aim arm is not "blocked"
		auto Reach = [&](const FRotator& R) { return ClearFrac(Origin, EndAt(R, WantLen)) * Full; };
		float Extra = 0.f, Push = 0.f;
		// m5_fix (camera jam when turning away from a wall; probe_kb 36.3-37.6 s): the drone follow swung the arm 180 deg
		// behind the new heading, i.e. INTO the wall the robot had faced: the arm snapped to ~5 m, the yaw push fought the
		// follow for ~1 s and the robot's back and wings filled the frame. Now a follow step that would shorten the clear
		// reach below FollowGateLen (12.5 m; at CamMin = 9 m the wings, ~3 m behind the robot's axis, still filled the frame)
		// is taken back: the camera waits at the edge of the clear side (a side view of the robot leaving the wall) and goes
		// on behind as soon as the robot has moved far enough out (probe_kb: camera >= 10.5 m from the robot's axis, was
		// 4.1 m). -rjlook=fgate=0 = old behaviour.
		bool bFollowHeld = false;
		const float GateLen = FMath::Min(FMath::Max(CamMinE, L.FollowGateLen * Ls), Full);
		// (at most 2.5 s in a row: then the old rules take over, so the camera can never stay side-on for good)
		if (L.FollowGate > 0.f && B < 0.01f && FollowStep != 0.f)
		{
			const float RNew = Reach(ArmRot);
			FRotator Prev = ArmRot; Prev.Yaw -= FollowStep;
			const bool bWantHold = RNew < GateLen && Reach(Prev) > RNew + 1.f;
			if (bWantHold && RJLook::GFollowHeldT < 2.5f)
			{
				ArmRot = Prev;
				CamRot.Yaw = FRotator::NormalizeAxis(CamRot.Yaw - FollowStep);
				bFollowHeld = true;
			}
			RJLook::GFollowHeldT = bWantHold ? RJLook::GFollowHeldT + Dt : 0.f;
		}
		else if (FollowStep == 0.f && !bMoveLatched) RJLook::GFollowHeldT = 0.f;
		const float R0 = Reach(ArmRot);
		// the pivot itself is boxed in (a fall through a roof edge in the landings test: every direction blocked within
		// 1.5 m): hold the current arm for up to 0.6 s instead of collapsing onto the hidden robot (grey frames)
		const bool bEnclosed = B < 0.5f && R0 < 150.f * Ls && Reach(FRotator(-80.f, ArmRot.Yaw, 0.f)) < 150.f * Ls
			&& Reach(FRotator(ArmRot.Pitch, ArmRot.Yaw + 180.f, 0.f)) < 150.f * Ls;
		RJLook::GEnclosedT = bEnclosed ? RJLook::GEnclosedT + Dt : 0.f;
		const bool bHoldArm = bEnclosed && RJLook::GEnclosedT < 0.6f && CamCollideLen > 0.f;
		if (B < 0.5f && R0 < CamMinE && !bHoldArm)
		{
			Extra = 70.f;   // fallback: near top-down
			bool bOk = false;
			for (float Ex : {12.f, 24.f, 36.f, 48.f, 60.f})
			{
				FRotator R = ArmRot; R.Pitch = FMath::Max(R.Pitch - Ex, -80.f);
				if (Reach(R) >= CamMinE) { Extra = Ex; bOk = true; break; }
			}
			// (b) a wall beside the robot: turn the rig away from it (the nearest side whose arm is clear at a modest swing)
			if (L.YawPush > 0.f && !bLook && (!bOk || Extra > 24.f))
				for (float Yw : {30.f, -30.f, 60.f, -60.f, 90.f, -90.f, 135.f, -135.f, 180.f})
				{
					FRotator R = ArmRot; R.Yaw += Yw; R.Pitch = FMath::Max(R.Pitch - 12.f, -80.f);
					if (Reach(R) >= CamMinE * 1.2f) { Push = Yw; break; }
				}
		}
		// urgent: the arm at its current rotation would put the camera onto the robot (it would be hidden = a frame of
		// wall / ground): cut straight to the clear rotation instead of easing there (landings test: 0.35 s of grey frames)
		const float HideD = L.HideDist * Ls;
		const bool bUrgent = B < 0.5f && !bHoldArm && R0 < HideD + 150.f * Ls;
		if (Push != 0.f)
		{
			Extra = FMath::Min(Extra, 12.f);   // the push candidates were tested with a 12 deg swing
			const float DYaw = bUrgent ? Push : FMath::Sign(Push) * FMath::Min(FMath::Abs(Push), L.YawPushRate * Dt);
			if (Sm < 0.5f) CamRot.Yaw = FRotator::NormalizeAxis(CamRot.Yaw + DYaw);   // P46-cam: the two-shot never turns the stick frame
			ArmRot.Yaw += DYaw;
		}
		Extra *= 1.f - B;
		// the swing rises fast when the arm is short, at once when urgent
		const float Rise = R0 < HideD + 400.f * Ls ? 16.f : 6.f;
		if (bUrgent && Extra > CamCollidePitch) CamCollidePitch = Extra;
		else CamCollidePitch = FMath::FInterpTo(CamCollidePitch, Extra, Dt, Extra > CamCollidePitch ? Rise : 1.2f);
		ArmRot.Pitch = FMath::Max(ArmRot.Pitch - CamCollidePitch, -82.f);
		const float F1 = bHoldArm ? 1.f : ClearFrac(Origin, EndAt(ArmRot, WantLen));
		const float Allowed = bHoldArm ? CamCollideLen : (F1 >= 1.f ? WantLen : FMath::Max(F1 * Full - Sock.Size() - 30.f, 0.f));
		if (CamCollideLen < 0.f || Allowed < CamCollideLen || (bUrgent && CamCollideLen < HideD + 150.f * Ls)) CamCollideLen = Allowed;
		else CamCollideLen = FMath::FInterpTo(CamCollideLen, Allowed, Dt, CamCollideLen < CamMinE ? L.LenOutShort : 3.f);
		const FVector CamAt = EndAt(ArmRot, CamCollideLen);
		// (c) hide by the distance to the robot's body (feet + 1 m .. head), not to the capsule centre
		const FVector C = GetActorLocation();
		const float BodyDist = FMath::PointDistToSegment(CamAt, C - FVector(0.f, 0.f, 300.f * Ls), C + FVector(0.f, 0.f, 330.f * Ls));
		const bool bHide = BodyDist < HideD + 150.f * Ls && B < 0.5f;
		if (bHide != bMeshNearCamHidden)
		{
			bMeshNearCamHidden = bHide;
			TArray<USkeletalMeshComponent*> Meshes;
			GetComponents<USkeletalMeshComponent>(Meshes);
			for (USkeletalMeshComponent* SK : Meshes) SK->SetOwnerNoSee(bHide);
		}
		RJLook::GCamAt = CamAt;
		OriginOut = Origin;
		if (L.CamDbg > 0.f)
			UE_LOG(LogRJ, Display, TEXT("RJTEST cam t=%.3f reach0=%.0f extra=%.1f(%.1f) push=%.0f yaw=%.1f pitch=%.1f allowed=%.0f len=%.0f want=%.0f body=%.0f hide=%d lag=%.0f hold=%d fheld=%d"),
				WorldTime, R0, Extra, CamCollidePitch, Push, ArmRot.Yaw, ArmRot.Pitch, Allowed, CamCollideLen, WantLen, BodyDist, bHide ? 1 : 0, LagOff.Size(), bHoldArm ? 1 : 0, bFollowHeld ? 1 : 0);
	}
	Boom->bDoCollisionTest = false;
	Boom->bEnableCameraLag = false;                       // m4_look: own lag above (validated pivot)
	Boom->SetWorldRotation(ArmRot);
	Boom->TargetArmLength = CamCollideLen;
	Boom->SocketOffset = Sock;
	Boom->TargetOffset = OriginOut - Boom->GetComponentLocation();   // world space: lagged pivot + lift over water
	P46CamLoc = RJLook::GCamAt; P46CamQ = ArmRot.Quaternion(); P46CamFov = CamFov;   // P46-cam: this frame's view (probes)
	// P45 test hook: -rjdbgcam=<yaw off>,<arm cm>,<pitch> = a fixed orbit camera around the body (actor yaw + off) for
	// evidence renders of the pose from the side / front; never used by the game
	{
		static FString DbgCam;
		static const bool bDbgCam = FParse::Value(FCommandLine::Get(), TEXT("rjdbgcam="), DbgCam);
		if (bDbgCam && !IsAI())
		{
			TArray<FString> Parts; DbgCam.ParseIntoArray(Parts, TEXT(","));
			const float Yo = Parts.Num() > 0 ? FCString::Atof(*Parts[0]) : 90.f;
			const float Len = Parts.Num() > 1 ? FCString::Atof(*Parts[1]) : 1800.f;
			const float Pi = Parts.Num() > 2 ? FCString::Atof(*Parts[2]) : -10.f;
			// P47-repair (check v11, rule 27 i on the side-camera terrain render: the touchdown re-expresses the actor yaw by 180 deg and
			// this camera swung with it): in a crash the orbit keeps the impact's framing yaw
			const float BaseYaw = (Mode == ERJMode::Crash && bCrashP47) ? CrashCamYaw : GetActorRotation().Yaw;
			Boom->SetWorldRotation(FRotator(Pi, BaseYaw + Yo, 0.f));
			Boom->TargetArmLength = Len;
			Boom->SocketOffset = FVector::ZeroVector;
			Boom->TargetOffset = CentroidWorld() - Boom->GetComponentLocation();
			P46CamQ = FRotator(Pi, BaseYaw + Yo, 0.f).Quaternion(); P46CamLoc = CentroidWorld() - P46CamQ.GetForwardVector() * Len;
			if (bMeshNearCamHidden)
			{
				bMeshNearCamHidden = false;
				TArray<USkeletalMeshComponent*> Meshes; GetComponents<USkeletalMeshComponent>(Meshes);
				for (USkeletalMeshComponent* SK : Meshes) SK->SetOwnerNoSee(false);
			}
		}
	}
	Cam->SetFieldOfView(CamFov);
	// P46-cam probes (bot runs with a CSV only; tokens in the events column for Tools/test/rules_p46_cam.py):
	//   p46ret:<c>      rule 25: aiming (the aim view fully in): signed clearance of the screen centre (the reticle) from the
	//                   robot's projected bone box, in half screen heights (+ = the reticle is off the robot)
	//   p46mv:<v>:<a>   rule 26: the melee camera's target: the visible share of its projected box (on screen, not covered by
	//                   the player's box when the player is nearer) and the two-shot weight
	{
		static const bool bProbe = FCString::Strifind(FCommandLine::Get(), TEXT("-rjlog=")) != nullptr;
		if (bProbe && !bAI)
		{
			const float Asp = P46Aspect();
			FBox2D Bp(ForceInit);
			const bool bP = P46ScreenBox(this, Bp);
			if (bP && Combat && Combat->bAiming && AimCamA >= 0.999f)
			{
				const FBox2D Bh(FVector2D(Bp.Min.X * Asp, Bp.Min.Y), FVector2D(Bp.Max.X * Asp, Bp.Max.Y));
				float Clr;
				if (Bh.Min.X < 0.f && Bh.Max.X > 0.f && Bh.Min.Y < 0.f && Bh.Max.Y > 0.f)
					Clr = -FMath::Min(FMath::Min(-Bh.Min.X, Bh.Max.X), FMath::Min(-Bh.Min.Y, Bh.Max.Y));
				else
				{
					const float Dx = FMath::Max(FMath::Max(Bh.Min.X, -Bh.Max.X), 0.f), Dy = FMath::Max(FMath::Max(Bh.Min.Y, -Bh.Max.Y), 0.f);
					Clr = FMath::Sqrt(Dx * Dx + Dy * Dy);
				}
				LastEventNames += FString::Printf(TEXT("p46ret:%.3f "), Clr);
			}
			ARJCharacter* MT = MeleeCamTgt.Get();
			if (MT && !MT->IsDead())   // (a kill bursts the body: nothing left to see)
			{
				FBox2D Bt(ForceInit);
				if (P46ScreenBox(MT, Bt))
				{
					auto Area = [](const FBox2D& X) { return FMath::Max(X.Max.X - X.Min.X, 0.f) * FMath::Max(X.Max.Y - X.Min.Y, 0.f); };
					auto Isect = [](const FBox2D& X, const FBox2D& Y) { return FBox2D(FVector2D(FMath::Max(X.Min.X, Y.Min.X), FMath::Max(X.Min.Y, Y.Min.Y)), FVector2D(FMath::Min(X.Max.X, Y.Max.X), FMath::Min(X.Max.Y, Y.Max.Y))); };
					const FBox2D On = Isect(Bt, FBox2D(FVector2D(-1.f, -1.f), FVector2D(1.f, 1.f)));
					const bool bPlayerNearer = FVector::DistSquared(CentroidWorld(), P46CamLoc) < FVector::DistSquared(MT->CentroidWorld(), P46CamLoc);
					const float Cov = (bP && bPlayerNearer) ? Area(Isect(On, Bp)) : 0.f;
					const float Vis = Area(Bt) > 0.f ? FMath::Clamp((Area(On) - Cov) / Area(Bt), 0.f, 1.f) : 0.f;
					LastEventNames += FString::Printf(TEXT("p46mv:%.2f:%.2f "), Vis, MeleeFrameA);
				}
				else LastEventNames += FString::Printf(TEXT("p46mv:0.00:%.2f "), MeleeFrameA);
			}
		}
	}
	// P40: the sonic boom's short decaying shake (the view only; the rig and its collision are untouched)
	{
		const float St = WorldTime - BoomShakeT0;
		FRotator Shake = FRotator::ZeroRotator;
		if (St >= 0.f && St < T.BoomShakeTime)
		{
			const float A = T.BoomShakeDeg * FMath::Square(1.f - St / FMath::Max(T.BoomShakeTime, 0.01f));
			Shake = FRotator(A * FMath::Sin(2.f * PI * 11.f * St), 0.7f * A * FMath::Sin(2.f * PI * 7.3f * St + 1.1f), 0.5f * A * FMath::Sin(2.f * PI * 5.1f * St + 2.3f));
		}
		Cam->SetRelativeRotation(Shake);
	}

	// control card (m3_look 8): auto-hide after 12 s on screen (counted once the spawn fade has released, LookReadyAt) even
	// without a transform; H still toggles it
	if (!bCardAutoHidden)
	{
		if (LookReadyAt >= 0.f) CardT += Dt;
		if (!bShowControls) bCardAutoHidden = true;          // the player hid it already
		else if (CardT > 12.f) { bShowControls = false; bCardAutoHidden = true; }
	}
	(void)M;
}

// Lambo phase 2A2: a vehicle form's own camera (TickVehicleCamera) reports its camera position for the leaf cone and keeps the
// robot rig's lagged pivot continuous for the return to the robot rig
void ARJCharacter::SetLookCamAt(const FVector& CamAt, const FVector& LagPivot)
{
	RJLook::GOwner = this;
	RJLook::GCamAt = CamAt;
	RJLook::GLagPivot = LagPivot;
}

void ARJCharacter::TickExposure()
{
	// auto exposure with altitude compensation (street bias -> high bias) and clamped brightness (EV100, extended
	// luminance range), plus the film's grade (m3_look). The camera's post-process overrides the map's unbound volume.
	RJLook::Parse();
	const RJLook::FLook& L = RJLook::GLook;
	const float Alt = FMath::Max(LastAGL, 0.f);
	const float A = FMath::Clamp((Alt - 3000.f) / 60000.f, 0.f, 1.f);
	FPostProcessSettings& S = Cam->PostProcessSettings;
	S.bOverride_AutoExposureBias = true;
	S.AutoExposureBias = FMath::Lerp(L.BiasStreet, L.BiasHigh, A);
	S.bOverride_AutoExposureMinBrightness = S.bOverride_AutoExposureMaxBrightness = true;
	if (!FMath::IsNaN(TestFixedEV))
	{
		S.AutoExposureMinBrightness = S.AutoExposureMaxBrightness = TestFixedEV;
		S.AutoExposureBias = 0.f;
	}
	else
	{
		S.AutoExposureMinBrightness = L.EvMin;
		S.AutoExposureMaxBrightness = FMath::Max(L.EvMax, L.EvMin);
	}
	// robot fill + kick follow the camera's yaw (film: fill from the camera side 10.9 deg right of the view, 33.6 deg down;
	// kick from behind-right, 57.5 deg left of the view, 43.6 deg down)
	// Their strength adapts (film: fixed fills for a backlit robot): full when the camera looks toward the sun, ~60 % with the
	// sun behind the camera; in a building's shadow the fill drops to 55 % and the kick (a sun-like rim) to 30 %, so a shaded
	// robot does not glow.
	if (LookFill && LookKick)
	{
		const float CamYaw = Cam->GetComponentRotation().Yaw;
		LookFill->SetWorldRotation(FRotator(L.FillPitch, CamYaw + 10.9f, 0.f));
		LookKick->SetWorldRotation(FRotator(L.KickPitch, CamYaw - 57.5f, 0.f));
		if (!RJLook::GSun.IsValid())
			for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
				if (It->GetLightComponent() && It->GetLightComponent()->LightingChannels.bChannel0) { RJLook::GSun = *It; break; }
		float Back = 1.f, Shade = 0.f;
		if (ADirectionalLight* Sun = RJLook::GSun.Get())
		{
			const FVector Travel = Sun->GetLightComponent()->GetForwardVector();
			const FVector CamF = Cam->GetForwardVector().GetSafeNormal2D();
			Back = FMath::Clamp(0.5f + 0.5f * FVector::DotProduct(CamF, -Travel.GetSafeNormal2D()), 0.f, 1.f);
			FHitResult H;
			FCollisionQueryParams Q(SCENE_QUERY_STAT(RJLookShade), false, this);
			const FVector C = GetActorLocation() + FVector(0.f, 0.f, 150.f);
			Shade = GetWorld()->LineTraceSingleByChannel(H, C, C - Travel * 30000.f, ECC_Visibility, Q) ? 1.f : 0.f;
		}
		const float Dt = GetWorld()->GetDeltaSeconds();
		RJLook::GShade = FMath::FInterpTo(RJLook::GShade, Shade, Dt, 4.f);
		// m4_look: sky openness around the robot (17 rays: zenith, 8 at 55 deg, 8 at 25 deg; 600 m), sampled every 0.1 s,
		// smoothed (~0.5 s). Measured (film scenario, -rjlook=fill=0:kick=0 vs the default): the fills alone lift the street robot
		// from luma ~30 to ~115 (film street ~30-45) while the roof needs them (25 -> 60; film ~72): the street auto exposure is
		// ~2.5-3 EV above the roof's, so the same lux reads ~3x brighter there.
		if (WorldTime >= RJLook::GOpenNext)
		{
			RJLook::GOpenNext = WorldTime + 0.1f;
			const FVector C = GetActorLocation() + FVector(0.f, 0.f, 200.f);
			int32 Clear = 0, N = 0;
			FHitResult H;
			FCollisionQueryParams Q(SCENE_QUERY_STAT(RJLookOpen), false, this);
			auto Ray = [&](const FVector& Dir) { ++N; if (!GetWorld()->LineTraceSingleByChannel(H, C, C + Dir * 60000.f, ECC_Visibility, Q)) ++Clear; };
			Ray(FVector::UpVector);
			for (int32 I = 0; I < 8; ++I)
			{
				const float Az = I * 45.f + 22.5f;
				Ray(FRotator(55.f, Az, 0.f).Vector());
				Ray(FRotator(25.f, Az + 22.5f, 0.f).Vector());
			}
			RJLook::GOpenNow = N > 0 ? float(Clear) / float(N) : 1.f;
			const float E = RJLook::ReadExposure(this);
			if (E > 0.f) RJLook::GExp = RJLook::GExp > 0.f ? FMath::Exp(FMath::Lerp(FMath::Loge(RJLook::GExp), FMath::Loge(E), 0.35f)) : E;
		}
		RJLook::GOpen = FMath::FInterpTo(RJLook::GOpen, RJLook::GOpenNow, Dt, 2.f);
		const float Open = FMath::SmoothStep(L.OpenLo, FMath::Max(L.OpenHi, L.OpenLo + 0.01f), RJLook::GOpen);
		float K = FMath::Lerp(L.StreetMul, 1.f, Open);
		if (L.ExpRef > 0.f && RJLook::GExp > 0.f)
			K = FMath::Clamp(FMath::Pow(L.ExpRef / RJLook::GExp, L.ExpAlpha), L.ExpKMin, 1.f);
		const float SunSide = FMath::Lerp(L.SunSideMul, 1.f, Back);
		LookFill->SetIntensity(L.Fill * K * SunSide * FMath::Lerp(0.6f, 1.f, Back) * FMath::Lerp(1.f, 0.55f, RJLook::GShade));
		LookKick->SetIntensity(L.Kick * K * SunSide * FMath::Lerp(0.5f, 1.f, Back) * FMath::Lerp(1.f, 0.3f, RJLook::GShade));
		if (L.CamDbg > 0.f && FMath::Fmod(WorldTime, 0.5f) < Dt)
			UE_LOG(LogRJ, Display, TEXT("RJTEST look t=%.2f open=%.2f(now %.2f) K=%.2f back=%.2f shade=%.2f agl=%.0f exp=%.4f"),
				WorldTime, RJLook::GOpen, RJLook::GOpenNow, K, Back, RJLook::GShade, LastAGL, RJLook::GExp);
	}
	// m4_look: leaf fade cone camera -> robot (M_Leaves via MPC_RJLook; the material ignores it until RJTarget.w = 1)
	if (!RJLook::GMPCTried)
	{
		RJLook::GMPCTried = true;
		RJLook::GMPC = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/RobotJet/City/Materials/MPC_RJLook.MPC_RJLook"), nullptr, LOAD_NoWarn | LOAD_Quiet);
		UE_LOG(LogRJ, Display, TEXT("RJTEST look leaf MPC %s"), RJLook::GMPC.IsValid() ? TEXT("found") : TEXT("missing (no leaf cone fade)"));
	}
	if (UMaterialParameterCollection* MPC = RJLook::GMPC.Get())
		if (UMaterialParameterCollectionInstance* MI = GetWorld()->GetParameterCollectionInstance(MPC))
		{
			const FVector Cp = RJLook::GOwner.Get() == this ? RJLook::GCamAt : Cam->GetComponentLocation();
			const FVector Tp = GetActorLocation();
			MI->SetVectorParameterValue(TEXT("RJCam"), FLinearColor(float(Cp.X), float(Cp.Y), float(Cp.Z), 1.f));
			MI->SetVectorParameterValue(TEXT("RJTarget"), FLinearColor(float(Tp.X), float(Tp.Y), float(Tp.Z), 1.f));
			const float Ls = Tu().CamLenScale;   // Lambo 2A2: the leaf cone x s on the car robot (jet 1.0: today's values)
			MI->SetVectorParameterValue(TEXT("RJLeafCone"), FLinearColor(L.LeafR0 * Ls, L.LeafR1 * Ls, L.LeafSoft * Ls, L.LeafStop * Ls));
		}
	if (bLookInit) return;
	bLookInit = true;

	// ---- grade (cool neutral like the film: UE WhiteTemp above 6500 WARMS the picture) ----
	S.bOverride_WhiteTemp = S.bOverride_WhiteTint = true;
	S.WhiteTemp = L.WhiteTemp; S.WhiteTint = L.WhiteTint;
	S.bOverride_ColorSaturation = true; S.ColorSaturation = FVector4(L.Sat, L.Sat, L.Sat, 1.f);
	S.bOverride_ColorContrast = true; S.ColorContrast = FVector4(L.Contrast, L.Contrast, L.Contrast, 1.f);
	S.bOverride_ColorGamma = true; S.ColorGamma = FVector4(L.Gamma, L.Gamma, L.Gamma, 1.f);
	S.bOverride_ColorOffsetShadows = true; S.ColorOffsetShadows = FVector4(L.ShadowR, L.ShadowG, L.ShadowB, 0.f);
	S.bOverride_ColorGainHighlights = true; S.ColorGainHighlights = FVector4(L.GainHiR, L.GainHiG, L.GainHiB, 1.f);
	S.bOverride_BloomIntensity = true; S.BloomIntensity = L.Bloom;
	S.bOverride_BloomThreshold = true; S.BloomThreshold = L.BloomThr;
	S.bOverride_VignetteIntensity = true; S.VignetteIntensity = L.Vignette;
	S.bOverride_SceneFringeIntensity = true; S.SceneFringeIntensity = L.Fringe;
	if (L.Indirect >= 0.f) { S.bOverride_IndirectLightingIntensity = true; S.IndirectLightingIntensity = L.Indirect; }

	// ---- robot fill + kick: the film's two robot-only suns (light-linked; here lighting channel 1, which only the robot
	// meshes use besides the sun), kept camera-relative every frame above ----
	if (FillLight) { FillLight->SetVisibility(false); FillLight->SetIntensity(0.f); }
	auto MakeSun = [&](const TCHAR* Name, float Lux, const FLinearColor& Col, float AngleDeg) -> UDirectionalLightComponent*
	{
		UDirectionalLightComponent* D = NewObject<UDirectionalLightComponent>(this, Name);
		D->SetUsingAbsoluteLocation(true); D->SetUsingAbsoluteRotation(true);
		D->SetMobility(EComponentMobility::Movable);
		D->bAtmosphereSunLight = false;
		D->SetCastShadows(false);
		D->bAffectsWorld = true;
		D->SetLightingChannels(false, true, false);
		D->SetIntensity(Lux);
		D->SetLightColor(Col);
		D->LightSourceAngle = AngleDeg;
		D->IndirectLightingIntensity = 0.f;
		D->VolumetricScatteringIntensity = 0.f;
		D->bAffectGlobalIllumination = false;
		D->SetupAttachment(GetRootComponent());
		D->RegisterComponent();
		return D;
	};
	LookFill = MakeSun(TEXT("LookFill"), L.Fill, FLinearColor(0.95f, 0.97f, 1.0f), 8.f);
	LookKick = MakeSun(TEXT("LookKick"), L.Kick, FLinearColor(1.0f, 0.93f, 0.84f), 4.f);

	// ---- test-only world overrides (tuning runs; shipped values are in the map) ----
	int32 NSun = 0, NSky = 0, NFog = 0;
	for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
	{
		if (L.Sun >= 0.f) { It->GetLightComponent()->SetIntensity(L.Sun); ++NSun; }
		if (L.SunR >= 0.f) It->GetLightComponent()->SetLightColor(FLinearColor(L.SunR, L.SunG, L.SunB));
	}
	for (TActorIterator<ASkyLight> It(GetWorld()); It; ++It)
	{
		if (L.Sky >= 0.f) { It->GetLightComponent()->SetIntensity(L.Sky); ++NSky; }
		if (L.SkyR >= 0.f) It->GetLightComponent()->SetLightColor(FLinearColor(L.SkyR, L.SkyG, L.SkyB));
	}
	for (TActorIterator<AExponentialHeightFog> It(GetWorld()); It; ++It)
	{
		if (L.FogD >= 0.f) { It->GetComponent()->SetFogDensity(L.FogD); ++NFog; }
		if (L.FogStart >= 0.f) It->GetComponent()->SetStartDistance(L.FogStart);
	}
	for (TActorIterator<ASkyAtmosphere> It(GetWorld()); It; ++It)
		if (USkyAtmosphereComponent* SA = It->GetComponent())
		{
			if (L.Mie >= 0.f) SA->SetMieScatteringScale(0.003996f * L.Mie);           // multiplier of the engine default
			if (L.Rayleigh >= 0.f) SA->SetRayleighScatteringScale(0.0331f * L.Rayleigh);
			if (L.SkyLum >= 0.f) SA->SetSkyLuminanceFactor(FLinearColor(L.SkyLum, L.SkyLum, L.SkyLum));
			if (L.Aps >= 0.f) SA->SetAerialPespectiveViewDistanceScale(L.Aps);
		}
	for (TActorIterator<AExponentialHeightFog> It(GetWorld()); It; ++It)
	{
		if (L.FogMaxOp >= 0.f) It->GetComponent()->SetFogMaxOpacity(L.FogMaxOp);
		if (L.FogFall >= 0.f) It->GetComponent()->SetFogHeightFalloff(L.FogFall);
		if (L.FogInsc >= 0.f) It->GetComponent()->SetFogInscatteringColor(FLinearColor(0.55f, 0.62f, 0.72f) * L.FogInsc);
	}
	if (L.Cloud >= 0.f)
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
			if (It->GetClass()->GetName() == TEXT("VolumetricCloud")) It->SetActorHiddenInGame(L.Cloud < 0.5f);
	UE_LOG(LogRJ, Display, TEXT("RJTEST look wt=%.0f tint=%.2f sat=%.2f con=%.2f shadows=(%.3f,%.3f,%.3f) ev=[%.1f,%.1f] bias=%.2f/%.2f fill=%.2f kick=%.2f gi=%.2f sun=%.1f(%d) sky=%.2f(%d) fogd=%.4f(%d) cammin=%.0f"),
		L.WhiteTemp, L.WhiteTint, L.Sat, L.Contrast, L.ShadowR, L.ShadowG, L.ShadowB, L.EvMin, L.EvMax, L.BiasStreet, L.BiasHigh,
		L.Fill, L.Kick, L.Indirect, L.Sun, NSun, L.Sky, NSky, L.FogD, NFog, L.CamMin);
}

// ---- P46-cam: screen probes ----
float ARJCharacter::P46Aspect() const
{
	if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
	{
		const FIntPoint Sz = GEngine->GameViewport->Viewport->GetSizeXY();
		if (Sz.X > 0 && Sz.Y > 0) return float(Sz.X) / float(Sz.Y);
	}
	return 16.f / 9.f;
}

bool ARJCharacter::P46ScreenBox(const ARJCharacter* Who, FBox2D& Out) const
{
	Out = FBox2D(ForceInit);
	const USkeletalMeshComponent* SK = Who ? Who->GetMesh() : nullptr;
	if (!SK) return false;
	const TArray<FTransform>& CS = SK->GetComponentSpaceTransforms();
	const FTransform& CT = SK->GetComponentTransform();
	const float Tx = FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(P46CamFov, 10.f, 170.f) * 0.5f));
	const float Ty = Tx / P46Aspect();
	int32 N = 0;
	for (const FTransform& Bn : CS)
	{
		const FVector L = P46CamQ.UnrotateVector(CT.TransformPosition(Bn.GetLocation()) - P46CamLoc);
		if (L.X < 10.f) continue;
		Out += FVector2D(L.Y / L.X / Tx, L.Z / L.X / Ty);
		++N;
	}
	return N > CS.Num() / 2;
}
