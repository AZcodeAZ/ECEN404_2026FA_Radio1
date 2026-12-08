#pragma once
#include <stdint.h>

namespace RadioConfig {
constexpr uint32_t kSampleRate = 48000;        // Matches radio1_lite_ui.py.
constexpr uint32_t kUartBaud = 2000000;        // Only used by a real UART bridge.
constexpr uint32_t kUsbLineBaud = 921600;      // CDC line setting, not the USB wire rate.
constexpr uint32_t kDacSpiHz = 8000000;
constexpr uint8_t kDacChannel = 0;             // 0=A, ..., 7=H; check RF-board wiring.
constexpr uint16_t kDacIdleCode = 2048;       // Midscale; about 1.25 V on DA4.
constexpr bool kPauseRxDuringTx = false;        // False only for intentional full duplex.
constexpr uint32_t kRxResumeDelayMs = 60;      // Since last valid host TX frame.
}
