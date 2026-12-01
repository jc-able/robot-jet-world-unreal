#pragma once
#include "CoreMinimal.h"
DECLARE_LOG_CATEGORY_EXTERN(LogRJ, Log, All);

// Custom collision channels (Config/DefaultEngine.ini; docs/build/cpp_interfaces.md)
#define RJ_ECC_ROBOT  ECC_GameTraceChannel1   // object: robot capsule
#define RJ_ECC_JET    ECC_GameTraceChannel2   // object: jet sphere; also the trace for jet/camera height over land + water
#define RJ_ECC_CAMERA ECC_GameTraceChannel3   // trace: spring-arm probe
#define RJ_ECC_GROUND ECC_GameTraceChannel4   // trace: robot ground / foot IK / AGL (ignores props, parapets, water)
#define RJ_ECC_WEAPON ECC_GameTraceChannel5   // P44-combat: trace: blaster / guns / melee (blocks on RJ_World, RJ_PropBig, RJ_Hitbox)
#define RJ_ECC_CAR    ECC_GameTraceChannel6   // Lambo 2B1: object: the car capsule in Drive (RJ_CarPawn); default Ignore, opted in per profile (SPEC_LAMBO 3.2)
