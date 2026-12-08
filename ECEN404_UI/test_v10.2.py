import sys
import serial
from serial.tools import list_ports

import struct

import threading
from array import array
import queue
import time
from datetime import datetime
import os
import wave
import html

import sounddevice as sd

import numpy as np

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QPushButton, QLineEdit, QTextEdit, QFrame,
    QMessageBox, QGroupBox, QGridLayout, QSizePolicy, QListWidget, QListWidgetItem, QSlider,
    QSpinBox, QDoubleSpinBox, QStyle, QStyleOptionSlider, QComboBox, QScrollArea
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QPixmap, QPainter

# FFT and Spectral Visualization Imports
import pyqtgraph as pg

# ------------------------------------------------------------------------------------------------
# Color Palette (single source of truth for QSS and pyqtgraph)
# ------------------------------------------------------------------------------------------------
COLOR_BG = '#0d0f14'            # Window background
COLOR_SURFACE = '#151821'       # Cards / plot backgrounds
COLOR_SURFACE_ALT = '#1c202b'   # Inputs, secondary buttons
COLOR_BORDER = '#252a36'
COLOR_TEXT = '#e6e9ef'
COLOR_MUTED = '#8a93a6'
COLOR_DIM = '#5b6475'
COLOR_ACCENT = '#4f8cff'
COLOR_GOOD = '#34d399'
COLOR_WARN = '#fbbf24'
COLOR_BAD = '#f87171'
COLOR_TRACE_TIME = '#22d3ee'
COLOR_TRACE_FREQ = '#a78bfa'

pg.setConfigOptions(antialias=True)  # smoother traces; polish over raw throughput
pg.setConfigOption('background', COLOR_SURFACE)
pg.setConfigOption('foreground', COLOR_MUTED)

AXIS_LABEL_STYLE = {'color': COLOR_MUTED, 'font-size': '9pt'}

# ------------------------------------------------------------------------------------------------
# Global Stylesheet (dark, card-based theme)
# ------------------------------------------------------------------------------------------------
APP_STYLESHEET = f"""
QMainWindow {{ background-color: {COLOR_BG}; }}
QDialog, QMessageBox {{ background-color: {COLOR_SURFACE}; }}
QWidget {{
    color: {COLOR_TEXT};
    font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
    font-size: 10pt;
}}
QToolTip {{
    background-color: {COLOR_SURFACE_ALT};
    color: {COLOR_TEXT};
    border: 1px solid {COLOR_BORDER};
    padding: 4px 8px;
}}

/* ---------- Header ---------- */
QFrame#AppHeader {{
    background-color: {COLOR_SURFACE};
    border-bottom: 1px solid {COLOR_BORDER};
}}
QLabel#Logo {{
    background-color: {COLOR_ACCENT};
    color: #ffffff;
    border-radius: 10px;
    font-size: 11pt;
    font-weight: 700;
}}
QLabel#HeaderTitle {{ font-size: 15pt; font-weight: 600; color: #f5f7fa; }}
QLabel#HeaderSubtitle {{ font-size: 9pt; color: {COLOR_MUTED}; }}

/* ---------- Tabs (segmented pills) ---------- */
QTabWidget::pane {{ border: none; top: 10px; }}
QTabWidget::tab-bar {{ left: 0px; }}
QTabBar::tab {{
    background: transparent;
    color: {COLOR_MUTED};
    padding: 8px 18px;
    margin-right: 6px;
    border-radius: 8px;
    font-weight: 600;
}}
QTabBar::tab:selected {{ background-color: {COLOR_SURFACE_ALT}; color: #ffffff; }}
QTabBar::tab:hover:!selected {{ color: {COLOR_TEXT}; }}

/* ---------- Cards ---------- */
QFrame#Card, QFrame#StatTile {{
    background-color: {COLOR_SURFACE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 12px;
}}
QLabel#CardTitle {{ font-size: 10.5pt; font-weight: 600; color: {COLOR_TEXT}; }}
QLabel#FieldLabel {{ font-size: 8pt; font-weight: 700; color: {COLOR_MUTED}; letter-spacing: 1px; }}
QLabel#StatTitle {{ font-size: 8pt; font-weight: 700; color: {COLOR_MUTED}; letter-spacing: 1px; }}
QLabel#StatValue {{ font-size: 16pt; font-weight: 600; color: {COLOR_TEXT}; }}

/* ---------- Inputs ---------- */
QLineEdit {{
    background-color: {COLOR_BG};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    padding: 9px 12px;
    color: {COLOR_TEXT};
    font-family: 'Cascadia Code', 'Consolas', monospace;
    selection-background-color: {COLOR_ACCENT};
}}
QLineEdit:focus {{ border: 1px solid {COLOR_ACCENT}; }}
QLineEdit:disabled {{ color: {COLOR_DIM}; }}

QSpinBox, QDoubleSpinBox {{
    background-color: {COLOR_BG};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    padding: 7px 10px;
    color: {COLOR_TEXT};
    font-family: 'Cascadia Code', 'Consolas', monospace;
    selection-background-color: {COLOR_ACCENT};
}}
QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid {COLOR_ACCENT}; }}

QComboBox {{
    background-color: {COLOR_BG};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    padding: 7px 10px;
    color: {COLOR_TEXT};
}}
QComboBox:focus, QComboBox:on {{ border: 1px solid {COLOR_ACCENT}; }}
QComboBox QAbstractItemView {{
    background-color: {COLOR_SURFACE_ALT};
    border: 1px solid {COLOR_BORDER};
    color: {COLOR_TEXT};
    selection-background-color: rgba(79, 140, 255, 0.25);
    outline: 0;
}}
QLabel#FieldHint {{ font-size: 8.5pt; color: {COLOR_DIM}; }}
QLabel#BodePlot {{
    background-color: {COLOR_BG};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    color: {COLOR_DIM};
    font-size: 8.5pt;
}}
QScrollArea#ConfigScroll, QWidget#ConfigContent {{ background: transparent; }}

QTextEdit {{
    background-color: {COLOR_BG};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    padding: 8px;
    color: #c9d1e0;
    font-family: 'Cascadia Code', 'Consolas', 'Courier New', monospace;
    font-size: 9pt;
}}

/* ---------- Buttons ---------- */
QPushButton {{
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    padding: 9px 18px;
    font-weight: 600;
    color: {COLOR_TEXT};
    background-color: {COLOR_SURFACE_ALT};
}}
QPushButton:hover {{ background-color: #252a38; border-color: #323849; }}
QPushButton:pressed {{ background-color: #171a23; }}
QPushButton:disabled {{
    background-color: transparent;
    border: 1px dashed {COLOR_BORDER};
    color: {COLOR_DIM};
}}

QPushButton[state="go"]     {{ background-color: #16a34a; border-color: #16a34a; color: #ffffff; }}
QPushButton[state="go"]:hover     {{ background-color: #15803d; }}
QPushButton[state="stop"]   {{ background-color: #dc2626; border-color: #dc2626; color: #ffffff; }}
QPushButton[state="stop"]:hover   {{ background-color: #b91c1c; }}
QPushButton[state="accent"] {{ background-color: {COLOR_ACCENT}; border-color: {COLOR_ACCENT}; color: #ffffff; }}
QPushButton[state="accent"]:hover {{ background-color: #3b78ec; }}

QPushButton[state="go"]:disabled,
QPushButton[state="stop"]:disabled,
QPushButton[state="accent"]:disabled {{
    background-color: transparent;
    border: 1px dashed {COLOR_BORDER};
    color: {COLOR_DIM};
}}

QPushButton#ActionButton {{ padding: 14px 18px; font-size: 10pt; }}
QPushButton#GhostButton {{
    background: transparent;
    border: none;
    color: {COLOR_MUTED};
    padding: 4px 10px;
    font-size: 9pt;
}}
QPushButton#GhostButton:hover {{ color: {COLOR_TEXT}; background-color: {COLOR_SURFACE_ALT}; }}

/* ---------- Status pill ---------- */
QLabel#StatusPill {{
    padding: 6px 14px;
    border-radius: 14px;
    font-weight: 600;
    font-size: 9pt;
    background-color: {COLOR_SURFACE_ALT};
    border: 1px solid {COLOR_BORDER};
    color: {COLOR_MUTED};
}}
QLabel#StatusPill[state="connected"] {{
    background-color: rgba(52, 211, 153, 0.12);
    border: 1px solid rgba(52, 211, 153, 0.40);
    color: {COLOR_GOOD};
}}

/* ---------- Recordings list + player ---------- */
QListWidget {{
    background-color: {COLOR_BG};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    padding: 4px;
    outline: 0;
}}
QListWidget::item {{ padding: 8px 10px; border-radius: 6px; color: {COLOR_TEXT}; }}
QListWidget::item:selected {{ background-color: rgba(79, 140, 255, 0.18); color: #ffffff; }}
QListWidget::item:hover:!selected {{ background-color: {COLOR_SURFACE_ALT}; }}
QListWidget::item:disabled {{ color: {COLOR_DIM}; }}

QLabel#PlayerTitle {{ font-size: 11pt; font-weight: 600; color: {COLOR_TEXT}; }}
QLabel#PlayerTime {{ font-family: 'Cascadia Code', 'Consolas', monospace; color: {COLOR_MUTED}; font-size: 9pt; }}

QSlider::groove:horizontal {{ height: 4px; background: {COLOR_BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {COLOR_ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: #ffffff;
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}}
QSlider::handle:horizontal:disabled {{ background: {COLOR_DIM}; }}

/* ---------- Scrollbars ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2a3040; border-radius: 3px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: #3a4256; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
"""

# Config Settings
DEFAULT_PORT = 'COM10'                                      # COM Port from Windows Device Manager
BAUD_RATE = 921600                                          # UART Speed
SAMPLE_RATE = 48000                                         # Audio Sample Rate
BYTES_PER_SAMPLE = 2                                        # 16-bit Audio
FFT_SIZE = 1024                                             # Number of Samples for FFT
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
BATTERY_MARKER = 0xCC                                       # Battery Packet (ESP32 -> PC): [Status, 0xCC]
BATTERY_PACKET_SIZE = 2                                     # Status Byte + Marker Byte
BATTERY_STATUS_NORMAL = 0x00                                # Status Byte: Normal Power
BATTERY_STATUS_LOW = 0x01                                   # Status Byte: Low Power
MUX_RX_MARKER = 0xE0                                        # MUX Packet (PC -> ESP32): [Channel, 0xE0] Sets the RX Filter
MUX_TX_MARKER = 0xF0                                        # MUX Packet (PC -> ESP32): [Channel, 0xF0] Sets the TX Filter
MUX_RX_CHANNELS = {0: "Notch Filter (120 Hz)", 
                   1: "Low Pass Filter (5 kHz)", 
                   2: "Raw RX"}                             # RX MUX: Channel -> Filter
MUX_TX_CHANNELS = {0: "High Pass Filter (120 Hz)", 
                   1: "Raw TX", 
                   2: "Low Pass Filter (5 kHz)"}            # TX MUX: Channel -> Filter
MUX_RX_DEFAULT = 2                                          # Default RX Filter Channel (Raw)
MUX_TX_DEFAULT = 1                                          # Default TX Filter Channel (Raw)
MUX_RAW_FILTER = "Raw"                                      # Unfiltered Channel Name: Signal Bypasses the Filters
BODE_PLOT_DIRECTORY = "bode_plots"                          # Bode Plot Images, One per MUX Channel (rx_channel_0.png, tx_channel_0.png, ...)
BODE_PLOT_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.bmp')    # Image Types Searched For, in Order
BODE_PLOT_HEIGHT = 220                                      # Height of the Bode Plot Previews in the Settings Tab
FIRMWARE_SYNC_BYTES = b'\xAA\x55'                           # Sync Bytes for UART Transmission (from Firmware)
FIRMWARE_MAX_PACKET_SAMPLES = 480                           # CPP Firmware Max Packet Size (480 samples at 48kHz = 10ms)
DAC_MIDPOINT = 2048                                         # Midpoint for 12-bit DAC (0-4095)
DAC_MAX_CODE = 4095                                         # Maximum Code for 12-bit DAC
TX_GAIN = 5.0                                               # Induced Gain for TX Samples
TX_QUEUE_MAX_BLOCKS = 20                                    # Mic Blocks Buffered for TX Before Dropping (20 x 10 ms = 200 ms Max Latency)
TX_WRITE_TIMEOUT = 0.5                                      # Seconds a Serial write() May Block Before Giving Up
TX_PACKET_HEADER_SIZE = len(FIRMWARE_SYNC_BYTES) + 2        # Sync + uint16 Sample Count
TIME_PLOT_AMPLITUDE = 25000                                 # Time Domain Plot Y-Axis Limit (+/-)
DB_FLOOR = -30                                              # Bottom of the Frequency Plot (dB re 1 count)
DB_CEILING = 100                                            # Top of the Frequency Plot (16-bit full scale = 90.3 dB)
PLAYBACK_FALLBACK_RATE = 48000                              # Resample Target if the Output Device Rejects a WAV's Rate
PLAYBACK_UI_INTERVAL_MS = 50                                # Player Progress Refresh Rate
RATE_MEASURE_INTERVAL = 0.5                                 # Seconds Between Hardware Sample Rate Measurements
TIME_AA_MAX_CROSSINGS = 30                                  # Zero Crossings per Frame Above Which the Time Trace Drops Antialiasing (~700 Hz at 48 kHz)


class SeekSlider(QSlider):
    """QSlider that jumps straight to the clicked spot on the groove (a plain QSlider only pages
    by 1% per click), then keeps dragging from there like a normal handle press."""

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            opt = QStyleOptionSlider()
            self.initStyleOption(opt)
            handle = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt,
                                                 QStyle.SubControl.SC_SliderHandle, self)
            if not handle.contains(event.position().toPoint()):
                groove = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt,
                                                     QStyle.SubControl.SC_SliderGroove, self)
                x = int(event.position().x() - groove.x() - handle.width() / 2)
                span = max(1, groove.width() - handle.width())
                self.setValue(QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), x, span))
        super().mousePressEvent(event)


def resource_path(relative):
    """Resolves a bundled resource next to the script, or inside the PyInstaller bundle when frozen."""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def find_bode_plot(prefix, channel):
    """Returns the Bode plot image path for a MUX channel ('rx' or 'tx' prefix), or None if no image exists."""
    for ext in BODE_PLOT_EXTENSIONS:
        path = resource_path(os.path.join(BODE_PLOT_DIRECTORY, f"{prefix}_channel_{channel}{ext}"))
        if os.path.isfile(path):
            return path
    return None


class ImagePreview(QLabel):
    """QLabel that paints its image scaled to fit (aspect ratio kept) at any size, and opens the
    full-size file on click. Painting the scaled copy avoids the resize loop of setPixmap()."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = None
        self._path = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def set_image(self, path, placeholder):
        pixmap = QPixmap(path) if path else QPixmap()
        if pixmap.isNull():
            self._pixmap, self._path = None, None
            self.setText(placeholder)
            self.setToolTip("")
            self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            self._pixmap, self._path = pixmap, path
            self.setText("")
            self.setToolTip("Click to open full size")
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)    # Background, Border, and Placeholder Text
        if self._pixmap is None:
            return
        area = self.contentsRect().adjusted(6, 6, -6, -6)
        scaled = self._pixmap.scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
        painter = QPainter(self)
        painter.drawPixmap(area.x() + (area.width() - scaled.width()) // 2,
                           area.y() + (area.height() - scaled.height()) // 2, scaled)
        painter.end()

    def mousePressEvent(self, event):
        if self._path and event.button() == Qt.MouseButton.LeftButton:
            try:
                os.startfile(self._path)
            except Exception:
                pass
        super().mousePressEvent(event)


class ArtyRadioUI(QMainWindow):

    # Signals used to safely marshal calls from worker threads onto the
    # Qt main/GUI thread (replaces Tkinter's self.after(0, ...) pattern).
    log_signal = pyqtSignal(str)
    battery_signal = pyqtSignal(bool)          # True = Low Power, False = Normal
    connection_lost_signal = pyqtSignal(object)   # Listener thread hit a read error; carries the thread
    tx_stopped_signal = pyqtSignal(object)     # TX thread exited on its own (write error); carries the thread

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Radio User Interface")
        self.resize(960, 780)
        self.setMinimumSize(760, 640)

        # Logic Variables
        self.serial_connection = None
        self.is_receiving = False       # State for UART Connection (ESP32 Bridges SPI to UART)

        # Important Variables
        self.uart_leftover = b''
        self.thread = None              # Serial Listener Thread
        self.hw_sample_rate = None      # Measured UART Sample Rate (Samples/s); None Until First Measurement
        self._rx_samples = 0            # Samples Parsed Since Connecting (for Rate Measurement)
        self.plot_sample_rate = SAMPLE_RATE
        self.is_recording_uart = False
        self.is_recording_mic = False
        self.mic_stream = None
        self.is_transmitting = False
        self.tx_armed = False
        self.connected_port = None
        self.tx_queue = None            # Mic Blocks Waiting to be Written (audio callback -> TX thread)
        self.tx_thread = None
        self.tx_stop_event = None
        self.tx_dropped_blocks = 0
        self.serial_write_lock = threading.Lock()   # TX Audio and MUX Commands Share the Port; Keep Packets Whole
        self.mux_rx_channel = MUX_RX_DEFAULT
        self.mux_tx_channel = MUX_TX_DEFAULT

        # Lists for Data Collection
        self.audio_frames_uart = array('H')    # Raw 12-bit Samples, 2 Bytes Each (a list of bytes objects costs ~40)
        self.audio_frames_mic = []
        self.snr_history = []
        self.snr_color = None           # Last Color Applied to the SNR Tile (avoids redundant restyles)

        # Circular Buffer for FFT
        self.plot_buffer = np.zeros(FFT_SIZE)
        self.buffer_idx = 0
        self.plot_lock = threading.Lock()

        # Pre-Computing Hanning Window for Optimization
        self.hanning_window = np.hanning(FFT_SIZE)

        # Pre-Computed X Axes (pyqtgraph setData wants x+y each update)
        self.time_x_axis = np.arange(FFT_SIZE) / SAMPLE_RATE   # seconds, so pyqtgraph auto-formats ms/us
        self.freq_x_axis = np.linspace(0, SAMPLE_RATE / 2, FFT_SIZE // 2 + 1)

        # Recording Playback State
        self.playback_stream = None
        self.playback_data = None       # Mono float32 Samples of the Loaded WAV
        self.playback_rate = SAMPLE_RATE
        self.playback_pos = 0           # Current Sample Index (advanced by the audio callback)
        self.playback_path = None
        self.is_playing = False
        self.slider_dragging = False

        # User-Adjustable Settings (Config Tab); Start from the Module Defaults
        self.baud_rate = BAUD_RATE
        self.tx_gain = TX_GAIN
        self.time_plot_amplitude = TIME_PLOT_AMPLITUDE
        self.db_floor = DB_FLOOR
        self.db_ceiling = DB_CEILING

        # Closing Protocol to Stop Plots Cleanly
        self.closing = False

        # Prevent Redundant Plotting During Data Collection
        self.active_plotting = False

        # Thread-safe signal connections
        self.log_signal.connect(self.log)
        self.connection_lost_signal.connect(self._on_connection_lost)
        self.tx_stopped_signal.connect(self._on_tx_stopped)
        self.battery_signal.connect(self.update_battery_state)
        self.battery_low = None         # None Until the ESP32 Reports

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
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 14, 24, 14)
        header_layout.setSpacing(14)

        logo = QLabel("RF")
        logo.setObjectName("Logo")
        logo.setFixedSize(40, 40)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(logo)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title = QLabel("Radio User Interface")
        title.setObjectName("HeaderTitle")
        subtitle = QLabel("ESP32 UART Signal Monitor")
        subtitle.setObjectName("HeaderSubtitle")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header_layout.addLayout(title_col)
        header_layout.addStretch()

        # Connection status lives in the header so it is visible from every tab
        self.status_indicator = QLabel("●  Disconnected")
        self.status_indicator.setObjectName("StatusPill")
        self.status_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(self.status_indicator, alignment=Qt.AlignmentFlag.AlignVCenter)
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
        self.tab_recordings = QWidget()
        self.tabview.addTab(self.tab_recordings, "Recordings")
        self.tab_config = QWidget()
        self.tabview.addTab(self.tab_config, "Settings")

        self.setup_control_tab()
        self.setup_visuals_tab()
        self.setup_recordings_tab()
        self.setup_config_tab()

    @staticmethod
    def _make_card(title):
        """Builds a rounded surface card with a title row. Returns (card, body_layout, header_row)
        so callers can add widgets to the body or extra controls to the right of the title."""
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 14, 18, 18)
        card_layout.setSpacing(12)

        header_row = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("CardTitle")
        header_row.addWidget(title_label)
        header_row.addStretch()
        card_layout.addLayout(header_row)
        return card, card_layout, header_row

    @staticmethod
    def _make_stat_tile(title):
        """Small KPI tile (uppercase label over a large value). Returns (tile, value_label)."""
        tile = QFrame()
        tile.setObjectName("StatTile")
        tile_layout = QVBoxLayout(tile)
        tile_layout.setContentsMargins(16, 12, 16, 12)
        tile_layout.setSpacing(2)
        title_label = QLabel(title.upper())
        title_label.setObjectName("StatTitle")
        value_label = QLabel("—")
        value_label.setObjectName("StatValue")
        tile_layout.addWidget(title_label)
        tile_layout.addWidget(value_label)
        return tile, value_label

    def setup_control_tab(self):
        layout = QVBoxLayout(self.tab_control)
        layout.setSpacing(14)
        layout.setContentsMargins(0, 4, 0, 0)

        # ---------------- Connection Card ----------------
        connect_card, connect_layout, _ = self._make_card("Connection")
        layout.addWidget(connect_card)

        port_label = QLabel("SERIAL PORT")
        port_label.setObjectName("FieldLabel")
        connect_layout.addWidget(port_label)

        # Port entry + scan + connect button row
        entry_row = QHBoxLayout()
        entry_row.setSpacing(8)

        self.port_entry = QLineEdit()
        self.port_entry.setPlaceholderText("COM Port")
        self.port_entry.setText(DEFAULT_PORT)
        entry_row.addWidget(self.port_entry, stretch=1)

        self.scan_button = QPushButton("Scan")
        self.scan_button.setToolTip("Search for available COM ports")
        self.scan_button.setMinimumWidth(80)
        self.scan_button.clicked.connect(self.scan_com_port)
        entry_row.addWidget(self.scan_button)

        self.connect_button = QPushButton("Connect")
        self.connect_button.setProperty("state", "go")
        self.connect_button.setMinimumWidth(120)
        self.connect_button.clicked.connect(self.toggle_connection)
        entry_row.addWidget(self.connect_button)
        connect_layout.addLayout(entry_row)

        # ---------------- Actions Card ----------------
        actions_card, actions_card_layout, _ = self._make_card("Actions")
        layout.addWidget(actions_card)

        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(10)
        actions_card_layout.addLayout(actions_layout)

        self.record_uart_button = QPushButton("Record Hardware Audio")
        self.record_uart_button.setObjectName("ActionButton")
        self.record_uart_button.setEnabled(False)
        self.record_uart_button.setProperty("state", "accent")
        self.record_uart_button.clicked.connect(self.toggle_uart_record)
        actions_layout.addWidget(self.record_uart_button, stretch=1)

        # Arm Switch: the Mic Button Records Locally When Disarmed and Transmits When Armed
        self.arm_tx_button = QPushButton("Arm TX")
        self.arm_tx_button.setObjectName("ActionButton")
        self.arm_tx_button.setMinimumWidth(130)
        self.arm_tx_button.clicked.connect(self.toggle_arm_tx)
        actions_layout.addWidget(self.arm_tx_button)

        self.microphone_button = QPushButton("Record Microphone")
        self.microphone_button.setObjectName("ActionButton")
        self.microphone_button.setProperty("state", "accent")
        self.microphone_button.clicked.connect(self.toggle_mic_action)
        actions_layout.addWidget(self.microphone_button, stretch=1)
        self._update_action_buttons()           # Sets Initial Labels, Enabled States and Tooltips

        # ---------------- Console Card ----------------
        console_card, console_layout, console_header = self._make_card("System Log")
        clear_button = QPushButton("Clear")
        clear_button.setObjectName("GhostButton")
        clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        console_header.addWidget(clear_button)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setMinimumHeight(140)
        clear_button.clicked.connect(self.console.clear)
        console_layout.addWidget(self.console)
        layout.addWidget(console_card, stretch=1)

        for button in (self.scan_button, self.connect_button, self.record_uart_button,
                       self.arm_tx_button, self.microphone_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.log("System Initialized")
        self.scan_com_port()

    def _style_plot(self, plot_widget):
        """Applies the shared card-matching look to a PlotWidget."""
        plot_widget.setBackground(COLOR_SURFACE)
        plot_widget.showGrid(x=True, y=True, alpha=0.12)
        plot_widget.setMouseEnabled(x=False, y=False)  # keep it a live readout, not pannable
        plot_widget.getPlotItem().hideButtons()
        plot_widget.setMenuEnabled(False)
        for axis_name in ('left', 'bottom'):
            axis = plot_widget.getAxis(axis_name)
            axis.setPen(pg.mkPen(COLOR_BORDER))
            axis.setTextPen(COLOR_MUTED)
            axis.setTickFont(QFont("Segoe UI", 8))
        plot_widget.getAxis('left').setWidth(56)

    def setup_visuals_tab(self):
        layout = QVBoxLayout(self.tab_visuals)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(14)

        # ---------------- Live Stat Tiles ----------------
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        snr_tile, self.snr_value = self._make_stat_tile("SNR")
        peak_freq_tile, self.peak_freq_value = self._make_stat_tile("Peak Frequency")
        peak_mag_tile, self.peak_mag_value = self._make_stat_tile("Peak Magnitude")
        source_tile, self.source_value = self._make_stat_tile("Source")
        self.source_value.setText("Idle")
        for tile in (snr_tile, peak_freq_tile, peak_mag_tile, source_tile):
            stats_row.addWidget(tile, stretch=1)
        layout.addLayout(stats_row)

        # ---------------- Time Domain Plot ----------------
        time_card, time_layout, _ = self._make_card("Time Domain")
        self.time_plot = pg.PlotWidget()
        self._style_plot(self.time_plot)
        self.time_plot.setLabel('bottom', 'Time', units='s', **AXIS_LABEL_STYLE)
        self.time_plot.setLabel('left', 'Amplitude', **AXIS_LABEL_STYLE)
        self.time_plot.setXRange(0, FFT_SIZE / SAMPLE_RATE, padding=0)
        self.time_plot.setYRange(-self.time_plot_amplitude, self.time_plot_amplitude, padding=0)
        # 1 px pen and no fill: at high frequencies the trace crosses zero hundreds of times per
        # frame, and a wider pen or a fill under the curve made each repaint ~30x slower.
        # Antialiasing is also toggled per frame in update_plots for the same reason
        self.line_time = self.time_plot.plot(
            self.time_x_axis, self.plot_buffer,
            pen=pg.mkPen(color=COLOR_TRACE_TIME, width=1), skipFiniteCheck=True
        )
        self.time_vline, self.time_hline, self.time_cursor_label = self._add_crosshair(self.time_plot)
        self.time_mouse_proxy = pg.SignalProxy(
            self.time_plot.scene().sigMouseMoved, rateLimit=45,
            slot=lambda evt: self._on_mouse_moved(evt, kind='time')
        )
        time_layout.addWidget(self.time_plot)
        layout.addWidget(time_card, stretch=1)

        # ---------------- Frequency Domain Plot ----------------
        freq_card, freq_layout, _ = self._make_card("Frequency Domain")
        self.freq_plot = pg.PlotWidget()
        self._style_plot(self.freq_plot)
        self.freq_plot.setLabel('bottom', 'Frequency', units='Hz', **AXIS_LABEL_STYLE)
        self.freq_plot.setLabel('left', 'Magnitude (dB)', **AXIS_LABEL_STYLE)
        self.freq_plot.setXRange(0, SAMPLE_RATE / 2, padding=0)
        self.freq_plot.setYRange(self.db_floor, self.db_ceiling, padding=0)
        self.line_freq = self.freq_plot.plot(
            self.freq_x_axis, np.full(FFT_SIZE // 2 + 1, self.db_floor, dtype=float),
            pen=pg.mkPen(color=COLOR_TRACE_FREQ, width=1),
            fillLevel=self.db_floor, brush=pg.mkBrush(167, 139, 250, 30), skipFiniteCheck=True
        )

        # Peak marker: highlights the dominant frequency bin used for SNR
        self.peak_marker = pg.ScatterPlotItem(
            size=9, pen=pg.mkPen(COLOR_WARN, width=1.5), brush=pg.mkBrush(COLOR_WARN), symbol='o'
        )
        self.freq_plot.addItem(self.peak_marker)
        self.peak_label = pg.TextItem(color=COLOR_WARN, anchor=(0.5, 1.4))
        self.peak_label.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        self.freq_plot.addItem(self.peak_label)

        self.freq_vline, self.freq_hline, self.freq_cursor_label = self._add_crosshair(self.freq_plot)
        self.freq_mouse_proxy = pg.SignalProxy(
            self.freq_plot.scene().sigMouseMoved, rateLimit=45,
            slot=lambda evt: self._on_mouse_moved(evt, kind='freq')
        )
        freq_layout.addWidget(self.freq_plot)
        layout.addWidget(freq_card, stretch=1)

        self.update_plots()

    def setup_recordings_tab(self):
        layout = QHBoxLayout(self.tab_recordings)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(14)

        # ---------------- Recording List Card ----------------
        list_card, list_layout, list_header = self._make_card("Saved Recordings")
        refresh_button = QPushButton("Refresh")
        refresh_button.setObjectName("GhostButton")
        refresh_button.clicked.connect(self.refresh_recordings)
        open_folder_button = QPushButton("Open Folder")
        open_folder_button.setObjectName("GhostButton")
        open_folder_button.clicked.connect(self.open_recordings_folder)
        for button in (refresh_button, open_folder_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            list_header.addWidget(button)

        self.recordings_list = QListWidget()
        self.recordings_list.currentItemChanged.connect(self.on_recording_selected)
        self.recordings_list.itemDoubleClicked.connect(lambda _item: self.play_recording())
        list_layout.addWidget(self.recordings_list)
        layout.addWidget(list_card, stretch=2)

        # ---------------- Player Card ----------------
        player_card, player_layout, _ = self._make_card("Player")
        layout.addWidget(player_card, stretch=3)

        self.player_title = QLabel("No recording selected")
        self.player_title.setObjectName("PlayerTitle")
        self.player_info = QLabel("Select a recording from the list, or double-click to play.")
        self.player_info.setObjectName("FieldLabel")
        player_layout.addWidget(self.player_title)
        player_layout.addWidget(self.player_info)

        # Waveform preview with a playhead that follows playback
        self.player_plot = pg.PlotWidget()
        self._style_plot(self.player_plot)
        self.player_plot.setLabel('bottom', 'Time', units='s', **AXIS_LABEL_STYLE)
        self.player_plot.setYRange(-1, 1, padding=0.05)
        self.player_plot.getAxis('left').setTicks([[(-1, '-1'), (0, '0'), (1, '1')]])
        self.player_plot.setDownsampling(auto=True, mode='peak')
        self.player_plot.setClipToView(True)
        self.player_wave = self.player_plot.plot([], [], pen=pg.mkPen(color=COLOR_TRACE_TIME, width=1))
        self.player_playhead = pg.InfiniteLine(pos=0, angle=90, movable=False, pen=pg.mkPen(COLOR_WARN, width=1.5))
        self.player_plot.addItem(self.player_playhead, ignoreBounds=True)
        player_layout.addWidget(self.player_plot, stretch=1)

        # Seek bar + time readout
        seek_row = QHBoxLayout()
        seek_row.setSpacing(10)
        self.player_slider = SeekSlider(Qt.Orientation.Horizontal)
        self.player_slider.setRange(0, 1000)
        self.player_slider.setEnabled(False)
        self.player_slider.sliderPressed.connect(self._on_slider_pressed)
        self.player_slider.sliderReleased.connect(self._on_slider_released)
        self.player_slider.valueChanged.connect(self._on_slider_value_changed)    # Groove Clicks + Arrow Keys
        self.player_time = QLabel("0:00 / 0:00")
        self.player_time.setObjectName("PlayerTime")
        seek_row.addWidget(self.player_slider, stretch=1)
        seek_row.addWidget(self.player_time)
        player_layout.addLayout(seek_row)

        # Transport controls
        controls_row = QHBoxLayout()
        controls_row.setSpacing(8)
        self.play_button = QPushButton("Play")
        self.play_button.setProperty("state", "accent")
        self.play_button.setMinimumWidth(110)
        self.play_button.clicked.connect(self.toggle_playback)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.stop_playback)
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self.delete_recording)
        for button in (self.play_button, self.stop_button, self.delete_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setEnabled(False)
        controls_row.addWidget(self.play_button)
        controls_row.addWidget(self.stop_button)
        controls_row.addStretch()
        controls_row.addWidget(self.delete_button)
        player_layout.addLayout(controls_row)

        self.playback_timer = QTimer(self)
        self.playback_timer.setInterval(PLAYBACK_UI_INTERVAL_MS)
        self.playback_timer.timeout.connect(self._update_playback_ui)

        self.refresh_recordings()

    @staticmethod
    def _make_setting_row(label, hint, spin):
        """One labeled setting: uppercase label + hint on the left, input on the right."""
        row = QHBoxLayout()
        row.setSpacing(16)
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        name = QLabel(label.upper())
        name.setObjectName("FieldLabel")
        hint_label = QLabel(hint)
        hint_label.setObjectName("FieldHint")
        hint_label.setWordWrap(True)
        text_col.addWidget(name)
        text_col.addWidget(hint_label)
        row.addLayout(text_col, stretch=1)
        spin.setFixedWidth(180)
        if hasattr(spin, 'setAlignment'):
            spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        row.addWidget(spin, alignment=Qt.AlignmentFlag.AlignVCenter)
        return row

    def setup_config_tab(self):
        # Settings Scroll When the Window is Too Short for Every Card (the Bode Plots Add Height)
        scroll = QScrollArea()
        scroll.setObjectName("ConfigScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("ConfigContent")
        scroll.setWidget(content)
        scroll.viewport().setAutoFillBackground(False)
        tab_layout = QVBoxLayout(self.tab_config)
        tab_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.addWidget(scroll)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 4, 4, 0)
        layout.setSpacing(14)

        # ---------------- Serial Card ----------------
        serial_card, serial_layout, _ = self._make_card("Serial")
        self.baud_spin = QSpinBox()
        self.baud_spin.setRange(9600, 4000000)
        self.baud_spin.setSingleStep(115200)
        self.baud_spin.setGroupSeparatorShown(True)
        self.baud_spin.setValue(self.baud_rate)
        self.baud_spin.valueChanged.connect(self._on_baud_changed)
        serial_layout.addLayout(self._make_setting_row(
            "Baud Rate", "UART speed. Takes effect on the next connection.", self.baud_spin))
        layout.addWidget(serial_card)

        # ---------------- Filters Card (MUX) ----------------
        filter_card, filter_layout, _ = self._make_card("Filters")
        self.rx_filter_combo = self._make_channel_combo(MUX_RX_CHANNELS, MUX_RX_DEFAULT, self.mux_rx_channel)
        self.rx_filter_combo.currentIndexChanged.connect(self._on_rx_filter_changed)
        filter_layout.addLayout(self._make_setting_row(
            "RX Filter", "Receive filter selected on the MUX. Applies immediately when connected, "
            "otherwise on the next connection.", self.rx_filter_combo))
        self.tx_filter_combo = self._make_channel_combo(MUX_TX_CHANNELS, MUX_TX_DEFAULT, self.mux_tx_channel)
        self.tx_filter_combo.currentIndexChanged.connect(self._on_tx_filter_changed)
        filter_layout.addLayout(self._make_setting_row(
            "TX Filter", "Transmit filter selected on the MUX. Applies immediately when connected, "
            "otherwise on the next connection.", self.tx_filter_combo))

        # Bode plots of the selected RX and TX filters, side by side
        bode_row = QHBoxLayout()
        bode_row.setSpacing(12)
        self.rx_bode_plot = ImagePreview()
        self.tx_bode_plot = ImagePreview()
        for title, preview in (("RX Filter Response", self.rx_bode_plot), ("TX Filter Response", self.tx_bode_plot)):
            preview.setObjectName("BodePlot")
            preview.setFixedHeight(BODE_PLOT_HEIGHT)
            col = QVBoxLayout()
            col.setSpacing(6)
            name = QLabel(title.upper())
            name.setObjectName("FieldLabel")
            col.addWidget(name)
            col.addWidget(preview)
            bode_row.addLayout(col, stretch=1)
        filter_layout.addLayout(bode_row)
        self._update_bode_plot(self.rx_bode_plot, "rx", MUX_RX_CHANNELS, self.mux_rx_channel)
        self._update_bode_plot(self.tx_bode_plot, "tx", MUX_TX_CHANNELS, self.mux_tx_channel)
        layout.addWidget(filter_card)

        # ---------------- Transmit Card ----------------
        tx_card, tx_layout, _ = self._make_card("Transmit")
        self.tx_gain_spin = QDoubleSpinBox()
        self.tx_gain_spin.setRange(0.0, 50.0)
        self.tx_gain_spin.setDecimals(2)
        self.tx_gain_spin.setSingleStep(0.5)
        self.tx_gain_spin.setSuffix(" x")
        self.tx_gain_spin.setValue(self.tx_gain)
        self.tx_gain_spin.valueChanged.connect(self._on_tx_gain_changed)
        tx_layout.addLayout(self._make_setting_row(
            "TX Gain", "Gain applied to microphone audio before it is sent to the DAC. Applies immediately.",
            self.tx_gain_spin))
        layout.addWidget(tx_card)

        # ---------------- Display Card ----------------
        display_card, display_layout, _ = self._make_card("Display")
        self.time_amp_spin = QSpinBox()
        self.time_amp_spin.setRange(100, INT16_MAX + 1)
        self.time_amp_spin.setSingleStep(1000)
        self.time_amp_spin.setGroupSeparatorShown(True)
        self.time_amp_spin.setPrefix("\u00b1 ")
        self.time_amp_spin.setValue(self.time_plot_amplitude)
        self.time_amp_spin.valueChanged.connect(self._on_display_changed)
        display_layout.addLayout(self._make_setting_row(
            "Time Plot Range", "Y-axis limit of the time domain plot, in counts.", self.time_amp_spin))

        self.db_floor_spin = QSpinBox()
        self.db_floor_spin.setRange(-200, 190)
        self.db_floor_spin.setSuffix(" dB")
        self.db_floor_spin.setValue(self.db_floor)
        self.db_floor_spin.valueChanged.connect(self._on_display_changed)
        display_layout.addLayout(self._make_setting_row(
            "Spectrum Floor", "Bottom of the frequency domain plot.", self.db_floor_spin))

        self.db_ceiling_spin = QSpinBox()
        self.db_ceiling_spin.setRange(-190, 200)
        self.db_ceiling_spin.setSuffix(" dB")
        self.db_ceiling_spin.setValue(self.db_ceiling)
        self.db_ceiling_spin.valueChanged.connect(self._on_display_changed)
        display_layout.addLayout(self._make_setting_row(
            "Spectrum Ceiling", "Top of the frequency domain plot (16-bit full scale is 90.3 dB).",
            self.db_ceiling_spin))
        layout.addWidget(display_card)

        # ---------------- Reset ----------------
        reset_row = QHBoxLayout()
        reset_row.addStretch()
        reset_button = QPushButton("Reset to Default")
        reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_button.clicked.connect(self.reset_config)
        reset_row.addWidget(reset_button)
        layout.addLayout(reset_row)
        layout.addStretch()

    @staticmethod
    def _make_channel_combo(channels, default, current):
        combo = QComboBox()
        # Raw listed first; items carry their channel as data, so order doesn't affect lookups
        for channel, name in sorted(channels.items(), key=lambda item: item[1] != MUX_RAW_FILTER):
            combo.addItem(name + (" (Default)" if channel == default else ""), channel)
        combo.setCurrentIndex(combo.findData(current))
        combo.setCursor(Qt.CursorShape.PointingHandCursor)
        return combo

    def _on_baud_changed(self, value):
        self.baud_rate = value

    def _on_rx_filter_changed(self, _index):
        self.mux_rx_channel = self.rx_filter_combo.currentData()
        self._update_bode_plot(self.rx_bode_plot, "rx", MUX_RX_CHANNELS, self.mux_rx_channel)
        self.send_mux_command(self.mux_rx_channel, MUX_RX_MARKER)

    def _on_tx_filter_changed(self, _index):
        self.mux_tx_channel = self.tx_filter_combo.currentData()
        self._update_bode_plot(self.tx_bode_plot, "tx", MUX_TX_CHANNELS, self.mux_tx_channel)
        self.send_mux_command(self.mux_tx_channel, MUX_TX_MARKER)

    @staticmethod
    def _update_bode_plot(preview, prefix, channels, channel):
        if channels[channel] == MUX_RAW_FILTER:
            preview.set_image(None, "Raw Signal (No Filter)")
            return
        preview.set_image(find_bode_plot(prefix, channel),
                          f"No Bode plot for {channels[channel]}\n"
                          f"Add {BODE_PLOT_DIRECTORY}/{prefix}_channel_{channel}.png next to the script")

    def send_mux_command(self, channel, marker):
        """Sends a 2-byte MUX packet [Channel, Marker]. Returns True if it was written."""
        name, channels = ("RX", MUX_RX_CHANNELS) if marker == MUX_RX_MARKER else ("TX", MUX_TX_CHANNELS)
        label = channels[channel]
        port = self.serial_connection
        if port is None:
            self.log(f"{name} Filter Set to {label} (Applies on Connect)")
            return False
        try:
            with self.serial_write_lock:
                port.write(bytes((channel, marker)))
            self.log(f"{name} Filter Set to {label}")
            return True
        except Exception as e:
            self.log(f"Could Not Set {name} Filter: {e}")
            return False

    def _on_tx_gain_changed(self, value):
        self.tx_gain = value

    def _on_display_changed(self, _value=None):
        self.time_plot_amplitude = self.time_amp_spin.value()
        # Keep at least 10 dB between floor and ceiling so the plot never collapses
        floor, ceiling = self.db_floor_spin.value(), self.db_ceiling_spin.value()
        if ceiling - floor < 10:
            if self.sender() is self.db_floor_spin:
                ceiling = floor + 10
                self.db_ceiling_spin.blockSignals(True)
                self.db_ceiling_spin.setValue(ceiling)
                self.db_ceiling_spin.blockSignals(False)
            else:
                floor = ceiling - 10
                self.db_floor_spin.blockSignals(True)
                self.db_floor_spin.setValue(floor)
                self.db_floor_spin.blockSignals(False)
        self.db_floor, self.db_ceiling = floor, ceiling

        self.time_plot.setYRange(-self.time_plot_amplitude, self.time_plot_amplitude, padding=0)
        self.freq_plot.setYRange(self.db_floor, self.db_ceiling, padding=0)
        self.line_freq.setFillLevel(self.db_floor)

    def reset_config(self):
        self.baud_spin.setValue(BAUD_RATE)
        self.tx_gain_spin.setValue(TX_GAIN)
        self.rx_filter_combo.setCurrentIndex(self.rx_filter_combo.findData(MUX_RX_DEFAULT))
        self.tx_filter_combo.setCurrentIndex(self.tx_filter_combo.findData(MUX_TX_DEFAULT))
        # Set the display spins without firing the floor/ceiling clamp mid-reset, then apply once
        for spin, value in ((self.time_amp_spin, TIME_PLOT_AMPLITUDE),
                            (self.db_floor_spin, DB_FLOOR), (self.db_ceiling_spin, DB_CEILING)):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)
        self._on_display_changed()
        self.log("Config Reset to Default")

    """
    --------------------------------------------------------------------------------------------------
    Recording Playback Logic
    --------------------------------------------------------------------------------------------------
    """

    @staticmethod
    def _format_time(seconds):
        return f"{int(seconds // 60)}:{int(seconds % 60):02d}"

    @staticmethod
    def _read_wav_info(path):
        with wave.open(path, 'rb') as wf:
            rate = wf.getframerate()
            return wf.getnframes() / rate if rate else 0.0, rate

    @staticmethod
    def _safe_mtime(path):
        try:
            return os.path.getmtime(path)
        except OSError:
            return 0.0                  # Deleted/Moved Between listdir() and Here

    def refresh_recordings(self, select_path=None):
        """Repopulates the list from RECORDING_DIRECTORY (newest first), keeping or setting the selection."""
        if select_path is None and self.recordings_list.currentItem() is not None:
            select_path = self.recordings_list.currentItem().data(Qt.ItemDataRole.UserRole)

        self.recordings_list.blockSignals(True)
        self.recordings_list.clear()
        paths = []
        if os.path.isdir(RECORDING_DIRECTORY):
            paths = [os.path.join(RECORDING_DIRECTORY, f) for f in os.listdir(RECORDING_DIRECTORY)
                     if f.lower().endswith('.wav')]
            paths.sort(key=self._safe_mtime, reverse=True)

        selected_row = -1
        for row, path in enumerate(paths):
            try:
                duration, rate = self._read_wav_info(path)
                details = f"{self._format_time(duration)}  ·  {rate:,} Hz  ·  {os.path.getsize(path) / 1024:,.0f} KB"
            except (wave.Error, EOFError, OSError):
                details = "Unreadable WAV file"
            item = QListWidgetItem(f"{os.path.basename(path)}\n{details}")
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.recordings_list.addItem(item)
            if select_path and os.path.abspath(path) == os.path.abspath(select_path):
                selected_row = row

        if not paths:
            empty_item = QListWidgetItem("No recordings yet")
            empty_item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.recordings_list.addItem(empty_item)
        self.recordings_list.blockSignals(False)

        if selected_row >= 0:
            self.recordings_list.setCurrentRow(selected_row)
        elif self.playback_path and not os.path.exists(self.playback_path):
            self._unload_recording()

    def open_recordings_folder(self):
        os.makedirs(RECORDING_DIRECTORY, exist_ok=True)
        try:
            os.startfile(os.path.abspath(RECORDING_DIRECTORY))
        except Exception as e:
            self.log(f"Could Not Open Folder: {e}")

    def on_recording_selected(self, current, _previous=None):
        path = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        if not path:
            return
        if path != self.playback_path:
            self.load_recording(path)

    def load_recording(self, path):
        self.stop_playback()
        try:
            with wave.open(path, 'rb') as wf:
                rate = wf.getframerate()
                channels = wf.getnchannels()
                width = wf.getsampwidth()
                raw = wf.readframes(wf.getnframes())
            if width != 2:
                raise ValueError(f"Unsupported sample width ({width * 8}-bit); expected 16-bit PCM")
            data = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768.0
            if channels > 1:
                data = data.reshape(-1, channels).mean(axis=1)
        except Exception as e:
            self.log(f"Could Not Load {os.path.basename(path)}: {e}")
            self._unload_recording()
            return

        self.playback_data = np.ascontiguousarray(data, dtype=np.float32)
        self.playback_rate = rate
        self.playback_pos = 0
        self.playback_path = path

        duration = len(data) / rate if rate else 0.0
        self.player_title.setText(os.path.basename(path))
        self.player_info.setText(f"{self._format_time(duration)}  ·  {rate:,} HZ  ·  {channels} CH  ·  16-BIT")
        self.player_wave.setData(np.arange(len(data)) / rate, data)
        self.player_plot.setXRange(0, max(duration, 1e-3), padding=0)
        self.player_slider.setEnabled(True)
        for button in (self.play_button, self.stop_button, self.delete_button):
            button.setEnabled(True)
        self._update_playback_ui()

    def _unload_recording(self):
        self.stop_playback()
        self.playback_data = None
        self.playback_path = None
        self.player_title.setText("No recording selected")
        self.player_info.setText("Select a recording from the list, or double-click to play.")
        self.player_wave.setData([], [])
        self.player_slider.setEnabled(False)
        for button in (self.play_button, self.stop_button, self.delete_button):
            button.setEnabled(False)
        self.player_time.setText("0:00 / 0:00")
        self.player_playhead.setPos(0)

    def _playback_callback(self, outdata, frames, time_info, status):
        # Runs on the PortAudio thread: copy the next block, pad with silence at the end
        start = self.playback_pos
        chunk = self.playback_data[start:start + frames]
        outdata[:len(chunk), 0] = chunk
        if len(chunk) < frames:
            outdata[len(chunk):, 0] = 0
            self.playback_pos = len(self.playback_data)
            raise sd.CallbackStop
        self.playback_pos = start + frames

    def _open_output_stream(self):
        try:
            return sd.OutputStream(samplerate=self.playback_rate, channels=1, dtype='float32',
                                   callback=self._playback_callback)
        except sd.PortAudioError:
            # Some devices reject non-standard rates (e.g. a measured UART rate like 21,540 Hz),
            # so resample once to a standard rate and keep the playhead position in sync
            old_rate, old_len = self.playback_rate, len(self.playback_data)
            new_len = max(1, int(round(old_len * PLAYBACK_FALLBACK_RATE / old_rate)))
            self.playback_data = np.interp(
                np.linspace(0, old_len - 1, new_len), np.arange(old_len), self.playback_data
            ).astype(np.float32)
            self.playback_pos = int(self.playback_pos * PLAYBACK_FALLBACK_RATE / old_rate)
            self.playback_rate = PLAYBACK_FALLBACK_RATE
            self.log(f"Output Device Rejected {old_rate:,} Hz; Resampled to {PLAYBACK_FALLBACK_RATE:,} Hz for Playback")
            return sd.OutputStream(samplerate=self.playback_rate, channels=1, dtype='float32',
                                   callback=self._playback_callback)

    def play_recording(self):
        if self.playback_data is None or self.is_playing:
            return
        if self.playback_pos >= len(self.playback_data):
            self.playback_pos = 0               # Restart from the top once finished
        try:
            self.playback_stream = self._open_output_stream()
            self.playback_stream.start()
        except Exception as e:
            self.log(f"Playback Error: {e}")
            self.playback_stream = None
            return
        self.is_playing = True
        self.play_button.setText("Pause")
        self._set_btn_state(self.play_button, "stop")
        self.playback_timer.start()

    def pause_playback(self):
        self._close_playback_stream()
        self.is_playing = False
        self.play_button.setText("Play")
        self._set_btn_state(self.play_button, "accent")
        self.playback_timer.stop()
        self._update_playback_ui()

    def toggle_playback(self):
        if self.is_playing:
            self.pause_playback()
        else:
            self.play_recording()

    def stop_playback(self):
        self.pause_playback()
        self.playback_pos = 0
        if self.playback_data is not None:
            self._update_playback_ui()

    def _close_playback_stream(self):
        if self.playback_stream is not None:
            try:
                self.playback_stream.stop()
                self.playback_stream.close()
            except Exception:
                pass
            self.playback_stream = None

    def _on_slider_pressed(self):
        self.slider_dragging = True

    def _on_slider_released(self):
        self.slider_dragging = False
        self._seek_to_slider()

    def _on_slider_value_changed(self, _value):
        # Drags seek once on release; programmatic updates from the playhead block this signal
        if not self.slider_dragging:
            self._seek_to_slider()

    def _seek_to_slider(self):
        if self.playback_data is not None:
            fraction = self.player_slider.value() / self.player_slider.maximum()
            self.playback_pos = int(fraction * len(self.playback_data))
            self._update_playback_ui()

    def _update_playback_ui(self):
        if self.playback_data is None:
            return
        total = len(self.playback_data)
        pos = min(self.playback_pos, total)
        if not self.slider_dragging:
            self.player_slider.blockSignals(True)       # Don't Treat the Playhead Moving as a Seek
            self.player_slider.setValue(int(pos / total * self.player_slider.maximum()) if total else 0)
            self.player_slider.blockSignals(False)
        self.player_time.setText(
            f"{self._format_time(pos / self.playback_rate)} / {self._format_time(total / self.playback_rate)}"
        )
        self.player_playhead.setPos(pos / self.playback_rate)

        # Audio callback hit the end of the file
        if self.is_playing and pos >= total:
            self.pause_playback()

    def delete_recording(self):
        if not self.playback_path:
            return
        name = os.path.basename(self.playback_path)
        reply = QMessageBox.question(
            self, "Delete Recording", f"Permanently delete {name}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        path = self.playback_path
        self._unload_recording()
        try:
            os.remove(path)
            self.log(f"Deleted {name}")
        except OSError as e:
            self.log(f"Could Not Delete {name}: {e}")
        self.refresh_recordings()

    @staticmethod
    def _add_crosshair(plot_widget):
        """Adds a dashed crosshair + floating coordinate label to a PlotWidget.
        Returns (vline, hline, label) so the caller can drive them from a
        mouse-moved signal."""
        pen = pg.mkPen(COLOR_DIM, width=1, style=Qt.PenStyle.DashLine)
        vline = pg.InfiniteLine(angle=90, movable=False, pen=pen)
        hline = pg.InfiniteLine(angle=0, movable=False, pen=pen)
        vline.setVisible(False)
        hline.setVisible(False)
        plot_widget.addItem(vline, ignoreBounds=True)
        plot_widget.addItem(hline, ignoreBounds=True)

        label = pg.TextItem(color=COLOR_TEXT, anchor=(0, 1), fill=pg.mkBrush(28, 32, 43, 230))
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

    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.console.append(
            f'<span style="color:{COLOR_DIM}">{timestamp}</span>&nbsp;&nbsp;{html.escape(str(message))}'
        )

    def _set_status(self, text, connected):
        self.status_indicator.setText(f"●  {text}")
        self.status_indicator.setProperty("state", "connected" if connected else "")
        self.status_indicator.style().unpolish(self.status_indicator)
        self.status_indicator.style().polish(self.status_indicator)

    @staticmethod
    def _set_btn_state(button, state):
        """Sets the QSS 'state' property (go/stop/accent) and forces a
        style repolish so QPushButton[state=...] rules take effect."""
        button.setProperty("state", state)
        button.style().unpolish(button)
        button.style().polish(button)

    """
    --------------------------------------------------------------------------------------------------
    Connection Logic
    --------------------------------------------------------------------------------------------------
    """

    def toggle_connection(self):
        if not self.is_receiving:
            port_value = self.port_entry.text()

            try:
                self.serial_connection = serial.Serial(port_value, self.baud_rate, timeout=0.1,
                                                       write_timeout=TX_WRITE_TIMEOUT)
                self.serial_connection.reset_input_buffer()
                self.serial_connection.reset_output_buffer()
                self.log(f"Connected to UART: {port_value} @ {self.baud_rate:,} Baud")

                # Sync the MUX to the Settings tab so hardware and UI agree from the start
                self.send_mux_command(self.mux_rx_channel, MUX_RX_MARKER)
                self.send_mux_command(self.mux_tx_channel, MUX_TX_MARKER)

                self.hw_sample_rate = None
                self._rx_samples = 0
                self.uart_leftover = b''
                self.is_receiving = True
                self.thread = threading.Thread(target=self.data_listener_worker,
                                               args=(self.serial_connection,), daemon=True)
                self.thread.start()

                self.connect_button.setText("Disconnect")
                self._set_btn_state(self.connect_button, "stop")
                self.connected_port = port_value
                self._update_action_buttons()   # Also Sets the Connected Status
                self.port_entry.setEnabled(False)
                self.scan_button.setEnabled(False)

            except Exception as e:
                # The port may have opened before the failure; close it or the next attempt gets "Access denied"
                if self.serial_connection is not None:
                    try:
                        self.serial_connection.close()
                    except Exception:
                        pass
                    self.serial_connection = None
                self.is_receiving = False
                QMessageBox.critical(self, "Connection Error", str(e))
                self.log(f"Connection Failed: {str(e)}")

        else:
            self.cleanup_connection()

    def _on_connection_lost(self, thread):
        # Ignore a late report from a listener that belongs to an earlier connection
        if thread is self.thread:
            self.cleanup_connection()

    def cleanup_connection(self):
        if self.serial_connection is None:
            return                      # Already Disconnected (or Never Connected)

        # Stopping Transmit First so the TX Thread Is Done With the Port Before It Closes.
        # Microphone recording does not depend on the serial link, so it keeps running.
        if self.is_transmitting:
            self.toggle_transmit()
        if self.is_recording_uart:
            self.toggle_uart_record()

        # Stopping Listener Loop and Waiting for It, so It Isn't Mid-read When the Port Closes
        self.is_receiving = False
        if self.thread is not None and self.thread is not threading.current_thread():
            self.thread.join(timeout=1.0)
        self.thread = None

        # Shutting Down Hardware Connections
        try:
            if self.serial_connection:
                self.serial_connection.close()
        except Exception as e:
            self.log(f"Cleanup Error: {e}")

        self.serial_connection = None

        self.connect_button.setText("Connect")
        self._set_btn_state(self.connect_button, "go")
        self._update_action_buttons()
        self.record_uart_button.setText("Record Hardware Audio")
        self._set_btn_state(self.record_uart_button, "accent")
        self.port_entry.setEnabled(True)
        self.scan_button.setEnabled(True)
        self._set_status("Disconnected", connected=False)
        self.battery_low = None
        self.log("Disconnected and Cleaned Up Resources")

    """
    --------------------------------------------------------------------------------------------------
    Recording Logic
    --------------------------------------------------------------------------------------------------
    """

    def update_battery_state(self, low_power):
        if low_power == self.battery_low:
            return
        self.battery_low = low_power
        self.log("Battery: Low Power" if low_power else "Battery: Normal")

    # Hardware Recording, Microphone Recording and Transmitting Are Mutually Exclusive: Whichever Is Running
    # Locks Out the Others, and a Disabled Button's Tooltip Says Why. Also Owns the Mic Button's Label,
    # Since It Depends on the Arm Switch
    def _update_action_buttons(self):
        connected = self.serial_connection is not None
        if not connected:
            self.tx_armed = False               # Losing the Link Always Disarms
        if self.is_recording_uart:
            active = "Recording Hardware"
        elif self.is_transmitting:
            active = "Transmitting"
        elif self.is_recording_mic:
            active = "Recording Microphone"
        else:
            active = None

        def update(button, is_running, needs_connection, idle_tip):
            if is_running:
                button.setEnabled(True)
                button.setToolTip("Click to stop")
            elif needs_connection and not connected:
                button.setEnabled(False)
                button.setToolTip("Connect to the ESP32 first")
            elif active is not None:
                button.setEnabled(False)
                button.setToolTip(f"Unavailable while {active.lower()}. Stop it first.")
            else:
                button.setEnabled(True)
                button.setToolTip(idle_tip)

        update(self.record_uart_button, self.is_recording_uart, True, "Capture samples streamed from the ESP32")
        if self.tx_armed:
            update(self.microphone_button, self.is_transmitting, True,
                   "TX armed: stream microphone audio to the ESP32 DAC")
        else:
            update(self.microphone_button, self.is_recording_mic, False,
                   "Local microphone test: capture audio from the default input device. Arm TX to transmit instead.")

        if self.is_transmitting:
            label, state = "Stop Transmitting", "stop"
        elif self.is_recording_mic:
            label, state = "Stop Microphone Recording", "stop"
        elif self.tx_armed:
            label, state = "Start Transmitting", "go"
        else:
            label, state = "Record Microphone", "accent"
        self.microphone_button.setText(label)
        self._set_btn_state(self.microphone_button, state)

        # The Mode Can't Change Mid-activity, Only While Everything Is Idle
        self.arm_tx_button.setText("TX ARMED" if self.tx_armed else "Arm TX")
        self._set_btn_state(self.arm_tx_button, "stop" if self.tx_armed else "")
        self.arm_tx_button.setEnabled(connected and active is None)
        if not connected:
            self.arm_tx_button.setToolTip("Connect to the ESP32 first")
        elif active is not None:
            self.arm_tx_button.setToolTip(f"Can't change while {active.lower()}")
        elif self.tx_armed:
            self.arm_tx_button.setToolTip("Click to disarm: the mic button goes back to recording locally")
        else:
            self.arm_tx_button.setToolTip("Arm so the mic button transmits to the ESP32. Disarms after each transmission.")

        if connected:
            mode = active or ("TX Armed" if self.tx_armed else None)
            self._set_status(f"Connected  ·  {self.connected_port}" + (f"  ·  {mode}" if mode else ""),
                             connected=True)

    def toggle_arm_tx(self):
        self.tx_armed = not self.tx_armed
        self.log("TX Armed" if self.tx_armed else "TX Disarmed")
        self._update_action_buttons()

    # The Mic Button Records Locally When Disarmed and Transmits When Armed
    def toggle_mic_action(self):
        if self.is_transmitting or (self.tx_armed and not self.is_recording_mic):
            self.toggle_transmit()
        else:
            self.toggle_microphone()

    def toggle_uart_record(self):
        if not self.is_recording_uart:
            self.audio_frames_uart = array('H')
            self.is_recording_uart = True
            self.record_uart_button.setText("Stop Hardware Recording")
            self._set_btn_state(self.record_uart_button, "stop")
            self.log("Started Hardware Audio Recording")

        else:
            self.is_recording_uart = False
            with self.plot_lock:
                frames_snapshot = [self.audio_frames_uart.tobytes()]
            self.record_uart_button.setText("Record Hardware Audio")
            self._set_btn_state(self.record_uart_button, "accent")
            self.save_to_wav(frames_snapshot, "hardware_recording")
        self._update_action_buttons()

    def data_listener_worker(self, port):
        last_check = time.monotonic()
        baseline_time = None            # Start of the averaging window (after warm-up)
        baseline_count = 0
        while self.is_receiving:
            try:
                if port.in_waiting >= BYTES_PER_SAMPLE:
                    raw_bytes = self.uart_leftover + port.read(port.in_waiting)
                    self.uart_leftover = self.parse_uart_frames(raw_bytes)
                else:
                    time.sleep(0.001)   # avoid spinning at 100% CPU while idle

                # The UART link cannot always sustain SAMPLE_RATE, so measure the real rate
                # and use it for the frequency axis, SNR and WAV header instead of assuming it.
                # The first interval is discarded (it includes start-up time before data flows),
                # then the rate is averaged over the whole connection so it keeps getting more precise.
                now = time.monotonic()
                if now - last_check >= RATE_MEASURE_INTERVAL:
                    last_check = now
                    if baseline_time is None:
                        if self._rx_samples > 0:
                            baseline_time, baseline_count = now, self._rx_samples
                    else:
                        measured = (self._rx_samples - baseline_count) / (now - baseline_time)
                        first_measurement = self.hw_sample_rate is None
                        self.hw_sample_rate = measured
                        if first_measurement:
                            self.log_signal.emit(f"Measured Hardware Sample Rate: {measured:,.0f} samples/s")
                            if measured < 0.95 * SAMPLE_RATE:
                                baud = port.baudrate
                                self.log_signal.emit(
                                    f"Warning: Below the {SAMPLE_RATE:,} Hz Target. UART at {baud:,} Baud "
                                    f"Carries at Most {baud // (10 * UART_FRAME_SIZE):,} samples/s."
                                )

            except Exception as e:
                if not self.is_receiving:
                    break               # User Disconnected; the Port Was Closed Under Us
                self.log_signal.emit(f"Connection Lost: {e}")
                self.log_signal.emit("Hardware Disconnected. Replug and Reconnect to Resume.")
                self.connection_lost_signal.emit(threading.current_thread())
                break

    # Function Scans for Sync Markers and Processes Audio Frames and Battery Packets.
    # Returns the unparsed tail (a possibly incomplete packet) to prepend to the next read.
    def parse_uart_frames(self, raw_bytes):
        i = 0
        n = len(raw_bytes)
        while i + 1 < n:
            if raw_bytes[i:i + len(UART_SYNC_BYTES)] == UART_SYNC_BYTES:
                if i + UART_FRAME_SIZE > n:
                    break               # Frame Split Across Reads
                sample_bytes = raw_bytes[i + len(UART_SYNC_BYTES):i + UART_FRAME_SIZE]
                self.process_sample(sample_bytes)
                self._rx_samples += 1
                i += UART_FRAME_SIZE
            elif (raw_bytes[i + 1] == BATTERY_MARKER
                  and raw_bytes[i] in (BATTERY_STATUS_NORMAL, BATTERY_STATUS_LOW)):
                # [Status, 0xCC]. A 12-bit sample's high byte is at most 0x0F, so 0xCC can't follow
                # a 0x00/0x01 inside an in-sync audio frame
                self.battery_signal.emit(raw_bytes[i] == BATTERY_STATUS_LOW)
                i += BATTERY_PACKET_SIZE
            else:
                i += 1
        return raw_bytes[i:]

    def process_sample(self, raw_bytes):
        if len(raw_bytes) == BYTES_PER_SAMPLE:
            sample = int.from_bytes(raw_bytes, byteorder='little', signed=False) & ADC_MASK
            if self.is_recording_uart:
                with self.plot_lock:
                    # Same 12-bit -> 16-bit scaling as the saved WAV, so both sources share units
                    self.plot_buffer[self.buffer_idx] = (sample - ADC_MIDPOINT) << BIT_SHIFT_16_TO_12
                    self.buffer_idx = (self.buffer_idx + 1) % FFT_SIZE
                    self.audio_frames_uart.append(sample)

    # The Mic Stream Is Shared by Microphone Recording and Transmitting; Only One Owns It at a Time
    def _open_mic_stream(self):
        # Try/Exception to Handle Microphone Access Errors Like Disabled Microphone or Used by Another Application
        try:
            self.mic_stream = sd.InputStream(samplerate=SAMPLE_RATE,
                                            channels=CHANNELS,
                                            dtype=DTYPE,
                                            blocksize=FIRMWARE_MAX_PACKET_SAMPLES,   # 10 ms Blocks = One TX Packet Each
                                            callback=self.mic_callback)
            self.mic_stream.start()
            return True
        except Exception as e:
            self.log(f"Microphone Error: {e}")
            self.mic_stream = None
            return False

    def _close_mic_stream(self):
        if self.mic_stream is not None:
            self.mic_stream.stop()
            self.mic_stream.close()
            self.mic_stream = None

    def toggle_microphone(self):
        if not self.is_recording_mic:
            self.audio_frames_mic = []
            if not self._open_mic_stream():
                return
            self.is_recording_mic = True
        else:
            self.is_recording_mic = False
            self._close_mic_stream()
            self.save_to_wav(self.audio_frames_mic, "microphone_recording")
        self._update_action_buttons()

    def mic_callback(self, indata, frames, time_info, status):
        # runs on the sounddevice audio callback thread. Only touches
        # numpy buffers guarded by self.plot_lock -- no Qt widget access.
        samples = indata.flatten()
        if self.is_recording_mic:
            self.audio_frames_mic.append(indata.tobytes())

        # Plot whatever the mic is feeding: a local recording or the audio being transmitted
        if self.is_recording_mic or self.is_transmitting:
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
            # Never write to the port here: a blocking write would stall the audio thread
            tx_queue = self.tx_queue
            if tx_queue is not None:
                try:
                    tx_queue.put_nowait(samples)
                except queue.Full:
                    self.tx_dropped_blocks += 1      # Link Can't Keep Up; Drop Rather Than Build Latency

    """
    --------------------------------------------------------------------------------------------------
    Transmit Logic
    --------------------------------------------------------------------------------------------------
    """

    def toggle_transmit(self):
        if not self.is_transmitting:
            if not self.serial_connection:
                return

            # Fresh Queue and Stop Event per Session so a Previous Session's Leftovers Never Leak In
            self.tx_queue = queue.Queue(maxsize=TX_QUEUE_MAX_BLOCKS)
            self.tx_stop_event = threading.Event()
            self.tx_dropped_blocks = 0

            # Transmit Owns the Mic: Open It Here so the User Doesn't Have to Start a Mic Recording First
            if not self._open_mic_stream():
                self.tx_queue = None
                return

            self.tx_thread = threading.Thread(target=self.tx_worker,
                                              args=(self.serial_connection, self.tx_queue, self.tx_stop_event),
                                              daemon=True)
            self.is_transmitting = True
            self.tx_thread.start()
            self.log("Started Transmitting")

            # TX Needs SAMPLE_RATE x 2 Bytes/s Plus Packet Headers; 8N1 UART Moves Baud / 10 Bytes/s
            required = SAMPLE_RATE * (BYTES_PER_SAMPLE + TX_PACKET_HEADER_SIZE / FIRMWARE_MAX_PACKET_SAMPLES)
            capacity = self.serial_connection.baudrate / 10
            if capacity < required:
                self.log(
                    f"Warning: TX Needs {required:,.0f} B/s but {self.serial_connection.baudrate:,} Baud "
                    f"Carries {capacity:,.0f} B/s. Audio Will Drop Unless the Link Is Native USB."
                )
        else:
            self.is_transmitting = False
            self._close_mic_stream()            # Stop Feeding the Queue Before the TX Thread Exits
            self.tx_stop_event.set()
            if self.tx_thread is not None:
                self.tx_thread.join(timeout=TX_WRITE_TIMEOUT + 0.5)
            self.tx_thread = None
            self.tx_queue = None
            dropped = self.tx_dropped_blocks
            self.log(f"Stopped Transmitting ({dropped} Blocks Dropped, Link Too Slow)" if dropped
                     else "Stopped Transmitting")
            self.tx_armed = False               # Every Transmission Needs a Fresh Arm
            self.log("TX Disarmed")

        self._update_action_buttons()

    def _on_tx_stopped(self, thread):
        # TX thread hit a write error and exited; reset the UI if that session is still the active one
        if self.is_transmitting and thread is self.tx_thread:
            self.toggle_transmit()

    def tx_worker(self, port, tx_queue, stop_event):
        # Runs on its own thread so a slow or stalled serial write never blocks the audio callback.
        # Only talks to the GUI through signals.
        while not stop_event.is_set():
            try:
                samples = tx_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            # int16 (signed, centered on 0) -> 12-bit unsigned DAC codes (centered on 2048)
            # Arithmetic shift keeps the sign, so -32768 -> 0 and +32767 -> 4095 after the offset
            # Apply gain in float, clip to int16 range, then convert to 12-bit unsigned DAC codes
            samples_gained = samples.astype(np.float32) * self.tx_gain
            samples_i16 = np.clip(samples_gained, INT16_MIN, INT16_MAX).astype(np.int32)
            samples_12bit = (samples_i16 >> BIT_SHIFT_16_TO_12) + DAC_MIDPOINT
            samples_dac = np.clip(samples_12bit, 0, DAC_MAX_CODE).astype('<u2')

            try:
                for start in range(0, len(samples_dac), FIRMWARE_MAX_PACKET_SAMPLES):
                    chunk = samples_dac[start:start + FIRMWARE_MAX_PACKET_SAMPLES]
                    packet = FIRMWARE_SYNC_BYTES + struct.pack('<H', len(chunk)) + chunk.tobytes()
                    with self.serial_write_lock:
                        port.write(packet)
            except serial.SerialTimeoutException:
                self.log_signal.emit(f"TX Write Timed Out After {TX_WRITE_TIMEOUT}s. Is the ESP32 Reading? Transmit Stopped.")
                self.tx_stopped_signal.emit(threading.current_thread())
                return
            except Exception as e:
                if not stop_event.is_set():     # Errors After a Requested Stop Are Just the Port Closing
                    self.log_signal.emit(f"UART Transmission Error: {e}. Transmit Stopped.")
                    self.tx_stopped_signal.emit(threading.current_thread())
                return

    """
    --------------------------------------------------------------------------------------------------
    SNR and File Saving Logic
    --------------------------------------------------------------------------------------------------
    """

    def _hardware_sample_rate(self):
        """Measured UART sample rate, falling back to the nominal rate before the first measurement."""
        return self.hw_sample_rate if self.hw_sample_rate else SAMPLE_RATE

    def _set_plot_sample_rate(self, sample_rate):
        """Rebuilds the time/frequency axes for the given sample rate."""
        self.plot_sample_rate = sample_rate
        self.time_x_axis = np.arange(FFT_SIZE) / sample_rate
        self.freq_x_axis = np.linspace(0, sample_rate / 2, FFT_SIZE // 2 + 1)
        self.time_plot.setXRange(0, FFT_SIZE / sample_rate, padding=0)
        self.freq_plot.setXRange(0, sample_rate / 2, padding=0)

    def calculate_snr(self, frames, source='int16', sample_rate=SAMPLE_RATE):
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
        sample_rate = round(self._hardware_sample_rate()) if source == 'fpga' else SAMPLE_RATE
        snr_value = self.calculate_snr(frames, source=source, sample_rate=sample_rate)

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
                wf.setframerate(sample_rate)
                wf.writeframes(audio_bytes)

            self.log(f"Saved to {filename} ({sample_rate:,} Hz)")
            self.refresh_recordings(select_path=filename)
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

    def _clear_snr_tile(self):
        self.snr_history.clear()
        self.snr_value.setText("—")
        if self.snr_color is not None:
            self.snr_value.setStyleSheet("")
            self.snr_color = None

    def update_plots(self):
        is_active = self.is_recording_uart or self.is_recording_mic or self.is_transmitting

        if is_active:
            # Hardware samples arrive at the measured UART rate, not the nominal SAMPLE_RATE
            sample_rate = self._hardware_sample_rate() if self.is_recording_uart else SAMPLE_RATE
            if abs(sample_rate - self.plot_sample_rate) > 0.005 * self.plot_sample_rate:
                self._set_plot_sample_rate(sample_rate)

            with self.plot_lock:
                buffer_copy = np.roll(self.plot_buffer, -self.buffer_idx)

            buffer_copy = buffer_copy - np.mean(buffer_copy)
            fft_linear = np.abs(np.fft.rfft(buffer_copy * self.hanning_window))
            # Normalize to sine amplitude in counts so a tone of amplitude A reads 20*log10(A) dB
            # (Hann coherent gain = sum(window) / 2)
            fft_amplitude = 2 * fft_linear / np.sum(self.hanning_window)
            fft_result = 20 * np.log10(fft_amplitude + 1e-12)

            # Antialiased painting cost scales with the length of line drawn, and a high-frequency
            # trace is mostly full-height vertical strokes, so drop AA once the trace gets busy
            crossings = np.count_nonzero(np.diff(np.signbit(buffer_copy)))
            self.line_time.opts['antialias'] = bool(crossings <= TIME_AA_MAX_CROSSINGS)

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

                    color = COLOR_GOOD if smoothed_snr > 30 else COLOR_WARN if smoothed_snr > 15 else COLOR_BAD
                    self.snr_value.setText(f"{smoothed_snr:.1f} dB")
                    # setStyleSheet forces a full re-polish, so only call it when the color changes
                    if color != self.snr_color:
                        self.snr_value.setStyleSheet(f"color: {color};")
                        self.snr_color = color
                else:
                    self._clear_snr_tile()      # No Noise Floor to Compare Against; Don't Show a Stale Value

                # Peak marker follows the dominant bin used for the SNR calc
                # Parabolic interpolation over the neighboring bins estimates the true peak
                # between bins (otherwise the readout is quantized to sample_rate / FFT_SIZE)
                offset = 0.0
                peak_mag = fft_result[peak_bin]
                if 0 < peak_bin < len(fft_result) - 1:
                    left, right = fft_result[peak_bin - 1], fft_result[peak_bin + 1]
                    curvature = left - 2 * peak_mag + right
                    if curvature < 0:
                        offset = 0.5 * (left - right) / curvature
                        peak_mag = peak_mag - 0.25 * (left - right) * offset
                peak_freq = (peak_bin + offset) * self.plot_sample_rate / FFT_SIZE
                self.peak_marker.setData([peak_freq], [peak_mag])
                self.peak_label.setText(f"{peak_freq:,.0f} Hz")
                # Put the label below the marker when the peak is near the top so it isn't clipped
                self.peak_label.setAnchor((0.5, -0.4) if peak_mag > self.db_ceiling - 30 else (0.5, 1.4))
                self.peak_label.setPos(peak_freq, peak_mag)
                self.peak_marker.setVisible(True)
                self.peak_label.setVisible(True)
                self.peak_freq_value.setText(f"{peak_freq:,.0f} Hz")
                self.peak_mag_value.setText(f"{peak_mag:.1f} dB")

            self.source_value.setText("Hardware" if self.is_recording_uart
                                      else "Transmit (Mic)" if self.is_transmitting else "Microphone")
            self.active_plotting = True

        elif self.active_plotting:
            # Resetting Plots to Default State When Not Active
            self.plot_buffer.fill(0)
            self.buffer_idx = 0
            if self.plot_sample_rate != SAMPLE_RATE:
                self._set_plot_sample_rate(SAMPLE_RATE)
            self.line_time.setData(self.time_x_axis, self.plot_buffer)
            self.line_freq.setData(self.freq_x_axis, np.full(FFT_SIZE // 2 + 1, self.db_floor, dtype=float))
            self._clear_snr_tile()
            self.peak_freq_value.setText("—")
            self.peak_mag_value.setText("—")
            self.source_value.setText("Idle")

            self.peak_marker.setVisible(False)
            self.peak_label.setVisible(False)

            self.active_plotting = False

        if not self.closing:
            QTimer.singleShot(PLOT_INTERVAL_MS, self.update_plots)

    def closeEvent(self, event):
        self.closing = True
        self.stop_playback()
        self.cleanup_connection()
        if self.is_recording_mic:
            self.toggle_microphone()            # Saves the In-Progress Mic Recording
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")                      # consistent QSS rendering across Windows themes
    app.setFont(QFont("Segoe UI", 10))
    window = ArtyRadioUI()
    window.show()
    sys.exit(app.exec())