/* Standalone host for the same ABI-2 archive; fixture contains no game data. */
#import <UIKit/UIKit.h>
#include "../MenuBridge.h"
static NSMutableDictionary *snapshot;
static NSString *captureKey;
static NSString *json(void) { return [[NSString alloc] initWithData:[NSJSONSerialization dataWithJSONObject:snapshot options:0 error:nil] encoding:NSUTF8StringEncoding]; }
static void changed(const char *key,const char *value,void *context) {
    NSString *k=[NSString stringWithUTF8String:key],*v=[NSString stringWithUTF8String:value];
    NSLog(@"Nativ menu %@ = %@",k,v);
    if([k isEqual:@"resume"]||[k isEqual:@"quit"]){nativ_menu_dismiss();return;}
    BOOL start=[k hasPrefix:@"bind.key."]||[k hasPrefix:@"bind.pad."];
    if(start){captureKey=k;snapshot[@"capturing"]=[k hasPrefix:@"bind.key."]?@"keyboard":@"controller";}
    if([k isEqual:@"bindings.cancel"]||[k isEqual:@"capture.key"]){snapshot[@"capturing"]=@"";}
    for(NSMutableDictionary *section in snapshot[@"sections"])for(NSMutableDictionary *row in section[@"rows"]){
        if([row[@"key"] isEqual:k]&&!start)row[@"value"]=v;
        if([row[@"kind"] isEqual:@"binding"]){row[@"enabled"]=[NSNumber numberWithBool:![snapshot[@"capturing"] length]];if([row[@"key"] isEqual:captureKey])row[@"value"]=[snapshot[@"capturing"] length]?@"Press an input…":@"Changed in preview";}
    }
    dispatch_async(dispatch_get_main_queue(),^{NSString *s=json();nativ_menu_update(s.UTF8String);});
}
static void present(UIViewController *host) { NSString *s=json();NSLog(@"Nativ menu present result: %d",nativ_menu_present((__bridge void *)host,s.UTF8String,changed,NULL)); }
@interface PreviewController : UIViewController
@end
@implementation PreviewController
- (void)viewDidLoad {
    [super viewDidLoad];self.view.backgroundColor=[UIColor colorWithRed:.06 green:.08 blue:.12 alpha:1];
    UIButton *button=[UIButton buttonWithType:UIButtonTypeSystem];[button setTitle:@"Open Nativ menu" forState:UIControlStateNormal];
    button.frame=CGRectMake(40,100,260,60);[button addTarget:self action:@selector(openMenu) forControlEvents:UIControlEventTouchUpInside];[self.view addSubview:button];
}
- (void)viewDidAppear:(BOOL)animated { [super viewDidAppear:animated];static BOOL first=YES;if(first){first=NO;dispatch_async(dispatch_get_main_queue(),^{present(self);});} }
- (void)openMenu { present(self); }
@end
@interface PreviewDelegate : UIResponder <UIApplicationDelegate>
@property(strong,nonatomic) UIWindow *window;
@end
@implementation PreviewDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    NSData *data=[NSData dataWithContentsOfFile:[NSBundle.mainBundle pathForResource:@"menu" ofType:@"json"]];
    snapshot=[NSJSONSerialization JSONObjectWithData:data options:NSJSONReadingMutableContainers error:nil];
    self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];self.window.rootViewController=[PreviewController new];[self.window makeKeyAndVisible];return YES;
}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(PreviewDelegate.class));}}
