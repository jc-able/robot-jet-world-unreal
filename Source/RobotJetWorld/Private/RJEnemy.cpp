// P44 enemy transformer (SPEC v3 7.2). cpp_combat.
#include "RJEnemy.h"
#include "RobotJetWorld.h"
#include "RJEnemyController.h"
#include "RJCombatComponent.h"
#include "RJMovement.h"
#include "RJAudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

ARJEnemy::ARJEnemy(const FObjectInitializer& OI) : Super(OI)
{
	bAI = true; Team = 1;
	AIControllerClass = ARJEnemyController::StaticClass();
	AutoPossessAI = EAutoPossessAI::Spawned;
	if (FillLight) { FillLight->SetAutoActivate(false); FillLight->SetVisibility(false); }
}

void ARJEnemy::BeginPlay()
{
	Super::BeginPlay();
	if (FillLight) { FillLight->SetVisibility(false); FillLight->Deactivate(); }
	ApplyEnemyLook();
}

void ARJEnemy::ApplyEnemyLook()
{
	// M_RobotMaster (ue_content): PaintTint (vector), TintAmount (scalar), EyeGlow (vector, HDR; a scalar of that name is set
	// too if the material has one): gunmetal paint, crimson accents, a red canopy / eye glow. Missing parameters are ignored.
	const FLinearColor Gunmetal(0.16f, 0.17f, 0.19f), Crimson(1.f, 0.05f, 0.03f);
	for (USkeletalMeshComponent* C : { GetMesh(), Stage41.Get(), Stage42.Get(), Stage34.Get(), Jet32.Get() })
	{
		if (!C || !C->GetSkeletalMeshAsset()) continue;
		for (int32 i = 0; i < C->GetNumMaterials(); ++i)
		{
			UMaterialInstanceDynamic* MID = C->CreateDynamicMaterialInstance(i);
			if (!MID) continue;
			MID->SetVectorParameterValue(TEXT("PaintTint"), Gunmetal);
			MID->SetScalarParameterValue(TEXT("TintAmount"), 0.85f);
			MID->SetVectorParameterValue(TEXT("AccentTint"), Crimson);
			MID->SetVectorParameterValue(TEXT("EyeGlow"), Crimson * 6.f);
			MID->SetScalarParameterValue(TEXT("EyeGlow"), 1.f);
		}
	}
}

void ARJEnemy::Park()
{
	bParked = true;
	SetActorHiddenInGame(true);
	SetActorEnableCollision(false);
	if (URJMovement* M = RJMove()) { M->StopMovementImmediately(); M->SetMovementMode(MOVE_None); }
	if (Audio) Audio->StopAllLoops();
	GetMesh()->bPauseAnims = true;
}

void ARJEnemy::Unpark(const FVector& Loc, float Yaw, bool bJet, float Speed)
{
	bParked = false;
	SetActorEnableCollision(true);
	GetMesh()->bPauseAnims = false;
	Revive(Loc, Yaw, bJet, Speed);
	if (ARJEnemyController* C = Cast<ARJEnemyController>(GetController()))
		C->SetState(bJet ? ERJEnemyState::JetPatrol : (C->Role == ERJEnemyRole::Roof ? ERJEnemyState::RoofGuard : ERJEnemyState::RobotFight));
}
