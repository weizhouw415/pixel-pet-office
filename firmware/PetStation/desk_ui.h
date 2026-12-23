#pragma once

#include <lvgl.h>
#include <stddef.h>
#include <stdint.h>
#include <time.h>

void deskDrawAvatar(lv_obj_t *,int,int);
void deskOfficeReport();
using DeskAiSelection = void (*)(int);

void deskInit(lv_obj_t *screen, DeskAiSelection selection);
void deskSetClock(const struct tm &clock);
void deskTick(bool modalOpen, bool animate);
void deskAddStandbyClock(lv_obj_t *screen);
void deskRefreshPets();
int deskVoiceTarget();
void deskVoiceStatus(int status);
const char *deskVoiceName(unsigned id);
void deskCodexUsage(int primary, int weekly, uint32_t r1, uint32_t r2, uint32_t credit, uint32_t cards);
void deskAddSettings(lv_obj_t *panel);
// Transport supplies authenticated, ordered desk messages. All UI calls hold the LVGL lock.
void deskReceive(const uint8_t *data, size_t len);
// Backdrops are screen-sized and sit below all touch targets.
enum class DeskScene { Main, Standby, Settings, Voice, Reply };
void deskBackdrop(lv_obj_t *parent, DeskScene scene);
