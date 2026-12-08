import serial
import threading
import time
import wave
import customtkinter as ctk
from tkinter import messagebox

# Config Settings
DEFAULT_PORT = 'COM8'  # COM port from Windows Device Manager
BAUD_RATE = 115200      # UART Speed
SAMPLE_RATE = 16000     # Audio Sample Rate in Hz
BYTES_PER_SAMPLE = 2    # 16-bit audio = 2 bytes

class ArtyRadioUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Senior Design: FPGA Radio Interface")
        self.geometry("550x550")
        ctk.set_appearance_mode("system")
    

        # Logic Variables
        self.serial_conn = None
        self.is_receiving = False
        self.is_recording = False
        self.audio_frames = []

        self.setup_ui()

    # Dashboard Layout
    def setup_ui(self):
        # Title of UI
        self.label = ctk.CTkLabel(self, text="FPGA Arty A7 Radio Control UI", font=("Arial", 20, "bold"))
        self.label.pack(pady=20)

        # Connection Part of UI
        self.conn_frame = ctk.CTkFrame(self)
        self.conn_frame.pack(pady=10, padx=20, fill="x")

        self.port_entry = ctk.CTkEntry(self.conn_frame, placeholder_text="COM Port (e.g. COM8)")
        self.port_entry.insert(0, DEFAULT_PORT)
        self.port_entry.pack(side="left", padx=10, pady=10)

        # Connect Button to Toggle Connection State
        # Only Toggles if Port is Valid and Available
        self.connect_btn = ctk.CTkButton(self.conn_frame, text="Connect", fg_color="green", command=self.toggle_connection)
        self.connect_btn.pack(side="left", padx=10)
        
        # Radio Control Part of UI
        self.control_frame = ctk.CTkFrame(self)
        self.control_frame.pack(pady=10, padx=20, fill="both", expand=True)

        # Allows Recording Audio
        # Initial State is Disabled until Connected to FPGA
        self.record_btn = ctk.CTkButton(self.control_frame, text="Start Recording", state="disabled", command=self.toggle_record)
        self.record_btn.pack(pady=20)

        # Status Indicator
        # Changes Based on Connection State
        self.status_indicator = ctk.CTkLabel(self.control_frame, text="Status: Offline", text_color="gray")
        self.status_indicator.pack(pady=5)

        # Console Output for Displaying Logs and Errors
        self.console = ctk.CTkTextbox(self, height=150)
        self.console.pack(pady=20, padx=20, fill="x")
        self.log("System initialized. Waiting for Connection.")

    # Define Function that Displays Log Timestamp in Console Output Part of UI
    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.console.insert("end", f"[{timestamp}] {message}\n")
        self.console.see("end")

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
        if self.serial_conn:
            self.serial_conn.close()
        self.serial_conn = None
        self.connect_btn.configure(text="Connect", fg_color="green")
        self.record_btn.configure(state="disabled")
        self.status_indicator.configure(text="Status: Offline", text_color="gray")
        self.log("Disconnected from FPGA.")

        # Need to Implement that Unplugging During Connection Changes Status to Disconnected
        """try:
            bytes = self.serial_conn.read(BYTES_PER_SAMPLE)
        except serial.SerialException:
            self.log("Device Unplugged.")
            self.cleanup_connection()
         """

    # Recording Currently Not Functionable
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
            self.record_btn.configure(text="Start Recording", fg_color="#1f538d") # Default blue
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
            if self.serial_conn and self.serial_conn.in_waiting >= BYTES_PER_SAMPLE:
                # Read 1 sample (2 bytes)
                raw_bytes = self.serial_conn.read(BYTES_PER_SAMPLE)
                
                if self.is_recording:
                    self.audio_frames.append(raw_bytes)
                
                # TBA: bytes to integer conversion for FFT visualizaation
            else:
                time.sleep(0.001)

if __name__ == "__main__":
    app = ArtyRadioUI()
    app.mainloop()