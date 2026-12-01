#pragma once
#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "RJTypes.h"
#include "RJGameConfig.generated.h"

class USkeletalMesh; class URJClipData; class URJAudioCues; class UNiagaraSystem; class UMaterialInterface;
class UPhysicalMaterial; class USoundSubmix; class UStaticMesh;

/** The one game config asset, at the FIXED path /Game/RobotJet/Data/DA_GameConfig (loaded by C++; cooked via
 *  DirectoriesToAlwaysCook=/Game/RobotJet/Data). Every slot may be empty: C++ falls back to placeholders. */
UCLASS(BlueprintType)
class ROBOTJETWORLD_API URJGameConfig : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	static constexpr const TCHAR* Path = TEXT("/Game/RobotJet/Data/DA_GameConfig.DA_GameConfig");
	/** Loads (and caches) the config; null if the asset does not exist yet. */
	static URJGameConfig* Get();

	// ---- meshes (SPEC 1.2) ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Meshes") TObjectPtr<USkeletalMesh> MeshRobot43;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Meshes") TObjectPtr<USkeletalMesh> MeshStage41;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Meshes") TObjectPtr<USkeletalMesh> MeshStage42;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Meshes") TObjectPtr<USkeletalMesh> MeshStage34;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Meshes") TObjectPtr<USkeletalMesh> MeshJet32;

	// ---- clips by role (SPEC 1.3 / 1.4) ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> Run;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> Walk;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> Idle;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> FoldLevelL;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> FoldLevelR;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> FoldDiveL;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> FoldDiveR;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> JetPose;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> UnfoldFall;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> FallPose;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> FallLoop;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> LandRoll;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> LandHeavy;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clips") TObjectPtr<URJClipData> LandLight;

	// ---- audio (INTERFACES E) ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") TObjectPtr<URJAudioCues> AudioCues;
	/** master submix carrying the -1 dBTP limiter (ue_content) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") TObjectPtr<USoundSubmix> MasterSubmix;
	/** limiter preset (-1 dBTP); C++ adds it to the main submix at BeginPlay if set */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") TObjectPtr<class USoundEffectSubmixPreset> MasterLimiter;

	// ---- FX (INTERFACES F) ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> Afterburner;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> FootDust;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> SnowPuff;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> Splash;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> Wake;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> LandDust;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> Debris;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> Sparks;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> ScrapeSparks;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> JetWash;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> WindLines;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UMaterialInterface> CrackDecal;
	/** m2: light grass-bit / dust puff for PM_Soft footsteps and landings (fx's NS_FootGrass); empty = C++ loads
	 *  /Game/RobotJet/FX/NS_FootGrass if it exists, else a small NS_FootDust */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> FootGrass;
	/** P40: the transonic vapor cone at the Mach 1 crossing (fx's NS_VaporCone; user Scale, Intensity; local, +X = flight);
	 *  empty = C++ loads /Game/RobotJet/FX/NS_VaporCone if it exists */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "FX") TObjectPtr<UNiagaraSystem> VaporCone;

	// ---- P44-combat: clips (SPEC v3 11.1; every slot may be empty: C++ falls back, see cpp_interfaces.md P44) ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> PivotL;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> PivotR;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> TurnL90;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> TurnR90;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> TurnL180;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> TurnR180;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> PunchJab;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> PunchCross;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> PunchHook;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> KickFront;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> ShootAim;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> ShootRecoil;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> HurtF;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> HurtL;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> HurtR;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> KnockBack;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> LandRollMirror;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> LandRollTuck;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> CrashFallBack;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> LandBack;
	/** Python `getup_back` */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> GetupBack;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> StrafeL;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Clips") TObjectPtr<URJClipData> StrafeR;
	// ---- P44-combat: meshes (11.2) ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Meshes") TObjectPtr<UStaticMesh> ArmBlaster;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 Meshes") TObjectPtr<UStaticMesh> Missile;
	// ---- P44-combat: FX (11.4; empty = C++ loads /Game/RobotJet/FX/NS_<Name> by path if it exists) ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> BlasterBolt;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> BlasterMuzzle;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> BlasterImpact;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UMaterialInterface> ScorchDecal;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> TracerJet;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> JetMuzzle;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> GunImpact;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> PunchImpact;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> CrashImpact;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> ExplosionBig;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> DamageSmoke;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> MissileTrail;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "P44 FX") TObjectPtr<UNiagaraSystem> OverheatVent;

	// ---- surfaces ----
	/** physical material asset NAME (e.g. "PM_Snow") -> surface class; unknown = trace-based guess (water volume, height) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Surfaces") TMap<FName, ERJSurface> SurfaceByPhysMat;

	// ---- tuning overrides ----
	/** optional named numbers that override C++/ini tuning (names listed in docs/build/cpp_interfaces.md) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") TMap<FName, float> Tuning;

	float GetTuning(FName Name, float Default) const { const float* V = Tuning.Find(Name); return V ? *V : Default; }
};
