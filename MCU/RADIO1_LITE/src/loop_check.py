"""Test the Radio1 Lite wired DAC-to-ADC loopback without a microphone or scope."""

import argparse
import math
import statistics
import struct
import sys
import threading
import time

import serial

RATE = 48_000
BLOCK = 480
SYNC_ADC = b"\xaa\xbb"
SYNC_DAC = b"\xaa\x55"
STATUS = b"[RATE]"
PHASE_SECONDS = 1.5
SETTLE_SECONDS = 0.35
MAX_ANALYSIS_SAMPLES = 16_384
MIN_ANALYSIS_SAMPLES = 4096


def dac_frame(codes):
    return SYNC_DAC + struct.pack(f"<H{len(codes)}H", len(codes), *codes)


def stimulus_frames():
    tone = [round(2048 + 500 * math.sin(2 * math.pi * i / 48)) for i in range(BLOCK)]
    return [dac_frame([1024] * BLOCK), dac_frame([3072] * BLOCK), dac_frame(tone)]


class AdcParser:
    """Preserve fragmented frames and status lines across serial reads."""

    def __init__(self):
        self.buf = bytearray()
        self.bad_frames = 0

    def feed(self, data):
        self.buf.extend(data)
        while self.buf:
            if self.buf.startswith(SYNC_ADC):
                if len(self.buf) < 4:
                    return
                n = int.from_bytes(self.buf[2:4], "little")
                if not 1 <= n <= 1024:
                    self.bad_frames += 1
                    del self.buf[0]
                    continue
                end = 4 + 2 * n
                if len(self.buf) < end:
                    return
                samples = struct.unpack_from(f"<{n}H", self.buf, 4)
                if any(code > 4095 for code in samples):
                    self.bad_frames += 1
                    del self.buf[0]
                    continue
                del self.buf[:end]
                yield samples
            elif self.buf.startswith(STATUS):
                end = self.buf.find(b"\n")
                if end < 0 and len(self.buf) <= 128:
                    return
                if 0 <= end < 128:
                    yield self.buf[:end].decode("ascii", errors="replace")
                    del self.buf[:end + 1]
                else:
                    del self.buf[0]
            elif SYNC_ADC.startswith(self.buf) or STATUS.startswith(self.buf):
                return
            else:
                del self.buf[0]


def tone_measurement(samples):
    """Scan near 1 kHz to tolerate the ADC clock divider and clock drift."""
    mean = statistics.fmean(samples)
    ac = [sample - mean for sample in samples]
    rms = math.sqrt(statistics.fmean(value * value for value in ac))
    tapered = [
        value * (0.5 - 0.5 * math.cos(2 * math.pi * i / (len(ac) - 1)))
        for i, value in enumerate(ac)
    ]
    best_hz, best_power = 1000, 0.0
    for hz in range(980, 1021):
        coefficient = 2 * math.cos(2 * math.pi * hz / RATE)
        q1 = q2 = 0.0
        for sample in tapered:
            q1, q2 = sample + coefficient * q1 - q2, q1
        power = q1 * q1 + q2 * q2 - coefficient * q1 * q2
        if power > best_power:
            best_power, best_hz = power, hz
    peak = 4 * math.sqrt(best_power) / (len(ac) - 1)
    share = min((peak / (math.sqrt(2) * rms)) ** 2, 1.0) if rms else 0.0
    return best_hz, peak, share


def run_test(port):
    frames = stimulus_frames()
    packets_per_phase = round(PHASE_SECONDS * RATE / BLOCK)
    start = time.monotonic() + 0.4
    finish = start + PHASE_SECONDS * len(frames)
    stop = threading.Event()
    tx_errors = []

    def send():
        try:
            for i in range(packets_per_phase * len(frames)):
                dt = start + i * BLOCK / RATE - time.monotonic()
                if dt > 0:
                    time.sleep(dt)
                if stop.is_set():
                    return
                frame = frames[i // packets_per_phase]
                if port.write(frame) != len(frame):
                    raise IOError("Short serial write")
        except (OSError, serial.SerialException) as exc:
            tx_errors.append(str(exc))
            stop.set()

    parser = AdcParser()
    captures = [[], [], []]
    last_status = None
    idle_samples = 0
    worker = threading.Thread(target=send, daemon=True)
    worker.start()
    try:
        while time.monotonic() < finish + 0.15 and not stop.is_set():
            data = port.read(min(port.in_waiting or 1, 8192))
            elapsed = time.monotonic() - start
            for event in parser.feed(data):
                if isinstance(event, str):
                    last_status = event
                elif elapsed < 0:
                    idle_samples += len(event)
                elif elapsed < PHASE_SECONDS * len(captures):
                    phase = int(elapsed / PHASE_SECONDS)
                    within = elapsed - phase * PHASE_SECONDS
                    if SETTLE_SECONDS <= within < PHASE_SECONDS - 0.10:
                        remaining = MAX_ANALYSIS_SAMPLES - len(captures[phase])
                        captures[phase].extend(event[:remaining])
    finally:
        stop.set()
        worker.join()

    if tx_errors:
        print(f"Serial write failed: {tx_errors[0]}", file=sys.stderr)
        return 1
    if last_status:
        print(last_status)
    print(f"Idle RX samples: {idle_samples:,}; suspicious RX frames: {parser.bad_frames}")
    print("RX samples for low / high / tone: "
          + " / ".join(f"{len(samples):,}" for samples in captures))
    if min(map(len, captures)) < MIN_ANALYSIS_SAMPLES:
        print("INCONCLUSIVE: not enough ADC data while sending. Close the Lite UI, confirm "
              "kPauseRxDuringTx = false, and check the port and baud.")
        return 2

    lo, hi = (statistics.median(samples) for samples in captures[:2])
    hz, peak, share = tone_measurement(captures[2])
    print(f"DAC code 1024 -> ADC median {lo:.1f}")
    print(f"DAC code 3072 -> ADC median {hi:.1f}")
    print(f"ADC step: {hi - lo:+.1f} codes")
    print(f"Near-1-kHz tone: {hz} Hz, {peak:.1f} ADC codes peak, "
          f"roughly {share:.0%} of captured AC power")
    dc_passed = hi - lo >= 100
    tone_passed = peak >= 30 and share >= 0.35
    if dc_passed and tone_passed:
        print("PASS: the wired loopback follows the DAC levels and reproduces the tone.")
        return 0
    if dc_passed:
        print("PARTIAL: DC levels track, but the captured tone is weak or interrupted.")
    elif tone_passed:
        print("PARTIAL: the tone passes, but the input did not follow the DC levels. "
              "Check for AC coupling between the DAC and GPIO4.")
    else:
        print("FAIL: no clear DC step or tone. Check VOUTA (J2 pin 1), GPIO4, "
              "shared ground and DA4 power. Nonzero firmware error codes also need attention.")
    return 2


def main():
    argp = argparse.ArgumentParser(description=__doc__)
    argp.add_argument("port", help="For example COM10 or /dev/ttyACM0")
    argp.add_argument("--baud", type=int, default=921_600,
                      help="921600 for native USB; 2000000 for the UART0 bridge build")
    args = argp.parse_args()
    try:
        with serial.Serial(args.port, args.baud, timeout=0.02, write_timeout=0.5) as port:
            time.sleep(0.4)
            port.reset_input_buffer()
            print("Sending two DC levels and a 1 kHz tone; keep the RF stage disconnected.")
            return run_test(port)
    except (OSError, serial.SerialException) as exc:
        print(f"Cannot run loopback test on {args.port}: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())