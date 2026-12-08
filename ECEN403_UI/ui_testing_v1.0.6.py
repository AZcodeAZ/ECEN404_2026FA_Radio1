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

# Config Settings
DEFAULT_PORT = 'COM6'   # COM port from Windows Device Manager
BAUD_RATE = 115200      # UART Speed
SAMPLE_RATE = 16000     # Audio Sample Rate in Hz
BYTES_PER_SAMPLE = 2    # 16-bit audio = 2 bytes
FFT_SIZE = 1024         # Number of samples per FFT frame

class ArtyRadioUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("ECEN403: FPGA Radio Interface")
        self.geometry("700x700")
        ctk.set_appearance_mode("system")
    
        # Logic Variables
        self.serial_conn = None
        self.is_receiving = False
        self.is_recording = False
        self.audio_frames = []

        self.plot_buffer = np.zeros(FFT_SIZE)

        self.setup_ui()

    # Dashboard Layout
    def setup_ui(self):
        # Title of UI
        self.label = ctk.CTkLabel(self, text="FPGA Arty S7 Radio Control UI", font=("Arial", 20, "bold"))
        self.label.pack(pady=20)
        
        # Tab View for Control and Visualization
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(padx=20, pady=20, fill="both", expand=True)

        self.tab_control = self.tabview.add("Radio Control")
        self.tab_visuals = self.tabview.add("Spectral Visualization")

        self.setup_control_tab()
        self.setup_visual_tab()

    def setup_control_tab(self):
        self.label = ctk.CTkLabel(self.tab_control, text="FPGA Arty S7 Radio Control UI", font=("Arial", 20, "bold"))
        self.label.pack(pady=20)
        
        # Connection Part of UI
        self.conn_frame = ctk.CTkFrame(self.tab_control)
        self.conn_frame.pack(pady=10, padx=20, fill="x")

        # Use a nested frame to group the entry and button together for centering
        self.inner_conn_frame = ctk.CTkFrame(self.conn_frame, fg_color="transparent")
        self.inner_conn_frame.pack(expand=True)

        self.port_entry = ctk.CTkEntry(self.inner_conn_frame, placeholder_text="COM Port (e.g. COM8)")
        self.port_entry.insert(0, DEFAULT_PORT)
        self.port_entry.pack(side="left", padx=10, pady=10)

        self.connect_btn = ctk.CTkButton(self.inner_conn_frame, text="Connect", fg_color="green", command=self.toggle_connection)
        self.connect_btn.pack(side="left", padx=10)

        self.microphone_record_btn = ctk.CTkButton(self.tab_control, text="Start Microphone", fg_color="#1f538d", command=self.toggle_microphone)
        self.microphone_record_btn.pack(pady=20)

        # Allows Recording Audio
        # Initial State is Disabled until Connected to FPGA
        self.record_btn = ctk.CTkButton(self.tab_control, text="Start Recording", state="disabled", command=self.toggle_record)
        self.record_btn.pack(pady=20)

        # Status Indicator
        # Changes Based on Connection State
        self.status_indicator = ctk.CTkLabel(self.tab_control, text="Status: Offline", text_color="gray")
        self.status_indicator.pack(pady=5)

        # Console Output for Displaying Logs and Errors
        self.console = ctk.CTkTextbox(self.tab_control)
        self.console.pack(pady=20, padx=20, fill="x")
        self.log("System initalized and waiting for connection.")

    def setup_visual_tab(self):
        # Initialize Matplotlib Figure and Subplots for Time and Frequency Domain Visualization
        self.fig = Figure(figsize=(5, 4), dpi=100, facecolor="gray")

        # Time Domain Plot Setup
        self.ax_time = self.fig.add_subplot(211)
        self.ax_time.set_title("Time Domain")
        self.ax_time.set_facecolor(color="black")
        self.ax_time.tick_params(colors="white")
        self.ax_time.set_ylim(-32768, 32767)
        self.line_time, = self.ax_time.plot(np.arange(FFT_SIZE), self.plot_buffer, color="cyan")

        # Frequency Domain Plot Setup
        self.ax_freq = self.fig.add_subplot(212)
        self.ax_freq.set_title("Frequency Domain")
        self.ax_freq.set_facecolor(color="black")
        self.ax_freq.tick_params(colors="white")
        self.ax_freq.set_xlim(0, SAMPLE_RATE / 2)
        self.ax_freq.set_ylim(0, 10000)
        self.line_freq, = self.ax_freq.plot(np.linspace(0, SAMPLE_RATE / 2, FFT_SIZE // 2 + 1), np.zeros(FFT_SIZE // 2 + 1), color="red")

        self.fig.tight_layout(h_pad=3)

        # Embed Matplotlib Figure into CustomTkinter UI
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.tab_visuals)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        self.update_plots()

    # Define Function that Displays Log Timestamp in Console Output Part of UI
    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.console.configure(state="normal") # Allow Writing to Log
        self.console.insert("end", f"[{timestamp}] {message}\n")
        self.console.see("end")
        self.console.configure(state="disabled") # Read Only Log

    # Handles the UART Connection/Disconnection Port Logic
    def toggle_connection(self):
        if not self.serial_conn:
            try:
                port = self.port_entry.get()
                self.serial_conn = serial.Serial(port, BAUD_RATE, timeout=0.1)
                self.is_receiving = True
                
                self.thread = threading.Thread(target=self.uart_listener_worker, daemon=True)
                self.thread.start()

                self.connect_btn.configure(text="Disconnect", fg_color="red")
                self.record_btn.configure(state="normal")
                self.status_indicator.configure(text="Status: CONNECTED", text_color="green")
                self.log(f"Connected to {port} at {BAUD_RATE} baud.")
            except Exception as e:
                messagebox.showerror("Connection Error", str(e))
                self.log(f"Error: {e}")
        else:
            self.cleanup_connection()

    def cleanup_connection(self):
        self.is_receiving = False
        self.is_recording = False

        if hasattr(self, 'thread') and self.thread.is_alive():
            pass

        if self.serial_conn:
            try:
                self.serial_conn.close()
            except:
                pass
        self.serial_conn = None
        self.connect_btn.configure(text="Connect", fg_color="green")
        self.record_btn.configure(state="disabled")

        self.status_indicator.configure(text="Status: Offline", text_color="gray")
        self.log("Disconnected from FPGA.")

    # Recording Microphone Logic
    def toggle_microphone(self):
        if not self.is_recording:
            self.audio_frames = []
            self.is_recording = True

            # Starting SoundDevice Input Stream
            self.microphone_stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype='int16', callback=self.microphone_audio_callback)
            self.microphone_stream.start()

            # Update UI Button and Log
            self.microphone_record_btn.configure(text="Stop Microphone", fg_color="orange")
            self.log("Microphone recording started.")
        else:
            self.is_recording = False

            # Stop SoundDevice Input Stream
            self.microphone_stream.stop()
            self.microphone_stream.close()

            # Update UI Button and Log
            self.microphone_record_btn.configure(text="Start Microphone", fg_color="#1f538d")
            self.log("Microphone recording stopped.")
            self.save_to_wav()

    def microphone_audio_callback(self, indata, frames, time, status):
        # Frames and Time Parameters are Required but Not Used
        if status:
            self.log(f"Microphone Error: {status}")
        if self.is_recording:
            self.audio_frames.append(indata.tobytes())

            samples = indata.flatten()

            # For FFT Visualization of Microphone Unput
            if len(samples) > FFT_SIZE:
                self.plot_buffer[:] = samples[-FFT_SIZE:]
            else:
                self.plot_buffer = np.roll(self.plot_buffer, -len(samples))
                self.plot_buffer[-len(samples):] = samples

    # Recording Logic that Compiles Received UART Data
    def toggle_record(self):
        if not self.is_recording:
            # Start
            self.audio_frames = []
            self.is_recording = True
            self.record_btn.configure(text="STOP & SAVE", fg_color="orange")
            self.log("Recording Audio.")
        else:
            # Stop
            self.is_recording = False
            self.record_btn.configure(text="Start Recording", fg_color="#1f538d")
            self.save_to_wav()
    
    # Define Function that Saves Recorded Audio Data to WAV File
    def save_to_wav(self):
        if not self.audio_frames:
            self.log("No Data Recorded.")
            return

        # File Named Automatically with Timestamp to Avoid Overwritting Previous Recordings
        filename = f"capture_{int(time.time())}.wav"
        try:
            with wave.open(filename, 'wb') as wf:
                wf.setnchannels(1)  # Mono
                wf.setsampwidth(BYTES_PER_SAMPLE)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(b''.join(self.audio_frames))
            self.log(f"Saved: {filename}")
        except Exception as e:
            self.log(f"Failed to save wav: {e}")

    # Define Function that Listens to UART Data in Background to Prevent
    # UI From Freezing and Allows for Real-Time Data Capture and Optional Graphing
    def uart_listener_worker(self):
        while self.is_receiving:
            if self.serial_conn:
                try:
                    # Checks if Data Exists in UART Before Reading
                    if self.serial_conn.in_waiting >= BYTES_PER_SAMPLE:
                        raw_bytes = self.serial_conn.read(BYTES_PER_SAMPLE)
                        
                        # Converting Raw Bytes into Integer Sample Value for Time Domain Plotting
                        sample = int.from_bytes(raw_bytes, byteorder='little', signed=True)

                        self.plot_buffer = np.roll(self.plot_buffer, -1)
                        self.plot_buffer[-1] = sample

                        if self.is_recording:
                            self.audio_frames.append(raw_bytes)
                    else:
                        time.sleep(0.001)
                
                except (serial.SerialException, OSError) as e:
                    # Triggers if Hardware is Unplugged During Connection
                    self.log("Hardware Error: Device disconnected unexpectedly.")
                    self.after(0, self.cleanup_connection)
                    break

    def update_plots(self):
        if self.is_recording:
            # Update Time Domain Plot with New Sample Data
            self.line_time.set_ydata(self.plot_buffer)

            # Computing FFT Which Uses Hanning Window to Reduce
            # Spectral Leakage for Better Visualization of Frequency Components
            windowed = self.plot_buffer * np.hanning(FFT_SIZE)
            fft_result = np.abs(np.fft.rfft(windowed))

            # Update Frequency Domain Plot with New FFT Data
            self.line_freq.set_ydata(fft_result)
            self.canvas.draw_idle()

        else:
            self.plot_buffer.fill(0)
            self.line_time.set_ydata(self.plot_buffer)
            self.line_freq.set_ydata(np.zeros(FFT_SIZE // 2 + 1))
            self.canvas.draw_idle()
        
        # Update Plots Every 100ms or 10 Frames Per Sec
        # Random Note: matplotlib kinda laggy ngl
        self.after(100, self.update_plots)

if __name__ == "__main__":
    app = ArtyRadioUI()
    app.mainloop()