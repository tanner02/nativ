/* Smooth ImGui's routed wheel destination, without replacing its window,
 * axis, modifier or widget ownership rules. Call just after NewFrame. */
#ifndef NATIV_WHEEL_SCROLL_H
#define NATIV_WHEEL_SCROLL_H
#include "imgui.h"
#include "imgui_internal.h"
#include <cmath>
struct NativWheelScroll {
 ImGuiWindow *target = nullptr;
 ImVec2 position = {}, goal = {}, applied = {};
 bool active[2] = {};
 void cancel() { target=nullptr;active[0]=active[1]=false; }
 void frame() {
  auto &g=*ImGui::GetCurrentContext();auto &io=g.IO;
  if (io.AppFocusLost || ImGui::IsAnyMouseDown()) { cancel();return; }
  bool wheel=g.WheelingWindow && g.WheelingWindowScrolledFrame==g.FrameCount;
  if (wheel && target!=g.WheelingWindow) {
   cancel();target=g.WheelingWindow;position=goal=applied=target->Scroll;
  }
  if (!target) return;
  if ((!target->WasActive && !target->Active) || !ImGui::IsWindowContentHoverable(target)) { cancel();return; }
  for(int axis=0;axis<2;axis++) {
   bool input=wheel && target->ScrollTarget[axis]!=FLT_MAX;
   if (std::fabs(target->Scroll[axis]-applied[axis])>1.1f) {
    active[axis]=false;position[axis]=goal[axis]=target->Scroll[axis];
   }
   if (input) {
    float delta=target->ScrollTarget[axis]-target->Scroll[axis];
    // Reverse immediately rather than finishing the old direction first.
    if (delta*(goal[axis]-position[axis])<0) goal[axis]=position[axis];
    goal[axis]=ImClamp(goal[axis]+delta,0.f,target->ScrollMax[axis]);active[axis]=true;
   } else if (target->ScrollTarget[axis]!=FLT_MAX) {
    // Focus/navigation, log following and explicit scroll requests take priority.
    active[axis]=false;
   }
   if (!active[axis]) continue;
   goal[axis]=ImClamp(goal[axis],0.f,target->ScrollMax[axis]);
   float blend=io.DeltaTime>=.1f ? 1.f : -std::expm1(-io.DeltaTime/.045f);
   position[axis]+=(goal[axis]-position[axis])*blend;
   if (std::fabs(goal[axis]-position[axis])<.25f) { position[axis]=goal[axis];active[axis]=false; }
   applied[axis]=IM_TRUNC(position[axis]);
   if(axis) ImGui::SetScrollY(target,position[axis]);else ImGui::SetScrollX(target,position[axis]);
  }
 }
};
#endif
