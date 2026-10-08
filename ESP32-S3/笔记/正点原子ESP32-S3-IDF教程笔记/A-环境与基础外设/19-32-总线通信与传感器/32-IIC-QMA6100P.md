---
title: 第32章 IIC驱动QMA6100P三轴加速度计
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - I2C
  - QMA6100P
  - 加速度计
aliases:
  - QMA6100P
  - 三轴加速度计
  - IIC加速度计
---

# 第32章 IIC驱动QMA6100P三轴加速度计

## 概述

QMA6100P是一款==三轴数字加速度计==，通过==I2C接口==与ESP32-S3通信。它可以测量X、Y、Z三个方向的加速度，广泛应用于运动检测、姿态感知、振动监测等场景。

## 核心知识点

### 1. QMA6100P主要特性

| 特性 | 参数 |
|------|------|
| 轴数 | ==三轴==（X/Y/Z） |
| 测量范围 | ==±2g / ±4g / ±8g / ±16g==（可配置） |
| 分辨率 | 16位 |
| 通信接口 | I2C（最高400kHz） |
| 工作电压 | 1.62V ~ 3.6V |
| I2C地址 | 0x12 或 0x13（由SA0引脚决定） |
| 数据输出速率 | 1Hz ~ 1600Hz |
| 内置功能 | FIFO、运动检测、自由落体检测 |

> [!tip] g 的含义
> ==g== 是重力加速度单位，1g ≈ 9.8m/s²。±2g的测量范围意味着可以测量 -19.6 ~ +19.6 m/s² 的加速度。

### 2. I2C通信配置

| 参数 | 值 |
|------|------|
| I2C模式 | 标准模式（100kHz）或快速模式（400kHz） |
| SDA引脚 | 根据开发板配置 |
| SCL引脚 | 根据开发板配置 |
| 设备地址 | 0x12（SA0=0）或 0x13（SA0=1） |

### 3. 关键寄存器

| 寄存器地址 | 名称 | 说明 |
|-----------|------|------|
| 0x00 | BW_TCS | 带宽和数据输出速率 |
| 0x0F | RANGE | 测量范围选择 |
| 0x10 | DATA_X_L | X轴数据低字节 |
| 0x11 | DATA_X_H | X轴数据高字节 |
| 0x12 | DATA_Y_L | Y轴数据低字节 |
| 0x13 | DATA_Y_H | Y轴数据高字节 |
| 0x14 | DATA_Z_L | Z轴数据低字节 |
| 0x15 | DATA_Z_H | Z轴数据高字节 |

> [!important] 数据格式
> QMA6100P输出==16位有符号==数据，低字节在前（Little-Endian）。需要将高低字节组合后进行符号扩展。

### 4. 测量范围与灵敏度

| 范围设置 | RANGE寄存器值 | 灵敏度（LSB/g） |
|----------|--------------|-----------------|
| ±2g | 0x00 | 16384 |
| ±4g | 0x01 | 8192 |
| ±8g | 0x02 | 4096 |
| ±16g | 0x03 | 2048 |

## 关键API函数

> [!note] 复用I2C API
> QMA6100P没有专用驱动，使用ESP-IDF的==标准I2C驱动==进行通信。关键API包括：

### I2C主机驱动API

```c
// 创建I2C主机总线
esp_err_t i2c_new_master_bus(const i2c_master_bus_config_t *bus_config,
                              i2c_master_bus_handle_t *bus_handle);

// 添加I2C设备
esp_err_t i2c_master_bus_add_device(i2c_master_bus_handle_t bus_handle,
                                     const i2c_device_config_t *dev_config,
                                     i2c_master_dev_handle_t *dev_handle);

// I2C写操作
esp_err_t i2c_master_transmit(i2c_master_dev_handle_t dev_handle,
                               const uint8_t *write_buffer,
                               size_t write_size,
                               int32_t timeout_ms);

// I2C读操作
esp_err_t i2c_master_receive(i2c_master_dev_handle_t dev_handle,
                              uint8_t *read_buffer,
                              size_t read_size,
                              int32_t timeout_ms);

// I2C写后读操作
esp_err_t i2c_master_transmit_receive(i2c_master_dev_handle_t dev_handle,
                                       const uint8_t *write_buffer,
                                       size_t write_size,
                                       uint8_t *read_buffer,
                                       size_t read_size,
                                       int32_t timeout_ms);
```

## 代码示例

### QMA6100P三轴加速度读取

```c
#include "driver/i2c_master.h"
#include "esp_log.h"
#include <math.h>

static const char *TAG = "QMA6100P";

#define I2C_MASTER_SCL_IO    9          // I2C SCL引脚
#define I2C_MASTER_SDA_IO    8          // I2C SDA引脚
#define I2C_MASTER_FREQ_HZ   400000     // 400kHz
#define QMA6100P_ADDR        0x12       // I2C设备地址

// QMA6100P寄存器地址
#define QMA6100P_REG_RANGE   0x0F
#define QMA6100P_REG_BW_TCS  0x00
#define QMA6100P_REG_DATA_X_L 0x10
#define QMA6100P_REG_DATA_Y_L 0x12
#define QMA6100P_REG_DATA_Z_L 0x14

// 测量范围枚举
typedef enum {
    RANGE_2G  = 0x00,
    RANGE_4G  = 0x01,
    RANGE_8G  = 0x02,
    RANGE_16G = 0x03,
} qma6100p_range_t;

static i2c_master_bus_handle_t i2c_bus = NULL;
static i2c_master_dev_handle_t qma6100p_dev = NULL;
static float sensitivity = 16384.0f;  // 默认±2g灵敏度

/**
 * @brief 向QMA6100P写入寄存器
 */
esp_err_t qma6100p_write_reg(uint8_t reg_addr, uint8_t data)
{
    uint8_t write_buf[2] = {reg_addr, data};
    return i2c_master_transmit(qma6100p_dev, write_buf, 2, 100);
}

/**
 * @brief 从QMA6100P读取寄存器
 */
esp_err_t qma6100p_read_reg(uint8_t reg_addr, uint8_t *data)
{
    return i2c_master_transmit_receive(qma6100p_dev, &reg_addr, 1,
                                        data, 1, 100);
}

/**
 * @brief 读取多个寄存器
 */
esp_err_t qma6100p_read_regs(uint8_t reg_addr, uint8_t *buf, uint8_t len)
{
    return i2c_master_transmit_receive(qma6100p_dev, &reg_addr, 1,
                                        buf, len, 100);
}

/**
 * @brief 初始化I2C总线
 */
esp_err_t i2c_bus_init(void)
{
    i2c_master_bus_config_t bus_config = {
        .i2c_port = I2C_NUM_0,
        .sda_io_num = I2C_MASTER_SDA_IO,
        .scl_io_num = I2C_MASTER_SCL_IO,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };

    ESP_ERROR_CHECK(i2c_new_master_bus(&bus_config, &i2c_bus));

    i2c_device_config_t dev_config = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = QMA6100P_ADDR,
        .scl_speed_hz = I2C_MASTER_FREQ_HZ,
    };

    ESP_ERROR_CHECK(i2c_master_bus_add_device(i2c_bus, &dev_config,
                                                &qma6100p_dev));

    ESP_LOGI(TAG, "I2C总线初始化完成");
    return ESP_OK;
}

/**
 * @brief 初始化QMA6100P
 */
esp_err_t qma6100p_init(qma6100p_range_t range)
{
    // 1. 初始化I2C
    i2c_bus_init();

    // 2. 设置测量范围
    ESP_ERROR_CHECK(qma6100p_write_reg(QMA6100P_REG_RANGE, range));

    // 3. 设置数据输出速率（100Hz）
    ESP_ERROR_CHECK(qma6100p_write_reg(QMA6100P_REG_BW_TCS, 0x08));

    // 4. 更新灵敏度
    switch (range) {
        case RANGE_2G:  sensitivity = 16384.0f; break;
        case RANGE_4G:  sensitivity = 8192.0f;  break;
        case RANGE_8G:  sensitivity = 4096.0f;  break;
        case RANGE_16G: sensitivity = 2048.0f;  break;
    }

    ESP_LOGI(TAG, "QMA6100P初始化完成，测量范围: ±%dg",
             (1 << (range + 1)));
    return ESP_OK;
}

/**
 * @brief 读取三轴加速度数据
 */
void qma6100p_read_accel(float *ax, float *ay, float *az)
{
    uint8_t buf[6];

    // 从DATA_X_L开始连续读取6字节
    qma6100p_read_regs(QMA6100P_REG_DATA_X_L, buf, 6);

    // 组合高低字节（16位有符号数）
    int16_t raw_x = (int16_t)((buf[1] << 8) | buf[0]);
    int16_t raw_y = (int16_t)((buf[3] << 8) | buf[2]);
    int16_t raw_z = (int16_t)((buf[5] << 8) | buf[4]);

    // 转换为g值
    *ax = (float)raw_x / sensitivity;
    *ay = (float)raw_y / sensitivity;
    *az = (float)raw_z / sensitivity;
}

/**
 * @brief QMA6100P数据读取任务
 */
void qma6100p_task(void *pvParameters)
{
    // 初始化QMA6100P，设置为±4g范围
    qma6100p_init(RANGE_4G);

    float ax, ay, az;

    while (1) {
        qma6100p_read_accel(&ax, &ay, &az);

        ESP_LOGI(TAG, "加速度: X=%.3fg, Y=%.3fg, Z=%.3fg", ax, ay, az);

        vTaskDelay(pdMS_TO_TICKS(100));  // 100ms读取一次
    }
}

void app_main(void)
{
    xTaskCreate(qma6100p_task, "qma6100p", 4096, NULL, 5, NULL);
}
```

## 注意事项

> [!warning] I2C上拉电阻
| I2C总线必须连接==4.7kΩ上拉电阻==。如果开发板未集成上拉电阻，需要在外部SDA和SCL线上各接一个上拉电阻。

> [!note] 坐标系方向
> QMA6100P的X/Y/Z轴方向取决于芯片在PCB上的==安装方向==。实际使用时需要根据安装方向调整坐标映射。

> [!important] 数据对齐
| QMA6100P的加速度数据为==16位有符号数==，低字节在前。组合时注意字节顺序和符号扩展。

> [!tip] 校准
| 新传感器首次使用时建议进行==零偏校准==。在水平静止状态下读取数据，将各轴偏移量保存并在后续读取中减去。

## 相关链接

- [[31-RNG随机数发生器]] — 上一章内容
- [[33-RGB显示屏]] — 下一章：RGB显示屏实验

---

> 上一篇：[[31-RNG随机数发生器]] | 下一篇：[[33-RGB显示屏]]
