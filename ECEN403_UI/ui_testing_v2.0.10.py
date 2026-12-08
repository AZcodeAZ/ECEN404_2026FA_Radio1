import serial
from serial.tools import list_ports

import threading
import time
from datetime import datetime
import os
import wave

import sounddevice as sd

import customtkinter as ctk
from tkinter import messagebox

# FFT and Spectral Visualization Imports
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

# SPI Library
from pyftdi.spi import Ftdi, SpiController

# Config Settings
DEFAULT_PORT = 'COM10'                              # COM Port from Windows Device Manager
FTDI_URL = 'ftdi://ftdi:2232:210352B9E946/1'        # FTDI Device URL for PyFTDI
BAUD_RATE = 921600                                  # UART Speed
SAMPLE_RATE = 50000                                 # Audio Sample Rate
BYTES_PER_SAMPLE = 2                                # 16-bit Audio
FFT_SIZE = 1024                                     # Number of Samples for FFT
SPI_FREQUENCY = 8e6                                 # SPI Clock Frequency (8 MHz)
PLOT_INTERVAL_MS = 50                               # Plot Refresh Rate 
RECORDING_DIRECTORY = "recordings"                  # Saves Audio into Separate Folder

class ArtyRadioUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Radio User Interface")
        self.geometry("700x700")
        ctk.set_appearance_mode("system")

        # Logic Variables
        self.serial_connection = None
        self.spi_device = None
        self.spi_controller = None
        self.is_receiving = False       # State for UART or SPI

        # Important Variables
        self.is_recording_uart = False
        self.is_recording_mic = False
        self.is_transmitting = False

        # Lists for Data Collection
        self.audio_frames_uart = []
        self.audio_frames_mic = []
        self.snr_history = []

        # Circular Buffer for FFT
        self.plot_buffer = np.zeros(FFT_SIZE)
        self.buffer_idx = 0
        self.plot_lock = threading.Lock()

        # Pre-Computing Hanning Window for Optimization
        self.hanning_window = np.hanning(FFT_SIZE)
        
        # Blitting Variable for Matplotlib Optimization
        self.plot_blitting = None

        # Closing Protocol to Stop Plots Cleanly
        self.closing = False
        
        # Prevent Redundant Plotting During Data Collection
        self.active_plotting = False

        self.ui_setup()
        self.protocol("WM_DELETE_WINDOW", self.closing_protocol)


    """
    --------------------------------------------------------------------------------------------------
    UI Setup Layout
    --------------------------------------------------------------------------------------------------
    """


    def ui_setup(self):
        self.label = ctk.CTkLabel(self, text="Radio User Interface", font=("Arial", 20, "bold"))
        self.label.pack(pady=20)

        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(padx=20, pady=20, fill="both", expand=True)

        self.tab_control = self.tabview.add("Radio Control")
        self.tab_visuals = self.tabview.add("Spectral Visualization")

        self.setup_control_tab()
        self.setup_visuals_tab()

    def setup_control_tab(self):
        self.connect_frame = ctk.CTkFrame(self.tab_control)
        self.connect_frame.pack(pady=10, padx=20, fill="x")

        self.inner_connect_frame = ctk.CTkFrame(self.connect_frame, fg_color="transparent")
        self.inner_connect_frame.pack(expand=True)

        # Mode Selection
        self.mode_variable = ctk.StringVar(value="SPI")
        self.mode_switcher = ctk.CTkSegmentedButton(
            self.inner_connect_frame,
            values=["UART", "SPI"],
            variable=self.mode_variable,
            command=self.on_mode_change
        )
        self.mode_switcher.pack(pady=5)
        
        self.port_entry = ctk.CTkEntry(self.inner_connect_frame, placeholder_text="COM Port / URL")
        self.port_entry.insert(0, FTDI_URL)
        # self.port_entry = ctk.CTkComboBox(self.inner_connect_frame, width=220)
        # self.port_entry.set(FTDI_URL)
        self.port_entry.pack(side="left", padx=10, pady=10)

        self.connect_button = ctk.CTkButton(
            self.inner_connect_frame,
            text="Connect",
            fg_color="green",
            command=self.toggle_connection
        )
        self.connect_button.pack(side="left", padx=10)

        self.record_uart_button = ctk.CTkButton(
            self.tab_control,
            text="Record Hardware Audio",
            state="disabled",
            fg_color="blue",
            command=self.toggle_uart_record
        )
        self.record_uart_button.pack(pady=10)

        self.microphone_button = ctk.CTkButton(
            self.tab_control,
            text="Record Microphone",
            fg_color="blue",
            command=self.toggle_microphone
        )
        self.microphone_button.pack(pady=10)

        self.transmit_button = ctk.CTkButton(
            self.tab_control,
            text="Push to Transmit",
            state="disabled",
            fg_color="blue",
            command=self.toggle_transmit
        )
        self.transmit_button.pack(pady=10)

        self.status_indicator = ctk.CTkLabel(
            self.tab_control,
            text="Status: Disconnected",
            text_color="gray"
        )
        self.status_indicator.pack(pady=5)

        self.console = ctk.CTkTextbox(self.tab_control, height=150)
        self.console.pack(padx=20, pady=20, fill="x")
        self.log("System Initialized")

    def setup_visuals_tab(self):
        self.figure = Figure(figsize=(5, 4), dpi=100, facecolor="black")

        # Time Domain Plot
        self.ax_time = self.figure.add_subplot(211)
        self.ax_time.set_title("Time Domain", color="white")
        self.ax_time.set_facecolor("black")
        self.ax_time.set_xlabel("Samples", color="white")
        self.ax_time.set_ylabel("Amplitude", color="white")
        self.ax_time.tick_params(colors="white")
        self.ax_time.set_xlim(0, FFT_SIZE)
        self.ax_time.set_ylim(-32768, 32767)

        self.line_time, =self.ax_time.plot(
            np.arange(FFT_SIZE), 
            self.plot_buffer, 
            color="cyan",
            animated=True
        )

        # Frequency Domain Plot
        self.ax_freq = self.figure.add_subplot(212)
        self.ax_freq.set_title("Frequency Domain", color="white")
        self.ax_freq.set_facecolor("black")
        self.ax_freq.set_xlabel("Frequency (Hz)", color="white")
        self.ax_freq.set_ylabel("Magnitude (dB)", color="white")
        self.ax_freq.tick_params(colors="white")
        self.ax_freq.set_xlim(0, SAMPLE_RATE / 2)
        # self.ax_freq.set_ylim(0, 50000)
        self.ax_freq.set_ylim(-100, 200)
        
        self.line_freq, = self.ax_freq.plot(
            np.linspace(0, SAMPLE_RATE / 2, FFT_SIZE // 2 + 1), 
            np.zeros(FFT_SIZE // 2 + 1), 
            color="red",
            animated=True
        )

        self.figure.tight_layout(h_pad=3)

        # Embed into CTkinter
        self.canvas = FigureCanvasTkAgg(self.figure, master=self.tab_visuals)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        self.snr_label = ctk.CTkLabel(self.tab_visuals, text="SNR: N/A", text_color="white")
        self.snr_label.pack(pady=5)

        # Redraw and Cache Background for Blitting
        self.canvas.draw()
        self.plot_blitting = self.canvas.copy_from_bbox(self.figure.bbox)

        # Bind Resize Event to Update Plots
        self.canvas.get_tk_widget().bind("<Configure>", self.on_resize, add="+")
        
        self.update_plots()


    """
    --------------------------------------------------------------------------------------------------
    Event Handlers and Logic
    --------------------------------------------------------------------------------------------------
    """


    def scan_com_port(self):
        ports = [p.device for p in list_ports.comports()]
        if ports:
            self.port_entry.delete(0, "end")
            self.port_entry.insert(0, ports[0])
            # self.port_entry.configure(values=ports)
            # self.port_entry.set(ports[0])
            if not self.is_receiving:
                self.log(f"Available COM Ports: {', '.join(ports)}")
        else:
            self.port_entry.delete(0, "end")
            # self.port_entry.configure(values=[])
            # self.port_entry.set("")
            if not self.is_receiving:
                self.log("No COM Ports Detected.")
    
    def scan_ftdi_url(self):
        try:
            devices = Ftdi.list_devices()
            if devices:
                desc, intf = devices[0]
                url = f"ftdi://{desc.vid:#06x}:{desc.pid:#06x}:{desc.sn}/{intf}"
                self.port_entry.delete(0, "end")
                self.port_entry.insert(0, url)
                if not self.is_receiving:
                    urls = [f"ftdi://{d.vid:#06x}:{d.pid:#06x}:{d.sn}/{i}" for d, i in devices]
                    self.log(f"Available FTDI Devices: {', '.join(urls)}")
            else:
                self.port_entry.delete(0, "end")
                self.port_entry.insert(0, "")
                if not self.is_receiving:
                    self.log("No FTDI Devices Detected.")
        except Exception as e:
            if not self.is_receiving:
                self.log(f"FTDI Scan Error: {e}")

    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.console.configure(state="normal")
        self.console.insert("end", f"[{timestamp}] {message}\n")
        self.console.see("end")
        self.console.configure(state="disabled")


    def on_mode_change(self, mode):
        # self.port_entry.delete(0, "end")
        # self.port_entry.insert(0, FTDI_URL if mode == "SPI" else DEFAULT_PORT)

        if mode == "SPI":
            self.scan_ftdi_url()
            
            # self.port_entry.delete(0, "end")
            # self.port_entry.insert(0, FTDI_URL)

            # self.port_entry.configure(values=[])
            # self.port_entry.set(FTDI_URL)
        else:
            self.scan_com_port()

    def on_resize(self, event):
        dpi = self.figure.dpi
        width = event.width / dpi
        height = event.height / dpi
        self.figure.set_size_inches(width, height, forward=False)
        self.figure.tight_layout(h_pad=3)
        self.canvas.draw()
        self.plot_blitting = self.canvas.copy_from_bbox(self.figure.bbox)


    """
    --------------------------------------------------------------------------------------------------
    Connection Logic
    --------------------------------------------------------------------------------------------------
    """


    def toggle_connection(self):
        if not self.is_receiving:
            mode = self.mode_variable.get()

            try:
                if mode == "UART":
                    self.serial_connection = serial.Serial(self.port_entry.get(), BAUD_RATE, timeout=0.1)
                    self.serial_connection.reset_input_buffer()
                    self.serial_connection.reset_output_buffer()
                    time.sleep(0.5)
                    self.log(f"Connected to UART: {self.port_entry.get()}")
                else:
                    self.spi_controller = SpiController()
                    self.spi_controller.configure(self.port_entry.get())
                    self.spi_device = self.spi_controller.get_port(cs=0, freq=SPI_FREQUENCY, mode=0)
                    self.log(f"Connected to SPI: {self.port_entry.get()} at {SPI_FREQUENCY/1e6} MHz")
                
                self.is_receiving = True
                self.thread = threading.Thread(target=self.data_listener_worker, daemon=True)
                self.thread.start()

                self.connect_button.configure(text="Disconnect", fg_color="red")
                self.record_uart_button.configure(state="normal")
                self.transmit_button.configure(state="normal")
                self.status_indicator.configure(text=f"Status: {mode} Connected", text_color="green")
            
            except Exception as e:
                messagebox.showerror("Connection Error", str(e))
                self.log(f"Connection Failed: {str(e)}")

        else:
            self.cleanup_connection()
    
    def cleanup_connection(self):
        # Stopping Recordings if Active
        if self.is_recording_uart:
            self.toggle_uart_record()
        if self.is_recording_mic:
            self.toggle_microphone()
        if self.is_transmitting:
            self.toggle_transmit()
        
        # Stopping Listener Loop
        self.is_receiving = False

        # Shutting Down Hardware Connections
        try:
            if self.serial_connection:
                self.serial_connection.close()
            if self.spi_controller:
                self.spi_controller.terminate()
        except Exception as e:
            self.log(f"Cleanup Error: {e}")

        self.serial_connection = None
        self.spi_device = None
        self.spi_controller = None

        self.connect_button.configure(text="Connect", fg_color="green")
        self.record_uart_button.configure(state="disabled", text="Record Hardware Audio", fg_color="blue")
        self.transmit_button.configure(state="disabled", text="Push to Transmit", fg_color="blue")
        self.status_indicator.configure(text="Status: Disconnected", text_color="gray")
        self.log("Disconnected and Cleaned Up Resources")


    """
    --------------------------------------------------------------------------------------------------
    Recording Logic
    --------------------------------------------------------------------------------------------------
    """


    def toggle_uart_record(self):
        if not self.is_recording_uart:
            self.audio_frames_uart = []
            self.is_recording_uart = True
            self.record_uart_button.configure(text="Stop Hardware Recording", fg_color="red")
            self.log("Started Hardware Audio Recording")

        else:
            self.is_recording_uart = False
            with self.plot_lock:
                frames_snapshot = list(self.audio_frames_uart)
            self.record_uart_button.configure(text="Record Hardware Audio", fg_color="blue")
            self.save_to_wav(frames_snapshot, "hardware_recording")
        
    def data_listener_worker(self):
        mode = self.mode_variable.get()
        while self.is_receiving:
            try:
                if mode == "UART" and self.serial_connection:
                    if self.serial_connection.in_waiting >= 64:
                        raw_bytes = self.serial_connection.read(self.serial_connection.in_waiting)
                        for i in range(0, len(raw_bytes) - 1, 2):
                            self.process_sample(raw_bytes[i:i+2])
                
                elif mode == "SPI" and self.spi_device:
                    raw_bytes = self.spi_device.exchange([], BYTES_PER_SAMPLE)
                    self.process_sample(raw_bytes)
                    time.sleep(1 / SAMPLE_RATE)
                
                else:
                    time.sleep(0.001)
                
            except Exception as e:
                # self.log(f"Data Listener Error: {e}")
                self.after(0, self.log, f"Connection Lost: {e}")
                self.after(0, self.log, "Hardware Disconnected. Replug and Reconnect to Resume.")
                self.after(0, self.cleanup_connection)
                break
    
    def process_sample(self, raw_bytes):
        if len(raw_bytes) == BYTES_PER_SAMPLE:
            sample = int.from_bytes(raw_bytes, byteorder='little', signed=False) & 0x0FFF
            if self.is_recording_uart:
                with self.plot_lock:
                    self.plot_buffer[self.buffer_idx] = sample
                    self.buffer_idx = (self.buffer_idx + 1) % FFT_SIZE
                    self.audio_frames_uart.append(sample.to_bytes(BYTES_PER_SAMPLE, byteorder='little'))
    
    def toggle_microphone(self):
        if not self.is_recording_mic:
            self.audio_frames_mic = []
            self.is_recording_mic = True
            
            try:
                self.mic_stream = sd.InputStream(
                    samplerate=SAMPLE_RATE,
                    channels=1,
                    dtype='int16',
                    callback=self.mic_callback
                )
                self.mic_stream.start()
                self.microphone_button.configure(text="Stop Microphone Recording", fg_color="red")
                self.log("Started Microphone Recording")
            except Exception as e:
                self.log(f"Microphone Error: {e}")
                self.is_recording_mic = False
        else:
            self.log("Stopping Microphone Recording")
            self.is_recording_mic = False
            if hasattr(self, 'mic_stream'):
                self.log("Stopping Microphone Stream")
                self.mic_stream.stop()
                self.mic_stream.close()
            self.microphone_button.configure(text="Record Microphone", fg_color="blue")
            self.save_to_wav(self.audio_frames_mic, "microphone_recording")
    
    def mic_callback(self, indata, frames, time_info, status):
        if self.is_recording_mic:
            self.audio_frames_mic.append(indata.tobytes())
            samples = indata.flatten()
            
            with self.plot_lock:
                n = len(samples)
                if n >= FFT_SIZE:
                    self.plot_buffer[:] = samples [-FFT_SIZE:]
                    self.buffer_idx = 0
                else:
                    end_idx = self.buffer_idx + n
                    if end_idx < FFT_SIZE:
                        self.plot_buffer[self.buffer_idx:end_idx] = samples
                    else:
                        first_part = FFT_SIZE - self.buffer_idx
                        self.plot_buffer[self.buffer_idx:] = samples[:first_part]
                        self.plot_buffer[:n - first_part] = samples[first_part:]
                    self.buffer_idx = end_idx % FFT_SIZE


    """
    --------------------------------------------------------------------------------------------------
    Transmit Logic
    --------------------------------------------------------------------------------------------------
    """


    def toggle_transmit(self):
        if not self.is_transmitting:
            self.is_transmitting = True
            self.tx_mode = self.mode_variable.get()
            self.transmit_button.configure(text="Stop Transmit", fg_color="red")
            self.log(f"Started Transmitting in {self.tx_mode} Mode")
            self.tx_stream = sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype='int16',
                callback=self.tx_callback
            )
            self.tx_stream.start()
        
        else:
            self.is_transmitting = False
            self.tx_stream.stop()
            self.tx_stream.close()
            self.transmit_button.configure(text="Push to Transmit", fg_color="blue")
            self.log("Stopped Transmitting")
    
    def tx_callback(self, indata, frames, time_info, status):
        if self.is_transmitting:
            raw = indata.tobytes()
            
            try:
                if self.tx_mode == "UART" and self.serial_connection:
                    self.serial_connection.write(raw)
                elif self.spi_device:
                    self.spi_device.write(list(raw))
            except Exception as e:
                print(f"Transmit Error: {e}")


    """
    --------------------------------------------------------------------------------------------------    
    SNR and File Saving Logic
    --------------------------------------------------------------------------------------------------
    """


    def calculate_snr(self, frames, source='int16'):
        if not frames:
            return 0.0
        
        audio_data = np.frombuffer(b''.join(frames), dtype=np.int16).astype(np.float32)
        if len(audio_data) == 0:
            return 0.0
        
        if source == 'fpga':
            audio_data = audio_data - 2048.0

        segment = audio_data[-FFT_SIZE:] if len(audio_data) >= FFT_SIZE else audio_data
        segment = segment - np.mean(segment)
        window = self.hanning_window if len(segment) == FFT_SIZE else np.hanning(len(segment))
        fft_magnitude = np.abs(np.fft.rfft(segment * window))
        power = fft_magnitude ** 2

        if np.sum(power) == 0:
            return 0.0

        peak_bin = int(np.argmax(power))
        bin_hz = peak_bin * SAMPLE_RATE / len(segment)
        print(f"[DEBUG] peak_bin={peak_bin}  -> {bin_hz:.1f} Hz")
        guard = 10

        bin_width = 2
        signal_bins = power[max(0, peak_bin - bin_width): peak_bin + bin_width + 1]
        signal_power = np.sum(signal_bins)
    
        noise_bins = np.concatenate([
            power[:max(0, peak_bin - guard)],
            power[min(len(power), peak_bin + guard + 1):]
        ])

        if len(noise_bins) == 0 or np.sum(noise_bins) == 0:
            return 0.0

        return round(10 * np.log10(signal_power / np.sum(noise_bins)), 2)
    
    def save_to_wav(self, frames, prefix):
        if not frames:
            self.log(f"No Data to Save.")
            return
        
        source = 'fpga' if prefix == "hardware_recording" else "int16"
        snr_value = self.calculate_snr(frames, source=source)

        # Saves Audio into Separate Folder to not Clutter Folder
        os.makedirs(RECORDING_DIRECTORY, exist_ok=True)
        filename = os.path.join(RECORDING_DIRECTORY, f"{prefix}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.wav")

        try:
            with wave.open(filename, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(BYTES_PER_SAMPLE)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(b''.join(frames))
            
            self.log(f"Saved to {filename}")
            self.log(f"Calculated SNR: {snr_value} dB")

            if snr_value > 30:
                self.log("SNR is Excellent.")
            elif snr_value > 15:
                self.log("SNR is Good.")
            else:
                self.log("SNR is Poor.")
            
        except Exception as e:
            self.log(f"Error Saving WAV: {e}")


    """
    --------------------------------------------------------------------------------------------------
    Plotting Logic
    --------------------------------------------------------------------------------------------------
    """


    def update_plots(self):
        is_active = self.is_recording_uart or self.is_recording_mic

        if is_active and self.plot_blitting is not None:
            with self.plot_lock:
                buffer_copy = np.roll(self.plot_buffer, -self.buffer_idx)

            # fft_result = np.abs(np.fft.rfft(buffer_copy * self.hanning_window))
            # if np.count_nonzero(buffer_copy) < FFT_SIZE // 2:
            #    return

            buffer_copy = buffer_copy - np.mean(buffer_copy)
            fft_linear = np.abs(np.fft.rfft(buffer_copy * self.hanning_window))
            fft_result = 20 * np.log10(fft_linear + 1e-10)

            self.line_time.set_ydata(buffer_copy)
            self.line_freq.set_ydata(fft_result)

            # Blitting Optimization: Restore Background, Draw Updated Lines, and Blit to Canvas
            self.canvas.restore_region(self.plot_blitting)

            # Drawing Updated Lines
            self.ax_time.draw_artist(self.line_time)
            self.ax_freq.draw_artist(self.line_freq)
            
            # Blitting to Canvas
            self.canvas.blit(self.figure.bbox)

            # Flushing Events to Ensure Smooth Updates
            self.canvas.flush_events()

            # Live SNR Update
            power = fft_linear ** 2
            if np.sum(power) > 0:
                peak_bin = int(np.argmax(power))
                guard = 10
                bin_width = 2

                signal_bins = power[max(0, peak_bin - bin_width): peak_bin + bin_width + 1]
                signal_power = np.sum(signal_bins)

                noise_bins = np.concatenate([
                    power[:max(0, peak_bin - guard)],
                    power[min(len(power), peak_bin + guard + 1):]
                ])

                if len(noise_bins) > 0 and np.mean(noise_bins) > 0:
                    live_snr = 10 * np.log10(signal_power / np.sum(noise_bins))

                    self.snr_history.append(live_snr)
                    if len(self.snr_history) > 10:
                        self.snr_history.pop(0)
                    smoothed_snr = np.mean(self.snr_history)

                    color = "lime" if smoothed_snr > 30 else "yellow" if smoothed_snr > 15 else "red"
                    self.snr_label.configure(text=f"SNR: {smoothed_snr:.1f} dB", text_color=color)

            self.active_plotting = True
        
        elif self.active_plotting:
            # Resetting Plots to Default State When Not Active
            self.plot_buffer.fill(0)
            self.buffer_idx = 0
            self.line_time.set_ydata(self.plot_buffer)
            self.line_freq.set_ydata(np.zeros(FFT_SIZE // 2 + 1))
            self.snr_label.configure(text="SNR: N/A", text_color="white")

            self.canvas.draw()
            self.plot_blitting = self.canvas.copy_from_bbox(self.figure.bbox)
            self.active_plotting = False
        
        if not self.closing:
            self.after(PLOT_INTERVAL_MS, self.update_plots)

    def closing_protocol(self):
        self.closing = True
        self.cleanup_connection()
        self.destroy()
    
if __name__ == "__main__":
    app = ArtyRadioUI()
    app.mainloop()