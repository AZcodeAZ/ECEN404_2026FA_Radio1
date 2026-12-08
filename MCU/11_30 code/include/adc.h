#pragma once
#include <esp_err.h>
#include <stddef.h>
#include <stdint.h>

namespace RadioAdc {
esp_err_t begin();
// Nonblocking. out must have space for WireProtocol::kAdcFrameSamples.
size_t read(uint16_t *out);
uint32_t overflowEvents();
}
