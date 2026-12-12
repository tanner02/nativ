/* Included by overlay.cpp after its existing setters: one capability-aware native catalog. */
#pragma once
#include "native_menu_schema.h"
using native_menu::Row;
using native_menu::Section;
static std::string native_message;
static std::string native_setting(const char *key,const char *fallback) {char b[512];return settings_str(key,fallback,b,sizeof b);}
static Row native_toggle(const char *key,const char *title,int fallback,const char *help="") {
    return native_menu::toggle(key,title,settings_int(key,fallback)!=0,[key](bool v){settings_set_int(key,v);settings_save();},help);
}
static Row native_choice(const char *key,const char *title,const char *fallback,std::vector<native_menu::Choice> choices,const char *help="") {
    return native_menu::picker(key,title,native_setting(key,fallback),choices,[key](const std::string &v){settings_set_str(key,v.c_str());settings_save();},help);
}
static Row native_int_choice(const char *key,const char *title,int fallback,std::vector<native_menu::Choice> choices,const char *help="") {
    return native_menu::picker(key,title,std::to_string(settings_int(key,fallback)),choices,[key](const std::string &v){settings_set_int(key,atoi(v.c_str()));settings_save();},help);
}
static Row native_slider(const char *key,const char *title,double fallback,double low,double high,const char *help="") {
    return native_menu::slider(key,title,settings_float(key,fallback),low,high,[key](double v){settings_set_float(key,v);settings_save();},help);
}
static std::vector<Section> native_catalog(void) {
    using namespace native_menu;
    prefs_load();std::vector<Section> sections;
    Section d{"display","Display","Resolution, picture fit and image quality",{}};
    std::vector<Choice> scales;for(int n=1;n<=std::max(1,std::min(8,gfx_gpu_render_scale_max()));n++)scales.push_back({std::to_string(n),std::to_string(n)+"× · "+std::to_string(n*960)+" × "+std::to_string(n*544)});
    d.rows.push_back(picker("render_scale","Resolution",std::to_string(gfx_gpu_render_scale_wanted()),scales,[](const std::string&v){gfx_gpu_render_scale_request(atoi(v.c_str()));},"Higher resolutions use more GPU power. Applies at the next scene."));
    int match=scale_for_window();if(match){auto r=button("scale.match","Match display ("+std::to_string(match)+"×)",[match]{gfx_gpu_render_scale_request(match);});r.enabled=match!=gfx_gpu_render_scale_wanted();d.rows.push_back(r);}
    d.rows.push_back(picker("picture_fit","Picture fit",std::to_string(window_get_aspect()),{{"0","Fit"},{"1","Stretch"},{"2","Fill"}},[](const std::string&v){window_set_aspect(atoi(v.c_str()));}));
    auto wide=native_choice("aspect_ratio","Widescreen","native",{{"native","Off"},{"21:9","21:9"},{"32:9","32:9"},{"window","Display"}},"Shows more of the game at the sides. Available in supported games.");wide.enabled=window_aspect_supported();d.rows.push_back(wide);
    if(gfx_gpu_hud_supported()){auto r=native_choice("hud_layout","HUD layout","edges",{{"edges","Edges"},{"16:9","Centered 16:9"},{"stretch","Stretch"}});r.enabled=window_aspect_supported()&&window_aspect_widen()>=1.01f;d.rows.push_back(r);}
    if(gfx_gpu_target_scale_supported())d.rows.push_back(native_toggle("full_res_world","Full-resolution world",1,"Sharper 3D surfaces, at a GPU cost."));
    if(gfx_gpu_ssao_supported()){
        d.rows.push_back(native_toggle("ssao","Ambient occlusion",1,"Soft shadows where surfaces meet."));
        auto r=native_slider("ssao_strength","Occlusion strength",1,0,2);r.enabled=settings_int("ssao",1)!=0;d.rows.push_back(r);
    }
    d.rows.push_back(info("fullscreen","Fullscreen","Managed by iOS"));
    std::vector<Choice> aa={{"0","Off"},{"1","FXAA"}};if(gfx_gpu_fsr_supported())aa.push_back({"2","FSR 3.1 · experimental"});
    d.rows.push_back(picker("anti_aliasing","Anti-aliasing",gfx_gpu_fsr_supported()&&settings_int("fsr",0)?"2":settings_int("post_aa",1)?"1":"0",aa,[](const std::string&v){settings_set_int("fsr",v=="2");settings_set_int("post_aa",v=="1");settings_save();},"Smooths jagged edges. FSR uses temporal anti-aliasing and may show shimmer on some surfaces."));
    d.rows.push_back(native_slider("sharpen","Sharpening",.35,0,1,"0 is off. Brings back detail lost to scaling and anti-aliasing."));
    d.rows.push_back(native_toggle("frame_gen","Frame generation",0,"Creates intermediate frames for smoother motion, with some additional picture latency."));
    d.rows.push_back(native_int_choice("anisotropy","Texture filtering",16,{{"1","Off"},{"2","2×"},{"4","4×"},{"8","8×"},{"16","16×"}}));
    d.rows.push_back(native_int_choice("shadow_filter","Shadow edges",1,{{"0","Original"},{"1","Soft"},{"2","Softer"}}));sections.push_back(d);
    Section perf{"performance","Performance","Frame rate and on-screen statistics",{}};
    perf.rows.push_back(picker("osd","On-screen stats",std::to_string(metrics_osd_level()),{{"0","Off"},{"1","FPS"},{"2","Full"}},[](const std::string&v){set_osd(atoi(v.c_str()));}));
    unsigned generated=metrics_frame_gen_shown();std::string fps=number(metrics_fps())+" FPS";if(generated)fps+=" · frame generation "+std::to_string(generated);
    perf.rows.push_back(info("fps.live","Frame rate now",fps));sections.push_back(perf);
    Section game{"game","Game","Game-specific options appear only when supported",{}};
    if(game_option("frame_rate"))game.rows.push_back(picker("frame_rate","Frame rate",std::to_string(P.fr),{{"30","30 FPS"},{"60","60 FPS · experimental"}},[](const std::string&v){set_frame_rate(atoi(v.c_str()));},"60 FPS may speed up parts of games timed in fixed 30 FPS steps."));
    std::vector<Choice> languages={{"auto","Automatic (English)"}};for(int i=0;i<game_language_count;i++)if(game_language_allowed(game_languages[i].key))languages.push_back({game_languages[i].key,game_languages[i].label});
    if(languages.size()>1)game.rows.push_back(native_choice("game_language","Language","auto",languages,"Applies the next time the game starts."));
    if(game_option("fov"))game.rows.push_back(slider("fov","Field of view",P.fov,.75,1.5,[](double v){set_fov(v);},"1× is the original view."));
    if(game_option("view_distance"))game.rows.push_back(slider("view_distance","View distance",P.view,1,3,[](double v){set_view(v);}));
    if(game_option("scenery_detail"))game.rows.push_back(slider("scenery_detail","Scenery detail",P.scen,1,8,[](double v){set_scen(v);}));
    if(game_option("character_detail"))game.rows.push_back(slider("character_detail","Character detail",P.chr,1,8,[](double v){set_chr(v);}));
    if(display_pstv_looked())game.rows.push_back(native_int_choice("controller_layout","Controller layout",0,{{"0","Ask at start"},{"1","Standard"},{"2","PS TV"}},"Applies at the next start. PS TV uses the game's own controller-only layout."));
    if(game_option("online")){
        auto r=native_toggle("online","Play online",1,"Applies at the next start. While enabled, Nativ discovers peers on your network and through the public BitTorrent DHT, which lists your IP address. Other players see your online name and IP address, as in other peer-to-peer games.");
        if(net_online_needs()){r.enabled=false;r.help="This copy needs update "+std::string(net_online_needs())+" before online rooms can match.";}game.rows.push_back(r);
        if(net_online()){
            OnlineStatus st={};online_status(&st);std::string status=!st.started?"Starts when the game goes online":st.linked?"Linked with "+std::to_string(st.linked)+(st.linked==1?" other copy":" other copies"):"Looking for other players";
            if(st.started){status+="\n"+std::to_string(st.rooms_heard+st.rooms_mine)+" rooms open";status+=!st.port?"\nYour network only":st.pub[0]?"\nOn the internet as "+std::string(st.pub):"\nReaching the internet";}
            if(st.clash)status+="\nAnother player has your online name; two digits are added at the next start.";game.rows.push_back(info("online.status","Online now",status));
        }
        std::string name=native_setting("online_id","");for(const char*prefix:{"ntv_","nativ_","ativ_"})if(!strncasecmp(name.c_str(),prefix,strlen(prefix))){name.erase(0,strlen(prefix));break;}
        game.rows.push_back(text("online_id","Online name",name,10,[](const std::string&v){if(!std::all_of(v.begin(),v.end(),[](unsigned char c){return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='-'||c=='_';})){native_message="Online name was not saved: use letters, digits, '-' or '_'.";return;}settings_set_str("online_id",v.c_str());settings_save();},"Others see ntv_ followed by this name. Leave empty for an automatic tag. Applies at the next start."));
        if(game_option("private_server"))game.rows.push_back(text("private_server","Private server",native_setting("private_server",""),127,[](const std::string&v){settings_set_str("private_server",v.c_str());settings_save();},"Community server host or host:port. Empty uses the game's own server. Applies at the next start."));
    }
    game.rows.push_back(slider("volume","Volume",P.vol,0,1,[](double v){set_volume(v);}));sections.push_back(game);
    Section controls{"controls","Controls","Input, motion and camera",{}};
    controls.rows.push_back(native_choice("input_mode","Play with","auto",{{"auto","Automatic"},{"pad","Controller"},{"kbm","Keyboard & mouse"}}));
    controls.rows.push_back(native_toggle("mouse_look","Mouse look",1,"Use the mouse to turn the camera and aim."));
    controls.rows.push_back(picker("mouse_aim","Mouse aim",window_raw_look()?"direct":"stick",{{"direct","Direct"},{"stick","Stick"}},[](const std::string&v){window_set_raw_look(v=="direct");}));
    controls.rows.push_back(native_slider("mouse_sens","Mouse sensitivity",1,.1,5));controls.rows.push_back(native_toggle("mouse_invert","Invert vertical look",0));
    const char *bumpers,*triggers;shoulder_names(&bumpers,&triggers);
    controls.rows.push_back(native_choice("shoulder_buttons","L and R buttons","triggers",{{"triggers",std::string("Triggers (")+triggers+")"},{"bumpers",std::string("Bumpers (")+bumpers+")"}},"The other shoulder pair controls the touch cursor or PS TV's L2/R2."));
    controls.rows.push_back(slider("touch_cursor_speed","Touch cursor speed",P.tcs,.25,3,[](double v){set_tcs(v);}));
    controls.rows.push_back(slider("stick_deadzone","Stick deadzone",P.deadzone/100.,0,.5,[](double v){set_deadzone(v*100.);}));
    controls.rows.push_back(toggle("gyro","Gyro",P.gyro,[](bool v){set_gyro(v);},window_gyro_is_phone()?"The phone supplies Vita motion; a controller with sensors takes priority.":window_gyro_present()?"The controller supplies Vita motion.":"No motion sensor is currently available."));
    auto pose=picker("gyro_pose","Controller pose",P.gyro_flat?"flat":"upright",{{"upright","Upright"},{"flat","Flat"}},[](const std::string&v){set_gyro_pose(v=="flat");},"A level controller represents a Vita held upright or flat. Phone orientation is handled automatically.");pose.enabled=!window_gyro_is_phone();controls.rows.push_back(pose);
    controls.rows.push_back(slider("gyro_sens","Gyro sensitivity",P.gyro_sens,.25,3,[](double v){set_gyro_sens(v);}));controls.rows.push_back(button("gyro.recenter","Recenter gyro",[]{motion_recenter();}));
    controls.rows.push_back(native_choice("camera","Rear camera","light",{{"light","A lamp"},{"webcam","Device camera"},{"dark","Darkness"}},"What the Vita's rear camera sees. Some puzzles require a light."));
    if(native_setting("camera","light")=="light")controls.rows.push_back(toggle("camera.lamp","Lamp",camera_light(),[](bool v){camera_light_set(v);}));
    controls.rows.push_back(toggle("bindings.own","Different buttons for this game",window_binds_own(),[](bool v){window_binds_set_own(v);},"Off shares bindings across games. On starts a separate set from the current bindings."));sections.push_back(controls);
    window_set_pad_labeller(pad_input_label);
    Section keys{"keys","Keyboard bindings","Tap a binding, then press a key. Escape cancels. F10 stays reserved for the menu.",{}};
    for(int i=0;i<window_kb_count();i++){auto r=button("bind.key."+std::to_string(i),window_kb_label(i),[i]{g_rebind=i;g_prebind=-1;g_prebind_end=0;},g_rebind==i?"Press a key…":(window_kb_key_name(i)?window_kb_key_name(i):"Unbound"));r.kind="binding";r.enabled=g_rebind<0&&g_prebind<0;keys.rows.push_back(r);}keys.rows.push_back(button("reset.keys","Reset keys to defaults",[]{window_kb_reset();g_rebind=-1;}));sections.push_back(keys);
    Section pad{"pad","Controller bindings","Tap a binding, then press a controller button or trigger. Guide stays reserved for the menu.",{}};
    for(int i=0;i<window_pad_count();i++){auto r=button("bind.pad."+std::to_string(i),pad_action_label(i),[i]{g_prebind=i;g_prebind_end=0;g_rebind=-1;g_bind_note[0]=0;},g_prebind==i?"Press a button…":pad_input_label(window_pad_input(i)));r.kind="binding";r.enabled=g_rebind<0&&g_prebind<0;pad.rows.push_back(r);}pad.rows.push_back(button("reset.pad","Reset controller buttons",[]{window_pad_reset();g_prebind=-1;g_prebind_end=0;g_bind_note[0]=0;}));
    if(g_bind_note[0])pad.rows.push_back(info("bindings.note","Binding updated",g_bind_note));sections.push_back(pad);
    if(g_rebind>=0||g_prebind>=0){Section capture{"capture","Waiting for input","",{}};capture.rows.push_back(button("bindings.cancel","Cancel binding",[]{g_rebind=g_prebind=-1;g_prebind_end=0;}));sections.push_back(capture);}
    Section refs{"reference","Game controls","",{}};for(int i=0;i<window_controls_count();i++){const char *action,*key,*pad;window_controls_row(i,&action,&key,&pad);refs.rows.push_back(info("reference."+std::to_string(i),action,std::string("Keyboard: ")+(key?key:"")+"\nController: "+(pad?pad:"")));}sections.push_back(refs);
    Section help{"help","Help","Shortcuts and about",{}};for(int i=0;i<shortcuts_count();i++){const char *a,*k,*p;shortcuts_row(i,&a,&k,&p);help.rows.push_back(info("shortcut."+std::to_string(i),a,std::string(k)+"\n"+p));}
    const char *title=getenv("RECOMP_TITLE");int ver=SDL_GetVersion();help.rows.push_back(info("about","Project Nativ",std::string(title?title:"Unknown title")+" · SDL "+std::to_string(SDL_VERSIONNUM_MAJOR(ver))+"."+std::to_string(SDL_VERSIONNUM_MINOR(ver))+"."+std::to_string(SDL_VERSIONNUM_MICRO(ver)),"Your Vita game, statically recompiled to native code and running on this device. The native menu pauses the game and edits the same saved settings."));sections.push_back(help);
    return sections;
}
