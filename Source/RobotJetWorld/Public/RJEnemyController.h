#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Controller.h"
#include "RJCharacter.h"
#include "RJEnemyController.generated.h"

class ARJEnemy; class ARJEnemyDirector;

UENUM()
enum class ERJEnemyRole : uint8 { Air, Roof, Street };

UENUM()
enum class ERJEnemyState : uint8
{
	Idle,           // parked / not active
	JetPatrol,      // waypoint orbits 300-600 m AGL at 90 m/s
	JetEngage,      // lead pursuit + gun bursts with a token
	JetBreak,       // break turn after EnemyTailTime on the tail / too low
	GroundAssault,  // descend over a clear strip, unfold at speed, roll chain
	RobotFight,     // 25-60 m, circle at walk speed, blaster bursts, punch combo within 8 m
	RobotToJet,     // run, fold, climb
	RoofGuard,      // idle on a roof until the player is within 600 m, then anti-air
	Dead,
};

/** P44 (SPEC v3 7.3): plain AController (no navmesh). Each tick fills FRJInput and calls SetBotInput, aims through
 *  ARJCharacter::SetAimTarget (MouseFlight PD, In.bPad = false) and moves camera-relative through SetBotCamYaw. */
UCLASS()
class ROBOTJETWORLD_API ARJEnemyController : public AController
{
	GENERATED_BODY()
public:
	ARJEnemyController();
	virtual void Tick(float Dt) override;
	ERJEnemyRole Role = ERJEnemyRole::Air;
	ERJEnemyState State = ERJEnemyState::Idle;
	float StateT = 0.f;
	TWeakObjectPtr<ARJEnemyDirector> Director;
	/** the home point (roof / street / orbit centre) */
	FVector Home = FVector::ZeroVector;
	float HomeYaw = 0.f;
	void SetState(ERJEnemyState S);
	/** test hooks: force a state, a fixed target point */
	bool bForceState = false;
	FString LastNote;
private:
	ARJEnemy* Me() const;
	ARJCharacter* Player() const;
	void TickJet(ARJEnemy* E, ARJCharacter* P, float Dt, FRJInput& I);
	void TickRobot(ARJEnemy* E, ARJCharacter* P, float Dt, FRJInput& I);
	/** sphere feelers along the velocity: an aim correction away from obstacles (and the AGL floor) */
	FVector Avoid(ARJEnemy* E, const FVector& AimDir, float FloorAGL) const;
	float BurstT = 0.f;
	bool bBurstOn = false;
	float TailT = 0.f;
	float OrbitAng = 0.f;
	float StuckT = 0.f;
	float PlayerGroundT = 0.f, PlayerJetT = 0.f;
	float StrafeSign = 1.f;
	float MeleeCooldown = 0.f;
	int32 MeleeTaps = 0;
	int32 AssaultStage = 0;
	float NoLosT = 0.f;
	FVector AssaultDir = FVector::ZeroVector;
	FVector BreakDir = FVector::ZeroVector;
	bool bAssaultPressed = false;
	// P46-cam (p46_cam_ai): jet gun passes (0 attack run, 1 break, 2 extend), passes flown, burst / crash logging
	int32 PassStage = 0;
	int32 PassCount = 0;
	float PassT = 0.f;
	bool bWasFiring = false;
	bool bWasCrash = false;
	int32 Bursts = 0;
	float PassMinDist = 1e9f;
	bool bRunAhead = false;   // the target was ahead of the nose in this attack run (a "passed" break needs it)
	bool bAssaultFromRun = false;   // the ground assault starts from a lined-up attack run (straight into the low run-in)
	// P46-cam end
};
