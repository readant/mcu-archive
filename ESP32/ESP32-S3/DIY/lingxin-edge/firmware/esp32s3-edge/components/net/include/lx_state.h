/**
 * @file    lx_state.h
 * @brief   设备状态机（对应 05-deepening-design.md §3.5）
 *
 *     BOOT ──▶ PROVISION ──▶ CONNECTING ──▶ ONLINE
 *                                              │
 *                         ┌────────────────────┤ 心跳超时 / 网络丢失
 *                         ▼                    ▼
 *                   RECONNECTING ────────▶ DEGRADED ──▶ OFFLINE
 *
 * **状态不是内部变量，而是对外契约**：
 *   1. 状态变化会上报给服务端（`device.status` 的 `state` 字段）
 *   2. 状态变化会反映到屏幕角标，使"设备处于什么状态"无需连调试器即可判断
 *      —— 这是可观测性的最低要求
 */

#pragma once

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    LX_STATE_BOOT = 0,      /**< 刚上电，尚未做任何事 */
    LX_STATE_PROVISION,     /**< 正在向服务端注册、领取 device_id */
    LX_STATE_CONNECTING,    /**< 正在连接 MQTT broker */
    LX_STATE_ONLINE,        /**< 正常在线 */
    LX_STATE_DEGRADED,      /**< 在线但功能受限（如某路外设故障） */
    LX_STATE_RECONNECTING,  /**< 连接断开，正在重连 */
    LX_STATE_OFFLINE,       /**< 已判定离线（即将上报或已上报） */
    LX_STATE__COUNT
} lx_state_t;

/** 状态变化回调。`old_s` 与 `new_s` 必然不同。 */
typedef void (*lx_state_cb_t)(lx_state_t old_s, lx_state_t new_s, void *user);

/** 设置当前状态。状态未变化时不触发回调。 */
void lx_state_set(lx_state_t s);

lx_state_t lx_state_get(void);

/** 状态名，与 PC 侧 hub 记录的 `state` 字段一致（大写）。 */
const char *lx_state_str(lx_state_t s);

/** 注册状态变化回调（只保留最后一个）。传 NULL 取消。 */
void lx_state_set_callback(lx_state_cb_t cb, void *user);

#ifdef __cplusplus
}
#endif
