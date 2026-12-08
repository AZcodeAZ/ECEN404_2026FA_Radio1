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
from copy import copy
import os
import re
import shutil
import tempfile
import wave
import zipfile
import html
import traceback
import math

import sounddevice as sd

import numpy as np
from scipy.signal import butter, iirnotch, tf2sos, sosfilt, sosfilt_zi

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QPushButton, QLineEdit, QTextEdit, QFrame,
    QMessageBox, QSizePolicy, QListWidget, QListWidgetItem, QSlider,
    QSpinBox, QDoubleSpinBox, QStyle, QStyleOptionSlider, QComboBox,
    QScrollArea, QColorDialog
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QSettings, QUrl
from PyQt6.QtGui import QFont, QPixmap, QPainter, QColor, QDesktopServices

# FFT and Spectral Visualization Imports
import pyqtgraph as pg

# ------------------------------------------------------------------------------------------------
# Color Palettes (Dark, Light, and Sepia)
# ------------------------------------------------------------------------------------------------
THEMES = {
    "Dark": {
        "bg": "#1b1f28",
        "surface": "#242935",
        "surface_alt": "#2d3341",
        "border": "#3a4152",
        "text": "#e6e9ef",
        "title": "#f5f7fa",
        "tab_selected_text": "#ffffff",
        "console_text": "#c9d1e0",
        "muted": "#9aa3b6",
        "dim": "#6e778a",
        "btn_hover": "#363d4d",
        "btn_hover_border": "#464e62",
        "btn_pressed": "#262b37",
        "scroll_handle": "#434a5c",
        "scroll_hover": "#545c70",
        "accent": "#4f8cff",
        "good": "#34d399",
        "warn": "#fbbf24",
        "bad": "#f87171",
        "trace_tx": "#22d3ee",
        "trace_rx": "#a78bfa",
        "crosshair_bg": (28, 32, 43, 230),
    },
    "Light": {
        "bg": "#f1f4f9",
        "surface": "#ffffff",
        "surface_alt": "#e4e9f2",
        "border": "#cbd5e1",
        "text": "#1e293b",
        "title": "#0f172a",
        "tab_selected_text": "#0f172a",
        "console_text": "#1e293b",
        "muted": "#475569",
        "dim": "#64748b",
        "btn_hover": "#d8e0ec",
        "btn_hover_border": "#94a3b8",
        "btn_pressed": "#cbd5e1",
        "scroll_handle": "#cbd5e1",
        "scroll_hover": "#94a3b8",
        "accent": "#2563eb",
        "good": "#059669",
        "warn": "#d97706",
        "bad": "#dc2626",
        "trace_tx": "#0284c7",
        "trace_rx": "#7c3aed",
        "crosshair_bg": (255, 255, 255, 235),
    },
    "Sepia": {
        "bg": "#efe6d5",
        "surface": "#f8f2e6",
        "surface_alt": "#e5d9c3",
        "border": "#cbbba0",
        "text": "#3b2f23",
        "title": "#261d15",
        "tab_selected_text": "#261d15",
        "console_text": "#3b2f23",
        "muted": "#6b5b49",
        "dim": "#8a7965",
        "btn_hover": "#d9cbb2",
        "btn_hover_border": "#b5a384",
        "btn_pressed": "#cbbba0",
        "scroll_handle": "#c4b396",
        "scroll_hover": "#a89678",
        "accent": "#b45309",
        "good": "#15803d",
        "warn": "#b45309",
        "bad": "#b91c1c",
        "trace_tx": "#0f766e",
        "trace_rx": "#7e22ce",
        "crosshair_bg": (248, 242, 230, 235),
    },
}

THEME_DEFAULT = "Dark"

TRACE_COLOR_PRESETS = (
    ("", "Theme Default"),
    ("#22d3ee", "Cyan"),
    ("#a78bfa", "Violet"),
    ("#34d399", "Emerald"),
    ("#fbbf24", "Amber"),
    ("#f87171", "Coral Red"),
    ("#38bdf8", "Sky Blue"),
    ("#f472b6", "Pink"),
    ("#a3e635", "Lime"),
    ("#fb923c", "Orange"),
)

pg.setConfigOptions(antialias=True)  # smoother traces; polish over raw throughput
pg.setConfigOption('background', THEMES[THEME_DEFAULT]['surface'])
pg.setConfigOption('foreground', THEMES[THEME_DEFAULT]['muted'])


# ------------------------------------------------------------------------------------------------
# Global Stylesheet Builder (supports Dark, Light, and Sepia themes)
# ------------------------------------------------------------------------------------------------
def build_stylesheet(t):
    return f"""
QMainWindow {{ background-color: {t['bg']}; }}
QDialog, QMessageBox {{ background-color: {t['surface']}; }}
QWidget {{
    color: {t['text']};
    font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
    font-size: 10pt;
}}
QToolTip {{
    background-color: {t['surface_alt']};
    color: {t['text']};
    border: 1px solid {t['border']};
    padding: 4px 8px;
}}

/* ---------- Header ---------- */
QFrame#AppHeader {{
    background-color: {t['surface']};
    border-bottom: 1px solid {t['border']};
}}
QLabel#Logo {{
    background-color: {t['accent']};
    color: #ffffff;
    border-radius: 10px;
    font-size: 11pt;
    font-weight: 700;
}}
QLabel#HeaderTitle {{ font-size: 15pt; font-weight: 600; color: {t['title']}; }}
QLabel#HeaderSubtitle {{ font-size: 9pt; color: {t['muted']}; }}

/* ---------- Tabs (segmented pills) ---------- */
QTabWidget::pane {{ border: none; top: 10px; }}
QTabWidget::tab-bar {{ left: 0px; }}
QTabBar::tab {{
    background: transparent;
    color: {t['muted']};
    padding: 8px 18px;
    margin-right: 6px;
    border-radius: 8px;
    font-weight: 600;
}}
QTabBar::tab:selected {{ background-color: {t['surface_alt']}; color: {t['tab_selected_text']}; }}
QTabBar::tab:hover:!selected {{ color: {t['text']}; }}

/* ---------- Cards ---------- */
QFrame#Card, QFrame#StatTile {{
    background-color: {t['surface']};
    border: 1px solid {t['border']};
    border-radius: 12px;
}}
QLabel#CardTitle {{ font-size: 10.5pt; font-weight: 600; color: {t['text']}; }}
QLabel#FieldLabel {{ font-size: 8pt; font-weight: 700; color: {t['muted']}; letter-spacing: 1px; }}
QLabel#StatTitle {{ font-size: 8pt; font-weight: 700; color: {t['muted']}; letter-spacing: 1px; }}
QLabel#StatValue {{ font-size: 16pt; font-weight: 600; color: {t['text']}; }}

/* ---------- Inputs ---------- */
QLineEdit {{
    background-color: {t['bg']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 9px 12px;
    color: {t['text']};
    font-family: 'Cascadia Code', 'Consolas', monospace;
    selection-background-color: {t['accent']};
}}
QLineEdit:focus {{ border: 1px solid {t['accent']}; }}
QLineEdit:disabled {{ color: {t['dim']}; }}

QSpinBox, QDoubleSpinBox {{
    background-color: {t['bg']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 7px 10px;
    color: {t['text']};
    font-family: 'Cascadia Code', 'Consolas', monospace;
    selection-background-color: {t['accent']};
}}
QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid {t['accent']}; }}

QComboBox {{
    background-color: {t['bg']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 7px 10px;
    color: {t['text']};
}}
QComboBox:focus, QComboBox:on {{ border: 1px solid {t['accent']}; }}
QComboBox QAbstractItemView {{
    background-color: {t['surface_alt']};
    border: 1px solid {t['border']};
    color: {t['text']};
    selection-background-color: rgba(79, 140, 255, 0.25);
    outline: 0;
}}
QLabel#FieldHint {{ font-size: 8.5pt; color: {t['dim']}; }}
QLabel#BodePlot {{
    background-color: {t['bg']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    color: {t['dim']};
    font-size: 8.5pt;
}}
QScrollArea#ConfigScroll, QWidget#ConfigContent {{ background: transparent; }}

QTextEdit {{
    background-color: {t['bg']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 8px;
    color: {t['console_text']};
    font-family: 'Cascadia Code', 'Consolas', 'Courier New', monospace;
    font-size: 9pt;
}}

/* ---------- Buttons ---------- */
QPushButton {{
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 9px 18px;
    font-weight: 600;
    color: {t['text']};
    background-color: {t['surface_alt']};
}}
QPushButton:hover {{ background-color: {t['btn_hover']}; border-color: {t['btn_hover_border']}; }}
QPushButton:pressed {{ background-color: {t['btn_pressed']}; }}
QPushButton:disabled {{
    background-color: transparent;
    border: 1px dashed {t['border']};
    color: {t['dim']};
}}

QPushButton[state="go"]     {{ background-color: #16a34a; border-color: #16a34a; color: #ffffff; }}
QPushButton[state="go"]:hover     {{ background-color: #15803d; }}
QPushButton[state="stop"]   {{ background-color: #dc2626; border-color: #dc2626; color: #ffffff; }}
QPushButton[state="stop"]:hover   {{ background-color: #b91c1c; }}
QPushButton[state="accent"] {{ background-color: {t['accent']}; border-color: {t['accent']}; color: #ffffff; }}
QPushButton[state="accent"]:hover {{ opacity: 0.9; }}

QPushButton[state="go"]:disabled,
QPushButton[state="stop"]:disabled,
QPushButton[state="accent"]:disabled {{
    background-color: transparent;
    border: 1px dashed {t['border']};
    color: {t['dim']};
}}

QPushButton#ActionButton {{ padding: 14px 18px; font-size: 10pt; }}
QPushButton#CompactButton {{ padding: 7px 12px; font-size: 9pt; }}
QPushButton#GhostButton {{
    background: transparent;
    border: none;
    color: {t['muted']};
    padding: 4px 10px;
    font-size: 9pt;
}}
QPushButton#GhostButton:hover {{ color: {t['text']}; background-color: {t['surface_alt']}; }}
QPushButton#GhostButton:disabled {{ color: {t['dim']}; background: transparent; }}

/* ---------- Status pill ---------- */
QLabel#StatusPill {{
    padding: 6px 14px;
    border-radius: 14px;
    font-weight: 600;
    font-size: 9pt;
    background-color: {t['surface_alt']};
    border: 1px solid {t['border']};
    color: {t['muted']};
}}
QLabel#StatusPill[state="connected"] {{
    background-color: rgba(52, 211, 153, 0.14);
    border: 1px solid rgba(52, 211, 153, 0.45);
    color: {t['good']};
}}
QLabel#StatusPill[state="bad"] {{
    background-color: rgba(248, 113, 113, 0.14);
    border: 1px solid rgba(248, 113, 113, 0.45);
    color: {t['bad']};
}}

/* ---------- Recordings list + player ---------- */
QListWidget {{
    background-color: {t['bg']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 4px;
    outline: 0;
}}
QListWidget::item {{ padding: 8px 10px; border-radius: 6px; color: {t['text']}; }}
QListWidget::item:selected {{ background-color: rgba(79, 140, 255, 0.20); color: {t['title']}; }}
QListWidget::item:hover:!selected {{ background-color: {t['surface_alt']}; }}
QListWidget::item:disabled {{ color: {t['dim']}; }}

QLabel#PlayerTitle {{ font-size: 11pt; font-weight: 600; color: {t['text']}; }}
QLabel#PlayerTime {{ font-family: 'Cascadia Code', 'Consolas', monospace; color: {t['muted']}; font-size: 9pt; }}
QLabel#ReportSummary {{
    background-color: {t['bg']};
    border: 1px solid {t['border']};
    border-radius: 8px;
    padding: 8px 12px;
    color: {t['text']};
    font-family: 'Cascadia Code', 'Consolas', monospace;
    font-size: 8.5pt;
}}

QSlider::groove:horizontal {{ height: 4px; background: {t['border']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {t['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: #ffffff;
    border: 2px solid {t['accent']};
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 7px;
}}
QSlider::handle:horizontal:disabled {{ background: {t['dim']}; border-color: {t['dim']}; }}

/* ---------- Scrollbars ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['scroll_handle']}; border-radius: 3px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {t['scroll_hover']}; }}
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
RX_CAPTURE = "RX_ADC_Received"                              # File-Name Prefix of the Received (ADC) Capture in a Session
MIC_CAPTURE = "TX_Microphone"                               # File-Name Prefix of the Transmit Microphone Capture in a Session
SESSION_PREFIX = "Radio1_Session_"                          # Session ZIP Name: Radio1_Session_<timestamp>.zip
SESSION_DIAGNOSTICS_TITLE = "SESSION DIAGNOSTICS (firmware and audio counters)"  # Heading of the System Log Copy Inside Each .txt Report
CHANNELS = 1                                                # Mono Audio
DTYPE = 'int16'                                             # 16-bit PCM
ADC_MIDPOINT = 2048                                         # 12-bit ADC Midpoint Value
BIT_SHIFT_16_TO_12 = 4                                      # Shift Right/Left by 4 to Convert Between 16-bit and 12-bit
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
# Digital filters (applied on the PC; the firmware only streams the raw, unfiltered ADC/DAC signal).
# The filter designs live in DIGITAL_FILTERS below; these tuples choose which ones each menu offers.
RX_FILTER_KEYS = ("raw", "hp_120", "hp_300", "lp_3400", "lp_5000", "lp_8000",
                  "bp_voice", "bp_wide", "notch_60", "notch_120", "notch_4915")
TX_FILTER_KEYS = ("raw", "hp_120", "hp_300", "lp_3400", "lp_5000", "bp_voice", "bp_wide")
RX_FILTER_DEFAULT = "raw"                                   # Default RX Filter (Raw = No Filter)
TX_FILTER_DEFAULT = "raw"                                   # Default TX Filter (Raw = No Filter)
FILTER_ORDER = 4                                            # Butterworth Order (Steepness of the Filter Edges)
RAW_FILTER_KEY = "raw"                                      # Key of the Pass-Through Entry
BODE_PLOT_DIRECTORY = "bode_plots"                          # Bode Plot Images, One per Filter (rx_<key>.png, tx_<key>.png, e.g. rx_bp_voice.png)
BODE_PLOT_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.bmp')    # Image Types Searched For, in Order
BODE_PLOT_HEIGHT = 220                                      # Height of the Bode Plot Previews in the Settings Tab
RX_STATS_INTERVAL = 0.5                                     # Seconds Between ADC Level Summaries Added to the Session Diagnostics
FIRMWARE_SYNC_BYTES = b'\xAA\x55'                           # Sync Bytes for UART Transmission (from Firmware)
FIRMWARE_MAX_PACKET_SAMPLES = 480                           # CPP Firmware Max Packet Size (480 samples at 48kHz = 10ms)
DAC_MIDPOINT = 2048                                         # Midpoint for 12-bit DAC (0-4095)
DAC_MAX_CODE = 4095                                         # Maximum Code for 12-bit DAC
TX_GAIN = 1.0                                               # Induced Gain for TX Samples
TX_GAIN_MIN, TX_GAIN_MAX = 0.0, 8.0                         # Hard Cap (+18 dB) Prevents Severe Harmonic Distortion
RX_GAIN = 1.0                                               # Digital Gain Applied to Received Samples (Plot, Playback, WAV)
RX_GAIN_MIN, RX_GAIN_MAX = 0.0, 8.0                         # Hard Cap (+18 dB) Prevents Noise-Floor Static Amplification
RX_AUTO_GAIN_DEFAULT = False                                # RX Gain Mode: False = Manual (RX Gain Spin), True = Auto
RX_AGC_TARGET = 5000                                        # Auto Gain Aims the Voice at This RMS (16-bit Counts, ~-16 dBFS)
RX_AGC_MIN_GAIN, RX_AGC_MAX_GAIN = 0.25, 8.0                # Bounded AGC Range (Prevents Boosting Silence Into Static)
RX_AGC_GATE_LEVEL = 140                                     # RMS Threshold (~9 ADC LSBs) Below Which RX Counts as Silence
RX_AGC_GATE_FLOOR = 0.1                                     # Silence Is Turned Down to This (-20 dB) Instead of Being Amplified
RX_AGC_ATTACK, RX_AGC_RELEASE = 0.01, 0.3                   # Level Detector Time Constants (s): Follows Rises Fast, Falls Slowly
RX_AGC_GAIN_DOWN, RX_AGC_GAIN_UP = 0.05, 0.5                # Gain Time Constants (s): Turns Down Fast (Avoids Clipping), Up Slowly
RX_AGC_GATE_OPEN, RX_AGC_GATE_CLOSE = 0.005, 0.25           # Gate Time Constants (s): Opens at Once, Closes Gently Between Words
RX_AGC_DC_TIME = 0.5                                        # DC Offset Tracking Time Constant (s), So Offset Isn't Counted as Voice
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
SNR_SIGNAL_BINS = 4                                         # Bins Either Side of the Peak Counted as Signal (Blackman-Harris Main Lobe)
SNR_GUARD_BINS = 10                                         # Bins Either Side of the Peak/Harmonic Excluded From the Noise Sum
SNR_DC_BINS = 5                                             # Lowest Bins Ignored: DC and Its Window Main Lobe Are Not Noise
SNR_MAX_HARMONIC = 10                                       # Harmonics 2f0..10f0 Excluded From Noise Floor (Separates True SNR from SINAD)
SNR_SAVE_SECONDS = 0.5                                      # Saved-WAV SNR Averages FFT Frames Over the Recording's Last 0.5 s, Like the Live Readout
FULL_DUPLEX_DEFAULT = False                                 # Half Duplex Matches the Radio; Full Duplex Is for Loopback Demos
RX_MONITOR_DEFAULT = False                                  # Play Received Audio While Receiving; Off, as Speakers Feed Back Into the Mic
RX_MONITOR_MAX_LATENCY = 0.2                                # Seconds of RX Audio Queued for Playback Before the Oldest Is Dropped
STAT_COLUMN_WIDTH = 170                                     # Width of the Stat Tile Column Beside Each TX / RX Plot Pair
HANN_WINDOW = np.hanning(FFT_SIZE)                          # Pre-Computed Window for the Plotted Spectrum


def blackman_harris(n):
    """4-term Blackman-Harris window (periodic). Its -92 dB sidelobes keep a tone's leakage below even a
    16-bit noise floor; a Hann window's leakage alone caps the measurable SNR near 66 dB."""
    k = 2 * np.pi * np.arange(n) / n
    return 0.35875 - 0.48829 * np.cos(k) + 0.14128 * np.cos(2 * k) - 0.01168 * np.cos(3 * k)


SNR_WINDOW = blackman_harris(FFT_SIZE)
SNR_WINDOW_SQ_SUM = float(np.sum(SNR_WINDOW ** 2))


def analyze_tone_metrics(segment, sample_rate=SAMPLE_RATE):
    """Computes single-tone spectral quality metrics using a 4-term Blackman-Harris window:
      - snr_db:           True Signal-to-Noise Ratio (harmonics 2f0..10f0 excluded from noise floor)
      - sinad_db:         Signal-to-Noise-and-Distortion Ratio (harmonics included as distortion)
      - thd_pct / thd_db: Total Harmonic Distortion across 2f0..10f0 (Nyquist-folded if needed)
      - sfdr_db:          Spurious-Free Dynamic Range (fundamental peak vs. strongest non-fundamental bin, dBc)
      - enob:             Effective Number of Bits = (SINAD - 1.76) / 6.02
      - noise_floor_dbfs: Integrated wideband noise floor in dBFS (re full-scale sine wave)
      - fundamental_hz:   Sub-bin interpolated fundamental frequency (Hz)
    Returns None if no tone above SNR_DC_BINS or zero noise floor is present."""
    n = len(segment)
    if n < 16:
        return None
    segment = segment - np.mean(segment)
    if n == FFT_SIZE:
        window = SNR_WINDOW
        win_sq_sum = SNR_WINDOW_SQ_SUM
    else:
        window = blackman_harris(n)
        win_sq_sum = float(np.sum(window ** 2))

    power = np.abs(np.fft.rfft(segment * window)) ** 2
    num_bins = len(power)
    # Find the tone before blanking the DC bins, so a tone hiding there isn't swapped for a lesser one.
    # A tone that low can't be separated from DC drift, so there is no SNR to report.
    peak_bin = int(np.argmax(power))
    if peak_bin < SNR_DC_BINS:
        return None

    sig_start = max(0, peak_bin - SNR_SIGNAL_BINS)
    sig_end = min(num_bins, peak_bin + SNR_SIGNAL_BINS + 1)
    signal_power = float(np.sum(power[sig_start:sig_end]))
    sig_bin_count = sig_end - sig_start
    if signal_power <= 0:
        return None

    # Sub-bin parabolic interpolation on log-power for accurate harmonic tracking
    offset = 0.0
    if 0 < peak_bin < num_bins - 1 and power[peak_bin - 1] > 0 and power[peak_bin] > 0 and power[peak_bin + 1] > 0:
        left = float(np.log(power[peak_bin - 1]))
        center = float(np.log(power[peak_bin]))
        right = float(np.log(power[peak_bin + 1]))
        curvature = left - 2.0 * center + right
        if curvature < 0:
            offset = 0.5 * (left - right) / curvature
    exact_peak_bin = peak_bin + offset
    fundamental_hz = exact_peak_bin * sample_rate / n

    # SINAD noise+distortion mask: excludes only DC and the fundamental guard region
    sinad_mask = np.ones(num_bins, dtype=bool)
    sinad_mask[:SNR_DC_BINS] = False
    sinad_mask[max(0, peak_bin - SNR_GUARD_BINS): min(num_bins, peak_bin + SNR_GUARD_BINS + 1)] = False
    sinad_counted = int(np.count_nonzero(sinad_mask))
    if sinad_counted == 0:
        return None

    sinad_raw_power = float(np.sum(power[sinad_mask]))
    if sinad_raw_power <= 0:
        return None
    sinad_noise_power = sinad_raw_power * (num_bins - sig_bin_count) / sinad_counted
    sinad_val = 10.0 * np.log10(signal_power / sinad_noise_power)

    # Pure SNR mask: also excludes harmonic bins (2f0..10f0, Nyquist-folded) so distortion isn't miscounted as noise
    pure_mask = sinad_mask.copy()
    harm_mask = np.zeros(num_bins, dtype=bool)
    nyq = num_bins - 1
    for h in range(2, SNR_MAX_HARMONIC + 1):
        folded = (h * exact_peak_bin) % (2 * nyq)
        if folded > nyq:
            folded = 2 * nyq - folded
        h_bin = int(round(folded))
        if h_bin >= SNR_DC_BINS and abs(h_bin - peak_bin) > SNR_GUARD_BINS:
            pure_mask[max(0, h_bin - SNR_GUARD_BINS): min(num_bins, h_bin + SNR_GUARD_BINS + 1)] = False
            harm_mask[max(0, h_bin - SNR_SIGNAL_BINS): min(num_bins, h_bin + SNR_SIGNAL_BINS + 1)] = True

    pure_counted = int(np.count_nonzero(pure_mask))
    if pure_counted == 0:
        pure_mask = sinad_mask
        pure_counted = sinad_counted

    pure_raw_power = float(np.sum(power[pure_mask]))
    if pure_raw_power <= 0:
        return None
    pure_noise_power = pure_raw_power * (num_bins - sig_bin_count) / pure_counted
    snr_val = 10.0 * np.log10(signal_power / pure_noise_power)

    # THD across harmonics 2..10 (with expected noise floor per bin subtracted)
    harm_bins = int(np.count_nonzero(harm_mask))
    if harm_bins > 0:
        noise_per_bin = pure_noise_power / max(1, num_bins - sig_bin_count)
        harm_power = max(0.0, float(np.sum(power[harm_mask])) - noise_per_bin * harm_bins)
    else:
        harm_power = 0.0
    thd_ratio = np.sqrt(harm_power / signal_power) if harm_power > 0 else 0.0
    thd_pct = float(100.0 * thd_ratio)
    thd_db = float(10.0 * np.log10(harm_power / signal_power)) if harm_power > 0 else None

    # Spurious-Free Dynamic Range (SFDR, dBc)
    max_spur = float(np.max(power[sinad_mask]))
    sfdr_db = float(10.0 * np.log10(power[peak_bin] / max_spur)) if max_spur > 0 else None

    # Effective Number of Bits (ENOB)
    enob = float((sinad_val - 1.76) / 6.02)

    # Wideband noise floor in dBFS (relative to full-scale sine wave RMS = 32768 / sqrt(2))
    noise_rms_counts = np.sqrt(pure_noise_power / max(1e-12, 0.5 * n * win_sq_sum))
    noise_floor_dbfs = float(20.0 * np.log10(max(noise_rms_counts, 1e-12) / (32768.0 / np.sqrt(2.0))))

    return {
        "snr_db": float(snr_val),
        "sinad_db": float(sinad_val),
        "thd_pct": thd_pct,
        "thd_db": thd_db,
        "sfdr_db": sfdr_db,
        "enob": enob,
        "noise_floor_dbfs": noise_floor_dbfs,
        "fundamental_hz": float(fundamental_hz),
    }


def snr_db(segment):
    """True SNR (in dB, harmonics excluded) of the strongest tone in a segment, or None if not measurable.
    Shared by the live readout and the saved-WAV calculation so the two always agree."""
    metrics = analyze_tone_metrics(segment)
    return metrics["snr_db"] if metrics is not None else None


def analyze_recording(audio_data, sample_rate):
    """Computes frame-by-frame frequency, SNR, distortion (THD/SINAD/SFDR/ENOB), level, and spectral
    metrics across a 16-bit mono recording. Returns a dict of summary statistics (or None if empty)."""
    if audio_data is None or len(audio_data) == 0 or sample_rate <= 0:
        return None

    samples = np.asarray(audio_data, dtype=np.float64)
    total_samples = len(samples)
    duration = total_samples / sample_rate

    dc_offset = float(np.mean(samples))
    ac_samples = samples - dc_offset
    peak_counts = float(np.max(np.abs(samples)))
    peak_ac_counts = float(np.max(np.abs(ac_samples)))
    rms_counts = float(np.sqrt(np.mean(ac_samples ** 2)))
    peak_dbfs = 20.0 * np.log10(max(peak_counts, 1e-12) / 32768.0)
    rms_dbfs = 20.0 * np.log10(max(rms_counts, 1e-12) / 32768.0)
    crest_db = 20.0 * np.log10(peak_ac_counts / rms_counts) if rms_counts > 0 else None
    clipped_count = int(np.count_nonzero((samples <= INT16_MIN) | (samples >= INT16_MAX)))
    clipped_pct = 100.0 * clipped_count / total_samples

    # Frame-by-frame analysis (50% overlap when longer than FFT_SIZE)
    if total_samples <= FFT_SIZE:
        starts = [0]
        frame_len = total_samples
    else:
        hop = FFT_SIZE // 2
        starts = list(range(0, total_samples - FFT_SIZE + 1, hop))
        if starts[-1] + FFT_SIZE < total_samples:
            starts.append(total_samples - FFT_SIZE)
        frame_len = FFT_SIZE

    win_hann = HANN_WINDOW if frame_len == FFT_SIZE else np.hanning(frame_len)
    win_sum = float(np.sum(win_hann))

    dominant_freqs = []     # (freq_hz, time_s)
    peak_mags_db = []       # (mag_db, time_s)
    frame_snrs = []         # (snr_val, time_s)
    frame_sinads = []
    frame_thds = []
    frame_sfdrs = []
    frame_enobs = []
    frame_noise_floors = []
    frame_rms_vals = []
    power_accum = np.zeros(frame_len // 2 + 1, dtype=np.float64)

    for idx in starts:
        seg = samples[idx:idx + frame_len]
        t_sec = (idx + frame_len / 2.0) / sample_rate
        seg_ac = seg - np.mean(seg)
        frame_rms_vals.append(float(np.sqrt(np.mean(seg_ac ** 2))))

        fft_linear = np.abs(np.fft.rfft(seg_ac * win_hann))
        fft_amp = 2.0 * fft_linear / win_sum
        fft_db = 20.0 * np.log10(fft_amp + 1e-12)
        power_accum += fft_amp ** 2

        if len(fft_linear) > SNR_DC_BINS and np.max(fft_linear[SNR_DC_BINS:]) > 0:
            peak_bin = int(SNR_DC_BINS + np.argmax(fft_linear[SNR_DC_BINS:]))
            offset = 0.0
            peak_mag = float(fft_db[peak_bin])
            if 0 < peak_bin < len(fft_db) - 1:
                left, right = float(fft_db[peak_bin - 1]), float(fft_db[peak_bin + 1])
                curvature = left - 2.0 * peak_mag + right
                if curvature < 0:
                    offset = 0.5 * (left - right) / curvature
                    peak_mag = peak_mag - 0.25 * (left - right) * offset
            freq_hz = (peak_bin + offset) * sample_rate / frame_len
            dominant_freqs.append((freq_hz, t_sec))
            peak_mags_db.append((peak_mag, t_sec))

        tone = analyze_tone_metrics(seg, sample_rate)
        if tone is not None:
            frame_snrs.append((tone["snr_db"], t_sec))
            frame_sinads.append(tone["sinad_db"])
            frame_thds.append(tone["thd_pct"])
            if tone["sfdr_db"] is not None:
                frame_sfdrs.append(tone["sfdr_db"])
            frame_enobs.append(tone["enob"])
            frame_noise_floors.append(tone["noise_floor_dbfs"])

    # Tail SNR (matches live readout at the end of the recording)
    tail = samples[-max(FFT_SIZE, int(SNR_SAVE_SECONDS * sample_rate)):]
    tail_starts = range(len(tail) % FFT_SIZE, len(tail) - FFT_SIZE + 1, FFT_SIZE) or [0]
    tail_snrs = [s for s in (snr_db(tail[i:i + FFT_SIZE]) for i in tail_starts) if s is not None]
    tail_snr_mean = float(np.mean(tail_snrs)) if tail_snrs else None

    # Active-vs-Silence Segmental SNR (useful for speech/modulated recordings with pauses)
    voice_snr_db = None
    if len(frame_rms_vals) >= 4:
        rms_arr = np.asarray(frame_rms_vals)
        noise_est = float(np.percentile(rms_arr, 15))
        active_frames = rms_arr[rms_arr > max(noise_est * 2.0, 10.0)]
        if len(active_frames) > 0 and noise_est > 0:
            sig_rms = float(np.sqrt(np.mean(active_frames ** 2)))
            if sig_rms > noise_est:
                voice_snr_db = float(20.0 * np.log10(sig_rms / noise_est))

    # Active spectral bandwidth (-20 dB relative to strongest spectral bin across recording)
    avg_spec_db = 10.0 * np.log10(power_accum / max(1, len(starts)) + 1e-24)
    freqs_axis = np.fft.rfftfreq(frame_len, d=1.0 / sample_rate)
    valid_bins = np.where(freqs_axis >= FREQ_PLOT_MIN_HZ)[0]
    band_low_hz, band_high_hz = None, None
    if len(valid_bins) > 0:
        max_spec = float(np.max(avg_spec_db[valid_bins]))
        if max_spec > -60.0:
            active_bins = valid_bins[avg_spec_db[valid_bins] >= (max_spec - 20.0)]
            if len(active_bins) > 0:
                band_low_hz = float(freqs_axis[active_bins[0]])
                band_high_hz = float(freqs_axis[active_bins[-1]])

    stats = {
        "total_samples": total_samples,
        "duration_s": duration,
        "sample_rate": sample_rate,
        "frames_analyzed": len(starts),
        "dc_offset": dc_offset,
        "peak_counts": peak_counts,
        "peak_pct": 100.0 * peak_counts / 32768.0,
        "peak_dbfs": peak_dbfs,
        "rms_counts": rms_counts,
        "rms_dbfs": rms_dbfs,
        "crest_db": crest_db,
        "clipped_count": clipped_count,
        "clipped_pct": clipped_pct,
        "band_low_hz": band_low_hz,
        "band_high_hz": band_high_hz,
        "tail_snr_db": tail_snr_mean,
        "voice_snr_db": voice_snr_db,
        "mean_sinad_db": float(np.mean(frame_sinads)) if frame_sinads else None,
        "mean_thd_pct": float(np.mean(frame_thds)) if frame_thds else None,
        "mean_sfdr_db": float(np.mean(frame_sfdrs)) if frame_sfdrs else None,
        "mean_enob": float(np.mean(frame_enobs)) if frame_enobs else None,
        "mean_noise_floor_dbfs": float(np.mean(frame_noise_floors)) if frame_noise_floors else None,
    }

    if dominant_freqs:
        hi_f = max(dominant_freqs, key=lambda x: x[0])
        lo_f = min(dominant_freqs, key=lambda x: x[0])
        f_vals = np.asarray([x[0] for x in dominant_freqs], dtype=np.float64)
        mean_f = float(np.mean(f_vals))
        std_f = float(np.std(f_vals))
        stats["highest_freq_hz"] = hi_f[0]
        stats["highest_freq_time"] = hi_f[1]
        stats["lowest_freq_hz"] = lo_f[0]
        stats["lowest_freq_time"] = lo_f[1]
        stats["mean_freq_hz"] = mean_f
        stats["median_freq_hz"] = float(np.median(f_vals))
        stats["freq_std_hz"] = std_f
        stats["freq_drift_ppm"] = float(1e6 * std_f / mean_f) if mean_f > 0 else None
    else:
        stats["highest_freq_hz"] = None
        stats["highest_freq_time"] = None
        stats["lowest_freq_hz"] = None
        stats["lowest_freq_time"] = None
        stats["mean_freq_hz"] = None
        stats["median_freq_hz"] = None
        stats["freq_std_hz"] = None
        stats["freq_drift_ppm"] = None

    if peak_mags_db:
        hi_m = max(peak_mags_db, key=lambda x: x[0])
        lo_m = min(peak_mags_db, key=lambda x: x[0])
        stats["highest_mag_db"] = hi_m[0]
        stats["highest_mag_time"] = hi_m[1]
        stats["lowest_mag_db"] = lo_m[0]
        stats["lowest_mag_time"] = lo_m[1]
    else:
        stats["highest_mag_db"] = None
        stats["highest_mag_time"] = None
        stats["lowest_mag_db"] = None
        stats["lowest_mag_time"] = None

    if frame_snrs:
        hi_s = max(frame_snrs, key=lambda x: x[0])
        lo_s = min(frame_snrs, key=lambda x: x[0])
        s_vals = [x[0] for x in frame_snrs]
        stats["highest_snr_db"] = hi_s[0]
        stats["highest_snr_time"] = hi_s[1]
        stats["lowest_snr_db"] = lo_s[0]
        stats["lowest_snr_time"] = lo_s[1]
        stats["mean_snr_db"] = float(np.mean(s_vals))
        stats["median_snr_db"] = float(np.median(s_vals))
    else:
        stats["highest_snr_db"] = None
        stats["highest_snr_time"] = None
        stats["lowest_snr_db"] = None
        stats["lowest_snr_time"] = None
        stats["mean_snr_db"] = None
        stats["median_snr_db"] = None

    return stats


def format_analysis_report(wav_path, stats, context=None):
    """Formats the recording analysis dictionary into a clean human-readable .txt report."""
    wav_name = os.path.basename(wav_path)
    file_kb = os.path.getsize(wav_path) / 1024.0 if os.path.exists(wav_path) else 0.0
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    dur = stats["duration_s"]
    dur_fmt = f"{int(dur // 60)}:{dur % 60:05.2f} ({dur:.3f} s)"

    def snr_rating(val):
        if val is None:
            return "N/A"
        return "Excellent" if val > 30 else "Good" if val > 15 else "Poor"

    lines = [
        "================================================================================",
        "                        RADIO USER INTERFACE - SIGNAL REPORT                    ",
        "================================================================================",
        f"WAV File          : {wav_name}",
        f"Report Generated  : {now_str}",
        f"Duration          : {dur_fmt}",
        f"Sample Rate       : {stats['sample_rate']:,} Hz  (1 ch, 16-bit PCM)",
        f"Total Samples     : {stats['total_samples']:,}  ({file_kb:,.1f} KB)",
        f"FFT Analysis      : {FFT_SIZE}-point frames ({stats['frames_analyzed']} frame(s) analyzed)",
        "",
        "--------------------------------------------------------------------------------",
        "FREQUENCY SUMMARY (DOMINANT TONE ACROSS FRAMES)",
        "--------------------------------------------------------------------------------",
    ]

    if stats["highest_freq_hz"] is not None:
        ppm_str = f"  ({stats['freq_drift_ppm']:.1f} ppm)" if stats.get("freq_drift_ppm") is not None else ""
        lines.extend([
            f"Highest Frequency : {stats['highest_freq_hz']:,.2f} Hz  (at t = {stats['highest_freq_time']:.2f} s)",
            f"Lowest Frequency  : {stats['lowest_freq_hz']:,.2f} Hz  (at t = {stats['lowest_freq_time']:.2f} s)",
            f"Frequency Span    : {stats['highest_freq_hz'] - stats['lowest_freq_hz']:,.2f} Hz",
            f"Mean Frequency    : {stats['mean_freq_hz']:,.2f} Hz",
            f"Median Frequency  : {stats['median_freq_hz']:,.2f} Hz",
            f"Freq Stability    : ±{stats['freq_std_hz']:.2f} Hz{ppm_str}",
        ])
    else:
        lines.append("Dominant Tone     : N/A (No AC signal detected above DC floor)")

    if stats["band_low_hz"] is not None and stats["band_high_hz"] is not None:
        lines.extend([
            f"Active Band (-20dB): {stats['band_low_hz']:,.1f} Hz  to  {stats['band_high_hz']:,.1f} Hz",
        ])

    lines.extend([
        "",
        "--------------------------------------------------------------------------------",
        "SIGNAL-TO-NOISE RATIO (SNR) & DISTORTION SUMMARY",
        "--------------------------------------------------------------------------------",
    ])

    if stats["highest_snr_db"] is not None:
        lines.extend([
            f"Highest SNR       : {stats['highest_snr_db']:.2f} dB  ({snr_rating(stats['highest_snr_db'])}, at t = {stats['highest_snr_time']:.2f} s)",
            f"Lowest SNR        : {stats['lowest_snr_db']:.2f} dB  ({snr_rating(stats['lowest_snr_db'])}, at t = {stats['lowest_snr_time']:.2f} s)",
            f"SNR Spread        : {stats['highest_snr_db'] - stats['lowest_snr_db']:.2f} dB",
            f"Average (Mean) SNR: {stats['mean_snr_db']:.2f} dB  ({snr_rating(stats['mean_snr_db'])}, harmonics 2f..10f excluded)",
            f"Median SNR        : {stats['median_snr_db']:.2f} dB",
        ])
        if stats["tail_snr_db"] is not None:
            lines.append(f"End-of-Clip SNR   : {stats['tail_snr_db']:.2f} dB  (last {SNR_SAVE_SECONDS:.1f} s)")
        if stats.get("mean_sinad_db") is not None:
            lines.append(f"Average SINAD     : {stats['mean_sinad_db']:.2f} dB  (signal vs. noise + harmonics)")
        if stats.get("mean_thd_pct") is not None:
            thd_db = 20.0 * np.log10(max(stats["mean_thd_pct"] / 100.0, 1e-12))
            lines.append(f"Average THD       : {stats['mean_thd_pct']:.3f}%  ({thd_db:.2f} dB, harmonics 2f..10f)")
        if stats.get("mean_sfdr_db") is not None:
            lines.append(f"Average SFDR      : {stats['mean_sfdr_db']:.2f} dBc  (strongest spur margin)")
        if stats.get("mean_enob") is not None:
            lines.append(f"Effective Bits    : {stats['mean_enob']:.2f} ENOB  (12-bit hardware reference)")
        if stats.get("mean_noise_floor_dbfs") is not None:
            lines.append(f"Noise Floor       : {stats['mean_noise_floor_dbfs']:.2f} dBFS  (wideband integrated)")
    else:
        lines.append("Tone SNR Metrics  : N/A (No measurable single tone above noise floor)")

    if stats.get("voice_snr_db") is not None:
        lines.append(f"Segmental SNR     : {stats['voice_snr_db']:.2f} dB  (active speech/signal vs. quiet frames)")

    lines.extend([
        "",
        "--------------------------------------------------------------------------------",
        "AMPLITUDE, POWER & SIGNAL QUALITY",
        "--------------------------------------------------------------------------------",
    ])

    if stats["highest_mag_db"] is not None:
        lines.extend([
            f"Highest Spectral Peak : {stats['highest_mag_db']:.2f} dB re 1 count  (at t = {stats['highest_mag_time']:.2f} s)",
            f"Lowest Spectral Peak  : {stats['lowest_mag_db']:.2f} dB re 1 count  (at t = {stats['lowest_mag_time']:.2f} s)",
        ])

    crest_str = f"{stats['crest_db']:.2f} dB" if stats["crest_db"] is not None else "N/A"
    lines.extend([
        f"Peak Amplitude        : {stats['peak_counts']:,.0f} counts  ({stats['peak_pct']:.1f}% FS / {stats['peak_dbfs']:.2f} dBFS)",
        f"RMS Level             : {stats['rms_counts']:,.1f} counts  ({stats['rms_dbfs']:.2f} dBFS)",
        f"Crest Factor          : {crest_str}",
        f"DC Offset             : {stats['dc_offset']:+.1f} counts",
        f"Clipped Samples       : {stats['clipped_count']:,}  ({stats['clipped_pct']:.3f}%)",
    ])

    if context:
        lines.extend([
            "",
            "--------------------------------------------------------------------------------",
            "CAPTURE CONFIGURATION",
            "--------------------------------------------------------------------------------",
        ])
        for key, val in context.items():
            lines.append(f"{key:<22}: {val}")

    lines.append("================================================================================")
    return "\n".join(lines) + "\n"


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

    def __init__(self, ui, title, trace_key):
        self.ui = ui                    # Window: Shared Card/Plot Builders and the Display Settings
        self.trace_key = trace_key      # "trace_tx" or "trace_rx"
        self.buffer = np.zeros(FFT_SIZE)
        self.idx = 0
        self.full = False               # False Until a Full FFT Frame Has Arrived Since the Last Clear
        self.lock = threading.Lock()
        self.active = False             # True While a Source Feeds This Panel (Prevents Redundant Resets)
        self.snr_history = []
        self.snr_color = None           # Last Color Applied to the SNR Tile (avoids redundant restyles)
        self.source_state = None        # Last Source Pill State (avoids redundant restyles)
        self.sample_rate = SAMPLE_RATE
        # Pre-Computed X Axes (pyqtgraph setData wants x+y each update)
        self.time_x_axis = np.arange(TIME_PLOT_SAMPLES) / SAMPLE_RATE   # seconds, so pyqtgraph auto-formats ms/us
        # Bin 0 (DC) is left off: the frequency axis is logarithmic and log(0) is undefined
        self.freq_x_axis = np.linspace(0, SAMPLE_RATE / 2, FFT_SIZE // 2 + 1)[1:]
        self.card = self._build(title)

    def _build(self, title):
        ui = self.ui
        t = ui.theme
        color = ui.get_trace_color(self.trace_key)
        label_style = {'color': t['muted'], 'font-size': '9pt'}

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
        self.snr_tile = snr_tile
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
        self.time_plot.setLabel('bottom', 'Time', units='s', **label_style)
        self.time_plot.setLabel('left', 'Amplitude', **label_style)
        self.time_plot.setXRange(0, TIME_PLOT_SAMPLES / SAMPLE_RATE, padding=0)
        self.line_time = self.time_plot.plot(
            self.time_x_axis, self.buffer[-TIME_PLOT_SAMPLES:],
            pen=pg.mkPen(color=color, width=1), skipFiniteCheck=True
        )
        self.time_crosshair = ui._add_crosshair(self.time_plot)
        self.time_mouse_proxy = pg.SignalProxy(
            self.time_plot.scene().sigMouseMoved, rateLimit=45,
            slot=lambda evt: ui._on_mouse_moved(evt, self.time_plot, self.time_crosshair, 'time')
        )
        body.addWidget(self.time_plot, stretch=2)

        # ---------------- Frequency Domain Plot ----------------
        self.freq_plot = pg.PlotWidget()
        ui._style_plot(self.freq_plot)
        self.freq_plot.setLabel('bottom', 'Frequency', units='Hz', **label_style)
        self.freq_plot.setLabel('left', 'Magnitude (dB)', **label_style)
        self.freq_plot.setLogMode(x=True, y=False)
        freq_axis = self.freq_plot.getAxis('bottom')
        freq_axis.enableAutoSIPrefix(False)
        minor_ticks = [m * 10 ** d for d in range(1, 5) for m in range(1, 10) if m * 10 ** d not in FREQ_PLOT_TICKS_HZ]
        freq_axis.setTicks([
            [(np.log10(f), f"{f // 1000}k" if f >= 1000 else str(f)) for f in FREQ_PLOT_TICKS_HZ],
            [(np.log10(f), "") for f in minor_ticks],
        ])
        self.freq_plot.setXRange(np.log10(FREQ_PLOT_MIN_HZ), np.log10(SAMPLE_RATE / 2), padding=0)
        fill = pg.mkColor(color)
        fill.setAlpha(30)
        self.line_freq = self.freq_plot.plot(
            self.freq_x_axis, np.full(FFT_SIZE // 2, ui.db_floor, dtype=float),
            pen=pg.mkPen(color=color, width=1),
            fillLevel=ui.db_floor, brush=pg.mkBrush(fill), skipFiniteCheck=True
        )

        # Peak marker: highlights the dominant frequency bin used for SNR
        self.peak_marker = pg.ScatterPlotItem(
            size=9, pen=pg.mkPen(t['warn'], width=1.5), brush=pg.mkBrush(t['warn']), symbol='o'
        )
        self.freq_plot.addItem(self.peak_marker)
        self.peak_label = pg.TextItem(color=t['warn'], anchor=(0.5, 1.4))
        self.peak_label.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        self.freq_plot.addItem(self.peak_label)

        self.freq_crosshair = ui._add_crosshair(self.freq_plot)
        self.freq_mouse_proxy = pg.SignalProxy(
            self.freq_plot.scene().sigMouseMoved, rateLimit=45,
            slot=lambda evt: ui._on_mouse_moved(evt, self.freq_plot, self.freq_crosshair, 'freq')
        )
        body.addWidget(self.freq_plot, stretch=3)

        self.apply_display_ranges()
        return card

    def apply_trace_color(self):
        """Updates the time and frequency trace colors (and spectral fill) immediately."""
        color = self.ui.get_trace_color(self.trace_key)
        self.line_time.setPen(pg.mkPen(color=color, width=1))
        fill = pg.mkColor(color)
        fill.setAlpha(30)
        self.line_freq.setPen(pg.mkPen(color=color, width=1))
        self.line_freq.setBrush(pg.mkBrush(fill))

    def apply_theme(self):
        """Re-applies colors to the plots, traces, markers, and crosshairs when the theme changes."""
        ui = self.ui
        t = ui.theme
        label_style = {'color': t['muted'], 'font-size': '9pt'}

        for plot in (self.time_plot, self.freq_plot):
            ui._style_plot(plot)
        self.time_plot.setLabel('bottom', 'Time', units='s', **label_style)
        self.time_plot.setLabel('left', 'Amplitude', **label_style)
        self.freq_plot.setLabel('bottom', 'Frequency', units='Hz', **label_style)
        self.freq_plot.setLabel('left', 'Magnitude (dB)', **label_style)

        self.apply_trace_color()

        self.peak_marker.setPen(pg.mkPen(t['warn'], width=1.5))
        self.peak_marker.setBrush(pg.mkBrush(t['warn']))
        self.peak_label.setColor(t['warn'])
        self.snr_color = None

        ui._style_crosshair(self.time_crosshair)
        ui._style_crosshair(self.freq_crosshair)

    def apply_display_ranges(self):
        """Applies the Settings tab's time amplitude and spectrum floor/ceiling."""
        ui = self.ui
        self.time_plot.setYRange(-ui.time_plot_amplitude, ui.time_plot_amplitude, padding=0)
        self.freq_plot.setYRange(ui.db_floor, ui.db_ceiling, padding=0)
        self.line_freq.setFillLevel(ui.db_floor)

    def push(self, samples):
        """Writes a block of samples into the circular buffer (called from the audio and TX threads)."""
        with self.lock:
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

    def clear_snr(self):
        self.snr_history.clear()
        self.snr_value.setText("—")
        self.snr_tile.setToolTip("")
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

        buffer_copy = buffer_copy - np.mean(buffer_copy)
        fft_linear = np.abs(np.fft.rfft(buffer_copy * HANN_WINDOW))
        fft_amplitude = 2 * fft_linear / np.sum(HANN_WINDOW)
        fft_result = 20 * np.log10(fft_amplitude + 1e-12)

        time_samples = buffer_copy[-TIME_PLOT_SAMPLES:]
        crossings = np.count_nonzero(np.diff(np.signbit(time_samples)))
        self.line_time.opts['antialias'] = bool(crossings <= TIME_AA_MAX_CROSSINGS)

        self.line_time.setData(self.time_x_axis, time_samples)
        self.line_freq.setData(self.freq_x_axis, fft_result[1:])   # DC bin dropped for the log axis

        if buffer_full and len(fft_linear) > SNR_DC_BINS and np.any(fft_linear[SNR_DC_BINS:]):
            peak_bin = int(SNR_DC_BINS + np.argmax(fft_linear[SNR_DC_BINS:]))
            tone_metrics = analyze_tone_metrics(buffer_copy, sample_rate)

            if tone_metrics is not None:
                live_snr = tone_metrics["snr_db"]
                self.snr_history.append(live_snr)
                if len(self.snr_history) > 10:
                    self.snr_history.pop(0)
                smoothed_snr = float(np.mean(self.snr_history))

                t = self.ui.theme
                color = t['good'] if smoothed_snr > 30 else t['warn'] if smoothed_snr > 15 else t['bad']
                self.snr_value.setText(f"{smoothed_snr:.1f} dB")
                if color != self.snr_color:
                    self.snr_value.setStyleSheet(f"color: {color};")
                    self.snr_color = color

                sfdr_txt = f"{tone_metrics['sfdr_db']:.1f} dBc" if tone_metrics['sfdr_db'] is not None else "N/A"
                self.snr_tile.setToolTip(
                    f"True SNR (harmonics excluded): {smoothed_snr:.2f} dB\n"
                    f"SINAD (with distortion): {tone_metrics['sinad_db']:.2f} dB\n"
                    f"THD (2f..10f): {tone_metrics['thd_pct']:.3f}%\n"
                    f"SFDR: {sfdr_txt}  ·  ENOB: {tone_metrics['enob']:.2f} bits\n"
                    f"Noise Floor: {tone_metrics['noise_floor_dbfs']:.1f} dBFS"
                )
            else:
                self.clear_snr()

            offset = 0.0
            peak_mag = fft_result[peak_bin]
            if 0 < peak_bin < len(fft_result) - 1:
                left, right = fft_result[peak_bin - 1], fft_result[peak_bin + 1]
                curvature = left - 2 * peak_mag + right
                if curvature < 0:
                    offset = 0.5 * (left - right) / curvature
                    peak_mag = peak_mag - 0.25 * (left - right) * offset
            peak_freq = (peak_bin + offset) * sample_rate / FFT_SIZE
            x_min, x_max = np.log10(FREQ_PLOT_MIN_HZ), np.log10(sample_rate / 2)
            edge = 0.01 * (x_max - x_min)
            peak_x = float(np.clip(np.log10(max(peak_freq, 1e-3)), x_min + edge, x_max - edge))
            self.peak_marker.setData([peak_x], [peak_mag])
            self.peak_label.setText(f"{peak_freq:,.0f} Hz")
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
# Digital Filters (PC side). Each entry: key -> (menu label, file-name suffix, designer(sample_rate) -> SOS or None)
# File-name suffixes may only contain letters, digits and underscores (they are matched when a session ZIP is listed).
# ------------------------------------------------------------------------------------------------
def _butter_sos(btype, edges):
    return lambda fs: butter(FILTER_ORDER, edges, btype=btype, fs=fs, output='sos')


def _notch_sos(freq, q):
    def design(fs):
        b, a = iirnotch(freq, q, fs=fs)
        return tf2sos(b, a)
    return design


DIGITAL_FILTERS = {
    "raw":        ("Raw (No Filter)",                        "Raw",                       None),
    "hp_120":     ("High-Pass 120 Hz",                       "HighPass_120Hz",            _butter_sos('highpass', 120)),
    "hp_300":     ("High-Pass 300 Hz",                       "HighPass_300Hz",            _butter_sos('highpass', 300)),
    "lp_3400":    ("Low-Pass 3.4 kHz",                       "LowPass_3400Hz",            _butter_sos('lowpass', 3400)),
    "lp_5000":    ("Low-Pass 5 kHz",                         "LowPass_5000Hz",            _butter_sos('lowpass', 5000)),
    "lp_8000":    ("Low-Pass 8 kHz",                         "LowPass_8000Hz",            _butter_sos('lowpass', 8000)),
    "bp_voice":   ("Voice Band-Pass (300 Hz - 3.4 kHz)",     "Voice_BandPass_300_3400Hz", _butter_sos('bandpass', (300, 3400))),
    "bp_wide":    ("Wide Voice Band-Pass (200 Hz - 4.0 kHz)", "WideVoice_BandPass_200_4000Hz", _butter_sos('bandpass', (200, 4000))),
    "notch_60":   ("Notch 60 Hz (Mains Hum)",                "Notch_60Hz",                _notch_sos(60.0, 30.0)),
    "notch_120":  ("Notch 120 Hz",                           "Notch_120Hz",               _notch_sos(120.0, 30.0)),
    "notch_4915": ("Notch 4.915 kHz",                        "Notch_4915Hz",              _notch_sos(4915.2, 40.0)),
}


def filter_label(key):
    return DIGITAL_FILTERS[key][0]


class DigitalFilter:
    """Streaming IIR filter. Keeps its state between blocks, so filtering a stream block by block gives the
    same result as filtering it in one piece (no clicks at packet edges). One instance per stream."""

    def __init__(self, key, sample_rate=SAMPLE_RATE):
        if key not in DIGITAL_FILTERS:
            raise ValueError(f"Unknown filter: {key}")
        self.key = key
        design = DIGITAL_FILTERS[key][2]
        self.sos = design(sample_rate) if design else None   # Raises ValueError if an edge is above Nyquist
        self.zi = None

    @property
    def is_raw(self):
        return self.sos is None

    def process(self, samples):
        if self.sos is None or len(samples) == 0:
            return samples
        if self.zi is None:
            self.zi = sosfilt_zi(self.sos) * samples[0]
        out, self.zi = sosfilt(self.sos, samples, zi=self.zi)
        return out


def write_filtered_wav_copy(source, key, target=None):
    """Writes a separately named 16-bit WAV filtered with `key`; never overwrites the input or an earlier copy."""
    if key == RAW_FILTER_KEY:
        raise ValueError("Select a filter other than Raw in Settings first.")
    with wave.open(source, "rb") as wav_in:
        rate, channels, width = wav_in.getframerate(), wav_in.getnchannels(), wav_in.getsampwidth()
        if width != BYTES_PER_SAMPLE:
            raise ValueError("Expected a 16-bit PCM WAV.")
        raw = wav_in.readframes(wav_in.getnframes())
    block = np.frombuffer(raw, dtype="<i2").reshape(-1, channels)
    out = np.empty(block.shape, dtype="<i2")
    for channel in range(channels):
        processor = DigitalFilter(key, rate)
        out[:, channel] = np.clip(np.rint(processor.process(block[:, channel].astype(np.float64))),
                                  INT16_MIN, INT16_MAX)
    if target is None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        target = f"{os.path.splitext(source)[0]}_{DIGITAL_FILTERS[key][1]}_{stamp}.wav"
    with open(target, "xb") as file_out:
        with wave.open(file_out, "wb") as wav_out:
            wav_out.setnchannels(channels)
            wav_out.setsampwidth(BYTES_PER_SAMPLE)
            wav_out.setframerate(rate)
            wav_out.writeframes(out.tobytes())
    return target


class RxAutoGain:
    """Automatic gain control with a noise gate, run once per RX packet."""

    def __init__(self, initial_gain):
        self.gain = float(np.clip(initial_gain, RX_AGC_MIN_GAIN, RX_AGC_MAX_GAIN))
        self.level = 0.0
        self.dc = None
        self.gate = RX_AGC_GATE_FLOOR
        self.applied = self.gain * self.gate

    def process(self, samples):
        n = len(samples)

        def step(time_constant):
            return 1.0 - np.exp(-n / (time_constant * SAMPLE_RATE))

        mean = float(np.mean(samples))
        self.dc = mean if self.dc is None else self.dc + step(RX_AGC_DC_TIME) * (mean - self.dc)
        samples = samples - self.dc

        rms = float(np.sqrt(np.mean(samples * samples)))
        self.level += step(RX_AGC_ATTACK if rms > self.level else RX_AGC_RELEASE) * (rms - self.level)

        voice = self.level > RX_AGC_GATE_LEVEL
        if voice:
            target = float(np.clip(RX_AGC_TARGET / self.level, RX_AGC_MIN_GAIN, RX_AGC_MAX_GAIN))
            self.gain += step(RX_AGC_GAIN_DOWN if target < self.gain else RX_AGC_GAIN_UP) * (target - self.gain)
        gate_target = 1.0 if voice else RX_AGC_GATE_FLOOR
        self.gate += step(RX_AGC_GATE_OPEN if voice else RX_AGC_GATE_CLOSE) * (gate_target - self.gate)

        total = self.gain * self.gate
        ramp = np.linspace(self.applied, total, n + 1)[1:]
        self.applied = total
        return samples * ramp


class RxMonitor:
    """Plays received (RX) samples on the default output device."""

    def __init__(self):
        self.chunks = deque()
        self.buffered = 0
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
    battery_signal = pyqtSignal(bool)
    connection_lost_signal = pyqtSignal(object)
    tx_stopped_signal = pyqtSignal(object)

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Radio User Interface")
        self.resize(1200, 900)
        self.setMinimumSize(980, 760)

        # Persistent User Preferences
        self.settings = QSettings("ArtyRadio", "RadioUI")
        saved_theme = self.settings.value("theme", THEME_DEFAULT)
        self.theme_name = saved_theme if saved_theme in THEMES else THEME_DEFAULT
        self.theme = THEMES[self.theme_name]

        saved_tx_color = str(self.settings.value("tx_trace_color", "") or "")
        saved_rx_color = str(self.settings.value("rx_trace_color", "") or "")
        self.custom_trace_colors = {
            "trace_tx": saved_tx_color if QColor(saved_tx_color).isValid() else "",
            "trace_rx": saved_rx_color if QColor(saved_rx_color).isValid() else "",
        }

        # Logic Variables
        self.serial_connection = None
        self.is_receiving = False

        # Important Variables
        self.uart_leftover = b''
        self.thread = None
        self._rx_samples = 0
        self._reset_rate = False
        self.is_recording_uart = False
        self.is_recording_mic = False
        self._mic_capture_enabled = False
        self._full_duplex_auto_mic = False
        self.mic_stream = None
        self.is_transmitting = False
        self.connected_port = None
        self.tx_queue = None
        self.tx_thread = None
        self.tx_stop_event = None
        self.tx_dropped_blocks = 0
        self.tx_sent_samples = 0
        self.tx_clipped_samples = 0
        self.tx_last_clip = 0.0
        self.mic_overflows = 0
        self.plot_error = None
        self.serial_write_lock = threading.Lock()
        self.rx_filter_key = RX_FILTER_DEFAULT
        self.tx_filter_key = TX_FILTER_DEFAULT
        self.rx_filter = DigitalFilter(self.rx_filter_key)
        self.full_duplex = FULL_DUPLEX_DEFAULT
        self.rx_monitor_enabled = RX_MONITOR_DEFAULT
        self.rx_monitor = RxMonitor()
        self.rx_gain = RX_GAIN
        self.rx_auto_gain = RX_AUTO_GAIN_DEFAULT
        self.rx_agc = None
        self.rx_last_clip = 0.0

        # Lists & Buffers for Data Collection
        self.audio_frames_uart = array('h')
        self.audio_frames_mic = []
        self.pending_sessions = []
        self.active_session = None
        self.capture_contexts = {}
        self.session_lock = threading.Lock()
        self.review_cache = None
        self.review_paths = {}
        self._rx_stats_last = time.monotonic()
        self._rx_stats_reset()

        # TX and RX Plot Panels
        self.tx_channel = None
        self.rx_channel = None

        # Recording Playback State
        self.playback_stream = None
        self.playback_data = None
        self.playback_rate = SAMPLE_RATE
        self.playback_pos = 0
        self.playback_path = None
        self.playback_ref = None
        self.is_playing = False
        self.slider_dragging = False

        # User-Adjustable Settings (Config Tab)
        self.baud_rate = BAUD_RATE
        self.tx_gain = TX_GAIN
        self.time_plot_amplitude = TIME_PLOT_AMPLITUDE
        self.db_floor = DB_FLOOR
        self.db_ceiling = DB_CEILING

        # Closing Protocol
        self.closing = False

        # Thread-safe signal connections
        self.log_signal.connect(self.log)
        self.connection_lost_signal.connect(self._on_connection_lost)
        self.tx_stopped_signal.connect(self._on_tx_stopped)
        self.battery_signal.connect(self.update_battery_state)
        self.battery_low = None

        self.setStyleSheet(build_stylesheet(self.theme))
        self.ui_setup()

    def get_trace_color(self, trace_key):
        """Returns the user-selected override color for 'trace_tx'/'trace_rx', or the active theme's default."""
        custom = self.custom_trace_colors.get(trace_key, "")
        return custom if custom else self.theme[trace_key]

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

        self.status_indicator = QLabel("●  Disconnected")
        self.status_indicator.setObjectName("StatusPill")
        self.status_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(self.status_indicator, alignment=Qt.AlignmentFlag.AlignVCenter)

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
        self._update_action_buttons()

    @staticmethod
    def _make_card(title):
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
        plot_widget.setBackground(self.theme['surface'])
        plot_widget.showGrid(x=True, y=True, alpha=0.12)
        plot_widget.setMouseEnabled(x=False, y=False)
        plot_widget.getPlotItem().hideButtons()
        plot_widget.setMenuEnabled(False)
        for axis_name in ('left', 'bottom'):
            axis = plot_widget.getAxis(axis_name)
            axis.setPen(pg.mkPen(self.theme['border']))
            axis.setTextPen(self.theme['muted'])
            axis.setTickFont(QFont("Segoe UI", 8))
        plot_widget.getAxis('left').setWidth(56)

    def setup_visuals_tab(self):
        layout = QVBoxLayout(self.tab_visuals)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(14)

        self.tx_channel = PlotChannel(self, "Transmit (TX)", "trace_tx")
        self.rx_channel = PlotChannel(self, "Receive (RX)", "trace_rx")
        for channel in (self.tx_channel, self.rx_channel):
            layout.addWidget(channel.card, stretch=1)

        self.update_plots()

    def setup_recordings_tab(self):
        layout = QHBoxLayout(self.tab_recordings)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(14)

        # ---------------- Recording List Card ----------------
        list_card, list_layout, list_header = self._make_card("Saved Recordings")

        self.save_session_btn = QPushButton("Save Recent Session")
        self.save_session_btn.setObjectName("ActionButton")
        self.save_session_btn.setProperty("state", "accent")
        self.save_session_btn.setEnabled(False)
        self.save_session_btn.clicked.connect(self.save_recent_session)

        refresh_button = QPushButton("Refresh")
        refresh_button.setObjectName("GhostButton")
        refresh_button.clicked.connect(self.refresh_recordings)
        open_folder_button = QPushButton("Open Folder")
        open_folder_button.setObjectName("GhostButton")
        open_folder_button.clicked.connect(self.open_recordings_folder)
        for button in (refresh_button, open_folder_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            list_header.addWidget(button)

        list_layout.addWidget(self.save_session_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        self.session_hint = QLabel("Stop RX and the microphone to finish a session. Its recordings and reports save together as one ZIP.")
        self.session_hint.setObjectName("FieldHint")
        self.session_hint.setWordWrap(True)
        list_layout.addWidget(self.session_hint)

        self.recordings_list = QListWidget()
        self.recordings_list.currentItemChanged.connect(self.on_recording_selected)
        self.recordings_list.itemDoubleClicked.connect(lambda _item: self.play_recording())
        list_layout.addWidget(self.recordings_list)
        layout.addWidget(list_card, stretch=2)

        # ---------------- Player & Report Card ----------------
        player_card, player_layout, _ = self._make_card("Player & Signal Report")
        layout.addWidget(player_card, stretch=3)

        self.player_title = QLabel("No recording selected")
        self.player_title.setObjectName("PlayerTitle")
        self.player_info = QLabel("Select a recording from the list, or double-click to play.")
        self.player_info.setObjectName("FieldLabel")
        player_layout.addWidget(self.player_title)
        player_layout.addWidget(self.player_info)

        # Live summary box showing Highest/Lowest Frequency, Highest/Lowest SNR, and Peak/RMS
        self.report_summary_label = QLabel(
            "Signal summary (Highest/Lowest Frequency, Highest/Lowest SNR, Peak/RMS) appears here when a file is selected."
        )
        self.report_summary_label.setObjectName("ReportSummary")
        self.report_summary_label.setWordWrap(True)
        player_layout.addWidget(self.report_summary_label)

        # Waveform preview with a playhead that follows playback
        label_style = {'color': self.theme['muted'], 'font-size': '9pt'}
        self.player_plot = pg.PlotWidget()
        self._style_plot(self.player_plot)
        self.player_plot.setLabel('bottom', 'Time', units='s', **label_style)
        self.player_plot.setYRange(-1, 1, padding=0.05)
        self.player_plot.getAxis('left').setTicks([[(-1, '-1'), (0, '0'), (1, '1')]])
        self.player_plot.setDownsampling(auto=True, mode='peak')
        self.player_plot.setClipToView(True)
        self.player_wave = self.player_plot.plot([], [], pen=pg.mkPen(color=self.get_trace_color('trace_tx'), width=1))
        self.player_playhead = pg.InfiniteLine(
            pos=0, angle=90, movable=False, pen=pg.mkPen(self.theme['warn'], width=1.5)
        )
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
        self.player_slider.valueChanged.connect(self._on_slider_value_changed)
        self.player_time = QLabel("0:00 / 0:00")
        self.player_time.setObjectName("PlayerTime")
        seek_row.addWidget(self.player_slider, stretch=1)
        seek_row.addWidget(self.player_time)
        player_layout.addLayout(seek_row)

        # Transport & Report controls
        controls_row = QHBoxLayout()
        controls_row.setSpacing(8)
        self.play_button = QPushButton("Play")
        self.play_button.setProperty("state", "accent")
        self.play_button.setMinimumWidth(100)
        self.play_button.clicked.connect(self.toggle_playback)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.stop_playback)
        self.export_txt_button = QPushButton("Open / Export .txt")
        self.export_txt_button.setToolTip("Generate and open the .txt frequency & SNR report for this recording")
        self.export_txt_button.clicked.connect(self.export_selected_report)
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self.delete_recording)
        for button in (self.play_button, self.stop_button, self.export_txt_button, self.delete_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setEnabled(False)
        controls_row.addWidget(self.play_button)
        controls_row.addWidget(self.stop_button)
        controls_row.addWidget(self.export_txt_button)
        controls_row.addStretch()
        controls_row.addWidget(self.delete_button)
        player_layout.addLayout(controls_row)

        self.filtered_wav_button = QPushButton("Save Filtered Copy")
        self.filtered_wav_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.filtered_wav_button.setEnabled(False)
        self.filtered_wav_button.clicked.connect(self.save_filtered_recording_copy)
        player_layout.addWidget(self.filtered_wav_button, alignment=Qt.AlignmentFlag.AlignLeft)

        self.playback_timer = QTimer(self)
        self.playback_timer.setInterval(PLAYBACK_UI_INTERVAL_MS)
        self.playback_timer.timeout.connect(self._update_playback_ui)

        self.refresh_recordings()

    @staticmethod
    def _make_setting_row(label, hint, control, control_width=200):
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
        control.setFixedWidth(control_width)
        if hasattr(control, 'setAlignment'):
            control.setAlignment(Qt.AlignmentFlag.AlignRight)
        row.addWidget(control, alignment=Qt.AlignmentFlag.AlignVCenter)
        return row

    def _make_trace_color_control(self, trace_key):
        """Builds a [Color Swatch] [Preset ComboBox] [Custom...] picker widget for TX or RX trace color."""
        container = QWidget()
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        swatch = QLabel()
        swatch.setFixedSize(22, 22)

        combo = QComboBox()
        combo.setCursor(Qt.CursorShape.PointingHandCursor)
        for hex_val, name in TRACE_COLOR_PRESETS:
            combo.addItem(name, hex_val)

        custom_btn = QPushButton("Custom...")
        custom_btn.setObjectName("CompactButton")
        custom_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        row.addWidget(swatch)
        row.addWidget(combo, stretch=1)
        row.addWidget(custom_btn)

        self._sync_trace_color_widgets(trace_key, swatch, combo)
        combo.currentIndexChanged.connect(lambda _idx: self._on_trace_preset_changed(trace_key, combo, swatch))
        custom_btn.clicked.connect(lambda: self._on_trace_custom_clicked(trace_key, combo, swatch))
        return container, swatch, combo

    def _sync_trace_color_widgets(self, trace_key, swatch, combo):
        current = self.custom_trace_colors.get(trace_key, "")
        active_hex = self.get_trace_color(trace_key)
        swatch.setStyleSheet(
            f"background-color: {active_hex}; border: 1px solid {self.theme['border']}; border-radius: 5px;"
        )
        swatch.setToolTip(f"Active color: {active_hex.upper()}")

        combo.blockSignals(True)
        # Remove any previous dynamic custom entry at the bottom
        while combo.count() > len(TRACE_COLOR_PRESETS):
            combo.removeItem(combo.count() - 1)
        idx = combo.findData(current)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        elif current:
            combo.addItem(f"Custom ({current.upper()})", current)
            combo.setCurrentIndex(combo.count() - 1)
        else:
            combo.setCurrentIndex(0)
        combo.blockSignals(False)

    def _set_trace_color(self, trace_key, hex_color):
        setting_name = "tx_trace_color" if trace_key == "trace_tx" else "rx_trace_color"
        cleaned = hex_color.lower() if hex_color and QColor(hex_color).isValid() else ""
        self.custom_trace_colors[trace_key] = cleaned
        self.settings.setValue(setting_name, cleaned)

        if trace_key == "trace_tx":
            self._sync_trace_color_widgets("trace_tx", self.tx_color_swatch, self.tx_color_combo)
            if self.tx_channel is not None:
                self.tx_channel.apply_trace_color()
            if hasattr(self, "player_wave"):
                self.player_wave.setPen(pg.mkPen(color=self.get_trace_color("trace_tx"), width=1))
        else:
            self._sync_trace_color_widgets("trace_rx", self.rx_color_swatch, self.rx_color_combo)
            if self.rx_channel is not None:
                self.rx_channel.apply_trace_color()

    def _on_trace_preset_changed(self, trace_key, combo, _swatch):
        self._set_trace_color(trace_key, combo.currentData())

    def _on_trace_custom_clicked(self, trace_key, _combo, _swatch):
        initial = QColor(self.get_trace_color(trace_key))
        label = "TX" if trace_key == "trace_tx" else "RX"
        chosen = QColorDialog.getColor(initial, self, f"Select {label} Graph Color")
        if chosen.isValid():
            self._set_trace_color(trace_key, chosen.name())

    def setup_config_tab(self):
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
            "Full duplex runs both at once, so the RX plot shows whether the receiver picks up the transmission.",
            self.duplex_combo))

        self.rx_monitor_combo = QComboBox()
        for enabled, name in ((False, "Off"), (True, "On")):
            self.rx_monitor_combo.addItem(name + (" (Default)" if enabled == RX_MONITOR_DEFAULT else ""), enabled)
        self.rx_monitor_combo.setCurrentIndex(self.rx_monitor_combo.findData(self.rx_monitor_enabled))
        self.rx_monitor_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rx_monitor_combo.currentIndexChanged.connect(self._on_rx_monitor_changed)
        link_layout.addLayout(self._make_setting_row(
            "RX Monitor", "While receiving, plays the received signal on the PC's output device "
            "so you can hear what the RX picks up.",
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
            "RX Filter", "Digital filter on the received audio. It shapes the RX plot and the RX monitor, and is used "
            "for the filtered copy saved with each session. The session's main RX recording stays unfiltered.",
            self.rx_filter_combo))
        self.tx_filter_combo = self._make_filter_combo(TX_FILTER_KEYS, TX_FILTER_DEFAULT, self.tx_filter_key)
        self.tx_filter_combo.currentIndexChanged.connect(self._on_tx_filter_changed)
        filter_layout.addLayout(self._make_setting_row(
            "TX Filter", "Digital filter on microphone audio before it is sent to the DAC. Applies immediately. "
            "The session's microphone recording stays unfiltered; a filtered copy is saved beside it.",
            self.tx_filter_combo))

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
        self.tx_gain_spin.setRange(TX_GAIN_MIN, TX_GAIN_MAX)
        self.tx_gain_spin.setDecimals(2)
        self.tx_gain_spin.setSingleStep(0.5)
        self.tx_gain_spin.setSuffix(" x")
        self.tx_gain_spin.setValue(self.tx_gain)
        self.tx_gain_spin.valueChanged.connect(self._on_tx_gain_changed)
        tx_layout.addLayout(self._make_setting_row(
            "TX Gain", f"Gain applied to microphone audio before it is sent to the DAC (capped at {TX_GAIN_MAX:.0f}x). "
            "Applies immediately.",
            self.tx_gain_spin))
        layout.addWidget(tx_card)

        # ---------------- Receive Card (RX Gain) ----------------
        rx_card, rx_layout, _ = self._make_card("Receive")
        self.rx_gain_spin = QDoubleSpinBox()
        self.rx_gain_spin.setRange(RX_GAIN_MIN, RX_GAIN_MAX)
        self.rx_gain_spin.setDecimals(2)
        self.rx_gain_spin.setSingleStep(0.5)
        self.rx_gain_spin.setSuffix(" x")
        self.rx_gain_spin.setValue(self.rx_gain)
        self.rx_gain_spin.valueChanged.connect(self._on_rx_gain_changed)

        self.rx_gain_mode_combo = QComboBox()
        for auto, name in ((False, "Manual"), (True, "Auto")):
            self.rx_gain_mode_combo.addItem(name + (" (Default)" if auto == RX_AUTO_GAIN_DEFAULT else ""), auto)
        self.rx_gain_mode_combo.setCurrentIndex(self.rx_gain_mode_combo.findData(self.rx_auto_gain))
        self.rx_gain_mode_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rx_gain_mode_combo.currentIndexChanged.connect(self._on_rx_gain_mode_changed)
        rx_layout.addLayout(self._make_setting_row(
            "RX Gain Mode", "Auto keeps the received voice at a steady loudness and turns the audio down between "
            "words, so static is not amplified; RX Gain then shows the gain it is using. Manual uses RX Gain below.",
            self.rx_gain_mode_combo))
        rx_layout.addLayout(self._make_setting_row(
            "RX Gain", "Gain applied to received audio before the filter. The RX panel shows Clipping if it is too high. "
            "Applies immediately to the RX plot, playback and saved recording.", self.rx_gain_spin))
        self.rx_gain_spin.setEnabled(not self.rx_auto_gain)
        layout.addWidget(rx_card)

        # ---------------- Display Card ----------------
        display_card, display_layout, _ = self._make_card("Display")
        self.theme_combo = QComboBox()
        for name in THEMES:
            self.theme_combo.addItem(name, name)
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(self.theme_name))
        self.theme_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        display_layout.addLayout(self._make_setting_row(
            "Color Theme", "Switches the interface between Dark, Light, and warm Sepia palettes (saved automatically).",
            self.theme_combo))

        tx_color_widget, self.tx_color_swatch, self.tx_color_combo = self._make_trace_color_control("trace_tx")
        display_layout.addLayout(self._make_setting_row(
            "TX Graph Color",
            "Trace and spectral fill color for the Transmit (TX) time and frequency plots (saved automatically).",
            tx_color_widget,
            control_width=270,
        ))

        rx_color_widget, self.rx_color_swatch, self.rx_color_combo = self._make_trace_color_control("trace_rx")
        display_layout.addLayout(self._make_setting_row(
            "RX Graph Color",
            "Trace and spectral fill color for the Receive (RX) time and frequency plots (saved automatically).",
            rx_color_widget,
            control_width=270,
        ))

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
        self.full_duplex = self.duplex_combo.currentData()
        self.log(f"Duplex Mode Set to {'Full' if self.full_duplex else 'Half'} Duplex")
        self._update_action_buttons()

    def _on_rx_monitor_changed(self, _index):
        self.rx_monitor_enabled = self.rx_monitor_combo.currentData()
        self._update_rx_monitor()
        self._update_action_buttons()

    def _on_rx_filter_changed(self, _index):
        self.rx_filter_key = self.rx_filter_combo.currentData()
        self.rx_filter = DigitalFilter(self.rx_filter_key)
        self._update_bode_plot(self.rx_bode_plot, "rx", self.rx_filter_key)
        self.log(f"RX Filter Set to {filter_label(self.rx_filter_key)}")
        self._update_session_button()
        self._update_filtered_button()

    def _on_tx_filter_changed(self, _index):
        self.tx_filter_key = self.tx_filter_combo.currentData()
        self._update_bode_plot(self.tx_bode_plot, "tx", self.tx_filter_key)
        self.log(f"TX Filter Set to {filter_label(self.tx_filter_key)}")
        self._update_session_button()
        self._update_filtered_button()

    @staticmethod
    def _update_bode_plot(preview, prefix, key):
        if key == RAW_FILTER_KEY:
            preview.set_image(None, "Raw Signal (No Filter)")
            return
        preview.set_image(find_bode_plot(prefix, key),
                          f"No Bode plot for {filter_label(key)}\n"
                          f"Add {BODE_PLOT_DIRECTORY}/{prefix}_{key}.png next to the script")

    def _on_tx_gain_changed(self, value):
        self.tx_gain = value

    def _on_rx_gain_changed(self, value):
        self.rx_gain = value

    def _on_rx_gain_mode_changed(self, _index):
        self.rx_auto_gain = self.rx_gain_mode_combo.currentData()
        self.rx_gain_spin.setEnabled(not self.rx_auto_gain)
        if not self.rx_auto_gain:
            self.rx_gain = self.rx_gain_spin.value()
        self._reset_rx_processing()

    def _reset_rx_processing(self):
        self.rx_filter = DigitalFilter(self.rx_filter_key)
        self.rx_agc = RxAutoGain(self.rx_gain_spin.value()) if self.rx_auto_gain else None

    def _on_theme_changed(self, _index):
        self.theme_name = self.theme_combo.currentData()
        self.theme = THEMES[self.theme_name]
        self.settings.setValue("theme", self.theme_name)

        pg.setConfigOption('background', self.theme['surface'])
        pg.setConfigOption('foreground', self.theme['muted'])
        self.setStyleSheet(build_stylesheet(self.theme))

        if hasattr(self, "tx_color_swatch"):
            self._sync_trace_color_widgets("trace_tx", self.tx_color_swatch, self.tx_color_combo)
            self._sync_trace_color_widgets("trace_rx", self.rx_color_swatch, self.rx_color_combo)

        for channel in (self.tx_channel, self.rx_channel):
            channel.apply_theme()

        self._style_plot(self.player_plot)
        self.player_plot.setLabel('bottom', 'Time', units='s', color=self.theme['muted'], **{'font-size': '9pt'})
        self.player_wave.setPen(pg.mkPen(color=self.get_trace_color('trace_tx'), width=1))
        self.player_playhead.setPen(pg.mkPen(self.theme['warn'], width=1.5))

    def _on_display_changed(self, _value=None):
        self.time_plot_amplitude = self.time_amp_spin.value()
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
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(THEME_DEFAULT))
        self._set_trace_color("trace_tx", "")
        self._set_trace_color("trace_rx", "")
        if self.duplex_combo.isEnabled():
            self.duplex_combo.setCurrentIndex(self.duplex_combo.findData(FULL_DUPLEX_DEFAULT))
        self.rx_monitor_combo.setCurrentIndex(self.rx_monitor_combo.findData(RX_MONITOR_DEFAULT))
        self.baud_spin.setValue(BAUD_RATE)
        self.tx_gain_spin.setValue(TX_GAIN)
        self.rx_gain_spin.setValue(RX_GAIN)
        self.rx_gain_mode_combo.setCurrentIndex(self.rx_gain_mode_combo.findData(RX_AUTO_GAIN_DEFAULT))
        self.rx_filter_combo.setCurrentIndex(self.rx_filter_combo.findData(RX_FILTER_DEFAULT))
        self.tx_filter_combo.setCurrentIndex(self.tx_filter_combo.findData(TX_FILTER_DEFAULT))
        for spin, value in ((self.time_amp_spin, TIME_PLOT_AMPLITUDE),
                            (self.db_floor_spin, DB_FLOOR), (self.db_ceiling_spin, DB_CEILING)):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)
        self._on_display_changed()
        self.log("Config Reset to Default")

    """
    --------------------------------------------------------------------------------------------------
    Recording Playback & Report Logic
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
            return 0.0

    def _update_session_button(self):
        count = len(self.pending_sessions)
        self.save_session_btn.setEnabled(bool(count) and self.active_session is None)
        rx_name, tx_name = filter_label(self.rx_filter_key), filter_label(self.tx_filter_key)
        if self.active_session is not None:
            hint = "Session in progress. Stop Receive, Transmit, and Microphone before saving."
        elif count:
            hint = (f"{count} unsaved session{'s' if count != 1 else ''}. "
                    f"Filtered copies will use RX: {rx_name} · TX: {tx_name}.")
        else:
            hint = "Start a capture to create a session. Recordings and reports are saved together as one ZIP."
        self.session_hint.setText(hint)

    def _begin_session(self):
        if self.active_session is None:
            with self.session_lock:
                self.active_session = {
                    "stamp": datetime.now().strftime("%Y%m%d_%H%M%S_%f"),
                    "captures": [],
                    "diagnostics": [],
                }
        self._update_session_button()

    def _record_diagnostic(self, message):
        with self.session_lock:
            if self.active_session is not None:
                self.active_session["diagnostics"].append(f"[{time.strftime('%H:%M:%S')}] {message}")

    def _finish_session_if_idle(self):
        if self.is_recording_uart or self.is_transmitting or self.is_recording_mic:
            return
        with self.session_lock:
            session, self.active_session = self.active_session, None
        if session and session["captures"]:
            self.pending_sessions.append(session)
            self.log("Session ready. Use Save Recent Session in Recordings.")
        self._update_session_button()

    def _capture_context(self, prefix):
        is_rx = prefix == RX_CAPTURE
        return {
            "Source": "Received signal (ESP32 ADC)" if is_rx else "Transmit microphone (PC)",
            "Duplex Mode": "Full Duplex" if self.full_duplex else "Half Duplex",
            "Serial Port": f"{self.connected_port or self.port_entry.text()} @ {self.baud_rate:,} baud",
            "Live RX Filter": filter_label(self.rx_filter_key),
            "Live TX Filter": filter_label(self.tx_filter_key),
            "Gain": (
                f"{'Auto' if self.rx_auto_gain else 'Manual'} ({self.rx_gain_spin.value():.2f}x)"
                if is_rx else f"{self.tx_gain:.2f}x"
            ),
        }

    def _handle_finished_recording(self, frames, prefix, label):
        context = self.capture_contexts.pop(prefix, None) or self._capture_context(prefix)
        audio_bytes = b''.join(frames) if frames else b''
        if not audio_bytes:
            self.log(f"{label}: No audio samples captured.")
            return
        self._begin_session()
        self.active_session["captures"].append((prefix, audio_bytes, context))

    def save_recent_session(self):
        if self.active_session is not None or not self.pending_sessions:
            return
        session = self.pending_sessions[-1]
        name = SESSION_PREFIX + session["stamp"] + ".zip"
        destination = os.path.abspath(os.path.join(RECORDING_DIRECTORY, name))
        preferred = None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            os.makedirs(RECORDING_DIRECTORY, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=".session-", dir=RECORDING_DIRECTORY) as folder:
                staged_zip = os.path.join(folder, name)
                with zipfile.ZipFile(staged_zip, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
                    seen = {}
                    for prefix, audio, context in session["captures"]:
                        is_rx = prefix == RX_CAPTURE
                        key = self.rx_filter_key if is_rx else self.tx_filter_key
                        index = seen[prefix] = seen.get(prefix, 0) + 1
                        stem = prefix if index == 1 else f"{prefix}_{index:02d}"
                        if is_rx:
                            stem += "_Unfiltered"
                        wav_path = os.path.join(folder, stem + ".wav")
                        with wave.open(wav_path, "wb") as wav:
                            wav.setnchannels(CHANNELS)
                            wav.setsampwidth(BYTES_PER_SAMPLE)
                            wav.setframerate(SAMPLE_RATE)
                            wav.writeframes(audio)
                        details = dict(context, Session=session["stamp"],
                                       **{"Digital Filter Applied": "None (unfiltered capture)"})
                        self._add_session_recording(bundle, wav_path, details, session["diagnostics"])
                        if preferred is None or is_rx:
                            preferred = os.path.basename(wav_path)
                        if key != RAW_FILTER_KEY:
                            filtered = os.path.join(folder, self._filtered_name(stem, key))
                            write_filtered_wav_copy(wav_path, key, target=filtered)
                            details["Digital Filter Applied"] = filter_label(key)
                            details["Source Recording"] = os.path.basename(wav_path)
                            if not is_rx:
                                details["Note"] = "Microphone audio before TX gain, passed through the TX filter"
                            self._add_session_recording(bundle, filtered, details, session["diagnostics"])
                os.replace(staged_zip, destination)
        except (OSError, RuntimeError, ValueError, EOFError, wave.Error, zipfile.BadZipFile) as exc:
            self.log(f"Could not save session: {exc}")
            QMessageBox.warning(self, "Save Recent Session", f"Could not save the session. It is still available to retry.\n\n{exc}")
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.pending_sessions.pop()
        self.refresh_recordings(select_path=(destination, preferred))
        self._update_session_button()
        self.log(f"Saved session: {name}")

    def _add_session_recording(self, bundle, wav_path, context, diagnostics):
        with wave.open(wav_path, "rb") as wav:
            rate, raw = wav.getframerate(), wav.readframes(wav.getnframes())
        report, _ = self._write_report_txt(
            wav_path, np.frombuffer(raw, dtype="<i2"), rate, context=context, diagnostics=diagnostics)
        bundle.write(wav_path, os.path.basename(wav_path))
        if report:
            bundle.write(report, os.path.basename(report))

    @staticmethod
    def _track_kind(name):
        """Returns ('rx' | 'tx' | None, is_original) for a recording name; originals are the unfiltered captures."""
        stem = os.path.splitext(name)[0]
        if stem.startswith(RX_CAPTURE):
            return "rx", stem.endswith("_Unfiltered")
        if stem.startswith(MIC_CAPTURE):
            return "tx", re.fullmatch(re.escape(MIC_CAPTURE) + r"(_\d\d)?", stem) is not None
        if stem.startswith("hardware_recording"):
            return "rx", True
        if stem.startswith("microphone_recording"):
            return "tx", True
        return None, False

    @staticmethod
    def _filtered_name(stem_or_name, key):
        stem = os.path.splitext(stem_or_name)[0]
        return stem.removesuffix("_Unfiltered") + "_" + DIGITAL_FILTERS[key][1] + ".wav"

    def refresh_recordings(self, select_path=None):
        if isinstance(select_path, bool):  # QPushButton.clicked supplies its checked state.
            select_path = None
        if select_path is None and self.recordings_list.currentItem() is not None:
            select_path = self.recordings_list.currentItem().data(Qt.ItemDataRole.UserRole)

        self.recordings_list.blockSignals(True)
        self.recordings_list.clear()
        paths = []
        if os.path.isdir(RECORDING_DIRECTORY):
            paths = [os.path.abspath(os.path.join(RECORDING_DIRECTORY, f)) for f in os.listdir(RECORDING_DIRECTORY)
                     if f.lower().endswith('.wav') or
                     (f.startswith(SESSION_PREFIX) and f.lower().endswith('.zip'))]
            paths.sort(key=self._safe_mtime, reverse=True)

        rows = []
        for path in paths:
            if path.lower().endswith(".zip"):
                try:
                    with zipfile.ZipFile(path) as bundle:
                        for member in sorted(bundle.namelist(), key=lambda value: (
                            not value.endswith("_Unfiltered.wav"), value.startswith(MIC_CAPTURE), value)):
                            if (not member.startswith((RX_CAPTURE, MIC_CAPTURE)) or
                                    re.fullmatch(r"[A-Za-z0-9_]+\.wav", member) is None):
                                continue
                            stamp = os.path.basename(path)[len(SESSION_PREFIX):-4]
                            try:
                                stamp = datetime.strptime(stamp, "%Y%m%d_%H%M%S_%f").strftime("%Y-%m-%d %H:%M:%S")
                            except ValueError:
                                pass
                            label = self._recording_label(member)
                            rows.append(((path, member), label, f"Session {stamp} · ZIP"))
                except (OSError, zipfile.BadZipFile):
                    continue
                continue
            try:
                duration, rate = self._read_wav_info(path)
                has_txt = os.path.isfile(os.path.splitext(path)[0] + ".txt")
                txt_badge = "  ·  .txt" if has_txt else ""
                details = f"{self._format_time(duration)}  ·  {rate:,} Hz  ·  {os.path.getsize(path) / 1024:,.0f} KB{txt_badge}"
            except (wave.Error, EOFError, OSError):
                details = "Unreadable WAV file"
            rows.append((path, self._recording_label(os.path.basename(path)), details))

        selected_row = -1
        for row, (ref, label, details) in enumerate(rows):
            item = QListWidgetItem(f"{label}\n{details}")
            item.setData(Qt.ItemDataRole.UserRole, ref)
            item.setToolTip(ref[1] if isinstance(ref, tuple) else os.path.basename(ref))
            self.recordings_list.addItem(item)
            if ref == select_path:
                selected_row = row

        if not rows:
            empty_item = QListWidgetItem("No recordings yet")
            empty_item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.recordings_list.addItem(empty_item)
        self.recordings_list.blockSignals(False)

        if selected_row >= 0:
            self.recordings_list.setCurrentRow(selected_row)
        elif self.playback_ref is not None and self.playback_ref not in [row[0] for row in rows]:
            self._unload_recording()

    @staticmethod
    def _recording_label(filename):
        stem = os.path.splitext(filename)[0]

        def describe(rest):
            if rest.endswith("_Unfiltered"):
                return rest[:-len("_Unfiltered")].replace("_", " ") + " · Unfiltered"
            for key, (label, suffix, _design) in DIGITAL_FILTERS.items():
                if key != RAW_FILTER_KEY and rest.endswith("_" + suffix):
                    return rest[:-len(suffix) - 1].replace("_", " ") + " · " + label
            return rest.replace("_", " ")

        if stem.startswith(RX_CAPTURE):
            return "Received Audio (ADC)" + describe(stem[len(RX_CAPTURE):])
        if stem.startswith(MIC_CAPTURE):
            return "Transmit Microphone" + describe(stem[len(MIC_CAPTURE):])
        return filename.replace("hardware_recording", "Received Audio (ADC)", 1).replace(
            "microphone_recording", "Transmit Microphone", 1)

    def open_recordings_folder(self):
        try:
            os.makedirs(RECORDING_DIRECTORY, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(RECORDING_DIRECTORY)))
        except Exception as e:
            self.log(f"Could Not Open Folder: {e}")

    def on_recording_selected(self, current, _previous=None):
        ref = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        if not ref or ref == self.playback_ref:
            return
        if ref in self.review_paths:
            path = self.review_paths[ref]
        elif isinstance(ref, tuple):
            archive, member = ref
            try:
                if self.review_cache is None:
                    self.review_cache = tempfile.TemporaryDirectory(prefix="radio1-review-")
                folder = tempfile.mkdtemp(dir=self.review_cache.name)
                with zipfile.ZipFile(archive) as bundle:
                    path = os.path.join(folder, member)
                    report_member = os.path.splitext(member)[0] + ".txt"
                    for name in (member, report_member):
                        if name in bundle.namelist():
                            with bundle.open(name) as src, open(os.path.join(folder, name), "wb") as dst:
                                shutil.copyfileobj(src, dst)
                self.review_paths[ref] = path
            except (OSError, KeyError, RuntimeError, zipfile.BadZipFile) as exc:
                self._unload_recording()
                self.log(f"Could not open saved session: {exc}")
                return
        else:
            path = ref
        self.load_recording(path, ref=ref)

    @staticmethod
    def _format_summary_banner(stats):
        if not stats:
            return "Unable to compute signal statistics."
        hi_f = f"{stats['highest_freq_hz']:,.1f} Hz" if stats["highest_freq_hz"] is not None else "N/A"
        lo_f = f"{stats['lowest_freq_hz']:,.1f} Hz" if stats["lowest_freq_hz"] is not None else "N/A"
        hi_s = f"{stats['highest_snr_db']:.1f} dB" if stats["highest_snr_db"] is not None else "N/A"
        lo_s = f"{stats['lowest_snr_db']:.1f} dB" if stats["lowest_snr_db"] is not None else "N/A"
        avg_s = f"{stats['mean_snr_db']:.1f} dB" if stats["mean_snr_db"] is not None else "N/A"
        thd_str = f"{stats['mean_thd_pct']:.2f}%" if stats.get("mean_thd_pct") is not None else "N/A"
        enob_str = f"{stats['mean_enob']:.1f}b" if stats.get("mean_enob") is not None else "N/A"
        return (
            f"Freq Range : {lo_f}  →  {hi_f}     |     "
            f"SNR Range : {lo_s}  →  {hi_s}  (Avg: {avg_s})\n"
            f"Peak : {stats['peak_dbfs']:.1f} dBFS ({stats['peak_pct']:.0f}% FS)   |   "
            f"RMS : {stats['rms_dbfs']:.1f} dBFS   |   "
            f"THD : {thd_str}   |   ENOB : {enob_str}   |   Clipped : {stats['clipped_pct']:.2f}%"
        )

    def load_recording(self, path, ref=None):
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
            raw_i16 = np.frombuffer(raw, dtype='<i2')
            if channels > 1:
                raw_i16 = raw_i16.reshape(-1, channels).mean(axis=1).astype(np.int16)
            data = raw_i16.astype(np.float32) / 32768.0
        except Exception as e:
            self.log(f"Could Not Load {os.path.basename(path)}: {e}")
            self._unload_recording()
            return

        self.playback_data = np.ascontiguousarray(data, dtype=np.float32)
        self.playback_rate = rate
        self.playback_pos = 0
        self.playback_path = path
        self.playback_ref = ref if ref is not None else path

        stats = analyze_recording(raw_i16, rate)
        self.report_summary_label.setText(self._format_summary_banner(stats))

        duration = len(data) / rate if rate else 0.0
        self.player_title.setText(self._recording_label(os.path.basename(path)))
        self.player_info.setText(f"{self._format_time(duration)}  ·  {rate:,} HZ  ·  {channels} CH  ·  16-BIT")
        self.player_wave.setData(np.arange(len(data)) / rate, data)
        self.player_plot.setXRange(0, max(duration, 1e-3), padding=0)
        self.player_slider.setEnabled(True)
        for button in (self.play_button, self.stop_button, self.export_txt_button, self.delete_button):
            button.setEnabled(True)
        archived = isinstance(self.playback_ref, tuple)
        self.delete_button.setToolTip(
            "Delete this recording and its report. Other recordings in the session are kept."
            if archived else "Delete this recording and its report.")
        self._update_filtered_button()
        self._update_playback_ui()

    def _unload_recording(self):
        self.stop_playback()
        self.playback_data = None
        self.playback_path = None
        self.playback_ref = None
        self.player_title.setText("No recording selected")
        self.player_info.setText("Select a recording from the list, or double-click to play.")
        self.report_summary_label.setText(
            "Signal summary (Highest/Lowest Frequency, Highest/Lowest SNR, Peak/RMS) appears here when a file is selected."
        )
        self.player_wave.setData([], [])
        self.player_slider.setEnabled(False)
        for button in (self.play_button, self.stop_button, self.export_txt_button, self.delete_button):
            button.setEnabled(False)
        self._update_filtered_button()
        self.player_time.setText("0:00 / 0:00")
        self.player_playhead.setPos(0)

    def _update_filtered_button(self):
        """Enabled for an unfiltered capture when its direction's filter (Settings) is not Raw."""
        if not self.playback_path:
            self.filtered_wav_button.setEnabled(False)
            self.filtered_wav_button.setToolTip("Select an unfiltered recording first.")
            return
        kind, original = self._track_kind(os.path.basename(self.playback_path))
        key = self.rx_filter_key if kind == "rx" else self.tx_filter_key
        archived = isinstance(self.playback_ref, tuple)
        ok = original and key != RAW_FILTER_KEY
        self.filtered_wav_button.setEnabled(ok)
        if kind is None or not original:
            tip = "Select an unfiltered recording (RX ..._Unfiltered or TX_Microphone) to make a filtered copy."
        elif key == RAW_FILTER_KEY:
            tip = f"Choose a {'RX' if kind == 'rx' else 'TX'} filter other than Raw in Settings first."
        else:
            where = "inside this session ZIP" if archived else "next to the original"
            tip = f"Save a copy filtered with {filter_label(key)} {where}. The original is not changed."
        self.filtered_wav_button.setToolTip(tip)

    def save_filtered_recording_copy(self):
        if not self.playback_path:
            return
        kind, original = self._track_kind(os.path.basename(self.playback_path))
        key = self.rx_filter_key if kind == "rx" else self.tx_filter_key
        if not original or key == RAW_FILTER_KEY:
            return
        if isinstance(self.playback_ref, tuple):
            self._add_filtered_copy_to_session(key, kind)
            return
        try:
            target = write_filtered_wav_copy(self.playback_path, key)
        except (OSError, ValueError, wave.Error, EOFError) as exc:
            QMessageBox.warning(self, "Save Filtered Copy", str(exc))
            return
        self.refresh_recordings(select_path=target)
        self.log(f"Saved filtered copy: {os.path.basename(target)}")

    def _add_filtered_copy_to_session(self, key, kind):
        archive, member = self.playback_ref
        name = self._filtered_name(member, key)
        report_member = os.path.splitext(member)[0] + ".txt"
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            with tempfile.TemporaryDirectory(prefix=".filter-", dir=os.path.dirname(archive)) as folder:
                with zipfile.ZipFile(archive) as source:
                    if name in source.namelist():
                        staged = None
                    else:
                        staged = os.path.join(folder, os.path.basename(archive))
                        wav_path = write_filtered_wav_copy(self.playback_path, key, target=os.path.join(folder, name))
                        report = (source.read(report_member).decode("utf-8", errors="replace")
                                  if report_member in source.namelist() else "")
                        diagnostics = report.partition(SESSION_DIAGNOSTICS_TITLE + "\n")[2].splitlines()
                        details = {"Source": "Received signal (ESP32 ADC)" if kind == "rx" else "Transmit microphone (PC)",
                                   "Source Recording": member,
                                   "Session": os.path.basename(archive),
                                   "Digital Filter Applied": filter_label(key)}
                        with zipfile.ZipFile(staged, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
                            for old in source.namelist():
                                with source.open(old) as src, bundle.open(old, "w") as dst:
                                    shutil.copyfileobj(src, dst)
                            self._add_session_recording(bundle, wav_path, details, diagnostics)
                if staged:
                    os.replace(staged, archive)
        except (OSError, RuntimeError, ValueError, EOFError, wave.Error, zipfile.BadZipFile) as exc:
            QMessageBox.warning(self, "Save Filtered Copy", f"Could not update the session ZIP.\n\n{exc}")
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.refresh_recordings(select_path=(archive, name))
        self.log(f"{'Added' if staged else 'Selected existing'} filtered copy: {self._recording_label(name)}")

    def _write_report_txt(self, wav_path, audio_i16, sample_rate, context=None, diagnostics=None):
        """Analyzes audio_i16 and writes <wav_stem>.txt alongside wav_path. Returns (txt_path, stats)."""
        stats = analyze_recording(audio_i16, sample_rate)
        if stats is None:
            return None, None
        txt_path = os.path.splitext(wav_path)[0] + ".txt"
        report_text = format_analysis_report(wav_path, stats, context=context)
        if diagnostics is not None:
            report_text += f"\n{SESSION_DIAGNOSTICS_TITLE}\n"
            report_text += "\n".join(diagnostics or ["No diagnostics were recorded."]) + "\n"
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(report_text)
        return txt_path, stats

    def export_selected_report(self):
        if not self.playback_path or not os.path.exists(self.playback_path):
            return
        existing = os.path.splitext(self.playback_path)[0] + ".txt"
        if os.path.isfile(existing):
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(existing)))
            return
        try:
            with wave.open(self.playback_path, 'rb') as wf:
                rate = wf.getframerate()
                channels = wf.getnchannels()
                raw = wf.readframes(wf.getnframes())
            raw_i16 = np.frombuffer(raw, dtype='<i2')
            if channels > 1:
                raw_i16 = raw_i16.reshape(-1, channels).mean(axis=1).astype(np.int16)
            txt_path, stats = self._write_report_txt(
                self.playback_path,
                raw_i16,
                rate,
                context={"Source": "Exported from Recordings Tab"},
            )
            if txt_path:
                self.report_summary_label.setText(self._format_summary_banner(stats))
                self.refresh_recordings(select_path=self.playback_path)
                self.log(f"Exported {os.path.basename(txt_path)}")
                QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(txt_path)))
        except Exception as e:
            self.log(f"Error Exporting Report: {e}")

    def _playback_callback(self, outdata, frames, time_info, status):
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
            self.playback_pos = 0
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
            self.player_slider.blockSignals(True)
            self.player_slider.setValue(int(pos / total * self.player_slider.maximum()) if total else 0)
            self.player_slider.blockSignals(False)
        self.player_time.setText(
            f"{self._format_time(pos / self.playback_rate)} / {self._format_time(total / self.playback_rate)}"
        )
        self.player_playhead.setPos(pos / self.playback_rate)

        if self.is_playing and pos >= total:
            self.pause_playback()

    def delete_recording(self):
        if not self.playback_path:
            return
        ref = self.playback_ref
        archived = isinstance(ref, tuple)
        name = os.path.basename(self.playback_path)
        prompt = f"Permanently delete {self._recording_label(name)} and its .txt report?"
        if archived:
            prompt += ("\n\nOther session files will be kept. If no files remain, "
                       "the session ZIP will also be removed.")
        reply = QMessageBox.question(
            self, "Delete Recording", prompt,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        path = self.playback_path
        previous_row = self.recordings_list.currentRow()
        try:
            if archived:
                self._delete_session_member(*ref)
            else:
                os.remove(path)
                txt_path = os.path.splitext(path)[0] + ".txt"
                if os.path.exists(txt_path):
                    os.remove(txt_path)
        except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as e:
            self.log(f"Could Not Delete {name}: {e}")
            QMessageBox.warning(self, "Delete Recording", f"Could not delete the recording.\n\n{e}")
            if not archived and not os.path.exists(path):
                self._unload_recording()
                self.refresh_recordings()
            return
        self._unload_recording()
        if archived:
            cached = self.review_paths.pop(ref, None)
            if cached:
                shutil.rmtree(os.path.dirname(cached), ignore_errors=True)
        self.refresh_recordings()
        row = min(max(previous_row, 0), self.recordings_list.count() - 1)
        if row >= 0 and self.recordings_list.item(row).data(Qt.ItemDataRole.UserRole):
            self.recordings_list.setCurrentRow(row)
        self.log(f"Deleted {self._recording_label(name)}")

    @staticmethod
    def _delete_session_member(archive, member):
        """Replace the archive only after all surviving files have been copied."""
        report = os.path.splitext(member)[0] + ".txt"
        with tempfile.TemporaryDirectory(prefix=".delete-", dir=os.path.dirname(archive)) as folder:
            staged = os.path.join(folder, os.path.basename(archive))
            with zipfile.ZipFile(archive) as source:
                if member not in source.namelist():
                    raise FileNotFoundError(f"Recording not found in session: {member}")
                remaining = [info for info in source.infolist() if info.filename not in (member, report)]
                if remaining:
                    with zipfile.ZipFile(staged, "w") as bundle:
                        bundle.comment = source.comment
                        for info in remaining:
                            with source.open(info) as src, bundle.open(copy(info), "w") as dst:
                                shutil.copyfileobj(src, dst)
            if remaining:
                os.replace(staged, archive)
            else:
                os.remove(archive)

    def _add_crosshair(self, plot_widget):
        vline = pg.InfiniteLine(angle=90, movable=False)
        hline = pg.InfiniteLine(angle=0, movable=False)
        vline.setVisible(False)
        hline.setVisible(False)
        plot_widget.addItem(vline, ignoreBounds=True)
        plot_widget.addItem(hline, ignoreBounds=True)

        label = pg.TextItem(anchor=(0, 1))
        label.setVisible(False)
        plot_widget.addItem(label)
        crosshair = (vline, hline, label)
        self._style_crosshair(crosshair)
        return crosshair

    def _style_crosshair(self, crosshair):
        vline, hline, label = crosshair
        pen = pg.mkPen(self.theme['dim'], width=1, style=Qt.PenStyle.DashLine)
        vline.setPen(pen)
        hline.setPen(pen)
        label.setColor(self.theme['text'])
        label.fill = pg.mkBrush(*self.theme['crosshair_bg'])

    @staticmethod
    def _on_mouse_moved(evt, plot_widget, crosshair, kind):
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
            label.setText(f"f = {10 ** x:,.0f} Hz\nmag = {y:.1f} dB")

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
            best = next((p for p in ports if p.vid in ESP32_USB_VIDS), ports[0])
            self.port_entry.setText(best.device)
            if not self.is_receiving:
                self.log(f"Available COM Ports: {', '.join(p.device for p in ports)}  ·  Selected {best.device}")
        else:
            self.port_entry.setText(DEFAULT_PORT)
            if not self.is_receiving:
                self.log(f"No COM Ports Detected. Defaulting to {DEFAULT_PORT}.")

    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.console.append(
            f'<span style="color:{self.theme["dim"]}">{timestamp}</span>&nbsp;&nbsp;{html.escape(str(message))}'
        )
        self._record_diagnostic(message)

    def _set_status(self, text, connected):
        self.status_indicator.setText(f"●  {text}")
        self.status_indicator.setProperty("state", "connected" if connected else "")
        self.status_indicator.style().unpolish(self.status_indicator)
        self.status_indicator.style().polish(self.status_indicator)

    @staticmethod
    def _set_btn_state(button, state):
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

                self._rx_samples = 0
                self.uart_leftover = b''
                self.is_receiving = True
                self.thread = threading.Thread(target=self.data_listener_worker,
                                               args=(self.serial_connection,), daemon=True)
                self.thread.start()

                self.connect_button.setText("Disconnect")
                self._set_btn_state(self.connect_button, "stop")
                self.connected_port = port_value
                self._update_action_buttons()
                self.port_entry.setEnabled(False)
                self.scan_button.setEnabled(False)

                self.battery_low = False
                self._update_battery_pill()

            except Exception as e:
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
        if thread is self.thread:
            self.cleanup_connection()

    def cleanup_connection(self):
        if self.serial_connection is None:
            return

        if self.full_duplex and (self.is_transmitting or self.is_recording_uart):
            self._stop_rx_tx_synced(drain_ms=0)
        else:
            if self.is_transmitting:
                self.toggle_transmit()
            if self.is_recording_uart:
                self.toggle_uart_record()

        self.is_receiving = False
        if self.thread is not None and self.thread is not threading.current_thread():
            self.thread.join(timeout=1.0)
        self.thread = None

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
        update(self.microphone_button, self.is_recording_mic and not (not half and rx_tx_running),
               "Managed automatically while RX/TX is running" if (not half and rx_tx_running) else None,
               "Capture audio from the default input device")
        update(self.transmit_button, self.is_transmitting,
               "Connect to the ESP32 first" if not connected
               else "Unavailable while receiving. Stop it first." if self.is_recording_uart
               else "Start the microphone first" if not self.is_recording_mic else None,
               "Stream microphone audio to the ESP32 DAC")
        update(self.rx_tx_button, rx_tx_running,
               "Connect to the ESP32 first" if not connected else None,
               "Automatically connects the microphone and runs TX + RX simultaneously")

        self.record_uart_button.setVisible(half)
        self.transmit_button.setVisible(half)
        self.rx_tx_button.setVisible(not half)

        self.microphone_button.setText("Stop Microphone" if self.is_recording_mic else "Start Microphone")
        self._set_btn_state(self.microphone_button, "stop" if self.is_recording_mic else "accent")
        self.transmit_button.setText("Stop Transmitting" if self.is_transmitting else "Start Transmitting")
        self._set_btn_state(self.transmit_button, "stop" if self.is_transmitting else "accent")
        self.rx_tx_button.setText("Stop RX/TX" if rx_tx_running else "Start RX/TX")
        self._set_btn_state(self.rx_tx_button, "stop" if rx_tx_running else "accent")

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
            self._begin_session()
            self.capture_contexts[RX_CAPTURE] = self._capture_context(RX_CAPTURE)
            self.audio_frames_uart = array('h')
            self._reset_rx_processing()
            self._rx_stats_reset()
            self.rx_last_clip = 0.0
            self.rx_channel.clear()
            self.rx_channel.clear_snr()
            self._reset_rate = True
            self.is_recording_uart = True
            self.record_uart_button.setText("Stop Receiving")
            self._set_btn_state(self.record_uart_button, "stop")
            self.log("Started Receiving")

        else:
            self.is_recording_uart = False
            with self.rx_channel.lock:
                frames_snapshot = [self.audio_frames_uart.tobytes()] if self.audio_frames_uart else []
            self.rx_channel.reset()
            self.record_uart_button.setText("Start Receiving")
            self._set_btn_state(self.record_uart_button, "accent")
            self._update_rx_monitor()
            self._update_action_buttons()
            self._handle_finished_recording(frames_snapshot, RX_CAPTURE, "Hardware (RX)")
            self._finish_session_if_idle()
            return
        self._update_rx_monitor()
        self._update_action_buttons()

    def data_listener_worker(self, port):
        last_check = time.monotonic()
        rate_window = deque()
        warn_next = True
        last_count, last_data_time, stalled = 0, last_check, False
        while self.is_receiving:
            try:
                if port.in_waiting >= BYTES_PER_SAMPLE:
                    raw_bytes = self.uart_leftover + port.read(port.in_waiting)
                    self.uart_leftover = self.parse_uart_frames(raw_bytes)
                else:
                    time.sleep(0.001)

                now = time.monotonic()
                if now - last_check >= RATE_MEASURE_INTERVAL:
                    last_check = now

                    if self._rx_samples != last_count:
                        if stalled:
                            self.log_signal.emit("Data From the ESP32 Resumed")
                        last_count, last_data_time, stalled = self._rx_samples, now, False
                    elif self.is_transmitting and not self.full_duplex:
                        last_data_time = now
                    elif not stalled and now - last_data_time >= NO_DATA_WARNING_SECONDS:
                        stalled = True
                        if self.is_transmitting:
                            self.log_signal.emit("Warning: No RX Data While Transmitting. Full Duplex Needs Firmware "
                                                 "That Keeps Sampling the ADC in TX Mode.")
                        else:
                            self.log_signal.emit(f"Warning: No Data From the ESP32 for {NO_DATA_WARNING_SECONDS:.0f} s. "
                                                 f"Check the Port and Firmware.")

                    if self._reset_rate or (self.is_transmitting and not self.full_duplex):
                        self._reset_rate = False
                        rate_window.clear()
                        warn_next = True
                    elif self._rx_samples > 0:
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
                    break
                self.log_signal.emit(f"Connection Lost: {e}. Replug and Reconnect to Resume.")
                self.connection_lost_signal.emit(threading.current_thread())
                break

    def parse_uart_frames(self, raw_bytes):
        i = 0
        n = len(raw_bytes)
        while i + 1 < n:
            if raw_bytes[i:i + len(UART_SYNC_BYTES)] == UART_SYNC_BYTES:
                if i + RX_PACKET_HEADER_SIZE > n:
                    break
                count = raw_bytes[i + 2] | (raw_bytes[i + 3] << 8)
                if not 0 < count <= RX_PACKET_MAX_SAMPLES:
                    i += 1
                    continue
                end = i + RX_PACKET_HEADER_SIZE + count * BYTES_PER_SAMPLE
                if end > n:
                    break
                samples = np.frombuffer(raw_bytes, dtype='<u2', count=count, offset=i + RX_PACKET_HEADER_SIZE)
                if np.any(samples > ADC_MASK):
                    i += 1
                    continue
                self.process_samples(samples)
                self._rx_samples += count
                i = end
            elif (raw_bytes[i + 1] == BATTERY_MARKER
                  and raw_bytes[i] in (BATTERY_STATUS_NORMAL, BATTERY_STATUS_LOW)):
                self.battery_signal.emit(raw_bytes[i] == BATTERY_STATUS_LOW)
                i += BATTERY_PACKET_SIZE
            elif raw_bytes.startswith(FIRMWARE_RATE_PREFIX, i):
                end = raw_bytes.find(b'\n', i, i + FIRMWARE_LINE_MAX)
                if end < 0:
                    if n - i < FIRMWARE_LINE_MAX:
                        break
                    i += 1
                    continue
                self.log_signal.emit("Firmware " + raw_bytes[i:end].decode('ascii', 'replace').strip())
                i = end + 1
            else:
                i += 1
        return raw_bytes[i:]

    def _rx_stats_reset(self):
        self._rx_stats_last = time.monotonic()
        self._rx_min, self._rx_max = 4095, 0
        self._rx_sum, self._rx_sum_sq, self._rx_n = 0.0, 0.0, 0

    def _rx_stats_update(self, codes):
        """Adds a raw ADC level summary (counts) to the session diagnostics every RX_STATS_INTERVAL seconds."""
        now = time.monotonic()
        if len(codes):
            c_f = codes.astype(np.float64)
            self._rx_min = min(self._rx_min, int(codes.min()))
            self._rx_max = max(self._rx_max, int(codes.max()))
            self._rx_sum += float(c_f.sum())
            self._rx_sum_sq += float(np.dot(c_f, c_f))
            self._rx_n += len(codes)
        if now - self._rx_stats_last >= RX_STATS_INTERVAL and self._rx_n > 0:
            mean = self._rx_sum / self._rx_n
            var = max(0.0, self._rx_sum_sq / self._rx_n - mean * mean)
            self._record_diagnostic(
                f"RX ADC | avg: {mean:7.1f} | min: {self._rx_min:4d} | max: {self._rx_max:4d} | "
                f"p2p: {self._rx_max - self._rx_min:4d} | rms: {math.sqrt(var):5.1f} (ADC counts)")
            self._rx_stats_reset()

    def process_samples(self, samples):
        if not self.is_recording_uart:
            return
        self._rx_stats_update(samples)
        values = ((samples.astype(np.int32) - ADC_MIDPOINT) << BIT_SHIFT_16_TO_12).astype(np.float64)
        agc = self.rx_agc
        if agc is not None:
            values = agc.process(values)
        else:
            values *= float(np.clip(self.rx_gain, RX_GAIN_MIN, RX_GAIN_MAX))
        if np.any((values < INT16_MIN) | (values > INT16_MAX)):
            self.rx_last_clip = time.monotonic()
        recorded = np.clip(values, INT16_MIN, INT16_MAX).astype(np.int16)   # Saved unfiltered
        rx_filter = self.rx_filter
        if rx_filter.is_raw:
            shown = recorded
        else:
            shown = np.clip(rx_filter.process(values), INT16_MIN, INT16_MAX).astype(np.int16)

        rx = self.rx_channel
        rx.push(shown)
        with rx.lock:
            self.audio_frames_uart.frombytes(recorded.tobytes())
        if self.rx_monitor.active:
            self.rx_monitor.feed(shown)

    def _open_mic_stream(self):
        try:
            self.mic_stream = sd.InputStream(samplerate=SAMPLE_RATE,
                                             channels=CHANNELS,
                                             dtype=DTYPE,
                                             blocksize=FIRMWARE_MAX_PACKET_SAMPLES,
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
                self.log(f"Microphone Error While Stopping: {e}")
            self.mic_stream = None

    def toggle_microphone(self):
        if not self.is_recording_mic:
            self.audio_frames_mic = []
            self.mic_overflows = 0
            self.tx_channel.clear()
            if not self._open_mic_stream():
                return
            self._begin_session()
            self.capture_contexts[MIC_CAPTURE] = self._capture_context(MIC_CAPTURE)
            self._full_duplex_auto_mic = False
            self._mic_capture_enabled = True
            self.is_recording_mic = True
            self._update_action_buttons()
        else:
            if self.full_duplex and (self.is_transmitting or self.is_recording_uart):
                self._stop_rx_tx_synced(drain_ms=40)
                return
            elif self.is_transmitting:
                self.toggle_transmit()
            self._mic_capture_enabled = False
            self.is_recording_mic = False
            self._full_duplex_auto_mic = False
            self._close_mic_stream()
            if self.mic_overflows:
                self.log(f"Warning: Microphone Audio Dropped {self.mic_overflows} Times (PC Fell Behind); "
                         f"the Recording Has Gaps")
            self.tx_channel.reset()
            self._update_action_buttons()
            self._handle_finished_recording(self.audio_frames_mic, MIC_CAPTURE, "Microphone (TX)")
            self._finish_session_if_idle()

    def mic_callback(self, indata, frames, time_info, status):
        samples = indata.flatten()
        if status.input_overflow:
            self.mic_overflows += 1
        if self.is_recording_mic and self._mic_capture_enabled:
            self.audio_frames_mic.append(indata.tobytes())

        if self.is_recording_mic and not self.is_transmitting:
            self.tx_channel.push(samples)
        if self.is_transmitting and self._mic_capture_enabled:
            tx_queue = self.tx_queue
            if tx_queue is not None:
                try:
                    tx_queue.put_nowait(samples)
                except queue.Full:
                    self.tx_dropped_blocks += 1

    """
    --------------------------------------------------------------------------------------------------
    Transmit Logic
    --------------------------------------------------------------------------------------------------
    """

    def toggle_transmit(self):
        if not self.is_transmitting:
            if not self.serial_connection or not self.is_recording_mic:
                return

            self.tx_queue = queue.Queue(maxsize=TX_QUEUE_MAX_BLOCKS)
            self.tx_stop_event = threading.Event()
            self.tx_dropped_blocks = 0
            self.tx_sent_samples = 0
            self.tx_clipped_samples = 0
            self.tx_thread = threading.Thread(target=self.tx_worker,
                                              args=(self.serial_connection, self.tx_queue, self.tx_stop_event),
                                              daemon=True)
            self.is_transmitting = True
            self.tx_channel.clear()
            self.tx_thread.start()
            self.log("Started Transmitting")
        else:
            self.is_transmitting = False
            self.tx_stop_event.set()
            if self.tx_thread is not None:
                self.tx_thread.join(timeout=TX_WRITE_TIMEOUT + 0.5)
            self.tx_thread = None
            self.tx_queue = None
            self._reset_rate = True
            self.tx_channel.clear()
            notes = []
            if self.tx_dropped_blocks:
                notes.append(f"{self.tx_dropped_blocks} Blocks of Audio Dropped")
            if self.tx_clipped_samples:
                notes.append(f"{100 * self.tx_clipped_samples / max(1, self.tx_sent_samples):.1f}% of Samples "
                             f"Clipped; Lower the TX Gain")
            self.log("Stopped Transmitting" + (f" ({'  ·  '.join(notes)})" if notes else ""))

        self._update_action_buttons()

    def _on_tx_stopped(self, thread):
        if self.is_transmitting and thread is self.tx_thread:
            if self.full_duplex:
                self._stop_rx_tx_synced(drain_ms=0)
            else:
                self.toggle_transmit()

    def toggle_rx_tx(self):
        """Full duplex: automatically starts/stops the microphone, TX, and RX in sync."""
        if self.is_recording_uart or self.is_transmitting:
            self._stop_rx_tx_synced(drain_ms=40)
            return

        if not self.serial_connection:
            return

        # Open microphone automatically if not already running
        if not self.is_recording_mic:
            if not self._open_mic_stream():
                return
            self._full_duplex_auto_mic = True
        else:
            self._full_duplex_auto_mic = False

        self._begin_session()
        self.capture_contexts[RX_CAPTURE] = self._capture_context(RX_CAPTURE)
        self.capture_contexts[MIC_CAPTURE] = self._capture_context(MIC_CAPTURE)
        self._rx_stats_reset()
        # Reset both recording buffers together so TX and RX WAV files align at t = 0
        self.audio_frames_mic = []
        self.mic_overflows = 0
        self.audio_frames_uart = array('h')
        self._reset_rx_processing()
        self.rx_last_clip = 0.0
        self.tx_channel.clear()
        self.rx_channel.clear()
        self.rx_channel.clear_snr()
        self._reset_rate = True

        self._mic_capture_enabled = True
        self.is_recording_mic = True
        self.is_recording_uart = True
        self.toggle_transmit()
        self._update_rx_monitor()
        self._update_action_buttons()
        self.log("Started Full Duplex (Microphone + TX + RX Synchronized)")

    def _stop_rx_tx_synced(self, drain_ms=40):
        """Stops TX/Mic capture first, lets in-flight USB/DAC audio drain, then closes RX."""
        self._mic_capture_enabled = False
        if self.is_transmitting:
            self.toggle_transmit()

        if drain_ms > 0 and self.is_recording_uart:
            time.sleep(drain_ms / 1000.0)

        rx_frames = []
        if self.is_recording_uart:
            self.is_recording_uart = False
            with self.rx_channel.lock:
                rx_frames = [self.audio_frames_uart.tobytes()] if self.audio_frames_uart else []
            self.rx_channel.reset()

        mic_frames = []
        if self.is_recording_mic:
            self.is_recording_mic = False
            self._full_duplex_auto_mic = False
            self._close_mic_stream()
            if self.mic_overflows:
                self.log(f"Warning: Microphone Audio Dropped {self.mic_overflows} Times (PC Fell Behind); "
                         f"the Recording Has Gaps")
            self.tx_channel.reset()
            mic_frames = list(self.audio_frames_mic)

        self._update_rx_monitor()
        self._update_action_buttons()

        if mic_frames:
            self._handle_finished_recording(mic_frames, MIC_CAPTURE, "Microphone (TX)")
        if rx_frames:
            self._handle_finished_recording(rx_frames, RX_CAPTURE, "Hardware (RX)")
        self._finish_session_if_idle()

    def _update_rx_monitor(self):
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
        tx_filter = DigitalFilter(self.tx_filter_key)    # Fresh filter state for every transmission
        while not stop_event.is_set():
            try:
                samples = tx_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            safe_tx_gain = float(np.clip(self.tx_gain, TX_GAIN_MIN, TX_GAIN_MAX))
            if tx_filter.key != self.tx_filter_key:          # Filter changed in Settings while transmitting
                tx_filter = DigitalFilter(self.tx_filter_key)
            samples_gained = samples.astype(np.float64) * safe_tx_gain
            if not tx_filter.is_raw:
                samples_gained = tx_filter.process(samples_gained)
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
                if not stop_event.is_set():
                    self.log_signal.emit(f"Transmission Error: {e}. Transmit Stopped.")
                    self.tx_stopped_signal.emit(threading.current_thread())
                return

            if not stop_event.is_set():
                self.tx_channel.push((samples_dac.astype(np.int32) - DAC_MIDPOINT) << BIT_SHIFT_16_TO_12)

    """
    --------------------------------------------------------------------------------------------------
    SNR and File Saving Logic
    --------------------------------------------------------------------------------------------------
    """

    def calculate_snr(self, frames, sample_rate):
        if not frames:
            return None

        audio_data = np.frombuffer(b''.join(frames), dtype=np.int16).astype(np.float32)
        if len(audio_data) == 0:
            return None

        tail = audio_data[-max(FFT_SIZE, int(SNR_SAVE_SECONDS * sample_rate)):]
        starts = range(len(tail) % FFT_SIZE, len(tail) - FFT_SIZE + 1, FFT_SIZE) or [0]
        readings = [snr for snr in (snr_db(tail[i:i + FFT_SIZE]) for i in starts) if snr is not None]
        return round(float(np.mean(readings)), 2) if readings else None

    """
    --------------------------------------------------------------------------------------------------
    Plotting Logic
    --------------------------------------------------------------------------------------------------
    """

    def update_plots(self):
        try:
            self._refresh_plots()
        except Exception as e:
            if str(e) != self.plot_error:
                self.plot_error = str(e)
                self.log(f"Plot Error: {e}")
        finally:
            if not self.closing:
                QTimer.singleShot(PLOT_INTERVAL_MS, self.update_plots)

    def _refresh_plots(self):
        if self.is_transmitting:
            clipping = time.monotonic() - self.tx_last_clip < TX_CLIP_DISPLAY_SECONDS
            self.tx_channel.refresh(SAMPLE_RATE, "Clipping" if clipping else "Transmit (DAC)",
                                    "bad" if clipping else "connected")
        else:
            self.tx_channel.refresh(SAMPLE_RATE, "Microphone" if self.is_recording_mic else None)
        agc = self.rx_agc
        if agc is not None and self.is_recording_uart:
            self.rx_gain_spin.blockSignals(True)
            self.rx_gain_spin.setValue(agc.gain)
            self.rx_gain_spin.blockSignals(False)
        if self.is_recording_uart and time.monotonic() - self.rx_last_clip < TX_CLIP_DISPLAY_SECONDS:
            self.rx_channel.refresh(SAMPLE_RATE, "Clipping", "bad")
        else:
            self.rx_channel.refresh(SAMPLE_RATE, "Hardware (ADC)" if self.is_recording_uart else None)

    def closeEvent(self, event):
        if self.active_session is not None or self.pending_sessions:
            answer = QMessageBox.question(
                self, "Unsaved session", "Close without saving? To keep your work, cancel, stop any active "
                "capture, and use Save Recent Session in Recordings.",
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel)
            if answer != QMessageBox.StandardButton.Discard:
                event.ignore()
                return
        self.closing = True
        self.stop_playback()
        self.cleanup_connection()
        if self.is_recording_mic:
            self.toggle_microphone()
        if self.review_cache:
            shutil.rmtree(self.review_cache, ignore_errors=True)
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    window = ArtyRadioUI()

    def log_unhandled(exc_type, exc, tb):
        if sys.stderr:
            traceback.print_exception(exc_type, exc, tb)
        window.log_signal.emit(f"Unexpected Error: {exc_type.__name__}: {exc}")

    sys.excepthook = log_unhandled
    threading.excepthook = lambda args: log_unhandled(args.exc_type, args.exc_value, args.exc_traceback)
    window.show()
    sys.exit(app.exec())
