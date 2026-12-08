#include "mux_logic.h"

void muxInit() {
    pinMode(PIN_MUX_EN, OUTPUT);
    pinMode(PIN_MUX_A0, OUTPUT);
    pinMode(PIN_MUX_A1, OUTPUT);

    // Default safe state: MUX disabled, address lines LOW
    digitalWrite(PIN_MUX_EN, LOW);
    digitalWrite(PIN_MUX_A0, LOW);
    digitalWrite(PIN_MUX_A1, LOW);
}

void setTxMuxEnable(bool enable) {
    digitalWrite(PIN_MUX_EN, enable ? HIGH : LOW);
}

void selectTxFilter(uint8_t channel) {
    switch (channel) {
        case 0: // 0xF1: CH0 - HP (120 Hz) -> EN(HI), A0(LO), A1(HI)
            digitalWrite(PIN_MUX_EN, HIGH);
            digitalWrite(PIN_MUX_A0, LOW);
            digitalWrite(PIN_MUX_A1, HIGH);
            break;

        case 1: // 0xF2: CH1 - RAW_TX -> EN(HI), A0(HI), A1(LO)
            digitalWrite(PIN_MUX_EN, HIGH);
            digitalWrite(PIN_MUX_A0, HIGH);
            digitalWrite(PIN_MUX_A1, LOW);
            break;

        case 2: // 0xF3: CH2 - LP1 (5 kHz) -> EN(HI), A0(HI), A1(HI)
            digitalWrite(PIN_MUX_EN, HIGH);
            digitalWrite(PIN_MUX_A0, HIGH);
            digitalWrite(PIN_MUX_A1, HIGH);
            break;

        default:
            digitalWrite(PIN_MUX_EN, LOW);
            break;
    }
}