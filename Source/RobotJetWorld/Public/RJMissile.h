#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RJMissile.generated.h"

class ARJCharacter; class UStaticMeshComponent; class UNiagaraComponent;

/** P44 phase 2 (SPEC v3 6.2, switch URJTuning::bMissiles): a guided missile. Proportional navigation (N = MissileNav) toward
 *  a locked target, max turn MissileTurnDeg/s, accelerating to MissileMaxSpeed, life MissileLife, proximity fuse
 *  MissileFuse, MissileDamage + MissileSplash splash; unlocked = dumb-fire. Pooled by the shooter's combat component. */
UCLASS()
class ROBOTJETWORLD_API ARJMissile : public AActor
{
	GENERATED_BODY()
public:
	ARJMissile();
	virtual void Tick(float Dt) override;
	void Launch(ARJCharacter* InOwner, const FVector& Loc, const FVector& Vel, ARJCharacter* InTarget);
	bool IsFlying() const { return bFlying; }
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Mesh;
	UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> Trail;
private:
	void Explode(const FVector& At, ARJCharacter* Direct);
	void Stow();
	TWeakObjectPtr<ARJCharacter> Shooter;
	TWeakObjectPtr<ARJCharacter> Target;
	FVector Vel = FVector::ZeroVector;
	FVector PrevLos = FVector::ZeroVector;
	float Age = 0.f;
	bool bFlying = false;
};
