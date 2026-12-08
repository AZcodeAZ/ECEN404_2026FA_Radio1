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
        self.is_receiving = False # State for either UART or SPI
        
        # Recording Variables
        self.is_recording_uart = False
        self.is_recording_mic = False
        
        # Independent Lists For Data
        self.uart_audio_frames = []
        self.mic_audio_frames = []

        self.plot_buffer = np.zeros(FFT_SIZE)
        self.plot_lock = threading.Lock()

        self.closing = False

        self.setup_ui()
        self.protocol("WM_DELETE_WINDOW", self.closing_protocol)
    
    # UI Setup
    def setup_ui(self):
        # Title of UI
        self.label = ctk.CTkLabel(self, text="FPGA Radio UI", font=("Arial", 20, "bold"))
        self.label.pack(pady=20)
        
        # Tab View for Control and Visualization
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(padx=20, pady=20, fill="both", expand=True)

        self.tab_control = self.tabview.add("Radio Control")
        self.tab_visuals = self.tabview.add("Spectral Visualization")

        self.setup_control_tab()
        self.setup_visual_tab()

    def setup_control_tab(self):
        # self.label = ctk.CTkLabel(self.tab_control, text="Radio Control", font=("Arial", 20, "bold"))
        # self.label.pack(pady=20)
        
        # Connection part of UI
        self.conn_frame = ctk.CTkFrame(self.tab_control)
        self.conn_frame.pack(pady=10, padx=20, fill="x")

        # Nest frame for better layout control
        self.inner_conn_frame = ctk.CTkFrame(self.conn_frame, fg_color="transparent")
        self.inner_conn_frame.pack(expand=True)

        # Mode Selector: Technical merit addition for UART/SPI toggling
        self.mode_var = ctk.StringVar(value="SPI")
        self.mode_switch = ctk.CTkSegmentedButton(self.inner_conn_frame, values=["UART", "SPI"], variable=self.mode_var)
        self.mode_switch.pack(pady=5)

        self.port_entry = ctk.CTkEntry(self.inner_conn_frame, placeholder_text="Port/URL")
        self.port_entry.insert(0, "ftdi://ftdi:2232:h/1") # FTDI target for Arty
        self.port_entry.pack(side="left", padx=10, pady=10)

        self.connect_btn = ctk.CTkButton(self.inner_conn_frame, text="Connect FPGA", fg_color="green", command=self.toggle_connection)
        self.connect_btn.pack(side="left", padx=10)

        # Separate Buttons for separate functions
        self.record_uart_btn = ctk.CTkButton(self.tab_control, text="Start FPGA Recording", state="disabled", command=self.toggle_uart_record)
        self.record_uart_btn.pack(pady=10)

        self.microphone_btn = ctk.CTkButton(self.tab_control, text="Start Microphone", fg_color="#1f538d", command=self.toggle_microphone)
        self.microphone_btn.pack(pady=10)
        
        # Status indicator changes based on connection state
        self.status_indicator = ctk.CTkLabel(self.tab_control, text="Status: Offline", text_color="gray")
        self.status_indicator.pack(pady=5)

        # Console outout for displaying logs and errors
        self.console = ctk.CTkTextbox(self.tab_control, height=150)
        self.console.pack(pady=20, padx=20, fill="x")
        self.log("System initialized.")

    def setup_visual_tab(self):
        # Initialize Matplotlib figure and subplots for time and frequency domain visualization
        self.fig = Figure(figsize=(5, 4), dpi=100, facecolor="#2b2b2b")

        # Time domain plot setup
        self.ax_time = self.fig.add_subplot(211)
        self.ax_time.set_title("Time Domain", color="white")
        self.ax_time.set_facecolor("black")
        self.ax_time.tick_params(colors="white")
        self.ax_time.set_ylim(-32768, 32767) # Set for 12-bit DAC range from Pmod DA4
        self.line_time, = self.ax_time.plot(np.arange(FFT_SIZE), self.plot_buffer, color="cyan")
        self.ax_time.set_xlabel("Samples", color="white")
        self.ax_time.set_ylabel("Amplitude", color="white")


        # Frequency domain plot setup
        self.ax_freq = self.fig.add_subplot(212)
        self.ax_freq.set_title("Frequency Domain", color="white")
        self.ax_freq.set_facecolor("black")
        self.ax_freq.tick_params(colors="white")
        self.ax_freq.set_xlim(0, SAMPLE_RATE / 2)
        self.ax_freq.set_ylim(0, 50000) # Magnitude scale for FFT

        self.line_freq, = self.ax_freq.plot(np.linspace(0, SAMPLE_RATE / 2, FFT_SIZE // 2 + 1), np.zeros(FFT_SIZE // 2 + 1), color="red")
        self.ax_freq.set_xlabel("Frequency (Hz)", color="white")
        self.ax_freq.set_ylabel("Magnitude", color="white")

        self.fig.tight_layout(h_pad=3)

        # Embed Matplotlib figure into Tkinter UI
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.tab_visuals)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        self.snr_label = ctk.CTkLabel(self.tab_visuals, text="SNR: N/A", text_color="white")
        self.snr_label.pack(pady=5)

        self.update_plots()

    # Define function that displays log timestap in console output in UI
    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.console.configure(state="normal") # normal = allow user to write into log
        self.console.insert("end", f"[{timestamp}] {message}\n")
        self.console.see("end")
        self.console.configure(state="disabled") # disabled = don't allow user to write into log

    # Handles UART/SPI connection and disconnection logic 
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
                    # SPI Setup using pyftdi for Arty S7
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

    # Clean up hardware connection and reset UI elements
    def cleanup_connection(self):
        # 1. Stop active recordings to ensure data is saved before closing ports
        if self.is_recording_uart:
            self.toggle_uart_record()
        
        if self.is_recording_mic:
            self.toggle_microphone()

        # 2. Stop the data listener loop
        self.is_receiving = False

        # 3. Shutdown hardware interfaces
        try:
            if self.serial_conn:
                self.serial_conn.close()
            if self.spi_controller:
                # terminate() handles the underlying FTDI thread/cleanup
                self.spi_controller.terminate()
        except Exception as e:
            self.log(f"Cleanup warning: {e}")

        # 4. Reset state variables
        self.serial_conn = None
        self.spi_device = None
        self.spi_controller = None

        # 5. Reset UI elements to disconnected state
        self.connect_btn.configure(text="Connect FPGA", fg_color="green")
        self.record_uart_btn.configure(state="disabled", text="Start FPGA Recording", fg_color="#1f538d")
        self.status_indicator.configure(text="Status: Offline", text_color="gray")
        
        self.log("Disconnected and hardware released.")

    # FPGA data recording logic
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
        while self.is_receiving:
            try:
                # Toggle logic for handling different protocols
                if self.mode_var.get() == "UART" and self.serial_conn:
                    if self.serial_conn.in_waiting >= 64:
                        raw_bytes = self.serial_conn.read(self.serial_conn.in_waiting)
                        
                        for i in range(0, len(raw_bytes) - 1, 2):
                            sample_bytes = raw_bytes[i:i+2]
                            self.process_sample(sample_bytes)

                elif self.mode_var.get() == "SPI" and self.spi_device:
                    # SPI Master pull: Request 2 bytes from FPGA Slave
                    raw_bytes = self.spi_device.exchange([], BYTES_PER_SAMPLE)
                    self.process_sample(raw_bytes)
                else:
                    time.sleep(0.001)
            except Exception as e:
                self.log(f"Data Listener Error: {e}")
                break

    # Helper to process raw 12-bit samples into plot buffer
    def process_sample(self, raw_bytes):
        if len(raw_bytes) == BYTES_PER_SAMPLE:
            # 12-bit FPGA data is unsigned (0-4095)
            sample = int.from_bytes(raw_bytes, byteorder='little', signed=False) & 0x0FFF

            with self.plot_lock:
                # Update plot buffer
                self.plot_buffer = np.roll(self.plot_buffer, -1)
                self.plot_buffer[-1] = sample

            if self.is_recording_uart:
                self.uart_audio_frames.append(raw_bytes)

    # Microphone recording logic
    def toggle_microphone(self):
        if not self.is_recording_mic:
            self.mic_audio_frames = []
            self.is_recording_mic = True

            try:
                self.mic_stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype='int16', callback=self.mic_callback)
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
            # Overwrite plot buffer with mic data
            samples = indata.flatten()

            with self.plot_lock:
                if len(samples) > FFT_SIZE:
                    self.plot_buffer[:] = samples[-FFT_SIZE:]
                else:
                    self.plot_buffer = np.roll(self.plot_buffer, -len(samples))
                    self.plot_buffer[-len(samples):] = samples

    # New Helper: Calculate SNR in dB
    def calculate_snr(self, frames, source='int16'):
        if not frames:
            return 0.0
        
        audio_data = np.frombuffer(b''.join(frames), dtype=np.int16).astype(np.float32)
        if len(audio_data) == 0:
            return 0.0

        if source == 'fpga':
            audio_data = audio_data - 2048.0

        segment = audio_data[-FFT_SIZE:] if len(audio_data) >= FFT_SIZE else audio_data

        window = np.hanning(len(segment))
        windowed = segment * window
        fft_magnitude = np.abs(np.fft.rfft(windowed))
        power = fft_magnitude ** 2

        if np.sum(power) == 0:
            return 0.0
        
        peak_power = np.argmax(power)
        buffer = 10
        noise_power = np.concatenate([power[:max(0, peak_power - buffer)],
                                      power[min(len(power), peak_power + buffer + 1):]])

        if len(noise_power) == 0:
            return 0.0
        
        signal_power = power[peak_power]
        avg_noise_power = np.mean(noise_power)

        if avg_noise_power == 0:
            return 0.0
        
        snrDB = 10 * np.log10(signal_power / avg_noise_power)
        return round(snrDB, 2)

    # Updated function that saves audio data and reports SNR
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
                
        except Exception as e:
            self.log(f"Save failed: {e}")

    def closing_protocol(self):
        self.closing = True
        self.cleanup_connection()
        self.destroy()

    def update_plots(self):
        # Update Time Domain Plot with New Sample Data
        if self.is_recording_uart or self.is_recording_mic:
            with self.plot_lock:
                buffer_copy = self.plot_buffer.copy()

            self.line_time.set_ydata(buffer_copy)

            # Computing FFT Which Uses Hanning Window to Reduce
            # Spectral Leakage for Better Visualization of Frequency Components
            windowed = buffer_copy * np.hanning(FFT_SIZE)
            fft_result = np.abs(np.fft.rfft(windowed))

            # Update Frequency Domain Plot with New FFT Data
            self.line_freq.set_ydata(fft_result)

            # Live SNR plotting
            power = fft_result ** 2
            if np.sum(power) > 0:
                peak_power = np.argmax(power)
                guard = 10
                peak_noise = np.concatenate([
                    power[:max(0, peak_power - guard)],
                    power[min(len(power), peak_power + guard + 1):]
                ])
                if len(peak_noise) > 0 and np.mean(peak_noise) > 0:
                    live_snr = 10 * np.log10(power[peak_power] / np.mean(peak_noise))
                    color = "lime" if live_snr > 30 else "yellow" if live_snr > 15 else "red"
                    self.snr_label.configure(
                        text=f"SNR: {live_snr:.1f} dB",
                        text_color=color
                    )

            self.canvas.draw_idle()
        else:
            self.plot_buffer.fill(0)
            self.line_time.set_ydata(self.plot_buffer)
            self.line_freq.set_ydata(np.zeros(FFT_SIZE // 2 + 1))
            self.canvas.draw_idle()
            
        # Update Plots Every 100ms or 10 Frames Per Sec
        if not self.closing:
            self.after(100, self.update_plots)

if __name__ == "__main__":
    app = ArtyRadioUI()
    app.mainloop()