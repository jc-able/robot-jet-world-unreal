#include "RJInstanceActor.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/CollisionProfile.h"

ARJInstanceActor::ARJInstanceActor()
{
	PrimaryActorTick.bCanEverTick = false;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Static);
	RootComponent = Root;
}

FName ARJInstanceActor::ResolveProfile(FName P)
{
	if (P.IsNone() || P == FName(TEXT("None")) || P == FName(TEXT("NoCollision"))) return UCollisionProfile::NoCollision_ProfileName;
	return P;
}

UHierarchicalInstancedStaticMeshComponent* ARJInstanceActor::FindOrAddHism(UStaticMesh* Mesh, FName Profile, float Cull)
{
	const FName Resolved = ResolveProfile(Profile);
	for (UHierarchicalInstancedStaticMeshComponent* H : Hisms)
	{
		if (H && H->GetStaticMesh() == Mesh && H->GetCollisionProfileName() == Resolved && FMath::IsNearlyEqual(float(H->InstanceEndCullDistance), Cull))
			return H;
	}
	const FName CompName = MakeUniqueObjectName(this, UHierarchicalInstancedStaticMeshComponent::StaticClass(),
		FName(*FString::Printf(TEXT("HISM_%s"), *Mesh->GetName())));
	UHierarchicalInstancedStaticMeshComponent* H = NewObject<UHierarchicalInstancedStaticMeshComponent>(this, CompName, RF_Transactional);
	H->CreationMethod = EComponentCreationMethod::Instance;
	H->SetMobility(EComponentMobility::Static);
	H->SetupAttachment(RootComponent);
	H->SetStaticMesh(Mesh);
	H->SetCollisionProfileName(Resolved);
	H->SetGenerateOverlapEvents(Resolved != UCollisionProfile::NoCollision_ProfileName);
	H->SetCullDistances(0, int32(Cull));
	H->bAffectDistanceFieldLighting = true;
	AddInstanceComponent(H);
	H->RegisterComponent();
	Hisms.Add(H);
	return H;
}

int32 ARJInstanceActor::AddMeshInstances(UStaticMesh* Mesh, const TArray<FTransform>& Transforms, FName CollisionProfile, float CullDistance)
{
	if (!Mesh) return 0;
	Modify();
	UHierarchicalInstancedStaticMeshComponent* H = FindOrAddHism(Mesh, CollisionProfile, CullDistance);
	H->Modify();
	H->AddInstances(Transforms, false, true);
	return H->GetInstanceCount();
}

int32 ARJInstanceActor::AddMeshInstancesFlat(UStaticMesh* Mesh, const TArray<float>& F, FName CollisionProfile, float CullDistance)
{
	if (!Mesh) return 0;
	TArray<FTransform> Xf;
	const int32 N = F.Num() / 12;
	Xf.Reserve(N);
	for (int32 i = 0; i < N; ++i)
	{
		const float* m = F.GetData() + i * 12;
		// column-vector M (rows m0.., m1.., m2..) -> UE row-vector FMatrix: axis X = first column of M, etc.
		FMatrix Mx = FMatrix::Identity;
		for (int32 r = 0; r < 3; ++r)
			for (int32 c = 0; c < 3; ++c)
				Mx.M[c][r] = m[r * 4 + c];
		Mx.M[3][0] = m[3] * 100.0; Mx.M[3][1] = m[7] * 100.0; Mx.M[3][2] = m[11] * 100.0;
		Xf.Add(FTransform(Mx));
	}
	return AddMeshInstances(Mesh, Xf, CollisionProfile, CullDistance);
}

void ARJInstanceActor::ClearAllInstances()
{
	Modify();
	for (UHierarchicalInstancedStaticMeshComponent* H : Hisms)
	{
		if (!H) continue;
		RemoveInstanceComponent(H);
		H->DestroyComponent();
	}
	Hisms.Reset();
}

int32 ARJInstanceActor::GetTotalInstanceCount() const
{
	int32 N = 0;
	for (const UHierarchicalInstancedStaticMeshComponent* H : Hisms) if (H) N += H->GetInstanceCount();
	return N;
}
