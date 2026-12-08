import serial
import threading
import time
import wave

import sounddevice as sd

import customtkinter as ctk
from tkinter import messagebox

# FFT and Spectral Visualization Imports
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

# SPI library
from pyftdi.spi import SpiController

# Config Settings
DEFAULT_PORT = 'COM6'   # COM port from Windows Device Manager
BAUD_RATE = 921600      # UART Speed (Matched to ESP32)
SAMPLE_RATE = 16000     # Audio Sample Rate in Hz
BYTES_PER_SAMPLE = 2    # 16-bit audio = 2 bytes
FFT_SIZE = 1024         # Number of samples per FFT frame
SPI_FREQ = 8e6          # 8 MHz SPI Clock for Arty S7 hardware + adc/dac
PLOT_INTERVAL_MS = 50   # Plot refresh rate: 50ms = 20fps

class ArtyRadioUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("ECEN403: FPGA Radio Interface")
        self.geometry("700x700")
        ctk.set_appearance_mode("system")

        # Logic Variables
        self.serial_conn = None
        self.spi_device = None
        self.spi_controller = None
        self.is_receiving = False   # State for either UART or SPI

        # Recording Variables
        self.is_recording_uart = False
        self.is_recording_mic = False

        # Independent Lists For Data
        self.uart_audio_frames = []
        self.mic_audio_frames = []

        # Circular buffer: write index tracked separately to avoid np.roll per sample
        self.plot_buffer = np.zeros(FFT_SIZE)
        self._buf_idx = 0
        self.plot_lock = threading.Lock()

        # Pre-compute Hanning window once — reused every FFT frame
        self.hanning_window = np.hanning(FFT_SIZE)

        # Blitting: cached background of the static figure (axes, labels, ticks)
        # Restored each frame so only the data lines are redrawn — not the full figure
        self._plot_bg = None

        # Closing flag to stop update_plots loop cleanly
        self.closing = False

        # Track whether plots were active last frame to avoid redundant idle redraws
        self._was_active = False

        self.setup_ui()
        self.protocol("WM_DELETE_WINDOW", self.closing_protocol)

    # -------------------------------------------------------------------------
    # UI Setup
    # -------------------------------------------------------------------------
    def setup_ui(self):
        self.label = ctk.CTkLabel(self, text="FPGA Radio UI", font=("Arial", 20, "bold"))
        self.label.pack(pady=20)

        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(padx=20, pady=20, fill="both", expand=True)

        self.tab_control = self.tabview.add("Radio Control")
        self.tab_visuals = self.tabview.add("Spectral Visualization")

        self.setup_control_tab()
        self.setup_visual_tab()

    def setup_control_tab(self):
        self.conn_frame = ctk.CTkFrame(self.tab_control)
        self.conn_frame.pack(pady=10, padx=20, fill="x")

        self.inner_conn_frame = ctk.CTkFrame(self.conn_frame, fg_color="transparent")
        self.inner_conn_frame.pack(expand=True)

        # Mode Selector: UART/SPI toggle
        self.mode_var = ctk.StringVar(value="SPI")
        self.mode_switch = ctk.CTkSegmentedButton(
            self.inner_conn_frame,
            values=["UART", "SPI"],
            variable=self.mode_var,
            command=self.on_mode_change
        )
        self.mode_switch.pack(pady=5)

        self.port_entry = ctk.CTkEntry(self.inner_conn_frame, placeholder_text="Port/URL")
        self.port_entry.insert(0, "ftdi://ftdi:2232:h/1")  # FTDI target for Arty
        self.port_entry.pack(side="left", padx=10, pady=10)

        self.connect_btn = ctk.CTkButton(
            self.inner_conn_frame,
            text="Connect FPGA",
            fg_color="green",
            command=self.toggle_connection
        )
        self.connect_btn.pack(side="left", padx=10)

        self.record_uart_btn = ctk.CTkButton(
            self.tab_control,
            text="Start FPGA Recording",
            state="disabled",
            command=self.toggle_uart_record
        )
        self.record_uart_btn.pack(pady=10)

        self.microphone_btn = ctk.CTkButton(
            self.tab_control,
            text="Start Microphone",
            fg_color="#1f538d",
            command=self.toggle_microphone
        )
        self.microphone_btn.pack(pady=10)

        self.status_indicator = ctk.CTkLabel(
            self.tab_control,
            text="Status: Offline",
            text_color="gray"
        )
        self.status_indicator.pack(pady=5)

        self.console = ctk.CTkTextbox(self.tab_control, height=150)
        self.console.pack(pady=20, padx=20, fill="x")
        self.log("System initialized.")

    def setup_visual_tab(self):
        self.fig = Figure(figsize=(5, 4), dpi=100, facecolor="#2b2b2b")

        # Time domain plot
        self.ax_time = self.fig.add_subplot(211)
        self.ax_time.set_title("Time Domain", color="white")
        self.ax_time.set_facecolor("black")
        self.ax_time.tick_params(colors="white")
        self.ax_time.set_ylim(0, FFT_SIZE)
        self.ax_time.set_xlabel("Samples", color="white")
        self.ax_time.set_ylabel("Amplitude", color="white")

        # animated=True tells matplotlib this line is managed by blitting —
        # it will not be included in the static background capture
        self.line_time, = self.ax_time.plot(
            np.arange(FFT_SIZE), self.plot_buffer,
            color="cyan", animated=True
        )

        # Frequency domain plot
        self.ax_freq = self.fig.add_subplot(212)
        self.ax_freq.set_title("Frequency Domain", color="white")
        self.ax_freq.set_facecolor("black")
        self.ax_freq.tick_params(colors="white")
        self.ax_freq.set_xlim(0, SAMPLE_RATE / 2)
        self.ax_freq.set_ylim(0, 50000)
        self.ax_freq.set_xlabel("Frequency (Hz)", color="white")
        self.ax_freq.set_ylabel("Magnitude", color="white")

        self.line_freq, = self.ax_freq.plot(
            np.linspace(0, SAMPLE_RATE / 2, FFT_SIZE // 2 + 1),
            np.zeros(FFT_SIZE // 2 + 1),
            color="red", animated=True
        )

        self.fig.tight_layout(h_pad=3)

        # Embed into Tkinter
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.tab_visuals)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        self.snr_label = ctk.CTkLabel(self.tab_visuals, text="SNR: N/A", text_color="white")
        self.snr_label.pack(pady=5)

        # Full draw once to render static elements (axes, labels, ticks),
        # then capture the background for blitting
        self.canvas.draw()
        self._plot_bg = self.canvas.copy_from_bbox(self.fig.bbox)

        # Recapture background if the window is resized — axes reflow so the
        # cached background would become stale without this
        self.canvas.get_tk_widget().bind("<Configure>", self._on_resize)

        self.update_plots()

    # -------------------------------------------------------------------------
    # Event Handlers
    # -------------------------------------------------------------------------
    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.console.configure(state="normal")
        self.console.insert("end", f"[{timestamp}] {message}\n")
        self.console.see("end")
        self.console.configure(state="disabled")

    def on_mode_change(self, mode):
        """Auto-fill port entry when switching UART/SPI."""
        self.port_entry.delete(0, "end")
        self.port_entry.insert(0, "ftdi://ftdi:2232:h/1" if mode == "SPI" else DEFAULT_PORT)

    def _on_resize(self, event):
        """Recapture the static background after the canvas is resized."""
        self.fig.tight_layout(h_pad=3)
        self.canvas.draw()
        self._plot_bg = self.canvas.copy_from_bbox(self.fig.bbox)

    # -------------------------------------------------------------------------
    # Connection Logic
    # -------------------------------------------------------------------------
    def toggle_connection(self):
        if not self.is_receiving:
            mode = self.mode_var.get()
            try:
                if mode == "UART":
                    self.serial_conn = serial.Serial(self.port_entry.get(), BAUD_RATE, timeout=0.1)
                    self.serial_conn.reset_input_buffer()
                    self.serial_conn.reset_output_buffer()
                    time.sleep(0.1)
                    self.log(f"UART Connected: {self.port_entry.get()}")
                else:
                    self.spi_controller = SpiController()
                    self.spi_controller.configure(self.port_entry.get())
                    self.spi_device = self.spi_controller.get_port(cs=0, freq=SPI_FREQ, mode=0)
                    self.log("SPI Connected via FTDI.")

                self.is_receiving = True
                self.thread = threading.Thread(target=self.data_listener_worker, daemon=True)
                self.thread.start()

                self.connect_btn.configure(text="Disconnect", fg_color="red")
                self.record_uart_btn.configure(state="normal")
                self.status_indicator.configure(text=f"Status: {mode} ACTIVE", text_color="green")

            except Exception as e:
                messagebox.showerror("Connection Error", str(e))
                self.log(f"Error: {e}")
        else:
            self.cleanup_connection()

    def cleanup_connection(self):
        # 1. Stop active recordings before closing ports
        if self.is_recording_uart:
            self.toggle_uart_record()
        if self.is_recording_mic:
            self.toggle_microphone()

        # 2. Stop listener loop
        self.is_receiving = False

        # 3. Shutdown hardware
        try:
            if self.serial_conn:
                self.serial_conn.close()
            if self.spi_controller:
                self.spi_controller.terminate()
        except Exception as e:
            self.log(f"Cleanup warning: {e}")

        # 4. Reset state
        self.serial_conn = None
        self.spi_device = None
        self.spi_controller = None

        # 5. Reset UI
        self.connect_btn.configure(text="Connect FPGA", fg_color="green")
        self.record_uart_btn.configure(state="disabled", text="Start FPGA Recording", fg_color="#1f538d")
        self.status_indicator.configure(text="Status: Offline", text_color="gray")
        self.log("Disconnected and hardware released.")

    # -------------------------------------------------------------------------
    # Recording Logic
    # -------------------------------------------------------------------------
    def toggle_uart_record(self):
        if not self.is_recording_uart:
            self.uart_audio_frames = []
            self.is_recording_uart = True
            self.record_uart_btn.configure(text="STOP & SAVE DATA", fg_color="orange")
            self.log("Recording FPGA Data Stream.")
        else:
            self.is_recording_uart = False
            self.record_uart_btn.configure(text="Start FPGA Recording", fg_color="#1f538d")
            self.save_to_wav(self.uart_audio_frames, "fpga_capture")

    def data_listener_worker(self):
        # Cache mode once — avoids repeated Tkinter calls from background thread
        mode = self.mode_var.get()
        while self.is_receiving:
            try:
                if mode == "UART" and self.serial_conn:
                    if self.serial_conn.in_waiting >= 64:
                        raw_bytes = self.serial_conn.read(self.serial_conn.in_waiting)
                        for i in range(0, len(raw_bytes) - 1, 2):
                            self.process_sample(raw_bytes[i:i+2])

                elif mode == "SPI" and self.spi_device:
                    raw_bytes = self.spi_device.exchange([], BYTES_PER_SAMPLE)
                    self.process_sample(raw_bytes)
                else:
                    time.sleep(0.001)

            except Exception as e:
                self.log(f"Data Listener Error: {e}")
                break

    def process_sample(self, raw_bytes):
        """Write one 12-bit FPGA sample into the circular plot buffer."""
        if len(raw_bytes) == BYTES_PER_SAMPLE:
            sample = int.from_bytes(raw_bytes, byteorder='little', signed=False) & 0x0FFF
            with self.plot_lock:
                self.plot_buffer[self._buf_idx] = sample
                self._buf_idx = (self._buf_idx + 1) % FFT_SIZE
            if self.is_recording_uart:
                self.uart_audio_frames.append(raw_bytes)

    def toggle_microphone(self):
        if not self.is_recording_mic:
            self.mic_audio_frames = []
            self.is_recording_mic = True
            try:
                self.mic_stream = sd.InputStream(
                    samplerate=SAMPLE_RATE,
                    channels=1,
                    dtype='int16',
                    callback=self.mic_callback
                )
                self.mic_stream.start()
                self.microphone_btn.configure(text="Stop Mic & Save", fg_color="orange")
                self.log("Microphone active.")
            except Exception as e:
                self.log(f"Mic Error: {e}")
                self.is_recording_mic = False
        else:
            self.log("Stopping microphone recording.")
            self.is_recording_mic = False
            if hasattr(self, 'mic_stream'):
                self.log("Closing microphone stream.")
                self.mic_stream.stop()
                self.mic_stream.close()
            self.microphone_btn.configure(text="Start Microphone", fg_color="#1f538d")
            self.save_to_wav(self.mic_audio_frames, "mic_capture")

    def mic_callback(self, indata, frames, time, status):
        if self.is_recording_mic:
            self.mic_audio_frames.append(indata.tobytes())
            samples = indata.flatten()
            with self.plot_lock:
                n = len(samples)
                if n >= FFT_SIZE:
                    self.plot_buffer[:] = samples[-FFT_SIZE:]
                    self._buf_idx = 0
                else:
                    end_idx = self._buf_idx + n
                    if end_idx <= FFT_SIZE:
                        self.plot_buffer[self._buf_idx:end_idx] = samples
                    else:
                        first_part = FFT_SIZE - self._buf_idx
                        self.plot_buffer[self._buf_idx:] = samples[:first_part]
                        self.plot_buffer[:n - first_part] = samples[first_part:]
                    self._buf_idx = end_idx % FFT_SIZE

    # -------------------------------------------------------------------------
    # SNR and File Saving
    # -------------------------------------------------------------------------
    def calculate_snr(self, frames, source='int16'):
        if not frames:
            return 0.0

        audio_data = np.frombuffer(b''.join(frames), dtype=np.int16).astype(np.float32)
        if len(audio_data) == 0:
            return 0.0

        if source == 'fpga':
            audio_data = audio_data - 2048.0

        segment = audio_data[-FFT_SIZE:] if len(audio_data) >= FFT_SIZE else audio_data
        window = self.hanning_window if len(segment) == FFT_SIZE else np.hanning(len(segment))
        fft_magnitude = np.abs(np.fft.rfft(segment * window))
        power = fft_magnitude ** 2

        if np.sum(power) == 0:
            return 0.0

        peak_bin = int(np.argmax(power))
        guard = 10
        noise_bins = np.concatenate([
            power[:max(0, peak_bin - guard)],
            power[min(len(power), peak_bin + guard + 1):]
        ])

        if len(noise_bins) == 0 or np.mean(noise_bins) == 0:
            return 0.0

        return round(10 * np.log10(power[peak_bin] / np.mean(noise_bins)), 2)

    def save_to_wav(self, frames, prefix):
        if not frames:
            self.log("No data to save.")
            return

        source = 'fpga' if prefix == "fpga_capture" else 'int16'
        snr_value = self.calculate_snr(frames, source=source)
        filename = f"{prefix}_{int(time.time())}.wav"

        try:
            with wave.open(filename, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(BYTES_PER_SAMPLE)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(b''.join(frames))

            self.log(f"Saved to {filename}")
            self.log(f"--- Quality Check: SNR = {snr_value:.2f} dB ---")

            if snr_value > 30:
                self.log("Quality: Excellent")
            elif snr_value > 15:
                self.log("Quality: Acceptable")
            else:
                self.log("Quality: Poor (High Noise)")

        except Exception as e:
            self.log(f"Save failed: {e}")

    # -------------------------------------------------------------------------
    # Plot Update — Blitting
    # -------------------------------------------------------------------------
    def update_plots(self):
        is_active = self.is_recording_uart or self.is_recording_mic

        if is_active and self._plot_bg is not None:
            # Snapshot buffer in time order
            with self.plot_lock:
                buffer_copy = np.roll(self.plot_buffer, -self._buf_idx)

            # Compute FFT using pre-computed window
            fft_result = np.abs(np.fft.rfft(buffer_copy * self.hanning_window))

            self.line_time.set_ydata(buffer_copy)
            self.line_freq.set_ydata(fft_result)

            # BLITTING:
            # 1. Restore the cached static background (axes, labels, ticks)
            #    — this erases only the previous data lines, not the whole figure
            self.canvas.restore_region(self._plot_bg)

            # 2. Draw only the two animated data lines directly onto the canvas
            self.ax_time.draw_artist(self.line_time)
            self.ax_freq.draw_artist(self.line_freq)

            # 3. Push the updated region to the screen — much cheaper than draw_idle()
            self.canvas.blit(self.fig.bbox)

            # 4. Process pending GUI events without blocking the main loop
            self.canvas.flush_events()

            # Live SNR update
            power = fft_result ** 2
            if np.sum(power) > 0:
                peak_bin = int(np.argmax(power))
                guard = 10
                noise_bins = np.concatenate([
                    power[:max(0, peak_bin - guard)],
                    power[min(len(power), peak_bin + guard + 1):]
                ])
                if len(noise_bins) > 0 and np.mean(noise_bins) > 0:
                    live_snr = 10 * np.log10(power[peak_bin] / np.mean(noise_bins))
                    color = "lime" if live_snr > 30 else "yellow" if live_snr > 15 else "red"
                    self.snr_label.configure(text=f"SNR: {live_snr:.1f} dB", text_color=color)

            self._was_active = True

        elif self._was_active:
            # Transition to idle: clear plots with a single full redraw,
            # then recapture the background for the next active session
            self.plot_buffer.fill(0)
            self._buf_idx = 0
            self.line_time.set_ydata(self.plot_buffer)
            self.line_freq.set_ydata(np.zeros(FFT_SIZE // 2 + 1))
            self.snr_label.configure(text="SNR: N/A", text_color="white")

            self.canvas.draw()
            self._plot_bg = self.canvas.copy_from_bbox(self.fig.bbox)
            self._was_active = False

        if not self.closing:
            self.after(PLOT_INTERVAL_MS, self.update_plots)

    def closing_protocol(self):
        self.closing = True
        self.cleanup_connection()
        self.destroy()

if __name__ == "__main__":
    app = ArtyRadioUI()
    app.mainloop()