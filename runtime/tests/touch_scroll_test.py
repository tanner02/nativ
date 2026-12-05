#!/usr/bin/env python3
"""Exercise real ImGui sliders under deferred touch taps, drags and scrolling."""
from pathlib import Path
import subprocess,tempfile,os
root=Path(__file__).resolve().parents[2]
code=r'''
#include "imgui.h"
#include "imgui_internal.h"
#include <SDL3/SDL_events.h>
#include <cmath>
// Match the Windows compatibility shim: a method must not collide with it.
#define sync() ((void)0)
#include "touch_scroll.h"
#include <cassert>
#include <cstdio>
NativTouchScroll touch;float value=.25f;ImVec2 slider;ImGuiWindow *page;
static void frame(){auto &io=ImGui::GetIO();touch.frame(io.DeltaTime,true);ImGui::NewFrame();ImGui::SetNextWindowPos(ImVec2(10,10));ImGui::SetNextWindowSize(ImVec2(400,300));ImGui::Begin("menu",nullptr,ImGuiWindowFlags_NoDecoration|ImGuiWindowFlags_NoMove);ImGui::BeginChild("page",ImVec2(0,0));page=ImGui::GetCurrentWindow();ImGui::SetNextItemWidth(300);ImGui::SliderFloat("slider",&value,0,1);slider=ImGui::GetItemRectMin();for(int i=0;i<80;i++)ImGui::Text("row %d",i);ImGui::EndChild();ImGui::End();ImGui::Render();}
static void frames(int n){while(n--)frame();}
static void finger(Uint32 type,float x,float y,double t,int id=1){SDL_Event e={};e.type=type;e.tfinger.fingerID=id;e.tfinger.x=x/640;e.tfinger.y=y/480;e.tfinger.timestamp=(Uint64)(t*1e9);assert(touch.event(e,true));}
static void reset(){touch.cancel();ImGui::SetScrollY(page,0);frames(4);value=.25f;}
int main(){ImGui::CreateContext();auto &io=ImGui::GetIO();io.DisplaySize=ImVec2(640,480);io.DeltaTime=1.f/60;io.IniFilename=nullptr;unsigned char *pixels;int w,h;io.Fonts->GetTexDataAsRGBA32(&pixels,&w,&h);frames(4);assert(page->ScrollMax.y>0);
 /* A press over a slider is deferred; a vertical swipe never changes it. */
 float x=slider.x+250,y=slider.y+8;finger(SDL_EVENT_FINGER_DOWN,x,y,1);frame();assert(value==.25f);
 SDL_Event mouse={};mouse.type=SDL_EVENT_MOUSE_BUTTON_DOWN;mouse.button.which=SDL_TOUCH_MOUSEID;mouse.button.button=SDL_BUTTON_LEFT;assert(touch.event(mouse,true));
 finger(SDL_EVENT_FINGER_MOTION,x,y-25,1.016);frame();assert(value==.25f&&page->Scroll.y>0);
 finger(SDL_EVENT_FINGER_MOTION,x,y-50,1.032);frame();float before=touch.position;
 finger(SDL_EVENT_FINGER_UP,x,y-50,1.04);frame();assert(touch.position>before&&value==.25f);frames(120);assert(value==.25f&&std::fabs(touch.velocity)<2);
 /* Diagonal swipes and a release that carries the only motion cannot tap. */
 reset();x=slider.x+250;y=slider.y+8;finger(SDL_EVENT_FINGER_DOWN,x,y,3);finger(SDL_EVENT_FINGER_MOTION,x+20,y-25,3.016);finger(SDL_EVENT_FINGER_UP,x+20,y-25,3.032);frames(4);assert(value==.25f);
 reset();x=slider.x+250;y=slider.y+8;finger(SDL_EVENT_FINGER_DOWN,x,y,4);finger(SDL_EVENT_FINGER_UP,x,y-25,4.016);frames(4);assert(value==.25f&&page->Scroll.y>0);
 /* Deliberate taps still set a slider, but not before the finger releases. */
 reset();x=slider.x+250;y=slider.y+8;finger(SDL_EVENT_FINGER_DOWN,x,y,5);frame();assert(value==.25f);finger(SDL_EVENT_FINGER_UP,x,y,5.03);frames(5);assert(value>.6f);
 /* Horizontal slider dragging stays interactive. */
 reset();x=slider.x+100;y=slider.y+8;finger(SDL_EVENT_FINGER_DOWN,x,y,6);finger(SDL_EVENT_FINGER_MOTION,x+100,y,6.016);frames(3);assert(value>.5f);finger(SDL_EVENT_FINGER_UP,x+100,y,6.05);frames(4);
 /* A tap stopping an existing fling must not activate its underlying slider. */
 reset();x=slider.x+250;y=slider.y+8;touch.target=page;touch.position=page->Scroll.y;touch.velocity=500;
 finger(SDL_EVENT_FINGER_DOWN,x,y,6.5);finger(SDL_EVENT_FINGER_UP,x,y,6.52);frames(4);assert(value==.25f);
 /* Cancellation and a second finger never turn into a slider click. */
 reset();x=slider.x+250;y=slider.y+8;finger(SDL_EVENT_FINGER_DOWN,x,y,7);finger(SDL_EVENT_FINGER_DOWN,x,y,7.01,2);finger(SDL_EVENT_FINGER_UP,x,y,7.02,2);finger(SDL_EVENT_FINGER_CANCELED,x,y,7.03);frames(4);assert(value==.25f);
 /* Losing focus abandons the pending press without an edit. */
 reset();x=slider.x+250;y=slider.y+8;finger(SDL_EVENT_FINGER_DOWN,x,y,8);SDL_Event lost={};lost.type=SDL_EVENT_WINDOW_FOCUS_LOST;assert(!touch.event(lost,true));frames(4);assert(!touch.tracking&&value==.25f);
 /* The analytic fling has the same distance at different presentation rates. */
 float distances[3];int hz[3]={30,60,120};for(int k=0;k<3;k++){touch.cancel();touch.target=page;touch.position=100;touch.velocity=500;page->ScrollMax.y=10000;for(int i=0;i<hz[k]/2;i++)touch.frame(1.f/hz[k],true);distances[k]=touch.position;}
 assert(std::fabs(distances[0]-distances[2])<.001f&&std::fabs(distances[1]-distances[2])<.001f);
 /* A mouse-down queued before menu opening cannot leak into its controls. */
 touch.cancel();NativTouchScroll reopened;io.AddMouseButtonEvent(0,true);reopened.frame(io.DeltaTime,true);frame();assert(!io.MouseDown[0]);
 touch.cancel();ImGui::DestroyContext();puts("Touch scrolling: slider-safe vertical/diagonal swipes, taps, horizontal edits, cancellation, multi-touch and consistent 30/60/120 Hz momentum passed");}
'''
with tempfile.TemporaryDirectory(prefix='nativ-touch-scroll-') as tmp:
 d=Path(tmp);src=d/'test.cpp';exe=d/'test';src.write_text(code);imgui=root/'third_party/imgui'
 flags=subprocess.check_output(['pkg-config','--cflags','sdl3'],text=True).split()
 cmd=[os.environ.get('CXX','clang++'),'-O2','-std=c++17','-I',str(root/'runtime/ui'),'-I',str(imgui)]+flags+[str(src)]+[str(imgui/(x+'.cpp')) for x in ('imgui','imgui_draw','imgui_widgets','imgui_tables')]+['-o',str(exe)]
 subprocess.run(cmd,check=True);subprocess.run([str(exe)],check=True,timeout=20)
