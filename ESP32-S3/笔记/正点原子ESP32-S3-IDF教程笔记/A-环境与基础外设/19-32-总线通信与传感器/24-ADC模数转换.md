---
title: 第24章 ADC模数转换
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - ADC
  - 模数转换
  - 电压采集
aliases:
  - ADC模数转换
  - 模拟量采集
  - 第24章
---

# 第24章 ADC模数转换

## 概述

本章介绍 ESP32-S3 的 ADC（Analog-to-Digital Converter，模数转换器）模块。ADC 可以将模拟电压信号转换为数字量，是嵌入式系统中传感器数据采集的核心功能。通过 ADC，ESP32-S3 可以读取各种模拟传感器的数据，如温度、光照、电位器等。

> [!note] 前置知识
> 学习本章前，建议了解基本的模拟电路知识。显示部分可以结合 [[22-SPI-LCD]] 或 [[21-IIC-OLED]] 来实现采集数据的可视化。

---

## 一、ADC原理

### 1.1 模数转换过程

ADC 将连续的模拟信号转换为离散的数字信号，包含三个步骤：

1. **采样（Sampling）**：按固定时间间隔对模拟信号进行取值
2. **量化（Quantizing）**：将采样值映射到有限的离散电平上
3. **编码（Encoding）**：将量化后的电平转换为二进制数字

```
模拟信号:  ~~~/\~~~/\~~~~
采样:      |  |  |  |  |  |
量化:      2  5  3  7  4  6
编码:     0010 0101 0011 0111 0100 0110
```

### 1.2 ADC关键参数

| 参数 | 说明 |
|------|------|
| 分辨率 | ADC 的位数，决定可区分的最小电压变化 |
| 采样率 | 每秒采样次数（Hz） |
| 量程 | 可测量的电压范围 |
| 精度 | 实际测量值与真实值的偏差 |

---

## 二、ESP32-S3的ADC资源

### 2.1 ADC通道

ESP32-S3 内置 ==2个 ADC 模块==：

| ADC模块 | 通道数 | 分辨率 | 可用通道 |
|---------|--------|--------|---------|
| ==ADC1== | ==7通道== | ==12位== | GPIO1~GPIO7 |
| ADC2 | 10通道 | 12位 | GPIO8~GPIO20（部分不可用） |

> [!warning] ADC2限制
> ==当 Wi-Fi 模块启用时，ADC2 不可用！== 这是因为 ADC2 和 Wi-Fi 模块共享某些硬件资源。如果应用需要同时使用 Wi-Fi 和 ADC，请==只使用 ADC1==。

### 2.2 ADC分辨率

ESP32-S3 的 ADC 默认分辨率为 ==12位==，输出范围 ==0~4095==：

```
分辨率: 12位
输出范围: 0 ~ 4095 (2^12 - 1)
```

> [!note] 可配置分辨率
> ESP32-S3 的 ADC 分辨率可以在 9位~12位之间配置（通过 `adc1_config_width()`），但 ESP-IDF 5.x 版本推荐使用 12位 分辨率以获得最佳精度。

### 2.3 ADC衰减设置

ADC 的衰减（Attenuation）设置决定了可测量的==最大输入电压==：

| 衰减值 | 量程 | 说明 |
|--------|------|------|
| `ADC_ATTEN_DB_0` | ==0 ~ 950mV== | 0dB衰减 |
| `ADC_ATTEN_DB_2_5` | ==0 ~ 1250mV== | 2.5dB衰减 |
| `ADC_ATTEN_DB_6` | ==0 ~ 1750mV== | 6dB衰减 |
| `ADC_ATTEN_DB_11` | ==0 ~ 3100mV== | 11dB衰减 |

> [!important] 输入电压保护
> ESP32-S3 的 GPIO 最大输入电压为 ==3.6V==。如果需要测量更高电压，必须使用==分压电路==将电压降到安全范围内。超过 3.6V 可能永久损坏芯片！

---

## 三、ADC校准

### 3.1 为什么需要校准

由于制造工艺的差异，每个 ESP32-S3 芯片的 ADC 特性曲线并不完全相同。如果不进行校准，测量结果可能存在较大偏差（可达数百毫伏）。

### 3.2 校准方法

ESP-IDF 提供两种校准方案：

| 校准方案 | 说明 | 精度 |
|---------|------|------|
| ==线性校准== | 使用两点校准，适合大多数场景 | 较好 |
| 曲线校准 | 使用特性曲线校准，精度更高 | 最佳 |

### 3.3 校准特性值（eFuse）

ESP32-S3 在出厂时会在 eFuse 中烧录 ADC 校准参数：

- **ADC1 的校准参数**：通常已烧录
- **ADC2 的校准参数**：部分批次可能未烧录

> [!tip] 校准参数检查
> 可以通过 `esp_adc_cal_check_efuse()` 检查 eFuse 中是否存在校准参数。如果不存在，仍可以使用默认值进行校准，但精度会降低。

---

## 四、关键API函数

### 4.1 ADC1通道配置

```c
#include "esp_adc/adc_oneshot.h"

/* 创建ADC1句柄 */
adc_oneshot_unit_handle_t adc1_handle;

adc_oneshot_unit_init_cfg_t init_config = {
    .unit_id = ADC_UNIT_1,
};
esp_err_t ret = adc_oneshot_new_unit(&init_config, &adc1_handle);
```

### 4.2 配置通道和衰减

```c
/* 配置ADC1通道（以GPIO4 / ADC1_CH3为例） */
adc_oneshot_chan_cfg_t config = {
    .atten = ADC_ATTEN_DB_11,      /* 11dB衰减，量程0~3100mV */
    .bitwidth = ADC_BITWIDTH_12,   /* 12位分辨率 */
};
ret = adc_oneshot_config_channel(adc1_handle, ADC_CHANNEL_3, &config);
```

### 4.3 读取原始值

```c
int raw_value;
ret = adc_oneshot_read(adc1_handle, ADC_CHANNEL_3, &raw_value);
printf("ADC raw value: %d\r\n", raw_value);  /* 范围: 0~4095 */
```

### 4.4 创建校准句柄

```c
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"

adc_cali_handle_t cali_handle;

/* 检查是否支持校准 */
bool cali_supported;
adc_cali_check_scheme(ADC_UNIT_1, ADC_CHANNEL_3, &cali_supported);

if (cali_supported) {
    adc_cali_line_fitting_config_t cali_config = {
        .unit_id = ADC_UNIT_1,
        .atten = ADC_ATTEN_DB_11,
        .bitwidth = ADC_BITWIDTH_12,
    };
    ret = adc_cali_create_scheme_line_fitting(&cali_config, &cali_handle);
}
```

### 4.5 原始值转电压

```c
int voltage_mv;
ret = adc_cali_raw_to_voltage(cali_handle, raw_value, &voltage_mv);
printf("Voltage: %d mV\r\n", voltage_mv);
```

### 4.6 释放资源

```c
/* 释放校准句柄 */
adc_cali_delete_scheme_line_fitting(cali_handle);

/* 释放ADC句柄 */
adc_oneshot_del_unit(adc1_handle);
```

### 4.7 旧版API（兼容参考）

> [!note] 旧版API
> ESP-IDF 4.x 使用旧版 ADC API，在 ESP-IDF 5.x 中仍可使用但已不推荐：

```c
/* 旧版API（ESP-IDF 4.x） */
adc1_config_width(ADC_WIDTH_BIT_12);
adc1_config_channel_atten(ADC1_CHANNEL_3, ADC_ATTEN_DB_11);
int raw = adc1_get_raw(ADC1_CHANNEL_3);

/* 旧版校准 */
esp_adc_cal_characteristics_t chars;
esp_adc_cal_characterize(ADC_UNIT_1, ADC_ATTEN_DB_11,
                         ADC_WIDTH_BIT_12, 1100, &chars);
uint32_t voltage = esp_adc_cal_raw_to_voltage(raw, &chars);
```

---

## 五、代码示例：ADC采集电压并显示

```c
#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"

static const char *TAG = "ADC_EXAMPLE";

#define ADC_CHANNEL     ADC_CHANNEL_3   /* GPIO4 */
#define ADC_UNIT        ADC_UNIT_1
#define ADC_ATTEN       ADC_ATTEN_DB_11
#define ADC_BITWIDTH    ADC_BITWIDTH_12
#define ADC_SAMPLES     64              /* 多次采样取平均 */

static adc_oneshot_unit_handle_t adc1_handle;
static adc_cali_handle_t cali_handle;

/**
 * @brief  初始化ADC
 */
void adc_init(void)
{
    /* 1. 创建ADC1单元 */
    adc_oneshot_unit_init_cfg_t init_config = {
        .unit_id = ADC_UNIT,
    };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&init_config, &adc1_handle));

    /* 2. 配置通道 */
    adc_oneshot_chan_cfg_t config = {
        .atten = ADC_ATTEN,
        .bitwidth = ADC_BITWIDTH,
    };
    ESP_ERROR_CHECK(adc_oneshot_config_channel(adc1_handle,
                                               ADC_CHANNEL, &config));

    /* 3. 创建校准句柄 */
    adc_cali_line_fitting_config_t cali_config = {
        .unit_id = ADC_UNIT,
        .atten = ADC_ATTEN,
        .bitwidth = ADC_BITWIDTH,
    };
    esp_err_t ret = adc_cali_create_scheme_line_fitting(&cali_config,
                                                         &cali_handle);
    if (ret == ESP_OK) {
        ESP_LOGI(TAG, "ADC calibration created");
    } else {
        ESP_LOGW(TAG, "ADC calibration not supported, using raw values");
    }
}

/**
 * @brief  多次采样取平均（减少噪声）
 */
int adc_read_average(uint8_t samples)
{
    int sum = 0;
    int raw;

    for (uint8_t i = 0; i < samples; i++) {
        adc_oneshot_read(adc1_handle, ADC_CHANNEL, &raw);
        sum += raw;
        vTaskDelay(pdMS_TO_TICKS(1));  /* 短暂延时 */
    }

    return sum / samples;
}

/**
 * @brief  获取校准后的电压值（mV）
 */
int adc_get_voltage_mv(void)
{
    int raw = adc_read_average(ADC_SAMPLES);
    int voltage_mv = 0;

    if (cali_handle != NULL) {
        adc_cali_raw_to_voltage(cali_handle, raw, &voltage_mv);
    } else {
        /* 无校准时使用简单线性转换 */
        voltage_mv = (raw * 3100) / 4095;
    }

    return voltage_mv;
}

void app_main(void)
{
    /* 1. 初始化ADC */
    adc_init();
    ESP_LOGI(TAG, "ADC initialized on channel %d", ADC_CHANNEL);

    /* 2. 循环采集并打印电压 */
    while (1) {
        int raw = adc_read_average(ADC_SAMPLES);
        int voltage_mv = adc_get_voltage_mv();

        ESP_LOGI(TAG, "ADC Raw: %d, Voltage: %d mV (%.3f V)",
                 raw, voltage_mv, voltage_mv / 1000.0f);

        vTaskDelay(pdMS_TO_TICKS(500));
    }
}
```

---

## 六、噪声处理与采样优化

### 6.1 ADC噪声来源

| 噪声来源 | 说明 |
|---------|------|
| 电源噪声 | 电源纹波耦合到ADC输入 |
| 数字噪声 | GPIO切换产生的干扰 |
| 外部电磁干扰 | 附近电路的电磁辐射 |
| ADC固有噪声 | ADC本身的量化噪声和非线性 |

### 6.2 噪声抑制方法

> [!tip] 多次采样取平均
> 最简单有效的降噪方法。对同一通道连续采样 N 次，取平均值：

```c
/* 64次采样取平均 */
int adc_read_filtered(void)
{
    int sum = 0;
    for (int i = 0; i < 64; i++) {
        int raw;
        adc_oneshot_read(adc1_handle, ADC_CHANNEL, &raw);
        sum += raw;
    }
    return sum / 64;
}
```

> [!tip] 硬件滤波
> - 在 ADC 输入端并联一个 ==0.1uF 电容== 到地
> - 使用 ==RC低通滤波器==（如 1kΩ + 0.1uF，截止频率约 1.6kHz）
> - 使用独立的 ==LDO供电==，减少电源噪声

> [!tip] 中值滤波
> 对采样值排序后取中值，可以有效去除偶发的尖峰噪声：

```c
/* 中值滤波 */
int adc_read_median(void)
{
    int samples[5];
    for (int i = 0; i < 5; i++) {
        adc_oneshot_read(adc1_handle, ADC_CHANNEL, &samples[i]);
    }

    /* 简单排序（冒泡） */
    for (int i = 0; i < 4; i++) {
        for (int j = 0; j < 4 - i; j++) {
            if (samples[j] > samples[j + 1]) {
                int tmp = samples[j];
                samples[j] = samples[j + 1];
                samples[j + 1] = tmp;
            }
        }
    }

    return samples[2];  /* 返回中值 */
}
```

---

## 七、注意事项

> [!warning] Wi-Fi与ADC2冲突
> ==Wi-Fi 开启时，ADC2 完全不可用！== 如果你的应用需要同时使用 Wi-Fi 和 ADC，必须使用 ADC1（GPIO1~GPIO7）。尝试在 Wi-Fi 运行时使用 ADC2 将返回错误。

> [!warning] 输入电压范围
> - 11dB 衰减时最大输入约 3100mV
> - GPIO 绝对最大电压为 ==3.6V==
> - 测量更高电压必须使用分压电路

> [!warning] ADC非线性
> ESP32-S3 的 ADC 在不同衰减设置下的非线性特性不同。在接近量程上下限时，非线性最为明显。建议：
> - 测量范围选在量程的 ==20%~80%== 之间
> - 使用出厂校准参数进行校准

> [!important] ADC采样率限制
> ADC 的采样率不宜过高。ESP32-S3 的 ADC 在 12 位分辨率下，实际可用的采样率约为：
> - ADC1 单通道：约 83ksps
> - 多通道切换时，需要额外的稳定时间

> [!note] ADC与DMA
> ESP-IDF 5.x 支持通过 DMA 进行 ADC 连续采样（`adc_continuous` API），适合需要高速采样的应用场景（如音频采集）。

---

## 八、总结

| 项目 | 内容 |
|------|------|
| ADC模块 | ADC1（7通道）、ADC2（10通道） |
| 分辨率 | 12位（0~4095） |
| 最大量程 | 3100mV（11dB衰减） |
| 校准方法 | 线性校准（推荐）、曲线校准 |
| 噪声处理 | 多次平均、硬件滤波、中值滤波 |
| 关键限制 | Wi-Fi开启时ADC2不可用 |
| 关键API | `adc_oneshot_read()`, `adc_cali_raw_to_voltage()` |

---

**导航**

上一篇：[[23-RTC实时时钟]] | 下一篇：[[25-IIC-AP3216C]]
