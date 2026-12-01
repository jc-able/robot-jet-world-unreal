#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RJInstanceActor.generated.h"

class UStaticMesh; class UHierarchicalInstancedStaticMeshComponent;

/** Holds HISM components for city/forest protos (INTERFACES G). Filled from editor Python:
 *    actor.add_mesh_instances(mesh, [unreal.Transform(...)], "RJ_Prop", 0.0)
 *    actor.add_mesh_instances_flat(mesh, [m00,m01,m02,tx, m10,...], "RJ_World", 0.0)   # UE metres, 12 floats each
 *  Components are instance components of the actor, saved with the level. */
UCLASS(BlueprintType)
class ROBOTJETWORLD_API ARJInstanceActor : public AActor
{
	GENERATED_BODY()
public:
	ARJInstanceActor();

	/** Adds instances (world-space transforms, cm) of Mesh to a HISM with that collision profile (RJ_World, RJ_Prop,
	 *  RJ_PropBig, RJ_Parapet, RJ_Water or None/NoCollision). One HISM per (mesh, profile, cull); reused on later calls.
	 *  CullDistance in cm (0 = never culled). Returns the number of instances in that HISM afterwards. */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "RJ")
	int32 AddMeshInstances(UStaticMesh* Mesh, const TArray<FTransform>& Transforms, FName CollisionProfile, float CullDistance);

	/** Same, from city_instances.json rows: 12 floats per instance = 3x4 matrix [m00,m01,m02,tx, m10,m11,m12,ty,
	 *  m20,m21,m22,tz] in UE METRES (column-vector convention: p' = M p + t; rotation+scale in M). */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "RJ")
	int32 AddMeshInstancesFlat(UStaticMesh* Mesh, const TArray<float>& Matrices3x4Metres, FName CollisionProfile, float CullDistance);

	/** Removes every HISM component this actor created. */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "RJ")
	void ClearAllInstances();

	UFUNCTION(BlueprintPure, Category = "RJ")
	int32 GetTotalInstanceCount() const;

	UPROPERTY(VisibleAnywhere, Category = "RJ") TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere, Category = "RJ") TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> Hisms;

	/** "RJ_World" etc. -> profile name the engine knows (None/""/"None" -> NoCollision). */
	static FName ResolveProfile(FName CollisionProfile);
private:
	UHierarchicalInstancedStaticMeshComponent* FindOrAddHism(UStaticMesh* Mesh, FName Profile, float Cull);
};
