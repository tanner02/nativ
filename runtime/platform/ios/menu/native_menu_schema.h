#pragma once
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <functional>
#include <locale>
#include <sstream>
#include <string>
#include <vector>
namespace native_menu {
inline std::string quote(const std::string &text) {
    std::string out="\""; const char *hex="0123456789abcdef";
    for (unsigned char c:text) {
        if(c=='"'||c=='\\'){out+='\\';out+=(char)c;}
        else if(c<32){out+="\\u00";out+=hex[c>>4];out+=hex[c&15];}
        else out+=(char)c;
    }
    return out+'"';
}
inline std::string number(double v) { std::ostringstream s;s.imbue(std::locale::classic());s.precision(8);s<<(std::isfinite(v)?v:0);return s.str(); }
inline bool read_number(const std::string &text,double &value) {
    std::istringstream input(text);input.imbue(std::locale::classic());input>>std::noskipws>>value;
    return !text.empty() && input && input.peek()==std::char_traits<char>::eof() && std::isfinite(value);
}
struct Choice { std::string value,title; };
struct Row {
    std::string key,title,kind,value,help;
    std::vector<Choice> choices;
    double minimum=0,maximum=1,step=0;
    int limit=128;
    bool enabled=true;
    std::function<void(const std::string&)> write;
    bool apply(const std::string &text) const {
        if(!enabled||!write)return false;
        if(kind=="picker" && std::none_of(choices.begin(),choices.end(),[&](const Choice &c){return c.value==text;}))return false;
        if(kind=="toggle" && text!="0" && text!="1")return false;
        if(kind=="slider"){
            double n;
            if(!read_number(text,n)||n<minimum||n>maximum)return false;
        }
        if(kind=="text" && (text.size()>(size_t)limit || text.find_first_of("\r\n")!=std::string::npos))return false;
        write(text);return true;
    }
    std::string json() const {
        std::string s="{\"key\":"+quote(key)+",\"title\":"+quote(title)+",\"kind\":"+quote(kind)+",\"value\":"+quote(value)+",\"help\":"+quote(help);
        s+=",\"enabled\":"+std::string(enabled?"true":"false")+",\"minimum\":"+number(minimum)+",\"maximum\":"+number(maximum)+",\"step\":"+number(step)+",\"limit\":"+std::to_string(limit)+",\"choices\":[";
        for(size_t i=0;i<choices.size();i++){if(i)s+=',';s+="{\"value\":"+quote(choices[i].value)+",\"title\":"+quote(choices[i].title)+"}";}
        return s+"]}";
    }
};
struct Section {
    std::string id,title,footer;
    std::vector<Row> rows;
    std::string json() const {
        std::string s="{\"id\":"+quote(id)+",\"title\":"+quote(title)+",\"footer\":"+quote(footer)+",\"rows\":[";
        for(size_t i=0;i<rows.size();i++){if(i)s+=',';s+=rows[i].json();}return s+"]}";
    }
};
inline Row info(std::string key,std::string title,std::string value,std::string help="") {Row r;r.key=key;r.title=title;r.value=value;r.help=help;r.kind="info";return r;}
inline Row toggle(std::string key,std::string title,bool value,std::function<void(bool)> write,std::string help="") {
    Row r=info(key,title,value?"1":"0",help);r.kind="toggle";r.write=[write](const std::string &s){write(s=="1");};return r;
}
inline Row slider(std::string key,std::string title,double value,double low,double high,std::function<void(double)> write,std::string help="") {
    Row r=info(key,title,number(value),help);r.kind="slider";r.minimum=low;r.maximum=high;r.write=[write](const std::string &s){double n;if(read_number(s,n))write(n);};return r;
}
inline Row picker(std::string key,std::string title,std::string value,std::vector<Choice> choices,std::function<void(const std::string&)> write,std::string help="") {
    Row r=info(key,title,value,help);r.kind="picker";r.choices=choices;r.write=write;return r;
}
inline Row button(std::string key,std::string title,std::function<void()> write,std::string value="") {
    Row r=info(key,title,value);r.kind="button";r.write=[write](const std::string&){write();};return r;
}
inline Row text(std::string key,std::string title,std::string value,int limit,std::function<void(const std::string&)> write,std::string help="") {
    Row r=info(key,title,value,help);r.kind="text";r.limit=limit;r.write=write;return r;
}
inline std::string snapshot(const std::vector<Section>&sections,const std::string&game,const std::string&capture,const std::string&message) {
    std::string s="{\"version\":2,\"game\":"+quote(game)+",\"capturing\":"+quote(capture)+",\"message\":"+quote(message)+",\"sections\":[";
    for(size_t i=0;i<sections.size();i++){if(i)s+=',';s+=sections[i].json();}return s+"]}";
}
}
