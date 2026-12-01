#include "RobotJetWorld.h"
#include "Modules/ModuleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Containers/Ticker.h"
#if PLATFORM_MAC
#include "Mac/CocoaThread.h"
#include <objc/runtime.h>

// -rjhidewin: every NSWindow alpha change is forced to the hide alpha. Unreal's FCocoaWindow starts at alpha 0 and calls
// [super setAlphaValue:Opacity] (= NSWindow's implementation, replaced here) when rendering starts; a later re-hide from a
// notification or ticker left the window fully visible for ~1.5 s at startup.
static CGFloat GRJHideAlpha = 0.0;
static IMP GRJOrigSetAlpha = nullptr;
static void RJForcedSetAlphaValue(id Self, SEL Cmd, CGFloat /*Requested*/)
{
	((void (*)(id, SEL, CGFloat))GRJOrigSetAlpha)(Self, Cmd, GRJHideAlpha);
	if (![(NSWindow*)Self ignoresMouseEvents]) { [(NSWindow*)Self setIgnoresMouseEvents:YES]; }
}
#endif

// -rjhidewin (automated render runs only; Tools/ue/run_game.sh passes it in render mode unless RJ_SHOW=1): keep this game's
// windows fully transparent, click-through and out of the Dock, so test renders never cover JC's screens while he works.
// The window stays on screen for the window server, so rendering and the -rjshots captures (FScreenshotRequest reads the
// viewport, not the screen) are unchanged. -rjhidealpha=<0..1> overrides the alpha (default 0). Without -rjhidewin nothing
// here runs: normal play, the bot suites and the packaged app are untouched.
class FRobotJetWorldModule : public FDefaultGameModuleImpl
{
public:
	virtual void StartupModule() override
	{
		FDefaultGameModuleImpl::StartupModule();
#if PLATFORM_MAC
		if (!FParse::Param(FCommandLine::Get(), TEXT("rjhidewin")))
		{
			return;
		}
		float Alpha = 0.f;
		FParse::Value(FCommandLine::Get(), TEXT("rjhidealpha="), Alpha);
		const CGFloat HideAlpha = (CGFloat)FMath::Clamp(Alpha, 0.f, 1.f);
		GRJHideAlpha = HideAlpha;
		if (!GRJOrigSetAlpha)
		{
			Method SetAlpha = class_getInstanceMethod([NSWindow class], @selector(setAlphaValue:));
			GRJOrigSetAlpha = method_setImplementation(SetAlpha, (IMP)RJForcedSetAlphaValue);
		}

		// Applied to every window of this app; cheap and idempotent.
		void (^HideAll)(void) = ^{
			for (NSWindow* Window in [NSApp windows])
			{
				if ([Window alphaValue] != HideAlpha) { [Window setAlphaValue:HideAlpha]; }
				if (![Window ignoresMouseEvents]) { [Window setIgnoresMouseEvents:YES]; }
				if ([Window hasShadow]) { [Window setHasShadow:NO]; }
			}
		};
		HideAll = [HideAll copy];

		// Catch a window the moment it first shows (before the first engine tick and before any queued main-thread work):
		// observers added here, on the game thread, run their blocks on the posting (main) thread when Cocoa posts.
		NSNotificationCenter* Center = [NSNotificationCenter defaultCenter];
		for (NSNotificationName Name in @[NSWindowDidUpdateNotification, NSWindowDidChangeOcclusionStateNotification,
			NSWindowDidBecomeMainNotification, NSWindowDidBecomeKeyNotification, NSWindowDidResizeNotification,
			NSWindowDidExposeNotification])
		{
			[Center addObserverForName:Name object:nil queue:nil usingBlock:^(NSNotification* Note) { HideAll(); }];
		}

		MainThreadCall(^{
			// No Dock icon, no menu bar, never the active app.
			[NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
			HideAll();
		}, false, NSRunLoopCommonModes);

		// Safety net while the game runs.
		HideTicker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([HideAll](float)
		{
			MainThreadCall(HideAll, false);
			return true;
		}), 0.25f);
#endif
	}

	virtual void ShutdownModule() override
	{
		if (HideTicker.IsValid())
		{
			FTSTicker::GetCoreTicker().RemoveTicker(HideTicker);
		}
		FDefaultGameModuleImpl::ShutdownModule();
	}

private:
	FTSTicker::FDelegateHandle HideTicker;
};

IMPLEMENT_PRIMARY_GAME_MODULE(FRobotJetWorldModule, RobotJetWorld, "RobotJetWorld");
DEFINE_LOG_CATEGORY(LogRJ);
