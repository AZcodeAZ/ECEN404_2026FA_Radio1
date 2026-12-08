import serial
import sounddevice as sd
import numpy as np

# Configure your ESP32 COM port and baud rate
PORT = 'COM12'        # Change 'COM12' to match your ESP32 port
BAUD = 921600
SAMPLE_RATE = 48000  # 16 kHz audio sampling rate

ser = serial.Serial(PORT, BAUD)

def audio_callback(indata, frames, time, status):
    # Convert float32 [-1.0, 1.0] mic input to 12-bit int [0, 4095]
    samples = ((indata[:, 0] + 1.0) / 2.0 * 4095).astype(np.uint16)
    # Stream raw bytes over serial
    ser.write(samples.tobytes())

print("Streaming PC Microphone to ESP32 DAC... Press Ctrl+C to stop.")
with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, callback=audio_callback):
    while True:
        sd.sleep(1000)