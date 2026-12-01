#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "RJCombatComponent.generated.h"

class ARJCharacter; class UBoxComponent; class UStaticMeshComponent; class UNiagaraSystem; class URJClipData;
class UMaterialInterface; class URJTuning;

/** P44 (SPEC v3 5-7): health, the robot's arm blaster (hitscan + heat), the 3-hit punch combo, the jet's nose guns, aim mode,
 *  the RJWeapon hitbox. One per ARJCharacter (player and enemies); ticked by the pawn after its pose (TickCombat). */
UCLASS(ClassGroup = (RJ))
class ROBOTJETWORLD_API URJCombatComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	URJCombatComponent();
	/** after the pawn's LoadConfig: blaster mesh on Muzzle_R / FOREARM_R, hitbox on MeshPivot, FX systems */
	void Init(ARJCharacter* InOwner);
	/** every frame from ARJCharacter::Tick (after TickPose: writes the upper-body pose inputs) */
	void TickCombat(float Dt);

	// ---- health (7.1) ----
	float HP = 300.f;
	float MaxHP = 300.f;
	float LastDamageT = -100.f;
	float InvulnUntil = -1.f;
	bool bGod = false;
	/** damage from another character (or nullptr = world); returns true if this killed it. FromDir = direction the hit came
	 *  FROM (world, unit). Knockdown: the crash path's back landing (robot on foot only) */
	bool ApplyDamage(float Dmg, ARJCharacter* From, const FVector& FromDir, bool bKnockdown = false);
	bool IsInvulnerable() const;
	void ResetHealth(float InvulnFor);
	void SetInvulnerable(float For);
	float HealthFrac() const { return MaxHP > 0.f ? HP / MaxHP : 0.f; }

	// ---- state for logs / HUD ----
	int32 MeleeStep = 0;          // 0 none, 1-3 the combo hit playing
	int32 TargetId = -1;          // melee / aim-assist target's unique id (-1 none)
	float Heat = 0.f;             // blaster heat 0..100
	bool bOverheated = false;
	float GunFireT = 0.f;         // jet guns: continuous fire time (s)
	bool bGunsOverheated = false;
	bool bAiming = false;
	bool bFiring = false;         // a shot / round went out this frame
	float BlasterDeployA = 0.f;   // 0 stowed .. 1 deployed
	FVector AimPoint = FVector::ZeroVector;
	float LastHitMarkerT = -10.f; bool bLastHitKill = false;
	float LastHurtT = -10.f; FVector LastHurtDir = FVector::ZeroVector;
	int32 Shots = 0, Hits = 0, Kills = 0;
	/** the last hit this character landed: target id, damage, time (rules) */
	int32 LastHitTarget = -1; float LastHitDamage = 0.f; float LastHitT = -10.f; FVector LastHitPoint = FVector::ZeroVector;
	/** this frame's combat events / numbers (appended to the pawn's events column, e.g. "shot hit:12 melee_hit:3") */
	FString FrameEvents;

	// ---- AI hooks (ARJEnemyController) ----
	/** enemies: fire only with a token from the director (<= EnemyMaxShooters at once) */
	bool bFireToken = true;
	/** enemies: extra aim error (deg) applied to the hitscan direction */
	float AimErrorDeg = 0.f;
	/** enemies: aim direction override for the blaster (world unit vector; zero = the camera / facing) */
	FVector AIAimDir = FVector::ZeroVector;
	/** enemies / bots: aim at this world point (the direction is taken from the muzzle / gun each shot; zero = unused) */
	FVector AIAimPoint = FVector::ZeroVector;
	/** the character this one would melee / aim-snap at */
	TWeakObjectPtr<ARJCharacter> MeleeTarget;

	// ---- missiles (6.2, phase 2: URJTuning::bMissiles) ----
	int32 MissilesReady = 2;
	float MissileReloadT = 0.f;
	float LockT = 0.f;
	bool bLocked = false;
	TWeakObjectPtr<ARJCharacter> LockTarget;
	UPROPERTY(Transient) TArray<TObjectPtr<class ARJMissile>> MissilePool;

	UPROPERTY(Transient) TObjectPtr<UBoxComponent> Hitbox;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BlasterMesh;
	void SetHitboxForm(bool bJet);
	/** Lambo finish (A5): the owner is parked: the guns' loop flag, the punch and the aim state reset (no tail cue when it comes back) */
	void OnParked();

	/** every live ARJCharacter in the world (player + enemies) */
	static void GatherCharacters(UWorld* W, TArray<ARJCharacter*>& Out);
	static int32 IdOf(const ARJCharacter* C);

private:
	TWeakObjectPtr<ARJCharacter> Owner;
	/** Lambo phase 1: the owner's per-pawn tuning (ARJCharacter::Tu; the CDO without an owner) */
	const URJTuning& Tu() const;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SysBolt;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SysMuzzle;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SysImpact;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SysTracer;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SysJetMuzzle;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SysGunImpact;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SysPunch;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SysVent;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> Scorch;
	void TickRegen(float Dt);
	void TickBlaster(float Dt);
	void TickMelee(float Dt);
	void TickJetGuns(float Dt);
	void TickMissiles(float Dt);
	void TickUpperPose(float Dt);
	bool OnFoot() const;
	bool InJet() const;
	/** Lambo finish (A9): the car's guns / missile are live (Drive, the def's bCarWeapons, not in the car's crash) */
	bool InCarGuns() const;
	/** hitscan on RJWeapon: Start -> End; magnetism toward a hostile hitbox within MagnetDeg of the line */
	bool Hitscan(const FVector& Start, FVector Dir, float Range, float MagnetDeg, FHitResult& OutHit, ARJCharacter*& OutTarget) const;
	void Impact(const FHitResult& H, bool bJetGun);
	// P48-audio: a round on a character (robot or jet, enemy or player) = bullet_hit_metal at the hit point (rules.p48)
	void MetalHit(const FVector& At, bool bJetGun);
	float LastMetalT = -10.f;     // P48-audio: <= one metal hit per MetalHitMinGap per shooter
	float LastWorldImpactT = -10.f; // P48-audio: <= one blaster_impact per 0.05 s per shooter (rules.p44.blaster.impact)
	void StartPunch(int32 Step);
	void MeleeHitTest();
	ARJCharacter* FindMeleeTarget() const;
	FVector BlasterMuzzle() const;
	FVector ViewAimDir(FVector& OutViewPoint) const;
	float ShotAcc = 0.f;          // blaster fire clock
	float CoolDelay = 0.f;
	float OverheatLeft = 0.f;
	float FireHeldT = 0.f;
	float LastFireInputT = -10.f;
	// melee
	float PunchT = 0.f;           // s into the current punch
	float PunchLen = 0.45f, PunchHit = 0.16f;
	bool bPunchHitDone = false;
	bool bPunchBuffered = false;
	float LastPunchEndT = -10.f;
	URJClipData* PunchClip = nullptr;
	float PunchEnterSpeed = 0.f;
	int32 LastComboStep = 0;
	FVector PrevFist = FVector::ZeroVector;
	// jet guns
	float GunSpin = 0.f, GunAcc = 0.f, GunOverheatLeft = 0.f;
	int32 GunRound = 0;
	bool bGunLoop = false;
	// aim pose
	float TwistYaw = 0.f;
	float ArmAimW = 0.f;
	float RecoilKick = 0.f;
	float FlinchP = 0.f, FlinchR = 0.f, FlinchPV = 0.f, FlinchRV = 0.f;
	/** P46-repair: the hurt time whose flinch is skipped (taken during a punch combo) */
	float FlinchSkipHurtT = -100.f;
	/** P46-repair: the smooth aim body turn (state, deg/s) */
	bool bAimTurning = false;
	float AimTurnRate = 0.f;
	bool bHitboxJet = false;
	bool bInit = false;
	/** Lambo finish (3.9 playfeel-13): the torso's lean toward a target of another height (deg, + = back; 0 = never set: the jet) */
	float MeleePitchNow = 0.f;
};
