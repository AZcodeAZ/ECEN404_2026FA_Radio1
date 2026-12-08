# Radio1 Lite firmware

This Arduino sketch targets the ESP32-S3-WROOM-1U, the ESP32-S3’s internal ADC, and the Digilent Pmod DA4. It matches the packet format in `radio1_lite_ui.py` without changing the UI. It handles the radio’s analog baseband/audio connection to the PC; it does not generate or digitize an RF carrier, switch filters, or drive a PTT/PA enable pin.

## Wiring

All numbers in the ESP32 column are GPIO numbers, not WROOM module pad numbers. The sketch keeps the assignments in your `board_pins.h`.

| Signal | ESP32-S3 / board | Pmod DA4 / analog connection |
|---|---|---|
| ADC input | GPIO4 (ADC1_CH3) | Conditioned, biased RX baseband/audio |
| DAC clock | GPIO10 | J1 pin 4, SCLK |
| DAC data | GPIO11 | J1 pin 2, MOSI/DIN |
| DAC chip select | GPIO12 | J1 pin 1, active-low CS/SYNC |
| MISO | Unused | J1 pin 3, NC |
| Ground | Board GND | J1 pin 5 / shared analog ground |
| Power | Regulated 3.3 V | J1 pin 6, VCC |
| DAC output | Not an ESP GPIO | DA4 `VOUTA` on J2 by default, to a high-impedance input or scope |

GPIO4’s ADC mapping is shown in the [Espressif GPIO guide](https://docs.espressif.com/projects/esp-idf/en/v5.5.1/esp32s3/api-reference/peripherals/gpio.html). See the [Digilent Pmod DA4 reference manual](https://digilent.com/reference/pmod/pmodda4/reference-manual) for J1 orientation and the [Pmod DA4 schematic](https://digilent.com/reference/_media/reference/pmod/pmodda4/pmodda4_sch.pdf) to identify the output connector; it is not a straight-through continuation of J1. An external pull-up on CS is a useful precaution on a custom board so the DAC stays deselected while the MCU resets.

Keep GPIO4 between ground and 3.3 V, with signal peaks comfortably inside the configured ADC’s nominal 0 to 3.1 V measurement range ([Espressif Arduino ADC guide](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/adc.html)). Do not connect raw RF, a bipolar headphone or generator output, or a transmitter output directly to GPIO4. For audio, use an appropriate analog bias, a low-impedance source or buffer, and an anti-alias filter matched to your audio bandwidth. Start with a small AC swing on roughly 1.5 V DC and adjust the bias so the raw idle mean is near **2048**. The ADC streams raw 12-bit codes, not calibrated millivolts; the UI interprets 2048 as audio zero.

The DA4’s nominal output is 0 to 2.5 V with its internal reference enabled ([Analog Devices AD5628 data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/AD5628_5648_5668.pdf), [Digilent Pmod DA4 reference manual](https://digilent.com/reference/pmod/pmodda4/reference-manual)). With the default configuration, the selected output returns to code 2048, about **1.25 V DC**, when its audio queue empties. This is silence in the digital stream, not zero volts or a hardware RF mute; leave the RF stage disconnected for initial testing.

## Build and upload

1. Extract the archive, then open `Radio1_Lite_Firmware/Radio1_Lite_Firmware.ino` in Arduino IDE 2. Install **esp32 by Espressif Systems**, version **3.3.8**, in Boards Manager. If it is not listed, add `https://espressif.github.io/arduino-esp32/package_esp32_index.json` to Additional Boards Manager URLs.
2. Select **ESP32S3 Dev Module**, or the matching board definition for your carrier. Set flash size, flash mode, and PSRAM to match your exact module suffix/carrier; the sketch does not require PSRAM. Leave **Arduino Runs On: Core 1** and **Core Debug Level: None** so logs do not corrupt the binary stream.
3. Choose the serial configuration that matches how your board connects to the PC:

   | Physical connection | Arduino IDE Tools settings | Lite UI baud |
   |---|---|---:|
   | Native ESP32-S3 USB | `USB Mode: Hardware CDC and JTAG`; `USB CDC On Boot: Enabled`; `Upload Mode: UART0 / Hardware CDC` | Leave **921,600** |
   | External USB-to-UART bridge on UART0 | `USB CDC On Boot: Disabled`; `Upload Mode: UART0 / Hardware CDC` | Set **2,000,000** before connecting |

   Native USB requires the carrier’s connector to be wired to the ESP32-S3 USB pins (GPIO19 D−, GPIO20 D+); it is not the same as a USB-to-UART connector ([Espressif board pinout](https://docs.espressif.com/projects/esp-idf/en/v5.3/esp32s3/hw-reference/esp32s3/user-guide-devkitc-1.html), [Espressif USB troubleshooting](https://docs.espressif.com/projects/arduino-esp32/en/latest/troubleshooting.html)). The CDC setting selects where Arduino `Serial` goes; 921,600 in the UI is only a line setting for native USB. A physical UART needs approximately **968,000 baud for RX** and **964,000 for TX** at full rate with 8N1 framing, including the packet headers. Use a bridge that reliably supports 2 Mbaud or choose native USB.
4. Upload, reset if needed, and reselect the port that appears after boot. If the first upload cannot connect, hold BOOT, tap RESET, release BOOT, then select the new port and retry ([Espressif CDC flashing guide](https://docs.espressif.com/projects/arduino-esp32/en/latest/tutorials/cdc_dfu_flash.html)).
5. Close Arduino Serial Monitor and any bench script before connecting the Lite UI to the same port. Use the existing Hardware RX or Transmit buttons. Keep the UI in **Half Duplex** for the default firmware. If you intentionally want simultaneous ADC and DAC for bench loopback, set `kPauseRxDuringTx = false` in `radio_config.h`, rebuild, and also select Full Duplex in the UI; simultaneous performance has not been measured on hardware.

## First bench test

Keep the PA and any transmit path disconnected. Test into a high-impedance scope first, not a 50-ohm load or a speaker directly.

1. **DAC idle:** Power ESP32 and DA4 with a shared ground. Scope `VOUTA`: after boot it should sit near 1.25 V. If your hardware uses another DA4 output, change `kDacChannel` in `radio_config.h` (`0=A`, …, `7=H`) and reflash.
2. **ADC:** Start Hardware RX in the UI and apply a small, known 1 kHz sine to GPIO4 with a verified DC bias; 200 mV peak-to-peak about 1.5 V is a starting point. The UI should show a tone near 1 kHz, with no flattening at the limits. A floating input is not a meaningful noise test. To inspect raw sample rate and coding without the UI, run the `rx` command below.
3. **DAC tone:** Stop Hardware RX and use Transmit with a microphone, or close the UI and run the `tx` command below for a repeatable stimulus. The bench script sends a 1 kHz tone of about 0.61 V peak-to-peak around 1.25 V. After the stream finishes and the queue drains, the output should return to midpoint. If the output stays flat, use a logic analyzer to check CS, MOSI, and SCLK: SPI mode 2, 8 MHz, 32 clocks per word; look for `08 00 00 01` at startup to enable the reference and `03 08 00 00` for channel A at idle ([Analog Devices AD5628 data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/AD5628_5648_5668.pdf)).

From the sketch folder, replace `COM10` with your port. Add `--baud 2000000` when using the UART0 build.

```sh
python -m pip install pyserial
python tools/bench_serial.py rx COM10
python tools/bench_serial.py tx COM10
```

The firmware emits `[RATE]` lines when it has serial space. `adc` is samples collected in the last roughly one-second interval; `drop` is ADC samples skipped in that interval due to serial backpressure, not the intended half-duplex pause. `ovf` counts ADC buffer overflow events and `txdrop` counts valid TX packets the DAC queue rejected. `empty` counts DAC queue drains, including an intentional stop; `miss` counts missed DAC timing deadlines. Those four counters are cumulative. `adc_err=0 dac_err=0` indicates initialization succeeded; a nonzero hex value is an [ESP-IDF error code](https://docs.espressif.com/projects/esp-idf/en/release-v5.5/esp32s3/api-reference/system/esp_err.html).

## Firmware layout and protocol

- **`main.cpp`:** Serial buffering, frame parsing, diagnostics, and automatic half-duplex switching. The UI sends no separate start/stop command. ADC packets stream by default, pause when a valid TX frame arrives, and resume after TX goes quiet and queued DAC samples are played.
- **`adc.cpp` / `adc.h`:** Hardware-timed ADC1 with continuous DMA and raw-code extraction. The firmware requests 48 ksample/s; the ADC driver uses an integer clock divider, so the exact rate may differ slightly and should be measured before using the UI’s 48 kHz WAV time base for precision measurements ([ESP-IDF ADC continuous driver](https://docs.espressif.com/projects/esp-idf/en/release-v5.5/esp32s3/api-reference/peripherals/adc_continuous.html), [Espressif ADC clock implementation](https://github.com/espressif/esp-idf/blob/v5.5.3/components/hal/adc_hal.c)).
- **`dac.cpp` / `dac.h`:** Pmod DA4 SPI driver, internal reference enable, selected-channel writes, and hardware-timer-paced playback. A queue absorbs packet bursts; the DAC task writes outside the timer ISR. The host audio and MCU clocks are independent, so watch `empty` and `txdrop` on long runs; this version does not perform adaptive resampling.
- **`board_pins.h` and `radio_config.h`:** Pin mapping and hardware choices. The UI assumes 48 kHz; changing only the firmware sample rate would give the UI the wrong time/frequency scale.

Each packet has two sync bytes, a little-endian unsigned 16-bit sample count, and that many little-endian unsigned 16-bit codes in the range 0–4095. ADC to PC uses `AA BB` (up to 240 codes from this firmware); PC to DAC uses `AA 55` (up to 480 codes). This is the existing UI format, so there is no sequence number, acknowledgement, or CRC. The host test covers malformed and fragmented frames as well as valid packets.

## Verification

The sketch was compiled using Arduino ESP32 core **3.3.8** for both native hardware USB CDC and UART0. The host-side test passed for ADC packet bytes, DAC parser recovery, DAC SPI words, and the 48 kHz timer schedule. The project has not yet been flashed to or measured on your hardware.

To rerun the hardware-independent test from the sketch folder with a C++17 compiler:

```sh
g++ -std=c++17 -O2 -Wall -Wextra tools/protocol_test.cpp -o protocol_test
./protocol_test
```
