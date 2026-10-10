/**
 ****************************************************************************************************
 * @file        my_spi.h
 * @author      正点原子团队(ALIENTEK)
 * @version     V1.0
 * @date        2025-01-01
 * @brief       MYSPI驱动代码
 * @license     Copyright (c) 2020-2032, 广州市星翼电子科技有限公司
 ****************************************************************************************************
 * @attention
 *
  * 实验平台:正点原子 ESP32-S3 开发板
 * 在线视频:www.yuanzige.com
 * 技术论坛:www.openedv.com
 * 公司网址:www.alientek.com
 * 购买地址:openedv.taobao.com
 *
 ****************************************************************************************************
 */

#ifndef __MY_SPI_H
#define __MY_SPI_H

#include <unistd.h>
#include "driver/sdspi_host.h"
#include "driver/spi_common.h"
#include "esp_err.h"

/* SPI驱动管脚
 * ⚠️ 本项目改动：TFT 为杜邦线接法，实测 SCK=18 / MOSI=16（原版走板载排针 12/11）。
 *    依据：lingxin-edge/docs/01-wiring-and-pins.md
 *
 *    注意：LCD 的 SCLK / MOSI 由 **SPI 总线**决定，而不是由 spilcd.h 决定。
 *          所以改引脚必须改这里——只改 spilcd.h 的 CS / DC 是不够的。
 *          MISO 保持 13（本项目的 TFT 不使用 MISO，该脚留给板载 SD 卡）。 */
#define SPI_SCLK_PIN        GPIO_NUM_18
#define SPI_MOSI_PIN        GPIO_NUM_16
#define SPI_MISO_PIN        GPIO_NUM_13
/* 总线设备引脚定义 */
#define SD_CS_PIN           GPIO_NUM_2
/* SPI端口 */
#define MY_SPI_HOST         SPI2_HOST
/* 设备句柄 */
extern spi_device_handle_t MY_SD_Handle;   /* SD卡句柄 */

/* 函数声明 */
esp_err_t my_spi_init(void);    /* SPI初始化 */

#endif
