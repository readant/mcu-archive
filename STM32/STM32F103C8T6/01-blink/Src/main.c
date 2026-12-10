/**
 ******************************************************************************
 * @file    main.c
 * @brief   PC13 闪烁 —— 验证工具链与构建流程的最小工程
 *
 * 目标芯片 : STM32F103C8T6（64 KB Flash / 20 KB RAM，Cortex-M3）
 * 系统时钟 : 复位后默认 HSI 8 MHz，本工程未开 PLL
 * 板载 LED : PC13（蓝板/Blue Pill 常见接法，低电平点亮）
 *
 * 换板子时只改下面三个宏：LED_PORT_ID / LED_PIN / LED_ACTIVE_LOW。
 ******************************************************************************
 */

#include <stdint.h>
#include "stm32f103_min.h"

#define CPU_HZ          8000000UL   /* HSI 8 MHz，未开 PLL */
#define LED_PORT_ID     2           /* 0 = GPIOA, 1 = GPIOB, 2 = GPIOC */
#define LED_PIN         13U
#define LED_ACTIVE_LOW  1           /* 1 = 低电平点亮（蓝板），0 = 高电平点亮 */

#if LED_PORT_ID == 0
  #define LED_PORT      GPIOA
  #define LED_CLK       RCC_APB2ENR_IOPAEN
#elif LED_PORT_ID == 1
  #define LED_PORT      GPIOB
  #define LED_CLK       RCC_APB2ENR_IOPBEN
#elif LED_PORT_ID == 2
  #define LED_PORT      GPIOC
  #define LED_CLK       RCC_APB2ENR_IOPCEN
#else
  #error "LED_PORT_ID 只能是 0 / 1 / 2"
#endif

#if LED_PIN < 8
  #define LED_CR        CRL
  #define LED_SHIFT     (LED_PIN * 4U)
#else
  #define LED_CR        CRH
  #define LED_SHIFT     ((LED_PIN - 8U) * 4U)
#endif

static void delay_ms(uint32_t ms)
{
    SYST_RVR = (CPU_HZ / 1000UL) - 1UL;
    SYST_CVR = 0UL;
    SYST_CSR = SYST_CSR_ENABLE | SYST_CSR_CLKSOURCE;

    while (ms--) {
        while ((SYST_CSR & SYST_CSR_COUNTFLAG) == 0UL) {
            /* 等待 1 ms 过去 */
        }
    }

    SYST_CSR = 0UL;
}

static void led_init(void)
{
    /* 1. 打开 GPIO 端口时钟 */
    RCC_APB2ENR |= LED_CLK;

    /* 2. 配置为推挽输出 2 MHz：MODE = 10，CNF = 00 */
    LED_PORT->LED_CR &= ~(0xFUL << LED_SHIFT);
    LED_PORT->LED_CR |=  (0x2UL << LED_SHIFT);
}

static void led_write(int on)
{
    if (LED_ACTIVE_LOW) {
        on = !on;
    }

    if (on) {
        LED_PORT->BSRR = (1UL << LED_PIN);          /* 置高 */
    } else {
        LED_PORT->BSRR = (1UL << (LED_PIN + 16U));  /* 拉低 */
    }
}

int main(void)
{
    led_init();

    for (;;) {
        led_write(1);
        delay_ms(500);
        led_write(0);
        delay_ms(500);
    }
}
