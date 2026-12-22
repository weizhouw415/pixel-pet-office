// Build on the host with c++ -std=c++17 -O2 tests/panel_rgb565.cpp -o /tmp/office-panel
#include "../firmware/PetStation/panel_rgb565.h"
#include "../firmware/PetStation/office_art.h"
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>

constexpr int width=EXAMPLE_LCD_H_RES, height=EXAMPLE_LCD_V_RES;
static_assert(width==640 && height==172 && Rotated==USER_DISP_ROT_90);
static_assert(LVGL_SPIRAM_BUFF_LEN==width*height*2);
static_assert(LVGL_DMA_BUFF_LEN==172*64*2);
using Image=std::array<uint16_t,width*height>;
static Image frame;
static std::array<uint8_t,LVGL_SPIRAM_BUFF_LEN> wire;

void verify() {
    panel_pack_rgb565(wire.data(),frame.data());
    // Simulate the panel consuming each 64-row DMA block, high byte first.
    for(unsigned off=0;off<wire.size();off+=LVGL_DMA_BUFF_LEN) {
        for(unsigned b=off;b<off+LVGL_DMA_BUFF_LEN;b+=2) {
            unsigned x=(b/2)/172, y=171-(b/2)%172;
            unsigned actual=(wire[b]<<8)|wire[b+1];
            assert(actual==frame[y*width+x]);
        }
    }
}

int main() {
    for(unsigned i=0;i<frame.size();++i)frame[i]=uint16_t(i);
    verify(); // Covers all 65,536 RGB565 words.
    frame[171*width]=0xf800;
    frame[170*width]=0x07e0;
    frame[169*width]=0x001f;
    verify();
    const uint8_t primary[]={0xf8,0x00,0x07,0xe0,0x00,0x1f};
    assert(std::memcmp(wire.data(),primary,sizeof primary)==0);
    for(unsigned variant=0;variant<176;++variant) {
        const unsigned seat=variant/16;
        auto base=seat<6?OfficeArt::floor0:OfficeArt::floor1;
        std::copy_n(base,frame.size(),frame.begin());
        unsigned start=(seat%6<3?42:105)*width;
        for(auto patch=OfficeArt::frames[variant];patch[1];patch+=3) {
            assert(start+patch[0]+patch[1]<=frame.size());
            std::fill_n(frame.begin()+start+patch[0],patch[1],patch[2]);
        }
        verify();
        // The dark nameplate in the photo was previously decoded as 0xe821 (bright red).
        const unsigned plate=2*(75*172+171-87);
        assert(wire[plate]==0x21 && wire[plate+1]==0xe8);
    }
    std::puts("PASS: RGB565 byte order, 90-degree rotation, 10 DMA blocks, 2 floors, 176 animation variants.");
}
