#include "desk_ui.h"
#include "lvgl_port.h"
#include "office_art.h"
#include "office_scenes.h"
#include "desk_app_icons.h"
#include "desk_transport.h"

#include <Arduino.h>
#include <esp_random.h>
#include <string.h>

extern "C" const lv_font_t pet_text_font;
extern "C" const lv_font_t pet_font;

namespace {
constexpr int width = 640, height = 172;
constexpr uint32_t background = 0x183535, ink = 0xfff6d8, secondary = 0xbed9c8;
constexpr uint32_t border = 0x302937, mint = 0x8ce5c2, amber = 0xffcb77;
constexpr uint32_t tile = 0x204546, pen = 0x273b39, pencil = 0x745638;
constexpr uint32_t accent = 0x146650, caramel = 0xefaa54;
constexpr uint32_t stateColors[] = {0xf4d897,0x89e3c2,0xffbe58,0xbee985,0xff937b,
                                    0xd3d9d9,0xe2d8ed,0x94dbe8,0xffdaa0};
constexpr unsigned inboxCapacity = 12, textCapacity = 480;
constexpr uint32_t peekDuration = 6000, launchTimeout = 8000;
constexpr const char *appNames[] = {"微信", "钉钉", "飞书", "协作", "邮件", "编程"};
constexpr const char *weekdays[] = {"星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六"};

// One-bit masks for the clock and app shortcuts.
constexpr uint8_t digits[][7] = {
    {14, 17, 19, 21, 25, 17, 14}, {4, 12, 4, 4, 4, 4, 14},
    {14, 17, 1, 2, 4, 8, 31}, {30, 1, 1, 14, 1, 1, 30},
    {2, 6, 10, 18, 31, 2, 2}, {31, 16, 16, 30, 1, 1, 30},
    {14, 16, 16, 30, 17, 17, 14}, {31, 1, 2, 4, 8, 8, 8},
    {14, 17, 17, 14, 17, 17, 14}, {14, 17, 17, 15, 1, 1, 14},
};
constexpr uint8_t icons[][8] = {
    {0xff, 0xc3, 0xa5, 0x99, 0x81, 0x81, 0xff, 0x00}, // Inbox
    {0x00, 0x66, 0x66, 0x00, 0x66, 0x66, 0x00, 0x00}, // Apps
};
constexpr uint32_t iconColors[] = {mint, mint};

enum class View { Home, Inbox, Detail, Apps, Agent, Clock };
enum Action { Back, Inbox, Apps, Latest, Record, CancelVoice, LaunchDetail, Capture, Preview, Floor, ClockPage, Prev, Next, MacList, BoardList, Meter };
enum class Launch { None, Waiting, Opened, Offline, Unavailable, Failed, TimedOut };

struct Message {
    uint32_t id = 0;
    uint32_t localTime = 0;
    uint8_t app = 0;
    uint8_t titleLength = 0;
    bool seen = false;
    char text[textCapacity + 2] = {};

    const char *title() const { return text; }
    const char *body() const { return text + titleLength + 1; }
    void clearText() { titleLength = 0; memset(text, 0, sizeof(text)); }
};

DeskAiSelection selectAssistant;
lv_obj_t *deskPage, *deskHeader, *deskBody, *deskTime, *standbyTime, *standbyDate, *deskDate, *rail;
lv_obj_t *captureLabel, *previewLabel, *previewButton, *feedback;
lv_obj_t *inboxList, *headerTime;
bool boardList = false;
const uint16_t *mainBackdrop = nullptr;

// Keep one decompressed bitmap in PSRAM. LVGL draws it below the live controls.
void drawBackdrop(lv_event_t *event) {
    const uint16_t *source = mainBackdrop;
    switch (DeskScene(uintptr_t(lv_event_get_user_data(event)))) {
        case DeskScene::Main: break;
        case DeskScene::Standby: source = OfficeScene::night; break;
        case DeskScene::Settings: source = OfficeScene::preferences; break;
        case DeskScene::Voice: source = OfficeScene::voice; break;
        case DeskScene::Reply: source = OfficeScene::reply; break;
    }
    if (!source) return;
    static const uint16_t *last = nullptr;
    static uint16_t *bitmap = (uint16_t *)ps_malloc(2 * width * height);
    static lv_img_dsc_t image{};
    if (!bitmap) return;
    if (source != last) {
        const uint16_t *palette = source + 1;
        auto *out = bitmap;
        const auto *end = bitmap + width * height;
        for (const uint16_t *run = palette + source[0]; *run; ++run) {
            if ((*run & 255) >= source[0] || (*run >> 8) > end - out) return;
            uint16_t value = palette[*run & 255];
            for (int count = *run >> 8; count > 0; --count) *out++ = value;
        }
        if (out != end) return;
        image.header.cf = LV_IMG_CF_TRUE_COLOR;
        image.header.w = width;
        image.header.h = height;
        image.data_size = 2 * width * height;
        image.data = (const uint8_t*)bitmap;
        last = source;
    }
    lv_area_t box;
    lv_obj_get_coords(lv_event_get_target(event), &box);
    lv_draw_img_dsc_t style;
    lv_draw_img_dsc_init(&style);
    lv_draw_img(lv_event_get_draw_ctx(event), &style, &box, &image);
}
lv_obj_t *appBadges[5], *appBadgeLabels[5];
uint8_t dockBadges[5];
View view = View::Home;
bool modal = false, hostOnline = false, previewEnabled = false;
uint8_t captureState = 0;
char clockText[] = "--:--";
char dateText[40] = "--/--";
Message inbox[inboxCapacity];
Message assembly;
uint16_t assemblyLength, assemblyReceived;
unsigned inboxCount;
uint32_t peekUntil, detailId, peekId, launchId, launchUntil;
unsigned launchSlot;
Launch launchState = Launch::None;

uint32_t read32(const uint8_t *p) {
    return uint32_t(p[0]) | uint32_t(p[1]) << 8 | uint32_t(p[2]) << 16 | uint32_t(p[3]) << 24;
}

uint16_t read16(const uint8_t *p) { return uint16_t(p[0]) | uint16_t(p[1]) << 8; }

void setVisible(lv_obj_t *obj, bool visible) {
    if (visible) lv_obj_clear_flag(obj, LV_OBJ_FLAG_HIDDEN);
    else lv_obj_add_flag(obj, LV_OBJ_FLAG_HIDDEN);
}

lv_obj_t *block(lv_obj_t *parent, int x, int y, int w, int h) {
    lv_obj_t *obj = lv_obj_create(parent);
    lv_obj_remove_style_all(obj);
    lv_obj_set_pos(obj, x, y);
    lv_obj_set_size(obj, w, h);
    lv_obj_clear_flag(obj, LV_OBJ_FLAG_SCROLLABLE | LV_OBJ_FLAG_CLICKABLE);
    return obj;
}

void colorBlock(lv_obj_t *obj, uint32_t color, uint32_t outline = 0, int radius = 0) {
    lv_obj_set_style_bg_color(obj, lv_color_hex(color), 0);
    lv_obj_set_style_bg_opa(obj, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(obj, radius, 0);
    lv_obj_set_style_border_width(obj, outline ? 1 : 0, 0);
    if (outline) lv_obj_set_style_border_color(obj, lv_color_hex(outline), 0);
}

lv_obj_t *text(lv_obj_t *parent, int x, int y, const char *value, uint32_t color = ink) {
    lv_obj_t *obj = lv_label_create(parent);
    lv_obj_set_pos(obj, x, y);
    lv_obj_set_style_text_font(obj, &pet_text_font, 0);
    lv_obj_set_style_text_color(obj, lv_color_hex(color), 0);
    lv_label_set_text(obj, value);
    return obj;
}

void dots(lv_obj_t *obj, int w, int h = 20) {
    lv_obj_set_size(obj, w, h);
    lv_obj_update_layout(obj);
    lv_label_set_long_mode(obj, LV_LABEL_LONG_DOT);
}

void navigate(lv_event_t *);
void settingsAction(lv_event_t *);

lv_obj_t *button(lv_obj_t *parent, int x, int y, int w, int h, intptr_t action,
                 uint32_t color = tile, lv_event_cb_t callback = navigate) {
    lv_obj_t *obj = block(parent, x, y, w, h);
    if (color) colorBlock(obj, color, border, 3);
    lv_obj_add_flag(obj, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_bg_color(obj, lv_color_hex(color==tile ? 0x347464 : 0xe9ad61), LV_STATE_PRESSED);
    if (!color) lv_obj_set_style_bg_opa(obj, LV_OPA_20, LV_STATE_PRESSED);
    lv_obj_add_event_cb(obj, callback, LV_EVENT_CLICKED, reinterpret_cast<void *>(action));
    return obj;
}

void pixels(lv_event_t *event) {
    lv_obj_t *obj = lv_event_get_target(event);
    unsigned spec = reinterpret_cast<uintptr_t>(lv_event_get_user_data(event));
    int scale = spec & 0xff;
    unsigned icon = (spec >> 8) & 0xff;
    lv_area_t bounds;
    lv_obj_get_coords(obj, &bounds);
    lv_draw_ctx_t *ctx = lv_event_get_draw_ctx(event);
    lv_draw_rect_dsc_t style;
    lv_draw_rect_dsc_init(&style);
    style.bg_color = lv_color_hex(iconColors[icon]);
    for (int y = 0; y < 8; ++y) {
        for (int x = 0; x < 8; ++x) {
            if (!(icons[icon][y] & (0x80 >> x))) continue;
            const int left = bounds.x1 + x * scale, top = bounds.y1 + y * scale;
            lv_area_t area = {lv_coord_t(left), lv_coord_t(top), lv_coord_t(left + scale - 1), lv_coord_t(top + scale - 1)};
            lv_draw_rect(ctx, &style, &area);
        }
    }
}

void drawIcon(lv_obj_t *parent, int x, int y, unsigned icon, int scale) {
    if (icon < 6) {
        lv_obj_t *img = lv_img_create(parent);
        lv_img_set_src(img, (scale == 2 ? deskAppIcons16 : deskAppIcons32)[icon]);
        lv_obj_set_pos(img, x, y);
        return;
    }
    lv_obj_t *obj = block(parent, x, y, scale * 8, scale * 8);
    lv_obj_add_event_cb(obj, pixels, LV_EVENT_DRAW_MAIN_END,
                        reinterpret_cast<void *>(((icon - 6) << 8) | scale));
}

struct ClockLayout {
    int cellWidth;
    int cellHeight;
    int digitGap;
    int colonWidth;
    int colonInset;

    constexpr int width() const { return cellWidth * 20 + digitGap * 3 + colonWidth; }
    constexpr int height() const { return cellHeight * 7; }
};

constexpr ClockLayout homeClock{3,3,4,8,0}, headerClock{2,2,3,5,0};


void drawClock(lv_event_t *event) {
    auto *obj = lv_event_get_target(event);
    const ClockLayout &layout = obj==headerTime ? headerClock : homeClock;
    lv_area_t bounds;
    lv_obj_get_coords(obj, &bounds);
    lv_draw_ctx_t *ctx = lv_event_get_draw_ctx(event);
    lv_draw_rect_dsc_t style;
    lv_draw_rect_dsc_init(&style);
    int cursor = bounds.x1;
    auto pixel = [&](int x, int y) {
        lv_area_t area = {lv_coord_t(x), lv_coord_t(y), lv_coord_t(x + layout.cellWidth - 1), lv_coord_t(y + layout.cellHeight - 1)};
        lv_draw_rect(ctx, &style, &area);
    };
    for (const char *p = clockText; *p; ++p) {
        if (*p == ':') {
            style.bg_color = lv_color_hex(mint);
            pixel(cursor + layout.colonInset, bounds.y1 + layout.cellHeight * 2);
            pixel(cursor + layout.colonInset, bounds.y1 + layout.cellHeight * 4);
            cursor += layout.colonWidth;
            continue;
        }
        style.bg_color = lv_color_hex(ink);
        for (int y = 0; y < 7; ++y) {
            uint8_t mask = *p == '-' ? (y == 3 ? 14 : 0) : digits[*p - '0'][y];
            for (int x = 0; x < 5; ++x) {
                if (mask & (16 >> x)) pixel(cursor + x * layout.cellWidth, bounds.y1 + y * layout.cellHeight);
            }
        }
        cursor += 5 * layout.cellWidth + layout.digitGap;
    }
}

// Broad 8 x 11 numerals, drawn in whole pixels at two sizes. Both clocks
// share the same split-flap mechanism and advance only when the minute changes.
constexpr uint8_t figures[][11] = {
    {60,126,231,195,195,195,195,195,231,126,60},
    {24,56,120,120,24,24,24,24,24,126,126},
    {126,255,195,3,7,30,60,112,224,255,255},
    {126,255,195,3,14,60,14,3,195,255,126},
    {6,14,30,54,102,198,255,255,6,6,6},
    {255,255,192,192,252,254,7,3,195,255,126},
    {62,126,224,192,252,254,199,195,231,126,60},
    {255,255,3,6,14,28,56,48,48,48,48},
    {60,126,231,195,102,60,102,195,231,126,60},
    {60,126,231,195,227,127,63,3,7,126,124},
    {0,0,0,0,0,126,126,0,0,0,0}
};
constexpr int flipColumns[] = {109,208,340,439};
constexpr uint8_t timeOffsets[] = {0,1,3,4};
constexpr int flipFrames = 4;
char previousTime[sizeof(clockText)] = "--:--";
int flipFrame = flipFrames;

void drawFlipDigit(lv_draw_ctx_t *ctx, int left, int top, int h, char digit, int from, int to) {
    const int u = h>100 ? 8 : 7, v = h>100 ? 9 : 6;
    const auto *rows = figures[digit=='-' ? 10 : digit-'0'];
    lv_draw_rect_dsc_t brush;
    lv_draw_rect_dsc_init(&brush);
    for (int shade=1; shade>=0; --shade) {
        for (int j=0;j<11;++j) {
            int y=top+(h-11*v)/2-1+j*v+shade*3;
            if (y>to || y+v<=from) continue;
            brush.bg_color=lv_color_hex(shade?0x0d202b:j<6?0xfff8da:0xffe4a6);
            for (int k=0;k<8;) {
                if (!(rows[j]&(128>>k))) { ++k;continue; }
                int x=left+46-4*u+k*u;
                do { ++k; } while(k<8 && (rows[j]&(128>>k)));
                lv_area_t a={lv_coord_t(x),lv_coord_t(y<from?from:y),
                    lv_coord_t(left+45-4*u+k*u),lv_coord_t(y+v-1>to?to:y+v-1)};
                lv_draw_rect(ctx,&brush,&a);
            }
        }
    }
}

void drawFlipClock(lv_event_t *e) {
    lv_area_t bounds;
    lv_obj_get_coords(lv_event_get_target(e),&bounds);
    auto *ctx=lv_event_get_draw_ctx(e);
    const int h=lv_area_get_height(&bounds);
    lv_draw_rect_dsc_t seam;
    lv_draw_rect_dsc_init(&seam);
    seam.bg_color=lv_color_hex(0x0f242c);
    for (int i=0;i<4;i++) {
        const int x=flipColumns[i], y=bounds.y1, mid=y+h/2;
        const char current=clockText[timeOffsets[i]], old=previousTime[timeOffsets[i]];
        const int edge=old==current ? y+h : y + h*flipFrame/flipFrames;
        if(edge>y)drawFlipDigit(ctx,x,y,h,current,y,edge-1);
        if(edge<y+h)drawFlipDigit(ctx,x,y,h,old,edge,y+h-1);
        lv_area_t a={lv_coord_t(x+4),lv_coord_t(mid),lv_coord_t(x+87),lv_coord_t(mid+1)};
        lv_draw_rect(ctx,&seam,&a);
    }
}

void redrawFlip(void *obj, int32_t value) {
    flipFrame = value;
    if(view==View::Clock && deskTime) lv_obj_invalidate(deskTime);
    lv_obj_invalidate(static_cast<lv_obj_t *>(obj));
}

Message *findMessage(uint32_t id) {
    for (unsigned i = 0; i < inboxCount; ++i) {
        if (inbox[i].id == id) return &inbox[i];
    }
    return nullptr;
}

void messageTime(const Message &message, char *result, size_t capacity, bool includeDate) {
    struct tm local;
    time_t ts = message.localTime;
    if (ts && gmtime_r(&ts, &local)) {
        strftime(result, capacity, includeDate ? "%m/%d %H:%M" : "%H:%M", &local);
    } else {
        snprintf(result, capacity, "--:--");
    }
}

const char *summary(const Message &message) {
    if (*message.title()) return message.title();
    if (*message.body()) return message.body();
    return "有新消息";
}

bool hasDockBadges() {
    for (uint8_t badge : dockBadges) if (badge) return true;
    return false;
}

void badgeText(uint8_t value, char *result, size_t capacity) {
    if (value == 255) result[0] = 0;
    else if (value == 100) snprintf(result, capacity, "99+");
    else snprintf(result, capacity, "%u", unsigned(value));
}

constexpr unsigned seats=11;
constexpr uint8_t seatOrder[seats]={0,2,6,3,4,5,1,7,8,9,10};
unsigned seatPosition(unsigned id) {
    for (unsigned slot=0;slot<seats;++slot) if (seatOrder[slot]==id) return slot;
    return 0;
}
constexpr const char *names[] = {"Codex","Claude Code","Antigravity","Mini Harness","Hermes / FC","pupu",
                                  "WorkBuddy","Gemini","Kimi","QwenWorkCN","DoubaoWork"};
constexpr const char *statusNames[] = {"空闲","工作中","待确认","已完成","异常","离线","状态未知","在线","待接入"};
uint8_t floorIndex, selected, states[seats]={6,6,6,6,6,6,6,6,6,6,6}, loads[seats], workers;
bool cloud, roomDirty=true;
uint32_t officeReceived;
struct OfficeEvent { uint8_t seat, state; uint32_t stamp; };
OfficeEvent officeEvents[12];
uint8_t officeEventCount=0;
bool officeEventsChanged=false;
lv_obj_t *roomImage, *alert, *statusDot, *seatInfo;
uint16_t *pixels565;
lv_img_dsc_t roomBitmap{};

void faceDraw(lv_event_t *e) {
    unsigned face = uintptr_t(lv_event_get_user_data(e));
    const uint16_t *map=OfficeArt::faces[face];
    lv_area_t box;
    lv_obj_get_coords(lv_event_get_target(e), &box);
    lv_draw_rect_dsc_t style;
    lv_draw_rect_dsc_init(&style);
    for (int i=0; i<440; ++i) {
        if (map[i]==0x07e0) continue;
        style.bg_color.full=map[i];
        int x=box.x1+i%20*4, y=box.y1+i/20*4;
        lv_area_t a={lv_coord_t(x),lv_coord_t(y),lv_coord_t(x+3),lv_coord_t(y+3)};
        lv_draw_rect(lv_event_get_draw_ctx(e),&style,&a);
    }
}

void addFace(lv_obj_t *parent, int x, int y, unsigned agent, unsigned state) {
    lv_obj_t *obj=block(parent,x,y,80,88);
    uintptr_t face=agent*8+(state<8?state:6);
    lv_obj_add_event_cb(obj,faceDraw,LV_EVENT_DRAW_MAIN_END,reinterpret_cast<void*>(face));
}

void paintOffice() {
    if (!roomImage || !pixels565) return;
    static uint32_t lastStep=0;
    const uint32_t step=millis()/500;
    bool warning=false, moving=false;
    for (unsigned i=0;i<seats;i++) {
        if(seatPosition(i)/6==floorIndex) moving|=states[i]==1||states[i]==2||states[i]==3;
        else warning|=states[i]==2||states[i]==4;
    }
    if(!roomDirty && (!moving || step==lastStep)) return;
    lastStep=step;
    roomDirty=false;
    setVisible(alert,warning);
    colorBlock(statusDot,cloud?0x7de4b7:0xe59757,0,4);
    memcpy(pixels565, floorIndex?OfficeArt::floor1:OfficeArt::floor0, 2*width*height);
    for(unsigned slot=floorIndex*6;slot<seats && slot/6==floorIndex;slot++){
        const unsigned i=seatOrder[slot];
        unsigned s=states[i]<8?states[i]:6;
        uint16_t *dst=pixels565+(slot%6<3?42:105)*width;
        const unsigned phase=(s==1||s==2||s==3)?step%2:0;
        for(const uint16_t *patch=OfficeArt::frames[i*16+s*2+phase];patch[1];patch+=3)
            for(int n=0;n<patch[1];++n) dst[patch[0]+n]=patch[2];
    }
    lv_obj_invalidate(roomImage);
}

void updateRail() {
    if(!rail) return;
    lv_obj_clean(rail);
    button(rail,0,0,131,128,Inbox,0);
    unsigned unread=0;
    for(unsigned i=0;i<inboxCount;i++) unread+=!inbox[i].seen;
    if(unread) {
        char n[6];snprintf(n,sizeof(n),"%u",unread);
        auto *pill=block(rail,91,25,31,25);
        colorBlock(pill,0xcd4033,0x382e32,8);
        lv_obj_center(text(pill,0,0,n));
    }

    if(const Message *m=findMessage(peekId)){
        auto *peek=button(rail,1,0,128,39,Latest,0x213b38);
        drawIcon(peek,10,11,6,2);
        text(peek,34,11,appNames[m->app],mint);
        text(peek,95,11," >",amber);
    }
}

void home() {
    if(!pixels565) pixels565=(uint16_t*)ps_malloc(2*width*height);
    if(pixels565) {
        roomBitmap.header.cf=LV_IMG_CF_TRUE_COLOR;
        roomBitmap.header.w=width;
        roomBitmap.header.h=height;
        roomBitmap.data_size=2*width*height;
        roomBitmap.data=(const uint8_t*)pixels565;
        roomImage=lv_img_create(deskBody);
        lv_img_set_src(roomImage,&roomBitmap);
        lv_obj_clear_flag(roomImage,LV_OBJ_FLAG_CLICKABLE);
    } else {
        text(deskBody,25,55,"显示内存不足",amber);
    }
    alert=block(deskBody,54,1,20,20);
    colorBlock(alert,0xe27c36,0x352a36,5);
    lv_obj_center(text(alert,0,0,"!"));
    statusDot=block(deskBody,454,15,7,7);
    deskTime=block(deskBody,280,12,80,21);
    lv_obj_add_event_cb(deskTime,drawClock,LV_EVENT_DRAW_MAIN_END,nullptr);
    button(deskBody,0,0,90,44,Floor,0);
    button(deskBody,259,0,122,44,ClockPage,0);
    button(deskBody,459,0,44,44,Apps,0);
    for(unsigned k=0;k<6;++k){
        unsigned slot=floorIndex*6+k;
        if(slot<seats)button(deskBody,15+k%3*159,44+k/3*63,154,62,64+seatOrder[slot],0);
    }
    rail=block(deskBody,509,44,131,128);
    roomDirty=true;
    paintOffice();
    updateRail();
}

lv_obj_t *centered(lv_obj_t *parent,int x,int y,int w,const char *value,uint32_t color=ink) {
    lv_obj_t *o=text(parent,x,y,value,color);
    lv_obj_set_width(o,w);
    lv_obj_set_style_text_align(o,LV_TEXT_ALIGN_CENTER,0);
    return o;
}

struct Usage {
    unsigned kind;
    int a,b;
    uint32_t reset[2],balance,cards,seen;
};
Usage usage[seats+1]={};
enum class CodexPlan : uint8_t { Unknown, Plus, Pro };
CodexPlan codexPlan=CodexPlan::Unknown;
bool codexWeeklyOnly(){
    return codexPlan==CodexPlan::Pro ||
           (codexPlan==CodexPlan::Unknown && usage[0].a<0 && usage[0].b>=0);
}
bool secondaryGroup=false;
bool expanded=false;
int recording=0;
uint32_t recordStart=0;
lv_obj_t *voiceTimer=nullptr;

void renderAgent();
void setUsage(unsigned i,unsigned kind,int a,int b,uint32_t r1,uint32_t r2,uint32_t balance,uint32_t cards){
    Usage &v=usage[i];
    bool change=v.kind!=kind || v.a!=a || v.b!=b || v.reset[0]!=r1 || v.reset[1]!=r2 ||
                v.balance!=balance || v.cards!=cards;
    v={kind,a,b,{r1,r2},balance,cards,millis()};
    if(change && seatInfo && (i==selected || (i==11 && selected==2)) && !recording)renderAgent();
}

void renderAgent() {
    lv_obj_clean(seatInfo);
    voiceTimer=nullptr;
    const unsigned state=states[selected];
    char line[112]={};
    addFace(seatInfo,51,48,selected,state);
    snprintf(line,sizeof(line),"%uF   /   %02u",1+seatPosition(selected)/6,1+seatPosition(selected)%6);
    centered(seatInfo,40,146,99,line,ink);
    auto *card=block(seatInfo,182,40,450,126);
    colorBlock(card,0xfff5d7,0x854a2d,6);
    const char *src=selected==4?"Linux":selected==5?"Windows / WSL":"Mac";
    const char *plan="";
    if(selected==0 && codexPlan==CodexPlan::Pro)plan=" Pro";
    if(selected==0 && codexPlan==CodexPlan::Plus)plan=" Plus";
    snprintf(line,sizeof(line),"%s%s    /    %s",names[selected],plan,src);
    text(card,14,9,line,pen);
    auto *tag=block(card,345,6,90,25);
    colorBlock(tag,recording?amber:stateColors[state],0,3);
    lv_obj_center(text(tag,0,0,recording==1?"录音中":recording==2?"传输中":recording==3?"识别中":recording?"未连接":statusNames[state],pen));
    if(recording){
        if(recording==1){
            voiceTimer=text(card,14,47,"00:00 / 00:30",accent);
            text(card,169,47,"再按一次结束录音",pencil);
            auto *cancel=button(card,12,80,109,37,CancelVoice);
            lv_obj_center(text(cancel,0,0,"取消",ink));
            auto *stop=button(card,301,80,135,37,Record,0xa13f37);
            lv_obj_center(text(stop,0,0,"结束录音",ink));
        }else text(card,15,56,recording==4?"语音不可用，请检查蓝牙或重试":"正在处理语音，请稍候",pencil);
        return;
    }
    auto *prev=button(seatInfo,154,2,126,30,Prev);
    auto *next=button(seatInfo,291,2,126,30,Next);
    lv_obj_center(text(prev,0,0,"<  上一位"));
    lv_obj_center(text(next,0,0,"下一位  >"));
    auto &q=usage[selected==2 && secondaryGroup?11:selected];
    line[0]=0;
    if(q.kind==1 || q.kind==3 || q.kind==4){
        const bool weeklyOnly=selected==0 && codexWeeklyOnly();
        const int barWidth=weeklyOnly?418:186;
        for(int i=weeklyOnly?1:0;i<2;i++){
            int n=i?q.b:q.a,x=weeklyOnly?14:14+i*212;
            if(expanded){
                time_t stamp=q.reset[i];struct tm date;
                strcpy(line,"暂无重置时间");
                if(stamp && gmtime_r(&stamp,&date))strftime(line,sizeof(line),"%m/%d %H:%M",&date);
                auto *reset=text(card,x,45,line,accent);
                if(weeklyOnly){
                    text(card,x,45,"本周重置",pencil);
                    lv_obj_align(reset,LV_ALIGN_TOP_RIGHT,-16,45);
                }
            }else{
                const char *title=q.kind==3?(i?"Flash":"Pro"):q.kind==4?(i?"本周":"当前周期"):(i?"本周":"5 小时");
                text(card,x,37,weeklyOnly?"本周剩余":title,pencil);
                if(n<0)strcpy(line,"--");else snprintf(line,sizeof(line),"%d%%",n);
                auto *percent=text(card,x+128,37,line,pen);
                if(weeklyOnly)lv_obj_align(percent,LV_ALIGN_TOP_RIGHT,-16,37);
                colorBlock(block(card,x,63,barWidth,6),0xe2d4af);
                if(n>0)colorBlock(block(card,x,63,barWidth*n/100,6),n<=20?0xc14836:n<=50?0xeaa03b:accent);
            }
        }
        button(card,6,33,435,44,Meter,0);
        strcpy(line,expanded?"重置时间  /  点击返回":"剩余额度  /  点击查看重置时间");
        if(q.kind==3 || q.kind==4)strcpy(line,"账户剩余额度");
        if(selected==2)snprintf(line,sizeof(line),"%s  /  %s",secondaryGroup?"Claude + GPT":"Gemini",expanded?"重置时间":"剩余额度");
        if(selected==0 && !expanded){
            char money[24]="--",cards[18]="--";
            if(q.balance==UINT32_MAX-1)strcpy(money,"无限");
            else if(q.balance!=UINT32_MAX)snprintf(money,sizeof(money),"%u.%02u",unsigned(q.balance/100),unsigned(q.balance%100));
            if(q.cards!=UINT32_MAX)snprintf(cards,sizeof(cards),"%u",unsigned(q.cards));
            snprintf(line,sizeof(line),"余额 %s   重置卡 %s",money,cards);
        }
    }else{
        if(q.kind==2 && q.balance!=UINT32_MAX)
            snprintf(line,sizeof(line),"可用积分    %u.%02u",unsigned(q.balance/100),unsigned(q.balance%100));
        else if(selected==3)snprintf(line,sizeof(line),"在线节点 %u    活跃任务 %u",workers,loads[selected]);
        else if(selected==4||selected==5){
            if(!officeReceived||!cloud||state>=5)strcpy(line,"暂无最新数据");
            else snprintf(line,sizeof(line),"活跃任务   %u",loads[selected]);
        }else strcpy(line,selected==6||selected==9?"可用积分    --":"剩余额度    --");
        if(!q.kind){
            if(selected==1)strcpy(line,"额度未返回  /  查看模型网关");
            if(selected==6 || selected==9)strcpy(line,"打开应用的账户菜单同步积分");
            if(selected==7)strcpy(line,"额度未返回  /  查看模型账户");
            if(selected==8 || selected==10)strcpy(line,"未获取到账户额度");
        }
        if(q.kind==2 && q.reset[0]){
            time_t stamp=q.reset[0];struct tm date;
            if(gmtime_r(&stamp,&date)){
                char synced[32];
                strftime(synced,sizeof(synced),"%m/%d %H:%M",&date);
                text(card,257,44,synced,pencil);
            }
        }
        text(card,15,44,line,accent);
        strcpy(line,!officeReceived?"等待 Mac 同步":(selected==4||selected==5)?"确认后发送到远程助手":selected>=8?"确认后在 Mac 打开应用":"点击或按实体键录音");
    }
    dots(text(card,14,89,line,pencil),276,23);
    auto *start=button(card,301,80,135,37,Record,0x8ce5c2);
    lv_obj_center(text(start,0,0,"开始录音",pen));
}

void receiveOffice(const uint8_t *data, size_t len) {
    if(len!=26 || data[1]!=1 || data[25]>1) return;
    for(unsigned i=0;i<seats;i++) if(data[2+i]>8) return;
    constexpr uint8_t wireIndex[seats]={0,8,4,2,5,7,1,3,6,9,10};
    uint8_t mapped[26]; memcpy(mapped,data,26);
    for(unsigned i=0;i<seats;++i) { mapped[2+i]=data[2+wireIndex[i]]; mapped[13+i]=data[13+wireIndex[i]]; }
    data=mapped;
    const bool refreshSeat=seatInfo && (!officeReceived || states[selected]!=data[2+selected] ||
        loads[selected]!=data[13+selected] || (selected==3 && workers!=data[24]) ||
        ((selected==4 || selected==5) && cloud!=bool(data[25])));
    officeReceived=millis();
    bool countsChanged=memcmp(loads,data+13,seats)||workers!=data[24];
    bool changed=memcmp(states,data+2,seats)||cloud!=bool(data[25]);
    if(!countsChanged&&!changed&&!refreshSeat)return;
    cloud=data[25];workers=data[24];
    memcpy(states,data+2,seats);
    memcpy(loads,data+13,seats);
    if(changed)roomDirty=true;
    if(refreshSeat && !recording)renderAgent();
}

void expireOffice() {
    if(officeReceived && millis()-officeReceived>12000) {
        officeReceived=0;
        memset(states,6,seats);
        memset(loads,0,seats);
        cloud=false;workers=0;roomDirty=true;
        if(seatInfo)renderAgent();
    }
}

void renderFeedback();

void renderInbox(lv_obj_t *content) {
    unsigned unread=0;
    for(unsigned i=0;i<inboxCount;i++) unread+=!inbox[i].seen;
    centered(content,20,103,106,"消息专员");
    char info[56];
    if(boardList)snprintf(info,sizeof(info),"共 %u 条    未查看 %u 条",inboxCount,unread);
    else snprintf(info,sizeof(info),"近 24 小时工位状态变化");
    text(content,170,20,info,pencil);
    feedback=text(content,382,20,"",accent);
    renderFeedback();
    if (boardList ? !inboxCount : !officeEventCount) {
        const char *hint=!hostOnline?"电脑未连接":boardList && captureState!=2?"可在设置里开启通知转发":
            boardList?"还没有收到新通知":"暂无状态变化";
        centered(content,168,61,436,hint,accent);
        return;
    }
    inboxList=block(content,165,39,451,76);
    lv_obj_add_flag(inboxList,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_scroll_dir(inboxList,LV_DIR_VER);
    lv_obj_set_scrollbar_mode(inboxList,LV_SCROLLBAR_MODE_AUTO);
    lv_obj_set_style_bg_color(inboxList,lv_color_hex(0x94704e),LV_PART_SCROLLBAR);
    if(!boardList) {
        for(unsigned i=0;i<officeEventCount;++i) {
            const OfficeEvent &e=officeEvents[i];
            auto *row=button(inboxList,0,i*40,441,36,64+e.seat,0xffe4ac);
            text(row,12,8,names[e.seat],pen);
            text(row,180,8,statusNames[e.state],accent);
            Message m; m.localTime=e.stamp;
            messageTime(m,info,sizeof(info),false);
            text(row,355,8,info,pencil);
        }
    } else {
        for(unsigned i=0;i<inboxCount;++i) {
            const Message &m=inbox[i];
            auto *row=button(inboxList,0,i*40,441,36,32+i,m.seen?0xf2e6c7:0xffdfa0);
            drawIcon(row,10,9,m.app,2);
            text(row,36,8,appNames[m.app],m.seen?pencil:accent);
            dots(text(row,85,8,summary(m),pen),275);
            messageTime(m,info,sizeof(info),false);
            text(row,367,8,info,pencil);
            if(!m.seen)colorBlock(block(row,420,13,7,7),0xd44330,0,3);
        }
    }
}

void renderFeedback() {
    if (!feedback) return;
    char message[80] = {};
    uint32_t color = secondary;
    switch (launchState) {
        case Launch::Waiting: snprintf(message, sizeof(message), "正在打开 %s...", appNames[launchSlot]); break;
        case Launch::Opened: snprintf(message, sizeof(message), "已打开 %s", appNames[launchSlot]); color = mint; break;
        case Launch::Offline: snprintf(message, sizeof(message), "电脑未连接"); color = amber; break;
        case Launch::Unavailable: snprintf(message, sizeof(message), "Mac 上找不到 %s", appNames[launchSlot]); color = amber; break;
        case Launch::Failed: snprintf(message, sizeof(message), "无法打开 %s", appNames[launchSlot]); color = amber; break;
        case Launch::TimedOut: snprintf(message, sizeof(message), "Mac 未回应"); color = amber; break;
        case Launch::None: if (!hostOnline) snprintf(message, sizeof(message), "电脑未连接"); break;
    }
    if(view==View::Apps && !*message)snprintf(message,sizeof(message),"轻点应用，在 Mac 上打开");
    if(view==View::Inbox && !*message && boardList && inboxCount)
        snprintf(message,sizeof(message),"查看后仅在小板标记已读");
    if(view==View::Detail && !*message && (!previewEnabled || captureState!=2))
        snprintf(message,sizeof(message),"已隐藏通知摘要");
    if(view!=View::Apps) color=color==amber?0x9b3827:color==mint?accent:pencil;
    lv_label_set_text(feedback, message);
    lv_obj_set_style_text_color(feedback, lv_color_hex(color), 0);
}

void renderDetail() {
    Message *message = findMessage(detailId);
    if (!message) return;
    char received[16], heading[48];
    messageTime(*message, received, sizeof(received), true);
    snprintf(heading, sizeof(heading), "%s  %s", appNames[message->app], received);
    drawIcon(deskBody, 37, 18, message->app, 2);
    text(deskBody, 65, 18, heading, accent);
    lv_obj_t *pane = block(deskBody, 24, 44, 585, 73);
    lv_obj_add_flag(pane, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_scroll_dir(pane, LV_DIR_VER);
    lv_obj_set_scrollbar_mode(pane, LV_SCROLLBAR_MODE_AUTO);
    int y = 7;
    if (*message->title()) {
        lv_obj_t *title = text(pane, 10, y, message->title(),pen);
        lv_obj_set_width(title, 557);
        lv_obj_update_layout(title);
        y += lv_obj_get_height(title) + 3;
    }
    if (*message->body() || !*message->title()) {
        lv_obj_t *body = text(pane, 10, y, *message->body() ? message->body() : "有新消息", pencil);
        lv_obj_set_width(body, 557);
        lv_obj_set_style_text_line_space(body, 3, 0);
        lv_obj_set_style_pad_bottom(body, 7, 0);
    }
    lv_obj_t *open = button(deskBody, 416, 8, 154, 33, LaunchDetail, mint);
    snprintf(heading, sizeof(heading), "在 Mac 打开%s", appNames[message->app]);
    lv_obj_center(text(open, 0, 0, heading, 0x112923));
    feedback = text(deskBody, 233, 18, "");
    renderFeedback();
}

void refreshAppBadges() {
    for (unsigned i = 0; i < 5; ++i) {
        const uint8_t badge = dockBadges[i];
        setVisible(appBadges[i], badge != 0);
        char number[8];
        badgeText(badge, number, sizeof(number));
        lv_obj_set_width(appBadges[i], badge == 255 ? 12 : badge >= 100 ? 37 : badge >= 10 ? 29 : 22);
        lv_obj_set_height(appBadges[i], badge == 255 ? 12 : 21);
        lv_label_set_text(appBadgeLabels[i], number);
    }
}

void renderApps() {
    for (unsigned i = 0; i < 6; ++i) {
        lv_obj_t *obj = button(deskBody, 14 + 103 * i, 11, 94, 82, 16 + i, 0);
        drawIcon(obj, 31, 10, i, 4);
        if (i < 5) {
            appBadges[i] = block(obj, 55, 4, 22, 21);
            colorBlock(appBadges[i], 0xc63d33, 0, 4);
            appBadgeLabels[i] = text(appBadges[i], 0, 0, "", 0xffffff);
            lv_obj_center(appBadgeLabels[i]);
        }
        lv_obj_t *name = text(obj, 0, 51, appNames[i]);
        lv_obj_set_width(name, 94);
        lv_obj_set_style_text_align(name, LV_TEXT_ALIGN_CENTER, 0);
    }
    refreshAppBadges();
    feedback = centered(deskBody, 150, 109, 340, "");
    renderFeedback();
}

void show(View next) {
    voiceTimer=nullptr;
    view = next;
    deskTime = deskDate = rail = roomImage = alert = statusDot = seatInfo = feedback = inboxList = nullptr;
    lv_obj_clean(deskBody);
    setVisible(lv_obj_get_parent(deskHeader),next!=View::Home);
    lv_obj_set_y(deskBody,next==View::Home?0:35);
    lv_obj_set_height(deskBody,next==View::Home?height:height-35);
    // Keep system indicators clear on the right. Inbox tabs own the centre.
    setVisible(headerTime,next!=View::Agent && next!=View::Home && next!=View::Inbox && next!=View::Clock);
    const char *heading="";
    mainBackdrop=nullptr;
    switch (next) {
        case View::Home: break;
        case View::Agent: heading="工位档案"; mainBackdrop=OfficeScene::workplace; break;
        case View::Inbox: heading="收发台"; mainBackdrop=OfficeScene::postOffice; break;
        case View::Detail: heading="通知详情"; mainBackdrop=OfficeScene::letterPage; break;
        case View::Apps: heading="常用应用"; mainBackdrop=OfficeScene::apps; break;
        case View::Clock: heading="办公室时钟"; mainBackdrop=OfficeScene::day; break;
    }
    lv_label_set_text(deskHeader,heading);
    lv_obj_invalidate(deskPage);

    switch (next) {
        case View::Home: home(); break;
        case View::Inbox: {
            // Put the tabs on the header so content can use the full scroll area.
            lv_obj_set_y(deskBody,0);
            lv_obj_set_height(deskBody,height);
            auto *mac=button(deskBody,144,2,150,30,MacList,boardList?tile:caramel);
            auto *board=button(deskBody,302,2,150,30,BoardList,boardList?caramel:tile);
            lv_obj_center(text(mac,0,0,"状态动态",boardList?ink:pen));
            lv_obj_center(text(board,0,0,"小板通知",boardList?pen:ink));
            for(unsigned i=0;i<inboxCount;i++)if(!inbox[i].seen) {
                colorBlock(block(board,128,10,8,8),0xe44f34,0,4);break;
            }
            renderInbox(block(deskBody,0,35,width,height-35));
            break;
        }
        case View::Detail: renderDetail(); break;
        case View::Apps: renderApps(); break;
        case View::Agent:
            lv_obj_set_y(deskBody,0);
            lv_obj_set_height(deskBody,height);
            seatInfo=block(deskBody,0,0,width,height);
            renderAgent();
            break;
        case View::Clock:
            deskTime=block(deskBody,0,13,640,85);
            lv_obj_add_event_cb(deskTime,drawFlipClock,LV_EVENT_DRAW_MAIN_END,nullptr);
            deskDate=centered(deskBody,246,111,148,dateText);
            break;
    }
}

void updateDockBadges(const uint8_t *values) {
    if (memcmp(dockBadges, values, sizeof(dockBadges)) == 0) return;
    memcpy(dockBadges, values, sizeof(dockBadges));

    if (view == View::Apps) refreshAppBadges();
    if (view == View::Home) updateRail();
    if (view == View::Inbox) {
        const int position = inboxList ? lv_obj_get_scroll_y(inboxList) : 0;
        show(View::Inbox);
        if (inboxList) {
            lv_obj_update_layout(inboxList);
            lv_obj_scroll_to_y(inboxList, position, LV_ANIM_OFF);
        }
    }
}

void clearDockBadges() {
    static constexpr uint8_t empty[5] = {};
    updateDockBadges(empty);
}

void requestLaunch(unsigned slot) {
    if (launchState == Launch::Waiting) return;
    launchSlot = slot;
    if (!deskHostOnline()) {
        launchState = Launch::Offline;
        return renderFeedback();
    }
    do { launchId = esp_random(); } while (!launchId);
    uint8_t out[] = {
        1, uint8_t(launchId), uint8_t(launchId >> 8),
        uint8_t(launchId >> 16), uint8_t(launchId >> 24), uint8_t(slot)
    };
    launchUntil = millis() + launchTimeout;
    launchState = deskSend(out, sizeof(out)) ? Launch::Waiting : Launch::Offline;
    renderFeedback();
}

void openMessage(Message &message) {
    boardList = true;
    detailId = message.id;
    message.seen = true;
    peekId = 0;
    if (launchState != Launch::Waiting) launchState = Launch::None;
    show(View::Detail);
}

void navigate(lv_event_t *event) {
    const int action = reinterpret_cast<intptr_t>(lv_event_get_user_data(event));
    if(recording){
        if(recording==1 && (action==Record || action==CancelVoice))
            selectAssistant(action==Record ? selected : -1);
        return;
    }
    if (action>=64 && action<64+int(seats)) { secondaryGroup=false;expanded=false;selected=action-64; floorIndex=seatPosition(selected)/6; show(View::Agent); return; }
    if (action >= 32 && action < 32 + int(inboxCount)) return openMessage(inbox[action - 32]);
    if (action >= 16 && action < 22) return requestLaunch(action - 16);
    switch (action) {
        case Floor: floorIndex=1-floorIndex;show(View::Home);break;
        case ClockPage: show(View::Clock);break;
        case Back:
            peekId = 0;
            if (view != View::Home) show(view == View::Detail ? View::Inbox : View::Home);
            break;
        case Prev: case Next:
            secondaryGroup=false;expanded=false;selected=seatOrder[(seatPosition(selected)+(action==Next?1:seats-1))%seats];
            floorIndex=seatPosition(selected)/6;
            renderAgent();
            break;
        case MacList: case BoardList:
            if(launchState!=Launch::Waiting)launchState=Launch::None;
            boardList=action==BoardList;
            show(View::Inbox);
            break;
        case Inbox:
            boardList=false;
            for(unsigned i=0;i<inboxCount;i++)if(!inbox[i].seen)boardList=true;
            if(launchState!=Launch::Waiting)launchState=Launch::None;
            show(View::Inbox);
            break;
        case Apps:
            if (launchState != Launch::Waiting) launchState = Launch::None;
            show(View::Apps);
            break;
        case Latest:
            if (Message *message = findMessage(peekId)) openMessage(*message);
            break;
        case Meter:
            if(selected==2 && expanded && usage[11].kind) secondaryGroup=!secondaryGroup;
            expanded=!expanded;renderAgent();break;
        case Record: selectAssistant(selected); break;
        case CancelVoice: break;
    }
}

void refreshSettings() {
    if (!captureLabel) return;
    const char *capture = !hostOnline ? "电脑未连接" : captureState == 1 ? "待授权" :
                          captureState == 2 ? "已开启" : captureState == 3 ? "不可用" : "已关闭";
    lv_label_set_text(captureLabel, capture);
    lv_label_set_text(previewLabel, previewEnabled ? "显示摘要" : "仅来源");
    const bool canPreview = hostOnline && (captureState == 2 || previewEnabled);
    if (canPreview) lv_obj_add_flag(previewButton, LV_OBJ_FLAG_CLICKABLE);
    else lv_obj_clear_flag(previewButton, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_text_color(previewLabel, lv_color_hex(canPreview ? ink : secondary), 0);
    lv_obj_set_style_bg_color(previewButton,lv_color_hex(canPreview?tile:0x55665c),0);
    lv_obj_set_style_bg_color(lv_obj_get_parent(captureLabel),
        lv_color_hex(hostOnline&&captureState==2?accent:tile),0);
}

void clearPreviews() {
    bool hadText = false;
    for (unsigned i = 0; i < inboxCount; ++i) {
        if (*inbox[i].title() || *inbox[i].body()) {
            hadText = true;
            inbox[i].clearText();
        }
    }
    assembly = Message{};
    if (hadText) {
        if (view == View::Home) updateRail();
        else if (view == View::Detail || view == View::Inbox) show(view);
    }
}

void settingsAction(lv_event_t *event) {
    if (!deskHostOnline()) return;
    const int action = reinterpret_cast<intptr_t>(lv_event_get_user_data(event));
    if (action == Preview && !previewEnabled && captureState != 2) return;
    const bool enabled = action == Capture ? captureState != 2 : !previewEnabled;
    const uint8_t out[] = {uint8_t(action == Capture ? 3 : 2), uint8_t(enabled)};
    if (deskSend(out, sizeof(out)) && !enabled) {
        if (action == Preview) previewEnabled = false;
        clearPreviews();
        refreshSettings();
    }
}

void finishMessage() {
    const unsigned titleLength = assembly.titleLength;
    if (memchr(assembly.text, 0, assemblyLength)) return;
    memmove(assembly.text + titleLength + 1, assembly.text + titleLength,
            assemblyLength - titleLength);
    assembly.text[titleLength] = 0;
    assembly.text[assemblyLength + 1] = 0;
    if (!previewEnabled || captureState != 2) assembly.clearText();
    const uint32_t id = assembly.id;
    if (findMessage(id)) return;

    if (inboxCount < inboxCapacity) ++inboxCount;
    memmove(inbox + 1, inbox, (inboxCount - 1) * sizeof(Message));
    inbox[0] = assembly;
    if (view==View::Detail && !findMessage(detailId)) {
        show(View::Inbox);
        return;
    }
    if (modal || recording) return;
    if (view == View::Home) {
        peekId = id;
        peekUntil = millis() + peekDuration;
        updateRail();
    } else if (view == View::Inbox) {
        show(View::Inbox);
    }
}

void receiveMessage(const uint8_t *data, size_t len) {
    if (len < 15) return;
    const uint32_t id = read32(data + 1), localTime = read32(data + 6);
    const uint8_t app = data[5], titleLength = data[14];
    const uint16_t offset = read16(data + 10), total = read16(data + 12);
    const size_t part = len - 15;
    if (!id || app >= 5 || total > textCapacity || titleLength > total || offset + part > total) return;
    if (!offset) {
        assembly = Message{};
        assembly.id = id;
        assembly.app = app;
        assembly.localTime = localTime;
        assembly.titleLength = titleLength;
        assemblyLength = total;
        assemblyReceived = 0;
    }
    if (assembly.id != id || assembly.app != app || assembly.localTime != localTime ||
        assembly.titleLength != titleLength || assemblyLength != total || offset != assemblyReceived) return;
    memcpy(assembly.text + offset, data + 15, part);
    assemblyReceived += part;
    if (assemblyReceived == total) {
        finishMessage();
        assembly = Message{};
    }
}
} // namespace

void deskBackdrop(lv_obj_t *parent, DeskScene scene) {
    lv_obj_add_event_cb(parent, drawBackdrop, LV_EVENT_DRAW_MAIN_END,
                        reinterpret_cast<void *>(uintptr_t(scene)));
}

void deskInit(lv_obj_t *screen, DeskAiSelection selection) {
    selectAssistant = selection;
    deskPage = block(screen, 0, 0, width, height);
    colorBlock(deskPage, background);
    deskBackdrop(deskPage,DeskScene::Main);
    lv_obj_t *back = button(deskPage, 0, 0, 140, 35, Back, 0);
    deskHeader = text(back, 45, 8, "", ink);
    headerTime=block(deskPage,293,10,54,14);
    lv_obj_add_event_cb(headerTime,drawClock,LV_EVENT_DRAW_MAIN_END,nullptr);
    deskBody = block(deskPage, 0, 35, width, height - 35);
    show(View::Home);
}

void deskAddStandbyClock(lv_obj_t *screen) {
    deskBackdrop(screen,DeskScene::Standby);
    standbyTime = block(screen,0,18,640,115);
    lv_obj_add_event_cb(standbyTime, drawFlipClock, LV_EVENT_DRAW_MAIN_END, nullptr);
    standbyDate = centered(screen,246,146,148,dateText);
}

void deskSetClock(const struct tm &clock) {
    memcpy(previousTime, clockText, sizeof(clockText));
    strftime(clockText, sizeof(clockText), "%H:%M", &clock);
    snprintf(dateText, sizeof(dateText), "%d月%d日  %s", clock.tm_mon + 1, clock.tm_mday, weekdays[clock.tm_wday]);
    if(headerTime) lv_obj_invalidate(headerTime);
    if (deskTime) lv_obj_invalidate(deskTime);
    if (deskDate) lv_label_set_text(deskDate, dateText);
    if (!standbyTime) return;
    lv_label_set_text(standbyDate,dateText);
    if (previousTime[0] != '-' && strcmp(previousTime, clockText) != 0 &&
        (lv_obj_get_screen(standbyTime) == lv_scr_act() || view==View::Clock)) {

        lv_anim_t flip;
        lv_anim_init(&flip);
        lv_anim_set_var(&flip, standbyTime);
        lv_anim_set_exec_cb(&flip, redrawFlip);
        lv_anim_set_values(&flip, 0, flipFrames);
        lv_anim_set_time(&flip, 180);
        lv_anim_start(&flip);
    } else {
        lv_anim_del(standbyTime, redrawFlip);
        redrawFlip(standbyTime, flipFrames);
    }
}

void deskTick(bool modalOpen, bool animate) {
    modal = modalOpen;
    expireOffice();
    const uint32_t now = millis();
    if(voiceTimer && recording==1){
        char t[28];snprintf(t,sizeof(t),"00:%02u / 00:30",unsigned((now-recordStart)/1000));
        lv_label_set_text(voiceTimer,t);
    }
    for(unsigned i=1;i<=seats;i++) if(usage[i].kind && now-usage[i].seen>150000){
        usage[i]={};
        if(seatInfo && (i==selected || (i==11 && selected==2)) && !recording)renderAgent();
    }
    if (peekId && int32_t(now - peekUntil) >= 0) {
        peekId = 0;
        updateRail();
    }
    const bool online = deskHostOnline();
    if (online != hostOnline) {
        hostOnline = online;
        refreshSettings();
        if (!online) { clearPreviews(); clearDockBadges(); }
        else if (launchState == Launch::Offline) launchState = Launch::None;
        renderFeedback();
    }
    if (launchState == Launch::Waiting && (!online || int32_t(now - launchUntil) >= 0)) {
        launchState = online ? Launch::TimedOut : Launch::Offline;
        renderFeedback();
    }
    if (animate) deskRefreshPets();
}

void deskRefreshPets() {
    if (!modal && view==View::Home)paintOffice();
}

void deskDrawAvatar(lv_obj_t *parent, int which, int state) {
    addFace(parent,8,3,which>=0 && which<int(seats)?which:0,state);
}

void deskOfficeReport() {
    Serial.printf("PET_OFFICE,1,%u,%u,%u,%u,%u,%u,%u",floorIndex+1,pixels565!=nullptr,
        officeReceived!=0,cloud,workers,states[5],states[7]);
    for(unsigned i=0;i<seats;i++)Serial.printf(",%u",states[i]);
    Serial.println();
    // Report layout and data availability only, never quota values.
    Serial.printf("PET_CODEX,%u,%u,%u,%u\n",unsigned(codexPlan),unsigned(codexWeeklyOnly()),
                  unsigned(usage[0].b>=0),unsigned(usage[0].reset[1]!=0));
    // Diagnostic only. Exclude the clock, system indicators and mail overlays.
    if (roomImage && !modal && lv_obj_get_screen(roomImage)==lv_scr_act()) {
        unsigned mismatches=0;
        for(unsigned x=0;x<509;++x)for(unsigned y=44;y<height;++y)
            mismatches+=lvgl_panel_last_rgb565(x,y)!=pixels565[y*width+x];
        Serial.printf("PET_RGB565,%u,%u,%04X,%04X,%04X\n",mismatches,509U*(height-44),
                      (unsigned)lvgl_panel_last_rgb565(75,87),
                      (unsigned)lvgl_panel_last_rgb565(177,114),
                      (unsigned)lvgl_panel_last_rgb565(30,159));
    }
}

int deskVoiceTarget(){
    if(view!=View::Agent && view!=View::Home)return -1;
    if(view==View::Home){floorIndex=seatPosition(selected)/6;show(View::Agent);}
    return selected;
}
const char *deskVoiceName(unsigned id){
    static const char *labels[]={"CODEX","CLAUDE","AGY","MINI","HERMES FC","pupu","BUDDY","GEMINI","KIMI","QWEN","DOUBAO"};
    return id<seats?labels[id]:"?";
}
void deskVoiceStatus(int status){
    recording=status;
    if(status==1)recordStart=millis();
    if(seatInfo)renderAgent();
}
void deskCodexUsage(int a,int b,uint32_t x,uint32_t y,uint32_t credit,uint32_t cards){
    setUsage(0,1,a,b,x,y,credit,cards);
}

void deskAddSettings(lv_obj_t *panel) {
    text(panel,353,62,"通知转发",pen);
    text(panel,353,116,"通知内容",pen);
    lv_obj_t *capture=button(panel,470,53,122,37,Capture,tile,settingsAction);
    captureLabel=text(capture,0,0,"");
    lv_obj_center(captureLabel);
    previewButton=button(panel,470,107,122,37,Preview,tile,settingsAction);
    previewLabel=text(previewButton,0,0,"");
    lv_obj_center(previewLabel);
    refreshSettings();
}

void deskReceive(const uint8_t *data, size_t len) {
    if (!len) return;
    switch (data[0]) {
        case 0x10:
            if (len != 3 || data[1] > 1 || data[2] > 3) return;
            previewEnabled = data[1];
            captureState = data[2];
            if (!previewEnabled || captureState != 2) clearPreviews();
            if (captureState != 2) clearDockBadges();
            refreshSettings();
            break;
        case 0x1a:
            if(len==2 && data[1]<=unsigned(CodexPlan::Pro) && codexPlan!=CodexPlan(data[1])){
                codexPlan=CodexPlan(data[1]);
                if(seatInfo && selected==0 && !recording)renderAgent();
            }
            break;
        case 0x18:
            if(len==21 && data[1]>0 && data[1]<=seats && data[2]<=4 &&
               (data[3]<=100 || data[3]==255) && (data[4]<=100 || data[4]==255))
                setUsage(data[1],data[2],data[3]==255?-1:data[3],data[4]==255?-1:data[4],
                         read32(data+5),read32(data+9),read32(data+13),read32(data+17));
            break;
        case 0x15: receiveOffice(data,len);break;
        case 0x16: {
            if(len<2 || (len-2)%6 || data[1]>=12 || data[1]+(len-2)/6>12) break;
            for(unsigned i=0;i<(len-2)/6;i++) {
                const uint8_t *p=data+2+6*i;
                if(p[0]>=seats || p[1]>7) break;
                OfficeEvent &e=officeEvents[data[1]+i];
                uint32_t stamp=read32(p+2);
                if(e.seat!=p[0] || e.state!=p[1] || e.stamp!=stamp) officeEventsChanged=true;
                e={p[0],p[1],stamp};
            }
            break;
        }
        case 0x17:
            if(len==2 && data[1]<=12) {
                bool changed=officeEventsChanged || officeEventCount!=data[1];
                officeEventCount=data[1];
                officeEventsChanged=false;
                if(changed && view==View::Inbox && !boardList) show(View::Inbox);
            }
            break;
        case 0x11: receiveMessage(data, len); break;
        case 0x12:
            if (len != 6 || launchState != Launch::Waiting || read32(data + 1) != launchId) return;
            launchState = data[5] == 0 ? Launch::Opened : data[5] == 1 ? Launch::Unavailable : Launch::Failed;
            renderFeedback();
            break;
        case 0x14:
            if (len == 6 && captureState == 2) updateDockBadges(data + 1);
            break;
        case 0x13:
            if (len == 1) clearPreviews();
            else if (len == 2 && data[1] == 1) {
                for (Message &message : inbox) message = Message{};
                inboxCount = 0;
                peekId = 0;
                assembly = Message{};
                if (view != View::Apps) show(view == View::Detail ? View::Inbox : view);
            }
            break;
    }
}
