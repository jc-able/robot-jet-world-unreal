// ARJCharacter: the state machine (SPEC 2.1-2.5).
#include "RJCharacter.h"
#include "RJTransformerDef.h"   // Lambo phase 1
#include "RobotJetWorld.h"
#include "RJMovement.h"
#include "RJAnimInstance.h"
#include "RJClipData.h"
#include "RJAudioComponent.h"
#include "RJAudioCues.h"
#include "RJFxComponent.h"
#include "RJGameConfig.h"
#include "RJTuning.h"
#include "Misc/Parse.h"
#include "Misc/CommandLine.h"
#include "RJPlayerController.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "CollisionQueryParams.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "NiagaraFunctionLibrary.h"

static bool CVarRJDebugFold = false;
static FVector Flat(const FVector& V) { return FVector(V.X, V.Y, 0.f); }
static float Smooth01(float X) { X = FMath::Clamp(X, 0.f, 1.f); return X * X * (3.f - 2.f * X); }

// ================================================================================================ dispatch
void ARJCharacter::TickModes(float Dt)
{
	// a clip started inside this frame's movement tick (touchdown: started at the sub-frame overshoot) is not advanced again
	if (!LocoPose() && !bClockFresh) Clock.Advance(Dt);
	bClockFresh = false;
	bPoseClockDone = true;
	WallHitCooldown -= Dt;
	HandleAirWallHit();
	HandleGroundWallHit();
	RJMove()->bWallBounce = Mode == ERJMode::Robot || Mode == ERJMode::Land;
	switch (Mode)
	{
	case ERJMode::Robot: TickRobot(Dt, true); break;
	case ERJMode::Dash: TickDash(Dt); break;
	case ERJMode::Fold: TickFold(Dt); break;
	case ERJMode::Jet: TickVehicle(Dt); break;     // Lambo phase 1: the jet = TickJet
	case ERJMode::Drive: TickVehicle(Dt); break;   // Lambo phase 1: the car's Drive (nothing for the jet)
	case ERJMode::Unfold: TickUnfold(Dt); break;
	case ERJMode::Fall: TickFall(Dt); break;
	case ERJMode::Land: TickLand(Dt); break;
	case ERJMode::Crash: TickCrash(Dt); break;   // P44-combat (RJCharacterCrash.cpp)
	case ERJMode::Dead: TickDead(Dt); break;     // P44-combat
	default: break;
	}
	// m2 brief 7 (slopes): on rough ground the capsule steps up / snaps down bumps up to the 1.5 m step height in one
	// frame; the part of a height change beyond what the slope at this speed explains goes into the visual pivot offset,
	// which eases out (no pops: the body follows the terrain smoothly)
	{
		const bool bOnGround = RJMove()->IsMovingOnGround() && (Mode == ERJMode::Robot || Mode == ERJMode::Dash || Mode == ERJMode::Land);
		const float Z = GetActorLocation().Z;
		if (bOnGround && bWasOnGround && Dt > 0.f)
		{
			const float Dz = Z - LastCapZ;
			const float Allow = (GetVelocity().Size2D() * 0.6f + 60.f) * Dt;   // ~31 deg of slope at the current speed
			const float Excess = Dz - FMath::Clamp(Dz, -Allow, Allow);
			if (FMath::Abs(Excess) > 0.5f && FMath::Abs(Excess) < 200.f)
			{
				PivotOffset.Z -= Excess;
				PivotOffset = PivotOffset.GetClampedToMaxSize(300.f);
			}
		}
		bWasOnGround = bOnGround;
		LastCapZ = Z;
	}
	{
		// m3: the horizontal part eases at a gentler, near-constant rate (a 0.5 m landing step over ~0.8 s, no lurch)
		const FVector2D H(PivotOffset.X, PivotOffset.Y);
		const FVector2D Hn = FMath::Vector2DInterpConstantTo(H, FVector2D::ZeroVector, Dt, FMath::Max(H.Size() * 1.5f, 25.f));
		PivotOffset.Z = FMath::FInterpConstantTo(PivotOffset.Z, 0.f, Dt, FMath::Max(FMath::Abs(PivotOffset.Z) * 4.f, 30.f));
		PivotOffset.X = Hn.X; PivotOffset.Y = Hn.Y;
	}
	MeshPivot->SetRelativeLocation(PivotOffset);
	// wall-hit tumble: a damped body roll (and a forward pitch, critically damped: never a backward overshoot) on top of
	// the fall attitude
	{
		const float K = 45.f;
		TumbleRollV += (-K * TumbleRoll - 2.f * 0.45f * FMath::Sqrt(K) * TumbleRollV) * Dt;
		TumbleRoll += TumbleRollV * Dt;
		TumblePitchV += (-K * TumblePitch - 2.f * FMath::Sqrt(K) * TumblePitchV) * Dt;
		TumblePitch = FMath::Min(TumblePitch + TumblePitchV * Dt, 0.f);
		if (!(Mode == ERJMode::Fall || Mode == ERJMode::Unfold || Mode == ERJMode::Fold)) { TumbleRoll = TumbleRollV = TumblePitch = TumblePitchV = 0.f; }
	}
	// m3 body kick (wall stagger, landing stumble): damped springs, applied on top of the lean in TickPose
	{
		const float Kp = 40.f, Kz = 60.f;
		if (KickDriveLeft > 0.f)
		{
			// ramped impulse: a triangle-free constant feed over BodyKickRamp s
			const float F = FMath::Min(Dt, KickDriveLeft) / BodyKickRamp;
			BodyKickPV += KickDrive.X * F; BodyKickRV += KickDrive.Y * F; BodyKickZV += KickDrive.Z * F;
			KickDriveLeft -= Dt;
			if (KickDriveLeft <= 0.f) KickDrive = FVector::ZeroVector;
		}
		BodyKickPV += (-Kp * BodyKickP - 2.f * 0.55f * FMath::Sqrt(Kp) * BodyKickPV) * Dt; BodyKickP += BodyKickPV * Dt;
		BodyKickRV += (-Kp * BodyKickR - 2.f * 0.55f * FMath::Sqrt(Kp) * BodyKickRV) * Dt; BodyKickR += BodyKickRV * Dt;
		BodyKickZV += (-Kz * BodyKickZ - 2.f * 0.7f * FMath::Sqrt(Kz) * BodyKickZV) * Dt; BodyKickZ += BodyKickZV * Dt;
		if (!(Mode == ERJMode::Robot || Mode == ERJMode::Dash || Mode == ERJMode::Land)) { BodyKickP = BodyKickPV = BodyKickR = BodyKickRV = BodyKickZ = BodyKickZV = 0.f; KickDrive = FVector::ZeroVector; KickDriveLeft = 0.f; }
	}
	// mesh pivot: jet attitude in flight / unfold, identity on foot (body rotation lives in the clips)
	if (Mode == ERJMode::Jet || Mode == ERJMode::JetBrake || Mode == ERJMode::Unfold || Mode == ERJMode::Fall)
	{
		const FQuat YawQ = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion();
		MeshPivot->SetRelativeRotation(YawQ.Inverse() * Att * FRotator(TumblePitch, 0.f, TumbleRoll).Quaternion());
	}
	else if (Mode == ERJMode::Crash || Mode == ERJMode::Dead)
	{
		CrashPose(Dt);   // P44-combat: the crash / death pivot (attitude, face-up fallback, lowering)
	}
	else
	{
		MeshPivot->SetRelativeRotation(FQuat::Identity);
	}
}

// ================================================================================================ robot on foot
void ARJCharacter::TickRobot(float Dt, bool bAllowTransform)
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	const FVector Want = MoveWorld();
	const float Mag = FMath::Min(Want.Size(), 1.f);
	M->bRobotDrive = true;
	M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 1.f;
	// P46-repair (critic_controls: a get-up with the stick held spun the body 120 deg in 0.2 s, one foot skidding 1.3 m): for
	// 0.7 s after a get-up the turn toward the stick runs at 35 % for 0.35 s, then eases back (the first steps turn, not a spin)
	// P47-crash (brief item 5; the critic's 120 deg spin / 130 cm skid after a crash get-up): GetUpEaseT is 1.2 s after a crash, the turn
	// runs at 20 % for its first 0.5 s and eases back over the last 0.7 s
	if (GetUpEaseT > 0.f) { GetUpEaseT -= Dt; M->SteerScale = GetUpEaseLong ? FMath::Lerp(1.f, 0.2f, FMath::Clamp(GetUpEaseT / 0.7f, 0.f, 1.f)) : FMath::Lerp(1.f, 0.35f, FMath::Clamp(GetUpEaseT / 0.35f, 0.f, 1.f)); }
	else GetUpEaseLong = false;
	M->DesiredDir = Mag > 0.1f ? Want / FMath::Max(Want.Size(), 1e-3f) : FVector::ZeroVector;
	M->InputDir = M->DesiredDir;
	if (T.MoveScheme == 1)
	{
		const bool bWalk = In.bWalk || (In.bPad && Mag < 0.5f);
		M->DesiredSpeed = Mag > 0.1f ? (bWalk ? T.WalkSpeed : T.RunSpeed) : 0.f;
	}
	else
	{
		// P44-controls (SPEC v3 1.2): pad analog speed on the dead-zone-rescaled stick: walk band (2.5-4.4 m/s), jog band
		// (8-14 m/s, the walk/run phase blend), run (20.5 m/s); keyboard W = run, Ctrl / Alt held = walk
		float Sp = 0.f;
		if (Mag > 0.1f)
		{
			if (In.bWalk) Sp = T.WalkSpeed;
			else if (!In.bPad || Mag >= T.PadRunStick) Sp = T.RunSpeed;
			else if (Mag < T.PadWalkStick) Sp = FMath::Lerp(T.PadWalkSpeeds.X, T.PadWalkSpeeds.Y, FMath::Clamp((Mag - 0.1f) / FMath::Max(T.PadWalkStick - 0.1f, 0.01f), 0.f, 1.f));
			else Sp = FMath::Lerp(T.PadJogSpeeds.X, T.PadJogSpeeds.Y, FMath::Clamp((Mag - T.PadWalkStick) / FMath::Max(T.PadRunStick - T.PadWalkStick, 0.01f), 0.f, 1.f));
		}
		M->DesiredSpeed = Sp;
	}
	if (SurfaceAt(GetActorLocation()) == ERJSurface::Water)
	{
		// wading run (<= 3 m deep, <= 9 m/s) with a wake; deeper water pushes the robot back
		M->DesiredSpeed = FMath::Min(M->DesiredSpeed, T.WadeMaxSpeed);
		FHitResult Wh, Gh;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJWade), false, this);
		const FVector P = GetActorLocation();
		const bool bW = GetWorld()->LineTraceSingleByChannel(Wh, P + FVector(0.f, 0.f, 500.f), P - FVector(0.f, 0.f, 2000.f), RJ_ECC_JET, Q);
		const bool bG = GetWorld()->LineTraceSingleByChannel(Gh, P + FVector(0.f, 0.f, 500.f), P - FVector(0.f, 0.f, 3000.f), RJ_ECC_GROUND, Q);
		const float Depth = (bW && bG) ? Wh.ImpactPoint.Z - Gh.ImpactPoint.Z : 0.f;
		if (Depth > T.WadeMaxDepth && Flat(M->Velocity).Size() > 10.f)
		{
			M->Velocity -= Flat(M->Velocity).GetSafeNormal() * FMath::Min(Flat(M->Velocity).Size(), 2000.f * Dt) * 2.f;
			M->DesiredSpeed = 0.f;
		}
		const FVector Vw = Flat(GetVelocity());
		if (Cfg && Cfg->Wake && Vw.Size() > 100.f && FMath::Fmod(WorldTime, 0.2f) < Dt && bW)
			Fx->Spawn(Cfg->Wake, FVector(P.X, P.Y, Wh.ImpactPoint.Z), Vw.Rotation(), { { TEXT("Scale"), FMath::Clamp(Vw.Size() / 900.f, 0.3f, 1.5f) } });
	}

	FilterWallInput();   // m3 brief 2: never pressed into a wall
	{
		// m4: whatever the sweeps miss (a trunk next to a wall, a low ledge): input held, a walk / run wanted, but no ground speed
		// for 0.3 s = blocked: stand (idle) until the input turns > 30 deg away or is released (never running in place)
		const bool bTry = Mag > 0.1f && M->DesiredSpeed > 0.f && M->IsMovingOnGround() && Mode == ERJMode::Robot;
		if (!bTry || (!BlockedDir.IsNearlyZero() && FVector::DotProduct(Want.GetSafeNormal(), BlockedDir) < 0.866f)) { BlockedT = 0.f; BlockedDir = FVector::ZeroVector; }
		else if (BlockedDir.IsNearlyZero())
		{
			BlockedT = Flat(GetVelocity()).Size() < 50.f ? BlockedT + Dt : 0.f;
			if (BlockedT >= 0.3f) BlockedDir = Want.GetSafeNormal();
		}
		if (!BlockedDir.IsNearlyZero()) { M->DesiredDir = FVector::ZeroVector; M->DesiredSpeed = 0.f; }
	}
	// facing = velocity (turn in place toward the input when slow)
	const FVector V = Flat(GetVelocity());
	float Yaw = GetActorRotation().Yaw;
	if (bHoldFacing) {}   // m4: a backward-drift landing keeps facing the wall while the drift brakes out
	else if (M->bTrunkSwerve && Mag > 0.1f && V.Size() >= T.PivotSpeed && FVector::DotProduct(V.GetSafeNormal(), Want.GetSafeNormal()) > -0.17f)
		Yaw = TurnFacing(Want.Rotation().Yaw, Dt);   // m4: a sidestep round a trunk faces the input (not when it slid the robot back)
	else if (V.Size() < T.PivotSpeed && !M->HeadingDir.IsNearlyZero() && !M->DesiredDir.IsNearlyZero()) Yaw = TurnFacing(M->HeadingDir.Rotation().Yaw, Dt);   // slow pivot: the body's own heading (PivotRateDeg; m4: no step when the facing was elsewhere)
	else if (V.Size() > 50.f) Yaw = TurnFacing(V.Rotation().Yaw, Dt);   // m4: rate limited (a wall graze turns the velocity in one frame)
	else if (!M->DesiredDir.IsNearlyZero()) Yaw = FMath::FixedTurn(Yaw, M->DesiredDir.Rotation().Yaw, 240.f * Dt);
	SetActorRotation(FRotator(0.f, Yaw, 0.f));
	// two-step planted stop (SPEC 2.1): released below StopPlantSpeed, the robot creeps at the walk's slowest matched rate
	// until two footfalls have landed (or 1.2 s), then stops on planted feet and idles
	// P44-controls: the Normal scheme brakes straight to a stop (Braking; run -> stop ~0.5 s) unless StopPlantMaxTime > 0
	// asks for a creep of at most that long; Heavy keeps the old two steps / 1.2 s
	const float StopCap = T.MoveScheme == 1 ? 1.2f : T.StopPlantMaxTime;
	if (Mag > 0.1f || !M->IsMovingOnGround() || bSkipLoco) { StopSteps = -1; StopT = 0.f; }
	else if (StopSteps < 0 && StopCap > 0.f && V.Size() < T.StopPlantSpeed && V.Size() > 60.f && !bFoldPending) { StopSteps = 0; StopT = 0.f; }
	if (StopSteps >= 0 && StopSteps < 2 && StopT < StopCap)
	{
		StopT += Dt;
		M->DesiredSpeed = FMath::Min(V.Size(), 0.8f * T.WalkSpeed);
		M->DesiredDir = V.GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
	}
	if (!bSkipLoco) TickLocomotionAnim(Dt);
	// robot wall impacts: URJMovement's ground wall hit -> HandleGroundWallHit (m3 brief 2)
	PrevGroundSpeed = V.Size();

	if (!bAllowTransform) return;
	if (In.bTransform) RequestFold();
	if (bFoldPending)
	{
		// the press commits to the fold: keep running at the current speed and heading while waiting for the push foot
		M->DesiredSpeed = FMath::Max(M->DesiredSpeed, V.Size());
		if (M->DesiredDir.IsNearlyZero()) M->DesiredDir = V.GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
		URJClipData* C = nullptr; float EntryT = 0.f, Wait = 0.f;
		if (V.Size() < T.RunBandMin * 0.95f) { bFoldPending = false; SetMode(ERJMode::Dash); }
		else if (ChooseFold(C, EntryT, Wait) && Wait <= Dt * 0.5f) { bFoldPending = false; StartFold(C, EntryT, false); }
	}
	if (In.bJump && T.bJumpEnabled && M->IsMovingOnGround() && Mode == ERJMode::Robot)
	{
		Audio->PlayCue("jump");
		const float Before = CentroidAboveRoot();
		M->SetMovementMode(MOVE_Falling);
		// Lambo finish (transforms, item 11; the world role's finding 1): SetMovementMode already ran OnMovementModeChanged's walked-off-a-
		// ledge branch (the boundary sweep, EnterFall, AbsorbJump); the second sweep + EnterFall here lifted the capsule twice and cut the
		// fall pose's crossfade out of the locomotion = a one-frame limb pop (the car robot's foot 2.3 m, the jet's 4.4 m in car_switch).
		// Now only when that branch did not run (no jet bot scenario of the suite jumps: rule J)
		if (Mode != ERJMode::Fall)
		{
			M->SweepVertical(Before - AirZ());   // boundary: run centroid -> air centroid at the capsule centre
			EnterFall(false);
		}
		M->Velocity.Z = T.JumpVz;
	}
}

void ARJCharacter::TickLocomotionAnim(float Dt)
{
	// P46-anim (v8 finding 1): ONE continuous locomotion blend. Idle / Walk / Run weights follow the smoothed speed (with input
	// held the idle share is gone by LocoIdleOutSpeed: the walk cycle steps from the first movement; without input it grows from
	// LocoStopIdleSpeed), every weight moves <= LocoBlendRate per s (9 % per 60 fps frame; the settle into idle LocoIdleInRate),
	// and walk / run share LocoPhase, which runs at v / (the blended stride) so the planted foot keeps its place at every speed
	// (the old 0.8 rate floor slid the feet while braking). The clock clip is only the dominant label (events, visibility).
	const URJTuning& T = Tu();
	URJClipData* Run = ClipFor("Run"); URJClipData* Walk = ClipFor("Walk"); URJClipData* Idle = ClipFor("Idle");
	if (!Run) return;
	URJMovement* M = RJMove();
	const float V = GetVelocity().Size2D();
	const bool bIntent = M->DesiredSpeed > 0.f || M->LockedSpeed > 0.f || Mode == ERJMode::Dash || bFoldPending;
	const float SPrev = LocoSpeedS;
	LocoSpeedS = (bP46WasLoco && Dt > 0.f) ? FMath::FInterpTo(LocoSpeedS, V, Dt, 25.f) : V;
	const bool bBraking = Dt > 0.f && (LocoSpeedS - SPrev) / Dt < -100.f;
	const float S = LocoSpeedS;
	float WI = bIntent ? FMath::Clamp(1.f - S / FMath::Max(T.LocoIdleOutSpeed, 1.f), 0.f, 1.f)
		: FMath::Clamp((T.LocoStopIdleSpeed - S) / FMath::Max(T.LocoStopIdleSpeed - T.LocoIdleFullSpeed, 1.f), 0.f, 1.f);
	if (!Idle) WI = 0.f;
	// a stop (no input) keeps the walk / run mix it had: shifting it while a foot is planted drags that foot (the two clips plant
	// at different places at one phase); the phase slows with the speed and the idle settles in with both feet held
	const float RSpeed = Walk ? Smooth01((S - T.WalkBandMax) / FMath::Max(T.RunBandMin - T.WalkBandMax, 1.f)) : 1.f;
	const float R = (!bIntent && bBraking && bP46WasLoco && P46RunSet >= 0.f && LocoW3[1] + LocoW3[2] > 0.02f) ? LocoRunW : RSpeed;
	const float Tgt[3] = { WI, (1.f - WI) * (1.f - R), (1.f - WI) * R };
	// LocoIdleW / LocoRunW set elsewhere (a landing into the run, a placement, the roll's get-up, a landing ending in place) and
	// the entry into the locomotion snap the weights: each is a cut or plays under a crossfade from the other clip
	if (P46IdleSet < 0.f || (!bP46WasLoco && LocoIdleW == P46IdleSet && LocoRunW == P46RunSet)) { for (int32 i = 0; i < 3; ++i) { LocoW3[i] = Tgt[i]; LocoWV[i] = 0.f; } }
	else if (LocoIdleW != P46IdleSet || LocoRunW != P46RunSet) SnapLocoW(LocoIdleW, LocoRunW);
	const bool bWasFullIdle = LocoW3[0] >= 0.999f;
	{
		// an eased approach (14 /s) capped at the max rate: the weights' own velocity fades out as they arrive (no kink in the
		// centroid's motion when the speed stops changing: rule 8)
		const float MaxStep = (Tgt[0] > LocoW3[0] + 1e-4f ? T.LocoIdleInRate : T.LocoBlendRate) * Dt;
		const float Ease = FMath::Min(1.f, 14.f * Dt);
		float D[3], Mx = 0.f;
		for (int32 i = 0; i < 3; ++i) { D[i] = (Tgt[i] - LocoW3[i]) * Ease; Mx = FMath::Max(Mx, FMath::Abs(D[i])); }
		const float K = Mx > MaxStep ? MaxStep / Mx : 1.f;
		// and the weights' velocity changes <= 180 /s^2 (a lunge from a standstill no longer starts the idle -> walk ramp at full rate
		// in one frame: rule 8 sees no kink at the label switch)
		float Sum = 0.f;
		for (int32 i = 0; i < 3; ++i)
		{
			const float Vw = Dt > 0.f ? D[i] * K / Dt : 0.f;
			LocoWV[i] = Dt > 0.f ? FMath::FInterpConstantTo(LocoWV[i], Vw, Dt, 180.f) : 0.f;
			LocoW3[i] = FMath::Clamp(LocoW3[i] + LocoWV[i] * Dt, 0.f, 1.f); Sum += LocoW3[i];
		}
		if (Sum > 1e-4f) for (int32 i = 0; i < 3; ++i) LocoW3[i] /= Sum;
		else { LocoW3[0] = 1.f; LocoW3[1] = LocoW3[2] = 0.f; }
	}
	LocoIdleW = LocoW3[0];
	LocoRunW = (LocoW3[1] + LocoW3[2]) > 1e-4f ? LocoW3[2] / (LocoW3[1] + LocoW3[2]) : R;
	P46IdleSet = LocoIdleW; P46RunSet = LocoRunW;
	const float LenW = Walk ? FMath::Max(Walk->GetLength(), 0.01f) : 1.f;
	const float LenR = FMath::Max(Run->GetLength(), 0.01f);
	// a start from a full idle: the walk's mid-stance (the swing foot passing the planted one = the pose nearest the idle stance);
	// the planted foot = the one away from the input side, so the first step swings toward it
	if (bWasFullIdle && LocoW3[0] < 0.999f && Walk)
	{
		const FVector Mv = MoveWorld();
		const bool bRight = Mv.Size() > 0.1f && FVector::DotProduct(Mv, GetActorRightVector()) > 0.f;
		// a foot still in a settle step swings; the other one stays planted
		const FName Plant = StepT[0] >= 0.f ? FName("R") : StepT[1] >= 0.f ? FName("L") : bRight ? FName("L") : FName("R");
		StartSwingFoot = Plant == FName("L") ? 1 : 0;   // the other foot leaves its lock at once (TickFootLock)
		// mid-stance = that foot's heel strike + 0.3 cycle (A_Walk duty 0.6)
		float Mid = Plant == FName("L") ? 0.3f : 0.8f;
		for (const FRJClipEvent& E : Walk->Events) if (E.Name == FName("footstep") && E.Side == Plant) { Mid = E.T / LenW + 0.3f; break; }
		LocoPhase = Mid + T.WalkPhaseOffset;
		LocoPhase -= FMath::FloorToFloat(LocoPhase);
	}
	const float Wm = LocoW3[1] + LocoW3[2];
	float Rate = 0.f;
	if (Wm > 1e-3f)
	{
		const float StrideW = Walk ? LenW * Walk->CarrierSpeed : 0.f, StrideR = LenR * Run->CarrierSpeed;
		const float Share = (Walk ? LocoW3[1] : 0.f) * StrideW + (Walk ? LocoW3[2] : Wm) * StrideR;   // cm a planted foot travels per cycle
		const float Natural = ((Walk ? LocoW3[1] / LenW : 0.f) + (Walk ? LocoW3[2] : Wm) / LenR) / Wm;   // cycles/s at the clips' own rates
		const float MaxMul = WorldTime < RateBoostUntil ? T.LocoMaxRateMul * 1.12f : T.LocoMaxRateMul;
		Rate = Share > 1.f ? FMath::Min(V / Share, Natural * MaxMul) : Natural;
		// the planted foot keeps its place: a locked foot drifting off the clip's along the travel (the walk / run mix shifting
		// under it moves the blended foot) trims the phase rate (P 6 /s on the drift, within 0.35-1.65 x)
		if (Share > 1.f && Dt > 0.f && LocoW3[0] < 0.05f)
		{
			const FVector Fwd = GetActorForwardVector();
			float E = 0.f;
			for (int32 s = 0; s < 2; ++s)
				if (bFootLocked[s] && FootLockA[s] > 0.99f && StepT[s] < 0.f)
				{
					const float Es = FVector::DotProduct(FootLockOffW[s], Fwd);
					if (FMath::Abs(Es) > FMath::Abs(E)) E = Es;
				}
			// bounded to 0.35-1.65 x the speed-matched rate, and not while an idle share is in the pose (a start's large idle-share
			// offset must not stall the cycle: the stance foot would stay "flat" and locked while the body accelerates away)
			Rate = FMath::Clamp(Rate - 6.f * E / Share, 0.35f * Rate, FMath::Min(1.65f * Rate, Natural * MaxMul));
		}
	}
	LocoPhaseRate = Rate;
	if (StartSwingFoot >= 0 && (LocoW3[0] < 0.02f || !bIntent)) StartSwingFoot = -1;
	LocoPhase += Rate * Dt;
	LocoPhase -= FMath::FloorToFloat(LocoPhase);

	// the clock = the dominant clip (a little hysteresis); switching it is a label change only (the shown pose is the blend)
	URJClipData* Cl[3] = { Idle, Walk, Run };
	const int32 Cur = !Clock.Clip ? -1 : Clock.Clip == Idle ? 0 : Clock.Clip == Walk ? 1 : Clock.Clip == Run ? 2 : -1;
	int32 Dom = 2;
	for (int32 i = 0; i < 2; ++i) if (Cl[i] && LocoW3[i] > LocoW3[Dom]) Dom = i;
	if (Cur >= 0 && Cl[Cur] && LocoW3[Cur] >= LocoW3[Dom] - 0.08f) Dom = Cur;
	float Tm[3]; LocoTimes(Tm);
	URJClipData* DomC = Cl[Dom];
	const float NewT = Tm[Dom];
	const float ClockRate = Dom == 0 ? 1.f : FMath::Max(Rate * (Dom == 1 ? LenW : LenR), 0.01f);
	if (Clock.Clip != DomC)
	{
		if (Cur >= 0) Clock.Start(DomC, NewT, ClockRate, true);
		else PlayClip(DomC, NewT, ClockRate, true, 0.2f);   // out of a landing / get-up clip: crossfade into the locomotion
	}
	else
	{
		if (NewT < Clock.T) Clock.bWrapped = true;
		Clock.T = NewT;
		Clock.Rate = ClockRate;
	}
}

// ================================================================================================ robot -> jet
void ARJCharacter::RequestFold()
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	if (bFoldPending) return;   // already acknowledged
	// Lambo finish (transforms): a press the character refuses here (the car on a slope > 30 deg, 3.6 item 7) = the deny pip / cue;
	// the jet's FoldDeniedHere is false (this path unchanged)
	{
		FString Why;
		if (FoldDeniedHere(Why)) { PipT = WorldTime; OnFoldDenied(*Why); return; }
	}
	PipT = WorldTime;
	Audio->PlayCue("ack_fold");
	if (!M->IsMovingOnGround()) { AirFold(); return; }
	const float Vh = GetVelocity().Size2D();
	if (Vh >= T.RunBandMin)
	{
		URJClipData* C = nullptr; float EntryT = 0.f, Wait = 0.f;
		if (ChooseFold(C, EntryT, Wait) && Wait <= FrameTime * 0.5f) StartFold(C, EntryT, false);
		else bFoldPending = true;
	}
	else if (T.bStandingHopFold && CanHopFold())
	{
		URJClipData* C = ClipFor("FoldLevelL");
		if (C) { StartFold(C, C->TakeoffTime, false); FoldTakeoff(); }
	}
	else
	{
		DashBlockedT = 0.f; DashPrevSpeed = Vh;
		SetMode(ERJMode::Dash);
	}
}

void ARJCharacter::AirFold()
{
	// in the air (ledge, jump): fold at once from the take-off point; dive variant if falling fast with clearance
	const URJTuning& T = Tu();
	const bool bDive = -GetVelocity().Z > T.AirDiveFallSpeed && LastAGL > T.AirDiveClearance;
	URJClipData* C = ClipFor(bDive ? "FoldDiveL" : "FoldLevelL");
	if (C) StartFold(C, AirFoldEntry(C), true);
}

void ARJCharacter::TickDash(float Dt)
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	TickRobot(Dt, false);
	M->DesiredSpeed = T.RunSpeed;
	if (M->DesiredDir.IsNearlyZero()) M->DesiredDir = GetActorForwardVector();
	const float Vh = GetVelocity().Size2D();
	DashBlockedT = (Vh < DashPrevSpeed + T.DashAccel * Dt * 0.3f) ? DashBlockedT + Dt : 0.f;
	DashPrevSpeed = Vh;
	if (DashBlockedT >= T.DashBlockedTime)
	{
		// blocked by a wall: standing hop-fold (Q2 alternative); Lambo phase 1: a character that cannot hop-fold stays on foot
		if (!CanHopFold()) { SetMode(ERJMode::Robot); OnFoldDenied(TEXT("blocked")); return; }   // Lambo finish: the deny cue (3.6 item 5)
		if (URJClipData* C = ClipFor("FoldLevelL")) { SetMode(ERJMode::Robot); StartFold(C, C->TakeoffTime, false); FoldTakeoff(); }
		return;
	}
	if (Vh >= T.RunBandMin)
	{
		URJClipData* C = nullptr; float EntryT = 0.f, Wait = 0.f;
		if (ChooseFold(C, EntryT, Wait) && Wait <= Dt * 0.5f) { SetMode(ERJMode::Robot); StartFold(C, EntryT, false); }
	}
	if (!M->IsMovingOnGround()) { SetMode(ERJMode::Fall); RequestFold(); }
}

bool ARJCharacter::ChooseFold(URJClipData*& OutClip, float& OutEntryT, float& OutWait) const
{
	URJClipData* Run = ClipFor("Run");
	if (!Run) return false;
	const float P = Run->GetLength();
	const float V = FMath::Max(GetVelocity().Size2D(), 100.f);
	const float RateRun = FMath::Clamp(V / FMath::Max(Run->CarrierSpeed, 1.f), 0.8f, 1.4f);
	const float TR = LocoPhase * P;
	float BestWait = 1e9f, BestDiveWait = 1e9f, DiveEntry = 0.f;
	URJClipData* DiveClip = nullptr;
	for (const TCHAR* Side : { TEXT("L"), TEXT("R") })
	{
		URJClipData* Level = ClipFor(FCString::Strcmp(Side, TEXT("L")) == 0 ? "FoldLevelL" : "FoldLevelR");
		URJClipData* Dive = ClipFor(FCString::Strcmp(Side, TEXT("L")) == 0 ? "FoldDiveL" : "FoldDiveR");
		if (!Level) continue;
		// run plant time of this foot, fold plant time of the push foot
		float TRS = -1.f, TP = -1.f;
		for (const FRJClipEvent& E : Run->Events) if (E.Name == FName("footstep") && E.Side == FName(Side)) { TRS = E.T; break; }
		for (const FRJClipEvent& E : Level->Events) if (E.Name == FName("footstep") && E.Side == FName(Side)) { TP = E.T; break; }
		if (TRS < 0.f) TRS = FCString::Strcmp(Side, TEXT("L")) == 0 ? 0.f : P * 0.5f;
		if (TP < 0.f) TP = FMath::Max(Level->EventTime(TEXT("pushoff"), 0.08f) - 0.04f, 0.f);
		const float RateFold = FMath::Clamp(V / FMath::Max(Level->CarrierSpeed, 1.f), 0.6f, 1.6f);
		float Until = FMath::Fmod(TRS - TR + 2.f * P, P) / RateRun;   // s until this foot plants in the run
		const float Since = P / RateRun - Until;                         // s since it planted
		float EntryT, Wait;
		if (Since * RateFold < 0.12f) { EntryT = TP + Since * RateFold; Wait = 0.f; }      // early in the stance: matching time
		else
		{
			EntryT = TP - Until * RateFold;
			Wait = EntryT >= 0.f ? 0.f : -EntryT / RateFold;
			EntryT = FMath::Max(EntryT, 0.f);
		}
		if (Wait < BestWait) { BestWait = Wait; OutClip = Level; OutEntryT = EntryT; }
		// the dive needs the take-off within 3 m of the edge: this foot now, or the same foot one stride later
		for (int32 k = 0; k < 2 && Dive; ++k)
		{
			const float W = Wait + k * P / RateRun;
			const float E = k == 0 ? EntryT : FMath::Max(TP - (Until + P / RateRun) * RateFold, 0.f);
			const bool bOk = W <= 0.6f && DiveAllowed(Dive, E, W);
			if (bOk && W < BestDiveWait) { BestDiveWait = W; DiveClip = Dive; DiveEntry = E; }
			if (CVarRJDebugFold) UE_LOG(LogRJ, Display, TEXT("fold cand %s k=%d wait=%.3f entry=%.3f dive=%d"), Side, k, W, E, bOk);
		}
	}
	if (DiveClip) { OutClip = DiveClip; OutEntryT = DiveEntry; OutWait = BestDiveWait; return true; }
	OutWait = BestWait;
	return OutClip != nullptr;
}

bool ARJCharacter::WouldDive() const
{
	URJClipData* C = nullptr; float E = 0.f, W = 0.f;
	return ChooseFold(C, E, W) && C && C->ClipName.ToString().Contains(TEXT("Dive"));
}

bool ARJCharacter::DiveAllowed(URJClipData* C, float EntryT, float Wait) const
{
	// SPEC 2.3 edge rule: predicted take-off within 3 m of an edge AND predicted ignition past it with >= 60 m below
	const URJTuning& T = Tu();
	const FVector Dir = Flat(GetVelocity()).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
	const float V = GetVelocity().Size2D();
	const float Rate = V / FMath::Max(C->CarrierSpeed, 1.f);
	const float ToTakeoff = FMath::Max(C->TakeoffTime - EntryT, 0.f) / FMath::Max(Rate, 0.1f);
	const FVector P0 = GetActorLocation() + Dir * V * (ToTakeoff + Wait);
	const float Ign = C->EventTime(TEXT("ignite"), C->SwitchT);
	const FVector P1 = P0 + Dir * V * FMath::Max(Ign - C->TakeoffTime, 0.f);
	const float GroundZ = GetActorLocation().Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	auto Drop = [&](const FVector& P) -> float
	{
		FHitResult H;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJEdge), false, this);
		if (GetWorld()->LineTraceSingleByChannel(H, FVector(P.X, P.Y, GroundZ + 200.f), FVector(P.X, P.Y, GroundZ - 100000.f), RJ_ECC_GROUND, Q))
			return GroundZ - H.ImpactPoint.Z;
		return 100000.f;
	};
	if (CVarRJDebugFold) UE_LOG(LogRJ, Display, TEXT("  dive check P0 drop %.0f, +3m drop %.0f, ignition drop %.0f"), Drop(P0), Drop(P0 + Dir * T.DiveEdgeDist), Drop(P1));
	if (Drop(P0) > 100.f) return false;                                       // take-off point still on the roof
	if (Drop(P0 + Dir * T.DiveEdgeDist) < 1000.f) return false;               // an edge within one stride (9 m) ahead of it
	// never finish a dive fold over the roof: the switch point (jet centroid) is DiveSwitchPastEdge past the edge
	const float Sw = C->SwitchT > 0.f ? C->SwitchT : Ign;
	const FVector PSw = P0 + Dir * V * FMath::Max(Sw - C->TakeoffTime, 0.f);
	if (Drop(PSw - Dir * T.DiveSwitchPastEdge) < 1000.f) return false;
	return Drop(P1) >= T.DiveClearance;                                        // ignition past the edge, >= 60 m clear
}

void ARJCharacter::StartFold(URJClipData* C, float EntryT, bool bInAir)
{
	URJMovement* M = RJMove();
	bFoldPending = false;
	bReverseQueued = false;
	bFoldIsDive = C && C->ClipName.ToString().Contains(TEXT("Dive"));
	bFoldBeganInAir = bInAir;
	bFoldTookOff = bInAir;
	bThrottleLive = false;
	FoldIgniteT = C ? C->EventTime(TEXT("ignite"), C->SwitchT) : -1.f;
	EntrySpeedH = GetVelocity().Size2D();
	const float Rate = bInAir ? 1.f : FMath::Clamp(EntrySpeedH / FMath::Max(C->CarrierSpeed, 1.f), 0.6f, 1.6f);
	PlayClip(C, EntryT, Rate, false, 0.f);   // CUT in from the matching pose (no crossfade)
	if (!bInAir)
	{
		M->LockedSpeed = EntrySpeedH;
		M->DesiredDir = Flat(GetVelocity()).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
		M->SteerScale = 0.f;
	}
	else
	{
		M->FallGravityScale = 1.f; M->bFallDrag = false; M->FallSteer = FVector::ZeroVector; M->LandLead = 0.f;
		CamBlendFrom = CamBlend; CamBlendTo = 1.f; CamBlendT0 = WorldTime; CamBlendDur = FMath::Max(FoldIgniteT - EntryT, 0.3f);
	}
	++TransformCount;
	SetMode(ERJMode::Fold);
	UE_LOG(LogRJ, Display, TEXT("fold %s at t=%.3f rate=%.2f air=%d vh=%.0f"), *C->ClipName.ToString(), EntryT, Rate, bInAir, EntrySpeedH);
}

void ARJCharacter::FoldTakeoff()
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	URJClipData* C = Clock.Clip;
	bFoldTookOff = true;
	float Before = C ? C->CentroidAt(C->TakeoffTime - 1e-3f, AirZ()).Z : AirZ() + 52.f, After = AirZ();
	if (C) for (const FRJBoundary& B : C->Boundaries) if (B.Kind == FName("takeoff")) { Before = B.CentroidBefore; After = B.CentroidAfter; }
	const FVector Vh = Flat(M->Velocity);
	// the clock is already past the boundary (air side): the visible centroid this frame is still the ground side's pose
	// at the boundary (incl. its lateral offset, which a z-only correction missed at rates > 1)
	FVector C0 = CentroidWorld();
	if (C && C->IsAirAt(Clock.T))
	{
		const float Tk = Clock.T;
		Clock.T = FMath::Max(C->TakeoffTime - 1e-3f, 0.f);
		C0 = CentroidWorld();
		Clock.T = Tk;
	}
	M->LockedSpeed = -1.f; M->SteerScale = 1.f;
	M->SetMovementMode(MOVE_Falling);
	M->SweepVertical(Before - After);   // B1: the visible centroid stays continuous across the boundary
	AbsorbJump(C0);                     // residual (blocked sweep, track vs boundary rounding)
	M->Velocity = Vh + FVector(0.f, 0.f, FMath::Max(M->Velocity.Z, 0.f) + (bFoldIsDive ? T.TakeoffVzDive : T.TakeoffVzLevel));
	M->FallGravityScale = 1.f; M->bFallDrag = false; M->FallSteer = FVector::ZeroVector; M->LandLead = 0.f;
	Clock.Rate = 1.f;   // air phase at 1.0
	CamBlendFrom = CamBlend; CamBlendTo = 1.f; CamBlendT0 = WorldTime;
	CamBlendDur = FMath::Max((C ? FoldIgniteT - C->TakeoffTime : 0.5f), 0.3f);
}

void ARJCharacter::TickFold(float Dt)
{
	URJMovement* M = RJMove();
	URJClipData* C = Clock.Clip;
	if (!C) { SwitchToVehicle(); return; }
	if (In.bTransform)
	{
		// re-presses ignored until the push-off has visibly started; then one press queues one reverse
		const float Push = C->EventTime(TEXT("pushoff"), C->TakeoffTime);
		if (Clock.T >= Push && !bReverseQueued) { bReverseQueued = true; PipT = WorldTime; Audio->PlayCue("ack_unfold"); }
	}
	if (!bFoldTookOff)
	{
		const float V = GetVelocity().Size2D();
		Clock.Rate = FoldGroundRate(C, V);   // Lambo phase 1 seam (the jet: clamp(V / carrier, 0.6, 1.6))
		M->LockedSpeed = EntrySpeedH;
		if (Clock.T >= C->TakeoffTime && C->TakeoffTime >= 0.f) FoldTakeoff();
	}
	if (FoldIgniteT >= 0.f && Clock.T >= FoldIgniteT) bThrottleLive = true;
	if (C->SwitchT >= 0.f ? Clock.T >= C->SwitchT : Clock.bFinished) SwitchToVehicle();
}

// ---- Lambo phase 1 seams (the base = the jet's code)
void ARJCharacter::TickVehicle(float Dt)
{
	if (Mode == ERJMode::Jet) TickJet(Dt);
}

float ARJCharacter::FoldGroundRate(const URJClipData* C, float V) const
{
	// SPEC_LAMBO 3.6 item 2: a def may hold the rate at 1.0 from the clip's `lower_start` (the push foot's toe-off) to switch_t
	if (Def && Def->bFoldRateOneAfterLowerStart)
	{
		const float Lower = C->EventTime(TEXT("lower_start"), -1.f);
		if (Lower >= 0.f && Clock.T >= Lower) return 1.f;
	}
	return FMath::Clamp(V / FMath::Max(C->CarrierSpeed, 1.f), 0.6f, 1.6f);
}

float ARJCharacter::AirFoldEntry(const URJClipData* C) const
{
	return FMath::Max(C->TakeoffTime, 0.f);
}

float ARJCharacter::LandRollBlendFrom(const URJClipData* PrevC) const
{
	// P46-anim (rule 23): a touchdown while A_UnfoldFall still plays blends 0.10 s into the roll (the jet's expression, unchanged)
	return PrevC && PrevC == ClipFor("UnfoldFall") ? 0.10f : 0.f;
}

float ARJCharacter::FallTimeScale() const
{
	return Def ? FMath::Sqrt(FMath::Max(Def->AirCentroidZ, 1.f) / 400.f) : 1.f;
}

void ARJCharacter::SwitchToJet()
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	URJClipData* C = Clock.Clip;
	M->LockedSpeed = -1.f; M->SteerScale = 1.f;
	M->TryResize(T.JetSphereRadius, T.JetSphereRadius, TEXT("RJ_JetPawn"));
	const FRotator End = C ? C->EndBodyRot : FRotator::ZeroRotator;
	Att = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion() * End.Quaternion();
	M->Attitude = Att;
	M->bDiveEntry = bFoldIsDive;
	M->bStallFloor = bThrottleLive;
	M->Throttle = bThrottleLive ? ERJThrottle::Neutral : ERJThrottle::Hold;
	M->EnterJet();
	AngVel = FVector::ZeroVector;
	bAfterburner = false; PrevJetSpeed = 0.f;
	Aim = M->Velocity.GetSafeNormal(UE_SMALL_NUMBER, Att.GetForwardVector());
	DiveEntryT = 0.f;
	const float IgniteAfter = (C && FoldIgniteT > C->SwitchT) ? FoldIgniteT - C->SwitchT : -1.f;
	PlayClip(ClipFor("JetPose"), 0.f, 1.f, true, 0.f);   // cut: the jet pose = the fold's last frame
	SetMode(ERJMode::Jet);
	FoldIgniteT = IgniteAfter;   // > 0: ignition still to come (dive variant)
	if (bReverseQueued) { bReverseQueued = false; RequestUnfold(); }
}

// ================================================================================================ jet
// P44-controls: the jet scheme / on-foot follow (user setting, command line, test override)
int32 ARJCharacter::GetJetScheme() const
{
	if (JetSchemeOverride >= 0) return JetSchemeOverride;
	static int32 Cmd = -2;
	if (Cmd == -2)
	{
		FString V; Cmd = -1;
		if (FParse::Value(FCommandLine::Get(), TEXT("rjjetscheme="), V)) Cmd = V.Equals(TEXT("expert"), ESearchCase::IgnoreCase) ? 1 : 0;
	}
	if (Cmd >= 0) return Cmd;
	return URJUserSettings::Get()->JetScheme == ERJJetScheme::Expert ? 1 : 0;
}

int32 ARJCharacter::GetCamFollow() const
{
	if (CamFollowOverride >= 0) return CamFollowOverride;
	static int32 Cmd = -2;
	if (Cmd == -2)
	{
		FString V; Cmd = -1;
		if (FParse::Value(FCommandLine::Get(), TEXT("rjcamfollow="), V)) Cmd = V.Equals(TEXT("off"), ESearchCase::IgnoreCase) ? 1 : 0;
	}
	if (Cmd >= 0) return Cmd;
	return URJUserSettings::Get()->OnFootCameraFollow == ERJCamFollow::Off ? 1 : 0;
}

bool ARJCharacter::IsRunPivot() const { return RJMove() && RJMove()->bRunPivot; }

float ARJCharacter::JetTurnRate(float S) const
{
	// SPEC v3 4.2: 60 deg/s from 25 to 100 m/s, 45 at 200, 25 at 400 (pitch uses the same curve)
	const FVector& C = Tu().JetTurnRateCurve;
	if (S <= 10000.f) return C.X;
	if (S <= 20000.f) return FMath::Lerp(C.X, C.Y, (S - 10000.f) / 10000.f);
	return FMath::Lerp(C.Y, C.Z, FMath::Clamp((S - 20000.f) / 20000.f, 0.f, 1.f));
}

float ARJCharacter::JetBankOf(const FQuat& Q)
{
	// + = right wing down; atan2 (not sin): inverted reads +-180, so the wings level the short way
	const FVector R = Q.GetRightVector(), U = Q.GetUpVector();
	return FMath::RadiansToDegrees(FMath::Atan2(-R.Z, U.Z));
}

// ================================================================================================ jet
// P44-controls (SPEC v3 4, J4 "It's very hard to control the fighter jet ... take inspiration from other flying games that are
// easy to maneuver"). Pad Standard (default): the stick says where to go and the game flies the plane: stick X turns the heading
// about world up at TurnRate(v) with an automatic bank (stick x 65 deg, max 75), stick Y pitches (curve ^1.6), release = wings
// level by a first-order bank servo the short way (also from inverted; no overshoot) and a soft pitch level-off below 12 deg;
// LT + stick back = high-G turn. Pad Expert = the old roll-rate mapping. Mouse (War Thunder Instructor style): the mouse moves an
// aim point (<= 40 deg off the nose); the jet banks toward it (6 x lateral error, +-80) by a PD and pulls to it by a PD; A/D roll
// while held; arrow keys = a Standard keyboard stick.
void ARJCharacter::TickJetAttitude(float Dt, bool bSteer)
{
	const URJTuning& T = Tu();
	const FVector Right = Att.GetRightVector();
	const FVector F = Att.GetForwardVector();
	const float Speed = GetVelocity().Size();
	const float TR = JetTurnRate(Speed);
	const float SDt = FMath::Max(Dt, 1e-4f);
	JetBankDeg = JetBankOf(Att);
	const float BankRate = FRotator::NormalizeAxis(JetBankDeg - JetBankPrev) / SDt;
	const bool bVertical = FMath::Abs(F.Z) > 0.94f;
	float RollCmd = 0.f, PitchCmd = 0.f, YawCmd = 0.f;   // Expert: -1..1; direct schemes: deg/s
	float TurnWorld = 0.f;                               // deg/s about world up (Standard)
	bool bDirect = false;
	bPlayerPitchInput = false;
	if (AimHoldT > 0.f) AimHoldT -= Dt;
	const bool bHighG = In.Brake > 0.5f && In.Move.Y > 0.3f && (In.bPad || !In.Move.IsNearlyZero());
	const float GMul = bHighG ? T.HighGTurnScale : 1.f;
	RJMove()->HighGBleed = bHighG && bSteer ? T.HighGBleed : 0.f;
	auto BankServo = [&](float Want, float Cap) { return FMath::Clamp(T.BankGain * FRotator::NormalizeAxis(Want - JetBankDeg), -Cap, Cap); };
	if (bSteer)
	{
		const bool bStick = In.bPad || !In.Move.IsNearlyZero();   // the pad, or the arrow-key stick
		if (!bStick)
		{
			// MouseFlight aim: the mouse turns a free aim direction (held 0.5 s after a wall hit)
			if (!In.bFreeLook && AimHoldT <= 0.f && !In.Look.IsNearlyZero())
			{
				FRotator A = Aim.Rotation();
				A.Yaw += In.Look.X;
				A.Pitch = FMath::Clamp(A.Pitch + In.Look.Y, -85.f, 85.f);
				Aim = A.Vector();
				bPlayerPitchInput = FMath::Abs(In.Look.Y) > 0.01f;
			}
			// the aim never runs more than AimMaxOffNoseDeg ahead of the nose (dragged along with it)
			{
				const float Off = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Aim | F, -1.f, 1.f)));
				if (Off > T.AimMaxOffNoseDeg)
				{
					const FVector Ax = FVector::CrossProduct(F, Aim).GetSafeNormal(UE_SMALL_NUMBER, Att.GetUpVector());
					Aim = F.RotateAngleAxis(T.AimMaxOffNoseDeg, Ax).GetSafeNormal();
				}
			}
			const FRotator AimR = Aim.Rotation(), NoseR = F.Rotation();
			const float ErrYaw = bVertical ? 0.f : FRotator::NormalizeAxis(AimR.Yaw - NoseR.Yaw);
			const float BankWant = FMath::Abs(ErrYaw) > T.KbmBankDeadDeg ? FMath::Clamp(T.KbmBankPerDeg * ErrYaw, -T.KbmBankMaxDeg, T.KbmBankMaxDeg) : 0.f;
			if (FMath::Abs(In.Roll) > 0.25f) RollCmd = In.Roll * T.KbmRollPD.Z;   // A/D: roll while held, then auto-level
			else if (!bVertical)
				RollCmd = FMath::Clamp(T.KbmRollPD.X * FRotator::NormalizeAxis(BankWant - JetBankDeg) - T.KbmRollPD.Y * BankRate, -T.KbmRollPD.Z, T.KbmRollPD.Z);
			const FVector L = Att.Inverse().RotateVector(Aim);
			const float EP = FMath::RadiansToDegrees(FMath::Atan2(L.Z, FMath::Max(L.X, 0.05f)));
			const float EPd = (EP - JetPitchErrPrev) / SDt;
			JetPitchErrPrev = EP;
			PitchCmd = FMath::Clamp(T.KbmPitchPD.X * EP + T.KbmPitchPD.Y * EPd, -T.KbmPitchPD.Z, T.KbmPitchPD.Z) * (TR / FMath::Max(T.JetTurnRateCurve.X, 1.f));
			const float EY = FMath::RadiansToDegrees(FMath::Atan2(L.Y, FMath::Max(L.X, 0.05f)));
			YawCmd = FMath::Clamp(T.KbmYawP.X * EY, -T.KbmYawP.Y, T.KbmYawP.Y);
			if (FMath::Abs(In.Yaw) > 0.25f) YawCmd = In.Yaw * T.PadYawRateDeg;
			bDirect = true;
		}
		else if (GetJetScheme() == 0)
		{
			// pad Standard (or the arrow-key stick)
			const float Sx = FMath::Clamp(In.Move.X, -1.f, 1.f), Sy = FMath::Clamp(In.Move.Y, -1.f, 1.f);
			TurnWorld = TR * Sx * GMul;
			PitchCmd = TR * FMath::Sign(Sy) * FMath::Pow(FMath::Abs(Sy), T.PitchCurveExp) * GMul;
			bPlayerPitchInput = FMath::Abs(Sy) > 0.1f;
			const bool bInverted = FMath::Abs(JetBankDeg) > 90.f;
			const float BankWant = FMath::Clamp(Sx * T.StandardBankDeg, -T.StandardBankMaxDeg, T.StandardBankMaxDeg);
			// the servo holds while a loop is pulled through the inverted top (stick back held) and at the vertical
			if (!bVertical && !(bInverted && FMath::Abs(Sy) > 0.1f)) RollCmd = BankServo(BankWant, T.LevelRateMaxDeg);
			if (FMath::Abs(Sy) < 0.1f && !bInverted)
			{
				// soft pitch level-off: hands off near level = straight cruise
				const float P = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(F.Z, -1.f, 1.f)));
				if (FMath::Abs(P) < T.PitchLevelOffDeg) PitchCmd = FMath::Clamp(-2.f * P, -T.PitchLevelOffRate, T.PitchLevelOffRate);
			}
			YawCmd = In.Yaw * T.PadYawRateDeg;
			Aim = F;
			bDirect = true;
		}
		else
		{
			// pad Expert (the pre-P44 "AC7" mapping): left stick pitch + roll rate, LB/RB yaw; wings auto-level on release
			PitchCmd = In.Move.Y;
			RollCmd = FMath::Abs(In.Move.X) > 0.1f ? In.Move.X : FMath::Clamp(Right.Z * 2.5f, -1.f, 1.f);
			YawCmd = In.Yaw;
			bPlayerPitchInput = FMath::Abs(In.Move.Y) > 0.1f;
			Aim = F;
		}
	}
	// soft ceiling and world edge
	bBoundaryCue = false;
	const FVector P = GetActorLocation();
	if (P.Z > T.SoftCeiling)
	{
		const float K = FMath::Clamp((P.Z - T.SoftCeiling) / 30000.f, 0.f, 1.f);
		PitchCmd = bDirect ? FMath::Min(PitchCmd, -K * TR) : FMath::Min(PitchCmd, -K);
		bBoundaryCue = true;
	}
	if (Flat(P).Size() > T.SoftEdge)
	{
		bBoundaryCue = true;
		const FVector ToC = (-Flat(P)).GetSafeNormal();
		const float Side = FVector::CrossProduct(Flat(Att.GetForwardVector()).GetSafeNormal(), ToC).Z;
		if (bDirect)
		{
			const float S3 = FMath::Clamp(Side * 3.f, -1.f, 1.f);
			TurnWorld = S3 * TR;
			RollCmd = BankServo(S3 * T.StandardBankDeg, T.LevelRateMaxDeg);
		}
		else
		{
			YawCmd = FMath::Clamp(Side * 3.f, -1.f, 1.f);
			RollCmd = FMath::Clamp(Side * 2.f, -1.f, 1.f);
		}
		if (!In.bPad) Aim = FMath::VInterpNormalRotationTo(Aim, (ToC + FVector(0.f, 0.f, Aim.Z)).GetSafeNormal(), Dt, 30.f);
	}
	if (bDirect)
	{
		// direct rates: roll a fast response (20/s: the bank servo stays first-order, no overshoot), pitch / yaw 12/s
		AngVel.X = FMath::FInterpTo(AngVel.X, RollCmd, Dt, 20.f);
		AngVel.Y = FMath::FInterpTo(AngVel.Y, PitchCmd, Dt, 12.f);
		AngVel.Z = FMath::FInterpTo(AngVel.Z, YawCmd, Dt, 12.f);
	}
	else
	{
		const FVector Target(RollCmd * T.JetRollRateDeg, PitchCmd * T.JetTurnRateDeg, YawCmd * 20.f);
		AngVel = FMath::VInterpTo(AngVel, Target, Dt, 8.f);
	}
	const float R = FMath::DegreesToRadians(AngVel.X * Dt), Pi = FMath::DegreesToRadians(AngVel.Y * Dt), Y = FMath::DegreesToRadians(AngVel.Z * Dt);
	// body axes (UE): roll right-wing-down = -X, nose up = -Y, yaw right = +Z; the Standard turn about world up
	const FQuat Turn(FVector::UpVector, FMath::DegreesToRadians(TurnWorld * Dt));
	Att = (Turn * Att * FQuat(FVector::ForwardVector, -R) * FQuat(FVector::RightVector, -Pi) * FQuat(FVector::UpVector, Y)).GetNormalized();
	// pull-up assist (TickJet): the nose rises toward level about the horizontal axis across the path (any bank, also inverted)
	if (AssistPitchRate > 0.f && Att.GetForwardVector().Z < 0.f)
	{
		const FVector Fw = Att.GetForwardVector();
		const FVector Ax = FVector::CrossProduct(Fw, FVector::UpVector).GetSafeNormal();
		if (!Ax.IsNearlyZero())
		{
			const float MaxUp = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(-Fw.Z, 0.f, 1.f)));
			Att = (FQuat(Ax, FMath::DegreesToRadians(FMath::Min(AssistPitchRate * Dt, MaxUp))) * Att).GetNormalized();   // Ax = F x up: + = nose up
		}
	}
	JetBankPrev = JetBankOf(Att);
	JetBankDeg = JetBankPrev;
}

void ARJCharacter::TickJet(float Dt)
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	// pending ignition after the switch (dive variant)
	if (FoldIgniteT > 0.f && ModeTime >= FoldIgniteT)
	{
		FoldIgniteT = -1.f; bThrottleLive = true;
		FRJClipEvent E; E.Name = "ignite";
		const FName Key = CueForEvent(E, nullptr);
		Audio->PlayCue(Key);
		FireEvent(E, nullptr);
	}
	if (M->Velocity.Size() > 0.f && ModeTime < 0.05f && T.JetMinSpeed > 0.f) { /* hand-off frame */ }
	// dive entry: path bends toward the nose under thrust + gravity; player steering from ignition
	const bool bSteer = bThrottleLive && !(M->bDiveEntry && ModeTime < 0.25f);
	if (M->bDiveEntry)
	{
		DiveEntryT += Dt;
		const float Ang = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(M->Velocity.GetSafeNormal(), Att.GetForwardVector()), -1.f, 1.f)));
		if (Ang < 2.f || DiveEntryT > 3.f || (bThrottleLive && (bPlayerPitchInput || !In.Move.IsNearlyZero()))) M->bDiveEntry = false;
		if (!bThrottleLive || DiveEntryT < 0.25f) Aim = Att.GetForwardVector();
	}
	// pull-up assist [lead addition; P44-controls SPEC v3 4.6]: a sphere (PullUpSweepRadius) swept along the velocity for
	// PullUpHorizon s against the GROUND only (floor-like hits, normal z > 0.6: terrain, roofs; walls are the crash, J9), from
	// PullUpNeutralVz (-8 m/s) down (street approaches above that rate are left alone), at most PullUpMaxG. The path follows
	// the nose (arcade lift), so the assist both lifts the path and pitches the nose toward level at the same g
	// (AssistPitchRate, applied in TickJetAttitude); off with the bPullUpAssist switch
	M->AssistLift = 0.f;
	AssistPitchRate = 0.f;
	if (T.bPullUpAssist && bThrottleLive && M->Velocity.Z < T.PullUpNeutralVz)
	{
		FHitResult H;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJAssist), false, this);
		const FVector P = GetActorLocation();
		if (GetWorld()->SweepSingleByChannel(H, P, P + M->Velocity * T.PullUpHorizon, FQuat::Identity, RJ_ECC_JET, FCollisionShape::MakeSphere(T.PullUpSweepRadius), Q)
			&& !H.bStartPenetrating && H.ImpactNormal.Z > 0.6f)
		{
			M->AssistLift = T.PullUpMaxG * 980.f * (1.f - H.Time);
			AssistPitchRate = FMath::RadiansToDegrees(M->AssistLift / FMath::Max(M->Velocity.Size(), 1000.f));
		}
	}
	TickJetAttitude(Dt, bSteer);
	M->Attitude = Att;
	M->bStallFloor = bThrottleLive;
	// P44-controls (SPEC v3 4.3): Boost is an analog throttle: 0 = cruise, 0..ThrottleMaxStick = target speed cruise ..
	// JetMaxSpeed; the afterburner only above AfterburnerTrigger held AfterburnerHold s (or pad A / Shift held: bAfterburnerHeld);
	// LT / S brake (LT + stick back = the high-G turn, which bleeds speed itself)
	{
		AbHoldT = In.Boost > T.AfterburnerTrigger ? AbHoldT + Dt : 0.f;
		const bool bAbReq = In.bAfterburnerHeld || AbHoldT >= T.AfterburnerHold;
		const bool bHighG = M->HighGBleed > 0.f;
		const float Frac = FMath::Clamp(In.Boost / FMath::Max(T.ThrottleMaxStick, 0.05f), 0.f, 1.f);
		if (!bThrottleLive) { M->Throttle = ERJThrottle::Hold; ThrottleNow = 0.f; }
		else if (bAbReq) { M->Throttle = ERJThrottle::Boost; ThrottleNow = 2.f; }
		else if (In.Brake > 0.5f && !bHighG) { M->Throttle = ERJThrottle::Brake; ThrottleNow = -1.f; }
		else if (In.Boost > 0.05f) { M->Throttle = ERJThrottle::Target; M->ThrottleTarget = FMath::Lerp(T.JetCruise, T.JetMaxSpeed, Frac); ThrottleNow = Frac; }
		else { M->Throttle = ERJThrottle::Neutral; ThrottleNow = 0.f; }
	}
	M->AirBrakeDecel = 0.f;
	// P40: boost = the afterburner stage (big plume, afterburner roar, toward Mach 1.17); a sonic boom when the speed crosses
	// Mach 1 upward (re-armed below SonicRearmSpeed)
	{
		const bool bAB = bThrottleLive && M->Throttle == ERJThrottle::Boost;
		if (bAB && !bAfterburner)
		{
			// P41: rules.afterburner.retrigger_s: not again within 1.5 s of the last light-up (a boost tap-tap)
			const float Re = (Audio->Cues ? Audio->Cues->AfterburnerRetrigger : 1.5f);
			if (WorldTime - LastAbCueT >= Re) { Audio->PlayCue("afterburner_ignite"); LastAbCueT = WorldTime; }
			LastEventNames += TEXT("afterburner ");
		}
		bAfterburner = bAB;
		const float S = M->Velocity.Size();
		if (bSonicArmed && PrevJetSpeed > 0.f && PrevJetSpeed < T.SonicSpeed && S >= T.SonicSpeed) SonicBoom();
		if (S < T.SonicRearmSpeed) bSonicArmed = true;
		PrevJetSpeed = S;
	}

	// collisions: sparks, sound, kick, nose yaws away, aim held 0.5 s
	// P44-combat (J9): a steep building / terrain hit = the crash (transform, face-up fall, back landing, get-up)
	if (M->bJetHit && M->bJetCrash)
	{
		M->bJetHit = false; M->bJetCrash = false;
		BeginCrash(M->JetHitNormal, M->JetHitPoint, M->JetCrashVelIn);
		return;
	}
	M->bJetCrash = false;
	// P44-combat end
	if (M->bJetHit)
	{
		M->bJetHit = false;
		Fx->Sparks(M->JetHitPoint, M->JetHitNormal, FMath::Clamp(M->JetHitSpeedLoss / 2000.f, 0.2f, 2.f), true);
		// INTERFACES E v2.1: wall_hit on an impact, skid_scrape on the jet scraping a surface (never a robot skid)
		if (WallHitCooldown <= 0.f)
		{
			Audio->PlayCue(M->bJetHitBounce ? FName("wall_hit") : FName("skid_scrape"));
			Kick(M->bJetHitBounce ? 1.5f : 0.6f, M->bJetHitBounce ? 20.f : 8.f, M->bJetHitBounce ? 0.6f : 0.3f);
			WallHitCooldown = M->bJetHitBounce ? 0.5f : 0.6f;
		}
		const FVector NewDir = M->Velocity.GetSafeNormal(UE_SMALL_NUMBER, Att.GetForwardVector());
		Att = (FQuat::FindBetweenNormals(Att.GetForwardVector(), NewDir) * Att).GetNormalized();
		Aim = NewDir; AimHoldT = 0.5f;
	}
	// wind lines above 100 m/s [lead addition, default off]
	if (T.bWindLines && Cfg && Cfg->WindLines && M->Velocity.Size() > 10000.f && FMath::Fmod(WorldTime, 0.25f) < Dt)
		Fx->Spawn(Cfg->WindLines, GetActorLocation() + M->Velocity * 0.3f, M->Velocity.Rotation(), { { TEXT("Speed"), M->Velocity.Size() / 100.f } });
	// jet wash below 32 m AGL
	if (Cfg && Cfg->JetWash && LastAGL < 3200.f && FMath::Fmod(WorldTime, 0.15f) < Dt)
	{
		FVector Gp; RJMove()->GroundDistance(4000.f, &Gp);
		const bool bWater = SurfaceAt(GetActorLocation()) == ERJSurface::Water;
		Fx->Spawn(Cfg->JetWash, Gp, FRotator::ZeroRotator, { { TEXT("Strength"), 1.f - LastAGL / 3200.f }, { TEXT("bWater"), bWater ? 1.f : 0.f } });
	}
	if (In.bTransform && ModeTime > 0.05f) RequestUnfold();
}

void ARJCharacter::SonicBoom()
{
	// P40: the sonic boom: cue `sonic_boom`, NS_VaporCone attached at the jet's visible centroid (the mesh pivot: +X = the
	// nose, +Z = up; one-shot ~0.6-0.8 s), a camera kick + a short decaying shake
	const URJTuning& T = Tu();
	bSonicArmed = false;
	// P41: rules.sonic_boom: 2D (the world's event, not a point on the jet); the beds duck -8 dB, hold 0.5 s, release 1 s
	Audio->PlayCue2D("sonic_boom");
	if (const URJAudioCues* AC = Audio->Cues) Audio->Duck(AC->BoomDuckDb, AC->BoomDuckHold, AC->BoomDuckRelease);
	else Audio->Duck(-8.f, 0.5f, 1.f);
	if (VaporConeSys)
	{
		UNiagaraComponent* V = UNiagaraFunctionLibrary::SpawnSystemAttached(VaporConeSys, MeshPivot, NAME_None, FVector::ZeroVector,
			FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, true, true, ENCPoolMethod::None);
		if (V) { V->SetVariableFloat(TEXT("Scale"), 1.f); V->SetVariableFloat(TEXT("Intensity"), 1.f); }
		Fx->SpawnedThisFrame += VaporConeSys->GetName() + TEXT(" ");
	}
	Kick(1.4f, 14.f, 0.9f);
	BoomShakeT0 = WorldTime;
	LastEventNames += TEXT("sonic_boom ");
	UE_LOG(LogRJ, Display, TEXT("t=%.3f sonic boom at %.0f cm/s (vapor cone %s)"), WorldTime, GetVelocity().Size(), VaporConeSys ? *VaporConeSys->GetName() : TEXT("missing"));
	(void)T;
}

// ================================================================================================ jet -> robot
void ARJCharacter::RequestUnfold()
{
	const URJTuning& T = Tu();
	PipT = WorldTime;
	Audio->PlayCue("ack_unfold");
	// P45 (rule 2, unfold_low t=11.07): the press frame came after this frame's jet attitude step (a 0.2 deg pitch-up on the
	// unfold's first row): the unfold starts from the attitude shown last frame
	if (Att.Rotator().Pitch > AttTickStart.Rotator().Pitch && !bPlayerPitchInput) Att = AttTickStart;
	PressPitch = Att.Rotator().Pitch;
	bThrottleLive = false;
	bAfterburner = false; PrevJetSpeed = 0.f;
	RJMove()->AssistLift = 0.f;
	++TransformCount;
	// P40 (JC, Nov 27): "It should transform while going at speed and continue that same speed": no brake phase; the unfold
	// starts on the press at the jet's current speed (Q1's alternative is now the only behaviour; T.bUnfoldAtAnySpeed ignored)
	(void)T;
	StartUnfold();
}

void ARJCharacter::StartUnfold()
{
	// lambo_phase1b (SPEC_LAMBO 3.10 C5): a vehicle rolling on the ground unfolds into the run (the car); the jet never does
	if (UnfoldOnGround() && StartGroundUnfold()) return;
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	M->AirBrakeDecel = 0.f; M->Throttle = ERJThrottle::Idle; M->bStallFloor = false; M->bDiveEntry = false; M->AssistLift = 0.f;
	const FVector V = M->Velocity;
	M->SetMovementMode(MOVE_Falling);
	M->Velocity = V;
	{
		const FVector C0 = CentroidWorld();
		bUnfoldRobotShape = M->TryResize(T.CapsuleRadius, T.CapsuleHalfHeight, TEXT("RJ_RobotPawn"));
		AbsorbJump(C0);   // a lift for the regrow never moves the visible body
	}
	SetActorRotation(FRotator(0.f, Flat(V).Size() > 10.f ? V.Rotation().Yaw : GetActorRotation().Yaw, 0.f));
	UnfoldStartAtt = Att;
	M->FallGravityScale = 0.f; M->bFallDrag = false; M->FallSteer = FVector::ZeroVector;
	M->LandLead = 0.f;
	bUnfoldHopDone = false;
	bFoldBeganInAir = false;
	bFallFromUnfold = true;
	Audio->PlayCue("engine_cut");
	PlayClip(ClipFor("UnfoldFall"), 0.f, 1.f, false, 0.f);
	CamBlendFrom = CamBlend; CamBlendTo = 0.f; CamBlendT0 = WorldTime; CamBlendDur = Clock.Length() > 0.f ? Clock.Length() : 0.8f;
	SetMode(ERJMode::Unfold);
}

void ARJCharacter::TickUnfold(float Dt)
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	const float t = Clock.T;
	if (!bUnfoldRobotShape)
	{
		const FVector C0 = CentroidWorld();
		bUnfoldRobotShape = M->TryResize(T.CapsuleRadius, T.CapsuleHalfHeight, TEXT("RJ_RobotPawn"));
		AbsorbJump(C0);
	}
	// gravity ramps 0 -> g across the window (to the reach pose)
	M->FallGravityScale = FMath::Clamp(t / FMath::Max(UnfoldReachT, 0.05f), 0.f, 1.f);
	// attitude: roll out the short way (roll only), pitch held until the reach pose (never nose-up), then righting
	const FRotator R0 = UnfoldStartAtt.Rotator();
	const float RollA = Smooth01(t / (UnfoldSoloT + T.RightingTime));
	const float PitchA = R0.Pitch < 0.f ? Smooth01((t - UnfoldReachT) / T.RightingTime) : Smooth01(t / (UnfoldSoloT + T.RightingTime));
	const float Yaw = AirFacingYaw(Dt);
	SetActorRotation(FRotator(0.f, Yaw, 0.f));
	Att = FRotator(R0.Pitch * (1.f - PitchA), Yaw, FRotator::NormalizeAxis(R0.Roll) * (1.f - RollA)).Quaternion();
	// low-unfold hop after the jet stage hides: centroid >= 4.9 m above the swept ground point at the reach pose
	if (!bUnfoldHopDone && t >= UnfoldSoloT)
	{
		bUnfoldHopDone = true;
		const float Tau = FMath::Max(UnfoldReachT - t, 0.f);
		float Dg = 0.f;   // displacement from the ramped gravity over [t, reach] for vz = 0
		{
			float Vz = 0.f; const int32 N = 20; const float H = Tau / N;
			for (int32 i = 0; i < N; ++i) { const float S = FMath::Clamp((t + i * H) / UnfoldReachT, 0.f, 1.f); Vz -= 980.f * S * H; Dg += Vz * H; }
		}
		const FVector Ahead = GetActorLocation() + Flat(M->Velocity) * Tau;
		FHitResult Hh;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJHop), false, this);
		float GroundZ = GetActorLocation().Z - 100000.f;
		if (GetWorld()->LineTraceSingleByChannel(Hh, Ahead + FVector(0.f, 0.f, 500.f), Ahead - FVector(0.f, 0.f, 100000.f), RJ_ECC_GROUND, Q)) GroundZ = Hh.ImpactPoint.Z;
		const float CentroidH = GetActorLocation().Z - GroundZ;   // capsule centre = centroid in air
		if (Tau > 0.02f)
		{
			const float Need = (T.UnfoldMinCentroidAGL - (CentroidH + Dg)) / Tau;
			if (M->Velocity.Z < Need) { M->Velocity.Z = Need; UE_LOG(LogRJ, Display, TEXT("unfold hop: vz -> %.0f (centroid %.0f cm AGL)"), Need, CentroidH); }
		}
	}
	// no early touchdown before the reach pose: the low-unfold hop (above) owns the clearance until then
	if (t >= UnfoldReachT) UpdateLandLead(); else M->LandLead = 0.f;
	// one press during the unfold queues exactly one reverse (the fold), run once the robot stands alone (SPEC 2.3; the brake
	// phase took this press before P40)
	if (In.bTransform && !bReverseQueued && ModeTime > 0.05f) { bReverseQueued = true; PipT = WorldTime; Audio->PlayCue("ack_fold"); }
	if (bReverseQueued && t >= UnfoldSoloT) { bReverseQueued = false; EnterFall(true); RequestFold(); return; }
	if (Clock.bFinished) EnterFall(true);
}

void ARJCharacter::EnterFall(bool bFromUnfold)
{
	URJMovement* M = RJMove();
	M->FallGravityScale = 1.f;
	M->bFallDrag = true;   // P40: vertical only (no horizontal air drag)
	M->bSteerKeepsSpeed = bFromUnfold;   // P40: after an unfold the air steering turns the path, the speed is held
	FallTime = 0.f;
	FallStartZ = GetActorLocation().Z;
	bFallFromUnfold = bFromUnfold;
	bFallPrepped = false;   // P44-combat (J3)
	FallArmT = 1.3f + Rng.FRandRange(0.f, 2.f);   // P46-repair: the arm overlay's start in the fall loop
	if (!bFromUnfold) Att = GetActorQuat();
	PlayClip(ClipFor("FallPose"), 0.f, 1.f, true, bFromUnfold ? 0.f : 0.12f);
	SetMode(ERJMode::Fall);
}

void ARJCharacter::TickFall(float Dt)
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	FallTime += Dt;
	const FVector Want = MoveWorld();
	M->FallSteer = Want.GetClampedToMaxSize(1.f) * T.FallAirAccel;
	M->bFallDrag = true;
	M->FallGravityScale = 1.f;
	// righting by roll first (>= 0.4 s), then pitch; yaw = travel heading (m4: rate limited; a wall rebound keeps the facing)
	const float Yaw = AirFacingYaw(Dt);
	SetActorRotation(FRotator(0.f, Yaw, 0.f));
	FRotator A = Att.Rotator();
	A.Roll = FMath::FInterpConstantTo(FRotator::NormalizeAxis(A.Roll), 0.f, Dt, 450.f);
	if (FMath::Abs(A.Roll) < 5.f) A.Pitch = FMath::FInterpConstantTo(A.Pitch, 0.f, Dt, 120.f);
	A.Yaw = Yaw;
	Att = A.Quaternion();
	// P44-combat (J3, SPEC v3 3.2: "a more natural fall"): after an unfold the film's reach pose holds 0.35 s past robot-solo
	// (the unfold clip ends ~0.44 s after it), ledge drops / jumps 0.6 s, then A_FallLoop (v2: a non-repeating 6 s flail)
	// crossfades in (0.3 s) - only when the predicted fall is >= 1 s; < 0.5 s before the touchdown the reach pose A_FallPose
	// comes back (0.3 s) so every landing clip starts from its matching pose
	{
		URJClipData* Loop = ClipFor("FallLoop");
		URJClipData* Reach = ClipFor("FallPose");
		const float Vd = FMath::Max(-M->Velocity.Z, 0.f);
		const float H = FMath::Max(LastAGL - M->LandLead, 0.f);
		float Ttd = Vd >= T.TerminalSpeed * 0.98f ? H / FMath::Max(Vd, 1.f) : (-Vd + FMath::Sqrt(Vd * Vd + 2.f * 980.f * H)) / 980.f;
		// Lambo finish (transforms, item 11): a smaller robot's jump counts its rise too (the time to touchdown from a rising body is
		// (vz + sqrt(vz^2 + 2 g H)) / g; the formula above takes vz 0 while rising: a 1.2 s jump never reached the loop). The jet: unchanged
		if (Def && FallTimeScale() < 0.999f && M->Velocity.Z > 0.f) Ttd = (M->Velocity.Z + FMath::Sqrt(FMath::Square(M->Velocity.Z) + 2.f * 980.f * H)) / 980.f;
		// P46-repair (critic_controls "falls still look static": after every unfold the reach pose held ~1 s, ledge drops showed the
		// loop for 0.28-0.5 s between two reach holds): the loop now starts at once after an unfold and 0.15 s into a ledge drop
		// whenever >= 0.7 s of fall remain, from a varied point of its 6 s flail (no two falls alike), and the reach comes back only
		// for the last 0.4 s (crossfade 0.28 s); while the reach pose shows, the loop's arms keep moving (URJCombatComponent upper layer)
		// Lambo finish (transforms, item 11): the hold and the loop's 0.7 s are the jet's seconds; a smaller robot's fall is x FallTimeScale
		// (Froude f, the jet 1.0 exactly: IEEE x * 1.0f == x); the reach's 0.4 s stays (the touchdown needs >= 0.25 s of it, rule 22)
		const float Fs = FallTimeScale();
		const float Hold = bFallFromUnfold ? 0.f : 0.15f * Fs;
		if (Loop && Clock.Clip != Loop && FallTime >= Hold && Ttd >= 0.7f * Fs && !bFallPrepped)
			PlayClip(Loop, Rng.FRandRange(0.f, FMath::Max(Loop->GetLength() - 2.f, 0.f)), 1.f, true, bFallFromUnfold ? 0.22f : 0.25f);
		if (Reach && Clock.Clip == Loop && Ttd < 0.4f) { PlayClip(Reach, 0.f, 1.f, true, 0.28f); bFallPrepped = true; }   // (unscaled: rule 22's 0.25 s of reach before the touchdown)
		FallArmT = (Loop && Clock.Clip == Loop) ? Clock.T : FallArmT + Dt;
	}
	UpdateLandLead();
	if (In.bTransform) RequestFold();
}

// ================================================================================================ landing
void ARJCharacter::UpdateLandLead()
{
	// touch down early by (centroid after - 400) so the visible centroid is continuous at the air -> ground boundary (B1)
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	const float Vz = -M->Velocity.Z, Vh = M->Velocity.Size2D();
	// m3: near the ground, predict the roll's room too (a fast landing without it runs on in the locomotion: stumble / light)
	bool bRoom = true;
	if (Vh >= T.RollMinSpeedH && LastAGL < 3000.f) { FVector D = Flat(M->Velocity).GetSafeNormal(); bRoom = RollPathClear(D, Vh); }
	const ERJLand K = ClassifyLanding(Vz, Vh, bRoom);
	const bool bLoco = (K == ERJLand::Heavy && Vh >= T.RollMinSpeedH) || (K == ERJLand::Light && Vh > T.WalkBandMax);
	URJClipData* LandC = K == ERJLand::Heavy ? ClipFor("LandHeavy") : K == ERJLand::Roll ? ClipFor("LandRoll") : ClipFor("LandLight");
	float Lead = 0.f;
	if (bLoco)
	{
		// the run at its footfall (StartLandLoco plants a foot at the touchdown)
		if (URJClipData* Run = ClipFor("Run")) Lead = FMath::Max(Run->CentroidAt(Run->EventTime(TEXT("footstep"), 0.083f), AirZ()).Z - AirZ(), 0.f);
	}
	else if (LandC) for (const FRJBoundary& B : LandC->Boundaries) if (B.Kind == FName("touchdown")) Lead = FMath::Max(B.CentroidAfter - AirZ(), 0.f);
	M->LandLead = Lead;
}

ERJLand ARJCharacter::ClassifyLanding(float Vz, float Vh, bool bRollPossible) const
{
	// m2 brief 2 (vertical speed first): > 12 m/s down: heavy below 12 m/s forward (impact, braked to 0, feet planted),
	// the roll at >= 12 forward (impact effects scaled by vz; heavy when the roll has no room); <= 12 m/s down: the roll
	// at >= 12 forward after an unfold or an impact >= 6 m/s down (small drops stay light, SPEC 2.1), else light
	const URJTuning& T = Tu();
	const bool bFast = Vh >= T.RollMinSpeedH;
	if (Vz > T.HeavyMinVz) return (bFast && bRollPossible) ? ERJLand::Roll : ERJLand::Heavy;
	if (bFast && bRollPossible && (bFallFromUnfold || Vz >= T.LightMaxVz)) return ERJLand::Roll;
	return ERJLand::Light;
}

void ARJCharacter::HandleAirWallHit()
{
	URJMovement* M = RJMove();
	if (!M->bAirWallHit) return;
	M->bAirWallHit = false;
	if (!(Mode == ERJMode::Fall || Mode == ERJMode::Unfold || Mode == ERJMode::Fold)) return;
	const URJTuning& T = Tu();
	bAirWallHold = true;   // m4: the facing is not turned onto the rebound (AirFacingYaw / BeginLanding)
	const float S = M->AirWallImpactSpeed;
	const FVector N = M->AirWallNormal;
	Fx->Sparks(M->AirWallPoint, N, FMath::Clamp(S / 1500.f, 0.3f, 2.f), true);
	if (WallHitCooldown <= 0.f) { Audio->PlayCue("wall_hit"); WallHitCooldown = 0.4f; }
	Kick(1.f + S / 2000.f, 18.f, FMath::Clamp(S / 2000.f, 0.3f, 1.f));
	// impact tumble: roll away from the wall side the body met, a forward pitch (never backward: SPEC rules 2 / 7)
	const FVector VIn = FVector(M->AirWallVelIn.X, M->AirWallVelIn.Y, 0.f).GetSafeNormal();
	const float Side = FVector::CrossProduct(VIn, N).Z >= 0.f ? 1.f : -1.f;
	const float A = FMath::Clamp(S / 1900.f, 0.3f, 1.2f);
	TumbleRollV += Side * T.WallTumbleRollKick * A;
	if (Mode != ERJMode::Unfold) TumblePitchV -= 90.f * A;
	if (Mode == ERJMode::Fall && ClipFor("FallLoop") && Clock.Clip != ClipFor("FallLoop")) PlayClip(ClipFor("FallLoop"), 0.f, 1.f, true, 0.15f);
	LastEventNames += TEXT("wall_hit ");
	UE_LOG(LogRJ, Display, TEXT("t=%.3f air wall hit: into-wall %.0f cm/s, v %s -> %s"), WorldTime, S, *M->AirWallVelIn.ToCompactString(), *M->Velocity.ToCompactString());
}

float ARJCharacter::TurnFacing(float TargetYaw, float Dt) const
{
	return FMath::FixedTurn(GetActorRotation().Yaw, TargetYaw, Tu().FacingMaxRateDeg * FMath::Max(Dt, 0.f));
}

float ARJCharacter::AirFacingYaw(float Dt) const
{
	// m4 brief 1: the facing followed the reflected velocity, so an air wall hit turned the robot 180 deg in one frame and it
	// landed facing the camera. Now: the travel heading at a limited rate; after a wall hit a rebound more than BackDriftDeg
	// off the facing is a backward drift and the body faces against it (toward the wall)
	const FVector V = Flat(RJMove()->Velocity);
	const float Cur = GetActorRotation().Yaw;
	if (V.Size() <= 10.f) return Cur;
	float Want = V.Rotation().Yaw;
	if (bAirWallHold && FMath::Abs(FRotator::NormalizeAxis(Want - Cur)) > Tu().BackDriftDeg) Want += 180.f;
	return TurnFacing(Want, Dt);
}

void ARJCharacter::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);
	if (Mode == ERJMode::Fall || Mode == ERJMode::Unfold)
		BeginLanding(RJMove()->LastImpactVelocity);
	else if (Mode == ERJMode::Crash) CrashTouchdown(RJMove()->LastImpactVelocity);   // P44-combat
}

void ARJCharacter::OnMovementModeChanged(EMovementMode PrevMode, uint8 PrevCustomMode)
{
	Super::OnMovementModeChanged(PrevMode, PrevCustomMode);
	URJMovement* M = RJMove();
	if (!M || PrevMode != MOVE_Walking || M->MovementMode != MOVE_Falling) return;
	// walked off a ledge (not a take-off we started): ground -> air boundary, then the fall pose
	if (Mode == ERJMode::Robot || Mode == ERJMode::Dash || Mode == ERJMode::Land)
	{
		const FVector C0 = CentroidWorld();
		M->SweepVertical(CentroidAboveRoot() - AirZ());
		const bool bWasPending = bFoldPending || Mode == ERJMode::Dash;
		bFoldPending = false;
		EnterFall(false);
		AbsorbJump(C0);
		if (bWasPending) AirFold();   // the press waited for a push foot that never came: fold in the air off the edge
	}
	else if (Mode == ERJMode::Fold && !bFoldTookOff && Clock.Clip)
	{
		Clock.T = FMath::Max(Clock.T, Clock.Clip->TakeoffTime);
		FoldTakeoff();
	}
}

bool ARJCharacter::RollPathClear(FVector& InOutDir, float Speed) const
{
	const URJTuning& T = Tu();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJRollPath), false, this);
	const UCapsuleComponent* Cap = GetCapsuleComponent();
	const FVector Start = GetActorLocation() + FVector(0.f, 0.f, T.StepHeight + 20.f);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Cap->GetScaledCapsuleRadius(), Cap->GetScaledCapsuleHalfHeight());
	for (float Deg : { 0.f, 15.f, -15.f, 30.f, -30.f, 45.f, -45.f })
	{
		const FVector D = InOutDir.RotateAngleAxis(Deg, FVector::UpVector);
		FHitResult H;
		if (!GetWorld()->SweepSingleByChannel(H, Start, Start + D * T.RollClearPath, FQuat::Identity, RJ_ECC_ROBOT, Shape, Q))
		{
			InOutDir = D;
			return true;
		}
	}
	return false;
}

void ARJCharacter::BeginLanding(const FVector& ImpactVel)
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	const float Vz = FMath::Max(-ImpactVel.Z, 0.f);
	const float Vh = Flat(ImpactVel).Size();
	const ERJSurface Surf = SurfaceAt(GetActorLocation());
	FVector Gn = FVector::UpVector;
	if (M->CurrentFloor.bBlockingHit) Gn = M->CurrentFloor.HitResult.ImpactNormal;
	const float SlopeDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Gn.Z, -1.f, 1.f)));
	FVector Dir = Flat(ImpactVel).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
	const float Over = M->LastLandOvershoot;
	// the early touchdown already snapped the capsule down by the lead; the body shown last frame was that much higher
	const FVector C0 = CentroidWorld() + FVector(0.f, 0.f, M->LastLeadDrop);
	M->FallSteer = FVector::ZeroVector; M->bFallDrag = false; M->FallGravityScale = 1.f; M->LandLead = 0.f;
	M->bSteerKeepsSpeed = false;
	M->bRobotDrive = true;
	M->HeadingDir = FVector::ZeroVector;
	bRollFriction = false; bRollContact = false; RollCount = 0; RepeatRollT0 = -1.f; bRollJumpFrame = false; RollSpeed = 0.f;
	// m4 brief 1: after an air wall hit a rebound away from the facing (backward drift) lands facing the wall (heavy, else a
	// wall stagger that brakes the drift out); every other landing turns the facing onto the travel heading at the rate limit
	const float ActorYaw = GetActorRotation().Yaw;
	const bool bBackDrift = bAirWallHold && Vh >= 50.f && FMath::Abs(FRotator::NormalizeAxis(Dir.Rotation().Yaw - ActorYaw)) > T.BackDriftDeg;
	const float FaceDt = FMath::Max(FrameTime, 1.f / 60.f);
	bAirWallHold = false; bHoldFacing = false;
	Att = FRotator(0.f, bBackDrift ? ActorYaw : TurnFacing(Dir.Rotation().Yaw, FaceDt), 0.f).Quaternion();
	// A_FallLoop -> landing: 0.18 s crossfade (limbs), the body height kept by LandFadeZ while the poses blend
	URJClipData* PrevC = Clock.Clip;
	const float PrevT = Clock.T;
	const float LandBlend0 = (PrevC && PrevC == ClipFor("FallLoop")) ? 0.18f : 0.f;
	// P46-anim (rule 23): A_FallPose's reach pose is the ROLL's touchdown pose; a heavy / light / stagger / water landing from it was
	// a cut (a foot 4 m in one frame): those blend 0.12 s
	// (P46-repair: 0.2 s, was 0.12: the reach foot's step back under the body, lifted on an arc in TickFootLock)
	const float LandBlend = LandBlend0 > 0.f ? LandBlend0 : (PrevC && PrevC == ClipFor("FallPose") ? 0.2f : 0.f);
	LandSpeedH = Vh;
	LandVz = Vz;
	EntrySpeedH = Vh;

	if (Vz < 350.f && Vh < 150.f && FallTime < 0.5f && Mode == ERJMode::Fall && !bFallFromUnfold)
	{
		// m3 brief 3: a settle onto the ground right after a placement (no real drop): stand, no landing clip, no dust
		LandKind = ERJLand::None;
		M->Velocity = FVector::ZeroVector;
		LocoIdleW = 1.f; LocoRunW = 1.f;
		SetMode(ERJMode::Robot);
		PlayClip(ClipFor("Idle"), 0.f, 1.f, true, 0.f);
		AbsorbJump(C0);
		return;
	}
	// RollPathClear may turn the heading up to 45 deg toward clear ground: only the roll takes that turn (m3: a light
	// landing / stumble keeps its own heading)
	FVector RollDir = Dir;
	const bool bRollRoom = Vh >= T.RollMinSpeedH && SlopeDeg <= T.RollMaxSlopeDeg && RollPathClear(RollDir, Vh);
	const ERJLand Kind = ClassifyLanding(Vz, Vh, bRollRoom);
	if (Kind == ERJLand::Roll && Surf != ERJSurface::Water) Dir = RollDir;
	const float TravelYaw = Dir.Rotation().Yaw;
	bLandLoco = false; bWallStagger = false;
	// m3 brief 7: landings with forward speed that do not roll run on in stride (no in-place clip at speed = no skid):
	// heavy without room = a forward stumble shedding the speed over StumbleTime; light = the run in phase with a dip
	auto StartLandLoco = [&](float Rate0)
	{
		bLandLoco = true;
		URJClipData* Run = ClipFor("Run");
		LocoIdleW = 0.f;
		LocoRunW = FMath::Clamp((Vh - T.WalkBandMax) / FMath::Max(T.RunBandMin - T.WalkBandMax, 1.f), 0.f, 1.f);
		// a foot plants at the touchdown: the run's next footfall phase
		if (Run)
		{
			float Best = 1e9f, Ph = LocoPhase;
			for (const FRJClipEvent& E : Run->Events)
				if (E.Name == FName("footstep")) { const float P = E.T / FMath::Max(Run->GetLength(), 1e-3f); const float D = FMath::Abs(P - LocoPhase); if (D < Best) { Best = D; Ph = P; } }
			LocoPhase = Ph;
			PlayClip(Run, LocoPhase * Run->GetLength(), Rate0, true, FMath::Max(LandBlend, 0.1f));
		}
		M->Velocity = Dir * Vh;
		M->DesiredDir = Dir;
		FRJClipEvent E; E.Name = "touchdown";
		PendingLandCue = CueForEvent(E, nullptr);
	};
	if (bBackDrift && Surf != ERJSurface::Water)
	{
		bHoldFacing = true;
		if (Vz > T.HeavyMinVz)
		{
			// impact: the drift brakes to 0 over HeavyBrakeTime, the body keeps facing the wall
			LandKind = ERJLand::Heavy;
			M->Velocity = Dir * Vh;
			M->LockedSpeed = Vh; M->SteerScale = 0.f; M->DesiredDir = Dir;
			PlayClip(ClipFor("LandHeavy"), Over, 1.f, false, LandBlend);
			Kick(2.f + Vz / 1500.f, 60.f, 1.f);
		}
		else
		{
			// a wall stagger from the touchdown (A_LandLight's absorb, the drift braked out, facing held; the player may turn
			// away from WallTurnAwayTime on)
			LandKind = ERJLand::Stagger;
			bWallStagger = true; bLandLoco = false;
			StaggerYaw = ActorYaw;
			StaggerWallN = -FRotator(0.f, ActorYaw, 0.f).Vector();
			WallMemoryUntil = WorldTime + 2.5f;
			M->Velocity = Dir * Vh;
			M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 0.f; M->DesiredSpeed = 0.f; M->DesiredDir = FVector::ZeroVector;
			PlayClip(ClipFor("LandLight"), Over, 0.9f, false, LandBlend);
			Kick(0.6f + Vz / 2000.f, 12.f, 0.4f);
			BodyKick(-T.WallKickPitch * 0.5f, 0.f, -(80.f + Vz * 0.2f));
		}
	}
	else if (Surf == ERJSurface::Water)
	{
		LandKind = ERJLand::Water;
		M->Velocity = Dir * FMath::Min(Vh, T.WadeMaxSpeed);
		PlayClip(ClipFor("LandLight"), Over, 1.f, false, LandBlend);
	}
	else if (Kind == ERJLand::Heavy && Vh >= T.RollMinSpeedH)
	{
		// m3 brief 7: no room for the roll at >= 12 m/s forward: a forward stumble (body pitches forward and dips, the run
		// keeps its feet under the body while the speed is shed over StumbleTime), never a slam stop
		LandKind = ERJLand::Stumble;
		StumbleV0 = Vh;
		StartLandLoco(FMath::Clamp(Vh / 1850.f, 0.8f, 1.25f));
		M->LockedSpeed = Vh; M->SteerScale = 0.25f;
		Kick(2.f + Vz / 1500.f, 60.f, 1.f);
		BodyKick(70.f + Vz / 40.f, 0.f, -(250.f + Vz * 0.15f));
	}
	else if (Kind == ERJLand::Heavy)
	{
		// an impact, not a skid: the remaining forward speed brakes to 0 over HeavyBrakeTime (TickLand), no steering
		LandKind = ERJLand::Heavy;
		M->Velocity = Dir * Vh;
		M->LockedSpeed = Vh; M->SteerScale = 0.f; M->DesiredDir = Dir;
		PlayClip(ClipFor("LandHeavy"), Over, 1.f, false, LandBlend);
		Kick(2.f + Vz / 1500.f, 60.f, 1.f);
	}
	else if (Kind == ERJLand::Roll)   // incl. fast falls with forward speed (impact effects scaled by vz)
	{
		LandKind = ERJLand::Roll;
		// rate = v / v_clip so the clip's own centroid motion scales with the speed (rule 3 at any roll speed >= 12 m/s:
		// SPEC's 0.8 floor left a 4 % wobble at 14 m/s); floor 12 / 20.5.
		// P40: up to the first roll contact (the hand plant) the rate follows the speed up to RollDiveRateMax, so the planted
		// landing foot never skids however fast the touchdown; a touchdown faster than RollChainSpeed then decelerates DURING
		// the roll (friction) and repeats the shoulder roll while it is fast (TickLand)
		const float Carrier = FMath::Max(ClipFor("LandRoll") ? ClipFor("LandRoll")->CarrierSpeed : 2050.f, 1.f);
		RollSpeed = Vh;
		bRollFriction = Vh > T.RollChainSpeed;
		// P46-anim (v8 finding 5: the 200 m/s first roll lasted 0.18 s): a fast landing's first roll (the film's R1) dives at
		// <= RollFirstDiveRateMax so it plays to its chain point at a visible pace (the faster touchdown skids into the dive)
		const float DiveMax = bRollFriction ? FMath::Max(T.RollFirstDiveRateMax, T.RollRateMax) : FMath::Max(T.RollDiveRateMax, T.RollRateMax);
		const float Rate = FMath::Clamp(Vh / Carrier, T.RollRateMin, DiveMax);
		// P44-combat (J8): the first roll is always R1 (the film's); repeats draw R1 / R2 / R3 from a shuffle bag
		RollType = 1; LastRollType = 1; RollBag.Reset(); RollYawOff = 0.f; RollYawGoal = 0.f; RollRateMul = 1.f;
		RollHist.Reset(); RollHist.Add(1); RollChainOutJit = 0.f;   // P46-anim: this landing's roll order (the first = R1)
		bRollTypeNoted = false;   // the event roll_type_1 goes out with the pawn's next tick (BeginLanding runs in the movement)
		NextScrapeT = 0.f;
		M->Velocity = Dir * Vh;   // heading turned toward clear ground if needed; speed kept exactly
		M->LockedSpeed = Vh; M->bZeroBraking = true; M->SteerScale = 0.f;
		M->DesiredDir = Dir;
		// P46-anim (rule 23): a touchdown while A_UnfoldFall still plays (a low unfold) cut from the half-unfolded pose into the
		// roll (a foot 5 m in one frame): it blends 0.10 s; the fall loop keeps its 0.18 s, A_FallPose (the roll's reach) its cut
		PlayClip(ClipFor("LandRoll"), Over * Rate, Rate, false, LandBlend0 > 0.f ? LandBlend0 : LandRollBlendFrom(PrevC));
		Kick(1.f + FMath::Max(Vz - 743.f, 0.f) / 1500.f, 25.f + FMath::Max(Vz - 1200.f, 0.f) / 100.f, 0.5f);
	}
	else
	{
		LandKind = ERJLand::Light;
		if (Vh > T.WalkBandMax)
		{
			// SPEC 2.1 small drops: A_Run in phase with a dip, speed and steering kept (A_LandLight in place would skid)
			StartLandLoco(FMath::Clamp(Vh / 1850.f, 0.8f, 1.25f));
			BodyKick(15.f, 0.f, -(80.f + Vz * 0.2f));
		}
		else PlayClip(ClipFor("LandLight"), Over, 1.f, false, LandBlend);
		Kick(0.4f, 10.f, 0.2f);
	}
	if (Fade < 1.f && PrevC && Clock.Clip)
	{
		// the blended pose's centroid starts at the fall loop's height: lift the body by the difference, fading with the blend
		LandFadeZ = Clock.Clip->CentroidAt(Clock.T, AirZ()).Z - (PrevC->IsAirAt(PrevT) ? AirZ() : PrevC->CentroidAt(PrevT, AirZ()).Z);
		// m3: a landing into the locomotion also keeps the clip's own horizontal centroid from the first frame (the fall pose
		// sits ~0.5 m behind the run's): the step goes to the pivot offset, eased out slowly
		if (bLandLoco)
		{
			const FVector A = Clock.Clip->CentroidAt(Clock.T, AirZ()), B = PrevC->CentroidAt(PrevT, AirZ());
			LandFadeXY = FVector2D(A.X - B.X, SidecarY(A.Y - B.Y));   // sidecar y -> UE mesh y
		}
	}
	else LandFadeZ = 0.f;
	SetActorRotation(FRotator(0.f, bBackDrift ? ActorYaw : TurnFacing(Dir.Rotation().Yaw, FaceDt), 0.f));   // before the absorb (rule 8)
	AbsorbJump(C0);
	if (!bLandLoco) Clock.PrevT = -1e-4f;   // the touchdown event (t = 0) fires even when the overshoot starts the clip later (a locomotion landing: its own footfall only)
	bClockFresh = true;     // started at the sub-frame overshoot inside the movement tick: no second advance this frame
	{
		// m2 brief 4: the dust Scale is sub-linear in the impact speed and capped so the cloud stays below the camera; dusty
		// touchdowns pull the camera back / up for ~1 s
		const FVector Gp = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		const float CamAbove = FMath::Max(Cam->GetComponentLocation().Z - Gp.Z, 200.f);
		const float Cap = FMath::Min(T.DustMaxScale, 0.8f * CamAbove / FMath::Max(T.DustRisePerScale, 1.f));
		const float Scale = FMath::Min(FMath::Clamp(FMath::Sqrt(FMath::Max(Vz, 1.f) / 800.f), 0.5f, 3.f), FMath::Max(Cap, 0.3f));
		Fx->Land(Gp, Surf, Scale, LandKind == ERJLand::Heavy || Vz > T.HeavyMinVz, TravelYaw);
		LastDustScale = Scale;
		if (Surf != ERJSurface::Water && Vz > T.LightMaxVz) { DustPullT0 = WorldTime; DustPullAmt = T.DustCamPull * FMath::Clamp((Vz - T.LightMaxVz) / 1200.f, 0.3f, 1.f); }
	}
	SetMode(ERJMode::Land);
	UE_LOG(LogRJ, Display, TEXT("landing %d vz=%.0f vh=%.0f slope=%.1f overshoot=%.4f leaddrop=%.1f pivot=%s c0z=%.1f cz=%.1f"), int32(LandKind), Vz, Vh, SlopeDeg, Over,
		M->LastLeadDrop, *PivotOffset.ToString(), C0.Z, CentroidWorld().Z);
}

void ARJCharacter::TickLand(float Dt)
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	if (LandKind == ERJLand::Roll)
	{
		M->bRobotDrive = true;
		M->bZeroBraking = true;
		// P40 (JC: "The momentum of speed should not slow down until ... during the roll when the friction happens"): the
		// touchdown speed is held to the first roll contact (the hand plant); a fast roll (> RollChainSpeed) then loses speed
		// to friction while it rolls, repeating the shoulder roll while it is still fast at the end of a roll, and gets up
		// into the run at run speed. Slower rolls keep their touchdown speed exactly (as before). Never a skid on the feet:
		// the dive-in plays at v / carrier, the get-up starts at <= RollChainSpeed (= the clip's top rate x carrier).
		URJClipData* RC = ClipFor("LandRoll");
		const float Carrier = RC ? FMath::Max(RC->CarrierSpeed, 1.f) : 2050.f;
		if (!bRollTypeNoted) { bRollTypeNoted = true; LastEventNames += TEXT("roll_type_1 "); }
		// P44-combat (J8): the roll clip playing (R1 A_LandRoll, R2 mirror, R3 tuck) and its chain markers
		URJClipData* CurRoll = (Clock.Clip && (Clock.Clip == RC || Clock.Clip == RollClipFor(2) || Clock.Clip == RollClipFor(3))) ? Clock.Clip : nullptr;
		// P46-anim: + this repeat's chain-out jitter (timing variety; the first roll plays to its own chain point)
		const float ChainOut = (CurRoll ? CurRoll->EventTime(TEXT("chain_out"), T.RollChainLoopEnd) : T.RollChainLoopEnd) + RollChainOutJit;
		if (!bRollContact && (Clock.T >= RollContactT || RollCount > 0))
		{
			bRollContact = true;
			if (bRollFriction) LastEventNames += TEXT("roll_friction ");
		}
		if (bRollFriction && bRollContact && RollSpeed > T.RunSpeed)
		{
			const float Dec = T.RollFrictionBase + T.RollFrictionPerSpeed * RollSpeed;
			RollSpeed = FMath::Max(RollSpeed - Dec * Dt, T.RunSpeed);
		}
		M->LockedSpeed = RollSpeed;
		Clock.Rate = bRollContact ? FMath::Clamp(RollSpeed / Carrier * RollRateMul, T.RollRateMin, T.RollRateMax)
			: FMath::Clamp(RollSpeed / Carrier, T.RollRateMin, bRollFriction ? FMath::Max(T.RollFirstDiveRateMax, T.RollRateMax) : FMath::Max(T.RollDiveRateMax, T.RollRateMax));
		// the roll chain: the roll is done (LoopEnd, before the get-up plant) and still fast -> crossfade back into the dive
		if (bRollFriction && CurRoll && Clock.PrevT < ChainOut && Clock.T >= ChainOut && RollSpeed > T.RollChainSpeed)
		{
			const float Over = FMath::Min(Clock.T - ChainOut, 0.05f);
			// P44-combat (J8): the next roll's type (never the same twice in a row; >= 4 rolls show all three), a rate
			// x U(0.92, 1.08), a heading micro-yaw +-4 deg (eased; the path is the velocity's, unchanged), a 0.10-0.14 s crossfade
			LastRollType = RollType;
			RollType = PickRollType();
			URJClipData* Next = RollClipFor(RollType);
			if (!Next) { Next = RC; RollType = 1; }
			const float ChainIn = Next->EventTime(TEXT("chain_in"), T.RollChainLoopStart);
			// P46-anim: the jitter from the roll stream too (rate, micro-yaw, crossfade, chain-out timing)
			RollRateMul = RollRng.FRandRange(1.f - T.RollRateJitter, 1.f + T.RollRateJitter);
			RollYawGoal = RollRng.FRandRange(-T.RollYawJitterDeg, T.RollYawJitterDeg);
			const float Blend = RollRng.FRandRange(T.RollBlendRange.X, T.RollBlendRange.Y);
			RollChainOutJit = RollRng.FRandRange(-T.RollChainOutJitter, T.RollChainOutJitter);
			const float NewRate = FMath::Clamp(RollSpeed / Carrier * RollRateMul, T.RollRateMin, T.RollRateMax);
			// the two clips' centroids differ at the jump (R2 mirrors the lateral offset): the visible centroid stays continuous
			// through the crossfade (an offset that fades in with it) and the difference then eases out of the pivot offset
			auto Cc = [this](const URJClipData* C, float Tc) { FVector V = C && C->Centroid.Num() > 0 ? C->CentroidAt(Tc) : FVector(0.f, 0.f, AirZ()); V.Y = SidecarY(V.Y); return V; };
			const FVector Dm = Cc(CurRoll, Clock.T) - Cc(Next, ChainIn + Over);
			PlayClip(Next, ChainIn + Over, NewRate, false, Blend);
			if (Dm.SizeSquared() > 0.01f && Fade < 1.f)
			{
				PivotOffset += GetMesh()->GetRelativeTransform().TransformVectorNoScale(Dm);
				PivotOffset = PivotOffset.GetClampedToMaxSize(300.f);
				MeshPivot->SetRelativeLocation(PivotOffset);
				LandFadeXY = FVector2D(-Dm.X, -Dm.Y); LandFadeZ = -Dm.Z;
			}
			LastEventNames += FString::Printf(TEXT("roll_type_%d "), RollType);
			++RollCount;
			RepeatRollT0 = ChainIn - 0.245f;   // the roll cue's first layer (0.245 s) plays at the jump
			bRollJumpFrame = true;
			LastEventNames += TEXT("roll_chain ");
			UE_LOG(LogRJ, Display, TEXT("t=%.3f roll chain %d at %.0f cm/s"), WorldTime, RollCount, RollSpeed);
		}
		// scrape sparks while a fast roll slides on its back / shoulder (between the hand plant and the end of the roll)
		// (P46-anim: also while the first roll's capped dive skids: touchdown faster than the dive plays)
		const bool bDiveSkid = bRollFriction && !bRollContact && RollSpeed > Carrier * FMath::Max(T.RollFirstDiveRateMax, T.RollRateMax) * 1.05f;
		if (bRollFriction && (bRollContact || bDiveSkid) && RollSpeed > T.RollChainSpeed && Clock.T < ChainOut && WorldTime >= NextScrapeT)
		{
			NextScrapeT = WorldTime + FMath::Clamp(900.f / FMath::Max(RollSpeed, 1.f), 0.03f, 0.09f);   // every ~9 m of slide
			const FVector Gp = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - 30.f);
			Fx->Sparks(Gp, FVector::UpVector, FMath::Clamp(RollSpeed / 6000.f, 0.4f, 1.5f), true);
		}
		const FVector Want = MoveWorld();
		M->DesiredDir = Want.Size() > 0.1f ? Want.GetSafeNormal() : Flat(GetVelocity()).GetSafeNormal();
		M->SteerScale = FMath::Clamp((Clock.T - LandPlantT) / 0.5f, 0.f, 1.f);   // steering fades back in from the plant
		const FVector V = Flat(GetVelocity());
		// P44-combat (J8): the micro-yaw eases toward its goal per repeat and back to 0 once the chain ends (no step: rule 13)
		if (!(bRollFriction && RollSpeed > T.RollChainSpeed)) RollYawGoal = 0.f;
		RollYawOff = FMath::FInterpTo(RollYawOff, RollYawGoal, Dt, 4.f);
		if (V.Size() > 50.f) SetActorRotation(FRotator(0.f, TurnFacing(V.Rotation().Yaw + RollYawOff, Dt), 0.f));
		// a hit that takes > 30 % of the speed ends the roll in a stagger (P40: of the roll's current speed)
		if (V.Size() < 0.7f * RollSpeed && ModeTime > 0.05f)
		{
			LandKind = ERJLand::Stagger;
			M->LockedSpeed = -1.f; M->bZeroBraking = false;
			PlayClip(ClipFor("LandHeavy"), 0.f, 1.f, false, 0.1f);
			Audio->PlayCue("wall_hit");
			return;
		}
		// P45: the run crossfades in over the roll's last 0.15 s (the run started that much before its entry frame, so both poses
		// meet at the roll's end = A_Run's entry): the roll's own centroid drift (the get-up) hands over to the run's gradually
		// instead of stopping in one frame (blocked_dash t=8.52, rule 8)
		const float Remain = (Clock.Length() - Clock.T) / FMath::Max(Clock.Rate, 0.01f);
		if (Clock.bFinished || Remain <= 0.15f) EndLandingToRobot(Clock.bFinished ? 0.f : Remain);
		return;
	}
	if (LandKind == ERJLand::Stagger && bWallStagger)
	{
		// m3 brief 2: wall stagger: the bounce brakes out, the body keeps facing the wall; from WallTurnAwayTime the player can
		// turn away (or along the wall), else the absorb plays out and the robot stands
		M->bRobotDrive = true; M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 0.f;
		M->DesiredDir = FVector::ZeroVector; M->DesiredSpeed = 0.f;
		SetActorRotation(FRotator(0.f, StaggerYaw, 0.f));
		const FVector Want = MoveWorld();
		const bool bAway = Want.Size() > 0.1f && FVector::DotProduct(Want.GetSafeNormal(), StaggerWallN) > -0.2f;
		if ((ModeTime >= T.WallTurnAwayTime && bAway) || Clock.bFinished || ModeTime >= T.WallStaggerTime) EndLandingInPlace();
		return;
	}
	if (bLandLoco)
	{
		// light landing at speed / stumble: the walk-run locomotion plays (feet under the body), TickRobot drives
		TickRobot(Dt, LandKind == ERJLand::Light);
		if (Mode != ERJMode::Land) return;
		if (LandKind == ERJLand::Stumble)
		{
			const float V = StumbleV0 * FMath::Max(1.f - ModeTime / FMath::Max(T.StumbleTime, 0.1f), 0.f);
			M->LockedSpeed = V; M->SteerScale = 0.25f;
			const bool bInput = MoveWorld().Size() > 0.1f;
			if (V <= (bInput ? T.StumbleExitSpeed : T.WalkBandMax) || ModeTime >= T.StumbleTime) EndLandingInPlace();
		}
		else if (ModeTime >= 0.3f) EndLandingInPlace();
		return;
	}
	if (LandKind == ERJLand::Stagger)
	{
		bSkipLoco = true; TickRobot(Dt, false); bSkipLoco = false;
		M->DesiredSpeed = 0.f;
		if (Clock.bFinished) EndLandingInPlace();
		return;
	}
	// light / heavy / water: the robot keeps its speed and steering while the clip plays (no skid: rates follow speed)
	bSkipLoco = true; TickRobot(Dt, true); bSkipLoco = false;
	if (Mode != ERJMode::Land) return;   // a transform started from the landing
	if (LandKind == ERJLand::Heavy)
	{
		// brake the touchdown's forward speed to 0 over HeavyBrakeTime (constant deceleration), then hold until the rise
		const float A = ModeTime / FMath::Max(Tu().HeavyBrakeTime, 0.01f);
		if (A < 1.f) { M->LockedSpeed = LandSpeedH * (1.f - A); M->SteerScale = 0.f; }
		else if (Clock.T < Clock.Length() * 0.6f) { M->DesiredSpeed = 0.f; M->SteerScale = 0.f; }
	}
	if (Clock.bFinished) EndLandingInPlace();
}

void ARJCharacter::EndLandingToRobot(float Lead)
{
	URJMovement* M = RJMove();
	M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 1.f;
	LocoPhase = RollType == 2 ? 0.5f : 0.f;   // A_LandRoll ends on A_Run frame 25/1 (P44-combat: R2's mirrored get-up at phase 0.5)
	if (Lead > 0.f)
		if (URJClipData* Run = ClipFor("Run")) { LocoPhase -= Lead * FMath::Clamp(GetVelocity().Size2D() / FMath::Max(Run->CarrierSpeed, 1.f), 0.8f, 1.4f) / FMath::Max(Run->GetLength(), 0.01f); if (LocoPhase < 0.f) LocoPhase += 1.f; }
	LocoRunW = 1.f; LocoIdleW = 0.f;
	RateBoostUntil = WorldTime + 2.f;
	const FVector C0 = CentroidWorld();
	SetMode(ERJMode::Robot);
	// P45: a crossfade (>= 0.1 s) instead of the cut: the roll's last frame IS A_Run's entry pose, but the cut also cut the
	// centroid's velocity (the get-up's backward drift stopped in one frame: blocked_dash t=8.52, rule 8 by 2.0 cm)
	PlayClip(ClipFor("Run"), LocoPhase * (ClipFor("Run") ? ClipFor("Run")->GetLength() : 0.f), 1.f, true, FMath::Max(Lead, 0.1f));
	AbsorbJump(C0);
}

void ARJCharacter::EndLandingInPlace()
{
	URJMovement* M = RJMove();
	M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 1.f;
	if (bWallStagger)
	{
		// facing kept (toward the wall); what is left of the bounce away from the facing goes (no backward run)
		const FVector F = FRotator(0.f, StaggerYaw, 0.f).Vector();
		if (FVector::DotProduct(Flat(M->Velocity), F) < 0.f) M->Velocity = FVector(0.f, 0.f, M->Velocity.Z);
		M->HeadingDir = F;
		SetActorRotation(FRotator(0.f, StaggerYaw, 0.f));
	}
	bWallStagger = false;
	const bool bWasLoco = bLandLoco;
	bLandLoco = false;
	if (bWasLoco) { SetMode(ERJMode::Robot); return; }   // the locomotion is already playing
	const bool bStill = GetVelocity().Size2D() < 120.f && RJMove()->DesiredSpeed <= 0.f;
	LocoIdleW = bStill ? 1.f : 0.f;
	SetMode(ERJMode::Robot);
	TickLocomotionAnim(0.f);
}
