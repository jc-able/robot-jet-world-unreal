// P44 combat (SPEC v3 5-7): health, the arm blaster, the 3-hit punch combo, the jet's nose guns, aim, the RJWeapon hitbox.
// cpp_combat. Ticked by ARJCharacter::Tick after TickPose (writes the upper-body pose inputs of URJAnimInstance).
#include "RJCombatComponent.h"
#include "RobotJetWorld.h"
#include "RJCharacter.h"
#include "RJMovement.h"
#include "RJAnimInstance.h"
#include "RJClipData.h"
#include "RJTuning.h"
#include "RJGameConfig.h"
#include "RJAudioComponent.h"
#include "RJAudioCues.h"   // P48-audio
#include "RJFxComponent.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Camera/CameraComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "NiagaraSystem.h"
#include "NiagaraComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Engine/OverlapResult.h"
#include "RJMissile.h"
#include "RJTransformerDef.h"   // Lambo finish (world role)
#include "RJCarCharacter.h"

static FVector KFlat(const FVector& V) { return FVector(V.X, V.Y, 0.f); }
static float KSmooth(float X) { X = FMath::Clamp(X, 0.f, 1.f); return X * X * (3.f - 2.f * X); }

/** Lambo finish (B7, car_enemies: "gun lead vs 97 m/s"): an AI round aimed at the player in Drive: the distance (cm) of the player's
 *  body box centre from the aimed line (muzzle -> AIAimPoint, before the aim error), logged on the player's next row every 4th round */
static void NoteLeadMiss(ARJCharacter* Shooter, const FVector& Mz, const FVector& AimPoint, int32 Round)
{
	if (!Shooter || !Shooter->IsAI() || AimPoint.IsNearlyZero() || (Round & 3) != 0) return;
	ARJCharacter* P = Cast<ARJCharacter>(UGameplayStatics::GetPlayerPawn(Shooter, 0));
	if (!P || P->GetMode() != ERJMode::Drive || !P->Combat || !P->Combat->Hitbox) return;
	const FVector C = P->Combat->Hitbox->GetComponentLocation();
	const FVector D = (AimPoint - Mz).GetSafeNormal();
	const FVector Rel = C - Mz;
	const float Miss = (Rel - D * float(FVector::DotProduct(Rel, D))).Size();
	P->NoteNextRow(FString::Printf(TEXT("lead_miss:%.0f:%.0f:%.0f"), Miss, P->GetVelocity().Size(), Rel.Size()));
}

/** Lambo finish (SPEC_LAMBO 3.9 playfeel-13): a punch between robots of different heights aims at the TARGET's chest. Out = the
 *  target's chest height (world Z: its capsule bottom + its own MeleeFallback.Z, the fist height its punch has) minus the attacker's;
 *  false (the jet's code path, bit for bit) when the two capsules are the same height or neither has a def asking for it */
static bool MeleeHeightGap(const ARJCharacter* O, const ARJCharacter* Tg, float& OutDz, float& OutChestT)
{
	if (!O || !Tg) return false;
	const URJTransformerDef* D = O->Def ? O->Def.Get() : Tg->Def.Get();
	if (!D || !D->bMeleeHeightMatch) return false;
	const float Ho = O->GetCapsuleComponent()->GetScaledCapsuleHalfHeight(), Ht = Tg->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	if (FMath::Abs(O->CapsuleHalf() - Tg->CapsuleHalf()) < 1.f) return false;
	const float ChestO = float(O->GetActorLocation().Z) - Ho + O->Tu().MeleeFallback.Z;
	OutChestT = float(Tg->GetActorLocation().Z) - Ht + Tg->Tu().MeleeFallback.Z;
	OutDz = OutChestT - ChestO;
	return true;
}

URJCombatComponent::URJCombatComponent()
{
	PrimaryComponentTick.bCanEverTick = false;   // ticked by the pawn (TickCombat)
}

static UNiagaraSystem* LoadFx(UNiagaraSystem* Slot, const TCHAR* Name)
{
	if (Slot) return Slot;
	const FString P = FString::Printf(TEXT("/Game/RobotJet/FX/%s.%s"), Name, Name);
	return LoadObject<UNiagaraSystem>(nullptr, *P, nullptr, LOAD_NoWarn | LOAD_Quiet);
}

const URJTuning& URJCombatComponent::Tu() const
{
	const ARJCharacter* O = Owner.Get();
	return O ? O->Tu() : URJTuning::Get();
}

void URJCombatComponent::Init(ARJCharacter* InOwner)
{
	Owner = InOwner;
	if (!InOwner) return;
	const URJTuning& T = Tu();
	URJGameConfig* Cfg = InOwner->Cfg;
	MaxHP = InOwner->IsAI() ? T.EnemyMaxHP : T.PlayerMaxHP;
	HP = MaxHP;
	bGod = !InOwner->IsAI() && (FParse::Param(FCommandLine::Get(), TEXT("rjgod")) || !T.bPlayerCanDie);
	// hitbox (6.3): query-only box on the mesh pivot, RJWeapon only; robot extents until the form switch
	Hitbox = NewObject<UBoxComponent>(InOwner, TEXT("Hitbox"));
	Hitbox->SetupAttachment(InOwner->MeshPivot);
	Hitbox->SetCollisionProfileName(TEXT("RJ_Hitbox"));
	Hitbox->SetGenerateOverlapEvents(false);
	Hitbox->SetCanEverAffectNavigation(false);
	Hitbox->SetHiddenInGame(true);
	Hitbox->SetBoxExtent(T.RobotHitbox);
	Hitbox->RegisterComponent();
	bHitboxJet = false;
	// the arm blaster on Muzzle_R (else FOREARM_R), stowed
	if (Cfg && Cfg->ArmBlaster)
	{
		USkeletalMeshComponent* SK = InOwner->GetMesh();
		BlasterMesh = NewObject<UStaticMeshComponent>(InOwner, TEXT("ArmBlaster"));
		BlasterMesh->SetStaticMesh(Cfg->ArmBlaster);
		BlasterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		BlasterMesh->SetGenerateOverlapEvents(false);
		BlasterMesh->SetLightingChannels(true, true, false);
		const FName Sock = SK->DoesSocketExist("Muzzle_R") ? FName("Muzzle_R") : URJAnimInstance::ForeArmR;
		BlasterMesh->SetupAttachment(SK, Sock);
		BlasterMesh->RegisterComponent();
		BlasterMesh->SetVisibility(false);
		BlasterMesh->SetRelativeScale3D(FVector(0.01f));
	}
	SysBolt = LoadFx(Cfg ? Cfg->BlasterBolt.Get() : nullptr, TEXT("NS_BlasterBolt"));
	SysMuzzle = LoadFx(Cfg ? Cfg->BlasterMuzzle.Get() : nullptr, TEXT("NS_BlasterMuzzle"));
	SysImpact = LoadFx(Cfg ? Cfg->BlasterImpact.Get() : nullptr, TEXT("NS_BlasterImpact"));
	SysTracer = LoadFx(Cfg ? Cfg->TracerJet.Get() : nullptr, TEXT("NS_Tracer_Jet"));
	SysJetMuzzle = LoadFx(Cfg ? Cfg->JetMuzzle.Get() : nullptr, TEXT("NS_JetMuzzle"));
	SysGunImpact = LoadFx(Cfg ? Cfg->GunImpact.Get() : nullptr, TEXT("NS_GunImpact"));
	SysPunch = LoadFx(Cfg ? Cfg->PunchImpact.Get() : nullptr, TEXT("NS_PunchImpact"));
	SysVent = LoadFx(Cfg ? Cfg->OverheatVent.Get() : nullptr, TEXT("NS_OverheatVent"));
	Scorch = Cfg && Cfg->ScorchDecal ? Cfg->ScorchDecal.Get() : LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/RobotJet/FX/M_ScorchDecal.M_ScorchDecal"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	bInit = true;
	UE_LOG(LogRJ, Display, TEXT("combat init: team %d hp %.0f god %d blaster %s fx bolt %d tracer %d punch %d"), int32(InOwner->Team), MaxHP, bGod ? 1 : 0,
		BlasterMesh ? TEXT("mesh") : TEXT("none"), SysBolt ? 1 : 0, SysTracer ? 1 : 0, SysPunch ? 1 : 0);
}

// ================================================================================================ helpers
void URJCombatComponent::GatherCharacters(UWorld* W, TArray<ARJCharacter*>& Out)
{
	Out.Reset();
	if (W) for (TActorIterator<ARJCharacter> It(W); It; ++It) Out.Add(*It);
}

int32 URJCombatComponent::IdOf(const ARJCharacter* C) { return C ? int32(C->GetUniqueID() % 100000) : -1; }

bool URJCombatComponent::OnFoot() const
{
	const ARJCharacter* O = Owner.Get();
	return O && (O->Mode == ERJMode::Robot || (O->Mode == ERJMode::Land && O->bLandLoco)) && O->RJMove()->IsMovingOnGround();
}

bool URJCombatComponent::InJet() const
{
	const ARJCharacter* O = Owner.Get();
	return O && O->Mode == ERJMode::Jet && O->bThrottleLive;
}

bool URJCombatComponent::InCarGuns() const
{
	// Lambo finish (A9, SPEC_LAMBO 3.4 / 3.9): the car's guns and missile in Drive on the jet's vehicle map (never true for a jet pawn:
	// it has no def with a car form)
	const ARJCharacter* O = Owner.Get();
	if (!O || O->Mode != ERJMode::Drive || !O->Def || !O->Def->bCarWeapons || O->Def->Car.Wheels.Num() == 0) return false;
	const ARJCarCharacter* Car = Cast<ARJCarCharacter>(O);
	return !Car || Car->CrashPhaseNow() == 0;
}

void URJCombatComponent::OnParked()
{
	// Lambo finish (A5): a parked pawn: its guns' loop was stopped with its audio; no tail cue, no punch, no aim when it comes back
	bGunLoop = false; GunSpin = 0.f; GunAcc = 0.f; GunFireT = 0.f;
	MeleeStep = 0; PunchClip = nullptr; bPunchBuffered = false; MeleeTarget = nullptr; TargetId = -1;
	bAiming = false; bFiring = false; ShotAcc = 1.f; LockT = 0.f; bLocked = false; LockTarget = nullptr;
	if (Owner.IsValid()) Owner->bMeleeDrive = false;
}

void URJCombatComponent::SetHitboxForm(bool bJet)
{
	if (!Hitbox) return;
	const URJTuning& T = Tu();
	bHitboxJet = bJet;
	// Lambo finish (3.9: "SetHitboxForm gets a car form from the def (half the measured length, width, height)"): the car stage of a
	// def with a car form = the measured body box, its centre BodyHalf.Z above the root (TickCombat keeps it there); the jet: unchanged
	const ARJCharacter* O = Owner.Get();
	if (bJet && O && O->Def && O->Def->Car.Wheels.Num() > 0)
	{
		Hitbox->SetBoxExtent(O->Def->Car.BodyHalfCm);
		return;
	}
	Hitbox->SetBoxExtent(bJet ? T.JetHitbox : T.RobotHitbox);
	if (O && O->Def && O->Def->Car.Wheels.Num() > 0) Hitbox->SetRelativeLocation(FVector::ZeroVector);
}

bool URJCombatComponent::IsInvulnerable() const
{
	const ARJCharacter* O = Owner.Get();
	return !O || O->IsDowned() || (O->GetWorldTime() < InvulnUntil);
}

void URJCombatComponent::SetInvulnerable(float For)
{
	if (const ARJCharacter* O = Owner.Get()) InvulnUntil = FMath::Max(InvulnUntil, O->GetWorldTime() + For);
}

void URJCombatComponent::ResetHealth(float InvulnFor)
{
	HP = MaxHP; LastDamageT = -100.f; Heat = 0.f; bOverheated = false; OverheatLeft = 0.f; GunFireT = 0.f; bGunsOverheated = false;
	MeleeStep = 0; PunchClip = nullptr; bPunchBuffered = false;
	InvulnUntil = -1.f;
	if (InvulnFor > 0.f) SetInvulnerable(InvulnFor);
}

static void PlayCueAt(ARJCharacter* O, FName Key, const FVector& Loc, float Vol = 1.f)
{
	// a cue's layers at a world point (impacts far from the shooter); the layer delays are ignored (one-shots)
	// P48-audio: through URJAudioComponent::PlayCueAt (random pitch per cues PitchSpread, cue_db + the cue log)
	if (!O || !O->Audio) return;
	O->Audio->PlayCueAt(Key, Loc, Vol);
}

FVector URJCombatComponent::BlasterMuzzle() const
{
	const ARJCharacter* O = Owner.Get();
	USkeletalMeshComponent* SK = O->GetMesh();
	if (SK->DoesSocketExist("Muzzle_R")) return SK->GetSocketLocation("Muzzle_R");
	if (SK->GetBoneIndex(URJAnimInstance::HandR) != INDEX_NONE)
	{
		const FVector H = SK->GetBoneLocation(URJAnimInstance::HandR);
		const FVector F = SK->GetBoneIndex(URJAnimInstance::ForeArmR) != INDEX_NONE ? SK->GetBoneLocation(URJAnimInstance::ForeArmR) : O->GetActorLocation();
		return H + (H - F).GetSafeNormal() * 100.f;
	}
	return O->GetActorLocation() + O->GetActorForwardVector() * 200.f + FVector(0.f, 0.f, 150.f);
}

FVector URJCombatComponent::ViewAimDir(FVector& OutViewPoint) const
{
	const ARJCharacter* O = Owner.Get();
	if (!AIAimPoint.IsNearlyZero()) { OutViewPoint = BlasterMuzzle(); return (AIAimPoint - OutViewPoint).GetSafeNormal(UE_SMALL_NUMBER, O->GetActorForwardVector()); }
	if (!AIAimDir.IsNearlyZero()) { OutViewPoint = BlasterMuzzle(); return AIAimDir.GetSafeNormal(); }
	if (O->Cam && !O->IsAI()) { OutViewPoint = O->Cam->GetComponentLocation(); return O->Cam->GetForwardVector(); }
	OutViewPoint = O->GetActorLocation() + FVector(0.f, 0.f, 300.f);
	return O->GetActorForwardVector();
}

bool URJCombatComponent::Hitscan(const FVector& Start, FVector Dir, float Range, float MagnetDeg, FHitResult& OutHit, ARJCharacter*& OutTarget) const
{
	ARJCharacter* O = Owner.Get();
	OutTarget = nullptr;
	UWorld* W = GetWorld();
	// magnetism: bend the line toward the nearest hostile hitbox within MagnetDeg
	if (MagnetDeg > 0.f)
	{
		float Best = MagnetDeg; FVector BestDir = Dir;
		for (TActorIterator<ARJCharacter> It(W); It; ++It)
		{
			ARJCharacter* C = *It;
			if (C == O || C->Team == O->Team || C->IsDead() || C->IsHidden()) continue;
			const FVector Ctr = C->Combat && C->Combat->Hitbox ? C->Combat->Hitbox->GetComponentLocation() : C->GetActorLocation();
			const FVector To = Ctr - Start;
			const float D = To.Size();
			if (D > Range || D < 1.f) continue;
			const float Ang = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(To / D, Dir), -1.f, 1.f)));
			if (Ang < Best) { Best = Ang; BestDir = To / D; }
		}
		Dir = BestDir;
	}
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJWeapon), false, O);
	// P47-repair (check v11: jet_guns_target played 73 bullet_hit_metal after the kill, all at the point in the air where the jet died,
	// its parts long gone; the blaster runs clanged on the dead dummy): a dead or hidden character's hitbox no longer stops rounds,
	// they fly on to whatever is behind it (a world impact or nothing)
	for (TActorIterator<ARJCharacter> It(W); It; ++It)
		if (*It != O && ((*It)->IsDead() || (*It)->IsHidden())) Q.AddIgnoredActor(*It);
	const FVector End = Start + Dir * Range;
	FHitResult HW, HG;
	const bool bW = W->LineTraceSingleByChannel(HW, Start, End, RJ_ECC_WEAPON, Q);
	const bool bG = W->LineTraceSingleByChannel(HG, Start, End, RJ_ECC_GROUND, Q);
	if (!bW && !bG) { OutHit = FHitResult(); OutHit.TraceStart = Start; OutHit.TraceEnd = End; OutHit.Location = OutHit.ImpactPoint = End; return false; }
	OutHit = (bW && (!bG || HW.Distance <= HG.Distance)) ? HW : HG;
	if (ARJCharacter* C = Cast<ARJCharacter>(OutHit.GetActor()))
		if (C != O && !C->IsDead()) OutTarget = C;
	return true;
}

void URJCombatComponent::Impact(const FHitResult& H, bool bJetGun)
{
	ARJCharacter* O = Owner.Get();
	const FVector N = H.ImpactNormal.IsNearlyZero() ? FVector(-((H.TraceEnd - H.TraceStart).GetSafeNormal())) : FVector(H.ImpactNormal);
	const ERJSurface Surf = H.GetActor() && !Cast<ARJCharacter>(H.GetActor()) ? O->SurfaceAt(H.ImpactPoint + N * 50.f) : ERJSurface::Hard;
	UNiagaraSystem* Sys = bJetGun ? SysGunImpact.Get() : SysImpact.Get();
	if (Sys) O->Fx->Spawn(Sys, H.ImpactPoint, N.Rotation(), { { TEXT("Scale"), 1.f }, { TEXT("Surface"), float(int32(Surf)) } });
	else if (Surf == ERJSurface::Hard) O->Fx->Sparks(H.ImpactPoint, N, bJetGun ? 0.4f : 0.6f, false);
	if (!bJetGun && Scorch && Surf == ERJSurface::Hard && !Cast<ARJCharacter>(H.GetActor()))
		UGameplayStatics::SpawnDecalAtLocation(O, Scorch, FVector(40.f, 60.f, 60.f), H.ImpactPoint, (-N).Rotation(), 12.f);
	// P48-audio (JC P48 "when it makes contact with ... humanoid robots, it should sound like a bullet going and hitting metal"):
	// a round on any character (robot or jet, enemy or player, invulnerable too: the round still hits armour) = bullet_hit_metal;
	// world hits keep the surface impact (blaster_impact <= one per 0.05 s per shooter; gun_impact on every 2nd round as before)
	if (Cast<ARJCharacter>(H.GetActor())) { MetalHit(H.ImpactPoint, bJetGun); return; }
	if (bJetGun) { PlayCueAt(O, FName("gun_impact"), H.ImpactPoint, 0.5f); return; }
	const float Now = O->GetWorldTime();
	if (Now - LastWorldImpactT < 0.05f) return;
	LastWorldImpactT = Now;
	PlayCueAt(O, FName("blaster_impact"), H.ImpactPoint, 1.f);
}

// P48-audio: rules.p48.bullet_hit_metal: 3D at the hit point, variants rotate, pitch x U(0.94, 1.06) (PitchSpread); jet-gun hits at
// MetalHitJetGunVolume 0.6 (20/s sums up), arm-gun hits 1.0; enemy shooters at EnemyShotVolume (-3 dB, as their shots); at most
// one per MetalHitMinGap 0.05 s per shooter
void URJCombatComponent::MetalHit(const FVector& At, bool bJetGun)
{
	ARJCharacter* O = Owner.Get();
	if (!O || !O->Audio) return;
	const URJAudioCues* C = O->Audio->Cues;
	const float Now = O->GetWorldTime();
	if (Now - LastMetalT < (C ? C->MetalHitMinGap : 0.05f) - 1e-4f) return;
	LastMetalT = Now;
	float Vol = bJetGun ? (C ? C->MetalHitJetGunVolume : 0.6f) : 1.f;
	if (O->IsAI()) Vol *= C ? C->EnemyShotVolume : 0.708f;
	PlayCueAt(O, FName("bullet_hit_metal"), At, Vol);
}

// ================================================================================================ damage
bool URJCombatComponent::ApplyDamage(float Dmg, ARJCharacter* From, const FVector& FromDir, bool bKnockdown)
{
	ARJCharacter* O = Owner.Get();
	if (!O || O->IsDead() || Dmg <= 0.f) return false;
	if (From && From->Team == O->Team && From != O) return false;   // no friendly fire
	if (From && From->Combat)
	{
		URJCombatComponent* K = From->Combat;
		K->LastHitMarkerT = From->GetWorldTime(); K->bLastHitKill = false; ++K->Hits;
		K->LastHitTarget = IdOf(O); K->LastHitDamage = Dmg; K->LastHitT = From->GetWorldTime();
		if (!From->IsAI() && From->Audio) From->Audio->PlayCue("hitmarker", 0.6f);
	}
	if (IsInvulnerable())
	{
		FrameEvents += TEXT("hit_blocked ");
		return false;
	}
	const float Before = HP;
	HP = FMath::Max(HP - Dmg, 0.f);
	if (bGod) HP = FMath::Max(HP, 1.f);
	LastDamageT = O->GetWorldTime();
	LastHurtT = O->GetWorldTime(); LastHurtDir = FromDir.GetSafeNormal();
	FrameEvents += FString::Printf(TEXT("hurt:%.0f "), Before - HP);
	// upper-body flinch away from the hit (blaster / guns never stagger: SPEC 5.4)
	// P46-repair (critic_combat "the jet looks like it is falling apart"): the jet / fold / fall poses follow the robot
	// skeleton (Jet32 = leader pose), so a TORSO kick there pulls the wing panels off the fuselage: on foot only
	if (OnFoot())
	{
		const FVector Lf = O->GetActorTransform().InverseTransformVectorNoScale(-LastHurtDir);
		FlinchPV += FMath::Clamp(Lf.X, -1.f, 1.f) * -60.f - 20.f;
		FlinchRV += FMath::Clamp(Lf.Y, -1.f, 1.f) * 60.f;
	}
	if (!O->IsAI() && O->Audio) O->Audio->PlayCue("hit_taken", 0.8f);
	O->OnHitTaken(FromDir);   // Lambo finish (A9): the car's MeshPivot jolt in Drive; the jet: nothing
	if (HP <= 0.f)
	{
		if (From && From->Combat) { ++From->Combat->Kills; From->Combat->bLastHitKill = true; From->Combat->FrameEvents += TEXT("kill "); if (!From->IsAI() && From->Audio) From->Audio->PlayCue("enemy_down"); }
		O->Die();
		return true;
	}
	if (bKnockdown) { O->KnockFromLoc = From ? From->GetActorLocation() : FVector::ZeroVector; O->BeginKnockdown(FromDir); }
	return false;
}

// ================================================================================================ tick
void URJCombatComponent::TickCombat(float Dt)
{
	FrameEvents.Reset();
	bFiring = false;
	ARJCharacter* O = Owner.Get();
	if (!bInit || !O) return;
	// the hitbox follows the form (the jet stage visible without the robot = jet extents)
	{
		const bool bJetNow = (O->VisibleMask & 16) != 0 && (O->VisibleMask & 1) == 0;
		if (bJetNow != bHitboxJet) SetHitboxForm(bJetNow);
		// Lambo finish: the car body box sits on the root (the capsule bottom): BodyHalf.Z above it, whatever the capsule (Drive or robot)
		if (bHitboxJet && Hitbox && O->Def && O->Def->Car.Wheels.Num() > 0)
			Hitbox->SetRelativeLocation(FVector(0.f, 0.f, O->Def->Car.BodyHalfCm.Z - O->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()));
	}
	if (O->IsDead())
	{
		MeleeStep = 0; bAiming = false;
		if (bGunLoop && O->Audio) { O->Audio->SetLoop("jet_guns", 0.f); bGunLoop = false; }
		TickUpperPose(Dt);
		return;
	}
	TickRegen(Dt);
	TickMelee(Dt);
	TickBlaster(Dt);
	TickJetGuns(Dt);
	TickMissiles(Dt);
	TickUpperPose(Dt);
	if (!FrameEvents.IsEmpty()) O->LastEventNames += FrameEvents;
}

void URJCombatComponent::TickRegen(float Dt)
{
	const URJTuning& T = Tu();
	ARJCharacter* O = Owner.Get();
	if (HP < MaxHP && O->GetWorldTime() - LastDamageT >= T.RegenDelay) HP = FMath::Min(MaxHP, HP + T.RegenRate * Dt);
}

// ---------------------------------------------------------------------------------------------- blaster (5.3)
void URJCombatComponent::TickBlaster(float Dt)
{
	const URJTuning& T = Tu();
	ARJCharacter* O = Owner.Get();
	const FRJInput& In = O->In;
	const bool bCan = OnFoot() && MeleeStep == 0;
	bAiming = bCan && In.bAim && !In.bTransform;
	const bool bWantFire = bCan && In.Fire > 0.5f && (!O->IsAI() || bFireToken);
	if (bWantFire) LastFireInputT = O->GetWorldTime();
	// deploy (0.15 s) on the first aim / fire; stowed 2 s after the last use; hidden unless the robot stage alone shows
	const bool bUse = bAiming || bWantFire;
	const float Prev = BlasterDeployA;
	const bool bStowLate = O->GetWorldTime() - LastFireInputT > 2.f && !bAiming;
	BlasterDeployA = FMath::FInterpConstantTo(BlasterDeployA, (bUse || (!bStowLate && OnFoot())) && OnFoot() ? 1.f : 0.f, Dt, 1.f / FMath::Max(T.BlasterDeployTime, 0.01f));
	if (Prev <= 0.f && BlasterDeployA > 0.f && O->Audio) O->Audio->PlayCue("blaster_deploy");
	if (BlasterMesh)
	{
		const bool bShow = BlasterDeployA > 0.01f && O->VisibleMask == 1 && !O->IsHidden();
		BlasterMesh->SetVisibility(bShow);
		BlasterMesh->SetRelativeScale3D(FVector(FMath::Max(KSmooth(BlasterDeployA), 0.01f)));
	}
	// heat: +9 per shot, cools 35/s after 0.4 s; at 100 an overheat of 1.5 s (vent hiss)
	CoolDelay -= Dt;
	if (bOverheated)
	{
		OverheatLeft -= Dt;
		Heat = FMath::Max(Heat - T.BlasterCoolRate * Dt, 0.f);
		if (OverheatLeft <= 0.f) bOverheated = false;
	}
	else if (CoolDelay <= 0.f) Heat = FMath::Max(Heat - T.BlasterCoolRate * Dt, 0.f);
	if (!bWantFire || bOverheated || BlasterDeployA < 0.99f) { ShotAcc = FMath::Min(ShotAcc, 1.f); if (!bWantFire) ShotAcc = 1.f; return; }
	ShotAcc += Dt * (O->IsAI() ? T.EnemyBlasterRate : T.BlasterRate);
	while (ShotAcc >= 1.f && !bOverheated)
	{
		ShotAcc -= 1.f;
		// camera ray through the screen centre to 1500 m, then muzzle -> that point (walls next to the robot block)
		FVector View; const FVector VDir = ViewAimDir(View);
		FVector Dir = VDir;
		if (AimErrorDeg > 0.f)
		{
			const float A = FMath::DegreesToRadians(AimErrorDeg);
			Dir = O->Rng.VRandCone(VDir, A);
		}
		FHitResult H1; ARJCharacter* Tgt1 = nullptr;
		const float Mag = O->IsAI() ? 0.f : (In.bPad ? T.MagnetPadDeg : T.MagnetMouseDeg);
		Hitscan(View, Dir, T.BlasterRange, Mag, H1, Tgt1);
		AimPoint = H1.bBlockingHit ? H1.ImpactPoint : View + Dir * T.BlasterRange;
		const FVector Mz = BlasterMuzzle();
		const FVector MDir = (AimPoint - Mz).GetSafeNormal(UE_SMALL_NUMBER, Dir);
		NoteLeadMiss(O, Mz, AIAimPoint, Shots);   // Lambo finish (B7)
		FHitResult H; ARJCharacter* Tgt = nullptr;
		const bool bHit = Hitscan(Mz, MDir, FVector::Dist(Mz, AimPoint) + 50.f, 0.f, H, Tgt);
		++Shots; bFiring = true;
		FrameEvents += TEXT("shot ");
		if (Shots <= 3) UE_LOG(LogRJ, Display, TEXT("t=%.3f blaster shot %d: view %s dir %s aim %s (first hit %s / %s) muzzle %s -> hit %d %s / %s at %.0f cm, target %d"),
			O->GetWorldTime(), Shots, *View.ToCompactString(), *Dir.ToCompactString(), *AimPoint.ToCompactString(), H1.GetActor() ? *H1.GetActor()->GetName() : TEXT("-"),
			H1.GetComponent() ? *H1.GetComponent()->GetName() : TEXT("-"), *Mz.ToCompactString(), bHit ? 1 : 0, H.GetActor() ? *H.GetActor()->GetName() : TEXT("-"),
			H.GetComponent() ? *H.GetComponent()->GetName() : TEXT("-"), H.Distance, IdOf(Tgt));
		Heat += T.BlasterHeatPerShot; CoolDelay = T.BlasterCoolDelay;
		if (Heat >= 100.f)
		{
			bOverheated = true; OverheatLeft = T.BlasterOverheatTime;
			FrameEvents += TEXT("overheat ");
			if (O->Audio) O->Audio->PlayCue("blaster_overheat");
			if (SysVent) O->Fx->Spawn(SysVent, Mz, O->GetActorRotation(), { { TEXT("Scale"), 1.f } });
		}
		// cosmetic bolt at 600 m/s (never decides the hit), muzzle flash, impact by surface
		const FVector HitP = bHit ? H.ImpactPoint : Mz + MDir * T.BlasterRange;
		if (SysBolt) O->Fx->Spawn(SysBolt, Mz, MDir.Rotation(), { { TEXT("Speed"), T.BlasterTracerSpeed / 100.f }, { TEXT("Distance"), FVector::Dist(Mz, HitP) / 100.f }, { TEXT("Enemy"), O->IsAI() ? 1.f : 0.f } });
		if (SysMuzzle) O->Fx->Spawn(SysMuzzle, Mz, MDir.Rotation(), { { TEXT("Scale"), 1.f } });
		// P48-audio: rules.p44.blaster "enemy shots -3 dB" (random pitch + echo duck inside URJAudioComponent)
		if (O->Audio) O->Audio->PlayCue("blaster_fire", O->IsAI() ? (O->Audio->Cues ? O->Audio->Cues->EnemyShotVolume : 0.708f) : 1.f);
		if (bHit) Impact(H, false);
		if (Tgt) { Tgt->Combat->ApplyDamage(O->IsAI() ? T.EnemyBlasterDamage : T.BlasterDamage, O, -MDir); FrameEvents += FString::Printf(TEXT("hit:%d "), IdOf(Tgt)); }
		RecoilKick = 1.f;
		if (!O->IsAI()) O->KickCamera(T.RecoilDeg, 0.f, 0.08f);
	}
}

// ---------------------------------------------------------------------------------------------- melee (5.2)
ARJCharacter* URJCombatComponent::FindMeleeTarget() const
{
	const URJTuning& T = Tu();
	const ARJCharacter* O = Owner.Get();
	FVector Want = O->MoveWorld();
	if (Want.Size() < 0.1f) Want = O->IsAI() ? O->GetActorForwardVector() : FRotator(0.f, O->CamRot.Yaw, 0.f).Vector();
	Want = KFlat(Want).GetSafeNormal();
	ARJCharacter* Best = nullptr; float BestD = T.MeleeMagnetRange;
	for (TActorIterator<ARJCharacter> It(GetWorld()); It; ++It)
	{
		ARJCharacter* C = *It;
		if (C == O || C->Team == O->Team || C->IsDead() || C->IsHidden()) continue;
		if (C->IsVehicleForm()) continue;   // jets: the punch whiffs (Lambo phase 1: any vehicle form, C2)
		const FVector To = KFlat(C->GetActorLocation() - O->GetActorLocation());
		const float D = To.Size();
		if (D > BestD) continue;
		const float Ang = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(To.GetSafeNormal(), Want), -1.f, 1.f)));
		if (Ang > T.MeleeMagnetConeDeg) continue;
		Best = C; BestD = D;
	}
	return Best;
}

void URJCombatComponent::StartPunch(int32 Step)
{
	const URJTuning& T = Tu();
	ARJCharacter* O = Owner.Get();
	static const FName Roles[3] = { "PunchJab", "PunchCross", "PunchHook" };
	MeleeStep = FMath::Clamp(Step, 1, 3);
	PunchClip = O->ClipFor(Roles[MeleeStep - 1]);
	PunchLen = PunchClip ? PunchClip->GetLength() : T.PunchLength[MeleeStep - 1];
	PunchHit = PunchClip ? PunchClip->EventTime(TEXT("hit"), T.PunchHitT[MeleeStep - 1]) : T.PunchHitT[MeleeStep - 1];
	PunchT = 0.f; bPunchHitDone = false; bPunchBuffered = false;
	PunchEnterSpeed = O->GetVelocity().Size2D();
	MeleeTarget = FindMeleeTarget();
	TargetId = MeleeTarget.IsValid() ? IdOf(MeleeTarget.Get()) : -1;
	if (O->Audio) O->Audio->PlayCue("punch_whoosh");
	FrameEvents += FString::Printf(TEXT("punch_%d "), MeleeStep);
}

void URJCombatComponent::TickMelee(float Dt)
{
	const URJTuning& T = Tu();
	ARJCharacter* O = Owner.Get();
	const FRJInput& In = O->In;
	const float Now = O->GetWorldTime();
	bool bStartedNow = false;
	if (MeleeStep == 0)
	{
		if (In.bMeleeEdge && OnFoot())
		{
			// a press within ComboReset of the last punch's end continues the combo, else starts at the jab
			const int32 Step = (Now - LastPunchEndT <= T.ComboReset && LastComboStep > 0 && LastComboStep < 3) ? LastComboStep + 1 : 1;
			StartPunch(Step);
			bStartedNow = true;
		}
		else return;
	}
	if (!OnFoot() && !(O->Mode == ERJMode::Land)) { MeleeStep = 0; return; }
	PunchT += Dt;
	// one early press is buffered; the next hit starts from the hit event + recover window
	if (In.bMeleeEdge && !bStartedNow) bPunchBuffered = true;
	// movement: magnetism lunge in the wind-up (fist arrives 3.5-4 m from the target's capsule), else a running punch
	// brakes to MeleeBrakeSpeed over MeleeBrakeTime and plays in place (planted feet)
	ARJCharacter* Tg = MeleeTarget.Get();
	if (Tg && (Tg->IsDead() || Tg->IsVehicleForm())) { Tg = nullptr; MeleeTarget = nullptr; }   // Lambo: vehicle form (C2)
	const FVector Here = O->GetActorLocation();
	if (Tg)
	{
		const FVector To = KFlat(Tg->GetActorLocation() - Here);
		// Lambo finish (3.9 playfeel-13): robots of different heights step in closer: a smaller one punching a bigger one (its fist is
		// shorter than the target's body is wide: the arrival x the height ratio r), a bigger one punching a smaller one (its punch
		// comes down onto the smaller chest from ~2.2 m ahead: x r^2, the capsules about touching); equal heights = the jet's distance
		float Arrive = T.MeleeArriveDist;
		{
			float Dz = 0.f, ChestT = 0.f;
			if (MeleeHeightGap(O, Tg, Dz, ChestT))
			{
				const float Rt = FMath::Min(O->CapsuleHalf(), Tg->CapsuleHalf()) / FMath::Max(FMath::Max(O->CapsuleHalf(), Tg->CapsuleHalf()), 1.f);
				Arrive *= O->CapsuleHalf() > Tg->CapsuleHalf() ? Rt * Rt : Rt;
			}
		}
		const float Gap = To.Size() - Tg->GetCapsuleComponent()->GetScaledCapsuleRadius() - Arrive;
		const float Left = FMath::Max(PunchHit - PunchT, 0.05f);
		float Sp = (PunchT < PunchHit && Gap > 0.f) ? FMath::Min(T.MeleeLungeSpeed, Gap / Left) : 0.f;
		// P46-repair: a running punch keeps the speed it can still shed before the arrival point (MeleeDrive brakes <= 8000 cm/s^2)
		// (planned at 5500 cm/s^2 with 2 m in hand and the target's approach speed taken off: a moving target is never run into)
		const float Closing = FMath::Max(-FVector::DotProduct(KFlat(Tg->GetVelocity()), To.GetSafeNormal()), 0.f);
		const float GapSafe = FMath::Max(Gap - 200.f - Closing * 0.3f, 0.f);
		Sp = FMath::Max(Sp, FMath::Min(FMath::Sqrt(2.f * 5500.f * GapSafe), KFlat(O->GetVelocity()).Size()));
		O->MeleeDrive(To.GetSafeNormal(), Sp, To.Rotation().Yaw);
	}
	else
	{
		const float V0 = FMath::Min(PunchEnterSpeed, FMath::Max(PunchEnterSpeed, T.MeleeBrakeSpeed));
		const float A = FMath::Clamp(PunchT / FMath::Max(T.MeleeBrakeTime, 0.01f), 0.f, 1.f);
		const float Sp = PunchEnterSpeed > T.MeleeBrakeSpeed ? FMath::Lerp(V0, T.MeleeBrakeSpeed, A) * (PunchT < PunchHit ? 1.f : FMath::Max(1.f - (PunchT - PunchHit) / 0.25f, 0.f))
			: FMath::Max(PunchEnterSpeed * (1.f - A), 0.f);
		const FVector Dir = KFlat(O->GetVelocity()).GetSafeNormal(UE_SMALL_NUMBER, O->GetActorForwardVector());
		O->MeleeDrive(Dir, Sp, O->GetActorRotation().Yaw);
	}
	if (!bPunchHitDone && PunchT >= PunchHit) { bPunchHitDone = true; MeleeHitTest(); }
	const float RecoverEnd = FMath::Min(PunchHit + T.ComboRecover, PunchLen);
	if (bPunchBuffered && bPunchHitDone && PunchT >= RecoverEnd * 0.999f && MeleeStep < 3)
	{
		LastComboStep = MeleeStep;
		StartPunch(MeleeStep + 1);
		return;
	}
	if (PunchT >= PunchLen)
	{
		LastComboStep = MeleeStep; LastPunchEndT = Now;
		MeleeStep = 0; PunchClip = nullptr; TargetId = -1; MeleeTarget = nullptr;
		O->bMeleeDrive = false;
		if (LastComboStep >= 3) LastComboStep = 0;
	}
}

void URJCombatComponent::MeleeHitTest()
{
	const URJTuning& T = Tu();
	ARJCharacter* O = Owner.Get();
	USkeletalMeshComponent* SK = O->GetMesh();
	const bool bRight = MeleeStep != 1;   // jab = left
	const FName Hand = bRight ? URJAnimInstance::HandR : URJAnimInstance::HandL;
	const FVector Fist = SK->GetBoneIndex(Hand) != INDEX_NONE ? SK->GetBoneLocation(Hand) : O->GetActorLocation() + O->GetActorForwardVector() * T.MeleeFallback.Y + FVector(0.f, 0.f, T.MeleeFallback.Z - O->CapsuleHalf());   // lambo_phase1b: the owner's capsule half height (jet 400)
	TSet<ARJCharacter*> Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJMelee), false, O);
	// sphere sweep r 1.4 m from the fist over the last frames + the fallback sphere r 2.5 m at 4.5 m ahead, 5.5 m up
	TArray<FHitResult> Hs;
	GetWorld()->SweepMultiByChannel(Hs, PrevFist.IsNearlyZero() ? Fist : PrevFist, Fist + O->GetActorForwardVector() * 10.f, FQuat::Identity, RJ_ECC_WEAPON, FCollisionShape::MakeSphere(T.MeleeSweepRadius), Q);
	for (const FHitResult& H : Hs) if (ARJCharacter* C = Cast<ARJCharacter>(H.GetActor())) Hit.Add(C);
	TArray<FOverlapResult> Ov;
	FVector Fb = O->GetActorLocation() - FVector(0.f, 0.f, O->GetCapsuleComponent()->GetScaledCapsuleHalfHeight())
		+ O->GetActorForwardVector() * T.MeleeFallback.Y + FVector(0.f, 0.f, T.MeleeFallback.Z);
	// Lambo finish (3.9 playfeel-13): robots of different heights: the fallback sphere is centred on the target's chest
	float MeleeDz = 0.f, MeleeChestT = 0.f;
	const bool bHeightGap = MeleeHeightGap(O, MeleeTarget.Get(), MeleeDz, MeleeChestT);
	// and a bigger robot's sphere comes in to where its punch lands on the smaller one (its arrival x r^2: ahead x r^2, radius x r), so
	// a punch that ends metres from a smaller robot that walked away does not score
	float FbR = T.MeleeFallback.X;
	if (bHeightGap)
	{
		Fb.Z = MeleeChestT;
		if (const ARJCharacter* Tg = MeleeTarget.Get())
			if (O->CapsuleHalf() > Tg->CapsuleHalf())
			{
				const float Rt = Tg->CapsuleHalf() / FMath::Max(O->CapsuleHalf(), 1.f);
				Fb -= O->GetActorForwardVector() * T.MeleeFallback.Y * (1.f - Rt * Rt);
				FbR *= Rt;
			}
	}
	GetWorld()->OverlapMultiByChannel(Ov, Fb, FQuat::Identity, RJ_ECC_WEAPON, FCollisionShape::MakeSphere(FbR), Q);
	for (const FOverlapResult& R : Ov) if (ARJCharacter* C = Cast<ARJCharacter>(R.GetActor())) Hit.Add(C);
	bool bAny = false;
	for (ARJCharacter* C : Hit)
	{
		if (!C || C == O || C->Team == O->Team || C->IsDead() || C->IsVehicleForm()) continue;   // Lambo: vehicle form (C2)
		const float Dmg = T.PunchDamage[MeleeStep - 1];
		const FVector From = KFlat(O->GetActorLocation() - C->GetActorLocation()).GetSafeNormal();
		C->Combat->ApplyDamage(Dmg, O, From, MeleeStep == 3);
		if (MeleeStep < 3 && !C->IsDowned()) C->HitKick(-60.f, 0.f, 0.f);
		FrameEvents += FString::Printf(TEXT("melee_hit:%d "), MeleeStep);
		if (bHeightGap)   // (robots of different heights only: a jet / jetdef run's events stay the golden's, rule J)
		{
			// Lambo finish (car_enemies render check "fist to target bone <= 1.5 m on the hit frame"): the fist (hand joint) to the
			// target's nearest body bone, a bone = its joint -> child joint segment (pelvis-torso, torso-head, upper arms, thighs); the
			// nearest joint alone too, the height gap it aimed over, and where the fist was: the capsules' horizontal distance, the
			// fist ahead of the attacker along that line, its height above the target's feet, its side offset
			float Best = 1e9f, BestJ = 1e9f;
			if (USkeletalMeshComponent* TS = C->GetMesh())
			{
				auto Bl = [TS](FName B, FVector& Out) { if (TS->GetBoneIndex(B) == INDEX_NONE) return false; Out = TS->GetBoneLocation(B); return true; };
				FVector A, B2;
				for (FName B : { URJAnimInstance::BodyBone, URJAnimInstance::TorsoBone, URJAnimInstance::HeadBone, URJAnimInstance::UpperArmL,
					URJAnimInstance::UpperArmR, URJAnimInstance::ThighL, URJAnimInstance::ThighR })
					if (Bl(B, A)) BestJ = FMath::Min(BestJ, float(FVector::Dist(A, Fist)));
				const FName Segs[6][2] = { { URJAnimInstance::BodyBone, URJAnimInstance::TorsoBone }, { URJAnimInstance::TorsoBone, URJAnimInstance::HeadBone },
					{ URJAnimInstance::UpperArmL, URJAnimInstance::ForeArmL }, { URJAnimInstance::UpperArmR, URJAnimInstance::ForeArmR },
					{ URJAnimInstance::ThighL, URJAnimInstance::ShinL }, { URJAnimInstance::ThighR, URJAnimInstance::ShinR } };
				for (const auto& Sg : Segs)
					if (Bl(Sg[0], A) && Bl(Sg[1], B2)) Best = FMath::Min(Best, float(FMath::PointDistToSegment(Fist, A, B2)));
				if (Best > 1e8f) Best = BestJ;
			}
			const FVector Dl = KFlat(C->GetActorLocation() - O->GetActorLocation());
			const FVector Dn = Dl.GetSafeNormal(UE_SMALL_NUMBER, O->GetActorForwardVector());
			const FVector Fr = KFlat(Fist - O->GetActorLocation());
			const float Fz = float(Fist.Z - (C->GetActorLocation().Z - C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
			const FString Tok = FString::Printf(TEXT("%.1f:%.1f:%.3f:%.1f:%.1f:%.1f:%.1f:%.1f"), Best, MeleeDz, O->CapsuleHalf() / FMath::Max(C->CapsuleHalf(), 1.f),
				BestJ, float(Dl.Size()), float(FVector::DotProduct(Fr, Dn)), Fz, float(FVector::CrossProduct(Dn, Fr).Z));
			FrameEvents += FString::Printf(TEXT("melee_fist:%s "), *Tok);
			if (O->IsAI() && !C->IsAI()) C->NoteNextRow(FString::Printf(TEXT("melee_fist_in:%s"), *Tok));
		}
		LastHitPoint = Fist;
		bAny = true;
		if (MeleeStep == 3) { C->HitStop(T.HitStopTime); }
	}
	if (bAny)
	{
		if (SysPunch) O->Fx->Spawn(SysPunch, Fist, O->GetActorRotation(), { { TEXT("Scale"), MeleeStep == 3 ? 1.5f : 1.f } });
		else O->Fx->Sparks(Fist, -O->GetActorForwardVector(), 1.f, false);
		PlayCueAt(O, "punch_hit", Fist, MeleeStep == 3 ? 1.f : 0.8f);
		if (!O->IsAI()) O->KickCamera(MeleeStep == 3 ? 1.2f : 0.5f, 6.f, MeleeStep == 3 ? 0.6f : 0.3f);
		if (MeleeStep == 3) O->HitStop(T.HitStopTime);
	}
	else FrameEvents += TEXT("melee_whiff ");
}

// ---------------------------------------------------------------------------------------------- jet guns (6.1)
void URJCombatComponent::TickJetGuns(float Dt)
{
	const URJTuning& T = Tu();
	ARJCharacter* O = Owner.Get();
	const FRJInput& In = O->In;
	const bool bCarG = InCarGuns();   // Lambo finish (A9): false on every jet pawn
	const bool bWant = (InJet() || bCarG) && In.Fire > 0.5f && (!O->IsAI() || bFireToken);
	if (bGunsOverheated)
	{
		GunOverheatLeft -= Dt;
		if (GunOverheatLeft <= 0.f) { bGunsOverheated = false; GunFireT = 0.f; }
	}
	const bool bFireNow = bWant && !bGunsOverheated;
	GunSpin = bFireNow ? GunSpin + Dt : 0.f;
	if (!bFireNow)
	{
		GunFireT = FMath::Max(GunFireT - 2.f * Dt, 0.f);
		if (bGunLoop && O->Audio) { O->Audio->SetLoop("jet_guns", 0.f); O->Audio->PlayCue("jet_guns_tail"); bGunLoop = false; }
		GunAcc = 0.f;
		return;
	}
	if (!bGunLoop && O->Audio) { O->Audio->SetLoop("jet_guns", 1.f); bGunLoop = true; FrameEvents += TEXT("guns "); }
	if (GunSpin < T.JetGunSpinUp) return;
	GunFireT += Dt;
	if (GunFireT >= T.JetGunOverheatAfter)
	{
		bGunsOverheated = true; GunOverheatLeft = T.JetGunOverheatTime;
		FrameEvents += TEXT("guns_overheat ");
		if (O->Audio) { O->Audio->SetLoop("jet_guns", 0.f); O->Audio->PlayCue("jet_guns_tail"); bGunLoop = false; }
		return;
	}
	GunAcc += Dt * T.JetGunRate;
	// Lambo finish (A9): the car fires along its body (MeshPivot: the yaw with the chassis pitch / roll) from CarGun_L / _R
	const FVector Nose = bCarG ? O->MeshPivot->GetForwardVector() : O->Att.GetForwardVector();
	// the MouseFlight aim if within JetGunAimConeDeg of the nose, else the nose
	FVector Dir = Nose;
	if (!O->In.bPad && !O->Aim.IsNearlyZero() && FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(O->Aim.GetSafeNormal(), Nose), -1.f, 1.f))) <= T.JetGunAimConeDeg) Dir = O->Aim.GetSafeNormal();
	if (!AIAimDir.IsNearlyZero()) Dir = AIAimDir.GetSafeNormal();
	if (AimErrorDeg > 0.f) Dir = O->Rng.VRandCone(Dir, FMath::DegreesToRadians(AimErrorDeg));
	USkeletalMeshComponent* Jet = O->Jet32;
	while (GunAcc >= 1.f)
	{
		GunAcc -= 1.f;
		++GunRound;
		const FName Sock = bCarG ? ((GunRound & 1) ? FName("CarGun_L") : FName("CarGun_R")) : ((GunRound & 1) ? FName("Gun_L") : FName("Gun_R"));
		FVector Mz = O->MeshPivot->GetComponentLocation() + Nose * 600.f;
		if (bCarG) Mz = O->MeshPivot->GetComponentLocation() + Nose * (O->Def->Car.BodyHalfCm.X + 20.f);   // (no socket: the nose)
		if (Jet && Jet->DoesSocketExist(Sock)) Mz = Jet->GetSocketLocation(Sock);
		else if (!bCarG && Jet && Jet->DoesSocketExist("Gun_Nose")) Mz = Jet->GetSocketLocation("Gun_Nose");
		if (bCarG && Shots < 4) FrameEvents += FString::Printf(TEXT("car_gun:%s:%.1f:%.1f:%.1f "), *Sock.ToString(), Mz.X, Mz.Y, Mz.Z);
		FVector RDir = Dir;
		if (!AIAimPoint.IsNearlyZero()) { RDir = (AIAimPoint - Mz).GetSafeNormal(UE_SMALL_NUMBER, Dir); if (AimErrorDeg > 0.f) RDir = O->Rng.VRandCone(RDir, FMath::DegreesToRadians(AimErrorDeg)); }
		NoteLeadMiss(O, Mz, AIAimPoint, GunRound);   // Lambo finish (B7): only an AI's round at the player in Drive
		FHitResult H; ARJCharacter* Tgt = nullptr;
		const bool bHit = Hitscan(Mz, RDir, T.JetGunRange, O->IsAI() ? 0.f : T.JetGunMagnetDeg, H, Tgt);
		++Shots; bFiring = true;
		if ((GunRound % FMath::Max(T.JetTracerEvery, 1)) == 0)
		{
			if (SysTracer) O->Fx->Spawn(SysTracer, Mz, RDir.Rotation(), { { TEXT("Speed"), (T.JetTracerSpeed + O->GetVelocity().Size()) / 100.f }, { TEXT("Distance"), (bHit ? H.Distance : T.JetGunRange) / 100.f }, { TEXT("Enemy"), O->IsAI() ? 1.f : 0.f } });
			if (SysJetMuzzle) O->Fx->Spawn(SysJetMuzzle, Mz, RDir.Rotation(), { { TEXT("Scale"), 1.f } });
		}
		// P48-audio: FX + world impact on every 2nd round as before; a round on a character plays its metal hit every round
		// (MetalHit keeps <= one per 0.05 s per shooter)
		if (bHit && (GunRound % 2) == 0) Impact(H, true);
		else if (bHit && Cast<ARJCharacter>(H.GetActor())) MetalHit(H.ImpactPoint, true);
		if (Tgt) { Tgt->Combat->ApplyDamage(O->IsAI() ? T.EnemyJetGunDamage : T.JetGunDamage, O, -RDir); FrameEvents += FString::Printf(TEXT("hit:%d "), IdOf(Tgt)); }
	}
	FrameEvents += TEXT("shot ");
}

// ---------------------------------------------------------------------------------------------- upper-body pose
void URJCombatComponent::TickUpperPose(float Dt)
{
	const URJTuning& T = Tu();
	ARJCharacter* O = Owner.Get();
	URJAnimInstance* A = O->RJAnim();
	if (!A) return;
	FRJPoseInput& P = A->Pose;
	const bool bFoot = OnFoot();
	const bool bArmed = bFoot && (bAiming || BlasterDeployA > 0.5f) && MeleeStep == 0 && !O->IsDowned();
	// aim direction (world) -> TORSO yaw twist (<= +-70 deg, never a roll: J2) and the blaster arm along it
	FVector View; const FVector Dir = ViewAimDir(View);
	FVector AimDirW = Dir;
	// P46-cam (v8 finding 4): the arm aims at what is under the reticle EVERY armed frame (the camera ray's first hit on
	// RJWeapon / ground, else the ray at BlasterRange), not at the last shot's point; bots with AIAimPoint aim at it
	if (bArmed)
	{
		if (!AIAimPoint.IsNearlyZero()) AimPoint = AIAimPoint;
		else if (AIAimDir.IsNearlyZero())
		{
			FHitResult H; ARJCharacter* Tg = nullptr;
			Hitscan(View, Dir, T.BlasterRange, 0.f, H, Tg);
			AimPoint = H.bBlockingHit ? FVector(H.ImpactPoint) : View + Dir * T.BlasterRange;
			// never behind / beside the fist (a ray hit right in front of the camera): along the ray, >= 30 m out
			const FVector Mz = BlasterMuzzle();
			if (FVector::DotProduct(AimPoint - Mz, Dir) < 1500.f) AimPoint = View + Dir * FMath::Max(FVector::Dist(View, Mz) + 3000.f, 3000.f);
		}
	}
	if (!AimPoint.IsNearlyZero() && bArmed) AimDirW = (AimPoint - BlasterMuzzle()).GetSafeNormal(UE_SMALL_NUMBER, Dir);
	const float Rel = FRotator::NormalizeAxis(Dir.Rotation().Yaw - O->GetActorRotation().Yaw);
	const float TwistGoal = bArmed ? FMath::Clamp(Rel, -T.TorsoTwistMaxDeg, T.TorsoTwistMaxDeg) : 0.f;
	TwistYaw = FMath::FInterpTo(TwistYaw, TwistGoal, Dt, 10.f);
	ArmAimW = FMath::FInterpConstantTo(ArmAimW, bArmed ? 1.f : 0.f, Dt, 6.f);
	// standing still while aiming far off: the body turns toward the aim (the twist keeps the rest)
	// (P46-cam: while aiming already beyond AimBodyTurnDeg, so the right arm points into the screen, not across the body)
	// P46-repair (critic_controls "while aiming the body turns in 12 deg clicks with 2-4 frame holds"): the turn was the 720 deg/s
	// facing rate switched on past the threshold and off below it. Now the body follows the view smoothly: past the threshold
	// it starts turning, the yaw rate eases with the remaining angle (6 /s of it, <= 300 deg/s, its own change <= 1500 deg/s^2)
	// and the turn ends inside 3 deg; a camera pan at 150 deg/s is followed ~25 deg behind without a stop-start
	{
		const bool bCanTurn = bArmed && O->GetVelocity().Size2D() < 100.f && O->Mode == ERJMode::Robot;
		if (!bCanTurn) { bAimTurning = false; AimTurnRate = 0.f; }
		else
		{
			if (FMath::Abs(Rel) > (bAiming ? T.AimBodyTurnDeg : 60.f)) bAimTurning = true;
			if (bAimTurning && FMath::Abs(Rel) < 3.f && FMath::Abs(AimTurnRate) < 30.f) bAimTurning = false;
			const float Want = bAimTurning ? FMath::Clamp(Rel * 6.f, -300.f, 300.f) : 0.f;
			AimTurnRate = FMath::FInterpConstantTo(AimTurnRate, Want, Dt, 1500.f);
			if (FMath::Abs(AimTurnRate) > 0.01f)
			{
				const float Step = FMath::Clamp(AimTurnRate * Dt, -FMath::Abs(Rel), FMath::Abs(Rel));
				O->SetActorRotation(FRotator(0.f, O->GetActorRotation().Yaw + Step, 0.f));
			}
		}
	}
	// recoil + hurt flinch (damped springs on the TORSO pitch / roll)
	RecoilKick = FMath::FInterpTo(RecoilKick, 0.f, Dt, 18.f);
	const float K = 120.f;
	FlinchPV += (-K * FlinchP - 2.f * 0.6f * FMath::Sqrt(K) * FlinchPV) * Dt; FlinchP += FlinchPV * Dt;
	FlinchRV += (-K * FlinchR - 2.f * 0.6f * FMath::Sqrt(K) * FlinchRV) * Dt; FlinchR += FlinchRV * Dt;
	P.TorsoTwistYaw = bFoot ? TwistYaw : 0.f;
	// P46-repair: no TORSO kick off foot (the jet's panels are TORSO children; a hit jet showed sky between its parts)
	if (!bFoot) { FlinchP = FlinchR = FlinchPV = FlinchRV = 0.f; RecoilKick = 0.f; }
	P.TorsoKick = FVector2D(FlinchP - RecoilKick * 2.f, FlinchR);
	// Lambo finish (3.9 playfeel-13): a punch at a robot of another height leans the torso FORWARD into it (TorsoKick.X > 0 = the
	// torso pitched forward / down; the recoil's negative kick is back): a bigger robot down onto the smaller one's chest (atan of the
	// height gap over 0.6 x the punch reach, <= 40 deg: the 8 m enemy's fists from ~6 m onto the 5 m robot's torso), a smaller one into
	// the bigger one's hips (atan over the reach, <= 30 deg; the 8 m robot's chest is above a 5 m robot's reach: its fist lands on the
	// pelvis / thighs). Measured on car_enemies (fist to the target's bone segments); rate-limited 150 deg/s so a combo keeps the lean;
	// 0 = the jet's path (nothing added)
	{
		float Want = 0.f, Dz = 0.f, ChestT = 0.f;
		if (MeleeStep > 0 && bFoot && MeleeHeightGap(O, MeleeTarget.Get(), Dz, ChestT))
		{
			const float Reach = FMath::Max(T.MeleeFallback.Y, 100.f) * (Dz < 0.f ? 0.6f : 1.f);
			Want = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(FMath::Abs(Dz), Reach)), 0.f, Dz < 0.f ? 40.f : 30.f);
		}
		if (Want != 0.f || MeleePitchNow != 0.f)
		{
			MeleePitchNow = FMath::FInterpConstantTo(MeleePitchNow, Want, Dt, 150.f);
			if (FMath::Abs(MeleePitchNow) < 0.01f && Want == 0.f) MeleePitchNow = 0.f;
			P.TorsoKick.X += MeleePitchNow;
		}
	}
	P.ArmAimW = ArmAimW;
	P.AimDirCS = O->GetMesh()->GetComponentTransform().InverseTransformVectorNoScale(AimDirW);
	static const bool bArmDbg = FParse::Param(FCommandLine::Get(), TEXT("rjarmdbg"));
	if (bArmDbg && !O->IsAI() && bArmed && FMath::Fmod(O->GetWorldTime(), 0.25f) < Dt)
	{
		USkeletalMeshComponent* SK = O->GetMesh();
		auto CSL = [SK](FName B) { return SK->GetBoneIndex(B) != INDEX_NONE ? SK->GetBoneLocation(B, EBoneSpaces::ComponentSpace) : FVector::ZeroVector; };
		const FVector Sh = CSL(URJAnimInstance::UpperArmR), El = CSL(URJAnimInstance::ForeArmR), Ha = CSL(URJAnimInstance::HandR);
		UE_LOG(LogRJ, Display, TEXT("armdbg t=%.2f w=%.2f aimW %s aimCS %s | sh->el %s el->ha %s | scale %s rot %s"), O->GetWorldTime(), ArmAimW,
			*AimDirW.ToCompactString(), *P.AimDirCS.ToCompactString(), *(El - Sh).GetSafeNormal().ToCompactString(), *(Ha - El).GetSafeNormal().ToCompactString(),
			*SK->GetComponentScale().ToCompactString(), *SK->GetComponentRotation().ToCompactString());
	}
	// upper-body clip: punch > hurt > shoot aim
	P.Upper = FRJPoseLayer(); P.UpperAlpha = 0.f; P.UpperFull = 0.f; P.bUpperKeepLeftArm = false;
	P.PunchW = 0.f;
	if (MeleeStep > 0)
	{
		FlinchSkipHurtT = LastHurtT;   // P46-repair (rule 23): a hit taken during the combo never resumes its flinch mid-clip after it
		const float In = KSmooth(PunchT / 0.06f), Out = KSmooth((PunchLen - PunchT) / 0.1f);
		if (PunchClip && PunchClip->Anim)
		{
			P.Upper.Seq = PunchClip->Anim; P.Upper.Time = PunchT; P.Upper.bLoop = false; P.UpperAlpha = FMath::Min(In, Out);
			// the boxing clips are full body in place (stance, weight shift): their legs only when the robot stands
			P.UpperFull = 1.f - FMath::Clamp((O->GetVelocity().Size2D() - 50.f) / 250.f, 0.f, 1.f);
		}
		else
		{
			// procedural fallback: the fist extends to the hit event, holds 0.05 s, retracts
			const float Ext = PunchT < PunchHit ? KSmooth(PunchT / FMath::Max(PunchHit, 0.02f)) : 1.f - KSmooth((PunchT - PunchHit - 0.05f) / FMath::Max(PunchLen - PunchHit - 0.05f, 0.05f));
			P.PunchW = FMath::Clamp(Ext, 0.f, 1.f);
			P.PunchSide = MeleeStep == 1 ? -1.f : 1.f;
			P.PunchKind = MeleeStep - 1;
			P.TorsoTwistYaw = (MeleeStep == 1 ? 12.f : -18.f) * (1.f - 2.f * P.PunchW);   // wind-up, then the shoulder through
		}
		P.ArmAimW = 0.f;
	}
	else if (O->GetWorldTime() - LastHurtT < 1.0f && !bArmed && bFoot && LastHurtT != FlinchSkipHurtT)
	{
		// hurt flinch (upper-body override; frame 0 == A_Idle frame 0): the flinch peaks at ~0.5-0.66 s, faded out by 1 s
		const FVector Lf = O->GetActorTransform().InverseTransformVectorNoScale(-LastHurtDir);
		static const FName Hr[3] = { "HurtF", "HurtL", "HurtR" };
		const int32 Hi = FMath::Abs(Lf.Y) > FMath::Abs(Lf.X) ? (Lf.Y > 0.f ? 2 : 1) : 0;
		if (URJClipData* H = O->ClipFor(Hr[Hi]))
			if (H->Anim) { const float t = O->GetWorldTime() - LastHurtT; P.Upper.Seq = H->Anim; P.Upper.Time = t; P.UpperAlpha = FMath::Min(KSmooth(t / 0.05f), KSmooth((1.f - t) / 0.3f)) * 0.85f; }
	}
	else if (O->Mode == ERJMode::Fall && O->Clock.Clip && O->Clock.Clip == O->ClipFor("FallPose") && O->ClipFor("FallLoop") && O->ClipFor("FallLoop")->Anim
		&& !O->IsDowned())
	{
		// P46-repair (JC P44 "instead of a static looking fall with one foot down"): while the reach pose shows in a fall (a short
		// drop, the last 0.4 s before a touchdown) the fall loop's arms keep flailing over it (upper body only: the legs keep the
		// reach the landing clips start from); eased in by the upper layer's mid-entry ramp, faded by its outgoing layer
		URJClipData* L = O->ClipFor("FallLoop");
		P.Upper.Seq = L->Anim; P.Upper.Time = FMath::Fmod(O->FallArmT, FMath::Max(L->GetLength(), 0.1f)); P.Upper.bLoop = true;
		P.UpperAlpha = 0.7f; P.UpperFull = 0.f;
	}
	else if (ArmAimW > 0.f)
	{
		// A_ShootAim_R (2 s breathing loop, the right arm straight along the actor forward); the arm aim still corrects the pitch.
		// P45: the left arm stays on the run / idle (the clip's left guard fist beside the head read as a waving open hand)
		if (URJClipData* S = O->ClipFor("ShootAim"))
			if (S->Anim) { P.Upper.Seq = S->Anim; P.Upper.Time = FMath::Fmod(O->GetWorldTime(), FMath::Max(S->GetLength(), 0.1f)); P.Upper.bLoop = true; P.UpperAlpha = ArmAimW; P.bUpperKeepLeftArm = true; }
	}
	// fist position history for the melee sweep
	{
		USkeletalMeshComponent* SK = O->GetMesh();
		const FName Hand = MeleeStep == 1 ? URJAnimInstance::HandL : URJAnimInstance::HandR;
		PrevFist = SK->GetBoneIndex(Hand) != INDEX_NONE ? SK->GetBoneLocation(Hand) : FVector::ZeroVector;
	}
	// aim mode caps the speed to the walk band (SPEC 5.3)
	if (bAiming && O->RJMove()->DesiredSpeed > T.WalkBandMax) O->RJMove()->DesiredSpeed = T.WalkBandMax;
}

// ---------------------------------------------------------------------------------------------- missiles (6.2, phase 2)
void URJCombatComponent::TickMissiles(float Dt)
{
	const URJTuning& T = Tu();
	ARJCharacter* O = Owner.Get();
	if (!T.bMissiles || O->IsAI()) { bLocked = false; LockT = 0.f; return; }
	// reload: one at a time, MissileReload s each
	if (MissilesReady < T.MissileReady)
	{
		MissileReloadT += Dt;
		if (MissileReloadT >= T.MissileReload) { ++MissilesReady; MissileReloadT = 0.f; }
	}
	const bool bCarM = InCarGuns();   // Lambo finish (A9): the car's missile (B / RMB); false on every jet pawn
	if (!InJet() && !bCarM) { bLocked = false; LockT = 0.f; LockTarget = nullptr; return; }
	// lock: the nearest hostile within MissileLockDeg of the nose and MissileLockRange, held MissileLockTime
	const FVector Nose = bCarM ? O->MeshPivot->GetForwardVector() : O->Att.GetForwardVector();
	const FVector P = O->GetActorLocation();
	ARJCharacter* Best = nullptr; float BestA = T.MissileLockDeg;
	for (TActorIterator<ARJCharacter> It(GetWorld()); It; ++It)
	{
		ARJCharacter* C = *It;
		if (C == O || C->Team == O->Team || C->IsDead() || C->IsHidden()) continue;
		const FVector To = C->GetActorLocation() - P;
		if (To.Size() > T.MissileLockRange) continue;
		const float A = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(To.GetSafeNormal(), Nose), -1.f, 1.f)));
		if (A < BestA) { BestA = A; Best = C; }
	}
	if (Best && Best == LockTarget.Get()) LockT += Dt; else { LockTarget = Best; LockT = 0.f; }
	const bool bWasLocked = bLocked;
	bLocked = Best && LockT >= T.MissileLockTime;
	if (bLocked && !bWasLocked) { if (O->Audio) O->Audio->PlayCue("missile_lock"); FrameEvents += TEXT("lock "); }
	if (!O->In.bMissileEdge || MissilesReady <= 0) return;
	// launch from Missile_L / Missile_R (alternating), else under the wing roots; unlocked = dumb-fire
	ARJMissile* Ms = nullptr;
	for (const TObjectPtr<ARJMissile>& Mi : MissilePool) if (Mi && !Mi->IsFlying()) { Ms = Mi; break; }
	if (!Ms && MissilePool.Num() < 8)
	{
		FActorSpawnParameters SP; SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Ms = GetWorld()->SpawnActor<ARJMissile>(ARJMissile::StaticClass(), P, FRotator::ZeroRotator, SP);
		if (Ms) MissilePool.Add(Ms);
	}
	if (!Ms) return;
	const FName Sock = (MissilesReady & 1) ? FName("Missile_L") : FName("Missile_R");
	FVector L = P - O->Att.GetUpVector() * 150.f + O->Att.GetRightVector() * ((MissilesReady & 1) ? -250.f : 250.f);
	if (bCarM)
	{
		// the car: off the front intake on that side (CarGun_L / _R), 30 cm up, else over the bonnet
		const FName CS = (MissilesReady & 1) ? FName("CarGun_L") : FName("CarGun_R");
		L = (O->Jet32 && O->Jet32->DoesSocketExist(CS)) ? O->Jet32->GetSocketLocation(CS) + FVector(0.f, 0.f, 30.f)
			: O->MeshPivot->GetComponentLocation() + Nose * O->Def->Car.BodyHalfCm.X + FVector(0.f, 0.f, 60.f);
	}
	if (O->Jet32 && O->Jet32->DoesSocketExist(Sock)) L = O->Jet32->GetSocketLocation(Sock);
	Ms->Launch(O, L, O->GetVelocity() + Nose * 1500.f, bLocked ? LockTarget.Get() : nullptr);
	--MissilesReady;
	if (O->Audio) O->Audio->PlayCue("missile_launch");
	FrameEvents += bLocked ? TEXT("missile_locked ") : TEXT("missile ");
}
