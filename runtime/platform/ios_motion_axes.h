/* CoreMotion portrait axes -> landscape screen axes. Acceleration changes from
 * gravity in g to the specific force in m/s^2 expected by motion.c.
 * landscape_left means UIInterfaceOrientationLandscapeLeft (Home on the left),
 * not UIDeviceOrientationLandscapeLeft, whose landscape names are reversed. */
#ifndef NATIV_IOS_MOTION_AXES_H
#define NATIV_IOS_MOTION_AXES_H
static inline void ios_motion_axes(double x, double y, double z, int landscape_left,
                                   int acceleration, float out[3]) {
    const double units = acceleration ? -9.80665 : 1.0;
    out[0] = (float)((landscape_left ? y : -y) * units);
    out[1] = (float)((landscape_left ? -x : x) * units);
    out[2] = (float)(z * units);
}
#endif
