/* UIKit stays on its main thread; settings actions are drained by the SDL window thread. */
#import <UIKit/UIKit.h>
#import <dispatch/dispatch.h>
#include <stdatomic.h>
#include <pthread.h>
#include <string.h>
#include "ios_menu.h"
static _Atomic int status; /* 0 closed, 1 pending/visible, -1 presentation failed */
static _Atomic uintptr_t generation;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static struct { char key[96], value[512]; } events[64];
static unsigned count;
static void receive(const char *key, const char *value, void *context) {
    if (!key || !value || strlen(key)>=sizeof events[0].key || strlen(value)>=sizeof events[0].value) return;
    pthread_mutex_lock(&lock);
    if ((uintptr_t)context == atomic_load(&generation) && atomic_load(&status) == 1) {
        unsigned i; for(i=0;i<count;i++)if(!strcmp(events[i].key,key))break;
        if(i==64 && (!strcmp(key,"resume")||!strcmp(key,"quit")||!strcmp(key,"bindings.cancel")))i=63;
        if(i<64){strcpy(events[i].key,key);strcpy(events[i].value,value);if(i==count)count++;}
    }
    pthread_mutex_unlock(&lock);
}
int nativ_ios_menu_poll(char *key,unsigned key_size,char *value,unsigned value_size) {
    pthread_mutex_lock(&lock);
    int available=count!=0;
    if(available){
        SDL_strlcpy(key,events[0].key,key_size);SDL_strlcpy(value,events[0].value,value_size);
        for(unsigned i=1;i<count;i++)events[i-1]=events[i];count--;
    }
    pthread_mutex_unlock(&lock);return available;
}
int nativ_ios_menu_sync(SDL_Window *window, const char *state, int wanted) {
    if (!wanted) {
        int prior=atomic_exchange(&status,0);
        if (prior) {
            atomic_fetch_add(&generation,1);
            pthread_mutex_lock(&lock); count=0; pthread_mutex_unlock(&lock);
            dispatch_async(dispatch_get_main_queue(), ^{ nativ_menu_dismiss(); });
        }
        return 0;
    }
    int current=atomic_load(&status);
    if (!window || !state) return current;
    if (current==1) {
        NSString *json=[[NSString alloc] initWithUTF8String:state];
        uintptr_t token=atomic_load(&generation);
        dispatch_async(dispatch_get_main_queue(), ^{ if(atomic_load(&generation)==token && atomic_load(&status)==1)nativ_menu_update(json.UTF8String); });
        [json release];return current;
    }
    if (current) return current;
    UIWindow *native=(UIWindow *)SDL_GetPointerProperty(SDL_GetWindowProperties(window), SDL_PROP_WINDOW_UIKIT_WINDOW_POINTER, NULL);
    if (!native) return -1;
    NSString *snapshot=[[NSString alloc] initWithUTF8String:state];
    uintptr_t token=atomic_fetch_add(&generation,1)+1;
    atomic_store(&status,1);
    dispatch_async(dispatch_get_main_queue(), ^{
        if (atomic_load(&generation)!=token || atomic_load(&status)!=1) return;
        UIViewController *host=native.rootViewController;
        if (!host || !nativ_menu_present((void *)host,snapshot.UTF8String,receive,(void *)token)) atomic_store(&status,-1);
    });
    [snapshot release];
    return 1;
}
