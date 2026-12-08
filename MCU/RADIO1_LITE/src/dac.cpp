#include "dac.h"

#include <Arduino.h>
#include <atomic>
#include <driver/gpio.h>
#include <driver/i2s_std.h>
#include <esp_attr.h>
#include <esp_rom_gpio.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <soc/gpio_sig_map.h>

#include "board_pins.h"
#include "dac_words.h"
#include "radio_config.h"

namespace {
constexpr uint32_t kQueueCapacity = 8192;
constexpr uint32_t kQueueMask = kQueueCapacity - 1;
constexpr uint32_t kBlockFrames = 240;        // One DMA block = 5 ms at 48 kHz.
constexpr uint32_t kDmaDescriptors = 6;
constexpr uint32_t kPrefillSamples = kBlockFrames * 6; // 30 ms of host audio.
constexpr uint32_t kPrefillWaitBlocks = 8;    // Flush a short burst after ~40 ms.
// Wait ~150 ms of idle-only writes before parking. This is longer than the
// entire DMA ring, and avoids clock cycling during short host packet gaps.
constexpr uint32_t kParkAfterIdleBlocks = 30;
static_assert((kQueueCapacity & kQueueMask) == 0 && kPrefillSamples <= kQueueCapacity);
static_assert(kParkAfterIdleBlocks > kDmaDescriptors);
static_assert(RadioConfig::kDacChannel < 8 && RadioConfig::kDacIdleCode <= 4095);
constexpr auto kSck = static_cast<gpio_num_t>(PIN_DAC_SCK);
constexpr auto kDin = static_cast<gpio_num_t>(PIN_DAC_MOSI);
constexpr auto kSync = static_cast<gpio_num_t>(PIN_CS_DAC);

// I2S is only a waveform generator here. Its MSB mode sends 32 bits while
// WS is low (the DA4's CS/SYNC). Nothing is captured during the high slot.
// Duplicate the word in both slots to make their memory order immaterial.
struct Frame {
  uint32_t a;
  uint32_t b;
};
static_assert(sizeof(Frame) == 8 && kBlockFrames * sizeof(Frame) <= 4092);
constexpr Frame pack(uint32_t word) { return {word, word}; }
constexpr uint32_t kIdleWord =
    DacWords::writeAndUpdateWord(RadioConfig::kDacChannel, RadioConfig::kDacIdleCode);

Frame dmaBlock[kBlockFrames];
uint16_t queue[kQueueCapacity];
std::atomic<uint32_t> readIndex{0}, writeIndex{0}, emptyCount{0};
std::atomic<esp_err_t> dacStatus{ESP_ERR_NOT_FINISHED};
portMUX_TYPE statsMux = portMUX_INITIALIZER_UNLOCKED;
uint32_t lateDmaCount = 0;
i2s_chan_handle_t tx = nullptr;

bool IRAM_ATTR onSendQueueOverflow(i2s_chan_handle_t, i2s_event_data_t *, void *) {
  portENTER_CRITICAL_ISR(&statsMux);
  ++lateDmaCount;
  portEXIT_CRITICAL_ISR(&statsMux);
  return false;
}

esp_err_t parkPins() {
  // Preload the GPIO latches before routing the pins back to GPIO mode.
  gpio_set_level(kSync, 1);
  gpio_set_level(kSck, 1);
  gpio_set_level(kDin, 0);
  gpio_config_t outputs{};
  outputs.pin_bit_mask = (uint64_t{1} << kSync) | (uint64_t{1} << kSck) |
                         (uint64_t{1} << kDin);
  outputs.mode = GPIO_MODE_OUTPUT;
  esp_err_t err = gpio_config(&outputs);
  if (err != ESP_OK) return err;
  esp_rom_gpio_connect_out_signal(kSync, SIG_GPIO_OUT_IDX, false, false);
  esp_rom_gpio_connect_out_signal(kSck, SIG_GPIO_OUT_IDX, false, false);
  esp_rom_gpio_connect_out_signal(kDin, SIG_GPIO_OUT_IDX, false, false);
  return ESP_OK;
}

// Same slow falling-edge transaction as the measured clock-off diagnostic.
void sendGpioWord(uint32_t word) {
  constexpr uint32_t kEdgeUs = 5;
  gpio_set_level(kSync, 0);
  delayMicroseconds(kEdgeUs);
  for (int bit = 31; bit >= 0; --bit) {
    gpio_set_level(kDin, (word >> bit) & 1u);
    delayMicroseconds(kEdgeUs);
    gpio_set_level(kSck, 0);
    delayMicroseconds(kEdgeUs);
    gpio_set_level(kSck, 1);
  }
  delayMicroseconds(kEdgeUs);
  gpio_set_level(kSync, 1);
  delayMicroseconds(kEdgeUs);
}

i2s_std_gpio_config_t i2sPins(bool connected) {
  i2s_std_gpio_config_t gpio{};
  gpio.mclk = I2S_GPIO_UNUSED;
  gpio.bclk = connected ? kSck : I2S_GPIO_UNUSED;
  gpio.ws = connected ? kSync : I2S_GPIO_UNUSED;
  gpio.dout = connected ? kDin : I2S_GPIO_UNUSED;
  gpio.din = I2S_GPIO_UNUSED;
  // The DA4 samples on falling SCLK edges.
  gpio.invert_flags.bclk_inv = true;
  return gpio;
}

esp_err_t initHardware() {
  esp_err_t err = parkPins();
  if (err != ESP_OK) return err;
  vTaskDelay(pdMS_TO_TICKS(50) + 1);
  sendGpioWord(DacWords::kEnableInternalReference);
  vTaskDelay(pdMS_TO_TICKS(25) + 1);
  sendGpioWord(DacWords::writeAndUpdateWord(DacWords::kAllChannels, 0));
  sendGpioWord(kIdleWord);

  i2s_chan_config_t channel = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_AUTO, I2S_ROLE_MASTER);
  channel.dma_desc_num = kDmaDescriptors;
  channel.dma_frame_num = kBlockFrames;
  // If software ever misses a block, an all-zero AD5628 word writes only
  // the input register. It does not update the output, unlike stale audio.
  channel.auto_clear_after_cb = true;
  err = i2s_new_channel(&channel, &tx, nullptr);
  if (err != ESP_OK) return err;

  i2s_std_config_t config{};
  config.clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(RadioConfig::kSampleRate);
  config.slot_cfg = I2S_STD_MSB_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT,
                                                   I2S_SLOT_MODE_STEREO);
  config.gpio_cfg = i2sPins(false);
  err = i2s_channel_init_std_mode(tx, &config);
  if (err != ESP_OK) return err;

  i2s_event_callbacks_t callbacks{};
  callbacks.on_send_q_ovf = onSendQueueOverflow;
  return i2s_channel_register_event_callback(tx, &callbacks, nullptr);
}

esp_err_t startClock() {
  // Disable resets the DMA write position. Replace every descriptor before
  // restarting so partially transmitted/stale audio cannot replay.
  for (auto &frame : dmaBlock) frame = pack(kIdleWord);
  for (uint32_t block = 0; block < kDmaDescriptors; ++block) {
    size_t loaded = 0;
    esp_err_t err = i2s_channel_preload_data(tx, dmaBlock, sizeof(dmaBlock), &loaded);
    if (err != ESP_OK) return err;
    if (loaded != sizeof(dmaBlock)) return ESP_ERR_INVALID_SIZE;
  }
  const auto gpio = i2sPins(true);
  esp_err_t err = i2s_channel_reconfig_std_gpio(tx, &gpio);
  if (err != ESP_OK) return err;
  return i2s_channel_enable(tx);
}

esp_err_t disconnectClockPins() {
  const auto gpio = i2sPins(false);
  esp_err_t err = i2s_channel_reconfig_std_gpio(tx, &gpio);
  if (err != ESP_OK) return err;
  err = parkPins();
  if (err == ESP_OK) sendGpioWord(kIdleWord);
  return err;
}

void dacTask(void *) {
  esp_err_t err = initHardware();
  dacStatus.store(err, std::memory_order_release);
  if (err != ESP_OK) {
    if (tx) i2s_del_channel(tx);
    vTaskDelete(nullptr);
    return;
  }

  bool playing = false;
  bool clockRunning = false;
  uint32_t waitingBlocks = 0;
  uint32_t idleBlocks = 0;
  for (;;) {
    const uint32_t r = readIndex.load(std::memory_order_relaxed);
    const uint32_t available = writeIndex.load(std::memory_order_acquire) - r;

    if (!clockRunning) {
      if (!available) {
        vTaskDelay(pdMS_TO_TICKS(2) + 1);
        continue;
      }
      err = startClock();
      if (err != ESP_OK) break;
      clockRunning = true;
    }

    if (!playing) {
      if (!available) {
        waitingBlocks = 0;
      } else if (available >= kPrefillSamples || ++waitingBlocks >= kPrefillWaitBlocks) {
        playing = true;
        waitingBlocks = 0;
      }
    }

    const uint32_t n = !playing ? 0 : (available < kBlockFrames ? available : kBlockFrames);
    for (uint32_t i = 0; i < n; ++i) {
      dmaBlock[i] = pack(DacWords::writeAndUpdateWord(RadioConfig::kDacChannel,
                                                     queue[(r + i) & kQueueMask]));
    }
    for (uint32_t i = n; i < kBlockFrames; ++i) dmaBlock[i] = pack(kIdleWord);
    if (n) readIndex.store(r + n, std::memory_order_release);
    if (playing && n < kBlockFrames) {
      // Also increments once at a normal stop when we run out of samples.
      emptyCount.store(emptyCount.load(std::memory_order_relaxed) + 1, std::memory_order_relaxed);
      playing = false;
    }

    // Blocks until a DMA descriptor is free, not once per DAC sample.
    size_t written = 0;
    err = i2s_channel_write(tx, dmaBlock, sizeof(dmaBlock), &written, 80);
    if (err != ESP_OK) break;
    if (written != sizeof(dmaBlock)) {
      err = ESP_ERR_INVALID_SIZE;
      break;
    }

    idleBlocks = available ? 0 : idleBlocks + 1;
    if (idleBlocks >= kParkAfterIdleBlocks && !RadioDac::pending()) {
      err = i2s_channel_disable(tx);
      if (err != ESP_OK) break;
      clockRunning = false;
      err = disconnectClockPins();
      if (err != ESP_OK) break;
      idleBlocks = 0;
    }
  }

  dacStatus.store(err, std::memory_order_release);
  if (clockRunning) i2s_channel_disable(tx);
  i2s_del_channel(tx);
  parkPins();
  vTaskDelete(nullptr);
}
}

void RadioDac::begin() {
  if (xTaskCreatePinnedToCore(dacTask, "radio_dac", 4096, nullptr, 4, nullptr, 0) != pdPASS) {
    dacStatus.store(ESP_ERR_NO_MEM, std::memory_order_release);
  }
}

esp_err_t RadioDac::status() {
  return dacStatus.load(std::memory_order_acquire);
}

bool RadioDac::enqueue(const uint16_t *samples, size_t count) {
  if (status() != ESP_OK || !count || count > kQueueCapacity) return false;
  const uint32_t w = writeIndex.load(std::memory_order_relaxed);
  const uint32_t used = w - readIndex.load(std::memory_order_acquire);
  if (count > kQueueCapacity - used) return false;
  for (size_t i = 0; i < count; ++i) queue[(w + i) & kQueueMask] = samples[i];
  writeIndex.store(w + count, std::memory_order_release);
  return true;
}

uint32_t RadioDac::pending() {
  const uint32_t r = readIndex.load(std::memory_order_acquire);
  return writeIndex.load(std::memory_order_acquire) - r;
}

uint32_t RadioDac::emptyEvents() { return emptyCount.load(std::memory_order_relaxed); }

// Legacy function name and [RATE] field; now counts late DMA refill blocks.
uint32_t RadioDac::missedTicks() {
  portENTER_CRITICAL(&statsMux);
  const uint32_t n = lateDmaCount;
  portEXIT_CRITICAL(&statsMux);
  return n;
}