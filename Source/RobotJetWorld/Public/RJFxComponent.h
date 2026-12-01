#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "RJTypes.h"
#include "RJFxComponent.generated.h"

class UNiagaraSystem; class UNiagaraComponent; class URJGameConfig; class UMaterialInterface;

/** Spawns the INTERFACES F effects (one-shots at a location with float user parameters, decals). */
UCLASS(ClassGroup = (RJ), meta = (BlueprintSpawnableComponent))
class ROBOTJETWORLD_API URJFxComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	void Init(URJGameConfig* InCfg);
	/** the PM_Soft footstep system (config slot, else /Game/RobotJet/FX/NS_FootGrass, else null) */
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> FootGrass;
	/** P40: the sonic boom's vapor cone (config slot vapor_cone, else /Game/RobotJet/FX/NS_VaporCone, else null); pre-warmed */
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> VaporCone;
	UNiagaraComponent* Spawn(UNiagaraSystem* Sys, const FVector& Loc, const FRotator& Rot, const TMap<FName, float>& Params = {}, float CompScale = 1.f);
	/** footstep / push-off dust by surface */
	/** m3 brief 5: Yaw = travel direction (the systems' +X) */
	void Step(const FVector& Loc, ERJSurface Surf, float Scale = 1.f, float Yaw = 0.f);
	/** landing by surface: Hard = NS_LandDust (+ crack, debris when heavy); Soft = grass puff (no brown smoke); Snow = NS_SnowPuff;
	 *  Water = NS_Splash + NS_Wake */
	void Land(const FVector& Loc, ERJSurface Surf, float Scale, bool bHeavy, float Yaw = 0.f);
	void Sparks(const FVector& Loc, const FVector& Normal, float Rate, bool bScrape);
	/** every effect once, behind the spawn fade (SPEC 3 pre-warm) */
	void PreWarm(const FVector& Loc);
	/** m3 brief 3: the pre-warm components (spawned 500 m below the start at 1/100 scale), released after a few frames */
	UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> PreWarmComps;
	void ReleasePreWarm();
	int32 SpawnCount = 0;
	FString SpawnedThisFrame;
	UPROPERTY(Transient) TObjectPtr<URJGameConfig> Cfg;
private:
	/** lambo_phase0b: bot runs (-rjbot= / -rjseed=) draw the crack decal yaw from this stream (seeded per owner); normal play
	 *  keeps FMath::FRandRange. Mode: -1 = not decided yet, 0 = normal play, 1 = bot run */
	FRandomStream FxRng;
	int8 FxRngMode = -1;
	bool UseFxRng();
};
