"""Exercise the real iOS lifecycle cancellation and guest contact collection."""
from pathlib import Path
import subprocess,tempfile,os
root=Path(__file__).resolve().parents[2]
source=(root/'runtime/ui/window.c').read_text()
def function(name):
    start=source.index(name+'(');start=source.rfind('\n',0,start)+1
    body=source.index('{',start);depth=1;end=body+1
    while depth:
        depth += (source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end]+'\n'
fixture=r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include <SDL3/SDL.h>
enum {TP_FINGERS=2,ST_FINGERS=6,KB_N=4};
static int phone_focused=1,win,paused,stops;
static void motion_pause(void){paused++;}
static void ios_motion_poll(int w,int on){assert(!on);stops++;}
static int buttons,touch_down,touch_x,touch_y,mouse_rear_down,mouse_rear_x,mouse_rear_y;
static int tp_down[2],tp_port[2],tp_x[2],tp_y[2],st_down[6],st_port[6],st_x[6],st_y[6];
static int cur_down,cur_mode,cur_x[2],cur_y[2],cur2_on,cur2_x[2],cur2_y[2],cur_used_l,cur_used_r;
static int lb_held,rb_held,ltrig_on,rtrig_on,ptrig[2],cur_cross,cur_trig[2],trig_touch[2];
static int flick_down,flick_x,flick_y,twist_pad,twist_down,twist_drag,twist_x[2],twist_y[2];
static int hold_mouse[2],hold_tp[2],hold_st[6];
static int hold_due(int *p){return 0;} // unread/held contacts do not release themselves
static struct {int held;} kb_binds[KB_N];
static struct {int id,kind,mask;} vpad_f[8];
static unsigned vpad_buttons;static float vpad_stick_xy[4];
static int last_touch_key[2];
'''
main=r'''
static void held(void){
 touch_down=mouse_rear_down=1;st_down[0]=st_down[1]=1;st_port[1]=1;
 st_y[0]=1080;tp_down[0]=1;cur_down=1;cur_mode=1;
 flick_down=twist_drag=twist_down=1;
 vpad_f[0].kind=1;vpad_buttons=123;vpad_stick_xy[3]=1;
 buttons=456;kb_binds[0].held=1;
}
static void released(void){
 int keys[12],xs[12],ys[12];
 assert(!window_touch_contacts(0,keys,xs,ys,12));
 assert(!window_touch_contacts(1,keys,xs,ys,12));
 assert(!buttons&&!kb_binds[0].held&&!vpad_buttons&&!vpad_f[0].kind&&!vpad_stick_xy[3]);
}
int main(void){
 Uint32 lost[]={SDL_EVENT_WINDOW_FOCUS_LOST,SDL_EVENT_WILL_ENTER_BACKGROUND,SDL_EVENT_DID_ENTER_BACKGROUND};
 for(int i=0;i<3;i++){held();phone_input_lifecycle(lost[i]);assert(!phone_focused);released();}
 Uint32 gained[]={SDL_EVENT_WINDOW_FOCUS_GAINED,SDL_EVENT_DID_ENTER_FOREGROUND};
 for(int i=0;i<2;i++){held();phone_input_lifecycle(gained[i]);assert(phone_focused);released();}
 assert(stops==3&&paused==5);
 // New touches remain usable after cancellation.
 st_down[0]=1;st_port[0]=0;int keys[6],xs[6],ys[6];
 assert(window_touch_contacts(0,keys,xs,ys,6)==1&&keys[0]==20);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    c=Path(tmp)/'test.c';exe=Path(tmp)/'test'
    c.write_text(fixture+''.join(function(n) for n in ['window_touch_contacts','gamepad_touch_release','vpad_clear','phone_input_cancel','phone_input_lifecycle'])+main)
    subprocess.run([os.environ.get('CC','clang'),'-std=gnu11',*subprocess.check_output(['pkg-config','--cflags','sdl3'],text=True).split(),str(c),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print('PASS: background/focus transitions release all guest touches and virtual controls; fresh touches still work')
