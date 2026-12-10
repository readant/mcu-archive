/**
 * @file    lx_mqtt.c
 * @brief   MQTT 客户端实现（见 lx_mqtt.h）
 */

#include <stdio.h>
#include <string.h>

#include "esp_log.h"
#include "mqtt_client.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

#include "lx_mqtt.h"

static const char *TAG = "lx_mqtt";

#define MAX_SUBS        6
#define TOPIC_MAX       96
#define RX_BUF_SIZE     1024

static esp_mqtt_client_handle_t s_client = NULL;
static volatile bool s_connected = false;

static lx_mqtt_msg_cb_t  s_msg_cb = NULL;
static void             *s_msg_user = NULL;
static lx_mqtt_conn_cb_t s_conn_cb = NULL;
static void             *s_conn_user = NULL;

static uint32_t s_connects = 0;
static uint32_t s_rx = 0;
static uint32_t s_bad = 0;

/* 订阅表：连接成功后按此表重订，保证重连不丢订阅（见头文件说明）。 */
static struct {
    char topic[TOPIC_MAX];
    int  qos;
} s_subs[MAX_SUBS];
static int s_sub_count = 0;
static SemaphoreHandle_t s_lock = NULL;

/* 接收缓冲：MQTT 消息可能分片到达，需要跨回调累积。 */
static char   s_rx_buf[RX_BUF_SIZE];
static size_t s_rx_len = 0;
static char   s_rx_topic[TOPIC_MAX];

static void lock_init(void)
{
    if (s_lock == NULL) {
        s_lock = xSemaphoreCreateMutex();
    }
}

/* ------------------------------------------------------------------------- */
/* 接收处理                                                                  */
/* ------------------------------------------------------------------------- */

static void dispatch_message(const char *topic, const char *json, size_t len)
{
    lx_msg_t msg;
    if (!lx_proto_parse(json, len, &msg)) {
        s_bad++;
        /* 版本不兼容与结构非法都会走到这里。前者是演进中的正常现象，
         * 后者才是缺陷——两者都计数，靠日志区分。 */
        ESP_LOGW(TAG, "丢弃非法/不兼容消息（%u 字节, topic=%s）",
                 (unsigned)len, topic);
        return;
    }
    s_rx++;
    if (s_msg_cb != NULL) {
        s_msg_cb(topic, &msg, s_msg_user);
    }
    lx_msg_free(&msg);
}

static void handle_data_event(esp_mqtt_event_handle_t e)
{
    if (e->current_data_offset == 0) {
        s_rx_len = 0;
        if (e->topic_len > 0) {
            size_t n = (size_t)e->topic_len;
            if (n >= sizeof(s_rx_topic)) {
                n = sizeof(s_rx_topic) - 1;
            }
            memcpy(s_rx_topic, e->topic, n);
            s_rx_topic[n] = '\0';
        }
    }

    size_t off = (size_t)e->current_data_offset;
    size_t dlen = (size_t)e->data_len;
    if (off + dlen + 1 > sizeof(s_rx_buf)) {
        ESP_LOGW(TAG, "消息过大，丢弃（%u 字节）", (unsigned)e->total_data_len);
        s_rx_len = 0;
        return;
    }
    memcpy(s_rx_buf + off, e->data, dlen);
    s_rx_len = off + dlen;

    if (s_rx_len >= (size_t)e->total_data_len) {
        s_rx_buf[s_rx_len] = '\0';
        dispatch_message(s_rx_topic, s_rx_buf, s_rx_len);
        s_rx_len = 0;
    }
}

/* ------------------------------------------------------------------------- */
/* 事件回调                                                                  */
/* ------------------------------------------------------------------------- */

static void resubscribe_all(esp_mqtt_client_handle_t c)
{
    if (s_lock != NULL) {
        xSemaphoreTake(s_lock, portMAX_DELAY);
    }
    for (int i = 0; i < s_sub_count; i++) {
        esp_mqtt_client_subscribe(c, s_subs[i].topic, s_subs[i].qos);
        ESP_LOGI(TAG, "已订阅 %s (qos=%d)", s_subs[i].topic, s_subs[i].qos);
    }
    if (s_lock != NULL) {
        xSemaphoreGive(s_lock);
    }
}

static void on_mqtt_event(void *args, esp_event_base_t base, int32_t id, void *data)
{
    (void)args;
    (void)base;
    esp_mqtt_event_handle_t e = (esp_mqtt_event_handle_t)data;

    switch ((esp_mqtt_event_id_t)id) {
    case MQTT_EVENT_CONNECTED:
        s_connected = true;
        s_connects++;
        ESP_LOGI(TAG, "已连接 broker（第 %u 次）", (unsigned)s_connects);
        /* ★ 每次（重）连都重订一遍 —— 订阅随会话丢失，这是最常见的静默失联原因 */
        resubscribe_all(e->client);
        if (s_conn_cb != NULL) {
            s_conn_cb(true, s_conn_user);
        }
        break;

    case MQTT_EVENT_DISCONNECTED:
        s_connected = false;
        ESP_LOGW(TAG, "与 broker 断开，等待自动重连…");
        if (s_conn_cb != NULL) {
            s_conn_cb(false, s_conn_user);
        }
        break;

    case MQTT_EVENT_DATA:
        handle_data_event(e);
        break;

    case MQTT_EVENT_ERROR:
        if (e->error_handle != NULL) {
            ESP_LOGE(TAG, "MQTT 错误 type=%d tls=%d sock_errno=%d",
                     (int)e->error_handle->error_type,
                     (int)e->error_handle->esp_tls_last_esp_err,
                     (int)e->error_handle->esp_transport_sock_errno);
        }
        break;

    case MQTT_EVENT_SUBSCRIBED:
    case MQTT_EVENT_PUBLISHED:
    case MQTT_EVENT_BEFORE_CONNECT:
    default:
        break;
    }
}

/* ------------------------------------------------------------------------- */
/* 对外接口                                                                  */
/* ------------------------------------------------------------------------- */

esp_err_t lx_mqtt_start(const char *uri, const char *client_id,
                        const char *lwt_topic, const char *lwt_payload)
{
    if (uri == NULL || client_id == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    lock_init();
    lx_mqtt_stop();

    esp_mqtt_client_config_t cfg = { 0 };
    cfg.broker.address.uri      = uri;
    cfg.credentials.client_id   = client_id;
    cfg.session.keepalive       = 30;         /* 与 broker 的 max_keepalive 匹配 */
    cfg.network.reconnect_timeout_ms = 2000;  /* 断开后 2s 重试一次 */
    cfg.network.timeout_ms      = 10000;

    if (lwt_topic != NULL && lwt_payload != NULL) {
        cfg.session.last_will.topic   = lwt_topic;
        cfg.session.last_will.msg     = lwt_payload;
        cfg.session.last_will.msg_len = strlen(lwt_payload);
        cfg.session.last_will.qos     = 1;
        cfg.session.last_will.retain  = 1;    /* retained：看板订阅即得，不必等下一次心跳 */
    }

    s_client = esp_mqtt_client_init(&cfg);
    if (s_client == NULL) {
        ESP_LOGE(TAG, "esp_mqtt_client_init 失败");
        return ESP_FAIL;
    }
    ESP_ERROR_CHECK(esp_mqtt_client_register_event(
        s_client, ESP_EVENT_ANY_ID, on_mqtt_event, NULL));

    esp_err_t err = esp_mqtt_client_start(s_client);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "启动 MQTT 客户端失败: %s", esp_err_to_name(err));
        esp_mqtt_client_destroy(s_client);
        s_client = NULL;
        return err;
    }
    ESP_LOGI(TAG, "MQTT 客户端已启动 → %s (client_id=%s, lwt=%s)",
             uri, client_id, (lwt_topic != NULL) ? "on" : "off");
    return ESP_OK;
}

void lx_mqtt_stop(void)
{
    if (s_client != NULL) {
        esp_mqtt_client_stop(s_client);
        esp_mqtt_client_destroy(s_client);
        s_client = NULL;
    }
    s_connected = false;
}

bool lx_mqtt_connected(void)
{
    return s_connected;
}

esp_err_t lx_mqtt_subscribe(const char *topic, int qos)
{
    if (topic == NULL || topic[0] == '\0') {
        return ESP_ERR_INVALID_ARG;
    }
    lock_init();

    if (s_lock != NULL) {
        xSemaphoreTake(s_lock, portMAX_DELAY);
    }
    /* 已订过则只更新 qos，不重复登记 */
    for (int i = 0; i < s_sub_count; i++) {
        if (strcmp(s_subs[i].topic, topic) == 0) {
            s_subs[i].qos = qos;
            if (s_lock != NULL) {
                xSemaphoreGive(s_lock);
            }
            if (s_connected && s_client != NULL) {
                esp_mqtt_client_subscribe(s_client, topic, qos);
            }
            return ESP_OK;
        }
    }
    if (s_sub_count >= MAX_SUBS) {
        if (s_lock != NULL) {
            xSemaphoreGive(s_lock);
        }
        ESP_LOGE(TAG, "订阅表已满（%d 条），无法订阅 %s", MAX_SUBS, topic);
        return ESP_ERR_NO_MEM;
    }
    strncpy(s_subs[s_sub_count].topic, topic, TOPIC_MAX - 1);
    s_subs[s_sub_count].topic[TOPIC_MAX - 1] = '\0';
    s_subs[s_sub_count].qos = qos;
    s_sub_count++;
    if (s_lock != NULL) {
        xSemaphoreGive(s_lock);
    }

    if (s_connected && s_client != NULL) {
        esp_mqtt_client_subscribe(s_client, topic, qos);
    }
    return ESP_OK;
}

int lx_mqtt_publish(const char *topic, const char *payload, int qos, bool retain)
{
    if (s_client == NULL || topic == NULL || payload == NULL) {
        return -1;
    }
    return esp_mqtt_client_publish(s_client, topic, payload,
                                   (int)strlen(payload), qos, retain ? 1 : 0);
}

void lx_mqtt_set_msg_cb(lx_mqtt_msg_cb_t cb, void *user)
{
    s_msg_cb = cb;
    s_msg_user = user;
}

void lx_mqtt_set_conn_cb(lx_mqtt_conn_cb_t cb, void *user)
{
    s_conn_cb = cb;
    s_conn_user = user;
}

uint32_t lx_mqtt_connect_count(void) { return s_connects; }
uint32_t lx_mqtt_rx_count(void)      { return s_rx; }
uint32_t lx_mqtt_bad_msg_count(void) { return s_bad; }
