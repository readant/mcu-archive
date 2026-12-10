/**
 * @file    es8388.h
 * @brief   ES8388 音频 Codec 驱动（I2C 控制）
 *
 * 寄存器序列**依据正点原子官方例程 `30_music`**（`components/BSP/ES8388/es8388.c`
 * 与 `main/APP/AUDIO/wavplay.c`），不是凭空推断——音频 Codec 的寄存器配置错一位
 * 就表现为"没声音"或"电流声"，凭猜测写不可能收敛。
 *
 * 与官方实现的两处**有意差异**（都写在 .c 的注释里）：
 *   1. 官方 `es8388_init()` 在 `return 0` **之后**还有一段输出配置，属死代码；
 *      而真正让喇叭出声的配置在 `wavplay.c` 里（每次播放前调用）。
 *      本驱动把两者**合并进 `es8388_init()`** —— 我们的场景是"一次初始化、长期播放"。
 *   2. 官方写寄存器用 `do { ... } while (ret != ESP_OK)` **无限重试**；
 *      一旦 I2C 没接好会死循环。本驱动改为单次写入并返回错误。
 *
 * I2C 地址固定 0x10（ADCL/ADCR 接地时的默认地址）。
 */

#pragma once

#include <stdint.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/** ES8388 的 7 位 I2C 地址。 */
#define ES8388_I2C_ADDR     0x10

/** 音量上限（硬件寄存器范围 0~33）。 */
#define ES8388_VOL_MAX      33

/**
 * @brief 复位并完整初始化 ES8388，**含输出通道使能**。
 *
 * 可重复调用（幂等）。内部会确保 I2C 总线已初始化。
 */
esp_err_t es8388_init(void);

/** 直接写一个寄存器（调试用；正常流程用下面的语义化接口）。 */
esp_err_t es8388_write_reg(uint8_t reg, uint8_t val);

/** 读一个寄存器。 */
esp_err_t es8388_read_reg(uint8_t reg, uint8_t *out);

/**
 * @brief 设置输出音量（耳机 + 喇叭一起设）。
 * @param vol 0~33，超出会被截断。
 */
esp_err_t es8388_set_volume(uint8_t vol);

#ifdef __cplusplus
}
#endif
