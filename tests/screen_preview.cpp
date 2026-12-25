// Headless LVGL smoke test. No hardware, pairing credentials or real notifications.
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <lvgl.h>
using std::min;
using std::max;
template<typename T> T constrain(T x,T lo,T hi){return max(lo,min(x,hi));}
struct Preferences {void putBool(const char*,bool){} void putUInt(const char*,unsigned){}};
struct Port {
    void printf(const char*,...) {}
    void println(const char* = "") {}
} Serial;
void *ps_malloc(size_t n){return malloc(n);}
uint32_t millis(){return 700+lv_tick_get();}
int64_t esp_timer_get_time(){return int64_t(millis())*1000;}
uint32_t esp_random(){return 23;}
bool deskHostOnline(){return true;}
bool deskSend(const uint8_t *,size_t){return true;}
extern "C" bool example_lvgl_lock(int){return true;}
extern "C" void example_lvgl_unlock(){}
extern "C" uint16_t lvgl_panel_last_rgb565(unsigned,unsigned){return 0;}
void setCpuFrequencyMhz(unsigned){}
unsigned getCpuFrequencyMhz(){return 80;}
void setUpduty(int){}
constexpr int LCD_PWM_MODE_255=255;
int analogReadMilliVolts(int){return 1382;}
#include "press_toggle.h"
#include "desk_ui.cpp"
namespace board {
#include "screen.inc"
}
static lv_color_t fb[640*172];
static lv_disp_draw_buf_t displayBuffer;
static lv_disp_drv_t driver;
static lv_disp_t *display;
static void flush(lv_disp_drv_t *drv,const lv_area_t*,lv_color_t*){lv_disp_flush_ready(drv);}
void snapshot(const char *name) {
    lv_obj_invalidate(lv_scr_act());
    lv_refr_now(display);
    lv_mem_monitor_t m;
    lv_mem_monitor(&m);
    printf("%s  LVGL free %u bytes, largest block %u\n",name,(unsigned)m.free_size,(unsigned)m.free_biggest_size);
    char file[60];
    snprintf(file,sizeof(file),"%s.rgb",name);
    FILE *out=fopen(file,"wb");
    assert(out && fwrite(fb,sizeof(fb),1,out)==1);
    fclose(out);
    assert(lv_mem_test()==LV_RES_OK);
}
void tap(int x,int y){
    lv_obj_update_layout(lv_scr_act());
    lv_point_t point={lv_coord_t(x),lv_coord_t(y)};
    auto *o=lv_indev_search_obj(lv_scr_act(),&point);
    assert(o);
    lv_event_send(o,LV_EVENT_CLICKED,nullptr);
}
bool hasText(lv_obj_t *obj,const char *value){
    if(lv_obj_check_type(obj,&lv_label_class) && !strcmp(lv_label_get_text(obj),value))return true;
    for(unsigned i=0;i<lv_obj_get_child_cnt(obj);i++)
        if(hasText(lv_obj_get_child(obj,i),value))return true;
    return false;
}
int main(){
    PressToggle stop;
    assert(!stop.update(true,5) && !stop.update(true,800)); // holding start
    assert(!stop.update(false,900) && !stop.update(false,950)); // release
    assert(!stop.update(true,980) && !stop.update(false,999)); // bounce
    assert(!stop.update(true,1070) && stop.update(true,1120)); // second tap
    PressToggle touchStart;
    assert(!touchStart.update(false,0) && !touchStart.update(false,50));
    assert(!touchStart.update(true,500) && touchStart.update(true,555));
    setbuf(stdout,nullptr);
    lv_init();
    lv_disp_draw_buf_init(&displayBuffer,fb,nullptr,640*172);
    lv_disp_drv_init(&driver);
    driver.hor_res=640;driver.ver_res=172;driver.full_refresh=1;
    driver.flush_cb=flush;driver.draw_buf=&displayBuffer;
    display=lv_disp_drv_register(&driver);
    board::ui_init(); board::dialog_init();
    board::last_rx=1;board::primary=84;board::weekly=52;
    board::credit_balance=1234;board::reset_cards=3;
    board::states[0]=1;board::states[1]=0;
    board::update_battery();board::refresh();deskTick(false,true);
    tm when={};when.tm_hour=15;when.tm_min=51;when.tm_mon=11;when.tm_mday=22;when.tm_wday=2;
    deskSetClock(when);
    lv_label_set_text(board::clock_label,"12/22 15:51");
    const uint8_t packet[]={0x15,1,1,2,1,3,7,0,5,1,0,6,5, 1,0,2,0,0,0,0,1,0,0,0,4,1};
    deskReceive(packet,sizeof(packet));deskRefreshPets();
    const uint8_t pref[]={0x10,1,2}, dock[]={0x14,2,0,0,0,0};
    deskReceive(pref,sizeof(pref));deskReceive(dock,sizeof(dock));
    snapshot("home");
    tap(315,20);assert(view==View::Clock);snapshot("day");
    board::enter_standby();snapshot("night");
    assert(lv_obj_get_width(board::battery_fill)==lv_obj_get_width(board::standby_fill));
    assert(lv_obj_get_width(board::standby_fill)==14);
    when.tm_hour=23;when.tm_min=59;deskSetClock(when);redrawFlip(standbyTime,flipFrames);
    snapshot("night2");
    when.tm_hour=0;when.tm_min=0;when.tm_mday++;when.tm_wday++;
    deskSetClock(when);redrawFlip(standbyTime,flipFrames);
    assert(strstr(lv_label_get_text(standbyDate),"23"));
    snapshot("midnight");
    board::wake_screen();when.tm_hour=15;when.tm_min=51;when.tm_mday=22;when.tm_wday=2;
    deskSetClock(when);redrawFlip(standbyTime,flipFrames);
    tap(28,17);assert(view==View::Home);
    tap(41,16);assert(floorIndex==1);snapshot("floor2");
    const uint8_t points[]={0x18,6,2,255,255,0,0,0,0,0,0,0,0,0,244,1,0,255,255,255,255};
    deskReceive(points,sizeof(points));
    tap(63,72);assert(selected==1);snapshot("claude");
    tap(205,15);assert(selected==5 && floorIndex==0);snapshot("pupu");
    tap(205,15);tap(205,15);tap(205,15);tap(205,15);tap(205,15);
    assert(selected==0 && floorIndex==0);snapshot("voice");
    const uint8_t plus[]={0x1a,1}, pro[]={0x1a,2}, invalidPlan[]={0x1a,3};
    board::quota_reset[0]=1798266780;board::quota_reset[1]=1798665360;
    board::refresh();deskReceive(plus,sizeof(plus));
    assert(hasText(seatInfo,"Codex Plus    /    Mac") && hasText(seatInfo,"5 小时") && hasText(seatInfo,"本周"));
    snapshot("codex-plus");
    tap(320,90);
    assert(hasText(seatInfo,"12/26 06:33") && hasText(seatInfo,"12/30 21:16"));
    deskReceive(pro,sizeof(pro));deskReceive(invalidPlan,sizeof(invalidPlan));
    assert(!hasText(seatInfo,"12/26 06:33") && hasText(seatInfo,"12/30 21:16"));
    board::primary=-1;board::quota_reset[0]=0;board::refresh();
    assert(!hasText(seatInfo,"暂无重置时间"));snapshot("codex-pro-reset");
    tap(580,90);
    assert(hasText(seatInfo,"Codex Pro    /    Mac") && hasText(seatInfo,"本周剩余"));
    assert(!hasText(seatInfo,"5 小时") && !hasText(seatInfo,"--") && hasText(seatInfo,"52%"));
    snapshot("codex-pro");
    board::weekly=0;board::refresh();
    assert(hasText(seatInfo,"0%") && !hasText(seatInfo,"5 小时"));
    deskReceive(plus,sizeof(plus));
    assert(hasText(seatInfo,"5 小时") && hasText(seatInfo,"--") && hasText(seatInfo,"0%"));
    board::primary=84;board::weekly=52;board::refresh();
    tap(550,139);assert(board::pet_take_voice_command()==10);
    board::voice_status=1;deskVoiceStatus(1);tap(346,15);assert(selected==0);snapshot("record");
    tap(550,139);assert(board::pet_take_voice_command()==2);
    tap(236,139);assert(board::pet_take_voice_command()==3);board::voice_status=0;deskVoiceStatus(0);
    tap(320,90);assert(expanded);tap(320,90);assert(!expanded);
    for(unsigned i=0;i<11;i++){
        assert(deskVoiceTarget()==int(seatOrder[i]));
        if(seatOrder[i]==2){
            uint8_t quota[]={0x18,2,1,60,33,0,0,0,0,0,0,0,0,255,255,255,255,255,255,255,255};
            deskReceive(quota,sizeof(quota));
            quota[1]=11;quota[3]=27;deskReceive(quota,sizeof(quota));
            tap(320,90);assert(expanded && !secondaryGroup);
            tap(320,90);assert(!expanded && secondaryGroup && usage[11].a==27);
        }
        tap(550,139);assert(board::pet_take_voice_command()==10+int(seatOrder[i]));
        tap(345,15);
    }
    tap(25,19);assert(view==View::Home);
    const uint8_t activity[]={0x16,0,0,1,42,0,0,0,5,0,39,0,0,0};
    const uint8_t commit[]={0x17,2};
    deskReceive(activity,sizeof(activity));deskReceive(commit,sizeof(commit));
    tap(577,128);assert(view==View::Inbox&&!boardList);snapshot("mac");
    tap(381,16);assert(boardList);snapshot("empty");
    Message item;
    item.id=91;item.app=2;item.localTime=1703259812;
    strcpy(item.text,"项目周报");item.titleLength=strlen(item.text);
    strcpy(item.text+item.titleLength+1,"工作记录已整理完成，点击右上角按钮可在电脑上查看。");
    assembly=item;strcpy(assembly.text+item.titleLength,item.body());
    assemblyLength=item.titleLength+strlen(item.body());finishMessage();
    snapshot("board");
    tap(327,101);assert(view==View::Detail && inbox[0].seen && dockBadges[0]==2);snapshot("detail");
    const uint8_t priv[]={0x10,0,2};deskReceive(priv,sizeof(priv));
    assert(!*inbox[0].body() && !*inbox[0].title());
    tap(16,15);assert(view==View::Inbox && boardList);
    tap(19,13);assert(view==View::Home);
    tap(477,14);assert(view==View::Apps);snapshot("apps");
    tap(621,16);assert(!lv_obj_has_flag(board::settings_panel,LV_OBJ_FLAG_HIDDEN));snapshot("prefs");
    auto *sw=lv_obj_get_child(board::settings_panel,3);
    assert(sw && lv_obj_check_type(sw,&lv_switch_class));
    lv_obj_clear_state(sw,LV_STATE_CHECKED);
    lv_event_send(sw,LV_EVENT_VALUE_CHANGED,nullptr);
    assert(!board::auto_standby && lv_obj_has_state(board::timeout_buttons[0],LV_STATE_DISABLED));
    lv_obj_add_state(sw,LV_STATE_CHECKED);
    lv_event_send(sw,LV_EVENT_VALUE_CHANGED,nullptr);
    assert(board::auto_standby && !lv_obj_has_state(board::timeout_buttons[0],LV_STATE_DISABLED));
    tap(246,125);assert(board::screen_timeout==11);
    tap(115,125);assert(board::screen_timeout==10);
    tap(21,16);assert(lv_obj_has_flag(board::settings_panel,LV_OBJ_FLAG_HIDDEN));
    strcpy(board::dialog_buffer,"帮我整理这周的项目进度。");
    board::dialog_target=0;board::render_dialog(1,0);snapshot("confirm");board::dialog_on_disconnect();
    board::dialog_target=8;board::render_dialog(1,8);
    assert(!strcmp(lv_label_get_text(board::dialog_right),"复制并打开"));
    board::dialog_on_disconnect();
    board::dialog_target=5;board::render_dialog(1,5);snapshot("reply");board::dialog_on_disconnect();
    assert(!strcmp(lv_label_get_text(board::dialog_pet_name),"pupu"));
    strcpy(board::dialog_buffer,"PAGE 1/1\nP|任务已接收");
    board::render_dialog(2,5);
    assert(lv_obj_has_flag(lv_obj_get_parent(board::dialog_right),LV_OBJ_FLAG_HIDDEN));
    uint8_t tile[65]={14,255,255,255,255};
    board::setTile(75,0,tile);
    lv_font_glyph_dsc_t glyph={};
    assert(lv_font_get_glyph_dsc(&board::replyFont,&glyph,0xe000,0) && glyph.adv_w==14);
    assert(lv_font_get_glyph_bitmap(glyph.resolved_font,0xe000)[0]==255);
    strcpy(board::dialog_buffer,"CHAT 1/1\nP|听到啦~ (^_^) ");
    if(FILE *tiles=fopen("tiles.bin","rb")){
        unsigned index=0;
        while(fread(tile,1,65,tiles)==65)board::setTile(75,index++,tile);
        fclose(tiles);
        FILE *msg=fopen("tiles.txt","rb");assert(msg);
        char *body=strchr(board::dialog_buffer,'|')+1;
        size_t n=fread(body,1,500,msg);body[n]=0;fclose(msg);
    }
    board::render_dialog(2,5);
    assert(!lv_obj_has_flag(lv_obj_get_parent(board::dialog_right),LV_OBJ_FLAG_HIDDEN));
    snapshot("pupu-chat");board::dialog_on_disconnect();
    for(int i=0;i<12;i++){inbox[i]=item;inbox[i].id=i+101;}
    inboxCount=12;boardList=true;
    for(int i=0;i<35;i++){
        show(View::Home);show(View::Agent);show(View::Apps);show(View::Inbox);
        assert(lv_mem_test()==LV_RES_OK);
    }
    snapshot("full");
    lv_obj_scroll_to_y(inboxList,96,LV_ANIM_OFF);
    lv_obj_update_layout(inboxList);
    assert(lv_obj_get_scroll_y(inboxList)>0);
    for(unsigned i=0;i<12;i++){
        inbox[i].titleLength=0;
        memset(inbox[i].text+1,'W',textCapacity);
        inbox[i].text[0]=inbox[i].text[textCapacity+1]=0;
    }
    show(View::Inbox);
    memset(board::dialog_buffer,'A',3000);
    board::dialog_buffer[3000]=0;
    board::render_dialog(2,1);
    snapshot("longReply");
    board::dialog_on_disconnect();
    lv_mem_monitor_t memory;
    lv_mem_monitor(&memory);
    assert(memory.free_size>4096);
    return 0;
}
