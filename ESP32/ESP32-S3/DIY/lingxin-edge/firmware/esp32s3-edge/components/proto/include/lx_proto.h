/**
 * @file    lx_proto.h
 * @brief   设备侧协议层 —— 与 PC 侧 `Lingxin/iot/proto/` **同契约、双实现**
 *
 * 字段名、类型字符串、主题布局必须与 PC 侧逐字一致：
 *   PC 侧 Python  : Lingxin/iot/proto/{envelope,topics,caps}.py
 *   设备侧 C      : 本文件
 *
 * 两侧实现必须能互解对方的消息。PC 侧的单测里有一组手写 JSON 语料
 * （`test_proto.py::TestCrossLanguageCorpus`）专门用于锁定这份契约——
 * 改动任何字段名或类型字符串时，**必须同时改两侧**，否则那组用例会红。
 *
 * 信封结构（见 Lingxin/iot/docs/05-deepening-design.md §3.3）：
 *   { "v":1, "id":"...", "ts":..., "src":"...", "seq":..., "type":"...", "payload":{} }
 */

#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "cJSON.h"

#ifdef __cplusplus
extern "C" {
#endif

/* ------------------------------------------------------------------------- */
/* 常量                                                                      */
/* ------------------------------------------------------------------------- */

/** 本端支持的协议版本。与 PC 侧 PROTOCOL_VERSION 必须一致。 */
#define LX_PROTO_VERSION        1

/** 字段长度上限（含结尾 '\0'）。用于固定缓冲，避免动态分配。 */
#define LX_ID_LEN               24
#define LX_SRC_LEN              32
#define LX_TYPE_LEN             32

/** 主题字符串缓冲建议长度。最长形式如 `lingxin/cmd/lx-speaker-01/config`。 */
#define TOPIC_MAX_LEN           96

/* 消息类型字符串 —— 与 PC 侧 envelope.py 的 TYPE_* 逐字对应 */
#define LX_TYPE_REGISTER        "device.register"
#define LX_TYPE_STATUS          "device.status"
#define LX_TYPE_EVENT           "device.event"
#define LX_TYPE_SIGN_DETECTED   "sign.detected"
#define LX_TYPE_CMD_DISPLAY     "cmd.display"
#define LX_TYPE_CMD_AUDIO       "cmd.audio"
#define LX_TYPE_CMD_CONFIG      "cmd.config"

/* 主题 —— 与 PC 侧 topics.py 逐字对应 */
#define LX_TOPIC_REGISTER       "lingxin/lifecycle/register"
#define LX_TOPIC_SIGN           "lingxin/event/sign"

/* ------------------------------------------------------------------------- */
/* 信封                                                                      */
/* ------------------------------------------------------------------------- */

/**
 * @brief 解析后的消息。
 *
 * `payload` 指向内部 JSON 文档，**生命周期与本结构绑定**：
 * 使用完毕必须调用 `lx_msg_free()`，不可单独释放 `payload`。
 */
typedef struct {
    int      v;
    char     id[LX_ID_LEN];
    long long ts;
    uint32_t seq;
    char     src[LX_SRC_LEN];
    char     type[LX_TYPE_LEN];
    cJSON   *payload;       /* 只读；可能为 NULL（payload 为空对象时仍非 NULL） */
    cJSON   *_root;         /* 内部：持有整份文档，勿动 */
} lx_msg_t;

/**
 * @brief 解析一条消息。
 *
 * 校验规则与 PC 侧 `Envelope.from_dict` 保持一致：
 * 版本必须等于 LX_PROTO_VERSION（否则拒收）、必填字段齐全、payload 必须是对象。
 *
 * @return true 解析成功（需 `lx_msg_free`）；false 表示消息非法或不兼容，
 *             此时不产生任何需要释放的资源。
 */
bool lx_proto_parse(const char *json, size_t len, lx_msg_t *out);

/** 释放 `lx_proto_parse` 产生的资源。可安全传入已零初始化的结构。 */
void lx_msg_free(lx_msg_t *msg);

/**
 * @brief 按信封格式组装一条消息。
 *
 * @param payload  **所有权转移**：成功后由内部文档接管（调用方不要再 delete）。
 *                 传 NULL 时自动填充空对象 `{}`。
 * @return 以 '\0' 结尾的 JSON 字符串，由调用方 `free()`；失败返回 NULL。
 */
char *lx_proto_build(const char *type, const char *src, uint32_t seq, cJSON *payload);

/** 生成 12 位十六进制消息 ID（48 bit，取自硬件随机数）。 */
void lx_proto_new_msg_id(char *out, size_t out_len);

/** 当前时间基准（毫秒）。设备无 RTC/NTP，这里是**自启动毫秒数**，非 Unix 时间。 */
long long lx_proto_now_ms(void);

/* ------------------------------------------------------------------------- */
/* 主题构造（设备侧只需这几个）                                              */
/* ------------------------------------------------------------------------- */

/** `lingxin/dev/{device_id}/status` */
void lx_topic_status(char *buf, size_t n, const char *device_id);

/** `lingxin/dev/{device_id}/event` */
void lx_topic_event(char *buf, size_t n, const char *device_id);

/** `lingxin/cmd/{device_id}/+` —— 一条订阅收齐全部下行命令 */
void lx_topic_cmd_wildcard(char *buf, size_t n, const char *device_id);

/** `lingxin/cmd/{device_id}/{action}` */
void lx_topic_cmd(char *buf, size_t n, const char *device_id, const char *action);

/* ------------------------------------------------------------------------- */
/* payload 构造助手（与 PC 侧 messages.py 对应）                             */
/* ------------------------------------------------------------------------- */

/**
 * @brief 组装 device.status 的 payload。
 *
 * 该 payload 同时用于**正常心跳**与**遗嘱消息**：
 * 遗嘱需要在连接前构造，因此本函数不做任何运行时依赖。
 */
cJSON *lx_payload_status(const char *state, const char *ip, int rssi,
                         uint32_t uptime_s, uint32_t frames, uint32_t free_heap,
                         const char *chip_id);

/** 组装 device.register 的 payload（含 caps）。 */
cJSON *lx_payload_register(const char *chip_id, const char *role, const char *fw,
                           int disp_w, int disp_h, bool has_audio);

#ifdef __cplusplus
}
#endif
