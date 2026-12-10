/**
 * @file    stm32f103_min.h
 * @brief   STM32F103C8T6 最小寄存器定义
 *
 * 只声明本工程用到的外设，不依赖 CMSIS / HAL，保证零外部依赖即可编译。
 * 后续要上 HAL 或加外设时，再替换成 STM32CubeF1 的完整头文件。
 */

#ifndef STM32F103_MIN_H
#define STM32F103_MIN_H

#include <stdint.h>

/* ---------------- RCC ---------------- */
#define RCC_BASE            0x40021000UL
#define RCC_CR              (*(volatile uint32_t *)(RCC_BASE + 0x00UL))
#define RCC_CFGR            (*(volatile uint32_t *)(RCC_BASE + 0x04UL))
#define RCC_APB2ENR         (*(volatile uint32_t *)(RCC_BASE + 0x18UL))

#define RCC_APB2ENR_AFIOEN  (1UL << 0)
#define RCC_APB2ENR_IOPAEN  (1UL << 2)
#define RCC_APB2ENR_IOPBEN  (1UL << 3)
#define RCC_APB2ENR_IOPCEN  (1UL << 4)
#define RCC_APB2ENR_USART1EN (1UL << 14)

/* ---------------- GPIO ---------------- */
typedef struct {
    volatile uint32_t CRL;   /* 0x00  Px0-Px7   模式配置 */
    volatile uint32_t CRH;   /* 0x04  Px8-Px15  模式配置 */
    volatile uint32_t IDR;   /* 0x08  输入数据 */
    volatile uint32_t ODR;   /* 0x0C  输出数据 */
    volatile uint32_t BSRR;  /* 0x10  位设置/复位（低16置位，高16复位） */
    volatile uint32_t BRR;   /* 0x14  位复位 */
    volatile uint32_t LCKR;  /* 0x18  配置锁定 */
} GPIO_TypeDef;

#define GPIOA               ((GPIO_TypeDef *)0x40010800UL)
#define GPIOB               ((GPIO_TypeDef *)0x40010C00UL)
#define GPIOC               ((GPIO_TypeDef *)0x40011000UL)

/* ---------------- SysTick ---------------- */
#define SYST_CSR            (*(volatile uint32_t *)0xE000E010UL)
#define SYST_RVR            (*(volatile uint32_t *)0xE000E014UL)
#define SYST_CVR            (*(volatile uint32_t *)0xE000E018UL)

#define SYST_CSR_ENABLE     (1UL << 0)
#define SYST_CSR_TICKINT    (1UL << 1)
#define SYST_CSR_CLKSOURCE  (1UL << 2)
#define SYST_CSR_COUNTFLAG  (1UL << 16)

#endif /* STM32F103_MIN_H */
