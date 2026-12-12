#ifndef NATIV_IOS_MENU_H
#define NATIV_IOS_MENU_H
#include "MenuBridge.h"
#include <SDL3/SDL.h>
#ifdef __cplusplus
extern "C" {
#endif
int nativ_ios_menu_sync(SDL_Window *window, const char *snapshot, int wanted);
int nativ_ios_menu_poll(char *key, unsigned key_size, char *value, unsigned value_size);
#ifdef __cplusplus
}
#endif
#endif
