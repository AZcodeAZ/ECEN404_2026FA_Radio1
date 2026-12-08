import sys
import serial
from serial.tools import list_ports

import struct

import threading
from array import array
from collections import deque
import queue
import time
from datetime import datetime
import os
import wave
import html
import traceback

import sounddevice as sd

import numpy as np
from scipy.signal import butter, iirnotch, sosfilt, sosfilt_zi, tf2sos

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QPushButton, QLineEdit, QTextEdit, QFrame,
    QMessageBox, QSizePolicy, QListWidget, QListWidgetItem, QSlider,
    QSpinBox, QDoubleSpinBox, QStyle, QStyleOptionSlider, QComboBox, QScrollArea,
    QInputDialog
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QPixmap, QPainter

# FFT and Spectral Visualization Imports
import pyqtgraph as pg

# ------------------------------------------------------------------------------------------------
# Color Palette (single source of truth for QSS and pyqtgraph)
# ------------------------------------------------------------------------------------------------
THEMES = {
    'dark': {
        'COLOR_BG': '#1b1f28',              # Window background
        'COLOR_SURFACE': '#242935',         # Cards / plot backgrounds
        'COLOR_SURFACE_ALT': '#2d3341',     # Inputs, secondary buttons
        'COLOR_BORDER': '#3a4152',
        'COLOR_TEXT': '#e6e9ef',
        'COLOR_TEXT_STRONG': '#ffffff',     # Header title, selected tab / list item
        'COLOR_MUTED': '#9aa3b6',
        'COLOR_DIM': '#6e778a',
        'COLOR_ACCENT': '#4f8cff',
        'COLOR_GOOD': '#34d399',
        'COLOR_WARN': '#fbbf24',
        'COLOR_BAD': '#f87171',
        'COLOR_TRACE_TIME': '#22d3ee',
        'COLOR_TRACE_FREQ': '#a78bfa',
        'COLOR_HOVER': '#363d4d',           # Button hover / pressed
        'COLOR_HOVER_BORDER': '#464e62',
        'COLOR_PRESSED': '#262b37',
        'COLOR_CONSOLE_TEXT': '#c9d1e0',
        'COLOR_SLIDER_HANDLE': '#ffffff',
        'COLOR_SCROLL': '#434a5c',
        'COLOR_SCROLL_HOVER': '#545c70',
        'COLOR_LABEL_FILL': (28, 32, 43, 230),  # Crosshair readout background (RGBA)
    },
    'light': {
        'COLOR_BG': '#f3f5f9',
        'COLOR_SURFACE': '#ffffff',
        'COLOR_SURFACE_ALT': '#eef1f6',
        'COLOR_BORDER': '#d5dae3',
        'COLOR_TEXT': '#1f2533',
        'COLOR_TEXT_STRONG': '#0f1420',
        'COLOR_MUTED': '#5b6478',
        'COLOR_DIM': '#8a93a6',
        'COLOR_ACCENT': '#4f8cff',
        'COLOR_GOOD': '#059669',
        'COLOR_WARN': '#d97706',
        'COLOR_BAD': '#dc2626',
        'COLOR_TRACE_TIME': '#0891b2',
        'COLOR_TRACE_FREQ': '#7c3aed',
        'COLOR_HOVER': '#e3e7ef',
        'COLOR_HOVER_BORDER': '#c3c9d5',
        'COLOR_PRESSED': '#d8dde7',
        'COLOR_CONSOLE_TEXT': '#2b3242',
        'COLOR_SLIDER_HANDLE': '#4f8cff',
        'COLOR_SCROLL': '#c3c9d5',
        'COLOR_SCROLL_HOVER': '#a9b0bf',
        'COLOR_LABEL_FILL': (255, 255, 255, 230),
    },
}
DEFAULT_THEME = 'dark'


def set_palette(theme):
    """Rebinds the module's COLOR_* names to a theme. Code reads them at use time, so a switch
    only needs the stylesheet and the pyqtgraph items (which copy colors when set) re-applied."""
    global COLOR_BG, COLOR_SURFACE, COLOR_SURFACE_ALT, COLOR_BORDER, COLOR_TEXT, COLOR_TEXT_STRONG
    global COLOR_MUTED, COLOR_DIM, COLOR_ACCENT, COLOR_GOOD, COLOR_WARN, COLOR_BAD
    global COLOR_TRACE_TIME, COLOR_TRACE_FREQ, COLOR_TRACE_TX, COLOR_TRACE_RX
    global COLOR_HOVER, COLOR_HOVER_BORDER, COLOR_PRESSED, COLOR_CONSOLE_TEXT
    global COLOR_SLIDER_HANDLE, COLOR_SCROLL, COLOR_SCROLL_HOVER, COLOR_LABEL_FILL
    p = THEMES[theme]
    COLOR_BG, COLOR_SURFACE, COLOR_SURFACE_ALT = p['COLOR_BG'], p['COLOR_SURFACE'], p['COLOR_SURFACE_ALT']
    COLOR_BORDER, COLOR_TEXT, COLOR_TEXT_STRONG = p['COLOR_BORDER'], p['COLOR_TEXT'], p['COLOR_TEXT_STRONG']
    COLOR_MUTED, COLOR_DIM, COLOR_ACCENT = p['COLOR_MUTED'], p['COLOR_DIM'], p['COLOR_ACCENT']
    COLOR_GOOD, COLOR_WARN, COLOR_BAD = p['COLOR_GOOD'], p['COLOR_WARN'], p['COLOR_BAD']
    COLOR_TRACE_TIME, COLOR_TRACE_FREQ = p['COLOR_TRACE_TIME'], p['COLOR_TRACE_FREQ']
    COLOR_TRACE_TX = COLOR_TRACE_TIME   # TX Panel Traces (Time and Spectrum)
    COLOR_TRACE_RX = COLOR_TRACE_FREQ   # RX Panel Traces (Time and Spectrum)
    COLOR_HOVER, COLOR_HOVER_BORDER, COLOR_PRESSED = p['COLOR_HOVER'], p['COLOR_HOVER_BORDER'], p['COLOR_PRESSED']
    COLOR_CONSOLE_TEXT, COLOR_SLIDER_HANDLE = p['COLOR_CONSOLE_TEXT'], p['COLOR_SLIDER_HANDLE']
    COLOR_SCROLL, COLOR_SCROLL_HOVER, COLOR_LABEL_FILL = p['COLOR_SCROLL'], p['COLOR_SCROLL_HOVER'], p['COLOR_LABEL_FILL']


set_palette(DEFAULT_THEME)

pg.setConfigOptions(antialias=True)  # smoother traces; polish over raw throughput
pg.setConfigOption('background', COLOR_SURFACE)
pg.setConfigOption('foreground', COLOR_MUTED)

AXIS_LABEL_STYLE = {'color': COLOR_MUTED, 'font-size': '9pt'}

# ------------------------------------------------------------------------------------------------
# Global Stylesheet (card-based theme, built from the current palette)
# ------------------------------------------------------------------------------------------------
def build_stylesheet():
    return f"""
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
QLabel#HeaderTitle {{ font-size: 15pt; font-weight: 600; color: {COLOR_TEXT_STRONG}; }}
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
QTabBar::tab:selected {{ background-color: {COLOR_SURFACE_ALT}; color: {COLOR_TEXT_STRONG}; }}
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
    color: {COLOR_CONSOLE_TEXT};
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
QPushButton:hover {{ background-color: {COLOR_HOVER}; border-color: {COLOR_HOVER_BORDER}; }}
QPushButton:pressed {{ background-color: {COLOR_PRESSED}; }}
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
QLabel#StatusPill[state="bad"] {{
    background-color: rgba(248, 113, 113, 0.12);
    border: 1px solid rgba(248, 113, 113, 0.40);
    color: {COLOR_BAD};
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
QListWidget::item:selected {{ background-color: rgba(79, 140, 255, 0.18); color: {COLOR_TEXT_STRONG}; }}
QListWidget::item:hover:!selected {{ background-color: {COLOR_SURFACE_ALT}; }}
QListWidget::item:disabled {{ color: {COLOR_DIM}; }}

QLabel#PlayerTitle {{ font-size: 11pt; font-weight: 600; color: {COLOR_TEXT}; }}
QLabel#PlayerTime {{ font-family: 'Cascadia Code', 'Consolas', monospace; color: {COLOR_MUTED}; font-size: 9pt; }}

QSlider::groove:horizontal {{ height: 4px; background: {COLOR_BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {COLOR_ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: {COLOR_SLIDER_HANDLE};
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}}
QSlider::handle:horizontal:disabled {{ background: {COLOR_DIM}; }}

/* ---------- Scrollbars ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {COLOR_SCROLL}; border-radius: 3px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {COLOR_SCROLL_HOVER}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
"""

# Config Settings
DEFAULT_PORT = 'COM10'                                      # COM Port from Windows Device Manager
ESP32_USB_VIDS = (0x303A, 0x10C4, 0x1A86)                   # USB Vendor IDs Scan Prefers: Espressif Native USB, CP210x and CH340 USB-UART Bridges
BAUD_RATE = 921600                                          # UART Speed
SAMPLE_RATE = 48000                                         # Audio Sample Rate
BYTES_PER_SAMPLE = 2                                        # 16-bit Audio
FFT_SIZE = 8192                                             # Number of Samples for FFT (~6 Hz Bins at 48 kHz, so Low Frequencies Resolve)
TIME_PLOT_SAMPLES = 1024                                    # Newest Samples Shown on the Time Plot (~21 ms at 48 kHz)
FREQ_PLOT_MIN_HZ = 10                                       # Left Edge of the Log Frequency Axis
FREQ_PLOT_TICKS_HZ = (10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000)  # Labeled Frequency Axis Ticks
PLOT_INTERVAL_MS = 50                                       # Plot Refresh Rate
RECORDING_DIRECTORY = os.path.join(                         # Saves Audio into Separate Folder Next to the Script (or .exe),
    os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__)),
    "recordings")                                           # Wherever the App Is Launched From
CHANNELS = 1                                                # Mono Audio
DTYPE = 'int16'                                             # 16-bit PCM
ADC_MIDPOINT = 2048                                         # 12-bit ADC Midpoint Value (for SNR calculation)
BIT_SHIFT_16_TO_12 = 4                                      # Shift Right by 4 to Convert 16-bit to 12-bit (for SNR calculation)
ADC_MASK = 0xFFF                                            # Keeps Lowest 12 bits of the Raw UART Sample
INT16_MIN = -32768                                          # Lower Bound of INT16
INT16_MAX = 32767                                           # Upper Bound of INT16
UART_SYNC_BYTES = b'\xAA\xBB'                               # Sync Bytes for UART Transmission
# RX Packet (ESP32 -> PC): 0xAA 0xBB | Count (uint16 LE) | Count x Sample (uint16 LE, 12-bit)
RX_PACKET_HEADER_SIZE = len(UART_SYNC_BYTES) + 2            # Sync Bytes + Sample Count
RX_PACKET_MAX_SAMPLES = 1024                                # Larger Counts Are Treated as a False Sync (Firmware Sends 128)
BATTERY_MARKER = 0xCC                                       # Battery Packet (ESP32 -> PC): [Status, 0xCC]
BATTERY_PACKET_SIZE = 2                                     # Status Byte + Marker Byte
BATTERY_STATUS_NORMAL = 0x00                                # Status Byte: Normal Power
BATTERY_STATUS_LOW = 0x01                                   # Status Byte: Low Power
FIRMWARE_RATE_PREFIX = b'[RATE]'                            # Firmware Diagnostic Text Line (ESP32 -> PC), Ends With '\n'
FIRMWARE_LINE_MAX = 128                                     # Longest Diagnostic Line; Longer Means It Was Truncated
# Hardware MUX Bypass: Sent Once on Connect so the Analog Filters Stay Out of the Path (Filtering Is Digital)
MUX_BYPASS_PACKET = bytes((0xE0, 0xE3,                      # RX MUX -> CH2 (Raw RX)
                           0xF0, 0xF2))                     # TX MUX -> CH1 (Raw TX)
# Digital filters (applied on the PC). The designs live in DIGITAL_FILTERS below; these tuples choose which
# ones each menu offers.
RX_FILTER_KEYS = ("raw", "hp_120", "hp_300", "lp_3400", "lp_5000", "lp_8000",
                  "bp_voice", "bp_wide", "notch_60", "notch_120", "notch_4915")
TX_FILTER_KEYS = ("raw", "hp_120", "hp_300", "lp_3400", "lp_5000", "bp_voice", "bp_wide")
RX_FILTER_DEFAULT = "raw"                                   # Default RX Filter (Raw = No Filter)
TX_FILTER_DEFAULT = "raw"                                   # Default TX Filter (Raw = No Filter)
FILTER_ORDER = 4                                            # Butterworth Order (Steepness of the Filter Edges)
ALWAYS_HIGHPASS_HZ = 300                                    # High-Pass Applied to RX and TX on Top of the Selected Filter
RAW_FILTER_KEY = "raw"                                      # Key of the Pass-Through Entry
BODE_PLOT_DIRECTORY = "bode_plots"                          # Bode Plot Images, One per Filter (rx_<key>.png, tx_<key>.png, e.g. rx_bp_voice.png)
BODE_PLOT_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.bmp')    # Image Types Searched For, in Order
BODE_PLOT_HEIGHT = 220                                      # Height of the Bode Plot Previews in the Settings Tab
FIRMWARE_SYNC_BYTES = b'\xAA\x55'                           # Sync Bytes for UART Transmission (from Firmware)
FIRMWARE_MAX_PACKET_SAMPLES = 480                           # CPP Firmware Max Packet Size (480 samples at 48kHz = 10ms)
DAC_MIDPOINT = 2048                                         # Midpoint for 12-bit DAC (0-4095)
DAC_MAX_CODE = 4095                                         # Maximum Code for 12-bit DAC
TX_GAIN = 1.00                                              # Induced Gain for TX Samples
RX_GAIN = 1.25                                              # Digital Gain Applied to Received Samples (Plot, Playback, WAV)
TX_QUEUE_MAX_BLOCKS = 20                                    # Mic Blocks Buffered for TX Before Dropping (20 x 10 ms = 200 ms Max Latency)
TX_WRITE_TIMEOUT = 0.5                                      # Seconds a Serial write() May Block Before Giving Up
TX_CLIP_DISPLAY_SECONDS = 0.5                               # Source Tile Shows "Clipping" Until This Long After the Last Clipped TX Block
NO_DATA_WARNING_SECONDS = 2.0                               # Warn When the ESP32 Sends No Samples for This Long While Connected
STANDARD_BAUD_RATES = (9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600,
                       1000000, 1500000, 2000000, 3000000, 4000000)  # Baud Spin Box Steps Through These
TIME_PLOT_AMPLITUDE = 25000                                 # Time Domain Plot Y-Axis Limit (+/-)
DB_FLOOR = -30                                              # Bottom of the Frequency Plot (dB re 1 count)
DB_CEILING = 100                                            # Top of the Frequency Plot (16-bit full scale = 90.3 dB)
PLAYBACK_FALLBACK_RATE = 48000                              # Resample Target if the Output Device Rejects a WAV's Rate
PLAYBACK_UI_INTERVAL_MS = 50                                # Player Progress Refresh Rate
RATE_MEASURE_INTERVAL = 0.5                                 # Seconds Between Hardware Sample Rate Measurements
RATE_WINDOW_INTERVALS = 4                                   # Rate Is Averaged Over the Last N Intervals (~2 s), Not the Whole Connection
TIME_AA_MAX_CROSSINGS = 30                                  # Zero Crossings per Frame Above Which the Time Trace Drops Antialiasing (~700 Hz at 48 kHz)
SNR_FRAME_SAMPLES = int(0.02 * SAMPLE_RATE)                 # Voice SNR Power Frame (20 ms): Short Enough to Land Inside Pauses
SNR_LIVE_FRAMES = 200                                       # Live Voice SNR Looks at the Last 200 Frames (4 s): Needs Both Speech and Pauses
SNR_MIN_FRAMES = 50                                         # At Least 1 s of Audio Before a Voice SNR Is Reported
SNR_NOISE_PERCENTILE = 10                                   # Quietest Frames (Pauses Between Words) Give the Noise Power
SNR_SPEECH_PERCENTILE = 95                                  # Loudest Frames Give the Speech Power
FULL_DUPLEX_DEFAULT = False                                 # Half Duplex Matches the Radio; Full Duplex Is for Loopback Demos
RX_MONITOR_DEFAULT = False                                  # Play Received Audio While Receiving; Off, as Speakers Feed Back Into the Mic
RX_MONITOR_MAX_LATENCY = 0.2                                # Seconds of RX Audio Queued for Playback Before the Oldest Is Dropped
STAT_COLUMN_WIDTH = 170                                     # Width of the Stat Tile Column Beside Each TX / RX Plot Pair
HANN_WINDOW = np.hanning(FFT_SIZE)                          # Pre-Computed Window for the Plotted Spectrum


def frame_powers(samples):
    """Power of each whole SNR_FRAME_SAMPLES frame, with each frame's own DC offset removed."""
    n = len(samples) // SNR_FRAME_SAMPLES * SNR_FRAME_SAMPLES
    return np.var(np.asarray(samples[:n], dtype=np.float64).reshape(-1, SNR_FRAME_SAMPLES), axis=1)


def snr_db(powers):
    """Voice SNR in dB from per-frame powers: the loud frames (speech) against the quiet ones (pauses).
    None if there is too little audio or the pauses are digital silence. Audio with no quiet/loud contrast
    (noise alone, nonstop sound, a steady tone) reads very low, since nothing stands above its floor.
    Shared by the live readout and the saved-WAV calculation."""
    if len(powers) < SNR_MIN_FRAMES:
        return None
    noise, speech = np.percentile(powers, (SNR_NOISE_PERCENTILE, SNR_SPEECH_PERCENTILE))
    if noise <= 0 or speech <= noise:
        return None
    # The speech frames also carry the noise underneath, so take it out before comparing
    return 10 * np.log10((speech - noise) / noise)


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


class BaudSpinBox(QSpinBox):
    """QSpinBox whose arrows step through standard baud rates; any rate can still be typed in."""

    def stepBy(self, steps):
        value = self.value()
        if steps > 0:
            self.setValue(next((r for r in STANDARD_BAUD_RATES if r > value), STANDARD_BAUD_RATES[-1]))
        else:
            self.setValue(next((r for r in reversed(STANDARD_BAUD_RATES) if r < value), STANDARD_BAUD_RATES[0]))


def resource_path(relative):
    """Resolves a bundled resource next to the script, or inside the PyInstaller bundle when frozen."""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def find_bode_plot(prefix, key):
    """Returns the Bode plot image path for a digital filter ('rx' or 'tx' prefix), or None if no image exists."""
    for ext in BODE_PLOT_EXTENSIONS:
        path = resource_path(os.path.join(BODE_PLOT_DIRECTORY, f"{prefix}_{key}{ext}"))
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


class PlotChannel:
    """One live signal path (TX or RX): its circular FFT buffer, stat tiles, time plot and spectrum.
    Worker threads push samples in under `lock`; the GUI thread draws them in refresh()."""

    def __init__(self, ui, title, color):
        self.ui = ui                    # Window: Shared Card/Plot Builders and the Display Settings
        self.buffer = np.zeros(FFT_SIZE)
        self.idx = 0
        self.full = False               # False Until a Full FFT Frame Has Arrived Since the Last Clear
        self.lock = threading.Lock()
        self.active = False             # True While a Source Feeds This Panel (Prevents Redundant Resets)
        self.snr_powers = deque(maxlen=SNR_LIVE_FRAMES)    # Frame Powers of the Last ~4 s, for the Voice SNR
        self.snr_partial = np.zeros(0)                      # Samples Waiting for a Whole SNR Frame
        self.snr_color = None           # Last Color Applied to the SNR Tile (avoids redundant restyles)
        self.source_state = None        # Last Source Pill State (avoids redundant restyles)
        self.sample_rate = SAMPLE_RATE
        # Pre-Computed X Axes (pyqtgraph setData wants x+y each update)
        self.time_x_axis = np.arange(TIME_PLOT_SAMPLES) / SAMPLE_RATE   # seconds, so pyqtgraph auto-formats ms/us
        # Bin 0 (DC) is left off: the frequency axis is logarithmic and log(0) is undefined
        self.freq_x_axis = np.linspace(0, SAMPLE_RATE / 2, FFT_SIZE // 2 + 1)[1:]
        self.card = self._build(title, color)

    def _build(self, title, color):
        ui = self.ui
        card, card_layout, header_row = ui._make_card(title)
        self.source_value = QLabel("●  Idle")
        self.source_value.setObjectName("StatusPill")
        header_row.addWidget(self.source_value)

        body = QHBoxLayout()
        body.setSpacing(12)
        card_layout.addLayout(body, stretch=1)

        # ---------------- Stat Tiles ----------------
        tiles = QVBoxLayout()
        tiles.setSpacing(8)
        snr_tile, self.snr_value = ui._make_stat_tile("SNR")
        peak_freq_tile, self.peak_freq_value = ui._make_stat_tile("Peak Frequency")
        peak_mag_tile, self.peak_mag_value = ui._make_stat_tile("Peak Magnitude")
        for tile in (snr_tile, peak_freq_tile, peak_mag_tile):
            tile.setFixedWidth(STAT_COLUMN_WIDTH)
            tiles.addWidget(tile)
        tiles.addStretch()
        body.addLayout(tiles)

        # ---------------- Time Domain Plot ----------------
        self.time_plot = pg.PlotWidget()
        ui._style_plot(self.time_plot)
        self.time_plot.setLabel('bottom', 'Time', units='s', **AXIS_LABEL_STYLE)
        self.time_plot.setLabel('left', 'Amplitude', **AXIS_LABEL_STYLE)
        self.time_plot.setXRange(0, TIME_PLOT_SAMPLES / SAMPLE_RATE, padding=0)
        # 1 px pen and no fill: at high frequencies the trace crosses zero hundreds of times per
        # frame, and a wider pen or a fill under the curve made each repaint ~30x slower.
        # Antialiasing is also toggled per frame in refresh for the same reason
        self.line_time = self.time_plot.plot(
            self.time_x_axis, self.buffer[-TIME_PLOT_SAMPLES:], skipFiniteCheck=True
        )
        time_crosshair = ui._add_crosshair(self.time_plot)
        self.time_mouse_proxy = pg.SignalProxy(
            self.time_plot.scene().sigMouseMoved, rateLimit=45,
            slot=lambda evt: ui._on_mouse_moved(evt, self.time_plot, time_crosshair, 'time')
        )
        body.addWidget(self.time_plot, stretch=2)

        # ---------------- Frequency Domain Plot ----------------
        self.freq_plot = pg.PlotWidget()
        ui._style_plot(self.freq_plot)
        self.freq_plot.setLabel('bottom', 'Frequency', units='Hz', **AXIS_LABEL_STYLE)
        self.freq_plot.setLabel('left', 'Magnitude (dB)', **AXIS_LABEL_STYLE)
        # Log axis so the bottom octaves (e.g. around the 120 Hz notch) get as much width as the top ones.
        # Set before the ranges, since switching log mode re-enables auto range. In log mode the ranges,
        # marker, labels and crosshair are in log10(Hz); only the trace is transformed by pyqtgraph
        self.freq_plot.setLogMode(x=True, y=False)
        # pyqtgraph's own log ticks crowd together ("0.050.060.07") and switch to kHz / 10^x labels,
        # so label fixed 1-2-5 steps in Hz instead, with unlabeled minor ticks for the grid
        freq_axis = self.freq_plot.getAxis('bottom')
        freq_axis.enableAutoSIPrefix(False)
        minor_ticks = [m * 10 ** d for d in range(1, 5) for m in range(1, 10) if m * 10 ** d not in FREQ_PLOT_TICKS_HZ]
        freq_axis.setTicks([
            [(np.log10(f), f"{f // 1000}k" if f >= 1000 else str(f)) for f in FREQ_PLOT_TICKS_HZ],
            [(np.log10(f), "") for f in minor_ticks],
        ])
        self.freq_plot.setXRange(np.log10(FREQ_PLOT_MIN_HZ), np.log10(SAMPLE_RATE / 2), padding=0)
        self.line_freq = self.freq_plot.plot(
            self.freq_x_axis, np.full(FFT_SIZE // 2, ui.db_floor, dtype=float),
            fillLevel=ui.db_floor, skipFiniteCheck=True
        )

        # Peak marker: highlights the dominant frequency bin
        self.peak_marker = pg.ScatterPlotItem(size=9, symbol='o')
        self.freq_plot.addItem(self.peak_marker)
        self.peak_label = pg.TextItem(anchor=(0.5, 1.4))
        self.peak_label.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        self.freq_plot.addItem(self.peak_label)

        freq_crosshair = ui._add_crosshair(self.freq_plot)
        self.freq_mouse_proxy = pg.SignalProxy(
            self.freq_plot.scene().sigMouseMoved, rateLimit=45,
            slot=lambda evt: ui._on_mouse_moved(evt, self.freq_plot, freq_crosshair, 'freq')
        )
        body.addWidget(self.freq_plot, stretch=3)

        self.apply_colors(color)
        self.apply_display_ranges()
        return card

    def apply_colors(self, color):
        """Colors the traces in `color` and the peak marker in the palette's warning color
        (called at build and again on a theme switch)."""
        fill = pg.mkColor(color)
        fill.setAlpha(30)
        self.line_time.setPen(pg.mkPen(color=color, width=1))
        self.line_freq.setPen(pg.mkPen(color=color, width=1))
        self.line_freq.setBrush(pg.mkBrush(fill))
        self.peak_marker.setPen(pg.mkPen(COLOR_WARN, width=1.5))
        self.peak_marker.setBrush(pg.mkBrush(COLOR_WARN))
        self.peak_label.setColor(COLOR_WARN)

    def apply_display_ranges(self):
        """Applies the Settings tab's time amplitude and spectrum floor/ceiling."""
        ui = self.ui
        self.time_plot.setYRange(-ui.time_plot_amplitude, ui.time_plot_amplitude, padding=0)
        self.freq_plot.setYRange(ui.db_floor, ui.db_ceiling, padding=0)
        self.line_freq.setFillLevel(ui.db_floor)

    def push(self, samples):
        """Writes a block of samples into the circular buffer (called from the audio and TX threads)."""
        with self.lock:
            # Voice SNR frames: carry the leftover samples over so frames span block edges
            pending = np.concatenate((self.snr_partial, samples))
            self.snr_powers.extend(frame_powers(pending))
            self.snr_partial = pending[len(pending) // SNR_FRAME_SAMPLES * SNR_FRAME_SAMPLES:]

            n = len(samples)
            if n >= FFT_SIZE:
                self.buffer[:] = samples[-FFT_SIZE:]
                self.idx = 0
                self.full = True
            else:
                end_idx = self.idx + n
                if end_idx < FFT_SIZE:
                    self.buffer[self.idx:end_idx] = samples
                else:
                    first_part = FFT_SIZE - self.idx
                    self.buffer[self.idx:] = samples[:first_part]
                    self.buffer[:n - first_part] = samples[first_part:]
                    self.full = True
                self.idx = end_idx % FFT_SIZE

    def clear(self):
        with self.lock:
            self.buffer.fill(0)
            self.idx = 0
            self.full = False
            self.snr_powers.clear()
            self.snr_partial = np.zeros(0)

    def clear_snr(self):
        self.snr_value.setText("—")
        if self.snr_color is not None:
            self.snr_value.setStyleSheet("")
            self.snr_color = None

    def _set_source(self, text, state):
        self.source_value.setText(f"●  {text}")
        if state != self.source_state:
            self.source_value.setProperty("state", state or "")
            self.source_value.style().unpolish(self.source_value)
            self.source_value.style().polish(self.source_value)
            self.source_state = state

    def _set_sample_rate(self, sample_rate):
        """Rebuilds the time/frequency axes for the given sample rate."""
        self.sample_rate = sample_rate
        self.time_x_axis = np.arange(TIME_PLOT_SAMPLES) / sample_rate
        self.freq_x_axis = np.linspace(0, sample_rate / 2, FFT_SIZE // 2 + 1)[1:]
        self.time_plot.setXRange(0, TIME_PLOT_SAMPLES / sample_rate, padding=0)
        self.freq_plot.setXRange(np.log10(FREQ_PLOT_MIN_HZ), np.log10(sample_rate / 2), padding=0)

    # Called as Soon as This Panel's Source Stops, so the Next Session Never Starts on Stale Data or Axes
    def reset(self):
        self.clear()
        if self.sample_rate != SAMPLE_RATE:
            self._set_sample_rate(SAMPLE_RATE)
        self.line_time.setData(self.time_x_axis, self.buffer[-TIME_PLOT_SAMPLES:])
        self.line_freq.setData(self.freq_x_axis, np.full(FFT_SIZE // 2, self.ui.db_floor, dtype=float))
        self.clear_snr()
        self.peak_freq_value.setText("—")
        self.peak_mag_value.setText("—")
        self._set_source("Idle", None)
        self.peak_marker.setVisible(False)
        self.peak_label.setVisible(False)
        self.active = False

    def refresh(self, sample_rate, source, source_state="connected"):
        """Draws the latest buffer. `source` names what feeds the panel, or None when nothing does."""
        if source is None:
            if self.active:
                self.reset()
            return

        if abs(sample_rate - self.sample_rate) > 0.005 * self.sample_rate:
            self._set_sample_rate(sample_rate)

        with self.lock:
            buffer_copy = np.roll(self.buffer, -self.idx)
            buffer_full = self.full
            snr_powers = np.array(self.snr_powers)

        buffer_copy = buffer_copy - np.mean(buffer_copy)
        fft_linear = np.abs(np.fft.rfft(buffer_copy * HANN_WINDOW))
        # Normalize to sine amplitude in counts so a tone of amplitude A reads 20*log10(A) dB
        # (Hann coherent gain = sum(window) / 2)
        fft_amplitude = 2 * fft_linear / np.sum(HANN_WINDOW)
        fft_result = 20 * np.log10(fft_amplitude + 1e-12)

        # Antialiased painting cost scales with the length of line drawn, and a high-frequency
        # trace is mostly full-height vertical strokes, so drop AA once the trace gets busy
        time_samples = buffer_copy[-TIME_PLOT_SAMPLES:]
        crossings = np.count_nonzero(np.diff(np.signbit(time_samples)))
        self.line_time.opts['antialias'] = bool(crossings <= TIME_AA_MAX_CROSSINGS)

        self.line_time.setData(self.time_x_axis, time_samples)
        self.line_freq.setData(self.freq_x_axis, fft_result[1:])   # DC bin dropped for the log axis

        # Live Voice SNR Over the Last ~4 s (Already Smoothed by Its Window, so No History Averaging)
        live_snr = snr_db(snr_powers)
        if live_snr is not None:
            color = COLOR_GOOD if live_snr > 30 else COLOR_WARN if live_snr > 15 else COLOR_BAD
            self.snr_value.setText(f"{live_snr:.1f} dB")
            # setStyleSheet forces a full re-polish, so only call it when the color changes
            if color != self.snr_color:
                self.snr_value.setStyleSheet(f"color: {color};")
                self.snr_color = color
        else:
            self.clear_snr()            # Not Enough Speech and Pauses Yet; Don't Show a Stale Value

        # Peak Readout. Wait for a full frame: the jump from the cleared zeros into the signal
        # spreads energy across the spectrum
        if buffer_full and np.any(fft_linear):
            peak_bin = int(np.argmax(fft_linear))

            # Peak marker follows the dominant bin.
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
            # Use the current rate, not the plot axis rate, which only rebuilds on a > 0.5% change
            peak_freq = (peak_bin + offset) * sample_rate / FFT_SIZE
            # Marker and label aren't transformed by the log axis, so place them at log10(Hz).
            # A peak below the axis (e.g. DC drift) is pinned just inside the left edge so the dot
            # stays visible; the label still shows its true frequency
            x_min, x_max = np.log10(FREQ_PLOT_MIN_HZ), np.log10(sample_rate / 2)
            edge = 0.01 * (x_max - x_min)
            peak_x = float(np.clip(np.log10(max(peak_freq, 1e-3)), x_min + edge, x_max - edge))
            self.peak_marker.setData([peak_x], [peak_mag])
            self.peak_label.setText(f"{peak_freq:,.0f} Hz")
            # Keep the label inside the plot: left-aligned near the left edge, right-aligned near the
            # right edge, and below the marker when the peak is near the top
            position = (peak_x - x_min) / (x_max - x_min)
            anchor_x = 0.0 if position < 0.05 else 1.0 if position > 0.95 else 0.5
            self.peak_label.setAnchor((anchor_x, -0.4) if peak_mag > self.ui.db_ceiling - 30 else (anchor_x, 1.4))
            self.peak_label.setPos(peak_x, peak_mag)
            self.peak_marker.setVisible(True)
            self.peak_label.setVisible(True)
            self.peak_freq_value.setText(f"{peak_freq:,.0f} Hz")
            self.peak_mag_value.setText(f"{peak_mag:.1f} dB")

        self._set_source(source, source_state)
        self.active = True


# ------------------------------------------------------------------------------------------------
# Digital Filters (PC side). Each entry: key -> (menu label, designer(sample_rate) -> SOS or None)
# ------------------------------------------------------------------------------------------------
def _butter_sos(btype, edges):
    return lambda fs: butter(FILTER_ORDER, edges, btype=btype, fs=fs, output='sos')


def _notch_sos(freq, q):
    def design(fs):
        b, a = iirnotch(freq, q, fs=fs)
        return tf2sos(b, a)
    return design


DIGITAL_FILTERS = {
    "raw":        ("None (300 Hz High-Pass Only)",            None),
    "hp_120":     ("High-Pass 120 Hz",                        _butter_sos('highpass', 120)),
    "hp_300":     ("High-Pass 300 Hz",                        _butter_sos('highpass', 300)),
    "lp_3400":    ("Low-Pass 3.4 kHz",                        _butter_sos('lowpass', 3400)),
    "lp_5000":    ("Low-Pass 5 kHz",                          _butter_sos('lowpass', 5000)),
    "lp_8000":    ("Low-Pass 8 kHz",                          _butter_sos('lowpass', 8000)),
    "bp_voice":   ("Voice Band-Pass (300 Hz - 3.4 kHz)",      _butter_sos('bandpass', (300, 3400))),
    "bp_wide":    ("Wide Voice Band-Pass (300 Hz - 8.0 kHz)", _butter_sos('bandpass', (300, 8000))),
    "notch_60":   ("Notch 60 Hz (Mains Hum)",                 _notch_sos(60.0, 30.0)),
    "notch_120":  ("Notch 120 Hz",                            _notch_sos(120.0, 30.0)),
    "notch_4915": ("Notch 4.915 kHz",                         _notch_sos(4915.2, 40.0)),
}


def filter_label(key):
    return DIGITAL_FILTERS[key][0]


class DigitalFilter:
    """Streaming IIR filter. Keeps its state between blocks, so filtering a stream block by block gives the
    same result as filtering it in one piece (no clicks at packet edges). One instance per stream."""

    def __init__(self, key):
        self.key = key
        design = DIGITAL_FILTERS[key][1]
        stages = [_butter_sos('highpass', ALWAYS_HIGHPASS_HZ)(SAMPLE_RATE)]   # Always On, Whatever Is Selected
        if design:
            stages.append(design(SAMPLE_RATE))
        self.sos = np.vstack(stages)
        self.zi = None

    def process(self, samples):
        if len(samples) == 0:
            return samples
        if self.zi is None:
            # Start from the first sample's steady state, so the filter doesn't ring on start-up
            self.zi = sosfilt_zi(self.sos) * samples[0]
        out, self.zi = sosfilt(self.sos, samples, zi=self.zi)
        return out


class RxMonitor:
    """Plays received (RX) samples on the default output device. The serial listener feeds blocks in;
    the PortAudio callback drains them. An underrun plays silence, and a backlog past RX_MONITOR_MAX_LATENCY
    drops the oldest audio, so latency stays bounded when the hardware rate drifts from SAMPLE_RATE."""

    def __init__(self):
        self.chunks = deque()           # int16 Blocks Waiting to Play
        self.buffered = 0               # Samples Across All Chunks
        self.lock = threading.Lock()
        self.stream = None

    @property
    def active(self):
        return self.stream is not None

    def start(self):
        with self.lock:
            self.chunks.clear()
            self.buffered = 0
        stream = sd.OutputStream(samplerate=SAMPLE_RATE, channels=1, dtype='int16', callback=self._callback)
        stream.start()
        self.stream = stream

    def stop(self):
        stream, self.stream = self.stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

    def feed(self, samples):
        """Queues a block of int16 samples (called from the serial listener thread)."""
        with self.lock:
            self.chunks.append(samples)
            self.buffered += len(samples)
            while self.buffered > RX_MONITOR_MAX_LATENCY * SAMPLE_RATE and len(self.chunks) > 1:
                self.buffered -= len(self.chunks.popleft())

    def _callback(self, outdata, frames, time_info, status):
        out = outdata[:, 0]
        filled = 0
        with self.lock:
            while filled < frames and self.chunks:
                chunk = self.chunks[0]
                n = min(frames - filled, len(chunk))
                out[filled:filled + n] = chunk[:n]
                filled += n
                self.buffered -= n
                if n == len(chunk):
                    self.chunks.popleft()
                else:
                    self.chunks[0] = chunk[n:]
        out[filled:] = 0


class ArtyRadioUI(QMainWindow):

    # Signals used to safely marshal calls from worker threads onto the Qt main/GUI thread
    log_signal = pyqtSignal(str)
    battery_signal = pyqtSignal(bool)          # True = Low Power, False = Normal
    connection_lost_signal = pyqtSignal(object)   # Listener thread hit a read error; carries the thread
    tx_stopped_signal = pyqtSignal(object)     # TX thread exited on its own (write error); carries the thread

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Radio User Interface")
        self.resize(1200, 900)
        self.setMinimumSize(980, 760)           # TX and RX Each Get a Row of Plots

        # Logic Variables
        self.serial_connection = None
        self.is_receiving = False       # State for UART Connection (ESP32 Bridges SPI to UART)

        # Important Variables
        self.uart_leftover = b''
        self.thread = None              # Serial Listener Thread
        self._rx_samples = 0            # Samples Parsed Since Connecting (for Rate Measurement)
        self._reset_rate = False        # Set by the GUI Thread to Restart the Rate Measurement Window
        self.is_recording_uart = False
        self.is_recording_mic = False
        self.mic_stream = None
        self.is_transmitting = False
        self.connected_port = None
        self.tx_queue = None            # Mic Blocks Waiting to be Written (audio callback -> TX thread)
        self.tx_thread = None
        self.tx_stop_event = None
        self.tx_dropped_blocks = 0
        self.tx_sent_samples = 0
        self.tx_clipped_samples = 0     # TX Samples the Gain Pushed Past Full Scale
        self.tx_last_clip = 0.0         # time.monotonic() of the Last Clipped TX Block
        self.mic_overflows = 0          # Mic Blocks Where the PC Fell Behind and Audio Was Lost
        self.plot_error = None          # Last Plot Error Logged (each distinct one is logged once)
        self.serial_write_lock = threading.Lock()   # TX Audio and MUX Commands Share the Port; Keep Packets Whole
        self.rx_filter_key = RX_FILTER_DEFAULT
        self.tx_filter_key = TX_FILTER_DEFAULT
        self.full_duplex = FULL_DUPLEX_DEFAULT  # Half: Receiving and Transmitting Lock Each Other Out
        self.rx_monitor_enabled = RX_MONITOR_DEFAULT    # Setting: Play RX While Receiving
        self.rx_monitor = RxMonitor()
        self.rx_gain = RX_GAIN
        self.rx_filter = DigitalFilter(self.rx_filter_key)  # Replaced Whole (Never Mutated) When Settings Change
        self.rx_last_clip = 0.0         # time.monotonic() of the Last RX Packet the Gain Clipped

        # Lists for Data Collection
        self.audio_frames_uart = array('h')    # Processed 16-bit RX Samples, 2 Bytes Each (a list of bytes objects costs ~40)
        self.audio_frames_mic = []

        # TX and RX Plot Panels (Each Owns Its Circular FFT Buffer); Built in setup_visuals_tab
        self.tx_channel = None
        self.rx_channel = None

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

        # Thread-safe signal connections
        self.log_signal.connect(self.log)
        self.connection_lost_signal.connect(self._on_connection_lost)
        self.tx_stopped_signal.connect(self._on_tx_stopped)
        self.battery_signal.connect(self.update_battery_state)
        self.battery_low = None         # None Until the ESP32 Reports

        self.theme = DEFAULT_THEME
        self._styled_plots = []         # Every PlotWidget, Re-Colored on a Theme Switch
        self._crosshairs = []           # Every Crosshair's (vline, hline, label), Same Reason
        self.setStyleSheet(build_stylesheet())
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

        self.theme_button = QPushButton()
        self.theme_button.setObjectName("GhostButton")
        self.theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_button.clicked.connect(self.toggle_theme)
        self._update_theme_button()
        header_layout.addWidget(self.theme_button, alignment=Qt.AlignmentFlag.AlignVCenter)

        # Connection status lives in the header so it is visible from every tab
        self.status_indicator = QLabel("●  Disconnected")
        self.status_indicator.setObjectName("StatusPill")
        self.status_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(self.status_indicator, alignment=Qt.AlignmentFlag.AlignVCenter)

        # Battery pill: hidden while disconnected, shows OK on connect until the ESP32 reports Low
        self.battery_indicator = QLabel()
        self.battery_indicator.setObjectName("StatusPill")
        self.battery_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.battery_indicator.setToolTip("Battery status reported by the ESP32 (Normal or Low)")
        self.battery_indicator.hide()
        header_layout.addWidget(self.battery_indicator, alignment=Qt.AlignmentFlag.AlignVCenter)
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
        self._update_action_buttons()           # Initial Button States; Needs the Settings Tab's Duplex Controls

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

        self.record_uart_button = QPushButton("Start Receiving")
        self.record_uart_button.setObjectName("ActionButton")
        self.record_uart_button.setEnabled(False)
        self.record_uart_button.setProperty("state", "accent")
        self.record_uart_button.clicked.connect(self.toggle_uart_record)
        actions_layout.addWidget(self.record_uart_button, stretch=1)

        self.microphone_button = QPushButton("Start Microphone")
        self.microphone_button.setObjectName("ActionButton")
        self.microphone_button.setProperty("state", "accent")
        self.microphone_button.clicked.connect(self.toggle_microphone)
        actions_layout.addWidget(self.microphone_button, stretch=1)

        self.transmit_button = QPushButton("Start Transmitting")
        self.transmit_button.setObjectName("ActionButton")
        self.transmit_button.setProperty("state", "accent")
        self.transmit_button.clicked.connect(self.toggle_transmit)
        actions_layout.addWidget(self.transmit_button, stretch=1)

        # Full Duplex Replaces Start Receiving + Start Transmitting With This One Button
        self.rx_tx_button = QPushButton("Start RX/TX")
        self.rx_tx_button.setObjectName("ActionButton")
        self.rx_tx_button.setProperty("state", "accent")
        self.rx_tx_button.clicked.connect(self.toggle_rx_tx)
        actions_layout.addWidget(self.rx_tx_button, stretch=1)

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
                       self.microphone_button, self.transmit_button, self.rx_tx_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.scan_com_port()

    def _style_plot(self, plot_widget):
        """Applies the shared card-matching look to a PlotWidget."""
        self._styled_plots.append(plot_widget)
        self._color_plot(plot_widget)
        plot_widget.showGrid(x=True, y=True, alpha=0.12)
        plot_widget.setMouseEnabled(x=False, y=False)  # keep it a live readout, not pannable
        plot_widget.getPlotItem().hideButtons()
        plot_widget.setMenuEnabled(False)
        for axis_name in ('left', 'bottom'):
            plot_widget.getAxis(axis_name).setTickFont(QFont("Segoe UI", 8))
        plot_widget.getAxis('left').setWidth(56)

    @staticmethod
    def _color_plot(plot_widget):
        """Applies the current palette to a PlotWidget's background and axes (and axis labels,
        since setTextPen also recolors the label)."""
        plot_widget.setBackground(COLOR_SURFACE)
        for axis_name in ('left', 'bottom'):
            axis = plot_widget.getAxis(axis_name)
            axis.setPen(pg.mkPen(COLOR_BORDER))
            axis.setTextPen(COLOR_MUTED)

    def _update_theme_button(self):
        self.theme_button.setText("☀  Light Mode" if self.theme == 'dark' else "☾  Dark Mode")
        self.theme_button.setToolTip("Switch between dark and light themes")

    def toggle_theme(self):
        """Switches dark <-> light: QSS re-applies from the new palette; pyqtgraph items copy their
        colors when set, so each one is re-colored here."""
        self.theme = 'light' if self.theme == 'dark' else 'dark'
        set_palette(self.theme)
        self.setStyleSheet(build_stylesheet())
        for plot_widget in self._styled_plots:
            self._color_plot(plot_widget)
        for crosshair in self._crosshairs:
            self._color_crosshair(*crosshair)
        self.tx_channel.apply_colors(COLOR_TRACE_TX)
        self.rx_channel.apply_colors(COLOR_TRACE_RX)
        self.player_wave.setPen(pg.mkPen(color=COLOR_TRACE_TIME, width=1))
        self.player_playhead.setPen(pg.mkPen(COLOR_WARN, width=1.5))
        self._update_theme_button()

    def setup_visuals_tab(self):
        layout = QVBoxLayout(self.tab_visuals)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(14)

        # TX Above RX, Same Layout, so the Two Spectra's Frequency Axes Line Up Vertically:
        # in Full Duplex a Transmitted Tone Shows Directly Above Its Received Copy
        self.tx_channel = PlotChannel(self, "Transmit (TX)", COLOR_TRACE_TX)
        self.rx_channel = PlotChannel(self, "Receive (RX)", COLOR_TRACE_RX)
        for channel in (self.tx_channel, self.rx_channel):
            layout.addWidget(channel.card, stretch=1)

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
        self.rename_button = QPushButton("Rename")
        self.rename_button.clicked.connect(self.rename_recording)
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self.delete_recording)
        for button in (self.play_button, self.stop_button, self.rename_button, self.delete_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setEnabled(False)
        controls_row.addWidget(self.play_button)
        controls_row.addWidget(self.stop_button)
        controls_row.addStretch()
        controls_row.addWidget(self.rename_button)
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

        # ---------------- Link Card (Duplex) ----------------
        link_card, link_layout, _ = self._make_card("Link")
        self.duplex_combo = QComboBox()
        for full, name in ((False, "Half Duplex"), (True, "Full Duplex")):
            self.duplex_combo.addItem(name + (" (Default)" if full == FULL_DUPLEX_DEFAULT else ""), full)
        self.duplex_combo.setCurrentIndex(self.duplex_combo.findData(self.full_duplex))
        self.duplex_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.duplex_combo.currentIndexChanged.connect(self._on_duplex_changed)
        link_layout.addLayout(self._make_setting_row(
            "Duplex Mode", "Half duplex matches the radio: receiving and transmitting lock each other out. "
            "Full duplex runs both at once, so the RX plot shows whether the receiver picks up the transmission. "
            , self.duplex_combo))

        self.rx_monitor_combo = QComboBox()
        for enabled, name in ((False, "Off"), (True, "On")):
            self.rx_monitor_combo.addItem(name + (" (Default)" if enabled == RX_MONITOR_DEFAULT else ""), enabled)
        self.rx_monitor_combo.setCurrentIndex(self.rx_monitor_combo.findData(self.rx_monitor_enabled))
        self.rx_monitor_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rx_monitor_combo.currentIndexChanged.connect(self._on_rx_monitor_changed)
        link_layout.addLayout(self._make_setting_row(
            "RX Monitor", "While receiving, plays the received signal on the PC's output device "
            "so you can hear what the RX picks up. The recording is still saved.",
            self.rx_monitor_combo))
        layout.addWidget(link_card)

        # ---------------- Serial Card ----------------
        serial_card, serial_layout, _ = self._make_card("Serial")
        self.baud_spin = BaudSpinBox()
        self.baud_spin.setRange(STANDARD_BAUD_RATES[0], STANDARD_BAUD_RATES[-1])
        self.baud_spin.setGroupSeparatorShown(True)
        self.baud_spin.setValue(self.baud_rate)
        self.baud_spin.valueChanged.connect(self._on_baud_changed)
        serial_layout.addLayout(self._make_setting_row(
            "Baud Rate", "UART speed. Only matters when connected through the ESP32's UART port; "
            "the native USB port ignores it. Takes effect on the next connection.", self.baud_spin))
        layout.addWidget(serial_card)

        # ---------------- Filters Card (Digital) ----------------
        filter_card, filter_layout, _ = self._make_card("Digital Filters")
        self.rx_filter_combo = self._make_filter_combo(RX_FILTER_KEYS, RX_FILTER_DEFAULT, self.rx_filter_key)
        self.rx_filter_combo.currentIndexChanged.connect(self._on_rx_filter_changed)
        filter_layout.addLayout(self._make_setting_row(
            "RX Filter", f"Digital filter on received audio, before RX Gain. A {ALWAYS_HIGHPASS_HZ} Hz high-pass "
            "is always applied as well. "
            "Applies immediately to the RX plot, playback and saved recording.", self.rx_filter_combo))
        self.tx_filter_combo = self._make_filter_combo(TX_FILTER_KEYS, TX_FILTER_DEFAULT, self.tx_filter_key)
        self.tx_filter_combo.currentIndexChanged.connect(self._on_tx_filter_changed)
        filter_layout.addLayout(self._make_setting_row(
            "TX Filter", "Digital filter on microphone audio (after TX Gain) before it is sent to the DAC. "
            f"A {ALWAYS_HIGHPASS_HZ} Hz high-pass is always applied as well. "
            "Applies immediately. The microphone recording stays unfiltered.", self.tx_filter_combo))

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
        self._update_bode_plot(self.rx_bode_plot, "rx", self.rx_filter_key)
        self._update_bode_plot(self.tx_bode_plot, "tx", self.tx_filter_key)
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

        # ---------------- Receive Card (RX Gain) ----------------
        rx_card, rx_layout, _ = self._make_card("Receive")
        self.rx_gain_spin = QDoubleSpinBox()
        self.rx_gain_spin.setRange(0.0, 100.0)
        self.rx_gain_spin.setDecimals(2)
        self.rx_gain_spin.setSingleStep(0.5)
        self.rx_gain_spin.setSuffix(" x")
        self.rx_gain_spin.setValue(self.rx_gain)
        self.rx_gain_spin.valueChanged.connect(self._on_rx_gain_changed)

        rx_layout.addLayout(self._make_setting_row(
            "RX Gain", "Gain applied to received audio after the filter. The RX panel shows Clipping if it is too high. "
            "Applies immediately to the RX plot, playback and saved recording.", self.rx_gain_spin))
        layout.addWidget(rx_card)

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
    def _make_filter_combo(keys, default, current):
        combo = QComboBox()
        for key in keys:
            combo.addItem(filter_label(key) + (" (Default)" if key == default else ""), key)
        combo.setCurrentIndex(combo.findData(current))
        combo.setCursor(Qt.CursorShape.PointingHandCursor)
        return combo

    def _on_baud_changed(self, value):
        self.baud_rate = value

    def _on_duplex_changed(self, _index):
        # The combo is locked while receiving or transmitting, so the mode never changes mid-session
        self.full_duplex = self.duplex_combo.currentData()
        self.log(f"Duplex Mode Set to {'Full' if self.full_duplex else 'Half'} Duplex")
        self._update_action_buttons()

    def _on_rx_monitor_changed(self, _index):
        self.rx_monitor_enabled = self.rx_monitor_combo.currentData()
        self._update_rx_monitor()               # Applies Immediately if Already Receiving
        self._update_action_buttons()

    def _on_rx_filter_changed(self, _index):
        self.rx_filter_key = self.rx_filter_combo.currentData()
        self._reset_rx_processing()
        self._update_bode_plot(self.rx_bode_plot, "rx", self.rx_filter_key)
        self.log(f"RX Filter Set to {filter_label(self.rx_filter_key)}")

    def _on_tx_filter_changed(self, _index):
        # The TX thread notices the new key and builds its own filter
        self.tx_filter_key = self.tx_filter_combo.currentData()
        self._update_bode_plot(self.tx_bode_plot, "tx", self.tx_filter_key)
        self.log(f"TX Filter Set to {filter_label(self.tx_filter_key)}")

    @staticmethod
    def _update_bode_plot(preview, prefix, key):
        if key == RAW_FILTER_KEY:
            preview.set_image(None, f"{ALWAYS_HIGHPASS_HZ} Hz High-Pass Only")
            return
        preview.set_image(find_bode_plot(prefix, key),
                          f"No Bode plot for {filter_label(key)}\n"
                          f"Add {BODE_PLOT_DIRECTORY}/{prefix}_{key}.png next to the script")

    def _on_tx_gain_changed(self, value):
        self.tx_gain = value

    def _on_rx_gain_changed(self, value):
        self.rx_gain = value

    def _reset_rx_processing(self):
        """Builds a fresh RX filter for the current settings. It is swapped in whole, so the listener
        thread never sees a half-updated one."""
        self.rx_filter = DigitalFilter(self.rx_filter_key)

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

        for channel in (self.tx_channel, self.rx_channel):
            channel.apply_display_ranges()

    def reset_config(self):
        if self.duplex_combo.isEnabled():      # Locked While Receiving or Transmitting
            self.duplex_combo.setCurrentIndex(self.duplex_combo.findData(FULL_DUPLEX_DEFAULT))
        self.rx_monitor_combo.setCurrentIndex(self.rx_monitor_combo.findData(RX_MONITOR_DEFAULT))
        self.baud_spin.setValue(BAUD_RATE)
        self.tx_gain_spin.setValue(TX_GAIN)
        self.rx_gain_spin.setValue(RX_GAIN)
        self.rx_filter_combo.setCurrentIndex(self.rx_filter_combo.findData(RX_FILTER_DEFAULT))
        self.tx_filter_combo.setCurrentIndex(self.tx_filter_combo.findData(TX_FILTER_DEFAULT))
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
            if rate <= 0:
                raise wave.Error("corrupted header (sample rate is 0 Hz)")
            return wf.getnframes() / rate, rate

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
            if rate <= 0:
                raise ValueError("Corrupted header (sample rate is 0 Hz)")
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
        for button in (self.play_button, self.stop_button, self.rename_button, self.delete_button):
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
        for button in (self.play_button, self.stop_button, self.rename_button, self.delete_button):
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

    def rename_recording(self):
        if not self.playback_path:
            return
        old_path = self.playback_path
        old_name = os.path.basename(old_path)
        new_stem, ok = QInputDialog.getText(
            self, "Rename Recording", "New name:", QLineEdit.EchoMode.Normal, os.path.splitext(old_name)[0]
        )
        new_stem = new_stem.strip()
        if new_stem.lower().endswith('.wav'):
            new_stem = new_stem[:-4].rstrip()
        if not ok or not new_stem:
            return
        if any(c in new_stem for c in r'\/:*?"<>|') or new_stem.endswith('.'):
            QMessageBox.warning(self, "Rename Recording",
                                r'Names cannot contain \ / : * ? " < > | or end with a period.')
            return
        new_name = new_stem + ".wav"
        new_path = os.path.join(os.path.dirname(old_path), new_name)
        if new_name == old_name:
            return
        # Case-only renames are fine on Windows; anything else must not clobber another file
        if os.path.exists(new_path) and os.path.normcase(new_path) != os.path.normcase(old_path):
            QMessageBox.warning(self, "Rename Recording", f"{new_name} already exists.")
            return
        try:
            os.rename(old_path, new_path)
        except OSError as e:
            self.log(f"Could Not Rename {old_name}: {e}")
            return
        # Audio is held in memory, so playback continues uninterrupted under the new name
        self.playback_path = new_path
        self.player_title.setText(new_name)
        self.log(f"Renamed {old_name} -> {new_name}")
        self.refresh_recordings(select_path=new_path)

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

    def _add_crosshair(self, plot_widget):
        """Adds a dashed crosshair + floating coordinate label to a PlotWidget.
        Returns (vline, hline, label) so the caller can drive them from a
        mouse-moved signal."""
        vline = pg.InfiniteLine(angle=90, movable=False)
        hline = pg.InfiniteLine(angle=0, movable=False)
        vline.setVisible(False)
        hline.setVisible(False)
        plot_widget.addItem(vline, ignoreBounds=True)
        plot_widget.addItem(hline, ignoreBounds=True)

        label = pg.TextItem(anchor=(0, 1))
        label.setVisible(False)
        plot_widget.addItem(label)
        self._color_crosshair(vline, hline, label)
        self._crosshairs.append((vline, hline, label))
        return vline, hline, label

    @staticmethod
    def _color_crosshair(vline, hline, label):
        pen = pg.mkPen(COLOR_DIM, width=1, style=Qt.PenStyle.DashLine)
        vline.setPen(pen)
        hline.setPen(pen)
        label.setColor(COLOR_TEXT)
        label.fill = pg.mkBrush(*COLOR_LABEL_FILL)
        label.update()

    @staticmethod
    def _on_mouse_moved(evt, plot_widget, crosshair, kind):
        """Drives the crosshair + readout label for any plot. `evt` comes from pg.SignalProxy as a
        1-tuple containing the QPointF scene position; `crosshair` is _add_crosshair's (vline, hline, label)."""
        pos = evt[0]
        vline, hline, label = crosshair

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
            label.setText(f"f = {10 ** x:,.0f} Hz\nmag = {y:.1f} dB")   # Log axis: x is log10(Hz)

        label.setPos(x, y)
        label.setVisible(True)

    """
    --------------------------------------------------------------------------------------------------
    Event Handlers and Logic
    --------------------------------------------------------------------------------------------------
    """

    def scan_com_port(self):
        ports = list_ports.comports()
        if ports:
            # Prefer a port that looks like the ESP32 over e.g. Bluetooth or a built-in serial port
            best = next((p for p in ports if p.vid in ESP32_USB_VIDS), ports[0])
            self.port_entry.setText(best.device)
            if not self.is_receiving:
                self.log(f"Available COM Ports: {', '.join(p.device for p in ports)}  ·  Selected {best.device}")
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
                self.log(f"Connected to {port_value}  ·  RX Filter: {filter_label(self.rx_filter_key)}  ·  "
                         f"TX Filter: {filter_label(self.tx_filter_key)}")

                # Filtering is digital: put both hardware MUXes on their raw (bypass) channels in case an
                # earlier session left an analog filter selected
                self.serial_connection.write(MUX_BYPASS_PACKET)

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

                # Assume Normal until the ESP32 reports Low
                self.battery_low = False
                self._update_battery_pill()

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
        self.record_uart_button.setText("Start Receiving")
        self._set_btn_state(self.record_uart_button, "accent")
        self.port_entry.setEnabled(True)
        self.scan_button.setEnabled(True)
        self._set_status("Disconnected", connected=False)
        self.battery_low = None
        self._update_battery_pill()
        self.log("Disconnected")

    """
    --------------------------------------------------------------------------------------------------
    Recording Logic
    --------------------------------------------------------------------------------------------------
    """

    def update_battery_state(self, low_power):
        # A report queued just before disconnecting must not bring the pill back
        if self.serial_connection is None or low_power == self.battery_low:
            return
        self.battery_low = low_power
        self._update_battery_pill()
        self.log("Battery: Low Power" if low_power else "Battery: Normal")

    def _update_battery_pill(self):
        if self.battery_low is None:
            self.battery_indicator.hide()
            return
        self.battery_indicator.setText("●  Battery Low" if self.battery_low else "●  Battery OK")
        self.battery_indicator.setProperty("state", "bad" if self.battery_low else "connected")
        self.battery_indicator.style().unpolish(self.battery_indicator)
        self.battery_indicator.style().polish(self.battery_indicator)
        self.battery_indicator.show()

    # Half Duplex: Receive and Transmit Have Their Own Buttons and Are Mutually Exclusive (Whichever Is Running
    # Locks Out the Other). Full Duplex: One RX/TX Button Starts and Stops Both Together.
    # Transmitting Sends the Microphone Recording, so It Needs One Running. A Disabled Button's Tooltip Says Why.
    def _update_action_buttons(self):
        connected = self.serial_connection is not None
        half = not self.full_duplex
        rx_tx_running = self.is_recording_uart or self.is_transmitting

        def update(button, is_running, blocker, idle_tip):
            button.setEnabled(is_running or blocker is None)
            button.setToolTip("Click to stop" if is_running else blocker or idle_tip)

        update(self.record_uart_button, self.is_recording_uart,
               "Connect to the ESP32 first" if not connected
               else "Unavailable while transmitting. Stop it first." if self.is_transmitting else None,
               "Capture samples streamed from the ESP32")
        update(self.microphone_button, self.is_recording_mic, None,
               "Capture audio from the default input device")
        update(self.transmit_button, self.is_transmitting,
               "Connect to the ESP32 first" if not connected
               else "Unavailable while receiving. Stop it first." if self.is_recording_uart
               else "Start the microphone first" if not self.is_recording_mic else None,
               "Stream microphone audio to the ESP32 DAC")
        update(self.rx_tx_button, rx_tx_running,
               "Connect to the ESP32 first" if not connected
               else "Start the microphone first" if not self.is_recording_mic else None,
               "Transmit the microphone and receive from the ESP32 at the same time")

        self.record_uart_button.setVisible(half)
        self.transmit_button.setVisible(half)
        self.rx_tx_button.setVisible(not half)

        self.microphone_button.setText("Stop Microphone" if self.is_recording_mic else "Start Microphone")
        self._set_btn_state(self.microphone_button, "stop" if self.is_recording_mic else "accent")
        self.transmit_button.setText("Stop Transmitting" if self.is_transmitting else "Start Transmitting")
        self._set_btn_state(self.transmit_button, "stop" if self.is_transmitting else "accent")
        self.rx_tx_button.setText("Stop RX/TX" if rx_tx_running else "Start RX/TX")
        self._set_btn_state(self.rx_tx_button, "stop" if rx_tx_running else "accent")

        # Switching mode mid-session would strand a session the new mode's buttons can't stop
        self.duplex_combo.setEnabled(not rx_tx_running)
        self.duplex_combo.setToolTip("Stop receiving and transmitting to change the mode" if rx_tx_running else "")

        if connected:
            modes = [name for name, on in (("Receiving", self.is_recording_uart),
                                           ("Microphone On", self.is_recording_mic),
                                           ("Transmitting", self.is_transmitting),
                                           ("Monitoring RX", self.rx_monitor.active)) if on]
            duplex = "Full Duplex" if self.full_duplex else "Half Duplex"
            self._set_status("  ·  ".join(["Connected", self.connected_port, duplex] + modes), connected=True)

    def toggle_uart_record(self):
        if not self.is_recording_uart:
            self.audio_frames_uart = array('h')
            self._reset_rx_processing()     # Fresh Filter State per Recording
            self.rx_last_clip = 0.0         # Don't Carry a Clipping Flag Over From the Last Session
            self.rx_channel.clear()
            self.rx_channel.clear_snr()
            self._reset_rate = True     # Measure the Rate Fresh for This Session
            self.is_recording_uart = True
            self.record_uart_button.setText("Stop Receiving")
            self._set_btn_state(self.record_uart_button, "stop")
            self.log("Started Receiving")

        else:
            self.is_recording_uart = False
            with self.rx_channel.lock:
                # Empty when no ADC samples arrived, so save_to_wav reports it instead of writing a 0 s file
                frames_snapshot = [self.audio_frames_uart.tobytes()] if self.audio_frames_uart else []
            self.rx_channel.reset()
            self.record_uart_button.setText("Start Receiving")
            self._set_btn_state(self.record_uart_button, "accent")
            self.save_to_wav(frames_snapshot, "hardware_recording", "RX")
        self._update_rx_monitor()
        self._update_action_buttons()

    def data_listener_worker(self, port):
        last_check = time.monotonic()
        rate_window = deque()           # (Time, Sample Count) Checkpoints for the Sliding Average
        warn_next = True                # Check the First Measurement After Connecting or a Reset
        last_count, last_data_time, stalled = 0, last_check, False   # For the No-Data Warning
        while self.is_receiving:
            try:
                if port.in_waiting >= BYTES_PER_SAMPLE:
                    raw_bytes = self.uart_leftover + port.read(port.in_waiting)
                    self.uart_leftover = self.parse_uart_frames(raw_bytes)
                else:
                    time.sleep(0.001)   # avoid spinning at 100% CPU while idle

                # The firmware samples at exactly SAMPLE_RATE, so the measured arrival rate only detects lost
                # samples (warned about below); the plots and WAV header always use SAMPLE_RATE.
                # The rate is averaged over a sliding window, so a past stall doesn't skew later readings.
                now = time.monotonic()
                if now - last_check >= RATE_MEASURE_INTERVAL:
                    last_check = now

                    # Warn once if the ESP32 goes quiet (wrong port or firmware, stalled board), not just when slow
                    if self._rx_samples != last_count:
                        if stalled:
                            self.log_signal.emit("Data From the ESP32 Resumed")
                        last_count, last_data_time, stalled = self._rx_samples, now, False
                    elif self.is_transmitting and not self.full_duplex:
                        last_data_time = now    # Half Duplex: the ESP32 Pauses ADC Frames While It Plays TX Audio
                    elif not stalled and now - last_data_time >= NO_DATA_WARNING_SECONDS:
                        stalled = True
                        if self.is_transmitting:
                            self.log_signal.emit("Warning: No RX Data While Transmitting. Full Duplex Needs Firmware "
                                                 "That Keeps Sampling the ADC in TX Mode.")
                        else:
                            self.log_signal.emit(f"Warning: No Data From the ESP32 for {NO_DATA_WARNING_SECONDS:.0f} s. "
                                                 f"Check the Port and Firmware.")

                    # In Full Duplex the Rate During TX Is the Real Rate of the Plotted RX Samples, so Keep Measuring
                    if self._reset_rate or (self.is_transmitting and not self.full_duplex):
                        # Half Duplex: the RX Rate During TX Isn't Representative; Keep the Last Good Value
                        self._reset_rate = False
                        rate_window.clear()
                        warn_next = True
                    elif self._rx_samples > 0:
                        # The First Checkpoint Is Only a Baseline, so Start-Up Time Is Never Counted
                        rate_window.append((now, self._rx_samples))
                        if len(rate_window) > RATE_WINDOW_INTERVALS:
                            rate_window.popleft()
                    if len(rate_window) >= 2:
                        (start_time, start_count), (end_time, end_count) = rate_window[0], rate_window[-1]
                        measured = (end_count - start_count) / (end_time - start_time)
                        if warn_next:
                            warn_next = False
                            if measured < 0.95 * SAMPLE_RATE:
                                self.log_signal.emit(f"Warning: Receiving Only {measured:,.0f} of {SAMPLE_RATE:,} "
                                                     f"Samples/s. RX Samples Are Being Lost, so the Recording Has Gaps.")

            except Exception as e:
                if not self.is_receiving:
                    break               # User Disconnected; the Port Was Closed Under Us
                self.log_signal.emit(f"Connection Lost: {e}. Replug and Reconnect to Resume.")
                self.connection_lost_signal.emit(threading.current_thread())
                break

    # Function Scans for Sync Markers and Processes RX Sample Packets and Battery Packets.
    # Returns the unparsed tail (a possibly incomplete packet) to prepend to the next read.
    def parse_uart_frames(self, raw_bytes):
        i = 0
        n = len(raw_bytes)
        while i + 1 < n:
            if raw_bytes[i:i + len(UART_SYNC_BYTES)] == UART_SYNC_BYTES:
                if i + RX_PACKET_HEADER_SIZE > n:
                    break               # Header Split Across Reads
                count = raw_bytes[i + 2] | (raw_bytes[i + 3] << 8)
                if not 0 < count <= RX_PACKET_MAX_SAMPLES:
                    i += 1              # Not a Real Header; Keep Scanning
                    continue
                end = i + RX_PACKET_HEADER_SIZE + count * BYTES_PER_SAMPLE
                if end > n:
                    break               # Packet Split Across Reads
                samples = np.frombuffer(raw_bytes, dtype='<u2', count=count, offset=i + RX_PACKET_HEADER_SIZE)
                if np.any(samples > ADC_MASK):
                    i += 1              # 12-bit Samples Never Set the High Nibble: a False Sync, so Resync
                    continue
                self.process_samples(samples)
                self._rx_samples += count
                i = end
            elif (raw_bytes[i + 1] == BATTERY_MARKER
                  and raw_bytes[i] in (BATTERY_STATUS_NORMAL, BATTERY_STATUS_LOW)):
                # [Status, 0xCC], sent between RX packets. Packets are skipped whole above,
                # so sample bytes are never mistaken for a battery report
                self.battery_signal.emit(raw_bytes[i] == BATTERY_STATUS_LOW)
                i += BATTERY_PACKET_SIZE
            elif raw_bytes.startswith(FIRMWARE_RATE_PREFIX, i):
                # Once-a-Second Sample Rate Report From the Firmware, Sent Between RX Packets
                end = raw_bytes.find(b'\n', i, i + FIRMWARE_LINE_MAX)
                if end < 0:
                    if n - i < FIRMWARE_LINE_MAX:
                        break           # Line Split Across Reads
                    i += 1              # No Newline Within a Line's Length: Truncated, so Skip It
                    continue
                self.log_signal.emit("Firmware " + raw_bytes[i:end].decode('ascii', 'replace').strip())
                i = end + 1
            else:
                i += 1
        return raw_bytes[i:]

    def process_samples(self, samples):
        """Processes a packet of 12-bit ADC samples while receiving (audio filter, then gain) and sends the
        result to the RX plot, the recording, and the RX monitor, so all three match what you hear."""
        if not self.is_recording_uart:
            return
        # 12-bit -> 16-bit counts, the same units as the microphone
        values = ((samples.astype(np.int32) - ADC_MIDPOINT) << BIT_SHIFT_16_TO_12).astype(np.float64)
        values = self.rx_filter.process(values)  # Raw Passes Through; the GUI Thread Swaps Filters Whole
        values *= self.rx_gain
        if np.any((values < INT16_MIN) | (values > INT16_MAX)):
            self.rx_last_clip = time.monotonic()
        values = np.clip(values, INT16_MIN, INT16_MAX).astype(np.int16)

        rx = self.rx_channel
        rx.push(values)
        with rx.lock:                   # The Stop Snapshot Reads the Recording Under This Lock
            self.audio_frames_uart.frombytes(values.tobytes())
        if self.rx_monitor.active:
            self.rx_monitor.feed(values)

    # The Mic Stream Belongs to the Microphone Recording; Transmitting Taps Into It While It Runs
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
            try:
                self.mic_stream.stop()
                self.mic_stream.close()
            except Exception as e:
                # e.g. the mic was unplugged; carry on so the recording still gets saved
                self.log(f"Microphone Error While Stopping: {e}")
            self.mic_stream = None

    def toggle_microphone(self):
        if not self.is_recording_mic:
            self.audio_frames_mic = []
            self.mic_overflows = 0
            self.tx_channel.clear()
            if not self._open_mic_stream():
                return
            self.is_recording_mic = True
        else:
            if self.full_duplex and (self.is_transmitting or self.is_recording_uart):
                self.toggle_rx_tx()             # RX and TX Run as a Pair in Full Duplex, and TX Needs the Mic
            elif self.is_transmitting:
                self.toggle_transmit()          # Transmit Sends the Mic Recording; It Can't Outlive It
            self.is_recording_mic = False
            self._close_mic_stream()
            if self.mic_overflows:
                self.log(f"Warning: Microphone Audio Dropped {self.mic_overflows} Times (PC Fell Behind); "
                         f"the Recording Has Gaps")
            self.tx_channel.reset()
            self.save_to_wav(self.audio_frames_mic, "microphone_recording", "TX (Microphone)")
        self._update_action_buttons()

    def mic_callback(self, indata, frames, time_info, status):
        # runs on the sounddevice audio callback thread. Only touches
        # numpy buffers guarded by the TX panel's lock -- no Qt widget access.
        samples = indata.flatten()
        if status.input_overflow:
            self.mic_overflows += 1
        if self.is_recording_mic:
            self.audio_frames_mic.append(indata.tobytes())

        # The mic feeds the TX panel. While transmitting, the TX thread plots the signal it actually sends instead
        if self.is_recording_mic and not self.is_transmitting:
            self.tx_channel.push(samples)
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
            if not self.serial_connection or not self.is_recording_mic:
                return

            # Fresh Queue and Stop Event per Session so a Previous Session's Leftovers Never Leak In
            self.tx_queue = queue.Queue(maxsize=TX_QUEUE_MAX_BLOCKS)
            self.tx_stop_event = threading.Event()
            self.tx_dropped_blocks = 0
            self.tx_sent_samples = 0
            self.tx_clipped_samples = 0
            self.tx_thread = threading.Thread(target=self.tx_worker,
                                              args=(self.serial_connection, self.tx_queue, self.tx_stop_event),
                                              daemon=True)
            self.is_transmitting = True
            self.tx_channel.clear()             # The TX Panel Switches From the Mic to the Signal Sent to the DAC
            self.tx_thread.start()
            self.log("Started Transmitting")
        else:
            self.is_transmitting = False        # Mic Callback Stops Feeding the Queue Before the TX Thread Exits
            self.tx_stop_event.set()
            if self.tx_thread is not None:
                self.tx_thread.join(timeout=TX_WRITE_TIMEOUT + 0.5)
            self.tx_thread = None
            self.tx_queue = None
            self._reset_rate = True             # Discard Rate Samples Taken While TX Shared the Link
            self.tx_channel.clear()             # Back to the Mic; Don't Mix In the TX Signal
            notes = []
            if self.tx_dropped_blocks:
                notes.append(f"{self.tx_dropped_blocks} Blocks of Audio Dropped")
            if self.tx_clipped_samples:
                notes.append(f"{100 * self.tx_clipped_samples / max(1, self.tx_sent_samples):.1f}% of Samples "
                             f"Clipped; Lower the TX Gain")
            self.log("Stopped Transmitting" + (f" ({'  ·  '.join(notes)})" if notes else ""))

        self._update_action_buttons()

    def _on_tx_stopped(self, thread):
        # TX thread hit a write error and exited; reset the UI if that session is still the active one
        if self.is_transmitting and thread is self.tx_thread:
            if self.full_duplex:
                self.toggle_rx_tx()             # RX and TX Run as a Pair in Full Duplex
            else:
                self.toggle_transmit()

    def toggle_rx_tx(self):
        """Full duplex: starts or stops receiving and transmitting together."""
        if self.is_recording_uart or self.is_transmitting:
            if self.is_transmitting:
                self.toggle_transmit()
            if self.is_recording_uart:
                self.toggle_uart_record()
        else:
            if not self.serial_connection or not self.is_recording_mic:
                return
            self.toggle_uart_record()
            self.toggle_transmit()

    def _update_rx_monitor(self):
        """Plays RX on the output device while receiving (either duplex mode), if the setting is on."""
        want = self.rx_monitor_enabled and self.is_recording_uart
        if want and not self.rx_monitor.active:
            try:
                self.rx_monitor.start()
                self.log("RX Monitor On: Playing Received Audio")
            except Exception as e:
                self.log(f"RX Monitor Error: {e}")
        elif not want and self.rx_monitor.active:
            self.rx_monitor.stop()
            self.log("RX Monitor Off")

    def tx_worker(self, port, tx_queue, stop_event):
        # Runs on its own thread so a slow or stalled serial write never blocks the audio callback.
        # Only talks to the GUI through signals.
        tx_filter = DigitalFilter(self.tx_filter_key)    # Fresh filter state for every transmission
        while not stop_event.is_set():
            try:
                samples = tx_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            if tx_filter.key != self.tx_filter_key:      # Filter changed in Settings while transmitting
                tx_filter = DigitalFilter(self.tx_filter_key)

            # int16 (signed, centered on 0) -> 12-bit unsigned DAC codes (centered on 2048)
            # Arithmetic shift keeps the sign, so -32768 -> 0 and +32767 -> 4095 after the offset
            # Apply gain and filter in float, clip to int16 range, then convert to 12-bit unsigned DAC codes
            samples_gained = tx_filter.process(samples.astype(np.float64) * self.tx_gain)
            samples_i16 = np.clip(samples_gained, INT16_MIN, INT16_MAX).astype(np.int32)
            samples_12bit = (samples_i16 >> BIT_SHIFT_16_TO_12) + DAC_MIDPOINT
            samples_dac = np.clip(samples_12bit, 0, DAC_MAX_CODE).astype('<u2')
            clipped = np.count_nonzero((samples_gained < INT16_MIN) | (samples_gained > INT16_MAX))
            self.tx_sent_samples += len(samples_dac)
            if clipped:
                self.tx_clipped_samples += clipped
                self.tx_last_clip = time.monotonic()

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
                    self.log_signal.emit(f"Transmission Error: {e}. Transmit Stopped.")
                    self.tx_stopped_signal.emit(threading.current_thread())
                return

            # Plot what was actually sent (gained, clipped, 12-bit), back in 16-bit counts like the other sources
            if not stop_event.is_set():
                self.tx_channel.push((samples_dac.astype(np.int32) - DAC_MIDPOINT) << BIT_SHIFT_16_TO_12)

    """
    --------------------------------------------------------------------------------------------------
    SNR and File Saving Logic
    --------------------------------------------------------------------------------------------------
    """

    def calculate_snr(self, frames, sample_rate):
        """Voice SNR in dB over the whole recording, or None if it lacks the speech and pauses to measure."""
        if not frames:
            return None

        audio_data = np.frombuffer(b''.join(frames), dtype=np.int16).astype(np.float32)
        if len(audio_data) == 0:
            return None

        snr = snr_db(frame_powers(audio_data))
        return None if snr is None else round(float(snr), 2)

    def save_to_wav(self, frames, prefix, label):
        """Asks whether to keep the finished recording (`label` names it in the prompt), then writes it."""
        if not frames:
            self.log("No Data to Save.")
            return

        # Both sources are stored as 16-bit PCM (RX already processed by process_samples).
        # The firmware samples the ADC at exactly SAMPLE_RATE. A lower measured arrival rate means samples were
        # lost, not slower sampling; writing it into the header would play the audio slow (deep and muffled)
        sample_rate = SAMPLE_RATE
        snr_value = self.calculate_snr(frames, sample_rate)
        if snr_value is None:
            snr_text = "SNR N/A (Needs Speech With Pauses)"
        else:
            rating = "Excellent" if snr_value > 30 else "Good" if snr_value > 15 else "Poor"
            snr_text = f"SNR {snr_value:.1f} dB ({rating})"

        duration = sum(len(f) for f in frames) / BYTES_PER_SAMPLE / CHANNELS / sample_rate
        reply = QMessageBox.question(
            self, "Save Recording",
            f"Save the {label} recording?\n\n{self._format_time(duration)}  ·  {snr_text}",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard, QMessageBox.StandardButton.Save
        )
        if reply != QMessageBox.StandardButton.Save:
            self.log(f"Discarded {label} Recording")
            return

        # Saves Audio into Separate Folder to not Clutter Folder
        os.makedirs(RECORDING_DIRECTORY, exist_ok=True)
        base = os.path.join(RECORDING_DIRECTORY, f"{prefix}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}")
        # Two recordings stopped within the same second would otherwise overwrite each other
        filename, copy = f"{base}.wav", 2
        while os.path.exists(filename):
            filename, copy = f"{base}_{copy}.wav", copy + 1

        try:
            audio_bytes = b''.join(frames)

            with wave.open(filename, 'wb') as wf:
                wf.setnchannels(CHANNELS)
                wf.setsampwidth(BYTES_PER_SAMPLE)
                wf.setframerate(sample_rate)
                wf.writeframes(audio_bytes)

            # Selecting the new file loads it, which would cut off a recording that is playing
            self.refresh_recordings(select_path=None if self.is_playing else filename)
            self.log(f"Saved {os.path.basename(filename)}  ·  {snr_text}")

        except Exception as e:
            self.log(f"Error Saving WAV: {e}")

    """
    --------------------------------------------------------------------------------------------------
    Plotting Logic
    --------------------------------------------------------------------------------------------------
    """

    def update_plots(self):
        try:
            self._refresh_plots()
        except Exception as e:
            # Log each distinct error once; at 20 frames/s, logging every frame would flood the System Log
            if str(e) != self.plot_error:
                self.plot_error = str(e)
                self.log(f"Plot Error: {e}")
        finally:
            # Always schedule the next frame, or a single error would freeze the plots for the session
            if not self.closing:
                QTimer.singleShot(PLOT_INTERVAL_MS, self.update_plots)

    def _refresh_plots(self):
        # TX panel: the signal sent to the DAC while transmitting, otherwise the microphone
        if self.is_transmitting:
            clipping = time.monotonic() - self.tx_last_clip < TX_CLIP_DISPLAY_SECONDS
            self.tx_channel.refresh(SAMPLE_RATE, "Clipping" if clipping else "Transmit (DAC)",
                                    "bad" if clipping else "connected")
        else:
            self.tx_channel.refresh(SAMPLE_RATE, "Microphone" if self.is_recording_mic else None)
        # RX panel: hardware samples after the RX audio filter and gain; flags when the gain clips them
        if self.is_recording_uart and time.monotonic() - self.rx_last_clip < TX_CLIP_DISPLAY_SECONDS:
            self.rx_channel.refresh(SAMPLE_RATE, "Clipping", "bad")
        else:
            self.rx_channel.refresh(SAMPLE_RATE, "Hardware (ADC)" if self.is_recording_uart else None)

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

    # PyQt aborts the whole app on an unhandled exception in a slot, losing any recording in progress.
    # Log it to the System Log instead; worker-thread exceptions go there too
    def log_unhandled(exc_type, exc, tb):
        if sys.stderr:                          # None in a windowed .exe
            traceback.print_exception(exc_type, exc, tb)
        window.log_signal.emit(f"Unexpected Error: {exc_type.__name__}: {exc}")

    sys.excepthook = log_unhandled
    threading.excepthook = lambda args: log_unhandled(args.exc_type, args.exc_value, args.exc_traceback)
    window.show()
    sys.exit(app.exec())