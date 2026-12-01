// Lambo finish (world role, Mon Nov 30 2026; SPEC_LAMBO 0.3 A5 / A15, 3.9): the character switch on the pawn side. The parked
// second pawn and the switch's hand-over. Called only by ARJGameMode's switch code (RJGameModeSwitch.cpp): a jet bot run never
// spawns a second pawn and never calls these (rule J).
#include "RJCharacter.h"
#include "RobotJetWorld.h"
#include "RJMovement.h"
#include "RJTuning.h"
#include "RJAudioComponent.h"
#include "RJCombatComponent.h"
#include "RJClipData.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "NiagaraComponent.h"

void ARJCharacter::SetWarmup()
{
	// the load warm-up (3.9 "at load: prestream its textures and draw its five meshes visibly for one frame ... to warm shaders (a hidden
	// actor does not render)"): BeginPlay already forced the textures resident (InitLookResidency) and left VisibleMask = 31 with every
	// stage component visible; the pawn stands behind the spawn fade without collision and without its own tick (no camera, exposure,
	// look lights or MPC writes; its meshes still render). SetParked(true) ends it
	SetActorEnableCollision(false);
	SetActorTickEnabled(false);
	if (URJMovement* M = RJMove()) { M->StopMovementImmediately(); M->SetMovementMode(MOVE_None); M->SetComponentTickEnabled(false); }
	for (USkeletalMeshComponent* C : { GetMesh(), Stage41.Get(), Stage42.Get(), Stage34.Get(), Jet32.Get() })
		if (C && C->GetSkinnedAsset()) C->SetVisibility(true);
	UE_LOG(LogRJ, Display, TEXT("char switch: %s warms up (every stage visible, no collision, no tick) at %s"), *GetName(), *GetActorLocation().ToCompactString());
}

void ARJCharacter::SetParked(bool bPark)
{
	URJMovement* M = RJMove();
	if (bPark)
	{
		// the camera grade and the two look lights exist from the first exposure pass: run it once while still unparked (a warmed pawn
		// never ticked), so the first frame after a switch adds no light to the scene; the lights are then switched off with the pawn
		if (!bLookInit && !bAI) TickExposure();
		bParked = true;
		SetActorHiddenInGame(true);
		SetActorEnableCollision(false);
		if (M) { M->StopMovementImmediately(); M->SetMovementMode(MOVE_None); }
		if (Audio) Audio->ParkAudio();
		if (Combat) Combat->OnParked();
		if (LookFill) LookFill->SetVisibility(false);
		if (LookKick) LookKick->SetVisibility(false);
		for (const TObjectPtr<UNiagaraComponent>& B : Burners) if (B) B->Deactivate();
		bFoldPending = false; bReverseQueued = false;
		SetActorTickEnabled(false);
		ParkedTicking.Reset();
		TInlineComponentArray<UActorComponent*> Comps(this);
		for (UActorComponent* C : Comps)
			if (C && C->IsComponentTickEnabled()) { ParkedTicking.Add(C); C->SetComponentTickEnabled(false); }
		if (M && !ParkedTicking.Contains(M)) ParkedTicking.Add(M);   // (a warmed pawn's movement was already off)
		for (USkeletalMeshComponent* C : { GetMesh(), Stage41.Get(), Stage42.Get(), Stage34.Get(), Jet32.Get() })
			if (C && !ParkedTicking.Contains(C)) ParkedTicking.Add(C);
		if (bMeshNearCamHidden)
		{
			bMeshNearCamHidden = false;
			TArray<USkeletalMeshComponent*> Meshes; GetComponents<USkeletalMeshComponent>(Meshes);
			for (USkeletalMeshComponent* SK : Meshes) SK->SetOwnerNoSee(false);
		}
		UE_LOG(LogRJ, Display, TEXT("char switch: %s parked (hidden, no collision, MOVE_None, %d ticks off, loops stopped)"), *GetName(), ParkedTicking.Num());
	}
	else
	{
		bParked = false;
		SetActorHiddenInGame(false);
		SetActorEnableCollision(true);
		for (const TWeakObjectPtr<UActorComponent>& W : ParkedTicking) if (UActorComponent* C = W.Get()) C->SetComponentTickEnabled(true);
		ParkedTicking.Reset();
		SetActorTickEnabled(true);
		if (LookFill) LookFill->SetVisibility(true);
		if (LookKick) LookKick->SetVisibility(true);
		UE_LOG(LogRJ, Display, TEXT("char switch: %s unparked"), *GetName());
	}
}

bool ARJCharacter::CanSwitchNow(FString& Why) const
{
	// 3.9: "Only on foot on the ground (Robot, or Land in locomotion), not knocked down or Dead"
	if (bParked) { Why = TEXT("parked"); return false; }
	if (IsDead()) { Why = TEXT("dead"); return false; }
	if (IsDowned() || bKnockdown) { Why = TEXT("downed"); return false; }
	if (Mode == ERJMode::Jet || Mode == ERJMode::JetBrake || Mode == ERJMode::Drive) { Why = TEXT("vehicle"); return false; }
	if (Mode == ERJMode::Dash || Mode == ERJMode::Fold || Mode == ERJMode::Unfold || bFoldPending || bReverseQueued) { Why = TEXT("transform"); return false; }
	if (Mode == ERJMode::Fall) { Why = TEXT("air"); return false; }
	if (Mode == ERJMode::Land && !bLandLoco) { Why = TEXT("landing"); return false; }
	if (!(Mode == ERJMode::Robot || Mode == ERJMode::Land)) { Why = TEXT("mode"); return false; }
	if (!RJMove() || !RJMove()->IsMovingOnGround()) { Why = TEXT("air"); return false; }
	return true;
}

void ARJCharacter::PlaceForSwitch(const FVector& Loc, float Yaw, const FVector& VelH, const FRotator& CamRotIn)
{
	// 3.9: "the other pawn appears at the same place and yaw, horizontal speed clamped to its run speed" (the caller clamps); on foot,
	// on the ground, the locomotion snapped to the speed (a running switch runs on, a standing one stands); the camera looks where the
	// other one looked (the camera manager blends the two arm lengths, ARJGameMode)
	URJMovement* M = RJMove();
	const URJTuning& T = Tu();
	SetParked(false);
	// a pawn that only warmed up never ticked: its clock is still inside the spawn pre-warm (every stage drawn for 0.2 s,
	// TickVisibility; the pre-warm effects): past it, so only the robot shows from the first frame
	if (WorldTime < 0.25f) WorldTime = 0.25f;
	M->TryResize(T.CapsuleRadius, T.CapsuleHalfHeight, TEXT("RJ_RobotPawn"));
	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -CapsuleHalf()));
	SetActorLocationAndRotation(Loc, FRotator(0.f, Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	MeshPivot->SetRelativeRotation(FQuat::Identity);
	PivotOffset = FVector::ZeroVector; MeshPivot->SetRelativeLocation(PivotOffset);
	const FVector V(VelH.X, VelH.Y, 0.f);
	M->SetMovementMode(MOVE_Walking);
	M->Velocity = V;
	M->FallGravityScale = 1.f; M->bFallDrag = false; M->FallSteer = FVector::ZeroVector; M->LandLead = 0.f;
	M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 1.f; M->AirBrakeDecel = 0.f; M->bDiveEntry = false;
	M->HeadingDir = V.Size() > 10.f ? V.GetSafeNormal() : FRotator(0.f, Yaw, 0.f).Vector();
	M->bSteerKeepsSpeed = false; M->bCrashDrag = false;
	bFoldPending = false; bReverseQueued = false; bThrottleLive = false; bAfterburner = false;
	bLandLoco = false; bWallStagger = false; LandKind = ERJLand::None; bHoldFacing = false; bAirWallHold = false; bKnockdown = false;
	bRollFriction = false; bRollContact = false; RollCount = 0; RepeatRollT0 = -1.f;
	BodyKickP = BodyKickPV = BodyKickR = BodyKickRV = BodyKickZ = BodyKickZV = 0.f; KickDrive = FVector::ZeroVector; KickDriveLeft = 0.f;
	PrevVelH = V; ActualLatAccel = 0.f;
	StopSteps = -1; StepT[0] = StepT[1] = -1.f;
	Att = FRotator(0.f, Yaw, 0.f).Quaternion(); Aim = Att.GetForwardVector(); AttTickStart = Att;
	Mode = ERJMode::Robot; ModeTime = 0.f; FallTime = 0.f; bFallFromUnfold = false; FallStartZ = Loc.Z;
	// the locomotion: the weights snap to the speed on the next TickLocomotionAnim (P46IdleSet < 0, not shown last frame)
	P46IdleSet = -1.f; P46RunSet = -1.f; bP46WasLoco = false;
	const float S = V.Size();
	URJClipData* Run = ClipFor("Run");
	if (S > T.WalkBandMax && Run) { LocoIdleW = 0.f; LocoRunW = 1.f; LocoPhase = 0.f; PlayClip(Run, 0.f, 1.f, true, 0.f); }
	else if (S > 50.f && ClipFor("Walk")) { LocoIdleW = 0.f; LocoRunW = 0.f; LocoPhase = 0.f; PlayClip(ClipFor("Walk"), 0.f, 1.f, true, 0.f); }
	else { LocoIdleW = 1.f; LocoRunW = 1.f; PlayClip(ClipFor("Idle"), 0.f, 1.f, true, 0.f); }
	P46IdleSet = -1.f;   // (PlayClip may have snapped: the next tick takes the speed's weights)
	VisibleMask = 1;
	CamRot = FRotator(FMath::Clamp(CamRotIn.Pitch, -70.f, 15.f), CamRotIn.Yaw, 0.f);
	CamBlend = 0.f; CamBlendDur = 0.f; CamCollideLen = -1.f; CamCollidePitch = 0.f; LookIdleT = 10.f; bFastFollow = false;
	KickPos = KickVel = FVector::ZeroVector;
	bTeleportLog = true;
	LastTransformT = WorldTime;   // A15: the switch starts the cooldown like a transform
}
