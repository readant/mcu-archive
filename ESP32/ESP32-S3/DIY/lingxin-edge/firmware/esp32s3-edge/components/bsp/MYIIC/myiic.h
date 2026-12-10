/**
 * @file    myiic.h
 * @brief   I2C0 主机总线 —— 板载外设（ES8388 音频 Codec 等）的控制通道
 *
 * 引脚取自正点原子官方 IO 分配表：**SDA = GPIO41 / SCL = GPIO42**（I2C0）。
 * 这条总线同时挂着 XL9555 扩展 IO 与 ES8388，本项目只用后者。
 *
 * 与 TFT 的杜邦线接法（DC=7 / SCK=18 / MOSI=16 / CS=21）**没有任何重叠**，
 * 因此音频控制与显示可以共存。
 */

#pragma once

#include "driver/i2c_master.h"
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define MYIIC_PORT          I2C_NUM_0
#define MYIIC_SPEED_HZ      400000
#define MYIIC_SDA_PIN       GPIO_NUM_41
#define MYIIC_SCL_PIN       GPIO_NUM_42

/** I2C0 主总线句柄。ES8388 等设备挂载在这条总线上。 */
extern i2c_master_bus_handle_t g_i2c_bus;

/** 初始化 I2C0 主机总线。可重复调用（幂等）。 */
esp_err_t myiic_init(void);

#ifdef __cplusplus
}
#endif
