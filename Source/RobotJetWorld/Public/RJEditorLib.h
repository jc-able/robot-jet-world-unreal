#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RJEditorLib.generated.h"

class USkeleton; class USkeletalMesh;

/** Editor helpers for ue_content's Python (unreal.RJEditorLib.<snake_name>). Every function is a no-op that returns
 *  false outside the editor (WITH_EDITOR bodies). */
UCLASS()
class ROBOTJETWORLD_API URJEditorLib : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	/** World Partition streaming on/off for the world's partition (SPEC 5: OFF). Returns true if the world has a
	 *  World Partition and the value is now as requested. Save the level afterwards. */
	UFUNCTION(BlueprintCallable, Category = "RJ|Editor")
	static bool SetWorldPartitionStreaming(UWorld* World, bool bEnable);

	/** Current streaming flag (false if no World Partition). */
	UFUNCTION(BlueprintCallable, Category = "RJ|Editor")
	static bool GetWorldPartitionStreaming(UWorld* World);

	/** Adds or updates a socket on the Skeleton ASSET (burner sockets Burner_L/R/C). Location cm, bone space;
	 *  rotation degrees (socket +X along the exhaust). Marks the skeleton dirty; save it afterwards. */
	UFUNCTION(BlueprintCallable, Category = "RJ|Editor")
	static bool AddSkeletonSocket(USkeleton* Skeleton, FName SocketName, FName BoneName, FVector RelativeLocation, FRotator RelativeRotation);

	/** Sets the positive/negative bounds extensions so the bounds box is Scale x the imported box (SPEC 1.2: 1.5,
	 *  no culling pops during a transform). Marks the mesh dirty; returns false if no mesh. */
	UFUNCTION(BlueprintCallable, Category = "RJ|Editor")
	static bool SetSkeletalMeshBoundsScale(USkeletalMesh* Mesh, float Scale);
};
