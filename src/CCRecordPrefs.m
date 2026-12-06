#import <UIKit/UIKit.h>
#import "Bitrate.h"

@interface PSListController : UIViewController {
@protected
    NSArray *_specifiers;
}
- (NSArray *)loadSpecifiersFromPlistName:(NSString *)name target:(id)target;
- (void)reloadSpecifiers;
@end

@interface CCRASettingsController : PSListController
@end

@implementation CCRASettingsController
- (NSArray *)specifiers {
    if (!_specifiers) _specifiers = [self loadSpecifiersFromPlistName:@"Root" target:self];
    return _specifiers;
}
- (id)bitrate:(id)specifier {
    return CCRASelectedBitrate();
}
- (void)setBitrate:(NSNumber *)value specifier:(id)specifier {
    if (CCRAApplyBitrate(value)) return;
    [self reloadSpecifiers];
    UIAlertController *alert = [UIAlertController alertControllerWithTitle:@"CCRecord"
        message:@"码率保存失败，请重新选择。" preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"好" style:UIAlertActionStyleDefault handler:nil]];
    [self presentViewController:alert animated:YES completion:nil];
}
@end
