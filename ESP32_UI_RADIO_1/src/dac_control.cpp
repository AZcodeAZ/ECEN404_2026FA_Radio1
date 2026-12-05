#include "dac_control.h"
#include "board_pins.h"
#include <SPI.h>
#include "driver/gpio.h"

extern SPIClass spiDAC;

// 20 MHz, MSB first, SPI_MODE1 (DAC121S101 latches data on falling SCLK edge)
static SPISettings dacSPI(20000000, MSBFIRST, SPI_MODE1);

// Pmod DA2 full-scale is 3.3 V (4095 codes).
// 1.0 V / 3.3 V * 4095 = 1241 codes max (~1.000 V); mid-scale = 620 (~0.500 V).
constexpr uint32_t DAC_1V_MAX_CODE = 1241;

void dacBegin() {
    pinMode(PIN_CS_DAC, OUTPUT);
    gpio_set_level((gpio_num_t)PIN_CS_DAC, 1);

    // Acquire HSPI bus once (no other device shares spiDAC)
    spiDAC.beginTransaction(dacSPI);

    // Initialize output to mid-scale silence (2048 -> ~0.50 V on Pmod DA2)
    dacWrite(2048);
}

void IRAM_ATTR dacWrite(uint16_t value) {
    // Clamp to 12-bit input range, then scale 0..4095 -> 0..1241 (0.00 V .. 1.00 V)
    uint32_t clamped = (value > 0x0FFF) ? 0x0FFF : value;
    uint16_t frame = static_cast<uint16_t>((clamped * DAC_1V_MAX_CODE + 2047) / 4095);

    gpio_set_level((gpio_num_t)PIN_CS_DAC, 0);
    spiDAC.transfer16(frame);
    gpio_set_level((gpio_num_t)PIN_CS_DAC, 1);
}
