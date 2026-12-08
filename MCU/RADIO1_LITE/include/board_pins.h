#pragma once
#include <Arduino.h>

// ESP32-S3 GPIO numbers, not module pad numbers.
const int adcPin = 4; // ADC1
constexpr uint8_t PIN_DAC_SCK  = 10;
constexpr uint8_t PIN_DAC_MOSI = 11;
constexpr uint8_t PIN_CS_DAC   = 12;
