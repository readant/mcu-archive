/**
 * @file    lx_wifi.c
 * @brief   WiFi STA 连接 + 指数退避重连
 *
 * 重连刻意用 **esp_timer 一次性定时器**而不是在事件回调里 vTaskDelay：
 * 事件回调运行在系统事件任务上，在里面睡眠会阻塞其它事件（含 HTTP 相关事件）。
 */

#include <string.h>
#include "esp_log.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"

#include "lx_wifi.h"
#include "wifi_config.h"

static const char *TAG = "lx_wifi";

#define CONNECTED_BIT       BIT0
#define RECONNECT_MIN_MS    1000
#define RECONNECT_MAX_MS    30000

/* ---------------------------------------------------------------------------
 * 可选：固定 IP
 *
 * 由 wifi_config.h 提供（不定义则用 DHCP）。IP 依赖具体的路由器/热点环境，
 * 属于环境相关配置，和凭据一起放在 gitignored 的 wifi_config.h 中。
 *
 * 用法（wifi_config.h 内）：
 *     #define WIFI_USE_STATIC_IP   1
 *     #define WIFI_STATIC_IP       "192.168.137.50"
 *     #define WIFI_STATIC_NETMASK  "255.255.255.0"
 *     #define WIFI_STATIC_GATEWAY  "192.168.137.1"
 * ------------------------------------------------------------------------- */
#ifndef WIFI_USE_STATIC_IP
#define WIFI_USE_STATIC_IP 0
#endif

#if WIFI_USE_STATIC_IP
#ifndef WIFI_STATIC_IP
#error "启用 WIFI_USE_STATIC_IP 时必须同时定义 WIFI_STATIC_IP"
#endif
#ifndef WIFI_STATIC_NETMASK
#define WIFI_STATIC_NETMASK "255.255.255.0"
#endif
#ifndef WIFI_STATIC_GATEWAY
#define WIFI_STATIC_GATEWAY "192.168.137.1"
#endif
#endif

static EventGroupHandle_t  s_eg;
static esp_timer_handle_t  s_retry_timer;
static esp_netif_t        *s_sta_netif;
static bool                s_connected   = false;
static char                s_ip[16]      = "0.0.0.0";
static int8_t              s_rssi        = 0;
static uint32_t            s_reconnects  = 0;
static uint32_t            s_backoff_ms  = RECONNECT_MIN_MS;

static void retry_cb(void *arg)
{
    (void)arg;
    ESP_LOGI(TAG, "发起重连…");
    esp_wifi_connect();
}

static void on_wifi_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    (void)arg;

    if (base == WIFI_EVENT) {
        switch (id) {
        case WIFI_EVENT_STA_START:
            esp_wifi_connect();
            break;

        case WIFI_EVENT_STA_CONNECTED:
            ESP_LOGI(TAG, "已关联 AP，等待分配 IP…");
#if WIFI_USE_STATIC_IP
            /* 静态 IP 模式下没有 DHCP 交互，GOT_IP 事件不保证送达，
             * 这里直接按配置置位，避免上层一直空等。 */
            snprintf(s_ip, sizeof(s_ip), "%s", WIFI_STATIC_IP);
            s_connected  = true;
            s_backoff_ms = RECONNECT_MIN_MS;
            ESP_LOGI(TAG, "静态 IP 生效: %s", s_ip);
            xEventGroupSetBits(s_eg, CONNECTED_BIT);
#endif
            break;

        case WIFI_EVENT_STA_DISCONNECTED: {
            wifi_event_sta_disconnected_t *e = (wifi_event_sta_disconnected_t *)data;
            s_connected = false;
            s_rssi = 0;
            strncpy(s_ip, "0.0.0.0", sizeof(s_ip));
            xEventGroupClearBits(s_eg, CONNECTED_BIT);
            s_reconnects++;

            ESP_LOGW(TAG, "断开 reason=%d，%ums 后重连（累计 %u 次）",
                     e->reason, (unsigned)s_backoff_ms, (unsigned)s_reconnects);

            if (s_retry_timer != NULL) {
                esp_timer_stop(s_retry_timer);
                esp_timer_start_once(s_retry_timer, (uint64_t)s_backoff_ms * 1000ULL);
            } else {
                esp_wifi_connect();
            }

            /* 指数退避：1s → 2s → 4s … 封顶 30s */
            s_backoff_ms = (s_backoff_ms * 2 > RECONNECT_MAX_MS) ? RECONNECT_MAX_MS
                                                                : s_backoff_ms * 2;
            break;
        }

        default:
            break;
        }

    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *e = (ip_event_got_ip_t *)data;
        snprintf(s_ip, sizeof(s_ip), IPSTR, IP2STR(&e->ip_info.ip));
        s_connected  = true;
        s_backoff_ms = RECONNECT_MIN_MS;     /* 连上了就把退避重置 */
        ESP_LOGI(TAG, "拿到 IP: %s", s_ip);
        xEventGroupSetBits(s_eg, CONNECTED_BIT);
    }
}

esp_err_t lx_wifi_start(void)
{
    s_eg = xEventGroupCreate();
    if (s_eg == NULL) {
        return ESP_ERR_NO_MEM;
    }

    const esp_timer_create_args_t targs = {
        .callback = retry_cb,
        .name     = "lx_wifi_retry",
    };
    ESP_ERROR_CHECK(esp_timer_create(&targs, &s_retry_timer));

    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    s_sta_netif = esp_netif_create_default_wifi_sta();

#if WIFI_USE_STATIC_IP
    {
        esp_netif_ip_info_t ip_info = { 0 };
        bool parsed = (esp_netif_str_to_ip4(WIFI_STATIC_IP, &ip_info.ip) == ESP_OK)
                   && (esp_netif_str_to_ip4(WIFI_STATIC_NETMASK, &ip_info.netmask) == ESP_OK)
                   && (esp_netif_str_to_ip4(WIFI_STATIC_GATEWAY, &ip_info.gw) == ESP_OK);
        if (!parsed) {
            ESP_LOGE(TAG, "静态 IP 配置格式非法");
            return ESP_ERR_INVALID_ARG;
        }
        /* 必须先停掉 DHCP 客户端，否则地址会被 DHCP 结果覆盖。
         * 返回值可忽略：此处可能本来就是 STOPPED 状态。 */
        esp_netif_dhcpc_stop(s_sta_netif);
        ESP_ERROR_CHECK(esp_netif_set_ip_info(s_sta_netif, &ip_info));
        ESP_LOGI(TAG, "已配置静态 IP %s / %s，网关 %s",
                 WIFI_STATIC_IP, WIFI_STATIC_NETMASK, WIFI_STATIC_GATEWAY);
    }
#endif

    wifi_init_config_t init_cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&init_cfg));

    ESP_ERROR_CHECK(esp_event_handler_instance_register(
        WIFI_EVENT, ESP_EVENT_ANY_ID, on_wifi_event, NULL, NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(
        IP_EVENT, IP_EVENT_STA_GOT_IP, on_wifi_event, NULL, NULL));

    wifi_config_t wc = { 0 };
    strncpy((char *)wc.sta.ssid,     WIFI_SSID,     sizeof(wc.sta.ssid) - 1);
    strncpy((char *)wc.sta.password, WIFI_PASSWORD, sizeof(wc.sta.password) - 1);
    wc.sta.threshold.authmode = WIFI_AUTH_WPA_WPA2_PSK;
    wc.sta.pmf_cfg.capable    = true;
    wc.sta.pmf_cfg.required   = false;

    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wc));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));   /* 关省电，降低 HTTP 往返抖动 */

    ESP_LOGI(TAG, "STA 已启动，目标 SSID: %s", WIFI_SSID);
    return ESP_OK;
}

esp_err_t lx_wifi_wait_connected(uint32_t timeout_ms)
{
    if (s_eg == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    EventBits_t bits = xEventGroupWaitBits(s_eg, CONNECTED_BIT, pdFALSE, pdTRUE,
                                           pdMS_TO_TICKS(timeout_ms));
    return (bits & CONNECTED_BIT) ? ESP_OK : ESP_ERR_TIMEOUT;
}

bool lx_wifi_connected(void)
{
    return s_connected;
}

void lx_wifi_get_ip_str(char *out, size_t out_len)
{
    if (out == NULL || out_len == 0) {
        return;
    }
    strncpy(out, s_ip, out_len - 1);
    out[out_len - 1] = '\0';
}

int8_t lx_wifi_rssi(void)
{
    if (!s_connected) {
        return 0;
    }
    wifi_ap_record_t ap;
    if (esp_wifi_sta_get_ap_info(&ap) == ESP_OK) {
        s_rssi = ap.rssi;
    }
    return s_rssi;
}

uint32_t lx_wifi_reconnect_count(void)
{
    return s_reconnects;
}
