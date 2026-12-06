/* Poll CoreMotion on the SDL window thread, so source changes and the shared
 * motion filter never race a sensor callback. No UIKit or CoreMotion fork patches. */
#import <CoreMotion/CoreMotion.h>
#import <UIKit/UIKit.h>
#include <SDL3/SDL.h>
#include <stdio.h>
#include "ios_motion_axes.h"

extern void motion_feed_phone_accel(const float s[3], uint64_t timestamp);
extern void motion_feed_phone_gyro(const float s[3], uint64_t timestamp);
extern void motion_lost(void);

static CMMotionManager *manager;
static int running, last_orientation, available;
static double accel_at, gyro_at, began_at;

void ios_motion_init(void) {
    if (manager) return;
    manager = [[CMMotionManager alloc] init];
    available = manager.isAccelerometerAvailable && manager.isGyroAvailable;
    fprintf(stderr, "    motion: phone accelerometer and gyro %s (CoreMotion, 60 Hz)\n", available ? "available" : "unavailable");
    manager.accelerometerUpdateInterval = 1.0 / 60.0;
    manager.gyroUpdateInterval = 1.0 / 60.0;
}
int ios_motion_available(void) {
    return available;
}
void ios_motion_poll(SDL_Window *window, int enabled) {
    @autoreleasepool {
        UIWindow *native = (__bridge UIWindow *)SDL_GetPointerProperty(
            SDL_GetWindowProperties(window), SDL_PROP_WINDOW_UIKIT_WINDOW_POINTER, NULL);
        UIInterfaceOrientation orientation = native.windowScene.interfaceOrientation;
        /* SDL also supports legacy UIWindow apps without a windowScene. */
        if (orientation == UIInterfaceOrientationUnknown) {
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
            orientation = UIApplication.sharedApplication.statusBarOrientation;
#pragma clang diagnostic pop
        }
        if (enabled && orientation == UIInterfaceOrientationUnknown) {
            static int said; if (!said++) fprintf(stderr, "    motion: waiting for the phone's landscape orientation\n");
        }
        enabled = enabled && ios_motion_available() &&
            UIInterfaceOrientationIsLandscape(orientation);
        if (!enabled) {
            if (running) {
                [manager stopAccelerometerUpdates];
                [manager stopGyroUpdates];
                running = 0;
                motion_lost();
            }
            return;
        }
        if (!running) {
            began_at = NSProcessInfo.processInfo.systemUptime;
            accel_at = gyro_at = 0;
            last_orientation = (int)orientation;
            motion_lost();
            [manager startAccelerometerUpdates];
            [manager startGyroUpdates];
            running = 1;
            fprintf(stderr, "    motion: phone sampling started (%s)\n",
                    orientation == UIInterfaceOrientationLandscapeLeft ? "landscape left" : "landscape right");
        }
        if (last_orientation != (int)orientation) {
            motion_lost();
            last_orientation = (int)orientation;
            // Wait for fresh samples rather than rotating a cached sample twice.
            began_at = NSProcessInfo.processInfo.systemUptime;
        }
        CMAccelerometerData *a = manager.accelerometerData;
        CMGyroData *g = manager.gyroData;
        const int left = orientation == UIInterfaceOrientationLandscapeLeft;
        float sample[3];
        if (a && a.timestamp > accel_at && a.timestamp >= began_at) {
            ios_motion_axes(a.acceleration.x, a.acceleration.y, a.acceleration.z, left, 1, sample);
            motion_feed_phone_accel(sample, (uint64_t)(a.timestamp * 1e9));
            if (!accel_at) fprintf(stderr, "    motion: phone accelerometer samples received\n");
            accel_at = a.timestamp;
        }
        if (g && g.timestamp > gyro_at && g.timestamp >= began_at) {
            ios_motion_axes(g.rotationRate.x, g.rotationRate.y, g.rotationRate.z, left, 0, sample);
            motion_feed_phone_gyro(sample, (uint64_t)(g.timestamp * 1e9));
            if (!gyro_at) fprintf(stderr, "    motion: phone gyro samples received\n");
            gyro_at = g.timestamp;
        }
    }
}
