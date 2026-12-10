/**
 * @file    lx_http.c
 * @brief   设备侧 HTTP 服务
 *
 * ★ 关于 multipart 解析的取舍（重要，请勿"顺手改成完整解析器"）：
 *   本设备**只接收一种负载**——PC 端渲染好的单张 JPEG 卡片。字段名固定为 upload。
 *   因此这里不做通用 multipart 解析，而是在请求体里定位 JPEG 的 SOI(FFD8) / EOI(FFD9)
 *   标记，取中间字节流交给解码器。
 *   理由：通用解析器要处理任意字段、任意顺序、多种编码，代码量与出错面都大得多，
 *         而本项目不存在第二种负载。若将来支持多字段（如 word_id + 图片），
 *         再换成解析器，并在此处更新注释。
 */

#include <string.h>
#include <stdlib.h>
#include "esp_log.h"
#include "esp_http_server.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "esp_system.h"

#include "lx_http.h"
#include "lx_app.h"
#include "lx_audio_out.h"
#include "lx_identity.h"
#include "lx_lcd.h"
#include "lx_mqtt.h"
#include "lx_state.h"
#include "lx_wifi.h"

static const char *TAG = "lx_http";

#define LX_FW_VERSION   "0.2.0"
#define LX_MAX_UPLOAD   (192 * 1024)     /* 卡片实测 7~15 KB，留足冗余 */

/** 音频包上限。分区有 4 MB，这里留一半余量：单次 HTTP 上传过大容易超时。 */
#define LX_MAX_AUDIO    (2 * 1024 * 1024)

/**
 * 设备对外显示名：优先用服务端分配的 device_id；
 * 首次上电尚未注册时退化为 chip_id（此时它还没有"社会身份"）。
 */
static const char *dev_name(void)
{
    const char *id = lx_app_device_id();
    return (id != NULL && id[0] != '\0') ? id : "unregistered";
}

static httpd_handle_t s_server;
static uint32_t s_frames;
static uint32_t s_last_ms;
static uint32_t s_min_ms = 0xFFFFFFFFu;
static uint32_t s_max_ms;

/* ------------------------------------------------------------------ */
/* 工具                                                               */
/* ------------------------------------------------------------------ */

/**
 * @brief 在原始请求体中定位一张 JPEG
 * @param out_len 输出：JPEG 字节数
 * @return JPEG 起始指针；找不到返回 NULL
 */
static const uint8_t *find_jpeg(const uint8_t *buf, size_t len, size_t *out_len)
{
    size_t start = SIZE_MAX;
    for (size_t i = 0; i + 1 < len; i++) {
        if (buf[i] == 0xFF && buf[i + 1] == 0xD8) {
            start = i;
            break;
        }
    }
    if (start == SIZE_MAX) {
        return NULL;
    }

    /* 从尾部找 EOI，可避开 JPEG 数据里偶发的 FFD9 字节对 */
    size_t end = SIZE_MAX;
    for (size_t j = len; j >= start + 2; j--) {
        if (buf[j - 2] == 0xFF && buf[j - 1] == 0xD9) {
            end = j;
            break;
        }
    }
    if (end == SIZE_MAX) {
        return NULL;
    }

    *out_len = end - start;
    return buf + start;
}

/* ------------------------------------------------------------------ */
/* 端点                                                               */
/* ------------------------------------------------------------------ */

static esp_err_t root_get(httpd_req_t *req)
{
    char ip[16];
    lx_wifi_get_ip_str(ip, sizeof(ip));

    char html[512];
    int n = snprintf(html, sizeof(html),
        "<!doctype html><html lang=\"zh\"><head><meta charset=\"utf-8\">"
        "<title>Lingxin Edge</title></head><body style=\"font-family:sans-serif\">"
        "<h2>Lingxin Edge &middot; 显示节点</h2>"
        "<p>device: %s</p><p>ip: %s</p><p>state: %s</p><p>frames: %u</p>"
        "<p>等待 bridge 推送识别卡片（POST /frame），"
        "业务主干走 MQTT（见 GET /status）…</p>"
        "</body></html>",
        dev_name(), ip, lx_state_str(lx_state_get()), (unsigned)s_frames);

    httpd_resp_set_type(req, "text/html; charset=utf-8");
    return httpd_resp_send(req, html, n);
}

static esp_err_t status_get(httpd_req_t *req)
{
    char ip[16];
    lx_wifi_get_ip_str(ip, sizeof(ip));

    /* 结构化状态：既能回答"设备是谁、在线多久、收了多少帧"，
     * 也覆盖 M2 新增的 MQTT 通道健康度（连接次数 / 收包 / 非法消息）。 */
    char json[896];
    int n = snprintf(json, sizeof(json),
        "{"
        "\"device\":\"%s\","
        "\"chip_id\":\"%s\","
        "\"fw\":\"%s\","
        "\"state\":\"%s\","
        "\"online\":%s,"
        "\"registered\":%s,"
        "\"ip\":\"%s\","
        "\"rssi\":%d,"
        "\"reconnects\":%u,"
        "\"uptime_s\":%lld,"
        "\"free_heap\":%u,"
        "\"free_psram\":%u,"
        "\"frames\":%u,"
        "\"last_ms\":%u,\"min_ms\":%u,\"max_ms\":%u,"
        "\"mqtt_connected\":%s,"
        "\"mqtt_connects\":%u,"
        "\"mqtt_rx\":%u,"
        "\"mqtt_bad\":%u,"
        "\"sign_events\":%u,"
        "\"audio_ready\":%s,"
        "\"audio_words\":%u,"
        "\"audio_rate\":%u"
        "}",
        dev_name(), lx_identity_chip_id(), LX_FW_VERSION,
        lx_state_str(lx_state_get()),
        lx_wifi_connected() ? "true" : "false",
        lx_app_registered() ? "true" : "false",
        ip, lx_wifi_rssi(),
        (unsigned)lx_wifi_reconnect_count(),
        (long long)(esp_timer_get_time() / 1000000),
        (unsigned)esp_get_free_heap_size(),
        (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
        (unsigned)s_frames,
        (unsigned)s_last_ms,
        (unsigned)(s_frames ? s_min_ms : 0),
        (unsigned)s_max_ms,
        lx_mqtt_connected() ? "true" : "false",
        (unsigned)lx_mqtt_connect_count(),
        (unsigned)lx_mqtt_rx_count(),
        (unsigned)lx_mqtt_bad_msg_count(),
        (unsigned)lx_app_sign_count(),
        lx_audio_out_ready() ? "true" : "false",
        (unsigned)lx_audio_out_word_count(),
        (unsigned)lx_audio_out_sample_rate());

    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, json, n);
}

static esp_err_t health_get(httpd_req_t *req)
{
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, "{\"status\":\"ok\"}", 15);
}

static esp_err_t frame_post(httpd_req_t *req)
{
    size_t total = req->content_len;
    if (total == 0) {
        httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "empty body");
        return ESP_FAIL;
    }
    if (total > LX_MAX_UPLOAD) {
        ESP_LOGW(TAG, "请求体过大: %u", (unsigned)total);
        httpd_resp_send_err(req, HTTPD_413_CONTENT_TOO_LARGE, "too large");
        return ESP_FAIL;
    }

    /* 优先放 PSRAM：不挤占 WiFi 协议栈需要的内部 RAM */
    uint8_t *buf = heap_caps_malloc(total, MALLOC_CAP_SPIRAM);
    if (buf == NULL) {
        buf = heap_caps_malloc(total, MALLOC_CAP_8BIT);
    }
    if (buf == NULL) {
        ESP_LOGE(TAG, "分配 %u 字节接收缓冲失败", (unsigned)total);
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "no mem");
        return ESP_FAIL;
    }

    size_t got = 0;
    while (got < total) {
        int r = httpd_req_recv(req, (char *)buf + got, total - got);
        if (r == HTTPD_SOCK_ERR_TIMEOUT) {
            continue;
        }
        if (r <= 0) {
            ESP_LOGE(TAG, "接收中断 @%u/%u (r=%d)", (unsigned)got, (unsigned)total, r);
            heap_caps_free(buf);
            httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "recv fail");
            return ESP_FAIL;
        }
        got += (size_t)r;
    }

    size_t jlen = 0;
    const uint8_t *jpg = find_jpeg(buf, got, &jlen);
    if (jpg == NULL) {
        ESP_LOGW(TAG, "在 %u 字节中未找到 JPEG 标记", (unsigned)got);
        heap_caps_free(buf);
        httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "no jpeg");
        return ESP_FAIL;
    }

    int64_t t0 = esp_timer_get_time();
    esp_err_t err = lx_lcd_show_jpeg(jpg, jlen);
    uint32_t ms = (uint32_t)((esp_timer_get_time() - t0) / 1000);
    heap_caps_free(buf);

    if (err != ESP_OK) {
        ESP_LOGE(TAG, "解码/刷屏失败: %s", esp_err_to_name(err));
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "decode fail");
        return ESP_FAIL;
    }

    s_frames++;
    s_last_ms = ms;
    if (ms < s_min_ms) s_min_ms = ms;
    if (ms > s_max_ms) s_max_ms = ms;
    ESP_LOGI(TAG, "#%u  %u B  →  显示耗时 %ums", (unsigned)s_frames, (unsigned)jlen, (unsigned)ms);

    /* 卡片是整屏图，刚把顶部的状态条盖掉了——重绘回来，
     * 保证"设备状态一眼可见"这条可观测性要求不被显示业务破坏。 */
    lx_app_redraw_statusbar();

    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_send(req, "OK\n", 3);
}

/* ------------------------------------------------------------------ */
/* 音频包上传（M3）                                                    */
/* ------------------------------------------------------------------ */

/**
 * @brief 接收预生成音频包并写入 flash 分区（`POST /audio`）。
 *
 * 分块策略：每次从 socket 取数据、累积到 `LX_AUDIO_CHUNK` 才写一次 flash。
 * 之所以要"攒够再写"，是因为 `esp_partition_write()` 要求 4 字节对齐，
 * 而 `httpd_req_recv()` 返回多少字节是不确定的——逐次直接写必然踩到未对齐。
 * 包本体在生成侧已填充到 4 字节对齐（见 iot/audio/pack.py），因此只要
 * 每块都是 4 的倍数，最后一块也自动对齐。
 */
static esp_err_t audio_post(httpd_req_t *req)
{
    const size_t total = req->content_len;
    const size_t CHUNK = 4096;

    if (total == 0) {
        httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "empty body");
        return ESP_FAIL;
    }
    if (total > LX_MAX_AUDIO) {
        ESP_LOGW(TAG, "音频包过大: %u（上限 %u）", (unsigned)total,
                 (unsigned)LX_MAX_AUDIO);
        httpd_resp_send_err(req, HTTPD_413_CONTENT_TOO_LARGE, "too large");
        return ESP_FAIL;
    }

    uint8_t *buf = heap_caps_malloc(CHUNK, MALLOC_CAP_SPIRAM);
    if (buf == NULL) {
        buf = malloc(CHUNK);
    }
    if (buf == NULL) {
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "no mem");
        return ESP_FAIL;
    }

    ESP_LOGI(TAG, "开始接收音频包 %u 字节…", (unsigned)total);

    size_t got = 0;     /* 已接收总字节 */
    size_t acc = 0;     /* 缓冲内已累积字节 */
    esp_err_t err = ESP_OK;

    while (got < total) {
        size_t want = CHUNK - acc;
        if (want > total - got) {
            want = total - got;
        }
        int r = httpd_req_recv(req, (char *)buf + acc, want);
        if (r == HTTPD_SOCK_ERR_TIMEOUT) {
            continue;
        }
        if (r <= 0) {
            ESP_LOGE(TAG, "接收中断 @%u/%u (r=%d)", (unsigned)got, (unsigned)total, r);
            err = ESP_FAIL;
            break;
        }
        acc += (size_t)r;
        got += (size_t)r;

        if (acc == CHUNK || got == total) {
            size_t wr = acc;
            /* 兜底：万一客户端发来的总长不是 4 的倍数，把尾巴补零到对齐 */
            while (wr % 4 != 0) {
                buf[wr++] = 0;
            }
            err = lx_audio_out_write_pack(buf, wr, got - acc, total);
            if (err != ESP_OK) {
                ESP_LOGE(TAG, "写入分区失败: %s", esp_err_to_name(err));
                break;
            }
            acc = 0;
        }
    }
    free(buf);

    if (err == ESP_OK) {
        err = lx_audio_out_finish_write();
    }
    if (err != ESP_OK) {
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "write fail");
        return ESP_FAIL;
    }

    char json[128];
    int n = snprintf(json, sizeof(json),
                     "{\"ok\":true,\"bytes\":%u,\"words\":%u,\"rate\":%u}\n",
                     (unsigned)total,
                     (unsigned)lx_audio_out_word_count(),
                     (unsigned)lx_audio_out_sample_rate());
    ESP_LOGI(TAG, "音频包已就位：%u 词 @ %u Hz",
             (unsigned)lx_audio_out_word_count(),
             (unsigned)lx_audio_out_sample_rate());
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, json, n);
}

/* ------------------------------------------------------------------ */
/* 启动                                                               */
/* ------------------------------------------------------------------ */

esp_err_t lx_http_start(void)
{
    httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
    cfg.max_uri_handlers = 8;
    cfg.stack_size       = 8192;      /* 处理器里会跑 JPEG 解码 */
    cfg.lru_purge_enable = true;

    ESP_ERROR_CHECK(httpd_start(&s_server, &cfg));

    httpd_uri_t uris[] = {
        { .uri = "/",       .method = HTTP_GET,  .handler = root_get   },
        { .uri = "/status", .method = HTTP_GET,  .handler = status_get },
        { .uri = "/health", .method = HTTP_GET,  .handler = health_get },
        { .uri = "/frame",  .method = HTTP_POST, .handler = frame_post },
        { .uri = "/audio",  .method = HTTP_POST, .handler = audio_post },
    };
    for (size_t i = 0; i < sizeof(uris) / sizeof(uris[0]); i++) {
        ESP_ERROR_CHECK(httpd_register_uri_handler(s_server, &uris[i]));
    }

    ESP_LOGI(TAG, "HTTP 服务已启动（/ /status /health /frame）");
    return ESP_OK;
}

uint32_t lx_http_frame_count(void)      { return s_frames; }
uint32_t lx_http_last_decode_ms(void)   { return s_last_ms; }
