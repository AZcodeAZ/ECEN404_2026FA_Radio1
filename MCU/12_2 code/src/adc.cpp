#include "adc.h"

#include <cstring>
#include <esp_attr.h>
#include <esp_idf_version.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <soc/soc_caps.h>

#include "board_pins.h"
#include "radio_config.h"
#include "wire_protocol.h"

#if ESP_IDF_VERSION_MAJOR >= 5
#include <esp_adc/adc_continuous.h>
#else
#include <driver/adc.h>
#endif

namespace {
constexpr size_t kFrameBytes = WireProtocol::kAdcFrameSamples * SOC_ADC_DIGI_RESULT_BYTES;
static_assert(sizeof(adc_digi_output_data_t) == SOC_ADC_DIGI_RESULT_BYTES, "Unexpected ADC format");
alignas(4) uint8_t rawFrame[kFrameBytes];
adc_channel_t adcChannel;
uint32_t poolOverflows = 0;

#if ESP_IDF_VERSION_MAJOR >= 5
adc_continuous_handle_t adc = nullptr;
portMUX_TYPE statsMux = portMUX_INITIALIZER_UNLOCKED;

bool IRAM_ATTR onPoolOverflow(adc_continuous_handle_t, const adc_continuous_evt_data_t *, void *) {
  portENTER_CRITICAL_ISR(&statsMux);
  ++poolOverflows;
  portEXIT_CRITICAL_ISR(&statsMux);
  return false;
}
#else
bool adcStarted = false;
#endif
}

esp_err_t RadioAdc::begin() {
#if ESP_IDF_VERSION_MAJOR >= 5
  adc_unit_t unit;
  esp_err_t err = adc_continuous_io_to_channel(adcPin, &unit, &adcChannel);
  if (err != ESP_OK) return err;
  if (unit != ADC_UNIT_1) return ESP_ERR_INVALID_ARG;

  adc_continuous_handle_cfg_t buffers{};
  buffers.max_store_buf_size = 8 * kFrameBytes;
  buffers.conv_frame_size = kFrameBytes;
  buffers.flags.flush_pool = true;  // Retain recent audio if we fall behind.
  err = adc_continuous_new_handle(&buffers, &adc);
  if (err != ESP_OK) return err;

  adc_digi_pattern_config_t pattern{};
  pattern.atten = ADC_ATTEN_DB_0;
  pattern.channel = adcChannel;
  pattern.unit = unit;
  pattern.bit_width = SOC_ADC_DIGI_MAX_BITWIDTH;

  adc_continuous_config_t config{};
  config.sample_freq_hz = RadioConfig::kSampleRate;
  config.conv_mode = ADC_CONV_SINGLE_UNIT_1;
  config.format = ADC_DIGI_OUTPUT_FORMAT_TYPE2;
  config.pattern_num = 1;
  config.adc_pattern = &pattern;

  adc_continuous_evt_cbs_t callbacks{};
  callbacks.on_pool_ovf = onPoolOverflow;
  err = adc_continuous_config(adc, &config);
  if (err == ESP_OK) err = adc_continuous_register_event_callbacks(adc, &callbacks, nullptr);
  if (err == ESP_OK) err = adc_continuous_start(adc);
  if (err != ESP_OK) {
    adc_continuous_deinit(adc);
    adc = nullptr;
  }
  return err;

#else
  // ESP32-S3 ADC1 maps GPIO 1..10 -> ADC1_CHANNEL_0..9 (GPIO 4 = ADC1_CHANNEL_3)
  if (adcPin < 1 || adcPin > 10) return ESP_ERR_INVALID_ARG;
  adcChannel = static_cast<adc_channel_t>(adcPin - 1);

  adc1_config_width(ADC_WIDTH_BIT_12);
  esp_err_t err = adc1_config_channel_atten(static_cast<adc1_channel_t>(adcChannel), ADC_ATTEN_DB_11);
  if (err != ESP_OK) return err;

  adc_digi_init_config_t initCfg{};
  initCfg.max_store_buf_size = 8 * kFrameBytes;
  initCfg.conv_num_each_intr = kFrameBytes;
  initCfg.adc1_chan_mask = (1U << adcChannel);
  initCfg.adc2_chan_mask = 0;

  err = adc_digi_initialize(&initCfg);
  if (err != ESP_OK) return err;

  adc_digi_pattern_config_t pattern{};
  pattern.atten = ADC_ATTEN_DB_11;  // Full-scale ~0..3.1 V on ESP32-S3
  pattern.channel = adcChannel;
  pattern.unit = ADC_UNIT_1;
  pattern.bit_width = SOC_ADC_DIGI_MAX_BITWIDTH;

  adc_digi_configuration_t config{};
  config.conv_limit_en = false;
  config.conv_limit_num = 255;
  config.pattern_num = 1;
  config.adc_pattern = &pattern;
  config.sample_freq_hz = RadioConfig::kSampleRate;
  config.conv_mode = ADC_CONV_SINGLE_UNIT_1;
  config.format = ADC_DIGI_OUTPUT_FORMAT_TYPE2;

  err = adc_digi_controller_configure(&config);
  if (err == ESP_OK) err = adc_digi_start();
  if (err == ESP_OK) {
    adcStarted = true;
  } else {
    adc_digi_deinitialize();
  }
  return err;
#endif
}

size_t RadioAdc::read(uint16_t *out) {
  uint32_t bytes = 0;

#if ESP_IDF_VERSION_MAJOR >= 5
  if (!adc) return 0;
  if (adc_continuous_read(adc, rawFrame, kFrameBytes, &bytes, 0) != ESP_OK) return 0;
#else
  if (!adcStarted) return 0;
  esp_err_t err = adc_digi_read_bytes(rawFrame, kFrameBytes, &bytes, 0);
  if (err == ESP_ERR_INVALID_STATE) {
    ++poolOverflows;
  } else if (err != ESP_OK) {
    return 0;
  }
#endif

  size_t n = 0;
  for (size_t i = 0; i + sizeof(adc_digi_output_data_t) <= bytes; i += SOC_ADC_DIGI_RESULT_BYTES) {
    adc_digi_output_data_t result;
    std::memcpy(&result, rawFrame + i, sizeof(result));
    // In ESP32-S3 TYPE2 records, unit == 0 identifies ADC1.
    if (result.type2.unit != 0 || result.type2.channel != adcChannel) continue;
    out[n++] = result.type2.data;
  }
  return n;
}

uint32_t RadioAdc::overflowEvents() {
#if ESP_IDF_VERSION_MAJOR >= 5
  portENTER_CRITICAL(&statsMux);
  const uint32_t n = poolOverflows;
  portEXIT_CRITICAL(&statsMux);
  return n;
#else
  return poolOverflows;
#endif
}