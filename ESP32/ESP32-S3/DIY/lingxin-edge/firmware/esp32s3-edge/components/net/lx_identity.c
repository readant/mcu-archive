/**
 * @file    lx_identity.c
 * @brief   设备身份实现（见 lx_identity.h）
 */

#include <stdio.h>
#include <string.h>

/* IDF v5.4 起 esp_mac.h 不再由 esp_system.h 间接包含，须显式引入。 */
#include "esp_mac.h"
#include "esp_log.h"
#include "nvs.h"
#include "nvs_flash.h"

#include "lx_identity.h"

static const char *TAG = "lx_identity";

#define NVS_NAMESPACE   "lx_identity"
#define NVS_KEY_DEV_ID  "device_id"

static char s_chip_id[LX_CHIP_ID_LEN] = { 0 };
static bool s_ready = false;

esp_err_t lx_identity_init(void)
{
    if (s_ready) {
        return ESP_OK;
    }

    uint8_t mac[6] = { 0 };
    esp_err_t err = esp_efuse_mac_get_default(mac);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "读取 eFuse MAC 失败: %s", esp_err_to_name(err));
        return err;
    }

    snprintf(s_chip_id, sizeof(s_chip_id), "%02x%02x%02x%02x%02x%02x",
             mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    s_ready = true;
    ESP_LOGI(TAG, "chip_id = %s", s_chip_id);
    return ESP_OK;
}

const char *lx_identity_chip_id(void)
{
    return s_chip_id;
}

esp_err_t lx_identity_load_device_id(char *out, size_t out_len)
{
    if (out == NULL || out_len == 0) {
        return ESP_ERR_INVALID_ARG;
    }
    out[0] = '\0';

    nvs_handle_t h;
    esp_err_t err = nvs_open(NVS_NAMESPACE, NVS_READONLY, &h);
    if (err == ESP_ERR_NVS_NOT_FOUND) {
        return ESP_ERR_NOT_FOUND;       /* 尚未注册过，属正常 */
    }
    if (err != ESP_OK) {
        return err;
    }

    size_t len = out_len;
    err = nvs_get_str(h, NVS_KEY_DEV_ID, out, &len);
    nvs_close(h);

    if (err == ESP_ERR_NVS_NOT_FOUND) {
        return ESP_ERR_NOT_FOUND;
    }
    if (err != ESP_OK) {
        return err;
    }
    ESP_LOGI(TAG, "载入 device_id = %s", out);
    return ESP_OK;
}

esp_err_t lx_identity_save_device_id(const char *device_id)
{
    if (device_id == NULL || device_id[0] == '\0') {
        return ESP_ERR_INVALID_ARG;
    }

    nvs_handle_t h;
    esp_err_t err = nvs_open(NVS_NAMESPACE, NVS_READWRITE, &h);
    if (err != ESP_OK) {
        return err;
    }
    err = nvs_set_str(h, NVS_KEY_DEV_ID, device_id);
    if (err == ESP_OK) {
        err = nvs_commit(h);
    }
    nvs_close(h);

    if (err == ESP_OK) {
        ESP_LOGI(TAG, "device_id 已写入 NVS: %s", device_id);
    } else {
        ESP_LOGE(TAG, "写入 device_id 失败: %s", esp_err_to_name(err));
    }
    return err;
}

esp_err_t lx_identity_clear_device_id(void)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(NVS_NAMESPACE, NVS_READWRITE, &h);
    if (err != ESP_OK) {
        return err;
    }
    err = nvs_erase_key(h, NVS_KEY_DEV_ID);
    if (err == ESP_OK) {
        err = nvs_commit(h);
    }
    nvs_close(h);
    return err;
}
