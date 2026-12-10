/**
 * @file    lx_mqtt.h
 * @brief   MQTT 客户端 —— 业务主干（对应 05-deepening-design.md §3.1/§3.7）
 *
 * 设计边界：本组件**只负责"收发"**，不理解业务语义。
 * 谁是 device_id、要不要注册、收到命令做什么，全部由 app 层决定。
 * 这样协议层与业务层解耦，两侧都可以单独替换/测试。
 *
 * 可靠性由三层共同保证（§3.7）：
 *   1. **QoS 1**——esp-mqtt 内部负责 PUBACK 重传
 *   2. **LWT**——连接时声明遗嘱，异常掉线由 broker 代发 OFFLINE
 *   3. **自动重连**——esp-mqtt 的 reconnect_timeout + 本组件的"重连后重新订阅"
 *
 * ⚠️ 与 PC 侧同一个坑：**订阅绑定在会话上**。
 * clean session 时每次重连都是新会话，若不重新订阅就会静默失联。
 * 因此订阅动作放在 `MQTT_EVENT_CONNECTED` 里，而不是启动时订一次。
 */

#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

#include "lx_proto.h"

#ifdef __cplusplus
extern "C" {
#endif

/** 收到一条已解析的消息。回调运行在 MQTT 任务上下文，**不要阻塞**。 */
typedef void (*lx_mqtt_msg_cb_t)(const char *topic, const lx_msg_t *msg, void *user);

/** 连接状态变化（true=已连接）。回调运行在 MQTT 任务上下文，不要阻塞。 */
typedef void (*lx_mqtt_conn_cb_t)(bool connected, void *user);

/**
 * @brief 启动 MQTT 客户端并连接 broker。
 *
 * @param uri         形如 `mqtt://192.168.137.1:1883`
 * @param client_id   MQTT 客户端 ID。**换身份需要重新调用本函数**——
 *                    client_id 与遗嘱主题都只能在创建时指定。
 * @param lwt_topic   遗嘱主题（通常为 `lingxin/dev/{id}/status`）
 * @param lwt_payload 遗嘱内容（一条 OFFLINE 状态的完整信封 JSON）。
 *                    传 NULL 表示不设遗嘱（引导阶段的临时连接用）。
 */
esp_err_t lx_mqtt_start(const char *uri, const char *client_id,
                        const char *lwt_topic, const char *lwt_payload);

/** 停止并销毁客户端（换身份、或需要重新配置时调用）。可重复调用。 */
void lx_mqtt_stop(void);

bool lx_mqtt_connected(void);

/**
 * @brief 订阅主题。
 *
 * 若当前已连接则立即下发；若未连接，则会记录到订阅表，
 * 在**每次**连接成功后（含重连）自动重订。
 */
esp_err_t lx_mqtt_subscribe(const char *topic, int qos);

/** 发布。`retain` 用于 status 类主题。返回消息 ID（<0 表示失败）。 */
int lx_mqtt_publish(const char *topic, const char *payload, int qos, bool retain);

void lx_mqtt_set_msg_cb(lx_mqtt_msg_cb_t cb, void *user);
void lx_mqtt_set_conn_cb(lx_mqtt_conn_cb_t cb, void *user);

/** 是否已向 broker 发出注册请求并收到回执（由 app 层维护，用于 /status） */
uint32_t lx_mqtt_connect_count(void);
uint32_t lx_mqtt_rx_count(void);
uint32_t lx_mqtt_bad_msg_count(void);

#ifdef __cplusplus
}
#endif
