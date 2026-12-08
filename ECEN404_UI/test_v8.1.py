import sys
import serial
from serial.tools import list_ports

import struct

import threading
import time
from datetime import datetime
import os
import wave

import sounddevice as sd

import numpy as np

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QPushButton, QLineEdit, QTextEdit, QFrame,
    QButtonGroup, QMessageBox, QGroupBox, QGridLayout, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont

# FFT and Spectral Visualization Imports
import pyqtgraph as pg

pg.setConfigOptions(antialias=True)  # smoother traces; polish over raw throughput
pg.setConfigOption('background', '#0a0a0a')
pg.setConfigOption('foreground', '#e0e0e0')

AXIS_LABEL_STYLE = {'color': '#e0e0e0', 'font-size': '10pt'}
TITLE_STYLE = "color: #ffffff; font-size: 13pt; font-weight: bold;"

# ------------------------------------------------------------------------------------------------
# Global Stylesheet (dark, modern theme -- keeps plot colors above untouched for contrast)
# ------------------------------------------------------------------------------------------------
APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0f1115;
    color: #e6e6e6;
    font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
    font-size: 10pt;
}

QFrame#AppHeader {
    background-color: #171a21;
    border-bottom: 1px solid #262a33;
}
QLabel#HeaderTitle {
    font-size: 19pt;
    font-weight: 600;
    color: #f5f7fa;
}
QLabel#HeaderSubtitle {
    font-size: 9pt;
    color: #7d8694;
    font-weight: 400;
}

QTabWidget::pane {
    border: 1px solid #262a33;
    border-radius: 10px;
    background-color: #12141a;
    top: 4px;
}
QTabBar::tab {
    background: transparent;
    color: #7d8694;
    padding: 9px 22px;
    margin-right: 2px;
    font-weight: 600;
    font-size: 9pt;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:selected {
    color: #f5f7fa;
    border-bottom: 2px solid #3b82f6;
}
QTabBar::tab:hover:!selected {
    color: #c7cdd6;
}

QGroupBox {
    background-color: #171a21;
    border: 1px solid #262a33;
    border-radius: 10px;
    margin-top: 16px;
    padding: 18px 14px 14px 14px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    top: 2px;
    padding: 0 6px;
    color: #8b93a1;
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 1px;
}

QLineEdit {
    background-color: #0b0d11;
    border: 1px solid #2a2e37;
    border-radius: 6px;
    padding: 8px 10px;
    color: #e6e6e6;
    selection-background-color: #3b82f6;
}
QLineEdit:focus {
    border: 1px solid #3b82f6;
}
QLineEdit:disabled {
    color: #565c67;
}

QTextEdit {
    background-color: #0b0d11;
    border: 1px solid #262a33;
    border-radius: 8px;
    padding: 8px;
    color: #9fe6ab;
    font-family: 'Cascadia Code', 'Consolas', 'Courier New', monospace;
    font-size: 9pt;
}

QPushButton {
    border: none;
    border-radius: 6px;
    padding: 9px 18px;
    font-weight: 600;
    font-size: 9.5pt;
    color: #ffffff;
    background-color: #2a2e37;
}
QPushButton:hover { background-color: #363b46; }
QPushButton:pressed { background-color: #21242c; }
QPushButton:disabled { background-color: #191b21; color: #4d525c; }

QPushButton#ModeButton {
    background-color: #1a1d24;
    color: #8b93a1;
    border: 1px solid #2a2e37;
    padding: 7px 26px;
    border-radius: 6px;
}
QPushButton#ModeButton:checked {
    background-color: #3b82f6;
    color: #ffffff;
    border: 1px solid #3b82f6;
}
QPushButton#ModeButton:hover:!checked {
    border: 1px solid #3b82f6;
    color: #c7cdd6;
}

QPushButton[state="go"]      { background-color: #22c55e; }
QPushButton[state="go"]:hover      { background-color: #1ea34e; }
QPushButton[state="stop"]    { background-color: #ef4444; }
QPushButton[state="stop"]:hover    { background-color: #dc2f2f; }
QPushButton[state="accent"]  { background-color: #3b82f6; }
QPushButton[state="accent"]:hover  { background-color: #2f6fd6; }

QPushButton[state="go"]:disabled,
QPushButton[state="stop"]:disabled,
QPushButton[state="accent"]:disabled {
    background-color: #191b21;
    color: #4d525c;
}

QLabel#StatusPill {
    padding: 5px 16px;
    border-radius: 11px;
    font-weight: 600;
    font-size: 8.5pt;
    background-color: #23262e;
    color: #8b93a1;
}

QLabel#SNRLabel {
    padding: 8px 18px;
    border-radius: 8px;
    background-color: #171a21;
    border: 1px solid #262a33;
    font-size: 12pt;
    font-weight: 600;
}

QScrollBar:vertical {
    background: #12141a;
    width: 10px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #2a2e37;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover { background: #3b4150; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""

# SPI Library
from pyftdi.spi import Ftdi, SpiController

# Config Settings
DEFAULT_PORT = 'COM10'                                      # COM Port from Windows Device Manager
FTDI_URL = 'ftdi://ftdi:2232:210352B9E946/1'                # FTDI Device URL for PyFTDI
BAUD_RATE = 921600                                          # UART Speed
SAMPLE_RATE = 48000                                         # Audio Sample Rate
BYTES_PER_SAMPLE = 2                                        # 16-bit Audio
FFT_SIZE = 1024                                             # Number of Samples for FFT
SPI_FREQUENCY = 8e6                                         # SPI Clock Frequency (8 MHz)
PLOT_INTERVAL_MS = 50                                       # Plot Refresh Rate
RECORDING_DIRECTORY = "recordings"                          # Saves Audio into Separate Folder
CHANNELS = 1                                                # Mono Audio
DTYPE = 'int16'                                             # 16-bit PCM
ADC_MIDPOINT = 2048                                         # 12-bit ADC Midpoint Value (for SNR calculation)
BIT_SHIFT_16_TO_12 = 4                                      # Shift Right by 4 to Convert 16-bit to 12-bit (for SNR calculation)
ADC_MASK = 0xFFF                                            # Keeps Lowest 12 bits of the Raw UART Sample
INT16_OFFSET = 32768                                        # Shfit to Convert Signed 16-bit to Unsigned for SNR Calculation
INT16_MIN = -32768                                          # Lower Bound of INT16
INT16_MAX = 32767                                           # Upper Bound of INT16
UART_SYNC_BYTES = b'\xAA\xBB'                               # Sync Bytes for UART Transmission
UART_FRAME_SIZE = len(UART_SYNC_BYTES) + BYTES_PER_SAMPLE   # Total Bytes per UART Frame
FIRMWARE_SYNC_BYTES = b'\xAA\x55'                           # Sync Bytes for UART Transmission (from Firmware)
FIRMWARE_MAX_PACKET_SAMPLES = 480                           # CPP Firmware Max Packet Size (480 samples at 48kHz = 10ms)
DAC_MIDPOINT = 2048                                         # Midpoint for 12-bit DAC (0-4095)
DAC_MAX_CODE = 4095                                         # Maximum Code for 12-bit DAC
TX_GAIN = 5.0                                               # Induced Gain for TX Samples


class ArtyRadioUI(QMainWindow):

    # Signals used to safely marshal calls from worker threads onto the
    # Qt main/GUI thread (replaces Tkinter's self.after(0, ...) pattern).
    log_signal = pyqtSignal(str)
    cleanup_signal = pyqtSignal()
    
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Radio User Interface")
        self.resize(700, 700)

        # Logic Variables
        self.serial_connection = None
        self.spi_device = None
        self.spi_controller = None
        self.is_receiving = False       # State for UART or SPI
        self.active_mode = "SPI"        # Mode captured at connect-time for the worker thread

        # Important Variables
        self.uart_leftover = b''
        self.is_recording_uart = False
        self.is_recording_mic = False
        self.mic_stream = None
        self.is_transmitting = False

        # Lists for Data Collection
        self.audio_frames_uart = []
        self.audio_frames_mic = []
        self.snr_history = []

        # Circular Buffer for FFT
        self.plot_buffer = np.zeros(FFT_SIZE)
        self.buffer_idx = 0
        self.plot_lock = threading.Lock()

        # Counter
        self._rx_franes = 0
        self._rx_bytes = 0
        self._rx_skipped = 0

        # Pre-Computing Hanning Window for Optimization
        self.hanning_window = np.hanning(FFT_SIZE)

        # Pre-Computed X Axes (pyqtgraph setData wants x+y each update)
        self.time_x_axis = np.arange(FFT_SIZE) / SAMPLE_RATE   # seconds, so pyqtgraph auto-formats ms/us
        self.freq_x_axis = np.linspace(0, SAMPLE_RATE / 2, FFT_SIZE // 2 + 1)

        # Closing Protocol to Stop Plots Cleanly
        self.closing = False

        # Prevent Redundant Plotting During Data Collection
        self.active_plotting = False

        # Thread-safe signal connections
        self.log_signal.connect(self.log)
        self.cleanup_signal.connect(self.cleanup_connection)

        self.setStyleSheet(APP_STYLESHEET)
        self.ui_setup()

    """
    --------------------------------------------------------------------------------------------------
    UI Setup Layout
    --------------------------------------------------------------------------------------------------
    """

    def ui_setup(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ---------------- Header Bar ----------------
        header = QFrame()
        header.setObjectName("AppHeader")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(24, 16, 24, 16)
        header_layout.setSpacing(2)

        title = QLabel("Radio User Interface")
        title.setObjectName("HeaderTitle")
        subtitle = QLabel("SPI / UART Signal Monitor")
        subtitle.setObjectName("HeaderSubtitle")
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        main_layout.addWidget(header)

        # ---------------- Body ----------------
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(20, 16, 20, 20)
        main_layout.addWidget(body)

        self.tabview = QTabWidget()
        body_layout.addWidget(self.tabview)

        self.tab_control = QWidget()
        self.tab_visuals = QWidget()
        self.tabview.addTab(self.tab_control, "Radio Control")
        self.tabview.addTab(self.tab_visuals, "Spectral Visualization")

        self.setup_control_tab()
        self.setup_visuals_tab()

    def setup_control_tab(self):
        layout = QVBoxLayout(self.tab_control)
        layout.setSpacing(16)
        layout.setContentsMargins(4, 12, 4, 4)

        # ---------------- Connection Group ----------------
        connect_group = QGroupBox("CONNECTION")
        connect_layout = QVBoxLayout(connect_group)
        connect_layout.setSpacing(12)
        layout.addWidget(connect_group)

        # Mode Selection (segmented-style pair of checkable buttons)
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)

        self.uart_btn = QPushButton("UART")
        self.spi_btn = QPushButton("SPI")
        for btn in (self.uart_btn, self.spi_btn):
            btn.setObjectName("ModeButton")
            btn.setCheckable(True)
            btn.setMinimumWidth(90)
        self.spi_btn.setChecked(True)  # default value="SPI"

        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_group.addButton(self.uart_btn)
        self.mode_group.addButton(self.spi_btn)

        self.uart_btn.clicked.connect(lambda: self.on_mode_change("UART"))
        self.spi_btn.clicked.connect(lambda: self.on_mode_change("SPI"))

        mode_row.addStretch()
        mode_row.addWidget(self.uart_btn)
        mode_row.addWidget(self.spi_btn)
        mode_row.addStretch()
        connect_layout.addLayout(mode_row)

        # Port entry + connect button row
        entry_row = QHBoxLayout()
        entry_row.setSpacing(8)

        self.port_entry = QLineEdit()
        self.port_entry.setPlaceholderText("COM Port / URL")
        self.port_entry.setText(FTDI_URL)
        entry_row.addWidget(self.port_entry, stretch=1)

        self.connect_button = QPushButton("Connect")
        self.connect_button.setProperty("state", "go")
        self.connect_button.setMinimumWidth(110)
        self.connect_button.clicked.connect(self.toggle_connection)
        entry_row.addWidget(self.connect_button)
        connect_layout.addLayout(entry_row)

        # Status pill, centered under the entry row
        status_row = QHBoxLayout()
        self.status_indicator = QLabel("● Disconnected")
        self.status_indicator.setObjectName("StatusPill")
        self.status_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_row.addStretch()
        status_row.addWidget(self.status_indicator)
        status_row.addStretch()
        connect_layout.addLayout(status_row)

        # ---------------- Actions Group ----------------
        actions_group = QGroupBox("ACTIONS")
        actions_layout = QHBoxLayout(actions_group)
        actions_layout.setSpacing(10)
        layout.addWidget(actions_group)

        self.record_uart_button = QPushButton("Record Hardware Audio")
        self.record_uart_button.setEnabled(False)
        self.record_uart_button.setProperty("state", "accent")
        self.record_uart_button.clicked.connect(self.toggle_uart_record)
        actions_layout.addWidget(self.record_uart_button)

        self.microphone_button = QPushButton("Record Microphone")
        self.microphone_button.setProperty("state", "accent")
        self.microphone_button.clicked.connect(self.toggle_microphone)
        actions_layout.addWidget(self.microphone_button)

        self.transmit_button = QPushButton("Push to Transmit")
        self.transmit_button.setEnabled(False)
        self.transmit_button.setProperty("state", "accent")
        self.transmit_button.clicked.connect(self.toggle_transmit)
        actions_layout.addWidget(self.transmit_button)

        # ---------------- Console Group ----------------
        console_group = QGroupBox("SYSTEM LOG")
        console_layout = QVBoxLayout(console_group)
        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setFixedHeight(150)
        console_layout.addWidget(self.console)
        layout.addWidget(console_group)

        self.log("System Initialized")

    def setup_visuals_tab(self):
        layout = QVBoxLayout(self.tab_visuals)

        # ---------------- Time Domain Plot ----------------
        self.time_plot = pg.PlotWidget()
        self.time_plot.setTitle("Time Domain", **{'color': '#ffffff', 'size': '13pt', 'bold': True})
        self.time_plot.setLabel('bottom', 'Time', units='s', **AXIS_LABEL_STYLE)
        self.time_plot.setLabel('left', 'Amplitude', **AXIS_LABEL_STYLE)
        self.time_plot.setXRange(0, FFT_SIZE / SAMPLE_RATE, padding=0)
        self.time_plot.setYRange(INT16_MIN, INT16_MAX, padding=0)
        self.time_plot.showGrid(x=True, y=True, alpha=0.2)
        self.time_plot.setMouseEnabled(x=False, y=False)  # keep it a live readout, not pannable
        self.time_plot.getAxis('left').setTextPen('#e0e0e0')
        self.time_plot.getAxis('bottom').setTextPen('#e0e0e0')
        self.line_time = self.time_plot.plot(
            self.time_x_axis, self.plot_buffer,
            pen=pg.mkPen(color='#00e5ff', width=1.5),
            fillLevel=0, brush=pg.mkBrush(0, 229, 255, 40)
        )
        self.time_vline, self.time_hline, self.time_cursor_label = self._add_crosshair(self.time_plot)
        self.time_mouse_proxy = pg.SignalProxy(
            self.time_plot.scene().sigMouseMoved, rateLimit=45,
            slot=lambda evt: self._on_mouse_moved(evt, kind='time')
        )
        layout.addWidget(self.time_plot)

        # ---------------- Frequency Domain Plot ----------------
        self.freq_plot = pg.PlotWidget()
        self.freq_plot.setTitle("Frequency Domain", **{'color': '#ffffff', 'size': '13pt', 'bold': True})
        self.freq_plot.setLabel('bottom', 'Frequency', units='Hz', **AXIS_LABEL_STYLE)
        self.freq_plot.setLabel('left', 'Magnitude (dB)', **AXIS_LABEL_STYLE)
        self.freq_plot.setXRange(0, SAMPLE_RATE / 2, padding=0)
        self.freq_plot.setYRange(-100, 200, padding=0)
        self.freq_plot.showGrid(x=True, y=True, alpha=0.2)
        self.freq_plot.setMouseEnabled(x=False, y=False)
        self.freq_plot.getAxis('left').setTextPen('#e0e0e0')
        self.freq_plot.getAxis('bottom').setTextPen('#e0e0e0')
        self.line_freq = self.freq_plot.plot(
            self.freq_x_axis, np.zeros(FFT_SIZE // 2 + 1),
            pen=pg.mkPen(color='#ff5252', width=1.5),
            fillLevel=-100, brush=pg.mkBrush(255, 82, 82, 35)
        )

        # Peak marker: highlights the dominant frequency bin used for SNR
        self.peak_marker = pg.ScatterPlotItem(
            size=9, pen=pg.mkPen('#ffd740', width=1.5), brush=pg.mkBrush('#ffd740'), symbol='o'
        )
        self.freq_plot.addItem(self.peak_marker)
        self.peak_label = pg.TextItem(color='#ffd740', anchor=(0.5, 1.4))
        self.peak_label.setFont(QFont("Arial", 9, QFont.Weight.Bold))
        self.freq_plot.addItem(self.peak_label)

        self.freq_vline, self.freq_hline, self.freq_cursor_label = self._add_crosshair(self.freq_plot)
        self.freq_mouse_proxy = pg.SignalProxy(
            self.freq_plot.scene().sigMouseMoved, rateLimit=45,
            slot=lambda evt: self._on_mouse_moved(evt, kind='freq')
        )
        layout.addWidget(self.freq_plot)

        self.snr_label = QLabel("SNR: N/A")
        self.snr_label.setObjectName("SNRLabel")
        self.snr_label.setStyleSheet("color: #e6e6e6;")
        self.snr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        snr_row = QHBoxLayout()
        snr_row.addStretch()
        snr_row.addWidget(self.snr_label)
        snr_row.addStretch()
        layout.addLayout(snr_row)
        layout.setContentsMargins(4, 12, 4, 4)
        layout.setSpacing(12)

        self.update_plots()

    @staticmethod
    def _add_crosshair(plot_widget):
        """Adds a dashed crosshair + floating coordinate label to a PlotWidget.
        Returns (vline, hline, label) so the caller can drive them from a
        mouse-moved signal."""
        pen = pg.mkPen('#888888', width=1, style=Qt.PenStyle.DashLine)
        vline = pg.InfiniteLine(angle=90, movable=False, pen=pen)
        hline = pg.InfiniteLine(angle=0, movable=False, pen=pen)
        vline.setVisible(False)
        hline.setVisible(False)
        plot_widget.addItem(vline, ignoreBounds=True)
        plot_widget.addItem(hline, ignoreBounds=True)

        label = pg.TextItem(color='#dddddd', anchor=(0, 1), fill=pg.mkBrush(20, 20, 20, 200))
        label.setVisible(False)
        plot_widget.addItem(label)
        return vline, hline, label

    def _on_mouse_moved(self, evt, kind):
        """Drives the crosshair + readout label for either plot. `evt` comes
        from pg.SignalProxy as a 1-tuple containing the QPointF scene position."""
        pos = evt[0]
        plot_widget = self.time_plot if kind == 'time' else self.freq_plot
        vline, hline, label = (
            (self.time_vline, self.time_hline, self.time_cursor_label) if kind == 'time'
            else (self.freq_vline, self.freq_hline, self.freq_cursor_label)
        )

        view_box = plot_widget.getPlotItem().vb
        if not plot_widget.sceneBoundingRect().contains(pos):
            vline.setVisible(False)
            hline.setVisible(False)
            label.setVisible(False)
            return

        mouse_point = view_box.mapSceneToView(pos)
        x, y = mouse_point.x(), mouse_point.y()

        vline.setPos(x)
        hline.setPos(y)
        vline.setVisible(True)
        hline.setVisible(True)

        if kind == 'time':
            label.setText(f"t = {x * 1000:.2f} ms\namp = {y:.0f}")
        else:
            label.setText(f"f = {x:,.0f} Hz\nmag = {y:.1f} dB")

        label.setPos(x, y)
        label.setVisible(True)

    """
    --------------------------------------------------------------------------------------------------
    Event Handlers and Logic
    --------------------------------------------------------------------------------------------------
    """

    def get_mode(self):
        return "UART" if self.uart_btn.isChecked() else "SPI"

    def scan_com_port(self):
            ports = [p.device for p in list_ports.comports()]
            if ports:
                self.port_entry.setText(ports[0])
                if not self.is_receiving:
                    self.log(f"Available COM Ports: {', '.join(ports)}")
            else:
                # Fallback to default port instead of leaving it blank
                self.port_entry.setText(DEFAULT_PORT)
                if not self.is_receiving:
                    self.log(f"No COM Ports Detected. Defaulting to {DEFAULT_PORT}.")

    def scan_ftdi_url(self):
        try:
            devices = Ftdi.list_devices()
            if devices:
                desc, intf = devices[0]
                url = f"ftdi://{desc.vid:#06x}:{desc.pid:#06x}:{desc.sn}/{intf}"
                self.port_entry.setText(url)
                if not self.is_receiving:
                    urls = [f"ftdi://{d.vid:#06x}:{d.pid:#06x}:{d.sn}/{i}" for d, i in devices]
                    self.log(f"Available FTDI Devices: {', '.join(urls)}")
            else:
                self.port_entry.setText("")
                if not self.is_receiving:
                    self.log("No FTDI Devices Detected.")
        except Exception as e:
            if not self.is_receiving:
                self.log(f"FTDI Scan Error: {e}")

    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.console.append(f"[{timestamp}] {message}")

    @staticmethod
    def _set_btn_state(button, state):
        """Sets the QSS 'state' property (go/stop/accent) and forces a
        style repolish so QPushButton[state=...] rules take effect."""
        button.setProperty("state", state)
        button.style().unpolish(button)
        button.style().polish(button)

    def on_mode_change(self, mode):
            if mode == "SPI":
                self.scan_ftdi_url()
            else:
                self.scan_com_port()

    """
    --------------------------------------------------------------------------------------------------
    Connection Logic
    --------------------------------------------------------------------------------------------------
    """

    def toggle_connection(self):
        if not self.is_receiving:
            mode = self.get_mode()
            port_value = self.port_entry.text()

            try:
                if mode == "UART":
                    self.serial_connection = serial.Serial(port_value, BAUD_RATE, timeout=0.1)
                    self.serial_connection.reset_input_buffer()
                    self.serial_connection.reset_output_buffer()
                    self.log(f"Connected to UART: {port_value}")
                else:
                    self.spi_controller = SpiController()
                    self.spi_controller.configure(port_value)
                    self.spi_device = self.spi_controller.get_port(cs=0, freq=SPI_FREQUENCY, mode=0)
                    self.log(f"Connected to SPI: {port_value} at {SPI_FREQUENCY/1e6} MHz")

                self.is_receiving = True
                self.active_mode = mode  # captured for the worker thread, avoids cross-thread widget reads
                self.thread = threading.Thread(target=self.data_listener_worker, args=(mode,), daemon=True)
                self.thread.start()

                self.connect_button.setText("Disconnect")
                self._set_btn_state(self.connect_button, "stop")
                self.record_uart_button.setEnabled(True)
                if self.is_recording_mic:
                    self.transmit_button.setEnabled(True)
                self.status_indicator.setText(f"● {mode} Connected")
                self.status_indicator.setStyleSheet(
                    "background-color: #163a24; color: #4ade80; border-radius: 11px; padding: 5px 16px; font-weight: 600; font-size: 8.5pt;"
                )

            except Exception as e:
                QMessageBox.critical(self, "Connection Error", str(e))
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

        self.connect_button.setText("Connect")
        self._set_btn_state(self.connect_button, "go")
        self.record_uart_button.setEnabled(False)
        self.record_uart_button.setText("Record Hardware Audio")
        self._set_btn_state(self.record_uart_button, "accent")
        self.transmit_button.setEnabled(False)
        self.transmit_button.setText("Push to Transmit")
        self._set_btn_state(self.transmit_button, "accent")
        self.status_indicator.setText("● Disconnected")
        self.status_indicator.setStyleSheet("")  # revert to default #StatusPill QSS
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
            self.record_uart_button.setText("Stop Hardware Recording")
            self._set_btn_state(self.record_uart_button, "stop")
            self.log("Started Hardware Audio Recording")

        else:
            self.is_recording_uart = False
            with self.plot_lock:
                frames_snapshot = list(self.audio_frames_uart)
            self.record_uart_button.setText("Record Hardware Audio")
            self._set_btn_state(self.record_uart_button, "accent")
            self.save_to_wav(frames_snapshot, "hardware_recording")

    def data_listener_worker(self, mode):
        first_dump = True
        last_report = time.monotonic()
        while self.is_receiving:
            try:
                if mode == "UART" and self.serial_connection:
                    n = self.serial_connection.in_waiting
                    if n >= BYTES_PER_SAMPLE:
                        chunk = self.serial_connection.read(n)
                        self._rx_bytes += len(chunk)
                        if first_dump:
                            first_dump = False
                            self.log_signal.emit("RX first bytes: " + chunk[:24].hex(' '))
                        self.uart_leftover = self.parse_uart_frames(self.uart_leftover + chunk)
                    else:
                        time.sleep(0.001)   # avoid spinning at 100% CPU while idle

                    now = time.monotonic()
                    if now - last_report >= 1.0:
                        self.log_signal.emit(
                            f"RX: {self._rx_bytes} B/s, {self._rx_frames} frames/s, "
                            f"{self._rx_skipped} bytes skipped"
                        )
                        self._rx_bytes = self._rx_frames = self._rx_skipped = 0
                        last_report = now

                elif mode == "SPI" and self.spi_device:
                    raw_bytes = self.spi_device.exchange([], BYTES_PER_SAMPLE)
                    self.process_sample(raw_bytes)
                    time.sleep(1 / SAMPLE_RATE)

                else:
                    time.sleep(0.001)

            except Exception as e:
                self.log_signal.emit(f"Connection Lost: {e}")
                self.log_signal.emit("Hardware Disconnected. Replug and Reconnect to Resume.")
                self.cleanup_signal.emit()
                break

    # Function Scans for Sync Marker and Processes Samples in UART Frames
    def parse_uart_frames(self, raw_bytes):
        i = 0
        n = len(raw_bytes)
        while i + UART_FRAME_SIZE <= n:
            if raw_bytes[i:i + len(UART_SYNC_BYTES)] == UART_SYNC_BYTES:
                sample_bytes = raw_bytes[i + len(UART_SYNC_BYTES):i + UART_FRAME_SIZE]
                self.process_sample(sample_bytes)
                self._rx_frames += 1
                i += UART_FRAME_SIZE
            else:
                self._rx_skipped += 1
                i += 1
        return raw_bytes[i:]

    def process_sample(self, raw_bytes):
        if len(raw_bytes) == BYTES_PER_SAMPLE:
            sample = int.from_bytes(raw_bytes, byteorder='little', signed=False) & ADC_MASK
            if self.is_recording_uart:
                with self.plot_lock:
                    self.plot_buffer[self.buffer_idx] = sample
                    self.buffer_idx = (self.buffer_idx + 1) % FFT_SIZE
                    self.audio_frames_uart.append(sample.to_bytes(BYTES_PER_SAMPLE, byteorder='little'))

    def toggle_microphone(self):
        if not self.is_recording_mic:
            self.audio_frames_mic = []

            # Try/Exception to Handle Microphone Access Errors Like Disabled Microphone or Used by Another Application
            try:
                self.mic_stream = sd.InputStream(samplerate=SAMPLE_RATE,
                                                channels=CHANNELS,
                                                dtype=DTYPE,
                                                callback=self.mic_callback)
                self.mic_stream.start()
            except Exception as e:
                self.log(f"Microphone Error: {e}")
                self.mic_stream = None
                return
            
            self.is_recording_mic = True
            self.microphone_button.setText("Stop Microphone Recording")
            self.transmit_button.setEnabled(self.is_receiving)      # Transmit Microphone Audio if True
        else:
            self.is_recording_mic = False
            if self.is_transmitting:
                self.toggle_transmit()                              # Stop Transmitting
            self.mic_stream.stop()
            self.mic_stream.close()
            self.transmit_button.setEnabled(False)
            self.microphone_button.setText("Record Microphone")
            self.save_to_wav(self.audio_frames_mic, "microphone_recording")

    def mic_callback(self, indata, frames, time_info, status):
        # runs on the sounddevice audio callback thread. Only touches
        # numpy buffers guarded by self.plot_lock -- no Qt widget access.
        samples = indata.flatten()
        if self.is_recording_mic:
            self.audio_frames_mic.append(indata.tobytes())

            with self.plot_lock:
                n = len(samples)
                if n >= FFT_SIZE:
                    self.plot_buffer[:] = samples[-FFT_SIZE:]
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
        if self.is_transmitting:
            self.send_uart_frame(samples)

    """
    --------------------------------------------------------------------------------------------------
    Transmit Logic
    --------------------------------------------------------------------------------------------------
    """

    def toggle_transmit(self):
        self.is_transmitting = not self.is_transmitting
        self.transmit_button.setText("Stop Transmitting" if self.is_transmitting else "Push to Transmit")

    def send_uart_frame(self, samples):
        try:
            if self.get_mode() != "UART" or not self.serial_connection:
                return

            # int16 (signed, centered on 0) -> 12-bit unsigned DAC codes (centered on 2048)
            # Arithmetic shift keeps the sign, so -32768 -> 0 and +32767 -> 4095 after the offset
            # Apply gain in float, clip to int16 range, then convert to 12-bit unsigned DAC codes
            samples_gained = samples.astype(np.float32) * TX_GAIN
            samples_i16 = np.clip(samples_gained, INT16_MIN, INT16_MAX).astype(np.int32)
            samples_12bit = (samples_i16 >> BIT_SHIFT_16_TO_12) + DAC_MIDPOINT
            samples_dac = np.clip(samples_12bit, 0, DAC_MAX_CODE).astype('<u2')

            for start in range(0, len(samples_dac), FIRMWARE_MAX_PACKET_SAMPLES):
                chunk = samples_dac[start:start + FIRMWARE_MAX_PACKET_SAMPLES]
                packet = (
                    FIRMWARE_SYNC_BYTES
                    + struct.pack('<H', len(chunk))
                    + chunk.tobytes()
                )
                written = self.serial_connection.write(packet)

                self._tx_packet_count = getattr(self, '_tx_packet_count', 0) + 1
                if self._tx_packet_count % 100 == 0:
                    self.log_signal.emit(
                        f"TX: {self._tx_packet_count} packets sent, last write() returned {written} bytes"
                    )
        except Exception as e:
            self.log(f"UART Transmission Error: {e}")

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
            audio_data = audio_data - ADC_MIDPOINT

        segment = audio_data[-FFT_SIZE:] if len(audio_data) >= FFT_SIZE else audio_data
        segment = segment - np.mean(segment)
        window = self.hanning_window if len(segment) == FFT_SIZE else np.hanning(len(segment))
        fft_magnitude = np.abs(np.fft.rfft(segment * window))
        power = fft_magnitude ** 2

        if np.sum(power) == 0:
            return 0.0

        peak_bin = int(np.argmax(power))
        bin_hz = peak_bin * SAMPLE_RATE / len(segment)
        
        # Test Print Remove Later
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
            if source == 'fpga':
                raw = np.frombuffer(b''.join(frames), dtype=np.uint16).astype(np.int32)
                rescale = np.clip((raw - ADC_MIDPOINT) << BIT_SHIFT_16_TO_12, INT16_MIN, INT16_MAX).astype(np.int16)
                audio_bytes = rescale.tobytes()
            else:
                audio_bytes = b''.join(frames)

            with wave.open(filename, 'wb') as wf:
                wf.setnchannels(CHANNELS)
                wf.setsampwidth(BYTES_PER_SAMPLE)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(audio_bytes)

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

        if is_active:
            with self.plot_lock:
                buffer_copy = np.roll(self.plot_buffer, -self.buffer_idx)

            buffer_copy = buffer_copy - np.mean(buffer_copy)
            fft_linear = np.abs(np.fft.rfft(buffer_copy * self.hanning_window))
            fft_result = 20 * np.log10(fft_linear + 1e-10)

            # pyqtgraph's setData() does its own efficient repaint --
            # no manual blit/restore/flush needed like with matplotlib.
            self.line_time.setData(self.time_x_axis, buffer_copy)
            self.line_freq.setData(self.freq_x_axis, fft_result)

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

                    color = "#4ade80" if smoothed_snr > 30 else "#fbbf24" if smoothed_snr > 15 else "#f87171"
                    self.snr_label.setText(f"SNR: {smoothed_snr:.1f} dB")
                    self.snr_label.setStyleSheet(f"color: {color};")

                # Peak marker follows the dominant bin used for the SNR calc
                peak_freq = self.freq_x_axis[peak_bin]
                peak_mag = fft_result[peak_bin]
                self.peak_marker.setData([peak_freq], [peak_mag])
                self.peak_label.setText(f"{peak_freq:,.0f} Hz\n{peak_mag:.1f} dB")
                self.peak_label.setPos(peak_freq, peak_mag)
                self.peak_marker.setVisible(True)
                self.peak_label.setVisible(True)

            self.active_plotting = True

        elif self.active_plotting:
            # Resetting Plots to Default State When Not Active
            self.plot_buffer.fill(0)
            self.buffer_idx = 0
            self.line_time.setData(self.time_x_axis, self.plot_buffer)
            self.line_freq.setData(self.freq_x_axis, np.zeros(FFT_SIZE // 2 + 1))
            self.snr_label.setText("SNR: N/A")
            self.snr_label.setStyleSheet("color: #e6e6e6;")

            self.peak_marker.setVisible(False)
            self.peak_label.setVisible(False)

            self.active_plotting = False

        if not self.closing:
            QTimer.singleShot(PLOT_INTERVAL_MS, self.update_plots)

    def closeEvent(self, event):
        self.closing = True
        self.cleanup_connection()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ArtyRadioUI()
    window.show()
    sys.exit(app.exec())