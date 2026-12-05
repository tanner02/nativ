/* Shoulder geometry shared by the iOS touch handler and its drawing. */
#ifndef NATIV_VPAD_LAYOUT_H
#define NATIV_VPAD_LAYOUT_H
#include <math.h>
#define VPAD_SHOULDER_X 0.10f
#define VPAD_SHOULDER_Y 0.11f
#define VPAD_SHOULDER_HALF_W 0.11f
#define VPAD_SHOULDER_HALF_H 0.052f
static inline int vpad_shoulder_contains(float x, float y, float w, float h, int right) {
 float dx = fabsf(x - (right ? 1.0f - VPAD_SHOULDER_X : VPAD_SHOULDER_X) * w);
 float dy = fabsf(y - VPAD_SHOULDER_Y * h);
 /* A little finger padding around the visible curved shoulder, with rounded corners. */
 const float rx = (VPAD_SHOULDER_HALF_W + 0.015f) * h, ry = (VPAD_SHOULDER_HALF_H + 0.020f) * h, r = 0.020f * h;
 dx = fmaxf(0, dx - rx + r); dy = fmaxf(0, dy - ry + r);
 return dx * dx + dy * dy <= r * r;
}
#endif
