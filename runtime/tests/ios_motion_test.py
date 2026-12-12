#!/usr/bin/env python3
"""Verify phone axes and the real motion filter, including controller pose isolation."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
test = r'''
#include <assert.h>
#include <stdio.h>
#include "runtime/platform/ios_motion_axes.h"
#include "runtime/input/motion.c"
static int flat, enabled = 1;
const char *settings_str(const char *key, const char *def, char *out, int size) {
    snprintf(out, size, "%s", flat ? "flat" : "upright"); return out;
}
int settings_int(const char *key, int def) { return enabled; }
double settings_float(const char *key, double def) { return def; }
static void near(float a, float b) { assert(fabsf(a - b) < 0.0001f); }
static void reset(void) {
    started = have_acc = 0; last_any_ns = acc_t_ns = last_gyro_ns = xf_ns = 0;
    use_virt = 0; virt = 0; want_recenter = 1;
}
int main(void) {
    float s[3], acc[3], gyro[3], quat[4], roll;
    // Both landscape mappings are proper rotations; gyro signs and gravity units.
    ios_motion_axes(1, 2, 3, 1, 0, s);
    near(s[0], 2); near(s[1], -1); near(s[2], 3);
    ios_motion_axes(1, 2, 3, 0, 0, s);
    near(s[0], -2); near(s[1], 1); near(s[2], 3);
    for (int left = 0; left < 2; left++) {
        reset(); flat = 1; // A saved flat-controller pose must not rotate phone data.
        ios_motion_axes(0, 0, -1, left, 1, s);
        motion_feed_phone_accel(s, 1000000000ull);
        ios_motion_axes(1, 2, 3, left, 0, s);
        motion_feed_phone_gyro(s, 1000000000ull);
        assert(motion_live(acc, gyro, quat));
        near(acc[0], 0); near(acc[1], 0); near(acc[2], -1);
        near(gyro[0], left ? 2 : -2); near(gyro[1], left ? -1 : 1); near(gyro[2], 3);
        float norm = 0; for (int i = 0; i < 4; i++) norm += quat[i]*quat[i];
        near(norm, 1);
        motion_recenter();
        enabled = 0; assert(!motion_live(acc, gyro, quat)); enabled = 1;
        motion_lost(); assert(!motion_live(acc, gyro, quat));
    }
    // Physically upright in landscape: gravity must point down the Vita screen.
    // Interface-left has Home on the left: portrait +X points down. Right reverses it.
    for (int left = 0; left < 2; left++) {
        reset();
        ios_motion_axes(left ? 1 : -1, 0, 0, left, 1, s);
        motion_feed_phone_accel(s, 1000000000ull);
        ios_motion_axes(0, 0, 0, left, 0, s);
        motion_feed_phone_gyro(s, 1000000000ull);
        assert(motion_live(acc, gyro, quat));
        near(acc[0], 0); near(acc[1], -1); near(acc[2], 0);
        near(quat[0], -sqrtf(.5f)); near(quat[1], 0); near(quat[2], 0); near(quat[3], sqrtf(.5f));
        float m[16]; motion_matrix(quat,m);
        // World gravity (0,0,-1) expressed in device space matches acceleration.
        for (int i=0;i<3;i++) near(-m[i*4+2],acc[i]);
    }
    // Existing gamepad pose conversion is retained.
    reset(); flat = 1;
    const float up[3] = {0, 9.80665f, 0}, zero[3] = {0};
    motion_feed_accel(up, 1000000000ull); motion_feed_gyro(zero, 1000000000ull);
    assert(motion_live(acc, gyro, quat)); near(acc[2], -1);
    reset(); flat = 0;
    motion_feed_accel(up, 1000000000ull); motion_feed_gyro(zero, 1000000000ull);
    assert(motion_live(acc, gyro, quat)); near(acc[1], -1);
    // Gyro-off must match the zero-tilt upright pose, not a flat Vita or stale samples.
    enabled = 0;
    assert(!motion_live(acc, gyro, quat));
    motion_idle(acc, gyro, quat);
    near(acc[0], 0); near(acc[1], -1); near(acc[2], 0);
    for (int i = 0; i < 3; i++) near(gyro[i], 0);
    float matrix[16], world[3]; motion_matrix(quat, matrix);
    for (int i = 0; i < 3; i++) world[i] = matrix[i]*acc[0] + matrix[4+i]*acc[1] + matrix[8+i]*acc[2];
    near(world[0], 0); near(world[1], 0); near(world[2], -1);
    // LBP reads this pitch as -atan2(2*(w*x+y*z),w*w-x*x-y*y+z*z)-pi/2.
    // The old forward quaternion gave -pi (clamped to looking down), not neutral.
    float pitch = -atan2f(2*(quat[3]*quat[0]+quat[1]*quat[2]),
        quat[3]*quat[3]-quat[0]*quat[0]-quat[1]*quat[1]+quat[2]*quat[2]) - 1.57079632679f;
    near(pitch, 0);
    float idle_q[4]; memcpy(idle_q, quat, sizeof idle_q);
    motion_use_virtual(1, &roll); xf_ns = 0;
    motion_feed_virtual(0, 2000000000ull);
    assert(motion_live(acc, gyro, quat)); // Virtual tilt remains usable with gyro off.
    for (int i = 0; i < 4; i++) near(quat[i], idle_q[i]);
    enabled = 1; motion_idle(acc, gyro, quat);
    near(acc[2], -1); near(quat[0], 0); near(quat[3], 1);
    // Keyboard/virtual tilt owns the filter when selected; phone reports are dropped.
    motion_use_virtual(1, &roll); motion_lost();
    motion_feed_phone_accel(up, 2000000000ull); motion_feed_phone_gyro(zero, 2000000000ull);
    assert(!motion_live(acc, gyro, quat));
    motion_feed_virtual(0, 2000000000ull); assert(motion_live(acc, gyro, quat));
    puts("PASS: landscape axes, units, phone/controller pose isolation, gyro toggle, reset and virtual source priority");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / 'motion_test.c'
    exe = Path(tmp) / 'motion_test'
    src.write_text(test)
    subprocess.run([os.environ.get('CC', 'clang'), '-std=gnu11', '-Wall',
                    '-I', str(root), '-I', str(root / 'runtime/core'),
                    str(src), '-lm', '-lpthread', '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
