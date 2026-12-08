#pragma once
#include <stdint.h>
#include "radio_config.h"

namespace DacWords {
constexpr uint32_t kEnableInternalReference = 0x08000001;
constexpr uint8_t kAllChannels = 0x0F;

constexpr uint32_t writeAndUpdateWord(uint8_t channel, uint16_t code) {
  return 0x03000000u | ((channel & 0x0Fu) << 20) | ((code & 0x0FFFu) << 8);
}

inline void toSpiBytes(uint32_t word, uint8_t *out) {
  out[0] = static_cast<uint8_t>(word >> 24);
  out[1] = static_cast<uint8_t>(word >> 16);
  out[2] = static_cast<uint8_t>(word >> 8);
  out[3] = static_cast<uint8_t>(word);
}

// Schedule 20/21 us intervals without accumulating truncation error.
constexpr uint32_t kTimerHz = 1000000;
inline uint32_t nextSampleTicks(uint32_t &phase) {
  phase += kTimerHz % RadioConfig::kSampleRate;
  if (phase >= RadioConfig::kSampleRate) {
    phase -= RadioConfig::kSampleRate;
    return kTimerHz / RadioConfig::kSampleRate + 1;
  }
  return kTimerHz / RadioConfig::kSampleRate;
}
}
