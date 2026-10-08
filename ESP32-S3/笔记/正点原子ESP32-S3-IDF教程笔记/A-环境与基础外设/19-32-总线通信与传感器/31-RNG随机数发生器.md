---
title: 第31章 RNG随机数发生器
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - RNG
  - 随机数
  - 硬件随机数
aliases:
  - RNG
  - 随机数发生器
  - 硬件随机数
---

# 第31章 RNG随机数发生器

## 概述

ESP32-S3内置了==硬件随机数发生器（RNG, Random Number Generator）==，能够生成真正的随机数（True Random Number）。与伪随机数不同，硬件随机数基于物理噪声源生成，具有更好的随机性和不可预测性，适用于==加密==、==密钥生成==、==安全认证==等场景。

## 核心知识点

### 1. 随机数类型

| 类型 | 特点 | 来源 |
|------|------|------|
| ==真随机数== | 不可预测、不可重复 | 硬件噪声源 |
| 伪随机数 | 可预测、可重复（给定种子） | 算法生成 |

> [!important] 真随机数 vs 伪随机数
> ESP32-S3的RNG是==真随机数发生器==，基于内部的物理噪声源（如热噪声）生成随机数。相比 `rand()` 等伪随机数函数，RNG生成的随机数==不可预测==，安全性更高。

### 2. ESP32-S3 RNG特性

| 特性 | 说明 |
|------|------|
| 随机源 | 内部==物理噪声源== |
| 输出位宽 | ==32位==无符号整数 |
| API | `esp_random()` |
| 启动阶段 | 需要调用 `bootloader_random_enable()` |
| 应用场景 | 加密、密钥生成、安全认证、随机抽样 |

### 3. 随机数应用场景

- **加密通信**：生成加密密钥、初始化向量（IV）
- **安全认证**：生成挑战值（Challenge）、令牌（Token）
- **数据随机化**：避免固定模式的数据传输
- **游戏应用**：随机事件、概率计算
- **采样与测试**：随机抽样、蒙特卡洛模拟

## 关键API函数

### esp_random()

生成一个32位随机数。

```c
uint32_t esp_random(void);
```

> [!tip] 使用说明
> - 返回值为 `uint32_t`（0 ~ 4294967295）
> - 内部自动调用 `bootloader_random_enable()` 确保随机源可用
> - 线程安全，可在多个任务中同时调用

### bootloader_random_enable() / bootloader_random_disable()

在启动阶段使能/禁用随机数发生器。

```c
void bootloader_random_enable(void);
void bootloader_random_disable(void);
```

> [!note] 启动阶段随机数
> 在==bootloader阶段==，如果需要使用随机数（例如生成加密密钥），必须先调用 `bootloader_random_enable()`。在正常应用程序中，`esp_random()` 会自动处理。

### esp_fill_random()

填充指定长度的随机数据缓冲区。

```c
void esp_fill_random(void *buf, size_t len);
```

## 代码示例

### 生成随机数

```c
#include "esp_random.h"
#include "esp_log.h"
#include <stdio.h>

static const char *TAG = "RNG";

/**
 * @brief 生成并打印随机数
 */
void random_number_demo(void)
{
    // 1. 生成32位随机数
    uint32_t rand_val = esp_random();
    ESP_LOGI(TAG, "32位随机数: %u (0x%08X)", rand_val, rand_val);

    // 2. 生成指定范围的随机数（0~99）
    uint32_t rand_0_99 = esp_random() % 100;
    ESP_LOGI(TAG, "0~99随机数: %u", rand_0_99);

    // 3. 生成指定范围的随机数（min~max）
    uint32_t min_val = 1000;
    uint32_t max_val = 9999;
    uint32_t rand_range = min_val + (esp_random() % (max_val - min_val + 1));
    ESP_LOGI(TAG, "%u~%u随机数: %u", min_val, max_val, rand_range);

    // 4. 生成随机浮点数（0.0~1.0）
    float rand_float = (float)esp_random() / (float)UINT32_MAX;
    ESP_LOGI(TAG, "0.0~1.0随机浮点数: %.6f", rand_float);
}
```

### 生成随机密钥

```c
#include "esp_random.h"
#include "esp_log.h"
#include <string.h>

#define KEY_LENGTH 32

/**
 * @brief 生成随机十六进制密钥字符串
 * @param key_buf 输出缓冲区
 * @param key_len 密钥长度（字节）
 */
void generate_random_key(uint8_t *key_buf, size_t key_len)
{
    esp_fill_random(key_buf, key_len);
}

/**
 * @brief 打印十六进制密钥
 */
void print_hex_key(const char *label, uint8_t *key, size_t len)
{
    char hex_str[len * 2 + 1];
    for (size_t i = 0; i < len; i++) {
        sprintf(hex_str + i * 2, "%02X", key[i]);
    }
    hex_str[len * 2] = '\0';
    ESP_LOGI(TAG, "%s: %s", label, hex_str);
}

void key_generation_demo(void)
{
    uint8_t key[KEY_LENGTH];

    // 生成32字节（256位）随机密钥
    generate_random_key(key, KEY_LENGTH);
    print_hex_key("256位随机密钥", key, KEY_LENGTH);

    // 生成16字节（128位）随机密钥
    uint8_t key_128[16];
    generate_random_key(key_128, 16);
    print_hex_key("128位随机密钥", key_128, 16);
}
```

### 随机数统计测试

```c
#include "esp_random.h"
#include "esp_log.h"

#define TEST_COUNT 10000

/**
 * @brief 简单的随机数均匀性测试
 */
void random_uniformity_test(void)
{
    uint32_t buckets[10] = {0};

    // 生成大量随机数并统计分布
    for (int i = 0; i < TEST_COUNT; i++) {
        uint32_t val = esp_random() % 10;
        buckets[val]++;
    }

    ESP_LOGI(TAG, "=== 随机数均匀性测试（%d次） ===", TEST_COUNT);
    for (int i = 0; i < 10; i++) {
        float percent = (float)buckets[i] / TEST_COUNT * 100.0f;
        ESP_LOGI(TAG, "  数字 %d: %u 次 (%.1f%%)", i, buckets[i], percent);
    }
}
```

## 注意事项

> [!warning] 伪随机数函数
> 标准 C 库的 `rand()` 和 `srand()` 是==伪随机数==，不应用于安全相关场景。ESP32-S3的安全应用应使用 `esp_random()`。

> [!important] 随机数质量
> ESP32-S3的硬件RNG经过NIST统计测试套件验证，满足==密码学安全==要求。但在极端情况下（如刚上电），前几个随机数可能质量略低。

> [!note] bootloader阶段
> 在bootloader阶段使用随机数时，需要手动调用 `bootloader_random_enable()`。在正常应用程序中，`esp_random()` 已自动处理。

> [!tip] 随机数范围
> `esp_random()` 返回 `uint32_t`（0~4294967295）。如果需要更小范围的随机数，使用==取模运算==（`%`），但注意取模可能导致轻微的分布偏差。

## 相关链接

- [[30-DHT11温湿度传感器]] — 上一章内容
- [[32-IIC-QMA6100P]] — 下一章：IIC驱动QMA6100P三轴加速度计

---

> 上一篇：[[30-DHT11温湿度传感器]] | 下一篇：[[32-IIC-QMA6100P]]
