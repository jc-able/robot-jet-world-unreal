#include "RJMovement.h"
#include "RobotJetWorld.h"
#include "RJTuning.h"
#include "RJCharacter.h"   // Lambo phase 1: Tu()
#include "RJCarCharacter.h"   // Lambo 2B1: AbsorbStep
#include "GameFramework/Character.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "CollisionQueryParams.h"
#include "Engine/OverlapResult.h"   // Lambo 2B1: CarBoxOverlaps

URJMovement::URJMovement()
{
	const URJTuning& T = Tu();
	MaxWalkSpeed = 6000.f;
	MaxAcceleration = 4000.f;
	BrakingDecelerationWalking = T.Braking;
	BrakingDecelerationFalling = 0.f;
	GroundFriction = 8.f;
	AirControl = 0.f;
	JumpZVelocity = T.JumpVz;
	bOrientRotationToMovement = false;
	bUseControllerDesiredRotation = false;
	RotationRate = FRotator(0.f, 720.f, 0.f);
	MaxCustomMovementSpeed = 30000.f;
	MaxStepHeight = T.StepHeight;
	SetWalkableFloorAngle(T.WalkableDeg);
	bMaintainHorizontalGroundVelocity = true;
	bCanWalkOffLedges = true;
	PerchRadiusThreshold = 40.f;
	bUseFlatBaseForFloorChecks = true;
}

const URJTuning& URJMovement::Tu() const
{
	const ARJCharacter* C = Cast<ARJCharacter>(CharacterOwner);
	return C ? C->Tu() : URJTuning::Get();
}

float URJMovement::GetMaxSpeed() const
{
	if (IsJet()) return MaxCustomMovementSpeed;
	return Super::GetMaxSpeed();
}

// ------------------------------------------------------------------------------------------------ robot ground
void URJMovement::CalcVelocity(float Dt, float Friction, bool bFluid, float BrakingDeceleration)
{
	// Lambo phase 2 (SPEC_LAMBO 3.10 C1): the car's Drive goes BEFORE the robot's early-out (never set for the jet)
	if (bCarDrive && IsMovingOnGround() && Dt >= MIN_TICK_TIME) { if (bCarCrash) CalcVelocityCarCrash(Dt); else CalcVelocityCar(Dt); return; }   // 2B2: the crash slide
	if (!IsMovingOnGround() || !bRobotDrive || Dt < MIN_TICK_TIME)
	{
		Super::CalcVelocity(Dt, Friction, bFluid, BrakingDeceleration);
		return;
	}
	const URJTuning& T = Tu();
	// P44-controls (SPEC v3 1.2): the "Normal" scheme (a normal third-person game) is the default; the old SPEC 2.1 feel
	// (0.6 g arcs, turn-first cornering, slow two-step speed) stays behind MoveScheme = Heavy
	if (T.MoveScheme != 1) { CalcVelocityNormal(Dt); return; }
	bRunPivot = false;
	FVector V(Velocity.X, Velocity.Y, 0.f);
	float Speed = V.Size();
	FVector Dir = Speed > 1.f ? V / Speed : FVector::ZeroVector;
	const FVector Want = FVector(DesiredDir.X, DesiredDir.Y, 0.f).GetSafeNormal();
	float Target = DesiredSpeed;
	float TurnDeg = 0.f;

	if (!Want.IsNearlyZero())
	{
		// from rest / slow the robot turns from its own heading (no instant velocity flip, no facing snap, no wall-slide lock)
		if (Speed < T.PivotSpeed && !HeadingDir.IsNearlyZero()) Dir = HeadingDir;
		if (Dir.IsNearlyZero()) Dir = CharacterOwner ? FVector(CharacterOwner->GetActorForwardVector().X, CharacterOwner->GetActorForwardVector().Y, 0.f).GetSafeNormal() : Want;
		if (Dir.IsNearlyZero()) Dir = Want;
		const float CosA = FMath::Clamp(FVector::DotProduct(Dir, Want), -1.f, 1.f);
		const float Theta = FMath::RadiansToDegrees(FMath::Acos(CosA));
		const float SideSign = FVector::CrossProduct(Dir, Want).Z >= 0.f ? 1.f : -1.f;   // UE: +Z cross = turning right
		// turn-first cornering (m2 brief 3): > CornerDeg off the velocity -> corner; back within CornerExitDeg -> run again
		if (Theta > T.CornerDeg) bCornering = true;
		else if (Theta < T.CornerExitDeg) bCornering = false;
		float MaxTurnDeg;
		bPivoting = false;
		if (T.bArcadeTurning) MaxTurnDeg = 360.f * Dt;
		else
		{
			const float ALat = T.LateralAccelG * 980.f;
			float RateDeg = FMath::RadiansToDegrees(ALat / FMath::Max(Speed, 150.f));
			if (bCornering && Speed <= T.PivotSpeed) { RateDeg = FMath::Max(RateDeg, T.HeavyPivotRateDeg); bPivoting = true; }
			// m4 brief 3: after a trunk deflection the robot swerves back onto the input (no cornering brake: a trunk is not a
			// corner the player chose)
			// (not in the first 0.3 s: while the capsule still touches the trunk the input is turned along it)
			if (bTrunkSwerve && GetWorld())
			{
				const double Now = GetWorld()->GetTimeSeconds();
				if (Now >= TrunkGraceUntil || (Now >= TrunkGraceUntil - T.TrunkGraceTime + 0.3 && Theta < T.CornerExitDeg)) bTrunkSwerve = false;
			}
			if (bTrunkSwerve && Theta <= T.ReversalDeg) { RateDeg = FMath::Max(RateDeg, T.TrunkRecoverRateDeg); bCornering = false; }
			// stepping out of a trunk pocket: hold the step's direction for a moment (no turn, no brake), then the swerve
			if (bTrunkSwerve && GetWorld() && GetWorld()->GetTimeSeconds() < TrunkHoldUntil) { RateDeg = 0.f; bCornering = false; }
			MaxTurnDeg = RateDeg * Dt;
			// brake while turning: reversals brake to walk and turn there; any corner brakes toward the cornering speed
			// (omega >= 45 deg/s at 0.6 g) and only re-accelerates once the velocity is within CornerExitDeg of the input
			if (Theta > T.ReversalDeg) Target = FMath::Min(Target, T.WalkSpeed);
			else if (bCornering) Target = FMath::Min(Target, T.CornerSpeed);
			// the walk-speed pivot: barely moving while the body turns through a large angle
			if (bPivoting && Theta > 60.f) Target = FMath::Min(Target, T.WalkSpeed * FMath::Clamp((180.f - Theta) / 120.f, 0.3f, 1.f));
		}
		MaxTurnDeg *= SteerScale;
		TurnDeg = FMath::Min(Theta, MaxTurnDeg) * SideSign;
		Dir = Dir.RotateAngleAxis(TurnDeg, FVector::UpVector);
		HeadingDir = Dir;
	}
	else if (Dir.IsNearlyZero())
	{
		Target = 0.f;
		bCornering = false;
	}
	else bCornering = false;
	if (Want.IsNearlyZero() && Speed >= T.PivotSpeed) HeadingDir = Dir;

	float NewSpeed = Speed;
	if (LockedSpeed >= 0.f) NewSpeed = LockedSpeed;
	else if (Speed < Target) NewSpeed = FMath::Min(Target, Speed + T.HeavyAccel * Dt);
	else if (!bZeroBraking) NewSpeed = FMath::Max(Target, Speed - T.HeavyBraking * Dt);
	LongAccel = (NewSpeed - Speed) / Dt;
	TurnRateDeg = TurnDeg / Dt;
	LateralAccel = FMath::DegreesToRadians(TurnRateDeg) * NewSpeed;
	TurnHeldT = FMath::Abs(TurnRateDeg) > 20.f ? TurnHeldT + Dt : 0.f;
	Velocity = Dir * NewSpeed + FVector(0.f, 0.f, Velocity.Z);
}

// Lambo phase 2 (SPEC_LAMBO 3.1): the car's arcade drive. The body frame comes from the actor yaw, the model steps in SI units
// (FRJCarModel, mirrored by Tools/test/car_model.py), then the velocity is rebuilt on the floor plane and the actor yaw = the
// body yaw (never TurnFacing). Slope gravity along the floor from the current floor normal; ground following = PhysWalking.
static constexpr float CarSlideVn = 3.f, CarCrashVn = 25.f, CarCrashAlphaDeg = 25.f, CarWallE = 0.15f, CarTangLossK = 0.3f;
void URJMovement::CalcVelocityCar(float Dt)
{
	if (CarFrame != GFrameCounter) { CarFrame = GFrameCounter; CarStepsFrame = 0; CarDtFrame = 0.f; }
	const double Yaw0 = UpdatedComponent->GetComponentRotation().Yaw;
	const FRotationMatrix R0(FRotator(0.f, Yaw0, 0.f));
	const FVector F0 = R0.GetUnitAxis(EAxis::X), Rt0 = R0.GetUnitAxis(EAxis::Y);
	FVector N = FVector::UpVector;
	if (CurrentFloor.IsWalkableFloor() && !CurrentFloor.HitResult.ImpactNormal.IsNearlyZero()) N = CurrentFloor.HitResult.ImpactNormal.GetSafeNormal();
	// 2B repair 2 (lead D52, check_2b 1): a crease between two floors (the foot of a hill, a crest, a ramp) re-lays the velocity on
	// the new floor: the velocity on the old floor's plane V3 (the horizontal velocity lifted onto CarVelN) splits into the part along
	// the new floor v_t and the part into it v_n = -V3.n; the springs return up to the soft landing's 6 m/s of it (3.2: a softer
	// landing costs nothing), the rest is lost: |v'| = sqrt(v_t^2 + min(v_n, 6)^2) along v_t; moving off the new floor (a crest) the
	// direction is turned onto it with |v| kept. v_n >= 25 m/s at alpha >= 25 deg is the 3.9 crash row (launched by PhysWalkingCar)
	// 2B repair 3 (D54: the model steps along the floor, so the 3D speed is its state): ANY change of the floor normal re-lays the
	// velocity (a small one keeps |v| exactly: v_n <= 6 m/s is all returned), not only one past 0.26 deg (the old 0.99999 gate kept the
	// horizontal speed over a slight change, i.e. a 3D speed jump the floor-frame model would read as an external rewrite)
	if (CurrentFloor.IsWalkableFloor() && !CarVelN.IsNearlyZero() && FVector::DotProduct(CarVelN, N) < 1.f && MovementMode == MOVE_Walking)
	{
		const FVector N0 = CarVelN;
		FVector V3(Velocity.X, Velocity.Y, 0.f);
		if (N0.Z > 0.1f) V3.Z = -(V3.X * N0.X + V3.Y * N0.Y) / N0.Z;
		const float Sp = float(V3.Size());
		if (Sp > 1.f)
		{
			const float Vin = -float(FVector::DotProduct(V3, N));   // cm/s into the new floor
			const FVector Vt = V3 - FVector::DotProduct(V3, N) * N;
			const float Tl = float(Vt.Size());
			const float Mag = Vin > 0.f ? FMath::Sqrt(Tl * Tl + FMath::Square(FMath::Min(Vin, 600.f))) : Sp;
			const FVector V1 = Tl > 1e-3f ? Vt * (Mag / Tl) : FVector::ZeroVector;
			const float Alpha = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Vin / Sp, -1.f, 1.f)));
			const float Deg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(float(FVector::DotProduct(N0, N)), -1.f, 1.f)));
			if (Vin >= CarCrashVn * 100.f && Alpha >= CarCrashAlphaDeg && !bCarCrash)
			{
				bCarCreaseCrash = true; CarCreaseCrashV = V3; CarCreaseCrashN = N;
			}
			bool bMoved = false;
			if (!bCarCreaseCrash)
			{
				bMoved = FVector2D(Velocity.X - V1.X, Velocity.Y - V1.Y).Size() > 0.05f;   // (any rewrite is logged: the mirror resyncs on it)
				Velocity.X = V1.X; Velocity.Y = V1.Y;
			}
			if (bMoved || bCarCreaseCrash)
			{
				bCarCreaseNew = true; CarCreaseVn = Vin / 100.f; CarCreaseDeg = Deg; CarCreaseV0 = Sp / 100.f; CarCreaseV1 = Mag / 100.f;
			}
		}
	}
	if (CurrentFloor.IsWalkableFloor()) CarVelN = N;
	const FVector Gw(0.f, 0.f, -FRJCarModel::G);
	const FVector Gp = Gw - FVector::DotProduct(Gw, N) * N;
	// 2B repair 3 (lead D54, recheck_2b2 1): the model steps in the FLOOR frame: (VL, VT) are the velocity along the floor's plane
	// (the walking move's horizontal velocity lifted onto the floor: V3 = (vx, vy, -(vx nx + vy ny) / nz)) on the body axes laid on
	// the floor (F = the heading lifted onto the plane, R = N x F), and GL / GT are gravity along the floor on those axes (g sin a on
	// the fall line). So the drive, the resistances and the brake act along the surface: up a slope dv/dt = the flat drive - g sin a
	// (never faster than on the flat). Before, the model ran on the HORIZONTAL speed with GL = -g sin a cos a: the 3D climb was
	// (ADrive + GL - res) / cos a, easier the steeper (recheck_2b2: +11 m/s^2 up 60 deg). The rebuilt velocity's horizontal part is
	// what the walking move lays back on the floor (bMaintainHorizontalGroundVelocity). A floor within 0.08 deg of level keeps the
	// horizontal axes (identical numbers on flat ground)
	const bool bFloorFrame = CurrentFloor.IsWalkableFloor() && N.Z > 0.1f && N.Z < 1.f - 1e-6f;
	auto OnFloor = [&N](const FVector& H) { return FVector(H.X, H.Y, -(H.X * N.X + H.Y * N.Y) / N.Z); };
	FVector Fs = F0, Rs = Rt0;
	if (bFloorFrame) { Fs = OnFloor(F0).GetSafeNormal(); Rs = FVector::CrossProduct(N, Fs).GetSafeNormal(); }
	const FVector V3 = bFloorFrame ? OnFloor(FVector(Velocity.X, Velocity.Y, 0.f)) : FVector(Velocity.X, Velocity.Y, Velocity.Z);
	CarLast.Th = CarTh; CarLast.Br = CarBr; CarLast.St = CarSt; CarLast.Hb = bCarHb; CarLast.Dt = Dt;
	CarLast.GL = float(FVector::DotProduct(Gp, Fs)); CarLast.GT = float(FVector::DotProduct(Gp, Rs));
	CarLast.SlopeDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(float(N.Z), -1.f, 1.f)));
	Car.YawDeg = Yaw0;
	Car.VL = float(FVector::DotProduct(V3, Fs) / 100.0);
	Car.VT = float(FVector::DotProduct(V3, Rs) / 100.0);
	// 2B1: what this step starts from (logged: walls, landings and kerbs rewrite Velocity between two steps), the environment
	CarVL0 = Car.VL; CarVT0 = Car.VT; CarYR0 = Car.YawRate;
	CarLast.Water = CarWater; CarLast.Scrape = CarScrape;
	if (CurrentFloor.IsWalkableFloor()) CarFloorN = N;
	Car.Step(CarTh, CarBr, CarSt, bCarHb, Dt, CarLast.GL, CarLast.GT, CarLast.SlopeDeg, CarRadius, CarSpinSign, CarWater, CarScrape);
	const FRotator Rot1(0.f, Car.YawDeg, 0.f);
	const FRotationMatrix R1(Rot1);
	if (bFloorFrame)
	{
		// (the new heading's axes on the same floor; the walking move takes the horizontal part and lays it on the floor again)
		const FVector Fs1 = OnFloor(R1.GetUnitAxis(EAxis::X)).GetSafeNormal(), Rs1 = FVector::CrossProduct(N, Fs1).GetSafeNormal();
		const FVector W3 = (Fs1 * double(Car.VL) + Rs1 * double(Car.VT)) * 100.0;
		Velocity = FVector(W3.X, W3.Y, Velocity.Z);
	}
	else Velocity = (R1.GetUnitAxis(EAxis::X) * double(Car.VL) + R1.GetUnitAxis(EAxis::Y) * double(Car.VT)) * 100.0 + FVector(0.f, 0.f, Velocity.Z);
	UpdatedComponent->SetWorldRotation(Rot1);
	Velocity0Car = Velocity;   // 2B1: the move's velocity (a box-probe contact's VelIn)
	LongAccel = 0.f; LateralAccel = Car.ALat * 100.f; TurnRateDeg = FMath::RadiansToDegrees(Car.YawRate);
	++CarStep; ++CarStepsFrame; CarDtFrame += Dt;
}

// P44-controls (SPEC v3 1.2, J1 "feel like a normal game"): the velocity turns toward the input at TurnRateDeg(v) (720 deg/s
// at walk speed .. 300 at the run: a 90 deg corner at full run in ~0.3 s, <= 10 % speed loss); a reversal at run speed is a
// pivot (shed to ~45 % in ~0.15 s while turning at PivotRateDeg, then re-accelerate: ~0.6 s in all); from a standstill the
// robot faces-and-goes (StandTurnRateDeg with the acceleration already on); fast acceleration / braking (Accel, Braking).
// Trunk swerves (m4) and the fold / roll speed locks behave as before.
void URJMovement::CalcVelocityNormal(float Dt)
{
	const URJTuning& T = Tu();
	const FVector V(Velocity.X, Velocity.Y, 0.f);
	const float Speed = V.Size();
	FVector Dir = Speed > 1.f ? V / Speed : FVector::ZeroVector;
	const FVector Want = FVector(DesiredDir.X, DesiredDir.Y, 0.f).GetSafeNormal();
	float Target = DesiredSpeed;
	float TurnDeg = 0.f;
	float BrakeRate = T.Braking;
	bCornering = false;
	bPivoting = false;

	if (!Want.IsNearlyZero())
	{
		// from rest / slow the robot turns from its own heading (no instant velocity flip, no facing snap, no wall-slide lock)
		if (Speed < T.PivotSpeed && !HeadingDir.IsNearlyZero()) Dir = HeadingDir;
		if (Dir.IsNearlyZero()) Dir = CharacterOwner ? FVector(CharacterOwner->GetActorForwardVector().X, CharacterOwner->GetActorForwardVector().Y, 0.f).GetSafeNormal() : Want;
		if (Dir.IsNearlyZero()) Dir = Want;
		const float CosA = FMath::Clamp(FVector::DotProduct(Dir, Want), -1.f, 1.f);
		const float Theta = FMath::RadiansToDegrees(FMath::Acos(CosA));
		float SideSign = FVector::CrossProduct(Dir, Want).Z >= 0.f ? 1.f : -1.f;   // UE: +Z cross = turning right
		// reversal at speed: the pivot (never while a fold / roll holds the speed)
		if (!bRunPivot && LockedSpeed < 0.f && Theta > T.PivotEnterDeg && Speed > T.PivotEnterSpeed)
		{
			bRunPivot = true; PivotSign = SideSign; PivotV0 = Speed; PivotT = 0.f; PivotStage = 0;
		}
		float RateDeg;
		if (bRunPivot)
		{
			// P46-repair (critic_controls: the pad reversal was a 0.23 s pirouette at 720 deg/s, speed only down to 9 m/s, the
			// planted foot skidding 1.2-1.4 m): a plant and push. Stage 0 sheds the speed along the old heading (the stance foot
			// holds as on a stop), stage 1 turns at the plant speed, then the normal acceleration pushes off (~0.6 s to the heading)
			PivotT += Dt;
			if (Theta > 90.f) SideSign = PivotSign;            // the same way round through 180 (no flip-flop)
			if (PivotStage == 0)
			{
				RateDeg = T.PivotPlantRateDeg;
				Target = FMath::Min(Target, T.PivotPlantSpeed);
				BrakeRate = FMath::Max(T.Braking, (PivotV0 - T.PivotPlantSpeed) / FMath::Max(T.PivotPlantTime, 0.02f));
				if (Speed <= T.PivotPlantSpeed + 30.f || PivotT > T.PivotPlantTime + 0.15f) PivotStage = 1;
			}
			else
			{
				RateDeg = T.PivotTurnRateDeg;
				if (Theta > T.PivotPushDeg) Target = FMath::Min(Target, T.PivotPlantSpeed);
			}
			if ((PivotStage == 1 && Theta < 15.f) || PivotT > 1.2f) bRunPivot = false;
			bPivoting = true;
		}
		else if (Speed < T.PivotSpeed) RateDeg = T.StandTurnRateDeg;   // face-and-go
		else
		{
			const float A = FMath::Clamp((Speed - T.WalkSpeed) / FMath::Max(T.RunSpeed - T.WalkSpeed, 1.f), 0.f, 1.f);
			RateDeg = FMath::Lerp(T.TurnRateWalkDeg, T.TurnRateRunDeg, A);
			// corners 60-135 deg: a small dip of the target speed, <= CornerLossMax
			if (Theta > 60.f) Target = FMath::Min(Target, DesiredSpeed * (1.f - T.CornerLossMax * FMath::Clamp((Theta - 60.f) / 75.f, 0.f, 1.f)));
			bCornering = Theta > 60.f;
		}
		// m4: a trunk deflection swerves back onto the input; a trunk pocket holds the step out for a moment
		if (bTrunkSwerve && GetWorld())
		{
			const double Now = GetWorld()->GetTimeSeconds();
			if (Now >= TrunkGraceUntil || (Now >= TrunkGraceUntil - T.TrunkGraceTime + 0.3 && Theta < T.CornerExitDeg)) bTrunkSwerve = false;
		}
		if (bTrunkSwerve && !bRunPivot) RateDeg = FMath::Max(RateDeg, T.TrunkRecoverRateDeg);
		if (bTrunkSwerve && GetWorld() && GetWorld()->GetTimeSeconds() < TrunkHoldUntil) RateDeg = 0.f;
		const float MaxTurnDeg = RateDeg * Dt * SteerScale;
		TurnDeg = FMath::Min(Theta, MaxTurnDeg) * SideSign;
		Dir = Dir.RotateAngleAxis(TurnDeg, FVector::UpVector);
		HeadingDir = Dir;
	}
	else
	{
		bRunPivot = false;
		if (Dir.IsNearlyZero()) Target = 0.f;
	}
	if (Want.IsNearlyZero() && Speed >= T.PivotSpeed) HeadingDir = Dir;

	float NewSpeed = Speed;
	if (LockedSpeed >= 0.f) NewSpeed = LockedSpeed;
	else if (Speed < Target) NewSpeed = FMath::Min(Target, Speed + T.Accel * Dt);
	else if (!bZeroBraking)
	{
		// the last part of a stop is softer (StopSoftBraking below StopSoftSpeed): no slam stop from a walk
		if (!bRunPivot && Speed <= T.StopSoftSpeed) BrakeRate = FMath::Min(BrakeRate, T.StopSoftBraking);
		NewSpeed = FMath::Max(Target, Speed - BrakeRate * Dt);
	}
	LongAccel = (NewSpeed - Speed) / Dt;
	TurnRateDeg = TurnDeg / Dt;
	LateralAccel = FMath::DegreesToRadians(TurnRateDeg) * NewSpeed;
	TurnHeldT = FMath::Abs(TurnRateDeg) > 20.f ? TurnHeldT + Dt : 0.f;
	Velocity = Dir * NewSpeed + FVector(0.f, 0.f, Velocity.Z);
}

// ------------------------------------------------------------------------------------------------ falling
float URJMovement::GroundDistance(float Max, FVector* OutPoint, FVector* OutNormal) const
{
	if (!UpdatedComponent) return Max;
	const UCapsuleComponent* Cap = CharacterOwner ? CharacterOwner->GetCapsuleComponent() : nullptr;
	const float HalfH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 0.f;
	const FVector Start = UpdatedComponent->GetComponentLocation();
	FHitResult H;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJGround), false, CharacterOwner);
	if (GetWorld()->LineTraceSingleByChannel(H, Start, Start - FVector(0.f, 0.f, Max + HalfH), RJ_ECC_GROUND, Q))
	{
		if (OutPoint) *OutPoint = H.ImpactPoint;
		if (OutNormal) *OutNormal = H.ImpactNormal;
		return H.Distance - HalfH;
	}
	return Max;
}

bool URJMovement::TryEarlyTouchdown(float Dt, int32 Iterations)
{
	// SPEC 2.5 / B1: touch down on the exact sub-frame crossing of the predicted touchdown (capsule sweep along the arc),
	// LandLead cm early so the visible centroid is continuous across the air->ground boundary.
	if (LandLead <= 1.f || Velocity.Z >= 0.f) return false;
	const FVector Grav(0.f, 0.f, GetGravityZ() * FallGravityScale);
	const FVector Delta = Velocity * Dt + 0.5f * Grav * Dt * Dt;
	const FVector Lead(0.f, 0.f, -LandLead);
	FHitResult H;
	const FVector Start = UpdatedComponent->GetComponentLocation();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJLandLead), false, CharacterOwner);
	FCollisionResponseParams RP; InitCollisionParams(Q, RP);
	const FCollisionShape Shape = UpdatedPrimitive->GetCollisionShape(-0.5f);
	if (!GetWorld()->SweepSingleByChannel(H, Start + Lead, Start + Lead + Delta, UpdatedComponent->GetComponentQuat(), UpdatedPrimitive->GetCollisionObjectType(), Shape, Q, RP))
		return false;
	if (!IsWalkable(H) || H.bStartPenetrating) return false;
	const float F = H.Time;
	// move to the crossing point, then down by the lead onto the ground
	FHitResult M;
	SafeMoveUpdatedComponent(Delta * F, UpdatedComponent->GetComponentQuat(), true, M);
	Velocity += Grav * Dt * F;
	LastImpactVelocity = Velocity;
	FHitResult Down;
	const float Z0 = UpdatedComponent->GetComponentLocation().Z;
	SafeMoveUpdatedComponent(Lead * 1.05f, UpdatedComponent->GetComponentQuat(), true, Down);
	LastLeadDrop = Z0 - UpdatedComponent->GetComponentLocation().Z;
	if (!Down.IsValidBlockingHit()) Down = H;
	LastLandOvershoot = Dt * (1.f - F);
	bLandedThisFrame = true;
	ProcessLanded(Down, Dt * (1.f - F), Iterations);
	return true;
}

void URJMovement::PhysFalling(float Dt, int32 Iterations)
{
	if (Dt < MIN_TICK_TIME) return;
	if (bCarDrive)
	{
		// Lambo 2B1 (SPEC_LAMBO 3.2): off a ramp or an edge the car falls with its full velocity, gravity only, no steering; walls
		// in the air go through the same 3.9 table (the box probe and the capsule)
		GravityScale = 1.f;
		if (bCarCrash)
		{
			// Lambo 2B2 (A17): after the crash launch the body flies with gravity and the jet's crash air drag only (a = -k |v| v,
			// k = g / CrashDragTerminal^2, P47's bCrashDrag law; no horizontal brake)
			const URJTuning& T = Tu();
			const float K = 980.f / FMath::Square(FMath::Max(T.CrashDragTerminal, 100.f));
			const float S = Velocity.Size();
			Velocity -= Velocity * FMath::Min(K * S * Dt, 0.5f);
		}
		const FVector From = UpdatedComponent->GetComponentLocation();
		CarHitNow = FCarContact();
		LastImpactVelocity = Velocity;
		Velocity0Car = Velocity;
		LastLeadDrop = 0.f;
		Super::PhysFalling(Dt, Iterations);
		if (MovementMode == MOVE_Falling)
		{
			CarProbeMove(From, true);
			if (CarHitNow.bHit) CarWallResponse(CarHitNow, Dt);
		}
		return;
	}
	const URJTuning& T = Tu();
	GravityScale = FallGravityScale;
	if (!FallSteer.IsNearlyZero())
	{
		const FVector Vh0(Velocity.X, Velocity.Y, 0.f);
		const float S0 = Vh0.Size();
		FVector A(FallSteer.X, FallSteer.Y, 0.f);
		// P40: after an unfold the air steering only turns the path (the part of the input across it); the horizontal speed
		// is held from the press to the roll
		if (bSteerKeepsSpeed && S0 > 100.f) A -= (A | (Vh0 / S0)) * (Vh0 / S0);
		Velocity += A * Dt;
		if (bSteerKeepsSpeed && S0 > 100.f)
		{
			const FVector Vh1(Velocity.X, Velocity.Y, 0.f);
			if (Vh1.Size() > 1.f) { const FVector Vn = Vh1.GetSafeNormal() * S0; Velocity.X = Vn.X; Velocity.Y = Vn.Y; }
		}
	}
	if (bCrashDrag)
	{
		// P47-crash: the spread body after a crash bounce: a = -k |v| v - c v_h (k = g / terminal^2), integrated per step
		const float K = 980.f / FMath::Square(FMath::Max(T.CrashDragTerminal, 100.f));
		const float S = Velocity.Size();
		Velocity -= Velocity * FMath::Min(K * S * Dt, 0.5f);
		const float Hk = FMath::Exp(-FMath::Max(T.CrashDragH, 0.f) * Dt);
		Velocity.X *= Hk; Velocity.Y *= Hk;
	}
	else if (bFallDrag)
	{
		// P40: no horizontal air drag (gravity only): the quadratic drag acts on the vertical speed alone (terminal ~45 m/s)
		const float K = 980.f / FMath::Square(FMath::Max(T.TerminalSpeed, 100.f));
		const float Vz = Velocity.Z;
		Velocity.Z -= Vz * FMath::Min(K * FMath::Abs(Vz) * Dt, 0.5f);
	}
	LastLeadDrop = 0.f;
	if (TryEarlyTouchdown(Dt, Iterations)) return;
	LastImpactVelocity = Velocity;
	bAirWallPending = false;
	Super::PhysFalling(Dt, Iterations);
	if (bAirWallPending)
	{
		// m2 brief 1: an airborne wall hit reflects the velocity (restitution along the normal, most of the tangential part
		// kept) instead of the engine's slide, which kills the normal speed and leaves the robot sliding down the wall face
		bAirWallPending = false;
		if (MovementMode == MOVE_Falling)
		{
			const FVector N = AirWallNormal;
			const float Vn = FVector::DotProduct(AirWallVelIn, N);
			if (Vn < -100.f)
			{
				const FVector Vt = AirWallVelIn - Vn * N;
				const FVector VtH(Vt.X, Vt.Y, 0.f);
				FVector NewV = VtH * T.WallTangentKeep - Vn * N * T.WallRestitution;
				NewV.Z = FMath::Min(Velocity.Z, AirWallVelIn.Z) + FMath::Max(-Vn * N.Z * T.WallRestitution, 0.f);
				Velocity = NewV;
				AirWallImpactSpeed = -Vn;
				bAirWallHit = true;
			}
		}
	}
}

void URJMovement::PhysWalking(float Dt, int32 Iterations)
{
	if (bCarDrive) { PhysWalkingCar(Dt, Iterations); return; }   // Lambo 2B1 (never set for the jet / robot)
	bGroundWallPending = false;
	Super::PhysWalking(Dt, Iterations);
	if (!bGroundWallPending) return;
	bGroundWallPending = false;
	if (MovementMode != MOVE_Walking) return;
	if (!bWallBounce)
	{
		GroundWallImpactSpeed = -FVector::DotProduct(FVector(GroundWallVelIn.X, GroundWallVelIn.Y, 0.f), GroundWallNormal);
		bGroundWallHit = GroundWallImpactSpeed > 50.f;
		return;
	}
	// m3 brief 2: the engine's slide leaves the robot dead against the wall (head-on) and the next frames press it into the
	// wall again. Bounce at GroundWallRestitution on hard hits, keep the tangential speed (grazes keep ~all of it).
	const URJTuning& T = Tu();
	const FVector N = GroundWallNormal;
	const FVector Vin(GroundWallVelIn.X, GroundWallVelIn.Y, 0.f);
	const float Vn = FVector::DotProduct(Vin, N);
	if (Vn > -50.f) return;
	const float Into = -Vn;
	const FVector Vt = Vin - Vn * N;
	if (bGroundWallTrunk)
	{
		// stuck between trunks (a 4th trunk hit within 0.25 s of the last: the step out is blocked too): the plain wall
		// response from here (bounce + stagger, the player turns away), never pressing on at a made-up speed
		const double HitT = GetWorld()->GetTimeSeconds();
		TrunkHitsRecent = (HitT - LastTrunkHitT < 0.25) ? TrunkHitsRecent + 1 : 1;
		LastTrunkHitT = HitT;
		if (TrunkHitsRecent >= 4) { bGroundWallTrunk = false; bTrunkSwerve = false; }
	}
	if (bGroundWallTrunk)
	{
		// m4 brief 3: a trunk is round and thin: the robot slides around it (speed kept along the tangent), a little push off the
		// bark so the next frame does not catch it again. The side: the player's input first (the way it leans past the trunk),
		// then the contact's own tangent (a graze)
		const FVector Tn = FVector::CrossProduct(FVector::UpVector, N).GetSafeNormal();
		const FVector Want = !InputDir.IsNearlyZero() ? FVector(InputDir.X, InputDir.Y, 0.f) : FVector(DesiredDir.X, DesiredDir.Y, 0.f);
		float Score = 0.5f * FVector::DotProduct(Vin.GetSafeNormal(), Tn) + FVector::DotProduct(Want.GetSafeNormal(), Tn);
		// another trunk during the swerve (two trunks closer than the capsule): keep going round the same way (left / right of
		// the input), never back and forth between them
		const FVector Ref = !Want.IsNearlyZero() ? Want.GetSafeNormal() : Vin.GetSafeNormal();
		if (bTrunkSwerve && TrunkSwerveSign != 0.f) Score = FVector::CrossProduct(Ref, Tn).Z * TrunkSwerveSign >= 0.f ? 1.f : -1.f;
		FVector Side = Score >= 0.f ? Tn : -Tn;
		// a pocket (a second trunk within 0.25 s: two trunks closer than the capsule, each tangent leads into the other): step
		// out of it sideways, the same way across the input (never back and forth between them), at >= 5 m/s, and turn back
		// onto the input after TrunkPocketHold s of that step (room to clear the pair)
		const double Now = GetWorld()->GetTimeSeconds();
		const bool bPocket = TrunkHitsRecent >= 2 && TrunkSwerveSign != 0.f;
		if (bPocket)
		{
			const FVector Out = (N + LastTrunkN).GetSafeNormal2D();
			const FVector Across = FVector::CrossProduct(FVector::UpVector, Ref) * TrunkSwerveSign;
			FVector P = Across + 0.25f * Out;
			P -= FMath::Min(FVector::DotProduct(P, N), 0.f) * N;
			if (P.Normalize()) Side = P;
		}
		LastTrunkN = N;
		TrunkSwerveSign = FVector::CrossProduct(Ref, Side).Z >= 0.f ? 1.f : -1.f;
		const float Keep = FMath::Lerp(1.f, T.TrunkSlideKeep, FMath::Clamp(Into / FMath::Max(Vin.Size(), 1.f), 0.f, 1.f));
		Velocity = Side * (bPocket ? FMath::Max(Vin.Size() * Keep, 500.f) : Vin.Size() * Keep) + N * 60.f + FVector(0.f, 0.f, Velocity.Z);
		HeadingDir = Side;
		bTrunkSwerve = true;
		TrunkHoldUntil = bPocket ? Now + T.TrunkPocketHold : -1.0;
		TrunkGraceUntil = Now + T.TrunkGraceTime;
		GroundWallImpactSpeed = Into;
		bGroundWallHit = true;
		return;
	}
	const float Hard = FMath::Clamp(Into / FMath::Max(T.GroundWallStaggerSpeed, 1.f), 0.f, 1.f);
	const float Keep = 1.f - (1.f - T.GroundWallTangentKeep) * Hard;
	const float Rest = Into >= T.GroundWallStaggerSpeed ? T.GroundWallRestitution : 0.f;
	Velocity = Vt * Keep + N * (Into * Rest) + FVector(0.f, 0.f, Velocity.Z);
	GroundWallImpactSpeed = Into;
	bGroundWallHit = true;
}

bool URJMovement::IsTrunk(const FHitResult& Hit)
{
	const UPrimitiveComponent* C = Hit.GetComponent();
	return C && C->GetCollisionProfileName().ToString().Contains(TEXT("Trunk"));
}

void URJMovement::HandleImpact(const FHitResult& Hit, float TimeSlice, const FVector& MoveDelta)
{
	Super::HandleImpact(Hit, TimeSlice, MoveDelta);
	if (bCarDrive)
	{
		// Lambo 2B1: the capsule's own blocking hit on a wall-like surface (not a walkable floor, not a step it climbed) is the car's
		// contact this frame unless one came first; the wall table runs after the move (PhysWalkingCar / PhysFalling)
		const FVector N = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, Hit.Normal);
		FVector Nh(N.X, N.Y, 0.f);
		if (!CarHitNow.bHit && Hit.bBlockingHit && FMath::Abs(N.Z) < 0.7f && !IsWalkable(Hit) && Nh.Normalize()
			&& FVector::DotProduct(FVector(Velocity.X, Velocity.Y, 0.f), Nh) < -1.f)
		{
			CarHitNow.bHit = true; CarHitNow.bProbe = false; CarHitNow.bAir = MovementMode == MOVE_Falling;
			CarHitNow.N = Nh; CarHitNow.Point = Hit.ImpactPoint; CarHitNow.VelIn = Velocity; CarHitNow.Time = Hit.Time;
			CarHitNow.bTrunk = IsTrunk(Hit); CarHitNow.bPawn = Hit.GetActor() && Hit.GetActor()->IsA<ARJCharacter>();
			CarHitNow.Profile = Hit.GetComponent() ? Hit.GetComponent()->GetCollisionProfileName() : NAME_None; CarHitNow.Actor = Hit.GetActor();
		}
		return;
	}
	if (MovementMode == MOVE_Walking && !bGroundWallPending && Hit.bBlockingHit && !bGroundWallHit)
	{
		// a wall-like surface met while walking (not a walkable slope, not a step the move climbs)
		const FVector N = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, Hit.Normal);
		FVector Nh(N.X, N.Y, 0.f);
		if (FMath::Abs(N.Z) < 0.5f && !IsWalkable(Hit) && Nh.Normalize() && FVector::DotProduct(FVector(Velocity.X, Velocity.Y, 0.f), Nh) < -50.f)
		{
			bGroundWallPending = true;
			bGroundWallTrunk = IsTrunk(Hit);
			GroundWallNormal = Nh;
			GroundWallPoint = Hit.ImpactPoint;
			GroundWallVelIn = Velocity;
		}
		return;
	}
	// airborne robot hitting a wall-like surface (not a floor it can land on, not a ceiling): remember the pre-impact velocity
	if (MovementMode != MOVE_Falling || bAirWallPending || !Hit.bBlockingHit) return;
	const FVector N = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, Hit.Normal);
	if (N.Z > 0.5f || N.Z < -0.5f || IsWalkable(Hit)) return;
	FVector Nh(N.X, N.Y, 0.f);
	if (!Nh.Normalize()) return;
	if (FVector::DotProduct(Velocity, Nh) > -100.f) return;
	bAirWallPending = true;
	AirWallNormal = Nh;
	AirWallPoint = Hit.ImpactPoint;
	AirWallVelIn = Velocity;
}

void URJMovement::ProcessLanded(const FHitResult& Hit, float RemainingTime, int32 Iterations)
{
	LastLandOvershoot = RemainingTime;
	bLandedThisFrame = true;
	if (LastImpactVelocity.IsNearlyZero()) LastImpactVelocity = Velocity;
	Super::ProcessLanded(Hit, RemainingTime, Iterations);
}

// ------------------------------------------------------------------------------------------------ car contacts (Lambo 2B1)
// SPEC_LAMBO 3.2 / 3.9. The car's capsule (r = half the track, at the car centre) steps up kerbs <= MaxStepHeight and follows the
// floor; the body beyond it (nose, tail, flanks) is covered by an oriented box swept with each move (3.2's equal alternative to
// the four corner spheres) on the RJCar channel. One contact per frame (the box's first hit, else the capsule's) goes through the
// 3.9 wall table: slide (vn < 3 m/s, or a tree trunk: a scrape by design), deflect (V' = V - (1 + e)(V.n) n, tangential loss
// 0.3 (1 + e) vn, a yaw kick from the contact offset), crash (vn >= 25 m/s and alpha >= 25 deg: the jet's BeginCrash is 2B2; until
// then the deflect's numbers stop the car along the normal and the contact is logged as kind 2).
// (the 3.9 table's constants: moved up for the crease's crash row, 2B repair 2)

void URJMovement::PhysWalkingCar(float Dt, int32 Iterations)
{
	if (bCarDropPending)
	{
		// 2B2 (A7): the drop crash the landing found: launched now (ProcessLanded set Walking after the pawn's Landed)
		bCarDropPending = false;
		Velocity = CarCrashIn.VelOut;   // (entering Walking zeroed vz)
		SetMovementMode(MOVE_Falling);
		StartNewPhysics(Dt, Iterations);
		return;
	}
	const FVector From = UpdatedComponent->GetComponentLocation();
	CarHitNow = FCarContact();
	Velocity0Car = Velocity;
	bGroundWallPending = false;
	bCarCreaseCrash = false;
	Super::PhysWalking(Dt, Iterations);
	bGroundWallPending = false;
	if (bCarCreaseCrash && MovementMode == MOVE_Walking)
	{
		// 2B repair 2 (D52): the crease into a <= 60 deg slope at the 3.9 crash row: the crash launch off the slope's normal, logged as
		// a kind-2 contact (as the wall table's crash)
		bCarCreaseCrash = false;
		const FVector V3 = CarCreaseCrashV, N3 = CarCreaseCrashN;
		const float Sp = float(V3.Size()) / 100.f, Vn = -float(FVector::DotProduct(V3, N3)) / 100.f;
		FCarContact C; C.bHit = true; C.N3 = N3; C.N = FVector(N3.X, N3.Y, 0.f).GetSafeNormal(); C.VelIn = V3;
		C.Point = UpdatedComponent->GetComponentLocation() - FVector(0.f, 0.f, CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		C.Profile = CurrentFloor.HitResult.GetComponent() ? CurrentFloor.HitResult.GetComponent()->GetCollisionProfileName() : NAME_None;
		CarCrashLaunch(N3, C.Point, V3, false);
		SetMovementMode(MOVE_Falling);
		CarContact = C; bCarContactNew = true;
		CarContactKind = 2; CarContactVn = Vn; CarContactAlpha = Sp > 0.01f ? FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Vn / Sp, -1.f, 1.f))) : 0.f;
		CarYawKick = 0.f; CarContactLoss = Sp - FVector(Velocity.X, Velocity.Y, 0.f).Size() / 100.f;
		CarRestMoved = CarRestWant = 0.f; CarIntoDeg = 0.f;
		return;
	}
	if (MovementMode != MOVE_Walking) return;   // walked off an edge: PhysFalling probed and answered the rest of the frame
	// 2B repair 3 (recheck_2b2 coverage: a crest at speed): over a crest the floor falls away from the velocity laid on the last
	// floor (CarVelN). The wheels follow it only while the body's rise off the new floor stays within the springs' droop: the
	// velocity away from the new floor v_off = V3.n' rises v_off^2 / (2 g n'z) under gravity's part along n', so the car stays down
	// for v_off <= sqrt(2 g n'z s) with s = the 3.1 travel (12 cm: 1.53 m/s onto a level top) and takes off above it: the walking
	// move's snap down onto the new floor is undone (the capsule back on the old plane's line through the move) and the flight
	// starts with the full velocity on the old plane (the take-off law); logged car_crest:<v_off>:<limit>:<deg>:<lift cm>:<took off>
	if (CurrentFloor.IsWalkableFloor() && !CarVelN.IsNearlyZero() && CarVelN.Z > 0.1f && !bCarCrash && !CurrentFloor.HitResult.ImpactNormal.IsNearlyZero())
	{
		const FVector N1 = CurrentFloor.HitResult.ImpactNormal.GetSafeNormal(), N0 = CarVelN;
		if (FVector::DotProduct(N0, N1) < 1.f - 1e-6f)
		{
			const FVector Vh(Velocity0Car.X, Velocity0Car.Y, 0.f);
			const FVector V3(Vh.X, Vh.Y, -(Vh.X * N0.X + Vh.Y * N0.Y) / N0.Z);
			const float VOff = float(FVector::DotProduct(V3, N1));   // cm/s away from the new floor
			const float Lim = FMath::Sqrt(2.f * FRJCarModel::G * 100.f * FMath::Max(float(N1.Z), 0.f) * CarCrestDroop);
			if (VOff > 1.f)
			{
				bCarCrestNew = true; CarCrestVoff = VOff / 100.f; CarCrestLim = Lim / 100.f; CarCrestLift = 0.f; bCarCrestTook = false;
				CarCrestDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(float(FVector::DotProduct(N0, N1)), -1.f, 1.f)));
				if (VOff > Lim)
				{
					const FVector Loc = UpdatedComponent->GetComponentLocation();
					const FVector D(Loc.X - From.X, Loc.Y - From.Y, 0.f);
					const float Want = float(From.Z - (D.X * N0.X + D.Y * N0.Y) / N0.Z - Loc.Z);   // the snap below the old plane's line
					if (Want > 0.f)
					{
						const float Up = SweepVertical(FMath::Min(Want, 100.f));
						CarStepDz += Up;
						if (ARJCarCharacter* Cc = Cast<ARJCarCharacter>(CharacterOwner)) Cc->AbsorbStep(Up);
						CarCrestLift = Up;
					}
					bCarCrestTook = true;
					CarFloorN = N0;   // (the take-off lays the velocity on the old plane: OnMovementModeChanged)
					Velocity = FVector(Vh.X, Vh.Y, 0.f);
					SetMovementMode(MOVE_Falling);
					return;
				}
			}
		}
	}
	if (CurrentFloor.IsWalkableFloor() && !CurrentFloor.HitResult.ImpactNormal.IsNearlyZero()) CarFloorN = CurrentFloor.HitResult.ImpactNormal.GetSafeNormal();
	CarProbeMove(From, false);
	if (CarHitNow.bHit) CarWallResponse(CarHitNow, Dt);
}

bool URJMovement::CarProbe(const FVector& From, const FVector& To, FHitResult& Out) const
{
	if (!UpdatedComponent || !CharacterOwner) return false;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarProbe), false, CharacterOwner);
	FCollisionResponseParams RP; InitCollisionParams(Q, RP);
	// (2B repair 3, D54: the rammed enemy is no longer ignored: a second touch is another ram, the bodies never overlap)
	const UCapsuleComponent* Cap = CharacterOwner->GetCapsuleComponent();
	const float Half = Cap ? Cap->GetScaledCapsuleHalfHeight() : 87.f;
	const FVector Off(0.f, 0.f, CarBoxZ - Half);
	const FQuat Rot = FRotator(0.f, UpdatedComponent->GetComponentRotation().Yaw, 0.f).Quaternion() * CarBoxTilt;
	const FVector D = To - From;
	// the first blocking hit that is a wall for the car: a walkable face (a ramp the tilted box meets at a crease) and a face the
	// move runs along or away from are skipped (that component ignored, the sweep repeated; at most 4 times)
	for (int32 k = 0; k < 4; ++k)
	{
		FHitResult H;
		if (!GetWorld()->SweepSingleByChannel(H, From + Off, To + Off, Rot, RJ_ECC_CAR, FCollisionShape::MakeBox(CarBoxHalf), Q, RP)) return false;
		// (the sweep's own contact normal: on a box edge the hit object's ImpactNormal can be the TOP face's, which read as a floor
		// and let a 35 cm kerb under the box, l2b1s2)
		const FVector N = H.Normal.GetSafeNormal();
		const bool bFloor = N.Z >= GetWalkableFloorZ();
		const bool bAlong = !H.bStartPenetrating && FVector::DotProduct(D, FVector(N.X, N.Y, 0.f).GetSafeNormal()) > -0.5f;
		// 2B repair 3 (the crest test): on a tilted floor the LEVEL box reaches below the floor's plane (its front-bottom 87 cm under
		// a 20 deg ramp's line 2.4 m ahead); the real body is tilted with the floor and lies above that plane, so a contact more than
		// 3 cm under the floor plane through the capsule's ground contact (centre - r n at the hit) is no wall for it (the plateau's
		// end face under a crest read as a wall at the crest: a scrape loop, r3s1)
		bool bUnder = false;
		if (MovementMode == MOVE_Walking && CarFloorN.Z > 0.1f && CarFloorN.Z < 0.99939f && Cap)
		{
			const FVector Nf = CarFloorN.GetSafeNormal();
			const FVector Pc = (H.Location - Off) - Nf * Cap->GetScaledCapsuleRadius();
			bUnder = FVector::DotProduct(H.ImpactPoint - Pc, Nf) < -3.f;
		}
		// 2B repair 3 (lead D54, the crease crash row): a walkable face the BODY meets at the 3.9 crash row (v_n = v_h.n_h sin a >= 25
		// m/s at alpha >= 25 deg, the crease law's numbers for a move on level ground) is the crash contact at the body's front, not
		// a floor to skip: the crease only saw it when the capsule's centre reached the face, 2.4 m of body inside it (r3s1)
		bool bCrashFace = false;
		if (bFloor && N.Z < 0.99939f && !H.bStartPenetrating && !bCarCrash)
		{
			const FVector Vh(Velocity0Car.X, Velocity0Car.Y, 0.f);
			const FVector Nh = FVector(N.X, N.Y, 0.f).GetSafeNormal();
			const float Sp = float(Vh.Size()) / 100.f;
			const float Vn = -float(FVector::DotProduct(Vh, Nh)) / 100.f * FMath::Sqrt(FMath::Max(1.f - float(N.Z * N.Z), 0.f));
			const float Al = Sp > 0.01f ? FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Vn / Sp, -1.f, 1.f))) : 0.f;
			bCrashFace = Vn >= CarCrashVn && Al >= CarCrashAlphaDeg;
		}
		if ((!bFloor || bCrashFace) && !bAlong && !bUnder) { Out = H; return true; }
		static int32 GProbeSkipLog = 0;   // 2B1 diagnostics: the first skipped hits of a run
		if (GProbeSkipLog < 40)
		{
			++GProbeSkipLog;
			UE_LOG(LogRJ, Display, TEXT("car probe skip: %s n %s impactN %s start %d depth %.2f time %.3f floor %d along %d at %s"), *GetNameSafe(H.GetComponent()),
				*N.ToCompactString(), *H.ImpactNormal.ToCompactString(), H.bStartPenetrating ? 1 : 0, H.PenetrationDepth, H.Time, bFloor ? 1 : 0, bAlong ? 1 : 0, *H.ImpactPoint.ToCompactString());
		}
		if (!H.GetComponent()) return false;
		Q.AddIgnoredComponent(H.GetComponent());
	}
	return false;
}

void URJMovement::CarProbeMove(const FVector& From, bool bAir)
{
	const FVector To = UpdatedComponent->GetComponentLocation();
	FHitResult H;
	if (!CarProbe(From, To, H)) return;
	FVector N = H.Normal.GetSafeNormal();
	FVector Nh(N.X, N.Y, 0.f);
	if (!Nh.Normalize()) return;
	const FVector VelIn = CarHitNow.bHit ? CarHitNow.VelIn : Velocity0Car;
	float Rest = 0.f;
	if (H.bStartPenetrating)
	{
		// Lambo finish (transforms; car_enemies rule 8): a CHARACTER the body box starts inside (the car appeared over an enemy at a
		// fold's switch: the box pushed the car 44 cm forward in one frame) is no wall to climb out of: moving away from it, no contact
		// (the car leaves it within a few frames); moving into it, the contact below stays a ram (the response throws the character)
		// without the push-out
		const bool bPawnStart = H.GetActor() && H.GetActor()->IsA<ARJCharacter>();
		if (bPawnStart && FVector::DotProduct(FVector(Velocity.X, Velocity.Y, 0.f), Nh) >= 0.f) return;
		// already inside (a spawn or a turn swung the box into it): out along the horizontal normal by the depth + 1 cm
		FHitResult Hm;
		if (!bPawnStart) SafeMoveUpdatedComponent(Nh * (H.PenetrationDepth + 1.f), UpdatedComponent->GetComponentQuat(), true, Hm);
	}
	else
	{
		// the capsule went on through: back along this move to the box's first touch (its own path is free there), 1 cm short
		const FVector D = To - From;
		const float Len = D.Size();
		const float Tb = FMath::Clamp(H.Time - 1.f / FMath::Max(Len, 1.f), 0.f, 1.f);
		UpdatedComponent->SetWorldLocation(From + D * Tb, false, nullptr, ETeleportType::None);
		Rest = 1.f - Tb;   // 2B repair: the wall response spends it along the surface in this frame (critic_2b_drive 3)
	}
	CarHitNow.Rest = Rest;
	CarHitNow.N3 = N;
	CarHitNow.bHit = true; CarHitNow.bProbe = true; CarHitNow.bAir = bAir;
	CarHitNow.N = Nh; CarHitNow.Point = H.ImpactPoint; CarHitNow.VelIn = VelIn; CarHitNow.Time = H.Time;
	CarHitNow.bTrunk = IsTrunk(H); CarHitNow.bPawn = H.GetActor() && H.GetActor()->IsA<ARJCharacter>();
	CarHitNow.Profile = H.GetComponent() ? H.GetComponent()->GetCollisionProfileName() : NAME_None; CarHitNow.Actor = H.GetActor();
}

void URJMovement::CarWallResponse(const FCarContact& C, float Dt)
{
	const FVector N = C.N;
	const FVector Vh(C.VelIn.X, C.VelIn.Y, 0.f);
	const float Vz = Velocity.Z;
	const float Spd = Vh.Size() / 100.f;
	const float VnH = -FVector::DotProduct(Vh, N) / 100.f;   // m/s into the surface (horizontal)
	// 2B repair (check_2b 1): a non-walkable SLOPE (the probe's 3D normal tilted up by more than ~3 deg) is classified by the true
	// vn = -V.n3 = VnH x |n3_h| (a vertical wall: |n3_h| = 1, the numbers as before)
	const float Tilt = (C.N3.Z > 0.05f) ? FMath::Sqrt(FMath::Max(1.f - float(C.N3.Z * C.N3.Z), 0.f)) : 1.f;
	const float Vn = VnH * Tilt;
	const float Alpha = Spd > 0.01f ? FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Vn / Spd, -1.f, 1.f))) : 0.f;
	CarRestMoved = CarRestWant = 0.f; CarIntoDeg = 0.f;
	auto Settle = [&](int32 K, float LossMs, float KickV)
	{
		FHitResult Hm;
		// a hair off the surface (2B repair: a 1.5 cm skin after a slide / deflect, so the next frame does not touch again)
		SafeMoveUpdatedComponent(N * ((K == 0 || K == 1) ? 1.5f : 0.5f), UpdatedComponent->GetComponentQuat(), true, Hm);
		CarContact = C; bCarContactNew = true;
		CarContactKind = K; CarContactVn = Vn; CarContactAlpha = Alpha; CarYawKick = KickV; CarContactLoss = LossMs;
	};
	if (bCarCrash)
	{
		// 2B2: a contact during the crash (flight, tumble, slide): the jet's impact law again (restitution CrashBounceA |v_n|^P,
		// Coulomb friction on the 3D tangential part), no new launch, no yaw kick (kind 3)
		const URJTuning& T = Tu();
		const FVector V3 = C.VelIn;
		const float Vn3 = FVector::DotProduct(V3, N);
		FVector Out3 = V3;
		if (Vn3 < -1.f)
		{
			const FVector Vt = V3 - Vn3 * N;
			const float VnIn = -Vn3;
			const float Bounce = T.CrashBounceA * FMath::Pow(VnIn / 100.f, T.CrashBounceP) * 100.f;
			const float E = Bounce / VnIn;
			const float DVt = FMath::Min(float(Vt.Size()), T.CrashFrictionMu * (1.f + E) * VnIn);
			Out3 = N * Bounce + Vt - Vt.GetSafeNormal() * DVt;
		}
		if (MovementMode == MOVE_Walking) Out3.Z = Vz;
		Velocity = Out3;
		Settle(3, Spd - FVector(Out3.X, Out3.Y, 0.f).Size() / 100.f, 0.f);
		return;
	}
	// 2B2 (3.2 / A4): a hit on a character is classified FIRST: a ram at >= RamMinSpeed knocks it down (the pawn calls
	// BeginKnockdown on its next tick) and costs RamLossAt(v) of the speed, direction kept; above RamWallSpeed the same hit ALSO
	// goes through the table below on the enemy capsule's normal: only the LARGER loss, on the deflected direction; a crash
	// replaces both. The enemy is ignored by the car's moves for 1 s (it slides away on its back)
	const bool bRam = bCarRam && C.bPawn && C.Actor.IsValid() && Spd * 100.f >= RamMinSpeed && RamLossHi > 0.f;
	if (bRam)
	{
		// 2B repair 3 (lead D54): a ram NEVER crashes the car and never goes through the 3.9 table (static walls and big props do): the
		// car loses f x v_n on the normal component only, f = min(RamLossAt(v), RamLossCap) (the A4 table capped at 30 %), the part
		// along the enemy is kept; the enemy is thrown along the normal at v_n' = (1 - f + e) v_n (e = the 3.9 restitution CarWallE: it
		// leaves the car's front faster than the car follows, so the two never overlap) and up at A17's dig-in k v_n' (<= the jet's
		// CrashBounceUpMax); the pawn hands it the jet's knockdown with that launch (ARJCharacter::CarRamKnock). The enemy is no longer
		// ignored by the car's moves: a second touch is another ram (the bodies are always resolved against each other)
		const float VnR = FMath::Max(VnH, 0.f);
		bCarRamNew = true; CarRamSpeed = Spd; CarRamLoss = FMath::Min(RamLossAt(Spd * 100.f), RamLossCap); CarRamWallLoss = 0.f; CarRamKind = -1;
		CarRamActor = C.Actor; CarRamIgnoreUntil = GetWorld()->GetTimeSeconds() + 3.0;   // (the gap is logged for 3 s)
		CarRamN = N;
		const float Un = (1.f - CarRamLoss + CarWallE) * VnR * 100.f;
		CarRamLaunch = -N * Un + FVector(0.f, 0.f, FMath::Min(CarCrashLaunchK * Un, Tu().CrashBounceUpMax));
		Velocity = Vh + N * (CarRamLoss * VnR * 100.f) + FVector(0.f, 0.f, Vz);
		Settle(4, Spd - FVector(Velocity.X, Velocity.Y, 0.f).Size() / 100.f, 0.f);
		// the enemy thrown NOW (its first Dt of flight taken at once: this car moves on before the enemy's next movement step)
		CarRamKd = -1; CarRamVn = VnR;
		if (ARJCharacter* E = Cast<ARJCharacter>(C.Actor.Get())) CarRamKd = E->CarRamKnock(CarRamLaunch, N, Dt);
		return;
	}
	int32 Kind = 0;
	if (C.bTrunk || Vn < CarSlideVn) Kind = 0;
	else if (Vn >= CarCrashVn && Alpha >= CarCrashAlphaDeg) Kind = 2;
	else Kind = 1;
	if (Kind == 2)
	{
		// 2B2 (3.9 crash row, A17): the crash launch; the pawn starts its crash (the proxy's car-shaped tumble, or the robot's
		// quick-unfold crash once the def has the clips: ARJCarCharacter::BeginCarCrash)
		if (bRam) CarRamKind = 2;
		CarCrashLaunch(Tilt < 1.f ? C.N3 : N, C.Point, FVector(C.VelIn.X, C.VelIn.Y, FMath::Max(float(C.VelIn.Z), 0.f)), false);
		CarCrashIn.bPawn = C.bPawn;
		if (MovementMode != MOVE_Falling) SetMovementMode(MOVE_Falling);
		Settle(2, Spd - FVector(Velocity.X, Velocity.Y, 0.f).Size() / 100.f, 0.f);
		return;
	}
	FVector Out = Vh;
	float Kick = 0.f;
	const float Into = FMath::Max(Vn, 0.f) * 100.f;          // cm/s into the surface (the 3.9 numbers: restitution, tangential loss)
	const FVector Vt = Vh + N * (FMath::Max(VnH, 0.f) * 100.f);   // the part along the surface (an away-moving part is kept as it is)
	float Impulse = 0.f;
	if (Kind == 0)
	{
		// slide along: the part into the surface goes; the scrape loss (-ScrapeLoss x v per s) is the next model step's (bCarSliding)
		Out = Vt;
		bCarSliding = true;
	}
	else
	{
		// deflect (and the crash stand-in): restitution e along the normal, tangential loss 0.3 (1 + e) vn, yaw kick
		const float TLen = Vt.Size();
		const float TNew = FMath::Max(TLen - CarTangLossK * (1.f + CarWallE) * Into, 0.f);
		Out = (TLen > 1e-3f ? Vt * (TNew / TLen) : FVector::ZeroVector) + N * (CarWallE * Into);
		// the yaw kick (2B repair, critic_2b_world 1): the rigid body's corner impulse, uncapped: J = (1 + e) vn / (1 + d^2 / k^2) per
		// unit mass at the contact offset r (lever arm d = (r x n)_z), dw = d J / k^2 with the box's radius of gyration
		// k^2 = (L^2 + W^2) / 12 (2B1 used J = (1 + e) vn and capped dw at the grip yaw rate: the nose stayed 8-24 deg into the wall).
		// The contact point: a box-on-face hit's ImpactPoint is any point of the touching face (a square hit on a sedan's tail read
		// 1.2 m off the axis and spun the car, l2b1s2): the body box's horizontal corners nearest the surface's plane (within 5 cm of
		// the nearest), averaged - square on = the middle of the front, at an angle = the leading corner
		FVector Pc = C.Point;
		{
			const FVector Loc = UpdatedComponent->GetComponentLocation();
			const FQuat Yq = FRotator(0.f, UpdatedComponent->GetComponentRotation().Yaw, 0.f).Quaternion();
			FVector Cn[4]; float Dk[4]; float Dmin = 1e9f;
			for (int32 k = 0; k < 4; ++k)
			{
				Cn[k] = Loc + Yq.RotateVector(FVector((k & 1) ? CarBoxHalf.X : -CarBoxHalf.X, (k & 2) ? CarBoxHalf.Y : -CarBoxHalf.Y, 0.f));
				Dk[k] = FVector::DotProduct(Cn[k] - C.Point, N);
				Dmin = FMath::Min(Dmin, Dk[k]);
			}
			FVector Sum = FVector::ZeroVector; int32 Nk = 0;
			for (int32 k = 0; k < 4; ++k) if (Dk[k] <= Dmin + 5.f) { Sum += Cn[k]; ++Nk; }
			if (Nk > 0) Pc = Sum / float(Nk);
		}
		const FVector R = FVector(Pc - UpdatedComponent->GetComponentLocation()) / 100.f;
		const float L = 2.f * CarBoxHalf.X / 100.f, W = 2.f * CarBoxHalf.Y / 100.f;
		const float K2 = FMath::Max((L * L + W * W) / 12.f, 0.1f);
		const float Dl = float(R.X * N.Y - R.Y * N.X);
		Impulse = Dl * (1.f + CarWallE) * FMath::Max(Vn, 0.f) / (K2 + Dl * Dl);
	}
	// 2B repair (critic_2b_drive 3 / critic_2b_world 1): a body nosed INTO the surface turns toward the surface's tangent (the way
	// the outgoing velocity runs along it): the yaw rate is raised (never lowered) so that the model's yaw lag (tau = YawLag)
	// carries the body CarAlignStopDeg past parallel (away from the surface), at most CarAlignMaxDeg/s; a deflect's corner
	// impulse that already turns it that far is kept (the car bounces off)
	{
		const FVector F = FRotator(0.f, UpdatedComponent->GetComponentRotation().Yaw, 0.f).Vector();
		FVector Td = Out - N * FVector::DotProduct(Out, N); Td.Z = 0.f;
		if (Td.Size() < 1.f) { Td = F - N * FVector::DotProduct(F, N); Td.Z = 0.f; }
		Td = Td.GetSafeNormal();
		CarIntoDeg = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(-float(FVector::DotProduct(F, N)), -1.f, 1.f)));
		float Wn = Car.YawRate + Impulse;
		const float Theta = FMath::Atan2(float(F.X * Td.Y - F.Y * Td.X), float(F.X * Td.X + F.Y * Td.Y));   // rad, F -> tangent
		static constexpr float CarAlignStopDeg = 1.5f, CarAlignMaxDeg = 120.f;
		if (Kind <= 1 && !bRam && !C.bTrunk && CarIntoDeg > 0.f && FMath::Abs(Theta) < FMath::DegreesToRadians(80.f) && Td.Size() > 0.5f)
		{
			const float Need = (Theta + FMath::Sign(Theta) * FMath::DegreesToRadians(CarAlignStopDeg)) / FMath::Max(Car.P.YawLag, 0.01f);
			if (!(Wn * Need > 0.f && FMath::Abs(Wn) >= FMath::Abs(Need)))
				Wn = FMath::Clamp(Need, -FMath::DegreesToRadians(CarAlignMaxDeg), FMath::DegreesToRadians(CarAlignMaxDeg));
		}
		Kick = Wn - Car.YawRate;
		Car.YawRate = Wn;
	}
	if (bRam)
	{
		// 2B2 (3.2): the ram above RamWallSpeed AND the table's slide / deflect: only the larger speed loss, on the deflected direction
		CarRamKind = Kind;
		CarRamWallLoss = Spd - Out.Size() / 100.f;
		// (2B repair 2: the ram's own loss on the normal component only, as below RamWallSpeed)
		const float RamOut = float((Vh + N * (CarRamLoss * FMath::Max(VnH, 0.f) * 100.f)).Size()) / 100.f;
		if (Spd - RamOut > CarRamWallLoss)
			Out = (Out.Size() > 1.f ? Out.GetSafeNormal() : Vh.GetSafeNormal()) * (RamOut * 100.f);
		Kind = 4;
	}
	Velocity = Out + FVector(0.f, 0.f, Vz);
	// a skin off the surface, so the next move does not start in contact
	Settle(Kind, Spd - Out.Size() / 100.f, Kick);
	// 2B repair (critic_2b_drive 3): the box probe took the move back to its first touch; the rest of this frame's move goes along
	// the surface NOW with the outgoing velocity (on the floor's plane; the box checked again, the capsule swept), so the actor's
	// travel per frame matches the speed on every contact frame (2B1-2B2 lost it: 20 / 58 cm steps at 30 Hz along a wall)
	if (C.bProbe && !C.bAir && C.Rest > 0.f && MovementMode == MOVE_Walking)
	{
		FVector Rem = Out * (Dt * C.Rest);
		const float In2 = FVector::DotProduct(Rem, N);
		if (In2 < 0.f) Rem -= N * In2;
		const FVector Nf = CarFloorN.Z > 0.1f ? CarFloorN : FVector::UpVector;
		Rem.Z = -(Rem.X * Nf.X + Rem.Y * Nf.Y) / Nf.Z;
		CarRestWant = Rem.Size();
		if (CarRestWant > 0.1f)
		{
			const FVector From2 = UpdatedComponent->GetComponentLocation();
			FVector To2 = From2 + Rem;
			FHitResult H2;
			if (CarProbe(From2, To2, H2)) To2 = H2.bStartPenetrating ? From2 : From2 + Rem * FMath::Clamp(H2.Time - 1.f / CarRestWant, 0.f, 1.f);
			FHitResult Hm;
			SafeMoveUpdatedComponent(To2 - From2, UpdatedComponent->GetComponentQuat(), true, Hm);
			CarRestMoved = FVector::Dist(UpdatedComponent->GetComponentLocation(), From2);
		}
	}
}

float URJMovement::RamLossAt(float Speed) const
{
	if (Speed < RamMinSpeed) return 0.f;
	const float A = FMath::Clamp((Speed - RamMinSpeed) / FMath::Max(RamLossHiSpeed - RamMinSpeed, 1.f), 0.f, 1.f);
	return FMath::Lerp(RamLossLo, RamLossHi, A);
}

FVector URJMovement::CarCrashLaunch(const FVector& N3, const FVector& Point, const FVector& VelIn, bool bDrop)
{
	// SPEC_LAMBO 3.9 / A17 (P47's impact law, RJCharacterCrash.cpp BeginCrash): split v by the surface normal into v_n (into it)
	// and v_t; v' = e |v_n| n + v_t - dv_t with the jet's low restitution (bounce CrashBounceA |v_n|^CrashBounceP m/s) and the
	// Coulomb impulse dv_t = min(|v_t|, mu (1 + e) |v_n|) along v_t; then the car's dig-in launch vz' = max(min(v'_z, the pawn's
	// CrashBounceUpMax), min(k |v_n|, the jet's CrashBounceUpMax)) (A17, k = CarCrashLaunchK; 0 = the jet's law only)
	const URJTuning& T = Tu();
	const FVector N = N3.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const float VnS = FVector::DotProduct(VelIn, N);
	const FVector Vt = VelIn - VnS * N;
	const float VnIn = FMath::Max(-VnS, 0.f);
	const float Bounce = VnIn > 1.f ? T.CrashBounceA * FMath::Pow(VnIn / 100.f, T.CrashBounceP) * 100.f : 0.f;
	const float E = VnIn > 1.f ? Bounce / VnIn : 0.f;
	const float DVt = FMath::Min(float(Vt.Size()), T.CrashFrictionMu * (1.f + E) * VnIn);
	FVector V = N * Bounce + Vt - Vt.GetSafeNormal() * DVt;
	const float VzJet = V.Z;
	// Lambo finish (SPEC_LAMBO 3.9 A17: "the jet's 15 m/s upward cap applies only above that"): the jet law's bounce is capped by this
	// pawn's CrashBounceUpMax (the car robot's x f), the dig-in launch k |v_n| only by the JET's 15 m/s (0.15 x 97 m/s = 14.6 m/s flies);
	// with the jet's cap on both (the proxy) this is min(max(jet, k |v_n|), cap) exactly
	V.Z = FMath::Max(FMath::Min(V.Z, T.CrashBounceUpMax), FMath::Min(CarCrashLaunchK * VnIn, URJTuning::Get().CrashBounceUpMax));
	const FVector Vh(VelIn.X, VelIn.Y, 0.f);
	CarCrashIn = FCarCrashIn();
	CarCrashIn.N = N; CarCrashIn.Point = Point; CarCrashIn.VelIn = VelIn; CarCrashIn.VelOut = V;
	CarCrashIn.Vn = VnIn / 100.f; CarCrashIn.E = E; CarCrashIn.DVt = DVt / 100.f; CarCrashIn.VzJet = VzJet / 100.f; CarCrashIn.bDrop = bDrop;
	CarCrashIn.Alpha = Vh.Size() > 1.f && !bDrop ? FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(VnIn / float(Vh.Size()), 0.f, 1.f))) : 90.f;
	bCarCrash = true; bCarCrashNew = true;
	Velocity = V;
	UE_LOG(LogRJ, Display, TEXT("car crash launch: v_in %s n %s |v_n| %.2f m/s e %.4f dv_t %.2f m/s vz jet %.2f -> v' %s (drop %d)"), *VelIn.ToCompactString(), *N.ToCompactString(),
		VnIn / 100.f, E, DVt / 100.f, VzJet / 100.f, *V.ToCompactString(), bDrop ? 1 : 0);
	return V;
}

void URJMovement::CalcVelocityCarCrash(float Dt)
{
	// 2B2: the crash slide on the ground: the jet's back-slide deceleration (CrashSlideMu g + CrashSlideDragK v^2, P47-repair) along
	// the horizontal velocity; no model step (car_n 0), no steering, the actor yaw kept
	const URJTuning& T = Tu();
	const FVector Vh(Velocity.X, Velocity.Y, 0.f);
	const float S = Vh.Size();
	const float S1 = FMath::Max(S - (T.CrashSlideMu * 980.f + T.CrashSlideDragK * S * S) * Dt, 0.f);
	Velocity = S > 1e-3f ? Vh * (S1 / S) : FVector::ZeroVector;
	LongAccel = 0.f; LateralAccel = 0.f; TurnRateDeg = 0.f;
}

bool URJMovement::CarBoxOverlaps(const FVector& At, float Inset, const TArray<FName>& Profiles, FName* OutProfile) const
{
	if (!UpdatedComponent || !CharacterOwner) return false;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarBox), false, CharacterOwner);
	const UCapsuleComponent* Cap = CharacterOwner->GetCapsuleComponent();
	const float Half = Cap ? Cap->GetScaledCapsuleHalfHeight() : 87.f;
	const FQuat Rot = FRotator(0.f, UpdatedComponent->GetComponentRotation().Yaw, 0.f).Quaternion() * CarBoxTilt;
	const FVector Ext = (CarBoxHalf - FVector(Inset)).ComponentMax(FVector(1.f));
	TArray<FOverlapResult> Ov;
	FCollisionObjectQueryParams Obj;
	Obj.AddObjectTypesToQuery(ECC_WorldDynamic); Obj.AddObjectTypesToQuery(ECC_WorldStatic);
	GetWorld()->OverlapMultiByObjectType(Ov, At + FVector(0.f, 0.f, CarBoxZ - Half), Rot, Obj, FCollisionShape::MakeBox(Ext), Q);
	for (const FOverlapResult& O : Ov)
	{
		const UPrimitiveComponent* P = O.GetComponent();
		if (!P) continue;
		const FName Pn = P->GetCollisionProfileName();
		if (Profiles.Contains(Pn)) { if (OutProfile) *OutProfile = Pn; return true; }
	}
	return false;
}

bool URJMovement::StepUp(const FVector& GravDir, const FVector& Delta, const FHitResult& Hit, FStepDownResult* OutStepDownResult)
{
	const float Z0 = UpdatedComponent ? UpdatedComponent->GetComponentLocation().Z : 0.f;
	const bool b = Super::StepUp(GravDir, Delta, Hit, OutStepDownResult);
	if (bCarDrive && b && UpdatedComponent)
	{
		const float Dz = UpdatedComponent->GetComponentLocation().Z - Z0;   // Lambo 2B1: the kerb step
		CarStepDz += Dz;
		if (ARJCarCharacter* C = Cast<ARJCarCharacter>(CharacterOwner)) C->AbsorbStep(Dz);
	}
	return b;
}

void URJMovement::AdjustFloorHeight()
{
	const float Z0 = UpdatedComponent ? UpdatedComponent->GetComponentLocation().Z : 0.f;
	Super::AdjustFloorHeight();
	if (bCarDrive && UpdatedComponent)
	{
		const float Dz = UpdatedComponent->GetComponentLocation().Z - Z0;   // Lambo 2B1: snaps (kerb down)
		CarStepDz += Dz;
		if (ARJCarCharacter* C = Cast<ARJCarCharacter>(CharacterOwner)) C->AbsorbStep(Dz);
	}
}

void URJMovement::OnMovementModeChanged(EMovementMode PreviousMovementMode, uint8 PreviousCustomMode)
{
	Super::OnMovementModeChanged(PreviousMovementMode, PreviousCustomMode);
	if (!bCarDrive || bCarCrash || PreviousMovementMode != MOVE_Walking || MovementMode != MOVE_Falling) return;   // (2B2: a crash launch keeps its own vz)
	// Lambo 2B1 (3.2): off a ramp or a roof edge Walking -> Falling keeps the FULL velocity: walking kept it horizontal (the floor
	// gave the slope), so the velocity goes back onto the last floor's plane (V.n = 0: vz = -(vx nx + vy ny) / nz)
	const FVector N = CarFloorN.GetSafeNormal();
	if (N.Z > 0.2f && N.Z < 0.99999f) Velocity.Z = -(Velocity.X * N.X + Velocity.Y * N.Y) / N.Z;
	CarTakeoffVz = Velocity.Z;
	bCarTookOff = true;
}

// ------------------------------------------------------------------------------------------------ shape helpers
float URJMovement::SweepVertical(float Dz)
{
	if (!UpdatedComponent || FMath::Abs(Dz) < 0.01f) return 0.f;
	const FVector Before = UpdatedComponent->GetComponentLocation();
	FHitResult H;
	SafeMoveUpdatedComponent(FVector(0.f, 0.f, Dz), UpdatedComponent->GetComponentQuat(), true, H);
	return UpdatedComponent->GetComponentLocation().Z - Before.Z;
}

bool URJMovement::TryResize(float Radius, float HalfHeight, FName Profile)
{
	UCapsuleComponent* Cap = CharacterOwner ? CharacterOwner->GetCapsuleComponent() : nullptr;
	if (!Cap) return false;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJResize), false, CharacterOwner);
	FCollisionResponseParams RP; InitCollisionParams(Q, RP);
	FVector Loc = Cap->GetComponentLocation();
	const float OldHalf = Cap->GetUnscaledCapsuleHalfHeight();
	if (HalfHeight > OldHalf)
	{
		// growing: keep the bottom above the ground under us (lift first)
		const float Gd = GroundDistance(HalfHeight * 2.f);
		const float Need = (HalfHeight - OldHalf) - Gd;
		if (Need > 0.f) Loc.Z += Need + 2.f;
	}
	// Lambo 2B1: the car's Drive capsule is object type RJCar (RJ_CarPawn); robot and jet unchanged
	const ECollisionChannel Ch = Profile == FName(TEXT("RJ_JetPawn")) ? RJ_ECC_JET : (Profile == FName(TEXT("RJ_CarPawn")) ? RJ_ECC_CAR : RJ_ECC_ROBOT);
	if (GetWorld()->OverlapBlockingTestByChannel(Loc, FQuat::Identity, Ch, FCollisionShape::MakeCapsule(Radius, HalfHeight), Q, RP))
		return false;
	if (!Loc.Equals(Cap->GetComponentLocation())) CharacterOwner->SetActorLocation(Loc, false, nullptr, ETeleportType::TeleportPhysics);
	Cap->SetCapsuleSize(Radius, HalfHeight, true);
	Cap->SetCollisionProfileName(Profile);
	return true;
}

// ------------------------------------------------------------------------------------------------ jet
void URJMovement::EnterJet()
{
	SetMovementMode(MOVE_Custom, uint8(ERJCustomMove::JetFlight));
}

void URJMovement::ExitJetToFalling()
{
	SetMovementMode(MOVE_Falling);
}

void URJMovement::PhysCustom(float Dt, int32 Iterations)
{
	if (CustomMovementMode == uint8(ERJCustomMove::JetFlight)) { PhysJet(Dt, Iterations); return; }
	Super::PhysCustom(Dt, Iterations);
}

void URJMovement::PhysJet(float Dt, int32 Iterations)
{
	if (Dt < MIN_TICK_TIME) return;
	const URJTuning& T = Tu();
	const FVector Nose = Attitude.GetForwardVector();
	const float G = -GetGravityZ();   // 980
	float Speed = Velocity.Size();
	const float SpeedIn = Speed;

	if (bDiveEntry)
	{
		// film dive: thrust along the nose + gravity bends the path toward the nose (~35-40 deg/s)
		Velocity += (Nose * T.DiveThrust + FVector(0.f, 0.f, -G)) * Dt;
		Speed = Velocity.Size();
	}
	else
	{
		// energy: thrust toward the throttle target + gravity along the path
		switch (Throttle)
		{
		// P40: boost = the afterburner stage (toward AfterburnerMaxSpeed, Mach 1.17); without it the top of normal flight is
		// JetMaxSpeed: a faster jet (after the afterburner, or a dive) slows back at JetOverspeedDecel, then eases to cruise
		case ERJThrottle::Neutral:
			Speed = Speed > T.JetMaxSpeed ? FMath::FInterpConstantTo(Speed, T.JetMaxSpeed, Dt, T.JetOverspeedDecel)
				: FMath::FInterpConstantTo(Speed, T.JetCruise, Dt, T.JetCruiseEase);
			break;
		case ERJThrottle::Boost: Speed = FMath::FInterpConstantTo(Speed, T.AfterburnerMaxSpeed, Dt, T.AfterburnerAccel); break;
		case ERJThrottle::Brake: Speed = FMath::FInterpConstantTo(Speed, T.JetMinSpeed, Dt, Speed > T.JetMaxSpeed ? FMath::Max(T.JetBrakeAccel, T.JetOverspeedDecel) : T.JetBrakeAccel); break;
		// P44-controls: analog throttle (RT 0..0.85 / W): toward ThrottleTarget (cruise .. JetMaxSpeed); above JetMaxSpeed the
		// jet slows back as without the afterburner
		case ERJThrottle::Target:
			if (Speed > T.JetMaxSpeed) Speed = FMath::FInterpConstantTo(Speed, T.JetMaxSpeed, Dt, T.JetOverspeedDecel);
			else Speed = FMath::FInterpConstantTo(Speed, FMath::Min(ThrottleTarget, T.JetMaxSpeed), Dt, Speed < ThrottleTarget ? T.JetBoostAccel : FMath::Max(T.JetCruiseEase, T.JetBrakeAccel));
			break;
		case ERJThrottle::Hold: case ERJThrottle::Idle:
			if (Speed > T.JetMaxSpeed) Speed = FMath::FInterpConstantTo(Speed, T.JetMaxSpeed, Dt, T.JetOverspeedDecel);
			break;
		default: break;
		}
		if (AirBrakeDecel > 0.f) Speed = FMath::Max(Speed - AirBrakeDecel * Dt, 0.f);
		if (HighGBleed > 0.f) Speed = FMath::Max(Speed - HighGBleed * Dt, 0.f);   // P44-controls: high-G turn
		const FVector Dir0 = Velocity.GetSafeNormal(UE_SMALL_NUMBER, Nose);
		// P44-controls: climbing bleeds only ClimbBleedScale of g (a held loop keeps ~60 % of cruise); diving gains full g
		Speed += -G * Dir0.Z * Dt * (Dir0.Z > 0.f ? T.ClimbBleedScale : 1.f);
		if (bStallFloor) Speed = FMath::Max(Speed, T.JetMinSpeed);
		Speed = FMath::Clamp(Speed, 0.f, FMath::Max(T.AfterburnerMaxSpeed, T.JetMaxSpeed) * 1.1f);
		// arcade lift: the path follows the nose (no sink at >= 20 m/s; slower only cancels sinking)
		const float AlignDegPerSec = FMath::GetMappedRangeValueClamped(FVector2f(1000.f, 4000.f), FVector2f(90.f, 240.f), Speed);
		const FVector Dir = FMath::VInterpNormalRotationTo(Dir0, Nose, Dt, AlignDegPerSec);
		Velocity = Dir * Speed;
	}
	if (AssistLift > 0.f) Velocity.Z += AssistLift * Dt;
	JetHitSpeedLoss = 0.f;

	// capsule (sphere) yaw = the nose's horizontal projection (held while |pitch| > 80 deg)
	FQuat YawQ = UpdatedComponent->GetComponentQuat();
	if (FMath::Abs(Nose.Z) < 0.985f) YawQ = FRotator(0.f, Nose.Rotation().Yaw, 0.f).Quaternion();

	const FVector Delta = Velocity * Dt;
	// nose sphere first: it leads the body
	FHitResult NoseHit;
	const FVector NosePos = UpdatedComponent->GetComponentLocation() + Nose * T.NoseSphereAhead;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJNose), false, CharacterOwner);
	FCollisionResponseParams RP; InitCollisionParams(Q, RP);
	const bool bNose = GetWorld()->SweepSingleByChannel(NoseHit, NosePos, NosePos + Delta, FQuat::Identity, RJ_ECC_JET,
		FCollisionShape::MakeSphere(T.NoseSphereRadius), Q, RP) && !NoseHit.bStartPenetrating;

	FHitResult Hit(1.f);
	const FVector Move = bNose ? Delta * NoseHit.Time : Delta;
	SafeMoveUpdatedComponent(Move, YawQ, true, Hit);
	if (Hit.IsValidBlockingHit())
	{
		JetCollide(Hit, Delta, Dt);
		SlideAlongSurface(Delta, 1.f - Hit.Time, Hit.Normal, Hit, true);
	}
	else if (bNose)
	{
		JetCollide(NoseHit, Delta, Dt);
		FHitResult H2;
		SafeMoveUpdatedComponent(Velocity * Dt * (1.f - NoseHit.Time), YawQ, true, H2);
	}
	if (bJetHit) JetHitSpeedLoss = FMath::Max(0.f, SpeedIn - Velocity.Size());
}

void URJMovement::JetCollide(const FHitResult& Hit, const FVector& Delta, float Dt)
{
	const FVector N = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, Hit.Normal);
	const float S = Velocity.Size();
	if (S < 1.f) return;
	const float Vn = FVector::DotProduct(Velocity, N);
	if (Vn >= 0.f) return;
	const float IncDeg = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(-Vn / S, 0.f, 1.f)));   // angle to the wall plane
	// P44-combat (J9, SPEC v3 9.2): a steep hit on a building / parapet (or terrain) is a crash: the pawn takes over (transform,
	// face-up fall); grazes < CrashMinAngleDeg keep the deflect below. Water never crashes.
	{
		const URJTuning& Tc = Tu();
		const UPrimitiveComponent* HC = Hit.GetComponent();
		const FName Prof = HC ? HC->GetCollisionProfileName() : NAME_None;
		const AActor* HA = Hit.GetActor();
		const bool bTerrain = HA && HA->GetClass()->GetName().Contains(TEXT("Landscape"));
		const bool bWater = Prof == FName("RJ_Water");
		const bool bPawn = Prof == FName("RJ_JetPawn") || Prof == FName("RJ_RobotPawn") || (HA && HA->IsA<APawn>());   // mid-air: deflect
		const bool bSolid = !bWater && !bPawn && (Prof == FName("RJ_World") || Prof == FName("RJ_Parapet") || (bTerrain && Tc.bCrashOnTerrain)
			|| (!bTerrain && Prof != FName("RJ_Prop") && Prof != FName("RJ_PropBig")));
		if (bSolid && IncDeg >= Tc.CrashMinAngleDeg && -Vn >= Tc.CrashMinNormalSpeed && !bJetCrash)
		{
			bJetCrash = true;
			JetCrashVelIn = Velocity;
		}
	}
	// P44-combat end
	if (IncDeg > 60.f)
	{
		Velocity = Velocity - 1.3f * Vn * N;     // bounce at ~30 %
		Velocity *= 0.6f;
		bJetHitBounce = true;
	}
	else
	{
		Velocity = Velocity - Vn * N;            // deflect along the wall, keep the tangent speed
		bJetHitBounce = false;
	}
	bJetHit = true;
	JetHitNormal = N;
	JetHitPoint = Hit.ImpactPoint;
}
