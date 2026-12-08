"""Measures how many RX samples per second actually arrive from the ESP32, with no UI running.

Close the Radio UI first (it holds the port), then run:  python rx_rate_check.py [COM port]
The firmware samples at exactly 48,000/s. If this script also sees well under 48,000/s, samples are lost
before they reach the PC (USB link or firmware); if it sees ~48,000/s, the UI is losing them.
"""
import sys
import time

import serial
from serial.tools import list_ports

SECONDS = 10
ESP32_USB_VIDS = (0x303A, 0x10C4, 0x1A86)
SYNC = b'\xAA\xBB'
HEADER = 4                      # Sync Bytes + uint16 Sample Count

port_name = sys.argv[1] if len(sys.argv) > 1 else next(
    (p.device for p in list_ports.comports() if p.vid in ESP32_USB_VIDS), None)
if port_name is None:
    sys.exit("No ESP32 port found; pass the COM port, e.g. python rx_rate_check.py COM10")

port = serial.Serial(port_name, 921600, timeout=0.1)
port.reset_input_buffer()
print(f"Reading {port_name} for {SECONDS} s...")

buf, samples, packets, skipped, total_bytes, max_gap = b'', 0, 0, 0, 0, 0.0
start = last_data = time.monotonic()
while time.monotonic() - start < SECONDS:
    chunk = port.read(max(1, port.in_waiting))
    now = time.monotonic()
    if chunk:
        max_gap = max(max_gap, now - last_data)
        last_data = now
        total_bytes += len(chunk)
    buf += chunk
    i = 0
    while True:
        j = buf.find(SYNC, i)
        if j < 0 or j + HEADER > len(buf):
            skipped += (len(buf) - i) if j < 0 else (j - i)
            i = len(buf) if j < 0 else j
            break
        count = buf[j + 2] | (buf[j + 3] << 8)
        end = j + HEADER + 2 * count
        if not 0 < count <= 1024:
            skipped += j + 1 - i
            i = j + 1
            continue
        if end > len(buf):
            skipped += j - i
            i = j
            break
        skipped += j - i
        samples += count
        packets += 1
        i = end
    buf = buf[i:]
port.close()

elapsed = time.monotonic() - start
print(f"Samples/s: {samples / elapsed:,.0f} of 48,000 ({100 * samples / elapsed / 48000:.0f}%)")
print(f"Bytes/s:   {total_bytes / elapsed:,.0f}  ·  Packets: {packets:,}  ·  Bytes outside packets: {skipped:,}")
print(f"Longest wait between reads with data: {1000 * max_gap:.0f} ms")
