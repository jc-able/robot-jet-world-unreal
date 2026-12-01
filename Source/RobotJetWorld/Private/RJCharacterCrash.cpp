// P44-combat (cpp_combat): J9 crash (jet hits a building -> emergency unfold -> face-up fall -> back landing -> lie -> get-up),
// knockdown, death / revive, roll-type picker helpers, safe-ground tracking. SPEC v3 sections 5.4, 7.1, 8, 9.
#include "RJCharacter.h"
#include "RobotJetWorld.h"
#include "RJMovement.h"
#include "RJAnimInstance.h"
#include "RJClipData.h"
#include "RJTuning.h"
#include "RJGameConfig.h"
#include "RJAudioComponent.h"
#include "RJFxComponent.h"
#include "RJCombatComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "NiagaraSystem.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "CollisionQueryParams.h"
#include "Misc/Parse.h"         // P46-anim: -rjseed / -rjbot (roll stream seed)
#include "Misc/CommandLine.h"

static FVector CFlat(const FVector& V) { return FVector(V.X, V.Y, 0.f); }
static float CSmooth(float X) { X = FMath::Clamp(X, 0.f, 1.f); return X * X * (3.f - 2.f * X); }
/** the fallback's face-up pivot (relative to the actor yaw): pitched back 90 deg (chest up, head away from the facing) */
static const FQuat SupineRel = FRotator(90.f, 0.f, 0.f).Quaternion();
// P47-repair (check v11: a terrain hit skimmed upright ~1 m over the ground): the back-first reference after a ground / terrain hit =
// the travel tilted CrashGroundBackTiltDeg below the horizontal (and always down): the robot skims on its back, limbs up and trailing
static FVector CrashGroundBackRef(const FVector& V, float TiltDeg)
{
	const float Vh = FVector(V.X, V.Y, 0.f).Size();
	return FVector(V.X, V.Y, -FMath::Abs(V.Z) - FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(TiltDeg, 0.f, 85.f))) * Vh - 1500.f).GetSafeNormal(UE_SMALL_NUMBER, FVector(0.f, 0.f, -1.f));
}

// ================================================================================================ small helpers
float ARJCharacter::GetChestUp() const
{
	// the chest's forward direction: the TORSO's rotation (relative to its reference pose) applied to the mesh forward (+Y)
	USkeletalMeshComponent* SK = GetMesh();
	if (!SK || !SK->GetSkeletalMeshAsset()) return 0.f;
	const int32 Ti = SK->GetBoneIndex(URJAnimInstance::TorsoBone);
	if (Ti == INDEX_NONE) return 0.f;
	const FReferenceSkeleton& Ref = SK->GetSkeletalMeshAsset()->GetRefSkeleton();
	FTransform RefCS = FTransform::Identity;
	for (int32 i = Ti; i != INDEX_NONE; i = Ref.GetParentIndex(i)) RefCS = RefCS * Ref.GetRefBonePose()[i];
	const FQuat Cur = SK->GetBoneTransform(Ti).GetRotation();                 // world
	const FQuat Comp = SK->GetComponentTransform().GetRotation();
	const FQuat Delta = Cur * (Comp * RefCS.GetRotation()).Inverse();          // world rotation since the reference pose
	const FVector Fwd = Delta.RotateVector(Comp.RotateVector(FVector(0.f, 1.f, 0.f)));
	return Fwd.Z;
}

void ARJCharacter::PlayCueKey(FName Key, float Vol)
{
	// a P44 cue with an older fallback key when the new one is not in cues.json yet
	static const TMap<FName, FName> Fallback = {
		{ "crash_impact", "wall_hit" }, { "crash_land", "landing_heavy" }, { "crash_unfold", "engine_cut" },
		{ "getup_back", "getup" }, { "roll_tuck", "roll_repeat" }, { "punch_hit", "wall_hit" },
		{ "explosion_big", "landing_heavy" } };
	if (!Audio) return;
	if (Audio->Layers(Key)) { Audio->PlayCue(Key, Vol); return; }
	if (const FName* F = Fallback.Find(Key)) if (Audio->Layers(*F)) Audio->PlayCue(*F, Vol);
}

void ARJCharacter::HitStop(float Dur)
{
	HitStopLeft = FMath::Max(HitStopLeft, Dur);
	CustomTimeDilation = 0.05f;
}

void ARJCharacter::SetAimTarget(const FVector& WorldPoint)
{
	const FVector D = (WorldPoint - GetActorLocation()).GetSafeNormal();
	if (!D.IsNearlyZero()) { Aim = D; AimHoldT = 0.f; }
}

void ARJCharacter::MeleeDrive(const FVector& Dir, float Speed, float FaceYaw)
{
	bMeleeDrive = true;
	URJMovement* M = RJMove();
	if (!M->IsMovingOnGround()) return;
	M->bRobotDrive = true;
	M->DesiredDir = Dir.GetSafeNormal2D();
	// P46-repair (critic_controls: a punch thrown while running cut the speed 20.5 -> 10 m/s in one frame and to 0 in 0.25 s,
	// freezing the run clip and skidding the planted foot 71-95 cm): the drive speed drops at most 8000 cm/s^2
	// (a full-run punch brakes over ~0.26 s / 2.6 m, the run cycle keeps stepping while it slows)
	{
		const float Cur = FVector(M->Velocity.X, M->Velocity.Y, 0.f).Size();
		const float Dt = FMath::Max(FrameTime, 1e-4f);
		Speed = FMath::Max(Speed, Cur - 8000.f * Dt);   // (a lunge still starts at once: a ramped lunge stretched the locked legs)
		Speed = FMath::Max(Speed, 0.f);
	}
	M->LockedSpeed = Speed;
	M->SteerScale = 1.f;
	SetActorRotation(FRotator(0.f, TurnFacing(FaceYaw, FrameTime), 0.f));
}

void ARJCharacter::JetJolt(float Deg)
{
	if (Mode != ERJMode::Jet) return;
	AngVel += FVector(Rng.FRandRange(-1.f, 1.f) * Deg * 12.f, Rng.FRandRange(-0.5f, 0.5f) * Deg * 6.f, Rng.FRandRange(-0.5f, 0.5f) * Deg * 4.f);
	Kick(0.8f, 6.f, 0.5f);
}

URJClipData* ARJCharacter::RollClipFor(int32 Type) const
{
	if (Type == 2) return ClipFor("LandRollMirror");
	if (Type == 3) return ClipFor("LandRollTuck");
	return ClipFor("LandRoll");
}

int32 ARJCharacter::PickRollType()
{
	// J8 / P46-anim (v8 finding 5: the 200 m/s chain ran R1 R3 R2 R1 R3 R2 R1 R3 R1, the same order every bag = a loop; JC P44 "3
	// different types of rolls so that it just looks like more natural"): a real random order from RollRng (normal play seeded from
	// the clock, bots from -rjseed, else a fixed seed; advancing across landings), never the same type twice in a row, never the same
	// 3-roll order twice in a row (a period-3 cycle), never A-B-A-B, a type seen k times in the last 4 at 1 / (1 + k)^2
	TArray<int32> Avail = { 1 };
	if (RollClipFor(2)) Avail.Add(2);
	if (RollClipFor(3)) Avail.Add(3);
	if (Avail.Num() == 1) return 1;
	if (!bRollRngInit)
	{
		bRollRngInit = true;
		const TCHAR* Cmd = FCommandLine::Get();
		int32 Seed = 0;
		FString Bot;
		if (FParse::Value(Cmd, TEXT("rjseed="), Seed)) {}
		else if (FParse::Value(Cmd, TEXT("rjbot="), Bot)) Seed = 4646;
		else Seed = int32(FPlatformTime::Cycles() ^ uint32(FDateTime::Now().GetTicks() & 0xffffffff));
		if (bAI) Seed = int32(HashCombine(uint32(Seed), GetTypeHash(GetName())));
		RollRng.Initialize(Seed);
	}
	if (RollHist.Num() == 0) RollHist.Add(LastRollType);
	const int32 N = RollHist.Num();
	auto H = [this, N](int32 Back) { return N - Back >= 0 ? RollHist[N - Back] : -1; };   // H(1) = the last roll
	TArray<int32> Cand; TArray<float> Wt; float Sum = 0.f;
	for (int32 Ty : Avail)
	{
		if (Ty == H(1)) continue;
		float W = 1.f;
		if (N >= 5 && H(2) == H(5) && H(1) == H(4) && Ty == H(3)) W = 0.f;   // (h-2, h-1, new) == (h-5, h-4, h-3)
		if (N >= 3 && Ty == H(2) && H(1) == H(3)) W = 0.f;                    // A B A B (an alternation reads as a loop too)
		int32 Recent = 0;                                                     // balance: a type seen often in the last 4 is rarer
		for (int32 b = 1; b <= 4; ++b) if (H(b) == Ty) ++Recent;
		W /= float((1 + Recent) * (1 + Recent));
		if (W <= 0.f) continue;
		Cand.Add(Ty); Wt.Add(W); Sum += W;
	}
	if (Cand.Num() == 0) { for (int32 Ty : Avail) if (Ty != H(1)) { Cand.Add(Ty); Wt.Add(1.f); Sum += 1.f; } }
	float X = RollRng.FRand() * Sum;
	int32 Type = Cand.Last();
	for (int32 i = 0; i < Cand.Num(); ++i) { X -= Wt[i]; if (X <= 0.f) { Type = Cand[i]; break; } }
	RollHist.Add(Type);
	return Type;
}

void ARJCharacter::TickSafeGround(float Dt)
{
	// the player's respawn point: on the ground (robot, standing / running) for >= 2 s with no enemy within 500 m
	const bool bGround = (Mode == ERJMode::Robot || Mode == ERJMode::Land) && RJMove()->IsMovingOnGround();
	if (!bGround) { SafeGroundT = 0.f; return; }
	SafeGroundT += Dt;
	if (SafeGroundT < 2.f || FMath::Fmod(WorldTime, 0.5f) >= Dt) return;
	for (TActorIterator<ARJCharacter> It(GetWorld()); It; ++It)
		if (It->Team != Team && !It->IsDead() && FVector::Dist(It->GetActorLocation(), GetActorLocation()) < 50000.f) return;
	LastSafeGround = GetActorLocation(); LastSafeYaw = GetActorRotation().Yaw; bHaveSafeGround = true;
}

// ================================================================================================ crash (J9)
void ARJCharacter::CrashSetPhase(int32 P)
{
	CrashPhase = P; CrashPhaseT = 0.f;
}

void ARJCharacter::BeginCrash(const FVector& WallN, const FVector& Point, const FVector& VelIn, const FVector* LaunchOverride)
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	const FVector N = WallN.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const bool bWall = FMath::Abs(N.Z) < 0.7f;
	const FVector Nh = bWall ? CFlat(N).GetSafeNormal() : FVector::ZeroVector;
	CrashWallN = N; CrashPoint = Point;
	CrashAtt0 = Att;
	bCrashClips = ClipFor("CrashFallBack") && ClipFor("LandBack") && ClipFor("GetupBack");
	bKnockdown = false; bKnockFly = false; bKnockAir = false; bCrashGroundUnfold = false;
	UE_LOG(LogRJ, Display, TEXT("t=%.3f CRASH: v %s into %s (wall=%d) at %s, clips=%d"), WorldTime, *VelIn.ToCompactString(), *N.ToCompactString(), bWall ? 1 : 0, *Point.ToCompactString(), bCrashClips ? 1 : 0);

	// ---- impact (0-0.06 s): hit stop, kick, sparks / debris, cue ----
	bThrottleLive = false; bAfterburner = false; PrevJetSpeed = 0.f; bFoldPending = false; bReverseQueued = false;
	M->Throttle = ERJThrottle::Idle; M->AssistLift = 0.f; M->bStallFloor = false; M->bDiveEntry = false; M->AirBrakeDecel = 0.f;
	{
		UNiagaraSystem* Sys = Cfg && Cfg->CrashImpact ? Cfg->CrashImpact.Get() : LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/RobotJet/FX/NS_CrashImpact.NS_CrashImpact"), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (Sys) Fx->Spawn(Sys, Point, N.Rotation(), { { TEXT("Scale"), 1.f }, { TEXT("Intensity"), FMath::Clamp(VelIn.Size() / 10000.f, 0.5f, 2.f) } });
		Fx->Sparks(Point, N, 2.f, false);
		if (Cfg && Cfg->Debris) Fx->Spawn(Cfg->Debris, Point, N.Rotation(), { { TEXT("Scale"), 1.5f } });
	}
	// P47-crash (item 7): the impact cue's gain grows with the impact speed (0.55 at <= 60 m/s .. 1 at >= 250 m/s)
	PlayCueKey("crash_impact", FMath::Clamp(0.55f + 0.45f * (VelIn.Size() - 6000.f) / 19000.f, 0.55f, 1.f));
	// P46-repair (critic_combat "the tower crash is the same canned sequence whatever the speed"; the <= 8 m/s drop beside the
	// building stays, SPEC v3 9 / rule 21): the camera kick and the hit stop grow with the impact speed (x1 at <= 60 m/s .. x1.8 /
	// x1.6 at >= 200 m/s)
	const float CrashSpA = FMath::Clamp((VelIn.Size() - 6000.f) / 14000.f, 0.f, 1.f);
	Kick(T.CrashKickDeg * (1.f + 0.8f * CrashSpA), 40.f, 1.f);
	HitStop(T.CrashHitStop * (1.f + 0.6f * CrashSpA));
	LastEventNames += TEXT("crash ");

	// ---- velocity: no bounce: a small push off the wall, little tangent, <= 8 m/s horizontal (drops BESIDE the building) ----
	FVector V;
	bCrashP47 = T.bCrashPhysics && bCrashClips;
	FString P47Tok;
	if (bCrashP47)
	{
		// P47-crash (item 1, JC P46 "bounce off the wall and fall towards the direction that makes sense mathematically"): split v by
		// the surface normal n (3D) into v_n (into the surface) and v_t; v' = -e v_n + v_t - dv_t with the crumpling robot's low
		// restitution e (bounce speed CrashBounceA |v_n|^CrashBounceP, m/s) and the Coulomb friction impulse
		// dv_t = min(|v_t|, mu (1 + e) |v_n|) along v_t. Walls and steep terrain alike.
		const float Vn = FVector::DotProduct(VelIn, N);           // < 0: into the surface
		const FVector Vt = VelIn - Vn * N;
		const float VnIn = FMath::Max(-Vn, 0.f);
		const float Bounce = VnIn > 1.f ? T.CrashBounceA * FMath::Pow(VnIn / 100.f, T.CrashBounceP) * 100.f : 0.f;
		const float E = VnIn > 1.f ? Bounce / VnIn : 0.f;
		const float DVt = FMath::Min(Vt.Size(), T.CrashFrictionMu * (1.f + E) * VnIn);
		V = N * Bounce + Vt - Vt.GetSafeNormal() * DVt;
		V.Z = FMath::Min(V.Z, T.CrashBounceUpMax);
		if (LaunchOverride) V = *LaunchOverride;   // Lambo finish (A17): the car's launch (the same law + the dig-in vz); never on a jet path
		P47Tok = FString::Printf(TEXT("p47i=%.0f;%.0f;%.0f;%.4f;%.4f;%.4f;%.0f;%.0f;%.0f;%.4f;%.3f;%.0f;%.0f;%.0f "), VelIn.X, VelIn.Y, VelIn.Z, N.X, N.Y, N.Z,
			V.X, V.Y, V.Z, E, T.CrashFrictionMu, Point.X, Point.Y, Point.Z);
		UE_LOG(LogRJ, Display, TEXT("t=%.3f CRASH P47: |v_n| %.1f m/s |v_t| %.1f m/s e %.3f dv_t %.1f m/s -> v' %s (%.1f m/s)"), WorldTime, VnIn / 100.f, Vt.Size() / 100.f, E, DVt / 100.f,
			*V.ToCompactString(), V.Size() / 100.f);
	}
	else if (bWall)
	{
		const float Vn = FVector::DotProduct(VelIn, N);
		const FVector Tan = VelIn - Vn * N;
		V = Nh * FMath::Min(T.CrashOutNormalFrac * FMath::Abs(Vn), T.CrashOutNormalMax) + CFlat(Tan * T.CrashTangentKeep).GetClampedToMaxSize(T.CrashTangentMax);
	}
	else V = CFlat(VelIn) * 0.1f;
	if (!bCrashP47)
	{
		V = CFlat(V).GetClampedToMaxSize(T.CrashHorizMax);
		V.Z = FMath::Clamp(VelIn.Z, -T.TerminalSpeed, T.CrashVzMax);
		if (LaunchOverride) V = *LaunchOverride;   // Lambo finish (A17)
	}
	LastEventNames += P47Tok;

	// ---- the robot capsule, clear of the wall (feet toward it, head away) ----
	M->SetMovementMode(MOVE_Falling);
	if (bWall)
	{
		const float D = FVector::DotProduct(GetActorLocation() - Point, Nh);
		const float Need = FMath::Max(T.CrashWallClear, T.CapsuleRadius + 100.f) - D;
		if (Need > 0.f)
		{
			const FVector C0 = CentroidWorld();
			FHitResult H;
			M->SafeMoveUpdatedComponent(Nh * Need, GetActorQuat(), true, H);
			AbsorbJump(C0);   // the body does not jump: the pivot offset eases it out
		}
	}
	{
		const FVector C0 = CentroidWorld();
		bUnfoldRobotShape = M->TryResize(T.CapsuleRadius, T.CapsuleHalfHeight, TEXT("RJ_RobotPawn"));
		AbsorbJump(C0);
	}
	M->Velocity = V;
	M->FallGravityScale = 1.f; M->bFallDrag = !bCrashP47; M->bCrashDrag = bCrashP47; M->FallSteer = FVector::ZeroVector; M->LandLead = 0.f; M->bSteerKeepsSpeed = false;
	CrashYaw = bWall ? (-Nh).Rotation().Yaw : (CFlat(VelIn).Size() > 10.f ? VelIn.Rotation().Yaw : GetActorRotation().Yaw);
	SetActorRotation(FRotator(0.f, CrashYaw, 0.f));
	CrashCamYaw = CrashYaw;   // P47-crash: the crash camera keeps the impact's framing yaw (the touchdown may turn the actor)

	// ---- the twist length fits the predicted fall (min CrashTwistMin) ----
	const float H = M->GroundDistance(200000.f);
	const float Tf = H > 0.f ? (V.Z + FMath::Sqrt(FMath::Max(V.Z * V.Z + 2.f * 980.f * H, 0.f))) / 980.f : 0.f;
	CrashTwistDur = FMath::Clamp(Tf - T.CrashHitStop, T.CrashTwistMin, T.CrashTwistTime);
	CrashFallStartZ = GetActorLocation().Z;
	CrashLowerZ = 0.f; CrashUprightA = 0.f; CrashSlideV = 0.f;
	bFallFromUnfold = true; FallTime = 0.f;
	LandKind = ERJLand::None;
	bRollFriction = false; bRollContact = false; RollCount = 0;
	// the emergency unfold (stage swaps as the film's unfold, faster)
	// P47-crash (item 2, JC P46 "the transformation animation should be very quick"): the unfold lasts CrashUnfoldTime after the hit
	// stop (A_UnfoldFall 0.79 s at x3; the stage swaps keep their clip times)
	{
		URJClipData* U = ClipFor("UnfoldFall");
		const float Rate = (bCrashP47 && U) ? FMath::Max(U->GetLength() / FMath::Max(T.CrashUnfoldTime, 0.05f), T.CrashUnfoldRate) : T.CrashUnfoldRate;
		PlayClip(U, 0.f, Rate, false, 0.f);
	}
	if (bCrashP47)
	{
		const FQuat YawQ = FRotator(0.f, CrashYaw, 0.f).Quaternion();
		const FQuat Rel0 = YawQ.Inverse() * CrashAtt0;
		const FTransform MeshRel = GetMesh()->GetRelativeTransform();
		CrashC0 = Rel0.RotateVector(MeshRel.TransformPosition(PosedCentroidLocal()));
		URJClipData* F = ClipFor("CrashFallBack");
		FVector Cf = F && F->Centroid.Num() > 0 ? F->CentroidAt(0.f) : FVector(0.f, 0.f, 125.f);
		Cf.Y = SidecarY(Cf.Y);   // sidecar (Blender axes) -> UE mesh space
		CrashCT = MeshRel.TransformPosition(Cf);
		CrashBack = bWall ? V.GetSafeNormal(UE_SMALL_NUMBER, Nh) : CrashGroundBackRef(V, T.CrashGroundBackTiltDeg);   // (as CrashP47Air)
		CrashHead = FVector::ZeroVector;
		bCrashLimbInit = false; CrashLimbA = 0.f; CrashGuT = -1.f; CrashUnfoldT = -1.f; CrashUnfoldA = 0.f; bCrashKref = false; bCrashQpPrev = false;
		CrashT0W = GetWorld()->GetTimeSeconds();
		CrashImpactVn = FMath::Max(-FVector::DotProduct(VelIn, N), 0.f) / 100.f;
		CrashHitStopDur = T.CrashHitStop * (1.f + 0.6f * CrashSpA);
		CrashFallVol = 0.f; CrashLandClipPrev = 0.f; CrashSkimS = 0.f;
	}
	CamBlendFrom = CamBlend; CamBlendTo = 0.f; CamBlendT0 = WorldTime; CamBlendDur = bCrashP47 ? 1.2f : 0.8f;   // P47-crash: a gentler hand-over (item 6)
	if (Combat) Combat->SetHitboxForm(false);
	SetMode(ERJMode::Crash);
	CrashSetPhase(1);
	++TransformCount;
}

void ARJCharacter::BeginKnockdown(const FVector& FromDir)
{
	// J5 5.4: knocked down on foot (an enemy's 3rd punch, a missile >= 40): A_KnockBack (or the fallback tip-over) -> back
	// landing -> lie -> get-up
	if (!(Mode == ERJMode::Robot || Mode == ERJMode::Dash || Mode == ERJMode::Land)) return;
	URJMovement* M = RJMove();
	const FVector F = CFlat(FromDir).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
	CrashYaw = F.Rotation().Yaw;   // face the hit: fall onto the back away from it
	SetActorRotation(FRotator(0.f, CrashYaw, 0.f));
	bCrashClips = ClipFor("CrashFallBack") && ClipFor("LandBack") && ClipFor("GetupBack");
	bKnockdown = true;
	bCrashP47 = false; CrashLimbA = 0.f; RJMove()->bCrashDrag = false;   // P47-crash: punch knockdowns keep their path
	bFoldPending = false; bReverseQueued = false; bLandLoco = false; bWallStagger = false;
	M->bRobotDrive = true; M->LockedSpeed = 400.f; M->SteerScale = 0.f; M->DesiredDir = -F; M->bZeroBraking = false;
	CrashSlideDir = -F; CrashSlideV = 400.f;
	CrashLowerZ = 0.f; CrashUprightA = 1.f;
	URJClipData* K = ClipFor("KnockBack");
	PlayClip(K ? K : ClipFor("LandHeavy"), 0.f, 1.f, false, 0.1f);
	// A_KnockBack's carrier moves the root 2.6 m backward (-2.14 m/s): the actor follows it
	if (K) { CrashSlideV = FMath::Abs(K->CarrierSpeed); }
	// P46-repair (critic_combat "in the melee knockdown the bodies clip": the downed enemy lay under the player, the player's legs
	// inside its torso for 2-3 s): the lying body reaches ~4.3 m to either side of the root along the facing, so the knock-back
	// carries the body at least 8.5 m from the attacker by the time it lies (a harder shove: up to 7 m/s instead of the clip's
	// 2.1; the get-up then walks it 2.6 m back toward the attacker, still clear)
	if (!KnockFromLoc.IsNearlyZero())
	{
		const float Len = K ? FMath::Max(K->GetLength(), 0.3f) : 0.55f;
		const float D0 = FVector::Dist2D(KnockFromLoc, GetActorLocation());
		const float Need = 850.f - D0 - CrashSlideV * Len;
		if (Need > 0.f) CrashSlideV = FMath::Min(CrashSlideV + Need / Len, 700.f);
		LastEventNames += FString::Printf(TEXT("knock_gap:%.0f "), D0);
		KnockFromLoc = FVector::ZeroVector;
	}
	BodyKick(-120.f, 0.f, -60.f);
	Kick(1.2f, 20.f, 0.6f);
	LastEventNames += TEXT("knockdown ");
	SetMode(ERJMode::Crash);
	CrashSetPhase(7);
}

int32 ARJCharacter::CarRamKnock(const FVector& Launch, const FVector& FromDir, float LeadDt)
{
	// Lambo 2B repair 3 (lead D54): rammed by the car: the jet's knockdown (A_KnockBack onto the back -> the back landing -> lie ->
	// get-up), the body THROWN at Launch (the car's ram law): a ballistic flight (no air drag, no steering), the back landing where it
	// comes down (Landed -> CrashTouchdown), then the P47 slide law on the back (mu g + k v^2: the slide grows with the speed). Rammed
	// again while down: re-launched from the pose it has. Only the car calls it (bKnockFly stays false on every jet path)
	URJMovement* M = RJMove();
	const bool bDown = Mode == ERJMode::Crash && bKnockdown;
	if (!bDown)
	{
		if (!(Mode == ERJMode::Robot || Mode == ERJMode::Dash || Mode == ERJMode::Land)) return 0;
		BeginKnockdown(FromDir);
		if (Mode != ERJMode::Crash) return 0;
	}
	else if (CrashPhase >= 4)
	{
		// down (back landing / lie / get-up): thrown again on its back (the touchdown replays the back landing)
		if (URJClipData* L = ClipFor("LandBack")) PlayClip(L, 0.f, 1.f, false, 0.1f);
		CrashSetPhase(7);
	}
	bKnockFly = true; bKnockAir = true;
	CrashSlideV = 0.f;
	M->bRobotDrive = false; M->LockedSpeed = -1.f; M->DesiredSpeed = 0.f; M->FallSteer = FVector::ZeroVector;
	M->bFallDrag = false; M->bCrashDrag = false; M->FallGravityScale = 1.f;
	M->Velocity = Launch;
	M->SetMovementMode(MOVE_Falling);
	// (the first LeadDt of the flight now: the car that threw it moves on before this body's next movement step)
	if (LeadDt > 0.f)
	{
		FHitResult H;
		M->SafeMoveUpdatedComponent(Launch * LeadDt, GetActorQuat(), true, H);
	}
	LastEventNames += FString::Printf(TEXT("ram_knock:%.3f:%.3f:%.3f:%d "), Launch.X / 100.f, Launch.Y / 100.f, Launch.Z / 100.f, bDown ? 1 : 0);
	return 1;
}

void ARJCharacter::CrashEnterFall()
{
	// the face-up fall: A_CrashFallBack (6 s loop) or the fallback A_FallPose on the face-up pivot
	URJClipData* C = bCrashClips ? ClipFor("CrashFallBack") : ClipFor("FallPose");
	PlayClip(C, 0.f, 1.f, true, bCrashP47 ? Tu().CrashFallBlend : 0.3f);
	if (bCrashP47)
	{
		// P47-crash (rule 27 e): the transform's length after the hit stop
		CrashUnfoldT = float(GetWorld()->GetTimeSeconds() - CrashT0W) - CrashHitStopDur;
		LastEventNames += FString::Printf(TEXT("p47u=%.3f "), CrashUnfoldT);
	}
	PlayCueKey("crash_unfold");
	CrashSetPhase(3);
}

void ARJCharacter::CrashTouchdown(const FVector& ImpactVel)
{
	if (Mode != ERJMode::Crash || ((CrashPhase == 4 || CrashPhase == 5 || CrashPhase == 6) && !bKnockAir)) return;
	bKnockAir = false;   // (2B repair 3: a thrown body is down)
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	const float Vz = FMath::Max(-ImpactVel.Z, 0.f);
	const FVector Vh = CFlat(ImpactVel);
	CrashLandVz = Vz;
	// P45: on the ground while the emergency unfold still plays (a low / terrain crash, probe_pad t=47: A_LandBack cut in from the
	// jet pose = a 0.1 m pop and a touchdown chest_up -0.16): the unfold finishes standing on the ground (short slide, dust, the
	// landing cue), then A_KnockBack tips it onto its back and the back landing / lie / get-up follow as usual (phase 7 -> 4)
	if (CrashPhase <= 2 && !bCrashGroundUnfold && bCrashClips && ClipFor("KnockBack") && Clock.Clip == ClipFor("UnfoldFall"))
	{
		bCrashGroundUnfold = true;
		if (bCrashP47)
		{
			M->bCrashDrag = false;
			CrashTdRel = MeshPivot->GetRelativeRotation().Quaternion();
			CrashTdLoc = MeshPivot->GetRelativeLocation() - PivotOffset;
			CrashGuT = 0.f;
		}
		CrashSlideDir = Vh.GetSafeNormal(UE_SMALL_NUMBER, -GetActorForwardVector());
		CrashSlideV = FMath::Min(Vh.Size(), 2.f * T.CrashSlideMax / FMath::Max(T.CrashSlideTime, 0.05f));
		M->bRobotDrive = true; M->LockedSpeed = CrashSlideV; M->SteerScale = 0.f; M->DesiredDir = CrashSlideDir; M->bZeroBraking = false;
		M->FallSteer = FVector::ZeroVector; M->bFallDrag = false;
		const FVector Gp = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		Fx->Land(Gp, SurfaceAt(GetActorLocation()), FMath::Clamp(FMath::Sqrt(FMath::Max(Vz, 1.f) / 800.f), 0.6f, 2.f), Vz > T.HeavyMinVz, CrashYaw);
		const int32 Cue0 = Audio ? Audio->PlayedThisFrame.Len() : 0, Db0 = Audio ? Audio->CueDbThisFrame.Len() : 0;
		// P46-anim (low crash: the ground hit and the back landing ~1.6 s later both played crash_land): the ground hit during the
		// unfold is the lighter normal landing stack at a lower gain; the back landing keeps crash_land as the big one
		PlayCueKey("landing", FMath::Clamp(0.35f + Vz / 5000.f, 0.35f, 0.6f));
		if (!bInActorTick && Audio) { PendingCueNames += Audio->PlayedThisFrame.Mid(Cue0); PendingCueDb += Audio->CueDbThisFrame.Mid(Db0); }
		Kick(FMath::Clamp(0.6f + Vz / 2500.f, 0.6f, 2.f), FMath::Clamp(12.f + Vz / 100.f, 12.f, 45.f), FMath::Clamp(Vz / 4000.f, 0.2f, 0.6f));
		(bInActorTick ? LastEventNames : PendingEventNames) += TEXT("crash_ground touchdown ");
		UE_LOG(LogRJ, Display, TEXT("t=%.3f crash ground touchdown during the unfold vz=%.0f vh=%.0f (phase %d)"), WorldTime, Vz, Vh.Size(), CrashPhase);
		return;
	}
	// a crash is not a running landing: what is left of the horizontal speed (<= 8 m/s) is a short back slide (<= 2 m, dust)
	CrashSlideDir = Vh.GetSafeNormal(UE_SMALL_NUMBER, -GetActorForwardVector());
	CrashSlideV = FMath::Min(Vh.Size(), 2.f * T.CrashSlideMax / FMath::Max(T.CrashSlideTime, 0.05f));
	// 2B repair 3 (D54): a body thrown by the car slides on its back by the P47 law from its whole horizontal speed
	if (bKnockFly) CrashSlideV = FMath::Min(Vh.Size(), T.CrashSlideSpeedMax);
	if (bCrashP47)
	{
		// P47-crash (item 5): the slide on the back runs out by friction (mu g): its length grows with the horizontal speed at the touchdown
		CrashSlideV = FMath::Min(Vh.Size(), T.CrashSlideSpeedMax);
		M->bCrashDrag = false;
		// the actor yaw turns so A_LandBack's head (behind the actor) lies where the body's head is (a skim lands head first along
		// the path): the body stays where it is (the pivot keeps its world transform), the 0.3 s blend to the clip stays small
		const FVector Hh = CFlat(CrashHead).GetSafeNormal();
		if (!Hh.IsNearlyZero())
		{
			// (relative values only: this runs inside CharacterMovement's scoped move, where child world transforms are stale)
			const float NewYaw = (-Hh).Rotation().Yaw;
			const FQuat DQ = FRotator(0.f, NewYaw, 0.f).Quaternion().Inverse() * FRotator(0.f, CrashYaw, 0.f).Quaternion();
			MeshPivot->SetRelativeRotation(DQ * MeshPivot->GetRelativeRotation().Quaternion());
			MeshPivot->SetRelativeLocation(DQ.RotateVector(MeshPivot->GetRelativeLocation()));
			PivotOffset = DQ.RotateVector(PivotOffset);
			CrashYaw = NewYaw;
			SetActorRotation(FRotator(0.f, CrashYaw, 0.f));
		}
		CrashTdRel = MeshPivot->GetRelativeRotation().Quaternion();
		CrashTdLoc = MeshPivot->GetRelativeLocation() - PivotOffset;
		CrashLandClipPrev = 0.f;
		CrashLimbTdA = CrashLimbA;   // P47-repair: the limbs' hand-over to A_LandBack starts from here
		const FVector Tp = GetMesh()->GetBoneLocation(URJAnimInstance::TorsoBone);
		(bInActorTick ? LastEventNames : PendingEventNames) += FString::Printf(TEXT("p47td=%.0f;%.0f;%.0f;%.0f;%.0f;%.0f "), Tp.X, Tp.Y, Tp.Z, ImpactVel.X, ImpactVel.Y, ImpactVel.Z);
	}
	M->bRobotDrive = true; M->LockedSpeed = CrashSlideV; M->SteerScale = 0.f; M->DesiredDir = CrashSlideDir; M->bZeroBraking = false;
	M->FallSteer = FVector::ZeroVector; M->bFallDrag = false;
	LandKind = ERJLand::Back;
	LandVz = Vz; LandSpeedH = Vh.Size();
	CrashTdRel = MeshPivot->GetRelativeRotation().Quaternion();
	CrashTdLower = CrashLowerZ;
	if (bCrashClips) PlayClip(ClipFor("LandBack"), M->LastLandOvershoot * T.CrashLandRate, T.CrashLandRate, false, 0.1f);
	else if (bKnockdown) PlayClip(ClipFor("FallPose"), 0.f, 1.f, true, 0.15f);
	// dust ring + crack + debris scaled by vz
	{
		const FVector Gp = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		const float Scale = FMath::Clamp(FMath::Sqrt(FMath::Max(Vz, 1.f) / 800.f), 0.6f, 2.f);
		Fx->Land(Gp, SurfaceAt(GetActorLocation()), Scale, Vz > T.HeavyMinVz, CrashYaw);
	}
	const int32 Cue0 = Audio ? Audio->PlayedThisFrame.Len() : 0, Db0 = Audio ? Audio->CueDbThisFrame.Len() : 0;
	PlayCueKey("crash_land", FMath::Clamp(0.5f + Vz / 3000.f, 0.5f, 1.f));
	// P45: called from CharacterMovement's Landed (after this frame's tick): carry the cue / events into the next tick's row
	if (!bInActorTick && Audio) { PendingCueNames += Audio->PlayedThisFrame.Mid(Cue0); PendingCueDb += Audio->CueDbThisFrame.Mid(Db0); }
	Kick(FMath::Clamp(1.f + Vz / 1500.f, 1.f, 4.f), FMath::Clamp(20.f + Vz / 60.f, 20.f, 90.f), FMath::Clamp(Vz / 2500.f, 0.3f, 1.f));
	(bInActorTick ? LastEventNames : PendingEventNames) += TEXT("crash_land touchdown ");
	BounceZ = 0.f; BounceV = bCrashClips ? 0.f : FMath::Min(240.f, 60.f + Vz * 0.1f);
	UE_LOG(LogRJ, Display, TEXT("t=%.3f crash touchdown vz=%.0f vh=%.0f slide=%.0f (phase was %d)"), WorldTime, Vz, Vh.Size(), CrashSlideV, CrashPhase);
	CrashSetPhase(4);
}

void ARJCharacter::CrashGetUp()
{
	URJClipData* G = bCrashClips ? ClipFor("GetupBack") : nullptr;
	if (G) PlayClip(G, 0.f, 1.f, false, 0.15f);
	else
	{
		// fallback: the absorb of A_LandHeavy rising while the pivot turns upright
		URJClipData* H = ClipFor("LandHeavy");
		PlayClip(H, H ? H->GetLength() * 0.25f : 0.f, 0.8f, false, 0.2f);
	}
	PlayCueKey("getup_back");
	CrashSetPhase(6);
}

void ARJCharacter::CrashEnd()
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	CrashPhase = 0; bKnockdown = false; bKnockFly = false; bKnockAir = false;
	CrashLowerZ = 0.f; CrashUprightA = 1.f;
	const bool bWasP47 = bCrashP47;
	bCrashP47 = false; CrashLimbA = 0.f; M->bCrashDrag = false;   // P47-crash
	if (URJAnimInstance* An = RJAnim()) An->Pose.CrashLimbW = 0.f;
	M->LockedSpeed = -1.f; M->SteerScale = 1.f; M->bZeroBraking = false; M->HeadingDir = GetActorForwardVector();
	LandKind = ERJLand::None;
	if (Combat) Combat->SetInvulnerable(T.GetUpInvuln);
	LastEventNames += TEXT("getup ");
	// the get-up's carrier has brought the root under A_Idle's: no leftover walk unless the stick is held
	if (MoveWorld().Size() < 0.1f) { M->Velocity = FVector(0.f, 0.f, M->Velocity.Z); M->DesiredSpeed = 0.f; M->DesiredDir = FVector::ZeroVector; }
	// P46-repair (critic_controls: with the stick held the get-up handed over to A_Run at once, the run weight left over from
	// before the crash): the locomotion takes over from a walk (the get-up's carrier speed), the turn eased (GetUpEaseT)
	else
	{
		LocoRunW = 0.f; GetUpEaseT = bWasP47 ? 1.2f : 0.7f; GetUpEaseLong = bWasP47;   // P47-crash: longer eased turn after a crash
		// P47-crash (item 5; with the stick held the left foot skidded 2.2 m in 0.12 s: the walk was entered mid-stride at the carrier's
		// 1.3 m/s): the hand-off is a start from the idle stance (A_GetUpBack ends in A_Idle's pose): the start step logic plants one
		// foot and swings the other
		if (bWasP47) { M->Velocity = FVector(0.f, 0.f, M->Velocity.Z); M->DesiredSpeed = 0.f; }
	}
	SetMode(ERJMode::Land);   // EndLandingInPlace: idle when still, else the locomotion
	bLandLoco = false; bWallStagger = false;
	EndLandingInPlace();
}

void ARJCharacter::TickCrash(float Dt)
{
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	CrashPhaseT += Dt;
	const float TwistA = CSmooth((ModeTime - T.CrashHitStop) / FMath::Max(CrashTwistDur, 0.05f));
	if (bCrashP47 && !bKnockdown)
	{
		// P47-crash: the turn to back-first follows the emergency unfold (world time after the hit stop)
		CrashUnfoldA = FMath::Clamp(float(GetWorld()->GetTimeSeconds() - CrashT0W - CrashHitStopDur) / FMath::Max(T.CrashUnfoldTime, 0.05f), 0.f, 1.f);
		static const bool bLogOn = FString(FCommandLine::Get()).Contains(TEXT("-rjlog="));
		if (bLogOn && !bAI) CrashP47Log();
	}
	if (!bUnfoldRobotShape && CrashPhase >= 1 && CrashPhase <= 3)
	{
		const FVector C0 = CentroidWorld();
		bUnfoldRobotShape = M->TryResize(T.CapsuleRadius, T.CapsuleHalfHeight, TEXT("RJ_RobotPawn"));
		AbsorbJump(C0);
	}
	// impact -> emergency unfold -> face-up fall: the attitude goes from the impact orientation to face-up (fallback) /
	// upright (the crash clips carry the face-up body) the short way over the twist; no air steering
	if (CrashPhase >= 1 && CrashPhase <= 3)
	{
		M->FallSteer = FVector::ZeroVector;
		M->bFallDrag = !bCrashP47; M->bCrashDrag = bCrashP47 && !bCrashGroundUnfold; M->FallGravityScale = 1.f;   // P47-crash: the spread body's drag
		const FQuat YawQ = FRotator(0.f, CrashYaw, 0.f).Quaternion();
		const FQuat Rel0 = YawQ.Inverse() * CrashAtt0;
		const FQuat RelT = bCrashClips ? FQuat::Identity : SupineRel;
		Att = YawQ * FQuat::Slerp(Rel0, RelT, TwistA);
		SetActorRotation(FRotator(0.f, CrashYaw, 0.f));
		FallTime += Dt;
		if (CrashPhase == 1 && ModeTime >= T.CrashHitStop) CrashSetPhase(2);
		if (bCrashGroundUnfold)
		{
			// P45: the unfold finishing on the ground: the slide runs out, then the knock-back (A_KnockBack ends in A_LandBack
			// frame 0 on the back; its carrier moves the actor backward)
			CrashSlideV = FMath::Max(CrashSlideV - 2.f * T.CrashSlideMax / FMath::Max(T.CrashSlideTime * T.CrashSlideTime, 0.01f) * Dt, 0.f);
			M->bRobotDrive = true; M->LockedSpeed = CrashSlideV; M->DesiredDir = CrashSlideDir; M->SteerScale = 0.f;
			if (CrashPhase == 2 && (Clock.bFinished || Clock.Clip != ClipFor("UnfoldFall")))
			{
				URJClipData* K = ClipFor("KnockBack");
				CrashSlideDir = -GetActorForwardVector(); CrashSlideV = FMath::Abs(K->CarrierSpeed);
				CrashUprightA = 1.f;
				PlayClip(K, 0.f, 1.f, false, 0.2f);
				LastEventNames += TEXT("knockdown ");
				CrashSetPhase(7);
			}
			return;
		}
		if (CrashPhase == 2 && (Clock.bFinished || Clock.Clip != ClipFor("UnfoldFall"))) CrashEnterFall();
		// Q6 (default off): a transform press re-folds in the air once the robot stands alone
		if (T.bCrashRefoldInAir && In.bTransform && CrashPhase == 3) { CrashPhase = 0; EnterFall(false); RequestFold(); return; }
		// (touchdown: ARJCharacter::Landed -> CrashTouchdown)
		return;
	}
	if (CrashPhase == 7 && bKnockFly)
	{
		// 2B repair 3 (D54): thrown by the car: ballistic (no ground drive, no air steering); the clip tips it onto its back and holds;
		// the touchdown is the movement's landing (CrashTouchdown)
		M->bRobotDrive = false; M->FallSteer = FVector::ZeroVector; M->bFallDrag = false; M->bCrashDrag = false;
		if (!ClipFor("KnockBack")) CrashUprightA = 1.f - CSmooth(CrashPhaseT / 0.55f);
		if (!M->IsFalling() && !bKnockAir) CrashTouchdown(M->Velocity);
		return;
	}
	if (CrashPhase == 7)
	{
		// knockdown stagger: slide back, tip over onto the back (fallback: the pivot), then the back landing
		if (!ClipFor("KnockBack")) CrashSlideV = FMath::Max(CrashSlideV - 800.f * Dt, 0.f);
		M->LockedSpeed = CrashSlideV; M->DesiredDir = CrashSlideDir; M->SteerScale = 0.f;
		const float Len = ClipFor("KnockBack") ? Clock.Length() : 0.55f;
		if (!ClipFor("KnockBack")) CrashUprightA = 1.f - CSmooth(CrashPhaseT / Len);
		if (CrashPhaseT >= Len) { CrashUprightA = 0.f; CrashTouchdown(FVector(0.f, 0.f, -400.f)); }
		return;
	}
	// back landing: slide out (<= 2 m within CrashSlideTime), then lie, then the get-up
	// P47-crash (item 5): the slide decelerates by friction (mu g)
	// P47-repair: + the ploughing / tumbling loss k v^2 (a fast touchdown sheds speed quickly, the slide still grows with the speed)
	if ((bCrashP47 && !bKnockdown) || bKnockFly) CrashSlideV = FMath::Max(CrashSlideV - (T.CrashSlideMu * 980.f + T.CrashSlideDragK * CrashSlideV * CrashSlideV) * Dt, 0.f);
	else CrashSlideV = FMath::Max(CrashSlideV - 2.f * T.CrashSlideMax / FMath::Max(T.CrashSlideTime * T.CrashSlideTime, 0.01f) * Dt, 0.f);
	M->bRobotDrive = true; M->LockedSpeed = CrashSlideV; M->DesiredDir = CrashSlideDir; M->SteerScale = 0.f;
	if (CrashSlideV <= 0.f) { M->LockedSpeed = -1.f; M->DesiredSpeed = 0.f; M->DesiredDir = FVector::ZeroVector; }
	SetActorRotation(FRotator(0.f, CrashYaw, 0.f));
	if (!bCrashClips && !bKnockdown) CrashUprightA = 0.f;
	const bool bPress = In.bTransform || In.bJump || In.Move.Size() > 0.3f;
	if (CrashPhase == 4)
	{
		// P47-crash (item 7): a lighter thud when A_LandBack's bounce brings the back down again (clip 0.30 s), hard landings only
		if (bCrashP47 && bCrashClips && Clock.Clip == ClipFor("LandBack"))
		{
			if (CrashLandClipPrev < 0.30f && Clock.T >= 0.30f && CrashLandVz > 1200.f)
				PlayCueKey("landing", FMath::Clamp(0.2f + CrashLandVz / 15000.f, 0.2f, 0.45f));
			CrashLandClipPrev = Clock.T;
		}
		const float Len = bCrashClips ? Clock.Length() / FMath::Max(T.CrashLandRate, 0.1f) : T.CrashLandTime;
		if (CrashPhaseT >= Len || (bCrashClips && Clock.bFinished)) CrashSetPhase(5);
		return;
	}
	if (CrashPhase == 5)
	{
		// P47-crash: the get-up waits until the slide has run out
		if ((CrashPhaseT >= T.CrashLieTime || bPress) && (!bCrashP47 || bKnockdown || CrashSlideV <= 0.f) && !(bKnockFly && (bKnockAir || CrashSlideV > 0.f))) CrashGetUp();
		return;
	}
	if (CrashPhase == 6)
	{
		const bool bClip = bCrashClips && Clock.Clip == ClipFor("GetupBack");
		const float Len = bClip ? Clock.Length() : T.CrashGetUpTime;
		if (!bClip) CrashUprightA = CSmooth(CrashPhaseT / (Len * 0.7f));
		else
		{
			// A_GetUpBack's carrier moves the root 2.6 m forward (+1.29 m/s, from under the lying body to A_Idle's root)
			M->bRobotDrive = true; M->LockedSpeed = FMath::Max(Clock.Clip->CarrierSpeed, 0.f); M->DesiredDir = GetActorForwardVector(); M->SteerScale = 0.f;
		}
		// input returns from the clip's run_ok / can_move event (else the last CrashGetUpInputT s): a held stick blends into
		// the walk / run
		const float RunOk = bClip ? Clock.Clip->EventTime(TEXT("run_ok"), Clock.Clip->EventTime(TEXT("can_move"), Len - T.CrashGetUpInputT)) : Len - T.CrashGetUpInputT;
		const bool bLate = CrashPhaseT >= RunOk;
		if ((bLate && MoveWorld().Size() > 0.1f) || CrashPhaseT >= Len || (bClip && Clock.bFinished)) CrashEnd();
		return;
	}
	// unknown phase: recover
	CrashEnd();
}

void ARJCharacter::CrashPose(float Dt)
{
	// the mesh pivot in Crash / Dead (called from TickModes instead of the jet / identity attitude)
	const URJTuning& T = Tu();
	const FQuat YawQ = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion();
	FQuat Rel = FQuat::Identity;
	float Lower = 0.f;
	const float LieZ = -(T.CapsuleHalfHeight - T.CrashBackHeight - 80.f);   // fallback: the face-up body's centroid ~1.8 m up
	if (Mode == ERJMode::Dead)
	{
		Rel = DeadRel;
	}
	else if (CrashPhase >= 1 && CrashPhase <= 3 && bCrashP47)
	{
		CrashP47Air(Dt);   // P47-crash: sets the pivot itself
		return;
	}
	else if (CrashPhase >= 1 && CrashPhase <= 3)
	{
		Rel = YawQ.Inverse() * Att;
		if (!bCrashClips)
		{
			// lower the face-up body as the twist turns it (so it lies on the ground at the touchdown)
			const float A = CSmooth((ModeTime - T.CrashHitStop) / FMath::Max(CrashTwistDur, 0.05f));
			Lower = LieZ * A;
		}
	}
	else
	{
		if (!bCrashClips || (bKnockdown && !ClipFor("KnockBack") && CrashPhase == 7))
		{
			// fallback poses: face-up (CrashUprightA 0) <-> upright (1), lowered with it; a small bounce at the touchdown
			Rel = FQuat::Slerp(SupineRel, FQuat::Identity, CrashUprightA);
			Lower = LieZ * (1.f - CrashUprightA);
			if (BounceV != 0.f || BounceZ > 0.f)
			{
				BounceV -= 980.f * Dt; BounceZ += BounceV * Dt;
				if (BounceZ <= 0.f) { BounceZ = 0.f; BounceV = 0.f; }
			}
			Lower += BounceZ;
		}
		// the touchdown can come before the twist finished (low impacts): blend from the touchdown pivot over 0.3 s
		if (CrashPhase == 4 && CrashPhaseT < 0.3f)
		{
			const float A = CSmooth(CrashPhaseT / 0.3f);
			Rel = FQuat::Slerp(CrashTdRel, Rel, A);
			Lower = FMath::Lerp(CrashTdLower, Lower, A);
		}
	}
	CrashLowerZ = Lower;
	MeshPivot->SetRelativeRotation(Rel);
	FVector Loc = FVector(0.f, 0.f, Lower);
	if (bCrashP47 && Mode == ERJMode::Crash)
	{
		// P47-crash: the pivot location the fall held (about the centroid) blends out with the touchdown's rotation blend; the
		// limbs hand over to A_LandBack over 0.2 s
		if (CrashPhase == 4 && CrashPhaseT < 0.3f) Loc = FMath::Lerp(CrashTdLoc, Loc, CSmooth(CrashPhaseT / 0.3f));
		// P47-repair (rule 27 h: a foot 30 m/s over the torso at the end of the linear 0.2 s hand-over): smoothstep over CrashLimbOutTime
		if (CrashPhase == 4) CrashLimbA = FMath::Min(CrashLimbA, CrashLimbTdA * (1.f - CSmooth(CrashPhaseT / FMath::Max(T.CrashLimbOutTime, 0.05f))));
		else CrashLimbA = FMath::Max(CrashLimbA - Dt / 0.2f, 0.f);
		if (URJAnimInstance* An = RJAnim()) An->Pose.CrashLimbW = CrashLimbA * FMath::Lerp(T.CrashLimbWeight, 1.f, CrashSkimS);
	}
	MeshPivot->SetRelativeLocation(PivotOffset + Loc);
}

// ================================================================================================ P47 crash physics (p47_crash)
static FVector TurnToward(const FVector& From, const FVector& To, float MaxRad, float Frac)
{
	// From turned toward To (both unit) by Frac of the angle, at most MaxRad
	const float Ang = FMath::Acos(FMath::Clamp(FVector::DotProduct(From, To), -1.f, 1.f));
	if (Ang < 1e-4f) return To;
	const float Step = FMath::Min(Ang * FMath::Clamp(Frac, 0.f, 1.f), MaxRad);
	FVector Ax = FVector::CrossProduct(From, To);
	if (Ax.SizeSquared() < 1e-10f) Ax = FVector::CrossProduct(From, FMath::Abs(From.Z) < 0.9f ? FVector::UpVector : FVector::ForwardVector);
	return FQuat(Ax.GetSafeNormal(), Step).RotateVector(From).GetSafeNormal();
}

// Lambo finish (transforms T3 b): From turned toward To about Axis (From and To across Axis) by Frac of the signed angle, at most MaxRad;
// a target exactly opposite turns the positive way (TurnToward's fallback axis lies in the plane of a head and a target on opposite
// sides of a back in that plane: the head never turned)
static FVector TurnAbout(const FVector& From, const FVector& To, const FVector& Axis, float MaxRad, float Frac)
{
	const FVector A = Axis.GetSafeNormal();
	const float Ang = FMath::Atan2(FVector::DotProduct(FVector::CrossProduct(From, To), A), FVector::DotProduct(From, To));
	if (FMath::Abs(Ang) < 1e-4f) return To;
	const float Step = (Ang < 0.f ? -1.f : 1.f) * FMath::Min(FMath::Abs(Ang) * FMath::Clamp(Frac, 0.f, 1.f), MaxRad);
	return FQuat(A, Step).RotateVector(From).GetSafeNormal();
}

float ARJCharacter::CrashHeadTurnMaxDeg() const { return Tu().CrashHeadMaxDeg; }

FQuat ARJCharacter::CrashTorsoFrameQ(const FVector& Back, const FVector& Head)
{
	if (!bCrashAxes)
	{
		// the chest / spine axes in TORSO-local space: the reference pose's mesh +Y (forward) and +Z (up) (as GetChestUp)
		USkeletalMeshComponent* SK = GetMesh();
		const int32 Ti = SK && SK->GetSkeletalMeshAsset() ? SK->GetBoneIndex(URJAnimInstance::TorsoBone) : INDEX_NONE;
		if (Ti != INDEX_NONE)
		{
			const FReferenceSkeleton& Ref = SK->GetSkeletalMeshAsset()->GetRefSkeleton();
			FTransform RefCS = FTransform::Identity;
			for (int32 i = Ti; i != INDEX_NONE; i = Ref.GetParentIndex(i)) RefCS = RefCS * Ref.GetRefBonePose()[i];
			CrashAxC = RefCS.GetRotation().Inverse().RotateVector(FVector(0.f, 1.f, 0.f));
			CrashAxH = RefCS.GetRotation().Inverse().RotateVector(FVector(0.f, 0.f, 1.f));
			bCrashAxes = true;
		}
	}
	const FQuat QW = FRotationMatrix::MakeFromXZ(-Back, Head).ToQuat();
	const FQuat QL = FRotationMatrix::MakeFromXZ(CrashAxC, CrashAxH).ToQuat();
	return (QW * QL.Inverse()).GetNormalized();
}

void ARJCharacter::CrashP47Air(float Dt)
{
	// P47-crash items 2-4 (JC P46: "bounce and then turn humanoid, arms and legs facing away from the direction the body is
	// traveling"; "if the player hits the building straight on, then should bounce and fall straight down"): kinematic torso on the
	// physical trajectory, back-first, with physically driven trailing limbs
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	USkeletalMeshComponent* SK = GetMesh();
	const FVector Up(0.f, 0.f, 1.f);
	const FQuat YawQ = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion();
	const FTransform MeshRel = SK->GetRelativeTransform();
	const FVector Cp = MeshRel.TransformPosition(PosedCentroidLocal());   // the posed centroid in pivot space

	// the unfold finishing on the ground (a low / terrain crash): the pivot eases to upright (the knock-back follows)
	if (bCrashGroundUnfold)
	{
		CrashGuT = FMath::Max(CrashGuT, 0.f) + Dt;
		const float A = CSmooth(CrashGuT / 0.25f);
		MeshPivot->SetRelativeRotation(FQuat::Slerp(CrashTdRel, FQuat::Identity, A));
		MeshPivot->SetRelativeLocation(PivotOffset + FMath::Lerp(CrashTdLoc, FVector::ZeroVector, A));
		CrashLimbA = FMath::Max(CrashLimbA - Dt / 0.2f, 0.f);
		if (URJAnimInstance* An = RJAnim()) An->Pose.CrashLimbW = CrashLimbA * FMath::Lerp(T.CrashLimbWeight, 1.f, CrashSkimS);
		return;
	}

	// ---- item 3: the back-first frame ----
	const FVector V = M->Velocity;
	const float Sp = V.Size();
	FVector Vd = Sp > 300.f ? V / Sp : CrashBack;
	// a ground / terrain hit (the surface faces up): the back follows the travel but always toward the ground (a bounce straight up
	// off the ground must not turn the body face down; it falls back onto its back)
	// P47-repair: tilted CrashGroundBackTiltDeg below the travel (the skim lies on its back; was 15 m/s down = nearly upright)
	if (FMath::Abs(CrashWallN.Z) >= 0.7f) Vd = CrashGroundBackRef(V, T.CrashGroundBackTiltDeg);
	// the last CrashGroundAlignTime s before the predicted touchdown the back turns to straight down (the back lands first)
	// (Lambo finish, transforms T3 b: CrashBallisticAlign (the car) counts down the touchdown time with gravity, also while the body still
	// rises: height / sink speed saw the car's 30 m/s hop land 0.36 s after predicting 0.93 s, and the back turned only in the last 0.25 s)
	float TgBall = -1.f;
	if (CrashBallisticAlign() && LastAGL < 100000.f && CrashPhase == 3)
	{
		const float G = FMath::Max(FMath::Abs(M->GetGravityZ()), 1.f);
		TgBall = (V.Z + FMath::Sqrt(FMath::Max(V.Z * V.Z + 2.f * G * FMath::Max(LastAGL, 0.f), 0.f))) / G;
	}
	if (TgBall >= 0.f || (-V.Z > 100.f && LastAGL < 100000.f && CrashPhase == 3))
	{
		const float Tg = TgBall >= 0.f ? TgBall : FMath::Max(LastAGL, 0.f) / -V.Z;
		const float W = CSmooth(1.f - Tg / FMath::Max(T.CrashGroundAlignTime, 0.05f));
		// P47-repair: a ground / terrain skim aligns to 50 deg below its travel (back.z ~ -0.77: the back still lands first) instead of
		// straight down (straight down put the head ahead of the body and swung the arms forward, in front of the travel)
		FVector Dn = -Up;
		if (FMath::Abs(CrashWallN.Z) >= 0.7f)
		{
			const FVector Hd = FVector(V.X, V.Y, 0.f).GetSafeNormal();
			if (!Hd.IsNearlyZero()) Dn = (Hd * FMath::Cos(FMath::DegreesToRadians(50.f)) - Up * FMath::Sin(FMath::DegreesToRadians(50.f))).GetSafeNormal();
		}
		if (W > 0.f) Vd = TurnToward(Vd, Dn, PI, W);
		CrashAlignW = W;
	}
	else CrashAlignW = 0.f;
	if (CrashBack.IsNearlyZero()) CrashBack = Vd;
	else CrashBack = TurnToward(CrashBack, Vd, FMath::DegreesToRadians(T.CrashBackMaxDeg) * Dt, 1.f - FMath::Exp(-T.CrashBackRate * Dt));
	// the head: about the velocity axis, toward "away from the surface / up" (the surface normal + up, across the back); continuous
	{
		// (a wall: its normal + up -> lying, the head points away from the wall = behind the actor, as A_LandBack has it; terrain /
		// a flat hit: up, leaning back against the travel -> lying, the head points back along the path = behind the actor too)
		const FVector Nw = CrashWallN.GetSafeNormal();
		FVector Hs = FMath::Abs(Nw.Z) < 0.7f ? Nw + Up : 2.f * Up - FRotator(0.f, CrashYaw, 0.f).Vector();
		// P47-repair (check v11 terrain: limbs trailing on 8 % of the skim; with the spine along a nearly horizontal travel the
		// shoulders (head ahead) or the hips (head behind) always lead): a ground / terrain skim turns the spine across the travel
		// (head to the side it already leans to), so the arms and the legs can all trail
		if (FMath::Abs(Nw.Z) >= 0.7f)
		{
			const FVector Hd = FVector(V.X, V.Y, 0.f).GetSafeNormal();
			if (!Hd.IsNearlyZero())
			{
				FVector L = FVector::CrossProduct(Up, Hd);
				if (!CrashHead.IsNearlyZero() && FVector::DotProduct(L, CrashHead) < 0.f) L = -L;
				Hs = L + 0.25f * Up;
			}
		}
		Hs -= FVector::DotProduct(Hs, CrashBack) * CrashBack;
		FVector Hp = CrashHead - FVector::DotProduct(CrashHead, CrashBack) * CrashBack;
		const bool bHs = Hs.SizeSquared() > 0.01f;
		if (Hp.SizeSquared() < 0.01f)
		{
			Hp = bHs ? Hs : FVector::CrossProduct(CrashBack, FMath::Abs(CrashBack.Z) < 0.9f ? Up : FVector::ForwardVector);
			CrashHead = Hp.GetSafeNormal();
		}
		else
		{
			Hp.Normalize();
			// (Lambo finish, transforms T3 b: CrashHeadAboutBack (the car) turns the head about the back axis, at CrashHeadTurnMaxDeg)
			if (bHs && CrashHeadAboutBack())
				CrashHead = TurnAbout(Hp, Hs.GetSafeNormal(), CrashBack, FMath::DegreesToRadians(CrashHeadTurnMaxDeg()) * Dt, 1.f - FMath::Exp(-10.f * Dt));
			else
				CrashHead = bHs ? TurnToward(Hp, Hs.GetSafeNormal(), FMath::DegreesToRadians(T.CrashHeadMaxDeg) * Dt, 1.f - FMath::Exp(-10.f * Dt)) : Hp;
			CrashHead = (CrashHead - FVector::DotProduct(CrashHead, CrashBack) * CrashBack).GetSafeNormal(UE_SMALL_NUMBER, Hp);
		}
	}

	// ---- the pivot: the TORSO held on the frame (its clip rotation in pivot space cancelled), turning about the posed centroid ----
	const int32 Ti = SK->GetBoneIndex(URJAnimInstance::TorsoBone);
	const TArray<FTransform>& CSX = SK->GetComponentSpaceTransforms();
	// the TORSO's rotation in pivot space that the frame compensates: the clip's own, low-passed (0.08 s) so the pivot does not whirl
	// to cancel the emergency unfold's fast torso motion (at x3 the film's torso turns ~180 deg in ~0.1 s) but follows the 0.25 s
	// crossfade into the fall clip
	if (Ti != INDEX_NONE && CSX.IsValidIndex(Ti))
	{
		const FQuat K = (MeshRel.GetRotation() * CSX[Ti].GetRotation()).GetNormalized();
		if (!bCrashKref) { CrashKref = K; bCrashKref = true; }
		// P47-repair (check v11 terrain: the torso lagged its frame by up to ~40 deg in the 0.25 s crossfade into the fall clip, half
		// of a 0.5 s skim): once the unfold is done the reference follows the clip at 0.02 s
		else CrashKref = FQuat::Slerp(CrashKref, K, 1.f - FMath::Exp(-Dt / (CrashUnfoldA >= 1.f ? 0.02f : 0.08f))).GetNormalized();
	}
	const FQuat QpBack = (YawQ.Inverse() * CrashTorsoFrameQ(CrashBack, CrashHead) * CrashKref.Inverse()).GetNormalized();
	const FQuat Qp0 = (YawQ.Inverse() * CrashAtt0).GetNormalized();
	const float A = CSmooth(CrashUnfoldA);
	FQuat Qp = FQuat::Slerp(Qp0, QpBack, A).GetNormalized();
	// the pivot turns <= 900 deg/s (a near-180 deg turn from the jet's attitude could pick the other way round from one frame to
	// the next: a 45 deg step)
	if (bCrashQpPrev)
	{
		const float MaxA = FMath::DegreesToRadians(900.f) * FMath::Max(Dt, 1e-4f);
		const float Ang = CrashQpPrev.AngularDistance(Qp);
		if (Ang > MaxA) Qp = FQuat::Slerp(CrashQpPrev, Qp, MaxA / Ang).GetNormalized();
	}
	CrashQpPrev = Qp; bCrashQpPrev = true;
	const FVector Anchor = FMath::Lerp(CrashC0, CrashCT, A);
	MeshPivot->SetRelativeRotation(Qp);
	MeshPivot->SetRelativeLocation(PivotOffset + Anchor - Qp.RotateVector(Cp));

	// ---- item 4: limb dynamics (after the unfold): each limb a damped pendulum pushed by the air to trail the motion ----
	URJAnimInstance* An = RJAnim();
	static const FName Roots[4] = { URJAnimInstance::UpperArmL, URJAnimInstance::UpperArmR, URJAnimInstance::ThighL, URJAnimInstance::ThighR };
	static const FName Ends[4] = { URJAnimInstance::HandL, URJAnimInstance::HandR, URJAnimInstance::FootL, URJAnimInstance::FootR };
	// (they start in the second half of the unfold, so the limbs already trail when it ends)
	if ((CrashPhase == 3 || CrashUnfoldA >= 0.5f) && !bCrashLimbInit)
	{
		for (int32 i = 0; i < 4; ++i)
		{
			CrashLimbD[i] = (SK->GetBoneLocation(Ends[i]) - SK->GetBoneLocation(Roots[i])).GetSafeNormal(UE_SMALL_NUMBER, -CrashBack);
			// the hit throws each limb: an initial swing (rad/s) across it, growing with the impact's normal speed (<= 3 rad/s)
			FVector Px = FVector::CrossProduct(CrashLimbD[i], CrashBack);
			if (Px.SizeSquared() < 1e-4f) Px = FVector::CrossProduct(CrashLimbD[i], Up);
			const float Kick = FMath::Min(0.012f * CrashImpactVn, 3.f) * (i % 2 == 0 ? 1.f : -1.f) * (i < 2 ? 1.f : 0.7f);
			CrashLimbU[i] = Px.GetSafeNormal() * Kick;
		}
		bCrashLimbInit = true; CrashLimbA = 0.f;
		bCrashLimbToTau = CrashLimbStartTrailing();   // Lambo finish: the car robot's limbs start on their trailing direction (the jet: false)
	}
	if (bCrashLimbInit)
	{
		CrashLimbA = FMath::Min(CrashLimbA + Dt / CrashLimbEaseTime(), 1.f);   // (Lambo finish: the jet 0.25 s, the car robot its own)
		const FVector Chest = -CrashBack;
		const FVector Side = FVector::CrossProduct(CrashHead, Chest).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
		const FVector TorsoP = SK->GetBoneLocation(URJAnimInstance::TorsoBone);
		const FVector VdL = Sp > 300.f ? V / Sp : CrashBack;   // P47-repair: the travel direction (the air pushes the limbs along -VdL)
		// P47-repair: how much of a fast ground skim this is (0 at <= 10 m/s horizontal, 1 at >= 30 m/s; a wall fall 0): a skim drives the
		// limbs fully and pushes them harder downstream (a slow ground hit keeps the gentle P47 trailing: no fast sweep as they ease in)
		if (FMath::Abs(CrashWallN.Z) >= 0.7f) CrashSkimS = FMath::Clamp((FVector(V.X, V.Y, 0.f).Size() - 1000.f) / 2000.f, 0.f, 1.f);
		FVector SideP = Side - FVector::DotProduct(Side, VdL) * VdL;
		SideP = SideP.SizeSquared() > 0.04f ? SideP.GetSafeNormal() : Side;
		const float Sm = Sp / 100.f;
		const float W = FMath::Min(T.CrashLimbW0 + T.CrashLimbWv * Sm, T.CrashLimbWMax);
		// turbulence grows with the airspeed, plus the hit's shock (the limbs keep flailing after a harder impact; decays over ~0.8 s)
		const float Tm0 = float(GetWorld()->GetTimeSeconds() - CrashT0W);
		// P47-repair (check v11: the fall looked the same at any speed): the shock's time constant grows with the impact's normal speed
		const float ShockTau = FMath::Max(T.CrashLimbShockTau0 + T.CrashLimbShockTauV * CrashImpactVn, 0.1f);
		const float Fl = FMath::Min(T.CrashLimbFlail * Sm + T.CrashLimbShock * CrashImpactVn * FMath::Exp(-Tm0 / ShockTau), T.CrashLimbFlailMax);
		const float Tm = float(GetWorld()->GetTimeSeconds() - CrashT0W);
		const float Sub = FMath::Min(Dt, 1.f / 30.f);
		for (int32 i = 0; i < 4; ++i)
		{
			// the side this limb hangs on (from the bones), the spread-eagle trailing direction for it
			const float Sg = FVector::DotProduct(SK->GetBoneLocation(Roots[i]) - TorsoP, Side) >= 0.f ? 1.f : -1.f;
			// P47-repair (check v11 terrain: on a skim one shoulder led the travel and its hand stayed ahead): the sideways spread
			// only across the travel, plus the air's push downstream (-v; stronger on a ground skim, where the torso leans only ~45 deg
			// back from the travel and a shoulder leads): every limb trails (a fall straight down: as before)
			FVector Tau = (i < 2 ? (Chest * 1.0f + SideP * Sg * 0.75f + CrashHead * 0.35f) : (Chest * 0.8f + SideP * Sg * 0.45f - CrashHead * 0.8f)) - VdL * FMath::Lerp(0.6f, 2.5f, CrashSkimS);
			Tau = Tau.GetSafeNormal();
			// before the touchdown the limbs come up off the ground (the back lands first): toward up as the ground align grows
			if (CrashAlignW > 0.f) Tau = (Tau + Up * (1.5f * CrashAlignW)).GetSafeNormal();
			if (bCrashLimbToTau) { CrashLimbD[i] = Tau; CrashLimbU[i] = FVector::ZeroVector; }   // (eased in by CrashLimbA from the clip's pose)
			FVector P1 = FVector::CrossProduct(CrashLimbD[i], Chest);
			if (P1.SizeSquared() < 1e-4f) P1 = Side;
			P1.Normalize();
			const FVector P2 = FVector::CrossProduct(CrashLimbD[i], P1);
			const float n1 = FMath::Sin(2.3f * Tm + i * 1.7f) + 0.6f * FMath::Sin(5.9f * Tm + i * 2.9f);
			const float n2 = FMath::Cos(3.1f * Tm + i * 0.9f) + 0.5f * FMath::Sin(7.3f * Tm + i * 4.1f);
			const FVector F = Fl * (n1 * P1 + n2 * P2) * 0.6f;
			// integrate (sub-stepped at <= 1/30 s for stability)
			for (float Left = Dt; Left > 1e-5f; Left -= Sub)
			{
				const float h = FMath::Min(Sub, Left);
				// a rotational spring: the pull along the great circle to Tau grows with the angle (no stall when the limb starts
				// pointing away from Tau)
				const float Cs = FMath::Clamp(FVector::DotProduct(CrashLimbD[i], Tau), -1.f, 1.f);
				FVector Dir = Tau - Cs * CrashLimbD[i];
				if (Dir.SizeSquared() < 1e-6f) Dir = P1;
				const FVector Acc = W * W * FMath::Acos(Cs) * Dir.GetSafeNormal() - 2.f * T.CrashLimbZeta * W * CrashLimbU[i] + F;
				CrashLimbU[i] += Acc * h;
				CrashLimbD[i] = (CrashLimbD[i] + CrashLimbU[i] * h).GetSafeNormal(UE_SMALL_NUMBER, Tau);
				CrashLimbU[i] -= FVector::DotProduct(CrashLimbU[i], CrashLimbD[i]) * CrashLimbD[i];
				CrashLimbU[i] = CrashLimbU[i].GetClampedToMaxSize(4.f);   // <= 4 rad/s (a 4 m limb tip <= 16 m/s on its own)
			}
		}
		bCrashLimbToTau = false;
		if (An)
		{
			const FQuat CQ = SK->GetComponentQuat();
			for (int32 i = 0; i < 4; ++i) An->Pose.CrashLimbDirCS[i] = CQ.Inverse().RotateVector(CrashLimbD[i]);
		}
	}
	// (P47-repair: a ground skim drives the limbs fully: the clip's 15 % kept a forward shoulder's hand ahead of the torso)
	if (An) An->Pose.CrashLimbW = CrashLimbA * FMath::Lerp(T.CrashLimbWeight, 1.f, CrashSkimS);
}

void ARJCharacter::CrashP47Log()
{
	// p47=phase;torso xyz;vel xyz;back xyz;head xyz;HAND_L, HAND_R, FOOT_L, FOOT_R relative to the torso (xyz each);ground z under the
	// capsule;limb weight;unfold progress (world positions of the last evaluated pose: the start of this frame)
	USkeletalMeshComponent* SK = GetMesh();
	const int32 Ti = SK->GetBoneIndex(URJAnimInstance::TorsoBone);
	if (Ti == INDEX_NONE) return;
	CrashTorsoFrameQ(FVector(0.f, 0.f, -1.f), FVector(1.f, 0.f, 0.f));   // (the axes)
	const FTransform Tw = SK->GetBoneTransform(Ti);
	const FVector Tp = Tw.GetLocation();
	const FVector Chest = Tw.GetRotation().RotateVector(CrashAxC).GetSafeNormal();
	const FVector Head = Tw.GetRotation().RotateVector(CrashAxH).GetSafeNormal();
	const FVector V = RJMove()->Velocity;
	const float GroundZ = GetActorLocation().Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - (LastAGL < 100000.f ? LastAGL : 100000.f);
	FString S = FString::Printf(TEXT("p47=%d;%.1f;%.1f;%.1f;%.1f;%.1f;%.1f;%.3f;%.3f;%.3f;%.3f;%.3f;%.3f"), CrashPhase, Tp.X, Tp.Y, Tp.Z, V.X, V.Y, V.Z, -Chest.X, -Chest.Y, -Chest.Z, Head.X, Head.Y, Head.Z);
	static const FName Pts[5] = { URJAnimInstance::HandL, URJAnimInstance::HandR, URJAnimInstance::FootL, URJAnimInstance::FootR, URJAnimInstance::HeadBone };
	for (const FName& N : Pts)
	{
		const FVector R = SK->GetBoneLocation(N) - Tp;
		S += FString::Printf(TEXT(";%.1f;%.1f;%.1f"), R.X, R.Y, R.Z);
	}
	S += FString::Printf(TEXT(";%.1f;%.2f;%.2f "), GroundZ, CrashLimbA, CrashUnfoldA);
	LastEventNames += S;
}

// ================================================================================================ death (J7)
void ARJCharacter::Die()
{
	if (Mode == ERJMode::Dead) return;
	URJMovement* M = RJMove();
	const FVector C = CentroidWorld();
	UE_LOG(LogRJ, Display, TEXT("t=%.3f DEAD (team %d, mode %d) at %s"), WorldTime, int32(Team), int32(Mode), *C.ToCompactString());
	DeadRel = MeshPivot->GetRelativeRotation().Quaternion();
	// the capsule stops where it died (the parts fly on their own ballistic paths in the anim proxy)
	const float Agl = M->GroundDistance(200000.f);
	M->StopMovementImmediately();
	M->SetMovementMode(MOVE_None);
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);   // the wreck blocks nobody
	M->FallSteer = FVector::ZeroVector; M->LandLead = 0.f;
	M->LockedSpeed = -1.f; M->DesiredSpeed = 0.f; M->DesiredDir = FVector::ZeroVector; M->Throttle = ERJThrottle::Idle;
	bThrottleLive = false; bAfterburner = false; bFoldPending = false; bReverseQueued = false;
	CrashPhase = 0;
	M->bCrashDrag = false; CrashLimbA = 0.f; bCrashP47 = false;   // P47-crash
	if (URJAnimInstance* An = RJAnim()) An->Pose.CrashLimbW = 0.f;
	// explosion: NS_Explosion_Big (fireball, smoke column, debris) + sound + a distance-scaled shake (the HUD / camera of the
	// player reads it); the rigid parts burst in the anim proxy
	{
		UNiagaraSystem* Sys = Cfg && Cfg->ExplosionBig ? Cfg->ExplosionBig.Get() : LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/RobotJet/FX/NS_Explosion_Big.NS_Explosion_Big"), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (Sys) Fx->Spawn(Sys, C, FRotator::ZeroRotator, { { TEXT("Scale"), 1.f }, { TEXT("Intensity"), 1.f } });
		else if (Cfg && Cfg->Debris) Fx->Spawn(Cfg->Debris, C, FRotator::ZeroRotator, { { TEXT("Scale"), 3.f } });
	}
	PlayCueKey("explosion_big");
	if (URJAnimInstance* A = RJAnim())
	{
		const FTransform MT = GetMesh()->GetComponentTransform();
		const FVector Ground = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + (Agl < 100000.f ? Agl : 100000.f));
		// lambo_phase1: bot runs (-rjseed= / -rjbot=, the rule of the roll / spawn / FX streams) seed the parts burst from the
		// character's name, not its object index: any new UClass in the module shifts every GetUniqueID (the def class moved them
		// by 2 and changed player_death_respawn's burst). Normal play: the object index as before.
		uint32 BurstBase = GetUniqueID();
		{
			const TCHAR* Cmd = FCommandLine::Get();
			int32 Seed = 0; FString Bot;
			if (FParse::Value(Cmd, TEXT("rjseed="), Seed) || (FParse::Value(Cmd, TEXT("rjbot="), Bot) && !Bot.IsEmpty()))
				BurstBase = GetTypeHash(GetName()) + uint32(Seed);
		}
		A->Pose.BurstT = 0.f; A->Pose.BurstSeed = uint32(BurstBase * 2654435761u + uint32(WorldTime * 1000.f));
		A->Pose.BurstGravityCS = MT.InverseTransformVectorNoScale(FVector(0.f, 0.f, -980.f));
		A->Pose.BurstFloorCS = MT.InverseTransformPosition(Ground).Z + 20.f;
	}
	// the player's camera shakes by distance (any character's death near the view)
	for (TActorIterator<ARJCharacter> It(GetWorld()); It; ++It)
	{
		if (It->IsAI() || *It == this) continue;
		const float D = FVector::Dist(It->GetActorLocation(), C);
		if (D < 150000.f) It->KickCamera(FMath::Clamp(3.f * (1.f - D / 150000.f), 0.2f, 3.f), 30.f * (1.f - D / 150000.f), FMath::Clamp(1.f - D / 60000.f, 0.f, 1.f));
	}
	if (Combat) Combat->SetHitboxForm(false);
	LastEventNames += TEXT("dead ");
	DeadT = 0.f;
	SetMode(ERJMode::Dead);
}

void ARJCharacter::TickDead(float Dt)
{
	const URJTuning& T = Tu();
	DeadT += Dt;
	URJMovement* M = RJMove();
	M->DesiredSpeed = 0.f; M->DesiredDir = FVector::ZeroVector; M->LockedSpeed = -1.f;
	if (URJAnimInstance* A = RJAnim()) A->Pose.BurstT = DeadT;
	if (DeadT >= 2.5f && !IsHidden()) SetActorHiddenInGame(true);
	// the player respawns after RespawnDelay at the last safe ground point (else the spawn), full HP, invulnerable 3 s
	if (!IsAI() && DeadT >= 2.f + T.RespawnDelay)
	{
		if (bHaveSafeGround) Revive(LastSafeGround, LastSafeYaw, false);
		else Revive(SpawnLoc, SpawnYaw, false);
		LastEventNames += TEXT("respawn ");
	}
}

void ARJCharacter::Revive(const FVector& Loc, float Yaw, bool bJet, float JetSpeed)
{
	SetActorHiddenInGame(false);
	if (URJAnimInstance* A = RJAnim()) A->Pose.BurstT = -1.f;
	CrashPhase = 0; bKnockdown = false; bKnockFly = false; bKnockAir = false; CrashLowerZ = 0.f; CrashUprightA = 1.f; DeadT = 0.f;
	bCrashP47 = false; CrashLimbA = 0.f; RJMove()->bCrashDrag = false;   // P47-crash
	if (URJAnimInstance* An = RJAnim()) An->Pose.CrashLimbW = 0.f;
	CustomTimeDilation = 1.f; HitStopLeft = 0.f;
	PivotOffset = FVector::ZeroVector;
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	URJClipData* PrevClip = Clock.Clip; const float PrevT = Clock.T;
	if (bJet) TestPlaceVehicle(Loc, Yaw, JetSpeed);   // Lambo phase 1 (the jet: TestPlaceJet)
	else TestPlaceRobot(Loc, Yaw, 0.f);
	// the same clip resumes at its time (no centroid step from a phase change: the placement is the only jump)
	if (Clock.Clip == PrevClip && PrevClip && Clock.bLoop) { Clock.T = PrevT; Clock.PrevT = PrevT - 1e-4f; }
	if (Combat)
	{
		Combat->ResetHealth(IsAI() ? 0.f : Tu().RespawnInvuln);
		Combat->SetHitboxForm(bJet);
	}
}
