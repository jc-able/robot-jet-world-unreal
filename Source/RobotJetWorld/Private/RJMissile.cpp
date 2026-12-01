// P44 phase 2 missile (SPEC v3 6.2). cpp_combat.
#include "RJMissile.h"
#include "RobotJetWorld.h"
#include "RJCharacter.h"
#include "RJCombatComponent.h"
#include "RJGameConfig.h"
#include "RJTuning.h"
#include "RJFxComponent.h"
#include "RJAudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "NiagaraFunctionLibrary.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "CollisionQueryParams.h"

ARJMissile::ARJMissile()
{
	PrimaryActorTick.bCanEverTick = true;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetGenerateOverlapEvents(false);
	SetActorHiddenInGame(true);
	SetActorTickEnabled(false);
}

void ARJMissile::Launch(ARJCharacter* InOwner, const FVector& Loc, const FVector& InVel, ARJCharacter* InTarget)
{
	Shooter = InOwner; Target = InTarget;
	Vel = InVel; Age = 0.f; bFlying = true; PrevLos = FVector::ZeroVector;
	SetActorLocationAndRotation(Loc, InVel.Rotation());
	if (URJGameConfig* Cfg = URJGameConfig::Get())
	{
		if (Cfg->Missile && !Mesh->GetStaticMesh()) Mesh->SetStaticMesh(Cfg->Missile);
		UNiagaraSystem* Sys = Cfg->MissileTrail ? Cfg->MissileTrail.Get() : LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/RobotJet/FX/NS_MissileTrail.NS_MissileTrail"), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (Sys && !Trail) Trail = UNiagaraFunctionLibrary::SpawnSystemAttached(Sys, Mesh, NAME_None, FVector::ZeroVector, FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, false, true, ENCPoolMethod::None);
		else if (Trail) Trail->Activate(true);
	}
	SetActorHiddenInGame(false);
	SetActorTickEnabled(true);
}

void ARJMissile::Stow()
{
	bFlying = false;
	if (Trail) Trail->Deactivate();
	SetActorHiddenInGame(true);
	SetActorTickEnabled(false);
}

void ARJMissile::Explode(const FVector& At, ARJCharacter* Direct)
{
	const URJTuning& T = URJTuning::Get();
	ARJCharacter* O = Shooter.Get();
	// direct hit: full damage; splash: linear falloff to 0 at MissileSplash
	for (TActorIterator<ARJCharacter> It(GetWorld()); It; ++It)
	{
		ARJCharacter* C = *It;
		if (!C || C == O || C->IsDead() || C->IsHidden() || (O && C->Team == O->Team)) continue;
		const float D = FVector::Dist(C->GetActorLocation(), At);
		const float Dmg = C == Direct ? T.MissileDamage : (D < T.MissileSplash ? T.MissileDamage * (1.f - D / T.MissileSplash) : 0.f);
		if (Dmg <= 0.f || !C->Combat) continue;
		const bool bFoot = C->GetMode() == ERJMode::Robot || C->GetMode() == ERJMode::Land;
		C->Combat->ApplyDamage(Dmg, O, (At - C->GetActorLocation()).GetSafeNormal(), bFoot && Dmg >= 40.f);
		if (C->GetMode() == ERJMode::Jet) C->JetJolt(8.f);
	}
	if (O)
	{
		UNiagaraSystem* Sys = O->Cfg && O->Cfg->ExplosionBig ? O->Cfg->ExplosionBig.Get() : nullptr;
		if (Sys) O->Fx->Spawn(Sys, At, FRotator::ZeroRotator, { { TEXT("Scale"), 0.35f }, { TEXT("Intensity"), 0.6f } });
		else O->Fx->Sparks(At, FVector::UpVector, 2.f, false);
		if (O->Audio) O->Audio->PlayCue("missile_hit");
	}
	Stow();
}

void ARJMissile::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!bFlying) return;
	const URJTuning& T = URJTuning::Get();
	Age += Dt;
	if (Age > T.MissileLife) { Explode(GetActorLocation(), nullptr); return; }
	const FVector P = GetActorLocation();
	float S = FMath::Min(Vel.Size() + T.MissileAccel * Dt, T.MissileMaxSpeed);
	FVector Dir = Vel.GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
	ARJCharacter* Tg = Target.Get();
	if (Tg && !Tg->IsDead() && !Tg->IsHidden())
	{
		// proportional navigation: a_n = N * Vc * LOS rate, capped at MissileTurnDeg/s
		const FVector Los = (Tg->GetActorLocation() - P);
		const FVector LosN = Los.GetSafeNormal();
		if (!PrevLos.IsNearlyZero() && Dt > 0.f)
		{
			const FVector Omega = FVector::CrossProduct(PrevLos, LosN) / Dt;   // rad/s
			const float Vc = FMath::Max(-FVector::DotProduct(Tg->GetVelocity() - Vel, LosN), 1000.f);
			const FVector Acc = T.MissileNav * Vc * FVector::CrossProduct(Omega, LosN);
			const FVector NewDir = (Dir * S + Acc * Dt).GetSafeNormal(UE_SMALL_NUMBER, Dir);
			Dir = FMath::VInterpNormalRotationTo(Dir, NewDir, 1.f, T.MissileTurnDeg * Dt);
		}
		PrevLos = LosN;
		if (Los.Size() < T.MissileFuse) { Explode(P, Tg); return; }
	}
	Vel = Dir * S;
	const FVector NextP = P + Vel * Dt;
	FHitResult H;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJMissile), false, this);
	if (Shooter.IsValid()) Q.AddIgnoredActor(Shooter.Get());
	if (GetWorld()->SweepSingleByChannel(H, P, NextP, FQuat::Identity, RJ_ECC_WEAPON, FCollisionShape::MakeSphere(60.f), Q)
		|| GetWorld()->LineTraceSingleByChannel(H, P, NextP, RJ_ECC_GROUND, Q))
	{
		Explode(H.ImpactPoint, Cast<ARJCharacter>(H.GetActor()));
		return;
	}
	SetActorLocationAndRotation(NextP, Dir.Rotation());
}
