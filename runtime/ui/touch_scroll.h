/* Touch scrolling in ImGui coordinates. Defer pointer-down until intent is
 * known, so a vertical drag beginning on a slider cannot edit that slider. */
#ifndef NATIV_TOUCH_SCROLL_H
#define NATIV_TOUCH_SCROLL_H
#include "imgui.h"
#include "imgui_internal.h"
#include <SDL3/SDL_events.h>
#include <cmath>
struct NativTouchScroll {
 enum Mode { Idle, Pending, Widget, Scroll } mode = Idle;
 SDL_FingerID finger = 0;
 bool tracking = false, dirty = false, enabled_last = false;
 ImGuiWindow *target = nullptr;
 ImVec2 origin = {}, last = {};
 double last_time = 0;
 float position = 0, velocity = 0;
 static float clamp(float x,float lo,float hi) { return x < lo ? lo : x > hi ? hi : x; }
 void pointer(ImVec2 p) { auto &io=ImGui::GetIO();io.AddMouseSourceEvent(ImGuiMouseSource_TouchScreen);io.AddMousePosEvent(p.x,p.y); }
 void cancel() {
  if (mode == Widget) ImGui::GetIO().AddMouseButtonEvent(0,false);
  tracking=false;mode=Idle;velocity=0;target=nullptr;dirty=false;
 }
 /* Opening the menu can race SDL's synthetic mouse-down from the touch
  * that opened it. Drop old pointer events before accepting menu gestures. */
 void sync_enabled(bool enabled) {
  if (enabled==enabled_last) return;
  cancel();enabled_last=enabled;
  if (enabled) {
   auto &queue=ImGui::GetCurrentContext()->InputEventsQueue;
   for(int i=0;i<queue.Size;) {
    auto type=queue[i].Type;
    if(type==ImGuiInputEventType_MousePos || type==ImGuiInputEventType_MouseButton || type==ImGuiInputEventType_MouseWheel) queue.erase(queue.Data+i);
    else i++;
   }
   ImGui::GetIO().ClearInputMouse();ImGui::ClearActiveID();
  }
 }
 void move_scroll(float delta) {
  if (!target) { velocity=0;return; }
  float next=clamp(position+delta,0,target->ScrollMax.y);
  if ((delta<0 && next<=0) || (delta>0 && next>=target->ScrollMax.y)) velocity=0;
  position=next;dirty=true;
 }
 bool event(const SDL_Event &e,bool enabled) {
  sync_enabled(enabled);
  if (!enabled) return false;
  if (e.type==SDL_EVENT_WINDOW_FOCUS_LOST || e.type==SDL_EVENT_WINDOW_HIDDEN) { cancel();return false; }
  /* SDL synthesizes these from the same finger; our classified pointer events
   * replace them, including the release after a consumed scrolling gesture. */
  if ((e.type==SDL_EVENT_MOUSE_MOTION && e.motion.which==SDL_TOUCH_MOUSEID) ||
      ((e.type==SDL_EVENT_MOUSE_BUTTON_DOWN || e.type==SDL_EVENT_MOUSE_BUTTON_UP) && e.button.which==SDL_TOUCH_MOUSEID) ||
      (e.type==SDL_EVENT_MOUSE_WHEEL && e.wheel.which==SDL_TOUCH_MOUSEID)) return true;
  if (e.type==SDL_EVENT_MOUSE_WHEEL || e.type==SDL_EVENT_MOUSE_BUTTON_DOWN) { velocity=0;target=nullptr;return false; }
  bool down=e.type==SDL_EVENT_FINGER_DOWN, motion=e.type==SDL_EVENT_FINGER_MOTION;
  bool up=e.type==SDL_EVENT_FINGER_UP, cancelled=e.type==SDL_EVENT_FINGER_CANCELED;
  if (!down && !motion && !up && !cancelled) return false;
  auto &io=ImGui::GetIO();ImVec2 p(e.tfinger.x*io.DisplaySize.x,e.tfinger.y*io.DisplaySize.y);
  double time=e.tfinger.timestamp ? e.tfinger.timestamp*1e-9 : ImGui::GetTime();
  if (down) {
   if (tracking) return true;
   bool stopping=std::fabs(velocity)>2;
   cancel();tracking=true;finger=e.tfinger.fingerID;mode=stopping ? Scroll : Pending;origin=last=p;last_time=time;
   ImGuiWindow *under=nullptr;ImGui::FindHoveredWindowEx(p,false,&target,&under);
   while(target && target->ScrollMax.y<=0 && target->ParentWindow) target=target->ParentWindow;
   if(target) position=target->Scroll.y;
   pointer(p);return true;
  }
  if (!tracking || finger!=e.tfinger.fingerID) return true;
  if (cancelled) { cancel();return true; }
  float dx=p.x-origin.x,dy=p.y-origin.y;
  if (motion) {
   if (mode==Pending && (std::fabs(dx)>6 || std::fabs(dy)>6)) {
    if (std::fabs(dy)>=std::fabs(dx)*.8f) {
     mode=Scroll;move_scroll(origin.y-p.y);
    } else {
     mode=Widget;pointer(origin);io.AddMouseButtonEvent(0,true);
    }
   } else if (mode==Scroll) move_scroll(last.y-p.y);
   if (mode==Scroll) {
    float dt=(float)(time-last_time);
    if (dt>0 && dt<.12f) {
     float speed=(last.y-p.y)/dt,limit=io.DisplaySize.y*5;
     float blend=1-std::exp(-dt/.035f);
     velocity+=(clamp(speed,-limit,limit)-velocity)*blend;
     if (!target || (position<=0 && velocity<0) || (position>=target->ScrollMax.y && velocity>0)) velocity=0;
    } else velocity=0;
   } else if (mode==Widget) pointer(p);
   last=p;last_time=time;return true;
  }
  if (up) {
   if (mode==Pending && std::fabs(dy)>6 && std::fabs(dy)>=std::fabs(dx)*.8f) { mode=Scroll;move_scroll(origin.y-p.y);velocity=0; }
   if (mode==Pending) { pointer(origin);io.AddMouseButtonEvent(0,true);pointer(p);io.AddMouseButtonEvent(0,false); }
   else if (mode==Widget) { pointer(p);io.AddMouseButtonEvent(0,false); }
   else if (time-last_time>.08) velocity=0;
   tracking=false;mode=Idle;return true;
  }
  return true;
 }
 void frame(float dt,bool enabled) {
  sync_enabled(enabled);
  if (!enabled) { cancel();return; }
  if (!target) return;
  if (!target->WasActive && !target->Active) { cancel();return; }
  if (!tracking && std::fabs(velocity)>2 && dt>0 && dt<.1f) {
   /* Exact exponential integration gives the same fling at 30/60/120 Hz. */
   float decay=std::exp(-6.f*dt),v=velocity;velocity*=decay;
   move_scroll(v*(1-decay)/6.f);
  } else if (!tracking) velocity=0;
  if (dirty || mode==Scroll || (!tracking && std::fabs(velocity)>0)) { ImGui::SetScrollY(target,clamp(position,0,target->ScrollMax.y));dirty=false; }
 }
};
#endif
