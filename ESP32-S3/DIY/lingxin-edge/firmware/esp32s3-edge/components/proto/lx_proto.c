/**
 * @file    lx_proto.c
 * @brief   设备侧协议层实现（见 lx_proto.h 的契约说明）
 *
 * 只用 IDF 自带的 cJSON（组件名 `json`），不引入额外依赖。
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "esp_random.h"
#include "esp_timer.h"

#include "lx_proto.h"

/* ------------------------------------------------------------------------- */
/* 内部工具                                                                  */
/* ------------------------------------------------------------------------- */

/** 安全复制字符串到固定缓冲，保证 '\0' 结尾。 */
static void copy_str(char *dst, size_t dst_len, const char *src)
{
    if (dst == NULL || dst_len == 0) {
        return;
    }
    if (src == NULL) {
        dst[0] = '\0';
        return;
    }
    strncpy(dst, src, dst_len - 1);
    dst[dst_len - 1] = '\0';
}

/** 取字符串字段；不存在或类型不符时返回 NULL。 */
static const char *get_str(cJSON *obj, const char *key)
{
    cJSON *item = cJSON_GetObjectItemCaseSensitive(obj, key);
    return cJSON_IsString(item) ? item->valuestring : NULL;
}

/**
 * 取整数字段。
 *
 * 注意：cJSON 里 `true` / `false` 是独立类型，`cJSON_IsNumber` 对它们返回 false，
 * 因此这里不需要额外排除布尔值 —— 与 PC 侧"bool 不算合法 seq"的规则一致。
 */
static bool get_int(cJSON *obj, const char *key, long long *out)
{
    cJSON *item = cJSON_GetObjectItemCaseSensitive(obj, key);
    if (!cJSON_IsNumber(item)) {
        return false;
    }
    *out = (long long)cJSON_GetNumberValue(item);
    return true;
}

/* ------------------------------------------------------------------------- */
/* 信封                                                                      */
/* ------------------------------------------------------------------------- */

void lx_proto_new_msg_id(char *out, size_t out_len)
{
    if (out == NULL || out_len < 13) {
        if (out != NULL && out_len > 0) {
            out[0] = '\0';
        }
        return;
    }
    /* 48 bit：与 PC 侧 uuid4().hex[:12] 的长度、字符集一致 */
    uint32_t hi = esp_random();
    uint32_t lo = esp_random() & 0xFFFFu;
    snprintf(out, out_len, "%08lx%04lx", (unsigned long)hi, (unsigned long)lo);
}

long long lx_proto_now_ms(void)
{
    /* 设备无 RTC / NTP，这里给出的是**自启动毫秒数**。
     * 它不能与 PC 侧的时间戳直接比较；跨设备的排序应以服务端接收时间与 seq 为准。 */
    return (long long)(esp_timer_get_time() / 1000);
}

char *lx_proto_build(const char *type, const char *src, uint32_t seq, cJSON *payload)
{
    cJSON *root = cJSON_CreateObject();
    if (root == NULL) {
        if (payload != NULL) {
            cJSON_Delete(payload);      /* 所有权已转移进来，失败时由本函数负责释放 */
        }
        return NULL;
    }

    char id[LX_ID_LEN];
    lx_proto_new_msg_id(id, sizeof(id));

    /* 字段顺序与 PC 侧 to_dict() 保持一致，便于两侧日志逐字段对照 */
    cJSON_AddNumberToObject(root, "v", LX_PROTO_VERSION);
    cJSON_AddStringToObject(root, "id", id);
    cJSON_AddNumberToObject(root, "ts", (double)lx_proto_now_ms());
    cJSON_AddStringToObject(root, "src", (src != NULL) ? src : "unknown");
    cJSON_AddNumberToObject(root, "seq", (double)seq);
    cJSON_AddStringToObject(root, "type", (type != NULL) ? type : "");

    if (payload == NULL) {
        payload = cJSON_CreateObject();
    }
    cJSON_AddItemToObject(root, "payload", payload);

    char *out = cJSON_PrintUnformatted(root);
    cJSON_Delete(root);
    return out;
}

bool lx_proto_parse(const char *json, size_t len, lx_msg_t *out)
{
    if (json == NULL || out == NULL || len == 0) {
        return false;
    }
    memset(out, 0, sizeof(*out));

    cJSON *root = cJSON_ParseWithLength(json, len);
    if (root == NULL) {
        return false;
    }

    /* 版本先行校验：不兼容的消息，后续字段语义可能完全不同，不值得再解析 */
    long long v = 0;
    if (!get_int(root, "v", &v) || (int)v != LX_PROTO_VERSION) {
        cJSON_Delete(root);
        return false;
    }

    const char *id   = get_str(root, "id");
    const char *src  = get_str(root, "src");
    const char *type = get_str(root, "type");
    long long ts = 0, seq = 0;
    cJSON *payload = cJSON_GetObjectItemCaseSensitive(root, "payload");

    if (id == NULL || id[0] == '\0' || type == NULL || type[0] == '\0'
        || !get_int(root, "ts", &ts) || !get_int(root, "seq", &seq)
        || !cJSON_IsObject(payload)) {
        cJSON_Delete(root);
        return false;
    }

    out->v   = (int)v;
    out->ts  = ts;
    out->seq = (uint32_t)seq;
    copy_str(out->id, sizeof(out->id), id);
    copy_str(out->src, sizeof(out->src), src);
    copy_str(out->type, sizeof(out->type), type);
    out->payload = payload;
    out->_root   = root;        /* payload 的生存期由 root 保证 */
    return true;
}

void lx_msg_free(lx_msg_t *msg)
{
    if (msg == NULL) {
        return;
    }
    if (msg->_root != NULL) {
        cJSON_Delete(msg->_root);
    }
    memset(msg, 0, sizeof(*msg));
}

/* ------------------------------------------------------------------------- */
/* 主题                                                                      */
/* ------------------------------------------------------------------------- */

void lx_topic_status(char *buf, size_t n, const char *device_id)
{
    snprintf(buf, n, "lingxin/dev/%s/status", device_id);
}

void lx_topic_event(char *buf, size_t n, const char *device_id)
{
    snprintf(buf, n, "lingxin/dev/%s/event", device_id);
}

void lx_topic_cmd_wildcard(char *buf, size_t n, const char *device_id)
{
    snprintf(buf, n, "lingxin/cmd/%s/+", device_id);
}

void lx_topic_cmd(char *buf, size_t n, const char *device_id, const char *action)
{
    snprintf(buf, n, "lingxin/cmd/%s/%s", device_id, action);
}

/* ------------------------------------------------------------------------- */
/* payload 构造                                                              */
/* ------------------------------------------------------------------------- */

cJSON *lx_payload_status(const char *state, const char *ip, int rssi,
                         uint32_t uptime_s, uint32_t frames, uint32_t free_heap,
                         const char *chip_id)
{
    cJSON *p = cJSON_CreateObject();
    if (p == NULL) {
        return NULL;
    }
    cJSON_AddStringToObject(p, "state", state);
    cJSON_AddStringToObject(p, "ip", ip);
    cJSON_AddNumberToObject(p, "rssi", rssi);
    cJSON_AddNumberToObject(p, "uptime_s", uptime_s);
    cJSON_AddNumberToObject(p, "frames", frames);
    cJSON_AddNumberToObject(p, "free_heap", free_heap);
    /* chip_id 也放进状态里：遗嘱消息由 broker 代发，
     * 服务端无法从别的途径知道这条 OFFLINE 属于哪台设备。 */
    if (chip_id != NULL) {
        cJSON_AddStringToObject(p, "chip_id", chip_id);
    }
    return p;
}

cJSON *lx_payload_register(const char *chip_id, const char *role, const char *fw,
                           int disp_w, int disp_h, bool has_audio)
{
    cJSON *p = cJSON_CreateObject();
    if (p == NULL) {
        return NULL;
    }
    cJSON_AddStringToObject(p, "chip_id", chip_id);

    /* caps 结构必须与 PC 侧 caps.py 的 Caps.to_dict() 一致 */
    cJSON *caps = cJSON_CreateObject();
    cJSON_AddStringToObject(caps, "role", role);
    cJSON_AddStringToObject(caps, "fw", fw);

    if (disp_w > 0 && disp_h > 0) {
        cJSON *disp = cJSON_CreateObject();
        cJSON_AddNumberToObject(disp, "w", disp_w);
        cJSON_AddNumberToObject(disp, "h", disp_h);
        cJSON_AddStringToObject(disp, "fmt", "rgb565");
        cJSON_AddItemToObject(caps, "display", disp);
    }
    if (has_audio) {
        cJSON *audio = cJSON_CreateObject();
        cJSON_AddStringToObject(audio, "codec", "pcm16");
        cJSON_AddNumberToObject(audio, "rate", 16000);
        cJSON_AddNumberToObject(audio, "ch", 1);
        cJSON_AddItemToObject(caps, "audio", audio);
    }

    cJSON_AddItemToObject(p, "caps", caps);
    return p;
}
