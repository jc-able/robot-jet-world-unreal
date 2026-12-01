#pragma once
#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "RJTypes.h"
#include "RJClipData.generated.h"

class UAnimSequence;

/** One clip + its sidecar (INTERFACES C/G). One per clip at /Game/RobotJet/Data/Clips/DA_<Clip>. */
UCLASS(BlueprintType)
class ROBOTJETWORLD_API URJClipData : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") TObjectPtr<UAnimSequence> Anim;
	/** sidecar "clip", e.g. A_FoldLevel_L */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") FName ClipName;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") float Duration = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") float Fps = 120.f;
	/** film frames [first, last] (informational) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") FVector2D FramesFilm = FVector2D::ZeroVector;
	/** cm/s; the root carrier speed the clip was authored at (sidecar carrier_speed is m/s: multiply by 100) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") float CarrierSpeed = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") bool bLoop = false;
	/** "L" / "R" / None */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") FName PushFoot;
	/** -1 = none */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") float TakeoffTime = -1.f;
	/** first jet-solo / robot-solo time; -1 = none */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") float SwitchT = -1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") TArray<FRJPhase> Phases;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") TArray<FRJBoundary> Boundaries;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") TArray<FRJStageInterval> StageOn;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") TArray<FRJClipEvent> Events;
	/** (t, weight 0..1) keys, linear */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") TArray<FVector2D> NoseBend;
	/** visible centroid relative to root, every 1/24 s */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") TArray<FRJCentroidKey> Centroid;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") TArray<FRJFootFlat> FootFlat;
	/** body attitude at SwitchT (Pitch, Yaw, Roll in degrees; sidecar end_body) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") FRotator EndBodyRot = FRotator::ZeroRotator;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip") FString Notes;

	// ---- runtime queries (clip seconds) ----
	/** bit per stage: 1 = 43, 2 = 41, 4 = 42, 8 = 34, 16 = 32 */
	UFUNCTION(BlueprintPure, Category = "Clip") int32 StageMaskAt(float T) const;
	UFUNCTION(BlueprintPure, Category = "Clip") float NoseBendAt(float T) const;
	/** the visible centroid at T (UE mesh space before the sidecar Y fix); a clip with no centroid track answers (0, 0,
	 *  NoCentroidZ): the caller passes its own air centroid (ARJCharacter::AirZ(), jet 400 cm; lambo_phase1b: an argument, never
	 *  state on the shared clip asset) */
	UFUNCTION(BlueprintPure, Category = "Clip") FVector CentroidAt(float T, float NoCentroidZ = 400.f) const;
	UFUNCTION(BlueprintPure, Category = "Clip") bool IsAirAt(float T) const;
	UFUNCTION(BlueprintPure, Category = "Clip") float EventTime(FName Name, float Default = -1.f) const;
	UFUNCTION(BlueprintPure, Category = "Clip") bool IsFootFlatAt(FName Side, float T) const;
	float GetLength() const;

	static int32 StageBit(int32 Stage);
};
