/* Vector Vita controls: symbols stay sharp at any iPhone/iPad pixel density. */
#ifndef NATIV_VPAD_DRAW_H
#define NATIV_VPAD_DRAW_H
#include "imgui.h"
#include "vpad_layout.h"
#include <cmath>
#include <cstdint>
static inline void vpad_draw(ImDrawList *dl, float w, float h, uint32_t buttons, const float xy[4]) {
 /* SDL can report a zero drawable during an iOS background/resize transition.
  * Font baking requires a positive size, including for the shoulder labels. */
 if (!std::isfinite(w) || !std::isfinite(h) || w <= 0 || h <= 0) return;
 auto label = [&](float cx, float cy, float size, ImU32 color, const char *text) {
  ImFont *font = ImGui::GetFont(); ImVec2 s = font->CalcTextSizeA(size, 10000, 0, text);
  dl->AddText(font, size, ImVec2(cx - s.x * .5f, cy - s.y * .5f), color, text);
 };
 auto button = [&](float cx, float cy, float r, uint32_t mask, const char *text) {
  bool on = mask && (buttons & mask); ImU32 ink = IM_COL32(255,255,255,on ? 255 : 210);
  dl->AddCircleFilled(ImVec2(cx,cy),r,on ? IM_COL32(255,255,255,105) : IM_COL32(20,20,28,95),32);
  dl->AddCircle(ImVec2(cx,cy),r,IM_COL32(255,255,255,on ? 225 : 110),32,1.5f);
  float a=r*.43f, stroke=fmaxf(1.7f,r*.085f); ImVec2 c(cx,cy);
  if(mask==0x1000) dl->AddTriangle(ImVec2(cx,cy-r*.53f),ImVec2(cx+r*.50f,cy+r*.38f),ImVec2(cx-r*.50f,cy+r*.38f),ink,stroke);
  else if(mask==0x2000) dl->AddCircle(c,r*.46f,ink,32,stroke);
  else if(mask==0x4000) {
   dl->AddLine(ImVec2(cx-a,cy-a),ImVec2(cx+a,cy+a),ink,stroke);
   dl->AddLine(ImVec2(cx-a,cy+a),ImVec2(cx+a,cy-a),ink,stroke);
  } else if(mask==0x8000) dl->AddRect(ImVec2(cx-a,cy-a),ImVec2(cx+a,cy+a),ink,0,0,stroke);
  else if(mask==0x10 || mask==0x20 || mask==0x40 || mask==0x80) {
   /* The directional pad's raised arrow marks, rotated from up. */
   float dx=mask==0x20 ? 1.f : mask==0x80 ? -1.f : 0.f, dy=mask==0x40 ? 1.f : mask==0x10 ? -1.f : 0.f;
   dl->AddTriangleFilled(ImVec2(cx+dx*a,cy+dy*a),ImVec2(cx-dx*a*.6f-dy*a*.8f,cy-dy*a*.6f+dx*a*.8f),ImVec2(cx-dx*a*.6f+dy*a*.8f,cy-dy*a*.6f-dx*a*.8f),ink);
  } else label(cx,cy,r*.64f,ink,text);
 };
 auto shoulder = [&](bool right) {
  float cx=(right ? 1.f-VPAD_SHOULDER_X : VPAD_SHOULDER_X)*w, cy=VPAD_SHOULDER_Y*h;
  float rx=VPAD_SHOULDER_HALF_W*h, ry=VPAD_SHOULDER_HALF_H*h;
  bool on=(buttons & (right ? 0x200 : 0x100)) != 0;
  auto p = [&](float x,float y) { return ImVec2(cx+(right ? -x : x)*rx,cy+y*ry); };
  auto outline = [&]() {
   dl->PathLineTo(p(-1,.50f)); dl->PathLineTo(p(-1,-.10f));
   dl->PathBezierCubicCurveTo(p(-1,-.70f),p(-.75f,-.90f),p(-.28f,-.90f));
   dl->PathLineTo(p(.64f,-.90f));
   dl->PathBezierCubicCurveTo(p(.84f,-.90f),p(1,-.72f),p(1,-.48f));
   dl->PathLineTo(p(.80f,.48f));
   dl->PathBezierCubicCurveTo(p(.76f,.72f),p(.52f,.90f),p(.24f,.90f));
   dl->PathLineTo(p(-.70f,.90f));
   dl->PathBezierCubicCurveTo(p(-.88f,.90f),p(-1,.74f),p(-1,.50f));
  };
  /* Mirroring also reverses winding; ImGui convex fills need clockwise points. */
  outline(); if(right) { for(int i=0,j=dl->_Path.Size-1;i<j;i++,j--) { ImVec2 t=dl->_Path[i];dl->_Path[i]=dl->_Path[j];dl->_Path[j]=t; } }
  dl->PathFillConvex(on ? IM_COL32(205,218,235,125) : IM_COL32(45,51,62,110));
  outline(); dl->PathStroke(IM_COL32(255,255,255,on ? 240 : 155),ImDrawFlags_Closed,1.7f);
  dl->PathLineTo(p(-.85f,-.13f));dl->PathBezierCubicCurveTo(p(-.85f,-.63f),p(-.64f,-.68f),p(-.25f,-.68f));dl->PathLineTo(p(.64f,-.68f));
  dl->PathStroke(IM_COL32(255,255,255,on ? 150 : 65),0,1.3f);
  label(cx,cy,h*.043f,IM_COL32(255,255,255,on ? 255 : 220),right ? "R" : "L");
 };
 auto stick = [&](float cx,float cy,float r,float sx,float sy) {
  dl->AddCircleFilled(ImVec2(cx,cy),r,IM_COL32(20,20,28,80),32);
  dl->AddCircle(ImVec2(cx,cy),r,IM_COL32(255,255,255,95),32,1.5f);
  dl->AddCircleFilled(ImVec2(cx+sx*r*.65f,cy+sy*r*.65f),r*.42f,IM_COL32(255,255,255,120),24);
 };
 stick(.13f*w,.74f*h,.095f*h,xy[0],xy[1]);stick(.72f*w,.78f*h,.085f*h,xy[2],xy[3]);
 button(.13f*w,.29f*h,.045f*h,0x10,"");button(.13f*w,.43f*h,.045f*h,0x40,"");
 button(.13f*w-.07f*h,.36f*h,.045f*h,0x80,"");button(.13f*w+.07f*h,.36f*h,.045f*h,0x20,"");
 button(.88f*w,.535f*h,.05f*h,0x1000,"");button(.88f*w+.085f*h,.62f*h,.05f*h,0x2000,"");
 button(.88f*w,.705f*h,.05f*h,0x4000,"");button(.88f*w-.085f*h,.62f*h,.05f*h,0x8000,"");
 shoulder(false);shoulder(true);
 button(.40f*w,.91f*h,.042f*h,0x1,"SELECT");button(.50f*w,.91f*h,.042f*h,0,"MENU");button(.60f*w,.91f*h,.042f*h,0x8,"START");
}
#endif
