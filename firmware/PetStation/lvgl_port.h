#ifndef LVGL_PORT_H
#define LVGL_PORT_H
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

void lvgl_port_init(void);
uint16_t lvgl_panel_last_rgb565(unsigned x, unsigned y);

#ifdef __cplusplus
}
#endif
#endif
