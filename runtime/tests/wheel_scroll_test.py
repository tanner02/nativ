#!/usr/bin/env python3
"""Exercise wheel smoothing through real ImGui wheel routing."""
from pathlib import Path
import subprocess,tempfile,os
root=Path(__file__).resolve().parents[2]
code=r'''

#include "wheel_scroll.h"
#include <cassert>
#include <cstdio>
NativWheelScroll smooth;ImGuiWindow *page;
static void frame(){ImGui::NewFrame();smooth.frame();ImGui::SetNextWindowPos(ImVec2(10,10));ImGui::SetNextWindowSize(ImVec2(400,300));ImGui::Begin("menu",nullptr,ImGuiWindowFlags_NoDecoration|ImGuiWindowFlags_NoMove);ImGui::BeginChild("page",ImVec2(0,0));page=ImGui::GetCurrentWindow();for(int i=0;i<80;i++)ImGui::Text("row %d",i);ImGui::EndChild();ImGui::End();ImGui::Render();}
static void frames(int n){while(n--)frame();}
static void wheel(float amount){ImGui::GetIO().AddMouseWheelEvent(0,amount);frame();}
static void reset(){smooth.cancel();ImGui::SetScrollY(page,0);frames(4);}
int main(){ImGui::CreateContext();auto &io=ImGui::GetIO();io.DisplaySize=ImVec2(640,480);io.DeltaTime=1.f/60;io.IniFilename=nullptr;unsigned char *pixels;int w,h;io.Fonts->GetTexDataAsRGBA32(&pixels,&w,&h);io.AddMousePosEvent(100,100);frames(4);assert(page->ScrollMax.y>0);
 wheel(-1);assert(page->Scroll.y>0&&page->Scroll.y<smooth.goal.y);float goal=smooth.goal.y;frames(60);assert(std::fabs(page->Scroll.y-goal)<1);
 reset();wheel(-1);float first=smooth.goal.y;wheel(-1);assert(smooth.goal.y>first*1.9f);wheel(1);assert(smooth.goal.y<smooth.position.y);frames(60);
 reset();for(int i=0;i<100;i++)wheel(-.001f);frames(60);assert(page->Scroll.y>=5); // tiny trackpad deltas accumulate
 reset();wheel(-1000);frames(60);assert(page->Scroll.y==page->ScrollMax.y);wheel(1000);frames(60);assert(page->Scroll.y==0);
 reset();wheel(-1);ImGui::SetScrollY(page,200);frame();frames(30);assert(page->Scroll.y==200); // explicit navigation wins
 reset();wheel(-1);io.AddMouseButtonEvent(0,true);frame();assert(!smooth.target);io.AddMouseButtonEvent(0,false);frames(2);
 float positions[3];int hz[3]={30,60,120};for(int k=0;k<3;k++){reset();io.DeltaTime=1.f/hz[k];wheel(-1);frames(hz[k]/10-1);positions[k]=smooth.position.y;}
 assert(std::fabs(positions[0]-positions[2])<.01f&&std::fabs(positions[1]-positions[2])<.01f);
 ImGui::DestroyContext();puts("Wheel scrolling: easing, accumulation, reversal, fractional input, bounds, explicit navigation, click cancellation and 30/60/120 Hz consistency passed");}
'''
with tempfile.TemporaryDirectory(prefix='nativ-wheel-scroll-') as tmp:
 d=Path(tmp);src=d/'test.cpp';exe=d/'test';src.write_text(code);imgui=root/'third_party/imgui'
 flags=subprocess.check_output(['pkg-config','--cflags','sdl3'],text=True).split()
 cmd=[os.environ.get('CXX','clang++'),'-O2','-std=c++17','-I',str(root/'runtime/ui'),'-I',str(imgui)]+flags+[str(src)]+[str(imgui/(x+'.cpp')) for x in ('imgui','imgui_draw','imgui_widgets','imgui_tables')]+['-o',str(exe)]
 subprocess.run(cmd,check=True);subprocess.run([str(exe)],check=True,timeout=20)
