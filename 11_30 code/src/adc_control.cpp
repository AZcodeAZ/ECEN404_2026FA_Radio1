#include "adc_control.h"
#include "board_pins.h"
#include <SPI.h>
#include "driver/gpio.h"

extern SPIClass spiADC;

// 2 MHz, MSB first, SPI_MODE0 (MCP3208 max clock is 2 MHz at 5V, 1 MHz at 2.7V)
static SPISettings adcSPI(2000000, MSBFIRST, SPI_MODE0);

void adcBegin() {
    pinMode(PIN_CS_ADC, OUTPUT);
    gpio_set_level((gpio_num_t)PIN_CS_ADC, 1);

    // Acquire FSPI bus once (no other device shares spiADC)
    spiADC.beginTransaction(adcSPI);
}

uint16_t adcReadFast(uint8_t channel) {
    // MCP3208 24-bit single-ended frame:
    // Byte 0: [0, 0, 0, 0, 0, Start=1, SGL/DIFF=1, D2]
    // Byte 1: [D1, D0, X, X, X, X, X, X]
    // Byte 2: [X, X, X, X, X, X, X, X]
    uint8_t ch = channel & 0x07;
    uint8_t cmd0 = 0x06 | ((ch >> 2) & 0x01);
    uint8_t cmd1 = (ch & 0x03) << 6;

    gpio_set_level((gpio_num_t)PIN_CS_ADC, 0);
    spiADC.transfer(cmd0);
    uint8_t hi = spiADC.transfer(cmd1);
    uint8_t lo = spiADC.transfer(0x00);
    gpio_set_level((gpio_num_t)PIN_CS_ADC, 1);

    // 12-bit result sits in lower 4 bits of hi and all 8 bits of lo
    return (((uint16_t)(hi & 0x0F)) << 8) | lo;
}