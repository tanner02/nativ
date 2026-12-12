#ifndef NATIV_MENU_BRIDGE_H
#define NATIV_MENU_BRIDGE_H
#include <stdint.h>
#define NATIV_MENU_ABI 2
#ifdef __cplusplus
extern "C" {
#endif
/* UTF-8 JSON snapshot, ABI 2. Swift copies all strings before returning.
 * Commands are validated against the current game-specific catalog on the window thread. */
typedef void (*NativMenuCallback)(const char *key, const char *value, void *context);
int32_t nativ_menu_present(void *view_controller, const char *snapshot, NativMenuCallback callback, void *context);
void nativ_menu_update(const char *snapshot);
void nativ_menu_dismiss(void);
#ifdef __cplusplus
}
#endif
#endif
