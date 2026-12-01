#pragma once
#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "RJCarModel.h"
#include "RJClipData.h"
#include "RJTransformerDef.generated.h"

class URJGameConfig; class URJTuning; class ARJCharacter;

/** Lambo phase 2 (SPEC_LAMBO 2.7, 3.1): one wheel PART bone of one visible stage (wheels.json `stage_hubs.<stage>.parts.<part>`,
 *  UE bone space of that part bone: the spin delta is T(PartHubCm) Qspin(PartAxle) T(-PartHubCm)) */
USTRUCT(BlueprintType)
struct FRJWheelPart
{
	GENERATED_BODY()
	/** the stage id ("32", "34", ...) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FName Stage;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FName PartBone;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector PartHubCm = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector PartAxle = FVector(1.f, 0.f, 0.f);
};

/** one wheel's RUNTIME fields (wheels_proxy.json / wheels.json schema; never the component-space check fields hub_cm / contact_cm) */
USTRUCT(BlueprintType)
struct FRJWheel
{
	GENERATED_BODY()
	/** the wheel group bone (FWHEEL_L, FWHEEL_R, RWHEEL_L, RWHEEL_R) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FName Bone;
	/** hub in the group bone's space (posed at the car hold), cm */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector HubBoneCm = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector AxleBone = FVector(1.f, 0.f, 0.f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector SteerAxisBone = FVector(0.f, 0.f, 1.f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RadiusCm = 37.f;
	/** a steered (front) wheel */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bSteer = false;
	/** spin angle += SpinSignUE x 100 vL / RadiusCm x Dt (rad; vL m/s) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float SpinSignUE = -1.f;
	/** rim_symmetry = k_spokes (0 = unknown -> 40, SPEC 2.7) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 KSpokes = 0;
	/** stage_hubs: the wheel's part bone(s) per visible stage (a def with wheels and no stage_hubs is a load error) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<FRJWheelPart> StageHubs;
};

/** the car form (SPEC_LAMBO 3.1, 3.2, 3.10): the drive model's numbers, the four wheels (FL, FR, RL, RR) and the Drive capsule */
USTRUCT(BlueprintType)
struct FRJCarDef
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FRJCarParams Model;
	/** FL, FR, RL, RR (empty = no car form) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<FRJWheel> Wheels;
	/** the Drive capsule: radius = half the measured track width, half height = radius (cm, SPEC 3.2) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector2D Capsule = FVector2D(87.f, 87.f);
	/** Drive: kerbs up to this step up (cm), walkable floor angle (deg) (SPEC 3.2; 2B repair 2, lead D52: slopes up to 60 deg are
	 *  surfaces the car drives on, gravity slowing it; steeper faces go through the 3.9 wall table) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float MaxStepHeight = 30.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float WalkableDeg = 60.f;
	/** Lambo 2B1 (SPEC_LAMBO 3.2): the measured body's half length, half width, half height (cm) for the box probe and the prop
	 *  checks. Default = the C7 proxy / the real car's stage-32 bbox (proxy_geom.py CAR_BBOX x H 4.891: 4.80 x 2.354 x 1.266 m) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector BodyHalfCm = FVector(240.f, 117.7f, 63.3f);
	/** 2B repair: the chassis' ground clearance above the body box's bottom (the box holds the tyres; the proxy: 10.8 cm, proxy_geom.py
	 *  PX_CHASSIS); the chassis floor keeps the posed chassis bottom on or above the ground */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ChassisClearCm = 10.8f;
	/** A18 (3.2): deeper than this (m) the car auto-unfolds into the wading robot (phase 4); bCarWaterPushBack = A18's push-back
	 *  mode instead (also the stand-in while the def has no robot clips to unfold into) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float WaterUnfoldDepthM = 0.6f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bCarWaterPushBack = false;
	/** A13: hard wheel landings cost speed (x(1 - 0.02 (vz - 6)) for 6..15 m/s, x0.7 bottoming out 15..25); KerbKick: the
	 *  suspension's heave kick per cm of kerb step (cm/s per cm); 0 = off */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bLandingSpeedLoss = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float KerbKick = 6.f;
	/** Lambo 2B2, A17 (3.9): the crash launch: the nose digs in and throws the body up at vz0 = CarCrashLaunchK x vn (the jet's
	 *  15 m/s upward cap above that); 0 = the jet's impact law only */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float CarCrashLaunchK = 0.15f;
	/** A7 (3.2): a drop landing faster than this (cm/s) is the crash (wall normal = the floor normal) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float CarFatalLandVz = 2500.f;
	/** A4 (3.2 / 3.9): ram an enemy robot at >= RamMinSpeed (cm/s): knockdown; the car loses RamLossLo at RamMinSpeed rising
	 *  linearly to RamLossHi at RamLossHiSpeed (cm/s) and above; above RamWallSpeed the hit also goes through the 3.9 table with
	 *  the enemy capsule's normal (the larger loss only; a crash replaces both). bCarRam false / RamLossHi 0 = off */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bCarRam = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RamMinSpeed = 800.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RamLossLo = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RamLossHi = 0.60f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RamLossHiSpeed = 4000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RamWallSpeed = 2500.f;
	/** Lambo 2B2: the proxy's car-shaped crash (no robot clips): the lie on the ground before the recover and the recover's roll
	 *  back onto the wheels (s); the settle spring onto the nearest flat rest (wheels / roof) after the touchdown (Hz) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float CrashLieTime = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float CrashRecoverTime = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float CrashSettleHz = 1.0f;
};

/** Lambo phase 1 (SPEC_LAMBO 3.10): the per-character definition hook. A character with no def (null) is the jet robot and
 *  runs exactly today's code and numbers; every seam in ARJCharacter returns the jet's value then. The car robot's def
 *  (/Game/RobotJet/Data/Car/DA_Car) fills these fields in later phases (B2 owns this file after phase 1). */
UCLASS(BlueprintType)
class ROBOTJETWORLD_API URJTransformerDef : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	/** the character's own game config (meshes, clip roles, cues, FX); null = the jet's DA_GameConfig */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Def") TObjectPtr<URJGameConfig> Config;
	/** URJTuning overrides by field name (float, double, int32 and bool fields; bool = value != 0) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Def") TMap<FName, float> Tuning;
	/** URJTuning vector overrides by field name (FVector fields; FVector2D fields take X, Y) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Def") TMap<FName, FVector> TuningVec;
	/** body numbers: the air centroid above the root = the capsule centre in the air (jet 400 cm) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") float AirCentroidZ = 400.f;
	/** the robot capsule: radius, half height (jet 160, 400 cm). The ONE capsule source: MakeTuning writes it into the tuning
	 *  copy's CapsuleRadius / CapsuleHalfHeight (lambo_phase1b), so Tu() and CapsuleRadius() / CapsuleHalf() agree */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") FVector2D RobotCapsule = FVector2D(160.f, 400.f);
	/** the sidecar centroids' Y already has the UE bone pose's sign (car true; the jet's code negates it: false) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") bool bSidecarYIsUE = false;
	/** TickFold rate seam (SPEC_LAMBO 3.6 item 2): the ground fold's clip rate follows the speed only until the clip's
	 *  `lower_start` event, then plays at 1.0 through switch_t (the jet: false, the rate follows the speed throughout) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fold") bool bFoldRateOneAfterLowerStart = false;
	/** the jet's placeholder clips fill missing roles (the car: false, each missing role is logged instead) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Def") bool bPlaceholderClips = true;
	/** Lambo phase 2 (phase1b_review problem 1): the pawn class `-rjchar` spawns with this def; null = the game mode's default
	 *  pawn class (the jet's ARJCharacter: `-rjchar=jetdef` stays exact); the car defs set ARJCarCharacter */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Def") TSubclassOf<ARJCharacter> PawnClass;
	/** Lambo phase 2: the car form (drive model, wheels, Drive capsule); no wheels = no car form */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Car") FRJCarDef Car;
	/** lambo_ingame_v0: the car's ground unfold (Drive -> the hop -> the robot running; A_UnfoldRun_L / _R, used in turn) and the
	 *  A_Run phase (0..1) each one hands over on at its run_ok event (the sidecar anchor: X = the L clip, Y = the R clip); none = no
	 *  unfold from Drive */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Car") TObjectPtr<URJClipData> UnfoldRunL;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Car") TObjectPtr<URJClipData> UnfoldRunR;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Car") FVector2D UnfoldRunEndPhase = FVector2D(0.f, 0.5f);

	// ---- Lambo finish (world role, SPEC_LAMBO 0.3 A5 / A9 / A15 / A19, 3.8, 3.9): the [ADD] switches with the spec defaults as C++
	// defaults (PLAN contract 5: no data-asset write needed). The car def's values rule both characters' switch ----
	/** A5: switch character jet robot <-> car robot (Tab / pad D-pad Up), on foot on the ground only; off = one character per session */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") bool bCharSwitch = true;
	/** A5: the choice is saved (URJUserSettings::Character) and the next session starts with it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") bool bRememberCharacter = true;
	/** A15 (3.8): a switch needs this many seconds since the last transform or switch */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") float SwitchCooldown = 1.0f;
	/** 3.9 (playfeel-17): the full-screen dip that covers the swap (s; the pawns swap on its darkest frame) and the camera blend
	 *  between the two arm lengths after the swap (s) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") float SwitchDipTime = 0.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") float SwitchCamBlend = 0.4f;
	/** A19: the first launch with the car content starts as the car robot at StreetStart (feet, cm) / StreetStartYaw (deg) (test_starts.json
	 *  "Street": the hero avenue lane, 324 m clear ahead); the 5 s control hint at spawn and after each switch (0 = off); the car's control
	 *  card shows by itself for 5 s after the first fold of a session */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") bool bFirstLaunchCar = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") FVector StreetStart = FVector(780.f, -91300.f, 0.f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") float StreetStartYaw = 90.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") float HintSeconds = 5.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") bool bAutoCarCard = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") float CarCardSeconds = 5.f;
	/** A9: car guns and missile in Drive on the jet's vehicle map (muzzles CarGun_L / _R), hits jolt MeshPivot +-HitJoltDeg for HitJoltTime s */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Combat") bool bCarWeapons = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Combat") float HitJoltDeg = 1.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Combat") float HitJoltTime = 0.15f;
	/** A15 (3.8): an unfold press is taken only after this long in Drive (jet 0.05 s); RT / LT held through a fold or unfold re-latch */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") float UnfoldMinDriveTime = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Switch") bool bTriggerRelatch = true;
	/** 3.9 (playfeel-13): a punch between robots of different heights aims at the target's chest (1 = off: the jet's code path) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Combat") bool bMeleeHeightMatch = true;

	// ---- Lambo finish (transforms role, wave 2; SPEC_LAMBO 0.3 A2 / A14 / A16, 3.4, 3.6 item 7): the [ADD] switches with the spec
	// defaults as C++ defaults (PLAN contract 5) ----
	/** A14: the fold's own touchdown keeps the entry speed (its cue car_fold_land, the underbody sparks and the hard-landing shake stay) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fold") bool bFoldLandKeepsSpeed = true;
	/** A2 (3.4): on the pad the car holds its speed after a fold until the first trigger press or CruiseHoldTime s */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fold") bool bCruiseAfterFold = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fold") float CruiseHoldTime = 3.f;
	/** A16 (3.4, 3.8): after an unfold the robot keeps min(entry speed, run speed) along the car's last heading until the stick has been
	 *  centred once and then pushed, or RunHoldTime s (none at or below walk speed) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fold") bool bRunHoldAfterUnfold = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fold") float RunHoldTime = 2.f;
	/** 3.6 item 7: a fold pressed on a floor steeper than this (deg) is refused (the deny cue) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fold") float FoldMaxSlopeDeg = 30.f;
	/** 3.7: an unfold faster than this x the run speed hands the first foot strike to the friction roll chain (J3) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fold") float UnfoldRollFactor = 1.1f;
	/** J17 / rule 27 (f): the crash's emergency unfold (A_UnfoldFall) plays at the rate that puts its robot-alone time (switch_t) at this
	 *  many seconds after the hit stop */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fold") float CrashUnfoldSoloTime = 0.25f;

	/** a per-pawn transient URJTuning (NewObject with the CDO as template: every ini value kept) with this def's overrides and
	 *  RobotCapsule applied, owned by Outer; logs the copy's name and flags */
	URJTuning* MakeTuning(UObject* Outer) const;
	/** Lambo phase 2: the wheel data is usable (SPEC 3.1: a def WITH wheels but no stage_hubs is a load error, never a silent
	 *  group-bone spin; a def without wheels needs none). False = OutError says why */
	bool CheckWheels(FString& OutError) const;
};
