/**
 * @file    lx_http.h
 * @brief   设备侧 HTTP 服务（M1 的「引导通道」）
 *
 * 端点：
 *   GET  /        设备信息页（HTML）
 *   GET  /status  设备状态（JSON）—— 对应 05-deepening-design.md §3.4 的 status 语义
 *   GET  /health  存活探测
 *   POST /frame   接收 JPEG 卡片并刷屏（multipart/form-data，字段名 upload）
 *
 * 说明：M2 会把业务主干迁到 MQTT，HTTP 保留为配网/调试用——见设计文档 §3.1。
 */

#pragma once

#include <stdint.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/** 启动 HTTP 服务（默认 80 端口） */
esp_err_t lx_http_start(void);

/** 已接收并成功显示的帧数 */
uint32_t lx_http_frame_count(void);

/** 最近一次刷屏耗时（毫秒），未收到过帧时为 0 */
uint32_t lx_http_last_decode_ms(void);

#ifdef __cplusplus
}
#endif
