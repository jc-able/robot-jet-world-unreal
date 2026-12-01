// rjhidewin: loaded into automated RENDER runs only (Tools/ue/ue_hidden.sh sets DYLD_INSERT_LIBRARIES; RJ_SHOW=1 skips it),
// so the game window never shows on JC's screens while he works (P60). Every NSWindow alpha change is forced to 0 and the
// window ignores the mouse. It runs before main, so it also covers the game window Unreal creates before the game module
// loads (that window showed for ~1-1.7 s at full alpha with the in-game -rjhidewin hook alone). Rendering and the -rjshots
// captures are unchanged: the window stays on screen for the window server, only fully transparent.
#import <AppKit/AppKit.h>
#import <objc/runtime.h>

static IMP GOrigSetAlpha = NULL;

static void RJForcedSetAlpha(id Self, SEL Cmd, CGFloat Requested)
{
	(void)Requested;
	((void (*)(id, SEL, CGFloat))GOrigSetAlpha)(Self, Cmd, 0.0);
	if (![(NSWindow*)Self ignoresMouseEvents]) { [(NSWindow*)Self setIgnoresMouseEvents:YES]; }
}

__attribute__((constructor)) static void RJHideWinInit(void)
{
	Method SetAlpha = class_getInstanceMethod([NSWindow class], @selector(setAlphaValue:));
	if (SetAlpha) { GOrigSetAlpha = method_setImplementation(SetAlpha, (IMP)RJForcedSetAlpha); }
	[[NSNotificationCenter defaultCenter] addObserverForName:NSApplicationWillFinishLaunchingNotification object:nil queue:nil
		usingBlock:^(NSNotification* Note) { [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory]; }];
}
