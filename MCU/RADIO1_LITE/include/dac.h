#pragma once
#include <esp_err.h>
#include <stddef.h>
#include <stdint.h>

namespace RadioDac {
void begin();
esp_err_t status();
bool enqueue(const uint16_t *samples, size_t count);
uint32_t pending();
uint32_t emptyEvents();
uint32_t missedTicks();
}
