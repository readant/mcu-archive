/**
 * @file    lx_app.h
 * @brief   设备业务编排层（M2）
 *
 * 把 net / proto / ui 三层串成一台"有身份的设备"：
 *
 *     NVS 里有 device_id？
 *       有 → 直接用 device_id 连 broker（client_id + LWT 都用它）
 *       无 → 用 chip_id 做**引导连接**发注册，等回执拿到 device_id，
 *            存 NVS 后**换身份重连**（client_id 与 LWT 只能在连接时指定）
 *
 * 之后进入稳定态：周期上报 status（retained）、消费 event/sign 与 cmd/<action>。
 *
 * ⚠️ **换身份不能在 MQTT 回调里直接做**：回调跑在 MQTT 任务上下文，
 * 在其中 stop/destroy 客户端会自锁。因此回调只置标志 + `xTaskNotifyGive`，
 * 由本组件的 app 任务去执行真正的重启。
 */

#pragma once

#include <stdbool.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/** 在 WiFi 已连接之后调用。启动身份判定、MQTT 连接与心跳任务。 */
esp_err_t lx_app_start(void);

/**
 * @brief 重绘屏幕顶部的状态条。
 *
 * 由 HTTP 层在刷完卡片后调用——卡片是整屏图，会把状态条盖掉；
 * 重绘一次即可恢复"设备状态一眼可见"。
 */
void lx_app_redraw_statusbar(void);

/** 当前 device_id；尚未注册时返回空串。 */
const char *lx_app_device_id(void);

/** 是否已完成注册（NVS 中已有 device_id）。 */
bool lx_app_registered(void);

/** 已收到的识别事件条数（M2 只做通道与计数，实际显示仍走 HTTP 卡片）。 */
uint32_t lx_app_sign_count(void);

#ifdef __cplusplus
}
#endif
