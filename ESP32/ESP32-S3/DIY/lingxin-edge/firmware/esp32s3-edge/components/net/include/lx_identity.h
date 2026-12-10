/**
 * @file    lx_identity.h
 * @brief   设备身份：eFuse MAC → chip_id；服务端分配的 device_id 存 NVS
 *
 * 对应 Lingxin/iot/docs/05-deepening-design.md §3.2：
 *
 *     eFuse MAC ──派生──▶ chip_id ──注册──▶ device_id ──存──▶ NVS
 *
 * 为什么要分两级 ID：
 *   - `chip_id` 来自硬件，**永不变**，且设备自己就能算出来 → 用于首次注册时的自证
 *   - `device_id` 由服务端分配（如 `lx-display-01`），**人类可读** → 用于看板与运维
 * 只有 chip_id 是设备天生知道的；device_id 是"社会身份"，必须由系统授予。
 */

#pragma once

#include <stddef.h>
#include <stdbool.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/** chip_id 的字符串长度：6 字节 MAC 的十六进制，固定 12 字符。 */
#define LX_CHIP_ID_LEN   13      /* 12 + '\0' */
#define LX_DEVICE_ID_LEN 24

/**
 * @brief 初始化身份模块：读取 eFuse MAC 并缓存 chip_id。
 *
 * 可重复调用（幂等）。
 */
esp_err_t lx_identity_init(void);

/** 取 chip_id（12 位小写十六进制）。未初始化时返回空串。 */
const char *lx_identity_chip_id(void);

/**
 * @brief 从 NVS 读取 device_id。
 *
 * @return ESP_OK 读到了；ESP_ERR_NOT_FOUND 表示尚未注册（**正常情况**，首次上电）；
 *         其它为 NVS 错误。
 */
esp_err_t lx_identity_load_device_id(char *out, size_t out_len);

/** 把服务端分配的 device_id 写入 NVS。 */
esp_err_t lx_identity_save_device_id(const char *device_id);

/** 清除 NVS 中的 device_id（用于恢复出厂 / 重新注册）。 */
esp_err_t lx_identity_clear_device_id(void);

#ifdef __cplusplus
}
#endif
