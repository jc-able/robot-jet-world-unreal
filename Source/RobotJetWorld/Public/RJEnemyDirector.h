#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RJEnemyDirector.generated.h"

class ARJEnemy; class ARJCharacter;

/** P44 (SPEC v3 7.4): pre-spawns and parks N enemies at BeginPlay (no runtime hitch), activates them EnemyActivateDelay s
 *  after the start or at the player's first transform; spawn points = PlayerStarts tagged EnemyAir / EnemyRoof / EnemyStreet
 *  (else an auto layout around the player); attack tokens (<= EnemyMaxShooters); respawn EnemyRespawnDelay s after a death at
 *  >= EnemyRespawnMinDist from the player, behind the camera; N / d-pad down toggles all enemies. */
UCLASS()
class ROBOTJETWORLD_API ARJEnemyDirector : public AActor
{
	GENERATED_BODY()
public:
	ARJEnemyDirector();
	virtual void Tick(float Dt) override;
	/** Count enemies (Air / Roof / Street roles from the default 2 air + 2 roof); called by the game mode */
	void Setup(int32 Count, bool bActivateNow);
	void SetEnabled(bool bOn);
	bool IsEnabled() const { return bEnabled; }
	bool IsActive() const { return bActive; }
	void Activate();
	/** attack token: true if this enemy may shoot now (<= EnemyMaxShooters at once) */
	bool RequestToken(ARJEnemy* E);
	void ReleaseToken(ARJEnemy* E);
	int32 AliveCount() const;
	int32 ShootersNow() const { return Tokens.Num(); }
	/** a dead enemy reports here (respawn timer) */
	void OnEnemyDied(ARJEnemy* E);
	UPROPERTY(Transient) TArray<TObjectPtr<ARJEnemy>> Enemies;
	/** test hooks */
	ARJEnemy* SpawnOne(int32 Role, const FVector& Loc, float Yaw, bool bJet, float Speed);
	bool bNoAutoRespawn = false;
	void DoSetup();
	int32 PendingCount = 0;
private:
	ARJCharacter* Player() const;
	bool PickSpawn(int32 Role, FVector& OutLoc, float& OutYaw, bool& bOutJet) const;
	bool bEnabled = true, bActive = false;
	float T = 0.f;
	float ActivateAt = 30.f;
	TArray<TWeakObjectPtr<ARJEnemy>> Tokens;
	/** P46-repair: when each enemy got its token / last fired with one (a jet that waited >= 7 s takes the oldest token) */
	TMap<TWeakObjectPtr<ARJEnemy>, float> TokenGotT, TokenFireT;
	TMap<TWeakObjectPtr<ARJEnemy>, float> RespawnAt;
	int32 SpawnRR = 0;
	/** lambo_phase0b: a bot run (-rjbot=<scenario> / -rjseed=N) draws the respawn angle and the PlayerStart tie-break from this
	 *  stream, seeded once per director (rjseed, else a fixed seed, hashed with the actor name) so repeated -Deterministic runs
	 *  match; normal play keeps the global FMath RNG exactly as before. Mode: -1 = not decided yet, 0 = normal play, 1 = bot run */
	mutable FRandomStream SpawnRng;
	mutable int8 SpawnRngMode = -1;
	bool UseSpawnRng() const;
};
