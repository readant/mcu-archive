/**
 * @file    lx_wifi.h
 * @brief   WiFi STA 连接 + 断线自动重连
 *
 * 重连策略采用**指数退避**（1s → 2s → 4s … 封顶 30s），
 * 依据见 Lingxin/iot/docs/05-deepening-design.md §3.7「可靠性机制」，
 * 目的是避免路由器重启时出现风暴式重连。
 */

#pragma once

#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/** 初始化并启动 STA（非阻塞；凭据取自 wifi_config.h） */
esp_err_t lx_wifi_start(void);

/** 阻塞等待联网成功 */
esp_err_t lx_wifi_wait_connected(uint32_t timeout_ms);

bool   lx_wifi_connected(void);

/** 取当前 IPv4 字符串，形如 "192.168.137.157" */
void   lx_wifi_get_ip_str(char *out, size_t out_len);

/** 当前信号强度 dBm（未连接时返回 0） */
int8_t lx_wifi_rssi(void);

/** 累计重连次数（用于 /status 观测） */
uint32_t lx_wifi_reconnect_count(void);

#ifdef __cplusplus
}
#endif
