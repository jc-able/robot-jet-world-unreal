#pragma once
#include "CoreMinimal.h"
#include "RJTypes.generated.h"

class USoundBase;

// Shared data structs (INTERFACES G). Filled by ue_content's Python from the clip sidecars and cues.json.
// Python names: UE converts to snake_case and drops the b prefix (FRJPhase.bAir -> unreal.RJPhase(t0=, t1=, air=)).

/** One ground/air phase of a clip, [T0, T1) in clip seconds. */
USTRUCT(BlueprintType)
struct FRJPhase
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float T0 = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float T1 = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") bool bAir = false;
};

/** A ground<->air switch inside a clip: the centroid height above root (cm) just before and after it. */
USTRUCT(BlueprintType)
struct FRJBoundary
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float T = 0.f;
	/** "takeoff", "touchdown", ... (sidecar kind) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") FName Kind;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float CentroidBefore = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float CentroidAfter = 0.f;
};

/** Stage visible over [T0, T1) in clip seconds. Stage = 43 (robot), 41, 42, 34, 32 (jet). */
USTRUCT(BlueprintType)
struct FRJStageInterval
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") int32 Stage = 43;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float T0 = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float T1 = 0.f;
};

/** Clip event (fixed names: footstep, pushoff, takeoff, fold_start, lock, ignite, unfold_start, tuck, reach, touchdown,
 *  hand_plant, shoulder_hit, roll_contact, getup, plant). Side = "L" / "R" / None. */
USTRUCT(BlueprintType)
struct FRJClipEvent
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float T = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") FName Name;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") FName Side;
};

/** Visible-surface centroid relative to root (cm, UE component axes of the leader mesh = sidecar x, y, z). */
USTRUCT(BlueprintType)
struct FRJCentroidKey
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float T = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") FVector Loc = FVector::ZeroVector;
};

/** A foot flat on the ground over [T0, T1). Side = "L" / "R". */
USTRUCT(BlueprintType)
struct FRJFootFlat
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") FName Side;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float T0 = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float T1 = 0.f;
};

/** One layer of a sound cue (cues.json event layer). Delay in seconds relative to the event (negative = ahead). */
USTRUCT(BlueprintType)
struct FRJSoundLayer
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") TObjectPtr<USoundBase> Sound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float Delay = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float GainDb = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float Pitch = 1.f;
	/** cues.json `variants` (optional): rotated per trigger (the first variant is usually Sound itself); empty = Sound */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") TArray<TObjectPtr<USoundBase>> Variants;
};

/** All layers of one cue key. */
USTRUCT(BlueprintType)
struct FRJSoundLayers
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") TArray<FRJSoundLayer> Layers;
};

/** A looping bed (cues.json loops). */
USTRUCT(BlueprintType)
struct FRJLoopCue
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") TObjectPtr<USoundBase> Sound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RJ") float GainDb = 0.f;
};

/** Surface classes for footsteps / landings / FX. */
UENUM(BlueprintType)
enum class ERJSurface : uint8
{
	Hard,    // asphalt / concrete / roof
	Soft,    // grass / dirt / sand
	Snow,
	Water,
};
