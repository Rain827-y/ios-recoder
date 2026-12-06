#import <UIKit/UIKit.h>
#import "Bitrate.h"
#import <ReplayKit/ReplayKit.h>
#import <objc/runtime.h>
#import <dlfcn.h>

// Derived from Slogutis/CCRecord (MIT). This build targets iOS 10.3.x arm64.
// Do not change PCM formats or global app audio sessions to compensate for
// bad audio: first keep ReplayKit out of microphone capture entirely.
static void (*HookMessage)(Class, SEL, IMP, IMP *);
static void (*HookFunction)(void *, void *, void **);
static __thread BOOL internalQuery;
static NSHashTable *recordButtons;
static char badgeKey;

// A visual-only overlay avoids iOS 10's template/tint compositor turning the
// two-color record glyph into the built-in solid stop square. Touch handling
// remains on the original system button.
@interface CCRARecordBadge : UIView
@end
@implementation CCRARecordBadge
- (void)drawRect:(CGRect)rect {
    BOOL active = [RPScreenRecorder sharedRecorder].isRecording;
    CGFloat size = MIN(self.bounds.size.width, self.bounds.size.height);
    if (size <= 0) return;
    CGFloat ringDiameter = MIN(26, size * 0.47);
    CGRect ringRect = CGRectMake(CGRectGetMidX(self.bounds) - ringDiameter / 2,
                                 CGRectGetMidY(self.bounds) - ringDiameter / 2,
                                 ringDiameter, ringDiameter);
    UIColor *red = [UIColor colorWithRed:1 green:0.23 blue:0.19 alpha:1];
    UIColor *ink = active ? red : [UIColor colorWithRed:0 green:0.20 blue:0.10 alpha:1];
    [ink setStroke];
    UIBezierPath *ring = [UIBezierPath bezierPathWithOvalInRect:ringRect];
    ring.lineWidth = 2.3;
    [ring stroke];
    CGFloat dotDiameter = ringDiameter * 0.46;
    [ink setFill];
    [[UIBezierPath bezierPathWithOvalInRect:CGRectMake(
        CGRectGetMidX(self.bounds) - dotDiameter / 2, CGRectGetMidY(self.bounds) - dotDiameter / 2,
        dotDiameter, dotDiameter)] fill];
}
@end

static void LayoutBadge(UIView *button) {
    CCRARecordBadge *badge = objc_getAssociatedObject(button, &badgeKey);
    if (!badge) return;
    badge.frame = button.bounds;
    // Hide only the system glyphs (including its square stop glyph), retaining
    // the native rounded rectangle, material, press effects, and hit target.
    for (NSString *name in @[@"_glyphImageView", @"_alteredStateGlyphImageView"]) {
        Ivar ivar = class_getInstanceVariable([button class], name.UTF8String);
        UIView *glyph = ivar ? object_getIvar(button, ivar) : nil;
        glyph.hidden = YES;
    }
    [button bringSubviewToFront:badge];
    [badge setNeedsDisplay];
}

static id (*originalCreateButton)(id, SEL);
static id CreateButton(id self, SEL cmd) {
    UIView *button = originalCreateButton(self, cmd);
    // Access the owning module rather than matching translated display names.
    id module = [self valueForKey:@"module"];
    if (button && [module isKindOfClass:objc_getClass("CCUIRecordScreenShortcut")]) {
        CCRARecordBadge *badge = [[CCRARecordBadge alloc] initWithFrame:button.bounds];
        badge.backgroundColor = [UIColor clearColor];
        badge.opaque = NO;
        badge.userInteractionEnabled = NO;
        badge.isAccessibilityElement = NO;
        badge.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
        badge.contentMode = UIViewContentModeRedraw;
        objc_setAssociatedObject(button, &badgeKey, badge, OBJC_ASSOCIATION_RETAIN_NONATOMIC);
        [button addSubview:badge];
        [recordButtons addObject:button];
        LayoutBadge(button);
    }
    return button;
}
static void (*originalButtonLayout)(id, SEL);
static void ButtonLayout(id self, SEL cmd) {
    originalButtonLayout(self, cmd);
    LayoutBadge(self);
}
static void RefreshBadges(void) {
    for (UIView *button in recordButtons) LayoutBadge(button);
}
static void (*originalSetRecording)(id, SEL, BOOL);
static void SetRecording(id self, SEL cmd, BOOL active) {
    originalSetRecording(self, cmd, active);
    if ([NSThread isMainThread]) RefreshBadges();
    else dispatch_async(dispatch_get_main_queue(), ^{ RefreshBadges(); });
}

static BOOL (*originalGestalt)(CFStringRef);
static BOOL Gestalt(CFStringRef key) {
    if (internalQuery && key && CFEqual(key, CFSTR("apple-internal-install"))) return YES;
    return originalGestalt(key);
}
static void (*originalOrganize)(id, SEL);
static void Organize(id self, SEL cmd) {
    BOOL previous = internalQuery;
    internalQuery = YES;
    @try { originalOrganize(self, cmd); }
    @finally { internalQuery = previous; }
}
static BOOL Supported(id self, SEL cmd, int capability) { return YES; }
static BOOL NotInternal(id self, SEL cmd) { return NO; }
static UIImage *Glyph(id self, SEL cmd, UIControlState state) {
    // The visible glyph is painted by CCRARecordBadge. Leave the system's
    // vibrancy/template image empty so a stop square cannot show underneath.
    UIGraphicsBeginImageContextWithOptions(CGSizeMake(24, 24), NO, 0);
    UIImage *image = UIGraphicsGetImageFromCurrentImageContext();
    UIGraphicsEndImageContext();
    return [image imageWithRenderingMode:UIImageRenderingModeAlwaysOriginal];
}
static UIImage *GlyphForSection(id self, SEL cmd, int state, int section) {
    return Glyph(self, cmd, state);
}

static void (*originalSetMicrophone)(id, SEL, BOOL);
static void SetMicrophone(id self, SEL cmd, BOOL enabled) {
    originalSetMicrophone(self, cmd, NO);
}
static void (*originalPrivateStart)(id, SEL, BOOL, BOOL, BOOL, id);
static void PrivateStart(id self, SEL cmd, BOOL microphone, BOOL camera, BOOL streaming, id handler) {
    originalPrivateStart(self, cmd, NO, camera, streaming, handler);
}
static void (*originalSystemStart)(id, SEL, BOOL, id, BOOL, id);
static void SystemStart(id self, SEL cmd, BOOL microphone, id window, BOOL system, id handler) {
    originalSystemStart(self, cmd, NO, window, system, handler);
}
static void (*originalStartButton)(id, SEL);
static void StartButton(id self, SEL cmd) {
    // A fresh install uses the 8 Mb/s tier even before Settings is opened.
    NSNumber *rate = CCRASelectedBitrate();
    if (![CCRAReadBitrate(@"com.apple.replayd") isEqual:rate] ||
        ![CCRAReadBitrate(@"replayd") isEqual:rate]) CCRAApplyBitrate(rate);
    [[RPScreenRecorder sharedRecorder] setMicrophoneEnabled:NO];
    originalStartButton(self, cmd);
}

@interface NSObject (CCRARecordingShortcut)
- (BOOL)isEnabled;
- (void)_startRecording;
- (void)_stopRecording;
@end

static BOOL ToggleRecording(id self, SEL cmd) {
    // iOS 10.3's original _toggleState dismisses Control Center, then queues
    // this same action on the main queue. Keep its action and return value,
    // but leave dismissal to the user instead of closing the panel here.
    dispatch_async(dispatch_get_main_queue(), ^{
        if ([self isEnabled]) [self _stopRecording];
        else [self _startRecording];
    });
    return YES;
}

static void Hook(Class cls, const char *name, IMP replacement, IMP *original) {
    SEL selector = sel_registerName(name);
    Method method = cls ? class_getInstanceMethod(cls, selector) : NULL;
    if (!method) return;
    HookMessage(cls, selector, replacement, original);
}

__attribute__((constructor)) static void Init(void) {
    @autoreleasepool {
        if (![[NSBundle mainBundle].bundleIdentifier isEqualToString:@"com.apple.springboard"]) return;
        void *substrate = dlopen("/Library/Frameworks/CydiaSubstrate.framework/CydiaSubstrate", RTLD_NOW);
        if (!substrate) substrate = dlopen("/usr/lib/libsubstrate.dylib", RTLD_NOW);
        HookMessage = dlsym(substrate, "MSHookMessageEx");
        HookFunction = dlsym(substrate, "MSHookFunction");
        if (!HookMessage) return;
        dlopen("/System/Library/PrivateFrameworks/ControlCenterUI.framework/ControlCenterUI", RTLD_NOW);
        recordButtons = [NSHashTable weakObjectsHashTable];
        void *gestalt = dlopen("/usr/lib/libMobileGestalt.dylib", RTLD_NOW);
        void *answer = dlsym(gestalt, "MGGetBoolAnswer");
        if (answer && HookFunction) HookFunction(answer, (void *)Gestalt, (void **)&originalGestalt);
        Hook(objc_getClass("CCUIButtonStackPagingView"), "_organizeButtonsInPages", (IMP)Organize, (IMP *)&originalOrganize);
        Class shortcut = objc_getClass("CCUIRecordScreenShortcut");
        Hook(object_getClass(shortcut), "isSupported:", (IMP)Supported, NULL);
        Hook(object_getClass(shortcut), "isInternalButton", (IMP)NotInternal, NULL);
        Hook(shortcut, "glyphImageForState:", (IMP)Glyph, NULL);
        Hook(shortcut, "glyphImageForState:section:", (IMP)GlyphForSection, NULL);
        Hook(shortcut, "_startRecording", (IMP)StartButton, (IMP *)&originalStartButton);
        Hook(shortcut, "_toggleState", (IMP)ToggleRecording, NULL);
        Hook(objc_getClass("CCUIShortcutButtonController"), "_createButtonView", (IMP)CreateButton, (IMP *)&originalCreateButton);
        Hook(objc_getClass("CCUIControlCenterPushButton"), "layoutSubviews", (IMP)ButtonLayout, (IMP *)&originalButtonLayout);
        Class recorder = objc_getClass("RPScreenRecorder");
        Hook(recorder, "setMicrophoneEnabled:", (IMP)SetMicrophone, (IMP *)&originalSetMicrophone);
        Hook(recorder, "setRecording:", (IMP)SetRecording, (IMP *)&originalSetRecording);
        Hook(recorder, "_startRecordingWithMicrophoneEnabled:cameraEnabled:streamingEnabled:handler:", (IMP)PrivateStart, (IMP *)&originalPrivateStart);
        Hook(recorder, "startRecordingWithMicrophoneEnabled:windowToRecord:systemRecording:handler:", (IMP)SystemStart, (IMP *)&originalSystemStart);
    }
}
