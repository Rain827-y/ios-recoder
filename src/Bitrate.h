#import <Foundation/Foundation.h>

static inline BOOL CCRAIsBitrate(id value) {
    return [value isEqual:@8000000] || [value isEqual:@12000000] || [value isEqual:@16000000];
}

static inline NSNumber *CCRAReadBitrate(NSString *domain) {
    return CFBridgingRelease(CFPreferencesCopyAppValue(CFSTR("RPBitRateOverride"),
                                                      (__bridge CFStringRef)domain));
}

static inline NSNumber *CCRASelectedBitrate(void) {
    for (NSString *domain in @[@"com.apple.replayd", @"replayd"]) {
        NSNumber *value = CCRAReadBitrate(domain);
        if (CCRAIsBitrate(value)) return value;
    }
    return @8000000;
}

// Set only the writer's average video bitrate. ReplayKit reads it when
// constructing its next movie writer. The two domains cover the daemon's
// bundle identifier and its executable name on these iOS 10 builds.
static inline BOOL CCRAApplyBitrate(NSNumber *rate) {
    if (!CCRAIsBitrate(rate)) return NO;
    BOOL saved = YES;
    for (NSString *domain in @[@"com.apple.replayd", @"replayd"]) {
        CFStringRef app = (__bridge CFStringRef)domain;
        CFPreferencesSetAppValue(CFSTR("RPBitRateOverride"), (__bridge CFNumberRef)rate, app);
        if (!CFPreferencesAppSynchronize(app)) saved = NO;
    }
    return saved;
}
