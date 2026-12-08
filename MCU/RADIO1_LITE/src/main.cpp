#include <Arduino.h>
#include <cstdio>

#include "adc.h"
#include "dac.h"
#include "radio_config.h"
#include "wire_protocol.h"

#if !defined(CONFIG_IDF_TARGET_ESP32S3)
#error "Select ESP32S3 Dev Module (or your ESP32-S3 board)."
#endif
#if ARDUINO_USB_CDC_ON_BOOT && !ARDUINO_USB_MODE
#error "Use USB Mode: Hardware CDC and JTAG, or disable USB CDC On Boot for UART0."
#endif
#if ARDUINO_RUNNING_CORE != 1
#error "Select Arduino Runs On: Core 1. The DAC task uses core 0."
#endif

namespace {
WireProtocol::DacFrameParser parser;
uint8_t input[512];
uint16_t adcSamples[WireProtocol::kAdcFrameSamples];
uint8_t output[WireProtocol::kHeaderBytes + 2 * WireProtocol::kAdcFrameSamples];
size_t outputSize = 0, outputOffset = 0;
esp_err_t adcStatus;
uint32_t lastTxMs = 0, nextStatusMs = 0;
bool haveTx = false;
uint32_t acquired = 0, dropped = 0, rejected = 0;

void readHost(uint32_t now) {
  parser.expire(now);
  for (unsigned pass = 0; pass < 4; ++pass) {
    const int waiting = Serial.available();
    if (waiting <= 0) break;
    const size_t want = static_cast<size_t>(waiting) < sizeof(input) ? waiting : sizeof(input);
    const size_t n = Serial.read(input, want);
    if (!n || n > want) break;
    for (size_t i = 0; i < n; ++i) {
      if (parser.push(input[i], now)) {
        haveTx = true;
        lastTxMs = now;
        if (!RadioDac::enqueue(parser.codes(), parser.count())) ++rejected;
      }
    }
  }
}

// Never interleave a new frame or status line with a partial write.
void sendPending() {
  if (!outputSize) return;
  const size_t remaining = outputSize - outputOffset;
  if (Serial.availableForWrite() < static_cast<int>(remaining)) return;
  const size_t n = Serial.write(output + outputOffset, remaining);
  if (n <= remaining) outputOffset += n;
  if (outputOffset == outputSize) outputSize = outputOffset = 0;
}

void serviceAdc(uint32_t now) {
  const bool muteRx = RadioConfig::kPauseRxDuringTx && haveTx &&
                      (now - lastTxMs < RadioConfig::kRxResumeDelayMs ||
                       (RadioDac::status() == ESP_OK && RadioDac::pending()));
  if (!muteRx) haveTx = false;
  for (unsigned i = 0; i < 2; ++i) {
    const size_t count = RadioAdc::read(adcSamples);
    if (!count) break;
    acquired += count;
    if (muteRx) continue;

    const size_t bytes = WireProtocol::kHeaderBytes + 2 * count;
    if (outputSize || Serial.availableForWrite() < static_cast<int>(bytes)) {
      dropped += count;
      continue;
    }
    outputSize = WireProtocol::encodeAdcFrame(output, adcSamples, count);
    sendPending();
    if (!outputOffset && outputSize) {
      // Nothing was accepted, so the next fresh ADC frame can take its place.
      outputSize = 0;
      dropped += count;
    }
  }
}

void serviceStatus(uint32_t now) {
  if (static_cast<int32_t>(now - nextStatusMs) < 0) return;
  nextStatusMs = now + 1000;
  // Send only when there is room. The UI already understands [RATE] lines.
  if (!outputSize && (!haveTx || !RadioConfig::kPauseRxDuringTx)) {
    const int n = std::snprintf(reinterpret_cast<char *>(output), sizeof(output),
                               "[RATE] adc=%lu/s drop=%lu ovf=%lu txdrop=%lu empty=%lu miss=%lu adc_err=%x dac_err=%x\n",
                               static_cast<unsigned long>(acquired), static_cast<unsigned long>(dropped),
                               static_cast<unsigned long>(RadioAdc::overflowEvents()),
                               static_cast<unsigned long>(rejected), static_cast<unsigned long>(RadioDac::emptyEvents()),
                               static_cast<unsigned long>(RadioDac::missedTicks()),
                               static_cast<unsigned>(adcStatus), static_cast<unsigned>(RadioDac::status()));
    if (n > 0 && n <= 128 && Serial.availableForWrite() >= n) {
      outputSize = n;
      sendPending();
      if (!outputOffset && outputSize) outputSize = 0;
    }
  }
  acquired = dropped = 0;
}
}

void setup() {
  // Buffer several ADC/TX frames so serial service never sets sample timing.
  Serial.setRxBufferSize(8192);
  Serial.setTxBufferSize(4096);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(2);
  Serial.begin(RadioConfig::kUsbLineBaud);
#else
  Serial.begin(RadioConfig::kUartBaud);
#endif
  Serial.setDebugOutput(false);
  RadioDac::begin();
  adcStatus = RadioAdc::begin();
  nextStatusMs = millis() + 1000;
}

void loop() {
  const uint32_t now = millis();
  readHost(now);
  sendPending();
  serviceAdc(now);
  serviceStatus(now);
  delay(1);
}
