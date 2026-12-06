from pathlib import Path
import subprocess,tempfile,sys
if sys.platform != "darwin":
 print("SKIP: background-task MRC test requires macOS Foundation")
 raise SystemExit(0)
source=(Path(__file__).resolve().parents[2]/'runtime/gfx/mtl_archive.m').read_text();start=source.index('static void save_when_inactive(void) {');end=source.index('\n#endif',start);body=source[start:end]
prefix=r'''
#import <Foundation/Foundation.h>
#include <dispatch/dispatch.h>
#include <assert.h>
#include <unistd.h>
typedef NSUInteger UIBackgroundTaskIdentifier;
#define UIBackgroundTaskInvalid NSUIntegerMax
static unsigned flushes;
static void mtl_archive_flush(int how){usleep(3000);__atomic_add_fetch(&flushes,1,__ATOMIC_RELAXED);}
@interface UIApplication:NSObject
@property BOOL deny;
+(instancetype)sharedApplication;
-(NSUInteger)beginBackgroundTaskWithName:(NSString*)name expirationHandler:(void(^)(void))handler;
-(void)endBackgroundTask:(NSUInteger)task;
-(void)expireAll;
-(NSUInteger)ended;
@end
@implementation UIApplication {NSMutableDictionary *handlers,*ends;NSLock *lock;NSUInteger next;}
+(instancetype)sharedApplication {static UIApplication *a;static dispatch_once_t once;dispatch_once(&once,^{a=[UIApplication new];});return a;}
-(id)init {if((self=[super init])){handlers=[NSMutableDictionary new];ends=[NSMutableDictionary new];lock=[NSLock new];}return self;}
-(NSUInteger)beginBackgroundTaskWithName:(NSString*)name expirationHandler:(void(^)(void))handler {if(self.deny)return UIBackgroundTaskInvalid;[lock lock];NSUInteger n=++next;id copy=[handler copy];handlers[@(n)]=copy;[copy release];[lock unlock];return n;}
-(void)endBackgroundTask:(NSUInteger)t {[lock lock];assert(!ends[@(t)]);ends[@(t)]=@1;[handlers removeObjectForKey:@(t)];[lock unlock];}
-(void)expireAll {[lock lock];NSArray *a=[[handlers allValues]copy];[lock unlock];for(void(^b)(void) in a)b();[a release];}
-(NSUInteger)ended {[lock lock];NSUInteger n=ends.count;[lock unlock];return n;}
@end
'''
suffix=r'''
int main(){@autoreleasepool{
 UIApplication *app=UIApplication.sharedApplication;
 app.deny=YES;save_when_inactive();usleep(10000);assert(flushes==0&&app.ended==0);app.deny=NO;
 for(int i=0;i<100;i++){save_when_inactive();if(i%2==0)[app expireAll];}
 for(int i=0;i<500&&app.ended<100;i++)usleep(10000);
 assert(app.ended==100);
 for(int i=0;i<500&&__atomic_load_n(&flushes,__ATOMIC_RELAXED)<100;i++)usleep(10000);
 assert(flushes==100);[app expireAll];assert(app.ended==100);
 puts("PASS: denied assertion queues no work; 100 background saves and racing expiry callbacks end each token once under MRC");return 0;
}}
'''
with tempfile.TemporaryDirectory(prefix='nativ-background-save-') as tmp:
 p=Path(tmp);(p/'test.m').write_text(prefix+body+suffix);subprocess.run(['xcrun','clang','-fblocks','-fno-objc-arc','-framework','Foundation',str(p/'test.m'),'-o',str(p/'test')],check=True);r=subprocess.run([str(p/'test')],capture_output=True,text=True,timeout=20)
 if r.returncode: print(r.stderr);r.check_returncode()
 print(r.stdout.strip())
