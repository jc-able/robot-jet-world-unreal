#pragma once
#include "CoreMinimal.h"
#include "RJCharacter.h"
#include "RJEnemy.generated.h"

/** P44 (SPEC v3 7.2): an enemy transformer = an ARJCharacter on team 1, possessed by ARJEnemyController, driven through the same
 *  FRJInput / SetBotInput path as the test bots (folds, dives, unfolds, roll chains, crashes and landings like the player).
 *  Gated: no camera, exposure, fill lights, look residency, spawn pre-warm, CSV row (unless -rjlogenemy); reduced loops;
 *  gunmetal + crimson tint (M_RobotMaster PaintTint / TintAmount / EyeGlow via MIDs). */
UCLASS()
class ROBOTJETWORLD_API ARJEnemy : public ARJCharacter
{
	GENERATED_BODY()
public:
	ARJEnemy(const FObjectInitializer& OI);
	virtual void BeginPlay() override;
	/** M_RobotMaster tint params on every stage's MIDs */
	void ApplyEnemyLook();
	/** index in the director (0..N-1), spawn role */
	int32 EnemyIndex = 0;
	/** a test dummy: possessed but no AI input (stands / flies straight) */
	bool bDummy = false;
	/** parked = hidden, no collision, not ticking its AI (dead and waiting, or not yet activated) */
	bool bParked = false;
	void Park();
	void Unpark(const FVector& Loc, float Yaw, bool bJet, float Speed);
};
