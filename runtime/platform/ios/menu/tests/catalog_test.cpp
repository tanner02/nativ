#include <cassert>
#include <map>
#include <string>
#include <set>
#include <cstring>
#include <strings.h>
#include <iostream>
#include <cstdlib>
static std::map<std::string,std::string> values;
static bool capabilities=true, own=false, raw=true;
static int scale=2, aspect=0, stats=1, lamp=1;
static struct {float fov=1,view=1,scen=1,chr=1,tcs=1,gyro_sens=1,vol=.8,deadzone=0;int fr=30,gyro=1,gyro_flat=0;} P;
static int g_rebind=-1,g_prebind=-1,g_prebind_end=0;static char g_bind_note[96];
static void prefs_load(){}
static const char*settings_str(const char*k,const char*d,char*b,int n){auto it=values.find(k);std::string s=it==values.end()?d:it->second;std::snprintf(b,n,"%s",s.c_str());return b;}
static int settings_int(const char*k,int d){return values.count(k)?atoi(values[k].c_str()):d;}
static double settings_float(const char*k,double d){return values.count(k)?atof(values[k].c_str()):d;}
static void settings_set_int(const char*k,int v){values[k]=std::to_string(v);}
static void settings_set_float(const char*k,double v){values[k]=std::to_string(v);}
static void settings_set_str(const char*k,const char*v){values[k]=v;}
static void settings_save(){}
static int gfx_gpu_render_scale_max(){return 6;}static int gfx_gpu_render_scale_wanted(){return scale;}static void gfx_gpu_render_scale_request(int n){scale=n;}
static int scale_for_window(){return 3;}static int window_get_aspect(){return aspect;}static void window_set_aspect(int n){aspect=n;}
static int window_aspect_supported(){return capabilities;}static float window_aspect_widen(){return capabilities?1.5:1;}
static int gfx_gpu_hud_supported(){return capabilities;}static int gfx_gpu_target_scale_supported(){return capabilities;}static int gfx_gpu_ssao_supported(){return capabilities;}static int gfx_gpu_fsr_supported(){return capabilities;}
static int metrics_osd_level(){return stats;}static void set_osd(int n){stats=n;}static unsigned metrics_frame_gen_shown(){return 60;}static double metrics_fps(){return 30;}
static bool game_option(const char*){return capabilities;}static void set_frame_rate(int n){P.fr=n;}
static void set_fov(double v){P.fov=v;}static void set_view(double v){P.view=v;}static void set_scen(double v){P.scen=v;}static void set_chr(double v){P.chr=v;}
static void set_volume(double v){P.vol=v;}static void set_tcs(double v){P.tcs=v;}static void set_deadzone(double v){P.deadzone=v;}static void set_gyro(bool v){P.gyro=v;}static void set_gyro_pose(bool v){P.gyro_flat=v;}static void set_gyro_sens(double v){P.gyro_sens=v;}static void motion_recenter(){}
static int display_pstv_looked(){return capabilities;}static const char*net_online_needs(){return nullptr;}static int net_online(){return capabilities;}
struct OnlineStatus {int started=1,linked=1,rooms_heard=2,rooms_mine=0,port=1,dht_nodes=8,clash=0;char pub[64]="test peer";};static void online_status(OnlineStatus*s){*s=OnlineStatus{};}
static int window_raw_look(){return raw;}static void window_set_raw_look(bool n){raw=n;}
static void shoulder_names(const char**b,const char**t){*b="L1/R1";*t="L2/R2";}
static int window_gyro_is_phone(){return 0;}static int window_gyro_present(){return 1;}
static int camera_light(){return lamp;}static void camera_light_set(int n){lamp=n;}
static int window_binds_own(){return own;}static void window_binds_set_own(bool n){own=n;}
static const char*pad_input_label(int n){return n?"Circle":"Cross";}static void window_set_pad_labeller(const char*(*)(int)){}
static int window_kb_count(){return 2;}static const char*window_kb_label(int n){return n?"Cross":"Move up";}static const char*window_kb_key_name(int n){return n?nullptr:"W";}static void window_kb_reset(){}
static int window_pad_count(){return 2;}static const char*pad_action_label(int n){return n?"Circle":"Cross";}static int window_pad_input(int n){return n;}static void window_pad_reset(){}
static int shortcuts_count(){return 1;}static void shortcuts_row(int,const char**a,const char**k,const char**p){*a="Menu";*k="F10";*p="Guide";}
static int window_controls_count(){return 1;}static void window_controls_row(int,const char**a,const char**k,const char**p){*a="Jump";*k="Space";*p="Cross";}
static int SDL_GetVersion(){return 3004016;}
#define SDL_VERSIONNUM_MAJOR(v) ((v)/1000000)
#define SDL_VERSIONNUM_MINOR(v) (((v)/1000)%1000)
#define SDL_VERSIONNUM_MICRO(v) ((v)%1000)
#include "../../../../ui/languages.h"
#include "../native_menu_catalog.h"
static Row*find(std::vector<Section>&c,const char*key){for(auto&s:c)for(auto&r:s.rows)if(r.key==key)return &r;return nullptr;}
int main(){
 setenv("RECOMP_GAME_LANGUAGES","english_us,german",1);
 auto c=native_catalog();std::set<std::string>keys;
 for(auto&s:c)for(auto&r:s.rows)assert(keys.insert(r.key).second);
 for(const char*k:{"render_scale","picture_fit","aspect_ratio","hud_layout","full_res_world","ssao","ssao_strength","fullscreen","anti_aliasing","sharpen","frame_gen","anisotropy","shadow_filter","osd","fps.live","frame_rate","game_language","fov","view_distance","scenery_detail","character_detail","controller_layout","online","online.status","online_id","private_server","volume","input_mode","mouse_look","mouse_aim","mouse_sens","mouse_invert","shoulder_buttons","touch_cursor_speed","stick_deadzone","gyro","gyro_pose","gyro_sens","gyro.recenter","camera","camera.lamp","bindings.own","bind.key.0","bind.pad.0","reset.keys","reset.pad","reference.0","shortcut.0","about"})assert(find(c,k));
 assert(find(c,"render_scale")->apply("4")&&scale==4);
 assert(!find(c,"render_scale")->apply("99"));
 assert(find(c,"fov")->apply("1.25")&&P.fov==1.25f);
 for(const char*v:{"nan","inf","2","1.0x"})assert(!find(c,"fov")->apply(v));
 assert(find(c,"anti_aliasing")->apply("2")&&settings_int("fsr",0)==1&&settings_int("post_aa",1)==0);
 assert(find(c,"stick_deadzone")->apply("0.2")&&P.deadzone==20);
 assert(find(c,"online_id")->apply("driver_7")&&values["online_id"]=="driver_7");
 assert(find(c,"online_id")->apply("bad name")&&values["online_id"]=="driver_7"&&!native_message.empty());
 assert(!find(c,"online_id")->apply("name_too_long"));
 assert(find(c,"bind.pad.1")->apply("")&&g_prebind==1);c=native_catalog();assert(!find(c,"bind.pad.0")->enabled&&find(c,"bindings.cancel"));
 assert(find(c,"bindings.cancel")->apply("")&&g_prebind==-1);
 assert(find(c,"ssao")->apply("0"));c=native_catalog();assert(!find(c,"ssao_strength")->enabled&&!find(c,"ssao_strength")->apply("1"));
 capabilities=false;c=native_catalog();assert(!find(c,"fov")&&!find(c,"ssao")&&!find(c,"online"));assert(!find(c,"aspect_ratio")->enabled&&!find(c,"aspect_ratio")->apply("window"));
 assert(!find(c,"anti_aliasing")->apply("2"));
 struct Comma : std::numpunct<char> { char do_decimal_point() const override{return ',';} };
 std::locale::global(std::locale(std::locale::classic(),new Comma));
 assert(native_menu::number(1.25)=="1.25");double parsed;assert(native_menu::read_number("1.25",parsed)&&parsed==1.25);assert(!native_menu::read_number("1,25",parsed));
 capabilities=true;native_message.clear();c=native_catalog();
 std::cout<<native_menu::snapshot(c,"Nativ menu test","",native_message);
}
