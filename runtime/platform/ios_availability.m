/* Windows LLVM ships no Darwin compiler-rt availability helpers. The OS version
 * comes from Foundation; this executable targets iOS only, with no platform variant. */
#import <Foundation/Foundation.h>
#include <stdint.h>
int32_t __isPlatformVersionAtLeast(uint32_t platform, uint32_t major, uint32_t minor, uint32_t patch) {
    if (platform != 2) return 0; /* PLATFORM_IOS */
    NSOperatingSystemVersion version = {(NSInteger)major, (NSInteger)minor, (NSInteger)patch};
    return [NSProcessInfo.processInfo isOperatingSystemAtLeastVersion:version];
}
int32_t __isPlatformOrVariantPlatformVersionAtLeast(uint32_t platform, uint32_t major,
    uint32_t minor, uint32_t patch, uint32_t variant, uint32_t vmajor, uint32_t vminor, uint32_t vpatch) {
    if (variant == 2) return __isPlatformVersionAtLeast(variant, vmajor, vminor, vpatch);
    return __isPlatformVersionAtLeast(platform, major, minor, patch);
}
