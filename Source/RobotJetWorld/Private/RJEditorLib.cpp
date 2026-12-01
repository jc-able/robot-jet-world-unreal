#include "RJEditorLib.h"
#include "Engine/World.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"
#include "Animation/Skeleton.h"
#include "WorldPartition/WorldPartition.h"

bool URJEditorLib::SetWorldPartitionStreaming(UWorld* World, bool bEnable)
{
#if WITH_EDITOR
	if (!World) return false;
	UWorldPartition* WP = World->GetWorldPartition();
	if (!WP) return false;
	WP->Modify();
	WP->SetEnableStreaming(bEnable);
	World->MarkPackageDirty();
	return WP->IsStreamingEnabled() == bEnable;
#else
	return false;
#endif
}

bool URJEditorLib::GetWorldPartitionStreaming(UWorld* World)
{
	if (!World) return false;
	const UWorldPartition* WP = World->GetWorldPartition();
	return WP ? WP->IsStreamingEnabled() : false;
}

bool URJEditorLib::AddSkeletonSocket(USkeleton* Skeleton, FName SocketName, FName BoneName, FVector Loc, FRotator Rot)
{
#if WITH_EDITOR
	if (!Skeleton || SocketName.IsNone()) return false;
	if (Skeleton->GetReferenceSkeleton().FindBoneIndex(BoneName) == INDEX_NONE) return false;
	Skeleton->Modify();
	USkeletalMeshSocket* S = Skeleton->FindSocket(SocketName);
	if (!S)
	{
		S = NewObject<USkeletalMeshSocket>(Skeleton, NAME_None, RF_Transactional);
		S->SocketName = SocketName;
		Skeleton->Sockets.Add(S);
	}
	S->BoneName = BoneName;
	S->RelativeLocation = Loc;
	S->RelativeRotation = Rot;
	S->RelativeScale = FVector::OneVector;
	Skeleton->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}

bool URJEditorLib::SetSkeletalMeshBoundsScale(USkeletalMesh* Mesh, float Scale)
{
#if WITH_EDITOR
	if (!Mesh) return false;
	Mesh->Modify();
	const FBox B = Mesh->GetImportedBounds().GetBox();
	const FVector Ext = B.GetExtent() * FMath::Max(Scale - 1.f, 0.f);
	Mesh->SetPositiveBoundsExtension(Ext);
	Mesh->SetNegativeBoundsExtension(Ext);
	Mesh->CalculateExtendedBounds();
	Mesh->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}
