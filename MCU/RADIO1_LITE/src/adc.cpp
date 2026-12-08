#include "adc.h"

#include <cstring>
#include <esp_adc/adc_continuous.h>
#include <esp_attr.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <soc/soc_caps.h>

#include "board_pins.h"
#include "radio_config.h"
#include "wire_protocol.h"

namespace {
constexpr size_t kFrameBytes = WireProtocol::kAdcFrameSamples * SOC_ADC_DIGI_RESULT_BYTES;
static_assert(sizeof(adc_digi_output_data_t) == SOC_ADC_DIGI_RESULT_BYTES, "Unexpected ADC format");
alignas(4) uint8_t rawFrame[kFrameBytes];
adc_continuous_handle_t adc = nullptr;
adc_channel_t adcChannel;
portMUX_TYPE statsMux = portMUX_INITIALIZER_UNLOCKED;
uint32_t poolOverflows = 0;

bool IRAM_ATTR onPoolOverflow(adc_continuous_handle_t, const adc_continuous_evt_data_t *, void *) {
  portENTER_CRITICAL_ISR(&statsMux);
  ++poolOverflows;
  portEXIT_CRITICAL_ISR(&statsMux);
  return false;
}
}

esp_err_t RadioAdc::begin() {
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
  pattern.atten = ADC_ATTEN_DB_12;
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
}

size_t RadioAdc::read(uint16_t *out) {
  if (!adc) return 0;
  uint32_t bytes = 0;
  if (adc_continuous_read(adc, rawFrame, kFrameBytes, &bytes, 0) != ESP_OK) return 0;

  size_t n = 0;
  for (size_t i = 0; i + sizeof(adc_digi_output_data_t) <= bytes; i += SOC_ADC_DIGI_RESULT_BYTES) {
    adc_digi_output_data_t result;
    std::memcpy(&result, rawFrame + i, sizeof(result));
    // In S3 TYPE2 records the unit bit is zero for ADC1.
    if (result.type2.unit != 0 || result.type2.channel != adcChannel) continue;
    out[n++] = result.type2.data;
  }
  return n;
}

uint32_t RadioAdc::overflowEvents() {
  portENTER_CRITICAL(&statsMux);
  const uint32_t n = poolOverflows;
  portEXIT_CRITICAL(&statsMux);
  return n;
}
