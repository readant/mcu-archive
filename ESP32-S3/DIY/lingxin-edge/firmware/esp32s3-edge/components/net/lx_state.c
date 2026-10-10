/**
 * @file    lx_state.c
 * @brief   设备状态机实现
 */

#include <string.h>

#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

#include "lx_state.h"

static const char *TAG = "lx_state";

static const char *const STATE_NAMES[LX_STATE__COUNT] = {
    "BOOT", "PROVISION", "CONNECTING", "ONLINE",
    "DEGRADED", "RECONNECTING", "OFFLINE",
};

static volatile lx_state_t s_state = LX_STATE_BOOT;
static lx_state_cb_t s_cb = NULL;
static void *s_cb_user = NULL;

/* 状态与回调一起更新，用互斥锁避免"回调读到的状态与触发它的状态不一致"。 */
static SemaphoreHandle_t s_lock;

static void ensure_lock(void)
{
    if (s_lock == NULL) {
        s_lock = xSemaphoreCreateMutex();
    }
}

void lx_state_set(lx_state_t s)
{
    if (s >= LX_STATE__COUNT) {
        return;
    }
    ensure_lock();

    lx_state_t old;
    if (s_lock != NULL) {
        xSemaphoreTake(s_lock, portMAX_DELAY);
    }
    old = s_state;
    if (old == s) {
        if (s_lock != NULL) {
            xSemaphoreGive(s_lock);
        }
        return;
    }
    s_state = s;
    lx_state_cb_t cb = s_cb;
    void *user = s_cb_user;
    if (s_lock != NULL) {
        xSemaphoreGive(s_lock);
    }

    ESP_LOGI(TAG, "%s → %s", lx_state_str(old), lx_state_str(s));

    if (cb != NULL) {
        cb(old, s, user);
    }
}

lx_state_t lx_state_get(void)
{
    return s_state;
}

const char *lx_state_str(lx_state_t s)
{
    if (s >= LX_STATE__COUNT) {
        return "UNKNOWN";
    }
    return STATE_NAMES[s];
}

void lx_state_set_callback(lx_state_cb_t cb, void *user)
{
    ensure_lock();
    if (s_lock != NULL) {
        xSemaphoreTake(s_lock, portMAX_DELAY);
    }
    s_cb = cb;
    s_cb_user = user;
    if (s_lock != NULL) {
        xSemaphoreGive(s_lock);
    }
}
