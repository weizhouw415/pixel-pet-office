#pragma once
#include <stdint.h>
#include "user_config.h"

// LVGL and office_art.h use native RGB565 words. The AXS15231B accepts
// the high byte first. Pack it once, while rotating into the QSPI buffer.
static inline void panel_pack_rgb565(uint8_t *wire, const uint16_t *src) {
#if Rotated == USER_DISP_ROT_90
    for (int x = 0; x < EXAMPLE_LCD_H_RES; ++x) {
        for (int y = EXAMPLE_LCD_V_RES - 1; y >= 0; --y) {
            uint16_t rgb = src[y * EXAMPLE_LCD_H_RES + x];
            *wire++ = (uint8_t)(rgb >> 8);
            *wire++ = (uint8_t)rgb;
        }
    }
#else
    for (int i = 0; i < EXAMPLE_LCD_H_RES * EXAMPLE_LCD_V_RES; ++i) {
        *wire++ = (uint8_t)(src[i] >> 8);
        *wire++ = (uint8_t)src[i];
    }
#endif
}
