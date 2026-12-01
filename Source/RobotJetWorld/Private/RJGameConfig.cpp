#include "RJGameConfig.h"
#include "UObject/UObjectGlobals.h"

URJGameConfig* URJGameConfig::Get()
{
	static TWeakObjectPtr<URJGameConfig> Cached;
	static bool bTried = false;
	if (Cached.IsValid()) return Cached.Get();
	if (bTried && !GIsEditor) return nullptr;   // cooked game: one attempt is enough
	bTried = true;
	URJGameConfig* C = LoadObject<URJGameConfig>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (C) { if (!GIsEditor) C->AddToRoot(); Cached = C; }
	return C;
}
