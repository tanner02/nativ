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
    }
    // Existing gamepad pose conversion is retained.
    reset(); flat = 1;
    const float up[3] = {0, 9.80665f, 0}, zero[3] = {0};
    motion_feed_accel(up, 1000000000ull); motion_feed_gyro(zero, 1000000000ull);
    assert(motion_live(acc, gyro, quat)); near(acc[2], -1);
    reset(); flat = 0;
    motion_feed_accel(up, 1000000000ull); motion_feed_gyro(zero, 1000000000ull);
    assert(motion_live(acc, gyro, quat)); near(acc[1], -1);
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
