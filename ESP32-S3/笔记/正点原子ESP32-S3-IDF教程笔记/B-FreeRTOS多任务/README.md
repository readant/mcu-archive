# 阶段 B · FreeRTOS 多任务

> 本篇是学习路线的**阶段 B**说明。
> 与 A/C/D 不同，FreeRTOS **没有正点原子教程的独立章节**，
> 它的主教材是仓库自有的 **18 个 FreeRTOS 例程**。

---

## 📌 为什么这里没有章节笔记

正点原子《ESP32-S3 使用指南》把 FreeRTOS 的概念**分散在各实验章节里**（如 LED 实验用 `vTaskDelay`），
但没有独立的"FreeRTOS 系统讲解"章节。

因此本阶段的系统学习材料在**代码例程**中：

```
../ESP-IDF-v5.3.x/02-扩展例程-IDF版/FreeRTOS/
```

---

## 📚 18 个实验（分 4 组）

| 组 | 实验 | 内容 |
| :--- | :--- | :--- |
| **1 任务基础** | 01–05 | 任务创建删除（动态/静态）、挂起恢复、列表项、时间片调度 |
| **2 队列** | 06–08 | 队列操作、队列集、队列集模拟事件标志位 |
| **3 信号量与同步** ⭐ | 09–12 | 二值信号量、计数信号量、**优先级翻转**、**互斥信号量** |
| **4 定时器/事件组/任务通知** | 13–18 | 软件定时器、事件标志组、任务通知模拟 4 种原语 |

> 📌 **第 3 组最值钱**：11（优先级翻转反例）→ 12（互斥量解决）要配套看。

---

## 🔑 核心 API 速查

| 概念 | API |
| :--- | :--- |
| 任务 | `xTaskCreate()` `xTaskCreateStatic()` `vTaskDelete()` `vTaskSuspend()` `vTaskResume()` |
| 队列 | `xQueueCreate()` `xQueueSend()` `xQueueReceive()` `xQueuePeek()` |
| 队列集 | `xQueueCreateSet()` `xQueueAddToSet()` `xQueueSelectFromSet()` |
| 二值/计数信号量 | `xSemaphoreCreateBinary()` `xSemaphoreCreateCounting()` `xSemaphoreGive()` `xSemaphoreTake()` |
| 互斥量 | `xSemaphoreCreateMutex()` `xSemaphoreCreateRecursiveMutex()` |
| 软件定时器 | `xTimerCreate()` `xTimerStart()` `xTimerStop()` |
| 事件组 | `xEventGroupCreate()` `xEventGroupSetBits()` `xEventGroupWaitBits()` |
| 任务通知 | `xTaskNotifyGive()` `ulTaskNotifyTake()` `xTaskNotify()` `xTaskNotifyWait()` |

---

## 🎯 吃透优先级翻转

**场景**：高优先级任务 H 与低优先级任务 L 抢同一资源（L 先拿到），此时中优先级任务 M 就绪。
- M 抢占 L → L 无法释放资源 → **H 被无限期阻塞**

**解法**：互斥量（Mutex）的**优先级继承**——H 阻塞时 L 临时继承 H 的优先级，
先干完活释放资源，M 就没法插队。

> 实验 11 是反例演示，实验 12 是解决方案，**两个对着看比读十页文档管用**。

---

## 🔗 相关

- [ESP32-S3 阶段总览](../../README.md)
- [笔记总索引](../README.md)（A/C/D 的章节笔记）
- [FreeRTOS 例程源码](../../ESP-IDF-v5.3.x/02-扩展例程-IDF版/FreeRTOS)
