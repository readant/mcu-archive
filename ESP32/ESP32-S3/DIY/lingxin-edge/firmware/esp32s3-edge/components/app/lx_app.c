/**
 * @file    lx_app.c
 * @brief   设备业务编排实现（见 lx_app.h）
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cJSON.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "lx_app.h"
#include "lx_audio_out.h"
#include "lx_http.h"
#include "lx_identity.h"
#include "lx_lcd.h"
#include "lx_mqtt.h"
#include "lx_proto.h"
#include "lx_state.h"
#include "lx_wifi.h"
#include "wifi_config.h"

static const char *TAG = "lx_app";

/* ------------------------------------------------------------------------- */
/* 配置                                                                      */
/* ------------------------------------------------------------------------- */

/** 节点角色（caps.role）。本固件是显示节点；M5 的播报节点会改这里。 */
#define LX_APP_ROLE     "display"
#define LX_APP_FW       "0.2.0"

/**
 * MQTT broker 地址。默认指向**热点网关**——PC 开移动热点时本机就是 192.168.137.1，
 * broker 与 bridge 都跑在同一台 PC 上，因此这是最省事的默认值。
 * 需要改时在 gitignored 的 wifi_config.h 里定义 MQTT_BROKER_URI 覆盖。
 *
 * 端口用 1884 而非 1883：PC 上 Mosquitto 的 **Windows 服务**占用 1883 且只监听回环，
 * 若两端用同一端口会出现"设备连上了、PC 却收不到"的隐性故障（详见
 * Lingxin/iot/mqtt/mosquitto.dev.conf 的说明）。
 */
#ifndef MQTT_BROKER_URI
#define MQTT_BROKER_URI "mqtt://192.168.137.1:1884"
#endif

#define STATUS_BAR_H    16
#define HB_DEFAULT_S    10

/* ------------------------------------------------------------------------- */
/* 状态                                                                      */
/* ------------------------------------------------------------------------- */

static char     s_device_id[LX_DEVICE_ID_LEN] = { 0 };
static bool     s_registered = false;
static TaskHandle_t s_task = NULL;
static volatile bool s_need_switch = false;
static volatile bool s_need_redraw = false;

static uint32_t s_seq = 0;
static int      s_hb_interval = HB_DEFAULT_S;
static uint32_t s_last_hb_s = 0;
static uint32_t s_sign_count = 0;

/** 最近一次被要求播报的 word_id，供按键"重播"使用（0 表示还没有）。 */
static uint16_t s_last_word_id = 0;

static uint32_t now_s(void)
{
    return (uint32_t)(xTaskGetTickCount() / configTICK_RATE_HZ);
}

/* ------------------------------------------------------------------------- */
/* 屏幕状态条                                                                */
/* ------------------------------------------------------------------------- */

static uint16_t state_color(lx_state_t s)
{
    switch (s) {
    case LX_STATE_ONLINE:       return LX_GREEN;
    case LX_STATE_CONNECTING:
    case LX_STATE_PROVISION:    return LX_YELLOW;
    case LX_STATE_RECONNECTING:
    case LX_STATE_DEGRADED:     return LX_YELLOW;
    case LX_STATE_OFFLINE:      return LX_RED;
    case LX_STATE_BOOT:
    default:                    return LX_GRAY;
    }
}

void lx_app_redraw_statusbar(void)
{
    lx_state_t st = lx_state_get();
    lx_lcd_fill(0, 0, LX_LCD_WIDTH, STATUS_BAR_H, state_color(st));

    char buf[48];
    const char *id = (s_device_id[0] != '\0') ? s_device_id : lx_identity_chip_id();
    snprintf(buf, sizeof(buf), "%s %s", lx_state_str(st), id);
    /* 深色底 + 白字，保证在任意状态色上都可读 */
    lx_lcd_text(2, 2, buf, (st == LX_STATE_ONLINE) ? LX_BLACK : LX_WHITE);
}

static void on_state_changed(lx_state_t old_s, lx_state_t new_s, void *user)
{
    (void)old_s;
    (void)user;
    ESP_LOGI(TAG, "状态 → %s", lx_state_str(new_s));
    /* 回调可能来自 MQTT 任务；直接画屏有并发风险，
     * 但 lx_lcd 内部只做 SPI 写入，实践中是安全的。为稳妥起见仍打上刷新标志。 */
    s_need_redraw = true;
}

/* ------------------------------------------------------------------------- */
/* 出站                                                                      */
/* ------------------------------------------------------------------------- */

static void publish_register(void)
{
    const char *chip = lx_identity_chip_id();
    cJSON *p = lx_payload_register(chip, LX_APP_ROLE, LX_APP_FW,
                                   LX_LCD_WIDTH, LX_LCD_HEIGHT, false);
    char *json = lx_proto_build(LX_TYPE_REGISTER, chip, s_seq++, p);
    if (json == NULL) {
        return;
    }
    lx_mqtt_publish(LX_TOPIC_REGISTER, json, 1, false);
    ESP_LOGI(TAG, "已发送注册（chip_id=%s, role=%s）", chip, LX_APP_ROLE);
    free(json);
}

static void publish_status(void)
{
    char ip[16];
    lx_wifi_get_ip_str(ip, sizeof(ip));

    cJSON *p = lx_payload_status(lx_state_str(lx_state_get()), ip, lx_wifi_rssi(),
                                 now_s(), lx_http_frame_count(),
                                 (uint32_t)esp_get_free_heap_size(),
                                 lx_identity_chip_id());
    char *json = lx_proto_build(LX_TYPE_STATUS, s_device_id, s_seq++, p);
    if (json == NULL) {
        return;
    }
    char topic[TOPIC_MAX_LEN];
    lx_topic_status(topic, sizeof(topic), s_device_id);
    /* retain=true：服务端/看板新订阅时立刻拿到当前状态，无需等下一次心跳 */
    lx_mqtt_publish(topic, json, 1, true);
    free(json);
}

/* ------------------------------------------------------------------------- */
/* 入站                                                                      */
/* ------------------------------------------------------------------------- */

static void on_msg(const char *topic, const lx_msg_t *msg, void *user)
{
    (void)topic;
    (void)user;

    if (strcmp(msg->type, LX_TYPE_CMD_CONFIG) == 0) {
        cJSON *did = cJSON_GetObjectItemCaseSensitive(msg->payload, "device_id");
        if (cJSON_IsString(did) && did->valuestring[0] != '\0') {
            /* 服务端分配了身份。存 NVS 并请求换身份重连——
             * 注意不能在当前回调里直接重启 MQTT（会自锁），只置标志。 */
            if (lx_identity_save_device_id(did->valuestring) == ESP_OK) {
                strncpy(s_device_id, did->valuestring, sizeof(s_device_id) - 1);
                s_device_id[sizeof(s_device_id) - 1] = '\0';
                s_need_switch = true;
                if (s_task != NULL) {
                    xTaskNotifyGive(s_task);
                }
            }
        }
        cJSON *hb = cJSON_GetObjectItemCaseSensitive(msg->payload, "heartbeat_s");
        if (cJSON_IsNumber(hb)) {
            int v = (int)cJSON_GetNumberValue(hb);
            if (v >= 2 && v <= 3600) {
                s_hb_interval = v;
            }
        }
        return;
    }

    if (strcmp(msg->type, LX_TYPE_SIGN_DETECTED) == 0) {
        cJSON *w   = cJSON_GetObjectItemCaseSensitive(msg->payload, "word");
        cJSON *wid = cJSON_GetObjectItemCaseSensitive(msg->payload, "word_id");
        cJSON *cf  = cJSON_GetObjectItemCaseSensitive(msg->payload, "conf");
        s_sign_count++;
        ESP_LOGI(TAG, "识别事件 #%u: word=%s word_id=%d conf=%.2f",
                 (unsigned)s_sign_count,
                 cJSON_IsString(w) ? w->valuestring : "?",
                 cJSON_IsNumber(wid) ? (int)cJSON_GetNumberValue(wid) : -1,
                 cJSON_IsNumber(cf) ? cJSON_GetNumberValue(cf) : 0.0);
        /* M2 只建立通道并计数：词条是中文，屏上不做渲染（判据："终端只做
         * 我有的硬件能直接做的事"）。真正的卡片仍由 PC 端渲染后走 HTTP 下发。
         * M3 起这里会按 word_id 查预生成音频包并播报。 */
        return;
    }

    if (strcmp(msg->type, LX_TYPE_CMD_AUDIO) == 0) {
        cJSON *wid = cJSON_GetObjectItemCaseSensitive(msg->payload, "word_id");
        if (cJSON_IsNumber(wid)) {
            uint16_t id = (uint16_t)cJSON_GetNumberValue(wid);
            s_last_word_id = id;
            /* ⚠️ 这里**只入队、不播放**：本回调运行在 MQTT 任务上下文，
             * 而 i2s_channel_write() 是阻塞的（等 DMA 腾空间，一次播报可达数百毫秒）。
             * 在此直接播放会把 MQTT 任务堵住——心跳发不出去、连接可能被判超时。
             * 真正的播放由 audio 组件自己的任务完成。 */
            esp_err_t err = lx_audio_out_play(id);
            if (err != ESP_OK) {
                ESP_LOGW(TAG, "播报入队失败 word_id=%u: %s", (unsigned)id,
                         esp_err_to_name(err));
            }
        } else {
            ESP_LOGW(TAG, "cmd.audio 缺少 word_id");
        }
        return;
    }

    if (strcmp(msg->type, LX_TYPE_CMD_DISPLAY) == 0) {
        cJSON *w = cJSON_GetObjectItemCaseSensitive(msg->payload, "word");
        ESP_LOGI(TAG, "收到显示命令 word=%s（卡片仍走 HTTP 通道下发）",
                 cJSON_IsString(w) ? w->valuestring : "?");
        return;
    }
}

static void on_conn(bool connected, void *user)
{
    (void)user;
    if (!connected) {
        lx_state_t st = lx_state_get();
        if (st == LX_STATE_ONLINE || st == LX_STATE_CONNECTING) {
            lx_state_set(LX_STATE_RECONNECTING);
        }
        return;
    }

    if (s_registered) {
        lx_state_set(LX_STATE_ONLINE);
        publish_status();
    } else {
        /* 引导阶段：连上就发注册，等回执 */
        lx_state_set(LX_STATE_PROVISION);
        publish_register();
    }
}

/* ------------------------------------------------------------------------- */
/* 身份切换                                                                  */
/* ------------------------------------------------------------------------- */

static void activate_registered_identity(void)
{
    lx_state_set(LX_STATE_CONNECTING);

    char lwt_topic[TOPIC_MAX_LEN];
    lx_topic_status(lwt_topic, sizeof(lwt_topic), s_device_id);
    /* 遗嘱 payload 必须在连接前构造好：它是握手的一部分 */
    cJSON *lp = lx_payload_status("OFFLINE", "", 0, 0, 0, 0, lx_identity_chip_id());
    char *lwt = lx_proto_build(LX_TYPE_STATUS, s_device_id, 0, lp);

    lx_mqtt_start(MQTT_BROKER_URI, s_device_id, lwt_topic, lwt);
    free(lwt);

    /* 订阅在"启动时登记、连接时下发"，重连后由 lx_mqtt 自动重订 */
    lx_mqtt_subscribe(LX_TOPIC_SIGN, 1);
    char cmdw[TOPIC_MAX_LEN];
    lx_topic_cmd_wildcard(cmdw, sizeof(cmdw), s_device_id);
    lx_mqtt_subscribe(cmdw, 1);

    ESP_LOGI(TAG, "以 device_id=%s 建立正式连接", s_device_id);
}

static void start_bootstrap(void)
{
    lx_state_set(LX_STATE_PROVISION);
    const char *chip = lx_identity_chip_id();
    /* 引导连接：client_id 用 chip_id，不设遗嘱（此时还没有正式主题身份）。
     * 它的唯一使命是发注册、收 device_id。 */
    lx_mqtt_start(MQTT_BROKER_URI, chip, NULL, NULL);
    char cmdw[TOPIC_MAX_LEN];
    lx_topic_cmd_wildcard(cmdw, sizeof(cmdw), chip);
    lx_mqtt_subscribe(cmdw, 1);
    ESP_LOGI(TAG, "以 chip_id=%s 建立引导连接，等待服务端分配 device_id", chip);
}

/* ------------------------------------------------------------------------- */
/* 按键（板载 BOOT 键 = GPIO0）                                               */
/* ------------------------------------------------------------------------- */

#define BTN_GPIO        GPIO_NUM_0
/** 连续 N 次采样一致才认账。app_task 周期 100 ms → 去抖约 300 ms。 */
#define BTN_DEBOUNCE    3

static void button_init(void)
{
    gpio_config_t cfg = {
        .pin_bit_mask = 1ULL << BTN_GPIO,
        .mode         = GPIO_MODE_INPUT,
        .pull_up_en   = GPIO_PULLUP_ENABLE,     /* 板载 BOOT 键按下接 GND，故按下=低 */
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type    = GPIO_INTR_DISABLE,      /* 轮询即可，不占用中断资源 */
    };
    gpio_config(&cfg);
}

static void button_poll(void)
{
    static int stable = 1;      /* 初值=松开 */
    static int cnt = 0;

    int cur = gpio_get_level(BTN_GPIO);
    if (cur == stable) {
        cnt = 0;
        return;
    }
    if (++cnt < BTN_DEBOUNCE) {
        return;                 /* 还没稳定，继续观察 */
    }
    int prev = stable;
    stable = cur;
    cnt = 0;

    if (prev == 1 && cur == 0) {
        /* 下降沿 = 按下。功能：重播最近一次收到的词条。
         * 用途很实际——现场演示时听不清，按一下再听一遍，不必重新打手语。 */
        if (s_last_word_id != 0) {
            ESP_LOGI(TAG, "按键：重播 word_id=%u", (unsigned)s_last_word_id);
            lx_audio_out_play(s_last_word_id);
        } else {
            ESP_LOGI(TAG, "按键：暂无可重播的词");
        }
    }
}

/* ------------------------------------------------------------------------- */
/* 任务                                                                      */
/* ------------------------------------------------------------------------- */

static void app_task(void *arg)
{
    (void)arg;
    for (;;) {
        /* 100 ms 周期：既够按键去抖，也让心跳/状态刷新足够及时。
         * 需要立即响应事件时由 xTaskNotifyGive 提前唤醒。 */
        ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(100));

        button_poll();

        if (s_need_switch) {
            s_need_switch = false;
            lx_mqtt_stop();                 /* 换身份必须重建客户端 */
            activate_registered_identity();
            s_registered = true;
        }

        if (s_need_redraw) {
            s_need_redraw = false;
            lx_app_redraw_statusbar();
        }

        uint32_t t = now_s();
        if (s_registered && lx_mqtt_connected() && (t - s_last_hb_s) >= (uint32_t)s_hb_interval) {
            s_last_hb_s = t;
            publish_status();
        }
    }
}

esp_err_t lx_app_start(void)
{
    lx_identity_init();
    button_init();
    /* 音频输出（M3）：ES8388 + I2S + 播放任务。
     * 放在这里而不是 main.c —— 音频是"应用能力"，与 MQTT/状态机同属 app 编排层。
     * 失败不阻断启动：可能只是还没换 TFT 的 CS 引脚，设备仍应可被观测与管理。 */
    lx_audio_out_init();
    lx_state_set_callback(on_state_changed, NULL);
    lx_mqtt_set_msg_cb(on_msg, NULL);
    lx_mqtt_set_conn_cb(on_conn, NULL);

    if (xTaskCreate(app_task, "lx_app", 4096, NULL, 5, &s_task) != pdPASS) {
        ESP_LOGE(TAG, "创建 app 任务失败");
        return ESP_ERR_NO_MEM;
    }

    if (lx_identity_load_device_id(s_device_id, sizeof(s_device_id)) == ESP_OK) {
        s_registered = true;
        ESP_LOGI(TAG, "NVS 中已有身份，直接使用 device_id=%s", s_device_id);
        activate_registered_identity();
    } else {
        start_bootstrap();
    }
    return ESP_OK;
}

const char *lx_app_device_id(void)
{
    return s_device_id;
}

bool lx_app_registered(void)
{
    return s_registered;
}

uint32_t lx_app_sign_count(void)
{
    return s_sign_count;
}
