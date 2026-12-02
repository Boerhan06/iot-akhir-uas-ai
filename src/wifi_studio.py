#!/usr/bin/env python3
"""Smart SOS Wi-Fi Data Collection Studio — Backend Anti-Lag 50 Hz.

Arsitektur stabil untuk pengambilan data GY-87 via Wi-Fi hotspot `SOS-Collector`:
1. Satu thread khusus membaca TCP 192.168.4.1:5000 secara kontinu (tanpa terganggu UI).
2. Kalibrasi dilakukan SEKALI per subjek/pergelangan; setelah streaming 50 Hz berjalan,
   pengguna cukup klik tombol gerakan apa saja (SOS / 8 ADL) tanpa putus koneksi.
3. Penulisan CSV dilakukan secara atomik (*.tmp -> *.csv) langsung ke `data/raw/`
   dengan format 100% kompatibel terhadap `src/preprocess.py` & `npm run ai:all`.
4. Web UI 100% offline (tanpa CDN/internet), streaming grafik via Server-Sent Events
   ter-throttle di ~15 Hz agar ringan di laptop maupun HP saat berjalan di lab.

Jalankan dengan:
  npm run wifi:studio
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import os
import random
import re
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from src.config import ACTIVITIES, DATA_RAW_DIR, ROOT_DIR, SAMPLING_RATE_HZ

try:
    import serial
    import serial.tools.list_ports as serial_list_ports
except ImportError:
    serial = None  # type: ignore[assignment]
    serial_list_ports = None  # type: ignore[assignment]

WEB_DIR = Path(__file__).resolve().parent / "web_studio"
WIFI_REKAMAN_DIR = ROOT_DIR / "data" / "wifi_rekaman"
SIM_REKAMAN_DIR = WIFI_REKAMAN_DIR / "sim_test"

RAW_COLUMNS = [
    "timestamp_ms", "ax", "ay", "az", "acc_mag",
    "gx", "gy", "gz", "roll", "pitch",
    "mx", "my", "mz", "heading",
]
LABELED_COLUMNS = [*RAW_COLUMNS, "label", "activity", "subject_id", "hand", "session_id"]
LABELED_HEADER = ",".join(LABELED_COLUMNS)

ACTIVITY_CATALOG: list[dict[str, Any]] = [
    {
        "code": "sos_wrist_twist",
        "key": "1",
        "name": "Triple Wrist Twist",
        "category": "sos",
        "label": 1,
        "mode": "clip",
        "duration_s": 2.5,
        "target_clips": 20,
        "instruction": "Putar pergelangan bolak-balik (telapak atas-bawah) 3x cepat dalam 1.5 hingga 2 detik.",
    },
    {
        "code": "adl_idle",
        "key": "2",
        "name": "Diam Santai",
        "category": "adl",
        "label": 0,
        "mode": "continuous",
        "duration_s": 30.0,
        "target_clips": 1,
        "instruction": "Duduk atau berdiri santai dengan tangan rileks di samping tubuh atau pangkuan.",
    },
    {
        "code": "adl_walking",
        "key": "3",
        "name": "Jalan Santai & Cepat",
        "category": "adl",
        "label": 0,
        "mode": "continuous",
        "duration_s": 45.0,
        "target_clips": 1,
        "instruction": "Berjalan santai lalu agak cepat melintasi ruangan dengan ayunan tangan alami.",
    },
    {
        "code": "adl_typing",
        "key": "4",
        "name": "Main HP",
        "category": "adl",
        "label": 0,
        "mode": "continuous",
        "duration_s": 30.0,
        "target_clips": 1,
        "instruction": "Pegang ponsel lalu lakukan aktivitas scrolling atau mengetik pesan seperti biasa.",
    },
    {
        "code": "adl_eating",
        "key": "5",
        "name": "Makan / Angkat Gelas",
        "category": "adl",
        "label": 0,
        "mode": "continuous",
        "duration_s": 30.0,
        "target_clips": 1,
        "instruction": "Simulasi menyuap makanan atau mengangkat gelas minum ke arah mulut.",
    },
    {
        "code": "adl_reaching",
        "key": "6",
        "name": "Ambil & Taruh Barang",
        "category": "adl",
        "label": 0,
        "mode": "continuous",
        "duration_s": 30.0,
        "target_clips": 1,
        "instruction": "Menjangkau, mengambil benda di meja (botol, pulpen, mouse), lalu meletakkannya kembali.",
    },
    {
        "code": "adl_waving",
        "key": "7",
        "name": "Melambaikan Tangan",
        "category": "hard_negative",
        "label": 0,
        "mode": "continuous",
        "duration_s": 20.0,
        "target_clips": 1,
        "instruction": "Lambaikan telapak tangan ke depan atau samping secara wajar dan ritmis.",
    },
    {
        "code": "adl_clapping",
        "key": "8",
        "name": "Tepuk Tangan",
        "category": "hard_negative",
        "label": 0,
        "mode": "continuous",
        "duration_s": 20.0,
        "target_clips": 1,
        "instruction": "Bertepuk tangan secara wajar dan berirama dengan kedua telapak tangan.",
    },
    {
        "code": "adl_writing",
        "key": "9",
        "name": "Muter Gagang Pintu",
        "category": "hard_negative",
        "label": 0,
        "mode": "continuous",
        "duration_s": 30.0,
        "target_clips": 1,
        "instruction": "Simulasi memegang dan memutar handle pintu ke bawah dan ke atas secara berulang.",
    },
]
ACTIVITY_BY_CODE = {item["code"]: item for item in ACTIVITY_CATALOG}

SUBJECT_PATTERN = re.compile(r"^[A-Za-z0-9_-]{2,20}$")


def sanitize_subject(raw: str) -> str:
    cleaned = raw.strip().upper()
    if not SUBJECT_PATTERN.match(cleaned):
        raise ValueError("ID subjek harus 2 sampai 20 karakter (huruf, angka, _ atau -), contoh: S01.")
    return cleaned


def sanitize_hand(raw: str) -> str:
    val = raw.strip().lower()
    if val not in ("left", "right"):
        raise ValueError("Pilihan tangan harus 'left' atau 'right'.")
    return val


def parse_kv(line: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for tok in line.replace("#", " ").split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out[k] = v
    return out


def parse_csv_row(line: str) -> tuple[str, int, list[float]] | None:
    """Parse baris CSV 14 kolom GY-87 atau 7 kolom IMU (timestamp_ms,ax,ay,az,gx,gy,gz)."""
    parts = line.split(",")
    if len(parts) == 14:
        try:
            t_ms = int(parts[0])
            vals = [float(x) for x in parts[1:]]
        except ValueError:
            return None
        return line, t_ms, vals
    if len(parts) == 7:
        try:
            t_ms = int(parts[0])
            ax, ay, az, gx, gy, gz = (float(x) for x in parts[1:])
        except ValueError:
            return None
        acc_mag = math.sqrt(ax * ax + ay * ay + az * az)
        roll = math.degrees(math.atan2(ay, az))
        pitch = math.degrees(math.atan2(-ax, math.sqrt(ay * ay + az * az)))
        vals = [ax, ay, az, acc_mag, gx, gy, gz, roll, pitch, 0.0, 0.0, 0.0, 0.0]
        raw14 = (
            f"{t_ms},{ax:.4f},{ay:.4f},{az:.4f},{acc_mag:.4f},"
            f"{gx:.2f},{gy:.2f},{gz:.2f},{roll:.2f},{pitch:.2f},0.00,0.00,0.00,0.00"
        )
        return raw14, t_ms, vals
    return None


def list_serial_ports() -> list[dict[str, str]]:
    if serial_list_ports is None:
        return []
    out: list[dict[str, str]] = []
    try:
        for p in serial_list_ports.comports():
            out.append({"device": str(p.device), "description": str(p.description or p.device)})
    except OSError:
        pass
    return out


EXPECTED_ESP32_SSID = "SOS-Collector"
_wifi_cache: dict[str, Any] = {"ts": 0.0, "ssid": ""}


def detect_wifi_ssid() -> str:
    """Deteksi nama Wi-Fi aktif di Windows (cached 2.5 detik agar bebas lag)."""
    now = time.monotonic()
    if now - _wifi_cache["ts"] < 2.5:
        return str(_wifi_cache["ssid"])
    ssid = ""
    if sys.platform == "win32":
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            out = subprocess.check_output(
                ["netsh", "wlan", "show", "interfaces"],
                stderr=subprocess.DEVNULL,
                timeout=1.5,
                creationflags=flags,
            ).decode("utf-8", "replace")
            for raw_line in out.splitlines():
                line = raw_line.strip()
                if line.startswith("SSID") and not line.startswith("BSSID") and ":" in line:
                    ssid = line.split(":", 1)[1].strip()
                    break
        except (OSError, subprocess.SubprocessError):
            ssid = ""
    _wifi_cache["ts"] = now
    _wifi_cache["ssid"] = ssid
    return ssid


def get_lan_ips() -> list[str]:
    ips: list[str] = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("192.168.4.1", 5000))
        local_ip = probe.getsockname()[0]
        probe.close()
        if local_ip and not local_ip.startswith("127."):
            if local_ip in ips:
                ips.remove(local_ip)
            ips.insert(0, local_ip)
    except OSError:
        pass
    return ips


def count_csv_rows_fast(path: Path) -> int:
    try:
        with path.open("rb") as f:
            lines = sum(1 for _ in f)
        return max(0, lines - 1)
    except OSError:
        return 0


def parse_recording_filename(name: str) -> dict[str, str] | None:
    """Parse `<subject>_[left|right_]<activity>_<stamp>.csv` atau `synth_*`."""
    if not name.endswith(".csv"):
        return None
    stem = name[:-4]
    if stem.startswith("synth_"):
        return None
    for act in ACTIVITY_CATALOG:
        code = act["code"]
        token = f"_{code}_"
        idx = stem.find(token)
        if idx > 0:
            prefix = stem[:idx]
            rest = stem[idx + len(token) :]
            hand = "left"
            subject = prefix
            if prefix.endswith("_left"):
                subject = prefix[:-5]
                hand = "left"
            elif prefix.endswith("_right"):
                subject = prefix[:-6]
                hand = "right"
            return {
                "subject_id": subject,
                "hand": hand,
                "activity": code,
                "stamp": rest,
            }
    return None


def scan_recordings(target_dir: Path, subject_id: str, hand: str) -> dict[str, Any]:
    """Scan real CSV files in target_dir and return structured progress."""
    per_activity: dict[str, dict[str, Any]] = {
        a["code"]: {"files": 0, "rows": 0, "duration_s": 0.0, "latest_file": ""}
        for a in ACTIVITY_CATALOG
    }
    subject_files: list[dict[str, Any]] = []
    all_subjects_left: set[str] = set()
    all_subjects_right: set[str] = set()
    total_real_files = 0
    synth_files = 0

    if target_dir.exists():
        for path in sorted(target_dir.glob("*.csv"), key=lambda p: p.stat().st_mtime, reverse=True):
            if path.name.startswith("synth_"):
                synth_files += 1
                continue
            meta = parse_recording_filename(path.name)
            if not meta:
                continue
            total_real_files += 1
            if meta["hand"] == "left":
                all_subjects_left.add(meta["subject_id"])
            else:
                all_subjects_right.add(meta["subject_id"])

            if meta["subject_id"].upper() == subject_id.upper() and meta["hand"] == hand:
                rows = count_csv_rows_fast(path)
                dur_s = round(rows / float(SAMPLING_RATE_HZ), 2)
                act_code = meta["activity"]
                bucket = per_activity[act_code]
                bucket["files"] += 1
                bucket["rows"] += rows
                bucket["duration_s"] = round(bucket["duration_s"] + dur_s, 2)
                if not bucket["latest_file"]:
                    bucket["latest_file"] = path.name
                subject_files.append(
                    {
                        "filename": path.name,
                        "activity": act_code,
                        "activity_name": ACTIVITY_BY_CODE[act_code]["name"],
                        "category": ACTIVITY_BY_CODE[act_code]["category"],
                        "rows": rows,
                        "duration_s": dur_s,
                        "size_kb": round(path.stat().st_size / 1024.0, 1),
                        "modified": time.strftime("%H:%M:%S", time.localtime(path.stat().st_mtime)),
                    }
                )

    return {
        "directory": str(target_dir),
        "subject_id": subject_id,
        "hand": hand,
        "per_activity": per_activity,
        "files": subject_files,
        "summary": {
            "total_real_files": total_real_files,
            "synth_files_present": synth_files,
            "subjects_left": len(all_subjects_left),
            "subjects_right": len(all_subjects_right),
            "total_unique_subjects": len(all_subjects_left | all_subjects_right),
        },
    }


class CaptureSession:
    """State rekaman aktif untuk satu klip atau satu sesi ADL."""

    def __init__(
        self,
        subject_id: str,
        hand: str,
        activity: str,
        duration_s: float,
        countdown_s: float,
        manual_stop: bool,
        target_dir: Path,
        is_sim: bool,
    ) -> None:
        self.subject_id = subject_id
        self.hand = hand
        self.activity = activity
        self.label = int(ACTIVITIES[activity])
        self.duration_s = max(0.0, duration_s)
        self.manual_stop = manual_stop or self.duration_s <= 0.0
        self.target_rows = 0 if self.manual_stop else max(100, int(round(self.duration_s * SAMPLING_RATE_HZ)))
        self.countdown_s = max(0.0, countdown_s)
        self.created_at = time.monotonic()
        self.record_start_at = self.created_at + self.countdown_s
        self.stamp = time.strftime("%Y%m%d_%H%M%S")
        self.target_dir = target_dir
        self.is_sim = is_sim

        self.rows: list[str] = []
        self.prev_t_ms: int | None = None
        self.min_dt: int | None = None
        self.max_dt: int | None = None
        self.missed: int = 0

    @property
    def phase(self) -> str:
        return "countdown" if time.monotonic() < self.record_start_at else "recording"

    @property
    def countdown_remaining(self) -> float:
        return max(0.0, self.record_start_at - time.monotonic())

    def append_sample(self, raw_line: str, t_ms: int) -> bool:
        """Append 1 row if recording has started. Returns True when target_rows reached."""
        if self.phase != "recording":
            return False
        if self.prev_t_ms is not None:
            dt = t_ms - self.prev_t_ms
            if self.min_dt is None or dt < self.min_dt:
                self.min_dt = dt
            if self.max_dt is None or dt > self.max_dt:
                self.max_dt = dt
            if dt >= 35:
                self.missed += max(1, int(round(dt / 20.0)) - 1)
        self.prev_t_ms = t_ms
        self.rows.append(f"{raw_line},{self.label},{self.activity},{self.subject_id},{self.hand},{self.stamp}")
        if not self.manual_stop and len(self.rows) >= self.target_rows:
            return True
        return False

    def save_atomic(self) -> dict[str, Any]:
        self.target_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{self.subject_id}_{self.hand}_{self.activity}_{self.stamp}.csv"
        final_path = self.target_dir / fname
        # Hindari tabrakan nama jika 2 klip cepat selesai di detik yang sama
        suffix = 1
        while final_path.exists():
            fname = f"{self.subject_id}_{self.hand}_{self.activity}_{self.stamp}_{suffix:02d}.csv"
            final_path = self.target_dir / fname
            suffix += 1
        tmp_path = final_path.with_suffix(".csv.tmp")
        with tmp_path.open("w", encoding="utf-8", newline="\n") as f:
            f.write(LABELED_HEADER + "\n")
            if self.rows:
                f.write("\n".join(self.rows) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, final_path)
        n_rows = len(self.rows)
        return {
            "filename": final_path.name,
            "path": str(final_path),
            "subject_id": self.subject_id,
            "hand": self.hand,
            "activity": self.activity,
            "activity_name": ACTIVITY_BY_CODE[self.activity]["name"],
            "rows": n_rows,
            "duration_s": round(n_rows / float(SAMPLING_RATE_HZ), 2),
            "missed": self.missed,
            "min_dt": self.min_dt or 0,
            "max_dt": self.max_dt or 0,
            "is_sim": self.is_sim,
            "saved_at": time.strftime("%H:%M:%S"),
        }

    def to_dict(self) -> dict[str, Any]:
        n_rows = len(self.rows)
        elapsed_s = round(n_rows / float(SAMPLING_RATE_HZ), 2)
        progress = 0.0
        if not self.manual_stop and self.target_rows > 0:
            progress = min(1.0, n_rows / float(self.target_rows))
        return {
            "active": True,
            "phase": self.phase,
            "countdown_remaining": round(self.countdown_remaining, 2),
            "subject_id": self.subject_id,
            "hand": self.hand,
            "activity": self.activity,
            "activity_name": ACTIVITY_BY_CODE[self.activity]["name"],
            "category": ACTIVITY_BY_CODE[self.activity]["category"],
            "instruction": ACTIVITY_BY_CODE[self.activity]["instruction"],
            "manual_stop": self.manual_stop,
            "rows": n_rows,
            "target_rows": self.target_rows,
            "elapsed_s": elapsed_s,
            "duration_s": self.duration_s,
            "progress": round(progress, 4),
            "missed": self.missed,
            "is_sim": self.is_sim,
        }


class WiFiCollectorEngine:
    """Manajer koneksi persisten 50 Hz (Wi-Fi TCP real atau Simulator)."""

    def __init__(self, default_host: str = "192.168.4.1", default_port: int = 5000) -> None:
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None
        self._sock: socket.socket | None = None
        self._ser: Any = None

        self.mode: str = "wifi"  # wifi | usb | sim
        self.host: str = default_host
        self.port: int = default_port
        self.serial_port: str = ""
        self.baud: int = 115200
        self.status: str = "disconnected"  # disconnected | connecting | ready | calibrating | streaming | error
        self.status_message: str = "Belum terhubung. Sambungkan Wi-Fi ke SOS-Collector lalu klik Sambungkan."
        self.cal_phase: str = ""  # still | mag | ok | ""
        self.device_info: dict[str, str] = {}
        self.error_detail: str = ""
        self.event_log: collections.deque[dict[str, str]] = collections.deque(maxlen=40)

        # Telemetry ring buffer & sequence counter untuk SSE zero-lag
        self._seq: int = 0
        self._samples: collections.deque[tuple[int, list[float]]] = collections.deque(maxlen=600)
        self._ts_window: collections.deque[int] = collections.deque(maxlen=60)
        self.stream_rows_total: int = 0
        self.stream_gaps_total: int = 0
        self.measured_hz: float = 0.0
        self.last_dt_ms: int = 0
        self._prev_stream_t: int | None = None
        self._last_sample_wall: float = 0.0
        self.latest_orientation: dict[str, float] = {"roll": 0.0, "pitch": 0.0, "heading": 0.0, "acc_mag": 0.0}

        # Active capture & last saved feedback
        self._capture: CaptureSession | None = None
        self.last_saved: dict[str, Any] | None = None
        self.save_seq: int = 0

    def _log(self, level: str, text: str) -> None:
        self.event_log.appendleft({"time": time.strftime("%H:%M:%S"), "level": level, "text": text})

    def connect(
        self,
        mode: str,
        host: str = "192.168.4.1",
        port: int = 5000,
        auto_start: bool = True,
        serial_port: str = "",
        baud: int = 115200,
    ) -> dict[str, Any]:
        self.disconnect(silent=True)
        with self._lock:
            self.mode = mode if mode in ("wifi", "usb", "sim") else "wifi"
            self.host = host.strip() or "192.168.4.1"
            self.port = int(port)
            self.serial_port = serial_port.strip()
            self.baud = int(baud)
            self.error_detail = ""
            self.cal_phase = ""
            self.device_info = {}
            self.stream_rows_total = 0
            self.stream_gaps_total = 0
            self.measured_hz = 0.0
            self.last_dt_ms = 0
            self._prev_stream_t = None
            self._last_sample_wall = 0.0
            self._ts_window.clear()
            self._samples.clear()
            self._stop_event = threading.Event()

            if self.mode == "sim":
                self.status = "streaming"
                self.status_message = "Mode Simulasi 50 Hz aktif. File tersimpan terpisah di data/wifi_rekaman/sim_test."
                self.device_info = {"device": "simulator-gy87", "fw": "sim-1.0", "rate_hz": "50", "mag": "HMC5883L"}
                self._log("info", "Mode Simulasi 50 Hz dimulai (aman, tidak mencampur data/raw).")
                self._worker = threading.Thread(
                    target=self._sim_loop, args=(self._stop_event,), daemon=True, name="sim-50hz"
                )
            elif self.mode == "usb":
                if not self.serial_port:
                    ports = list_serial_ports()
                    if ports:
                        self.serial_port = ports[0]["device"]
                if not self.serial_port:
                    self.status = "error"
                    self.status_message = "Tidak ada port USB (COM) terdeteksi. Colok kabel data ESP32-S3 lalu coba lagi."
                    self._log("error", "Gagal konek USB: tidak ada port COM ditemukan.")
                    return self.get_state()
                self.status = "connecting"
                self.status_message = f"Membuka kabel USB {self.serial_port} ({self.baud} bps)..."
                self._log("info", f"Membuka Serial USB {self.serial_port} @ {self.baud} bps...")
                self._worker = threading.Thread(
                    target=self._usb_loop,
                    args=(self._stop_event, self.serial_port, self.baud),
                    daemon=True,
                    name="usb-50hz",
                )
            else:
                self.status = "connecting"
                self.status_message = f"Menghubungkan ke gelang {self.host}:{self.port}..."
                self._log("info", f"Menghubungkan TCP ke {self.host}:{self.port} ...")
                self._worker = threading.Thread(
                    target=self._wifi_loop,
                    args=(self._stop_event, self.host, self.port, auto_start),
                    daemon=True,
                    name="wifi-50hz",
                )
            self._worker.start()
        return self.get_state()

    def send_start(self) -> dict[str, Any]:
        with self._lock:
            if self.mode == "wifi" and self._sock is not None and self.status == "ready":
                try:
                    self._sock.sendall(b"START\n")
                    self.status = "calibrating"
                    self.status_message = "Kalibrasi dimulai. Ikuti tanda getar pada gelang."
                    self._log("info", "Mengirim START ke gelang...")
                except OSError as exc:
                    self.status = "error"
                    self.error_detail = str(exc)
                    self.status_message = "Gagal mengirim START ke gelang."
        return self.get_state()

    def recalibrate(self) -> dict[str, Any]:
        host, port, mode = self.host, self.port, self.mode
        if mode == "sim":
            with self._lock:
                self._log("info", "Kalibrasi ulang di Mode Simulasi selesai.")
            return self.get_state()
        self.disconnect(silent=True)
        time.sleep(0.35)
        return self.connect("wifi", host, port, auto_start=True)

    def disconnect(self, silent: bool = False) -> dict[str, Any]:
        with self._lock:
            self._capture = None
            stop_ev = self._stop_event
            sock = self._sock
            ser = self._ser
            worker = self._worker
            stop_ev.set()
            if sock is not None:
                try:
                    sock.sendall(b"STOP\n")
                except OSError:
                    pass
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    sock.close()
                except OSError:
                    pass
                self._sock = None
            if ser is not None:
                try:
                    ser.close()
                except Exception:
                    pass
                self._ser = None
        if worker is not None and worker.is_alive() and worker is not threading.current_thread():
            worker.join(timeout=2.0)
        with self._lock:
            self._worker = None
            if not silent:
                self.status = "disconnected"
                self.cal_phase = ""
                self.measured_hz = 0.0
                self.status_message = "Koneksi diputus. Klik Sambungkan untuk memulai sesi baru."
                self._log("info", "Sesi Wi-Fi dihentikan.")
        return self.get_state()

    def start_recording(
        self,
        subject_id: str,
        hand: str,
        activity: str,
        duration_s: float | None = None,
        countdown_s: float = 0.0,
        manual_stop: bool = False,
    ) -> dict[str, Any]:
        subj = sanitize_subject(subject_id)
        h = sanitize_hand(hand)
        if activity not in ACTIVITY_BY_CODE:
            raise ValueError(f"Aktivitas tidak dikenal: {activity}")
        act_info = ACTIVITY_BY_CODE[activity]
        dur = float(act_info["duration_s"]) if duration_s is None else float(duration_s)

        with self._lock:
            if self.status != "streaming":
                ssid = detect_wifi_ssid()
                if ssid and ssid.lower() != EXPECTED_ESP32_SSID.lower():
                    raise RuntimeError(
                        f"ESP32-S3 belum terhubung. Wi-Fi laptop masih di '{ssid}', bukan '{EXPECTED_ESP32_SSID}'."
                    )
                raise RuntimeError(
                    f"ESP32-S3 belum terhubung. Sambungkan Wi-Fi ke '{EXPECTED_ESP32_SSID}' lalu klik Sambungkan."
                )
            if self._capture is not None:
                raise RuntimeError("Masih ada rekaman yang berjalan. Hentikan dulu sebelum memulai rekaman baru.")
            is_sim = self.mode == "sim"
            target_dir = SIM_REKAMAN_DIR if is_sim else DATA_RAW_DIR
            self._capture = CaptureSession(
                subject_id=subj,
                hand=h,
                activity=activity,
                duration_s=dur,
                countdown_s=countdown_s,
                manual_stop=manual_stop,
                target_dir=target_dir,
                is_sim=is_sim,
            )
            mode_txt = "stop manual" if self._capture.manual_stop else f"{dur:.1f} detik"
            self._log("info", f"Mulai rekam {subj} ({h}) - {act_info['name']} ({mode_txt}).")
        return self.get_state()

    def stop_recording(self, save: bool = True) -> dict[str, Any]:
        saved_meta: dict[str, Any] | None = None
        with self._lock:
            cap = self._capture
            self._capture = None
        if cap is not None:
            if save and len(cap.rows) > 0:
                saved_meta = cap.save_atomic()
                with self._lock:
                    self.last_saved = saved_meta
                    self.save_seq += 1
                    self._log(
                        "ok",
                        f"Tersimpan {saved_meta['filename']} ({saved_meta['rows']} sampel, celah {saved_meta['missed']}).",
                    )
            else:
                with self._lock:
                    self._log("warn", f"Rekaman {ACTIVITY_BY_CODE[cap.activity]['name']} dibatalkan (tidak disimpan).")
        return {"state": self.get_state(), "saved": saved_meta}

    def _ingest_sample(self, raw_line: str, t_ms: int, vals: list[float]) -> None:
        finished_cap: CaptureSession | None = None
        with self._lock:
            if self._prev_stream_t is not None:
                dt = t_ms - self._prev_stream_t
                if 0 < dt < 5000:
                    self.last_dt_ms = dt
                    if dt >= 35:
                        self.stream_gaps_total += max(1, int(round(dt / 20.0)) - 1)
            self._prev_stream_t = t_ms
            self._last_sample_wall = time.monotonic()
            self._ts_window.append(t_ms)
            if len(self._ts_window) >= 10:
                span_ms = self._ts_window[-1] - self._ts_window[0]
                if span_ms > 0:
                    self.measured_hz = round((len(self._ts_window) - 1) * 1000.0 / span_ms, 1)

            self.stream_rows_total += 1
            self._seq += 1
            # Compact vector for UI canvas: [t_ms, ax, ay, az, acc_mag, gx, gy, gz, roll, pitch, heading]
            compact = [
                t_ms,
                vals[0], vals[1], vals[2], vals[3],
                vals[4], vals[5], vals[6],
                vals[7], vals[8], vals[12],
            ]
            self._samples.append((self._seq, compact))
            self.latest_orientation = {
                "acc_mag": round(vals[3], 3),
                "roll": round(vals[7], 1),
                "pitch": round(vals[8], 1),
                "heading": round(vals[12], 1),
            }

            if self._capture is not None:
                if self._capture.append_sample(raw_line, t_ms):
                    finished_cap = self._capture
                    self._capture = None

        if finished_cap is not None:
            saved_meta = finished_cap.save_atomic()
            with self._lock:
                self.last_saved = saved_meta
                self.save_seq += 1
                self._log(
                    "ok",
                    f"Selesai {saved_meta['filename']} ({saved_meta['rows']} sampel, celah {saved_meta['missed']}).",
                )

    def _handle_meta_line(self, line: str, sock: socket.socket, auto_start: bool) -> None:
        with self._lock:
            if line.startswith("# HELLO"):
                self.device_info = parse_kv(line)
                self._log("info", f"Terhubung ke {self.device_info.get('device', 'ESP32-S3')} ({self.device_info.get('mag', 'GY-87')}).")
            elif line.startswith("# READY"):
                if auto_start:
                    self.status = "calibrating"
                    self.cal_phase = "still"
                    self.status_message = "Siap kalibrasi. Ikuti 3 getar pendek (tahan diam), lalu 1 getar panjang (putar pelan)."
                    self._log("info", "Gelang READY. Mengirim perintah START otomatis...")
                    try:
                        sock.sendall(b"START\n")
                    except OSError as exc:
                        self.status = "error"
                        self.error_detail = str(exc)
                else:
                    self.status = "ready"
                    self.status_message = "Gelang terhubung dan siap. Klik Mulai Kalibrasi."
                    self._log("info", "Gelang READY, menunggu START.")
            elif line.startswith("# CAL_STILL_RETRY"):
                self.cal_phase = "still"
                self.status_message = "Masih terdeteksi gerak. Tahan pergelangan diam sampai getar berikutnya."
                self._log("warn", line[2:])
            elif line.startswith("# CAL_STILL_RESULT"):
                self._log("info", line[2:])
            elif line.startswith("# CAL_STILL"):
                self.status = "calibrating"
                self.cal_phase = "still"
                self.status_message = "Fase 1/2: 3 getar pendek. Tahan pergelangan DIAM sekitar 2 detik."
                self._log("info", "Kalibrasi fase 1: tahan diam.")
            elif line.startswith("# CAL_MAG_RESULT"):
                self._log("info", line[2:])
            elif line.startswith("# CAL_MAG_WARN"):
                self._log("warn", line[2:])
            elif line.startswith("# CAL_MAG"):
                self.status = "calibrating"
                self.cal_phase = "mag"
                self.status_message = "Fase 2/2: 1 getar panjang. Putar pergelangan pelan membentuk lingkaran."
                self._log("info", "Kalibrasi fase 2: putar kompas pelan.")
            elif line.startswith("# CAL_OK"):
                self.cal_phase = "ok"
                self.status_message = "Kalibrasi berhasil. Memulai aliran data 50 Hz..."
                self._log("ok", "Kalibrasi selesai (CAL_OK).")
            elif line.startswith("# STREAM_START"):
                self.status = "streaming"
                self.cal_phase = "ok"
                self.status_message = "Aliran GY-87 50 Hz aktif. Pilih tombol gerakan kapan saja tanpa kalibrasi ulang."
                self._log("ok", "Aliran 50 Hz aktif. Siap merekam.")
            elif "CAL_FAIL" in line or "CAL_ABORT" in line:
                self.status = "error"
                self.error_detail = line[2:]
                self.status_message = f"Kalibrasi gagal: {line[2:]}"
                self._log("error", line[2:])
            elif line.startswith("# STAT"):
                self._log("info", line[2:])

    def _wifi_loop(self, stop_ev: threading.Event, host: str, port: int, auto_start: bool) -> None:
        sock: socket.socket | None = None
        try:
            sock = socket.create_connection((host, port), timeout=3.5)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 512 * 1024)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            sock.settimeout(1.0)
            with self._lock:
                if stop_ev.is_set():
                    sock.close()
                    return
                self._sock = sock
                self.status_message = "TCP tersambung, menunggu sinyal READY dari gelang..."
        except OSError as exc:
            ssid = detect_wifi_ssid()
            with self._lock:
                if not stop_ev.is_set():
                    self.status = "error"
                    self.error_detail = str(exc)
                    if ssid and ssid.lower() != EXPECTED_ESP32_SSID.lower():
                        self.status_message = (
                            f"Wi-Fi laptop masih di '{ssid}', bukan '{EXPECTED_ESP32_SSID}'. "
                            "Pindahkan Wi-Fi ke SOS-Collector (sandi: soscollect), lalu klik Sambung Ulang."
                        )
                    else:
                        self.status_message = (
                            f"Gelang tidak merespons di {host}:{port}. "
                            "Pastikan ESP32-S3 menyala dan Wi-Fi tersambung ke SOS-Collector."
                        )
                    self._log("error", f"Gagal konek ke {host}:{port} (SSID={ssid or 'kosong'}): {exc}")
            return

        buf = b""
        last_rx = time.monotonic()
        try:
            while not stop_ev.is_set():
                try:
                    chunk = sock.recv(8192)
                except socket.timeout:
                    idle_s = time.monotonic() - last_rx
                    if self.status == "streaming" and idle_s > 3.0:
                        with self._lock:
                            self._capture = None
                            self.status = "error"
                            self.measured_hz = 0.0
                            self.error_detail = "stream_timeout"
                            self.status_message = (
                                "Aliran Wi-Fi ESP32-S3 terhenti (> 3 dtk tanpa data). "
                                "Klik Sambung Ulang atau gunakan Kabel USB."
                            )
                            self._log("error", "Watchdog: aliran Wi-Fi macet > 3 dtk, socket ditutup otomatis.")
                        break
                    if self.status in ("connecting", "ready") and idle_s > 10.0:
                        with self._lock:
                            self.status = "error"
                            self.status_message = "Gelang tidak merespons dalam 10 detik. Coba restart ESP32-S3."
                            self._log("error", "Timeout menunggu READY dari ESP32-S3.")
                        break
                    continue
                if not chunk:
                    break
                last_rx = time.monotonic()
                buf += chunk
                while b"\n" in buf:
                    raw, buf = buf.split(b"\n", 1)
                    line = raw.decode("utf-8", "replace").strip("\r\n")
                    if not line:
                        continue
                    if line.startswith("#"):
                        self._handle_meta_line(line, sock, auto_start)
                    elif line.startswith("timestamp_ms,"):
                        continue
                    else:
                        parsed = parse_csv_row(line)
                        if parsed is not None:
                            raw14, t_ms, vals = parsed
                            self._ingest_sample(raw14, t_ms, vals)
        except OSError as exc:
            if not stop_ev.is_set():
                with self._lock:
                    self._capture = None
                    self.status = "error"
                    self.measured_hz = 0.0
                    self.error_detail = str(exc)
                    self.status_message = f"Koneksi Wi-Fi terputus: {exc}. Klik Sambung Ulang atau pakai Kabel USB."
                    self._log("error", f"Koneksi putus: {exc}")
        finally:
            try:
                sock.close()
            except OSError:
                pass
            with self._lock:
                if self._sock is sock:
                    self._sock = None
                if not stop_ev.is_set() and self.status not in ("error", "disconnected"):
                    self._capture = None
                    self.status = "disconnected"
                    self.measured_hz = 0.0
                    self.status_message = "Gelang menutup sesi. Klik Sambungkan untuk sesi baru."
                    self._log("warn", "Sesi TCP ditutup oleh gelang.")

    def _usb_loop(self, stop_ev: threading.Event, com_port: str, baud: int) -> None:
        """Membaca aliran CSV 50 Hz langsung melalui Kabel Data USB (Serial COM)."""
        if serial is None:
            with self._lock:
                self.status = "error"
                self.status_message = "Paket pyserial belum terpasang. Jalankan `npm run setup`."
            return
        ser = None
        try:
            # Penting untuk ESP32-S3 Native USB-CDC di Windows: set DTR/RTS False SEBELUM open()
            # agar ESP32-S3 tidak ikut ter-reset dan menyebabkan ClearCommError.
            ser = serial.Serial()
            ser.port = com_port
            ser.baudrate = baud
            ser.timeout = 1.0
            ser.dtr = False
            ser.rts = False
            ser.open()
            with self._lock:
                if stop_ev.is_set():
                    ser.close()
                    return
                self._ser = ser
                self.device_info = {"device": f"USB {com_port}", "fw": "serial-csv", "rate_hz": "50", "mag": "GY-87"}
                self.status_message = f"Kabel USB {com_port} terbuka, menunggu data CSV 50 Hz..."
        except Exception as exc:
            with self._lock:
                if not stop_ev.is_set():
                    self.status = "error"
                    self.error_detail = str(exc)
                    self.status_message = (
                        f"Gagal membuka {com_port}: {exc}. Tutup Serial Monitor Arduino IDE jika sedang terbuka."
                    )
                    self._log("error", f"Gagal buka {com_port}: {exc}")
            return

        opened_at = time.monotonic()
        last_csv_at = 0.0
        non_csv_seen = 0
        got_first_csv = False

        try:
            while not stop_ev.is_set():
                raw_bytes = ser.readline()
                now = time.monotonic()
                if not raw_bytes:
                    if got_first_csv and (now - last_csv_at) > 3.5:
                        with self._lock:
                            self._capture = None
                            self.status = "error"
                            self.measured_hz = 0.0
                            self.status_message = f"Aliran USB {com_port} terhenti (> 3.5 dtk tanpa data). Cek kabel data."
                            self._log("error", f"USB {com_port} timeout > 3.5 dtk.")
                        break
                    if not got_first_csv and (now - opened_at) > 5.0:
                        with self._lock:
                            self.status = "error"
                            self.status_message = (
                                f"{com_port} terbuka tetapi belum mengirim CSV 50 Hz. "
                                "Flash firmware_ai/esp32_s3_data_collector.ino untuk mode Kabel USB."
                            )
                            self._log("error", f"{com_port} tidak mengirim CSV 50 Hz dalam 5 dtk.")
                        break
                    continue

                line = raw_bytes.decode("utf-8", "replace").strip("\r\n")
                if not line or line.startswith("#") or line.startswith("timestamp_ms,"):
                    continue
                parsed = parse_csv_row(line)
                if parsed is not None:
                    raw14, t_ms, vals = parsed
                    if not got_first_csv:
                        got_first_csv = True
                        with self._lock:
                            self.status = "streaming"
                            self.status_message = f"Kabel USB {com_port} aktif (50 Hz). Siap merekam tanpa putus."
                            self._log("ok", f"Aliran CSV 50 Hz aktif via USB {com_port}.")
                    last_csv_at = now
                    self._ingest_sample(raw14, t_ms, vals)
                else:
                    non_csv_seen += 1
                    if not got_first_csv and non_csv_seen >= 3 and (now - opened_at) > 2.5:
                        with self._lock:
                            self.status = "error"
                            self.status_message = (
                                f"{com_port} mengirim log non-CSV ('{line[:28]}...'). "
                                "Flash firmware_ai/esp32_s3_data_collector.ino agar bisa rekam lewat Kabel USB."
                            )
                            self._log("error", f"{com_port} bukan format CSV 50 Hz: {line[:40]}")
                        break
        except Exception as exc:
            if not stop_ev.is_set():
                with self._lock:
                    self._capture = None
                    self.status = "error"
                    self.measured_hz = 0.0
                    self.status_message = f"Kabel USB {com_port} terputus: {exc}"
                    self._log("error", f"USB {com_port} error: {exc}")
        finally:
            try:
                ser.close()
            except Exception:
                pass
            with self._lock:
                if self._ser is ser:
                    self._ser = None
                if not stop_ev.is_set() and self.status not in ("error", "disconnected"):
                    self._capture = None
                    self.status = "disconnected"
                    self.measured_hz = 0.0
                    self.status_message = f"Kabel USB {com_port} ditutup."
                    self._log("info", f"Sesi USB {com_port} selesai.")

    def _sim_loop(self, stop_ev: threading.Event) -> None:
        """Generator GY-87 50 Hz realistis untuk pengujian UI tanpa perangkat keras."""
        t0 = time.monotonic()
        step = 0
        rng = random.Random(2026)
        while not stop_ev.is_set():
            target = t0 + step * 0.02
            now = time.monotonic()
            if target > now:
                stop_ev.wait(target - now)
                if stop_ev.is_set():
                    break
            t_sec = step * 0.02
            t_ms = int(round(t_sec * 1000))

            with self._lock:
                act = self._capture.activity if (self._capture and self._capture.phase == "recording") else "adl_idle"
                hand_sign = -1.0 if (self._capture and self._capture.hand == "right") else 1.0

            if act == "sos_wrist_twist":
                phase = 2.0 * math.pi * 1.75 * t_sec
                gx = hand_sign * 320.0 * math.sin(phase) + rng.gauss(0, 12.0)
                gy = 55.0 * math.cos(phase) + rng.gauss(0, 8.0)
                gz = 30.0 * math.sin(phase * 0.5) + rng.gauss(0, 6.0)
                ax = 0.12 * math.sin(phase) + rng.gauss(0, 0.04)
                ay = hand_sign * 0.65 * math.sin(phase) + rng.gauss(0, 0.05)
                az = 0.72 * math.cos(phase) + 0.25 + rng.gauss(0, 0.05)
            elif act == "adl_walking":
                phase = 2.0 * math.pi * 1.15 * t_sec
                ax = 0.35 * math.sin(phase) + rng.gauss(0, 0.05)
                ay = 0.28 * math.cos(phase) + rng.gauss(0, 0.05)
                az = 0.96 + 0.24 * math.sin(2.0 * phase) + rng.gauss(0, 0.04)
                gx = 28.0 * math.sin(phase) + rng.gauss(0, 5.0)
                gy = 45.0 * math.cos(phase) + rng.gauss(0, 6.0)
                gz = 20.0 * math.sin(phase) + rng.gauss(0, 4.0)
            elif act == "adl_waving":
                phase = 2.0 * math.pi * 2.1 * t_sec
                ax = 0.45 * math.sin(phase) + rng.gauss(0, 0.04)
                ay = 0.15 + rng.gauss(0, 0.03)
                az = 0.88 + 0.12 * math.cos(phase) + rng.gauss(0, 0.04)
                gx = 45.0 * math.sin(phase) + rng.gauss(0, 6.0)
                gy = 35.0 * math.cos(phase) + rng.gauss(0, 6.0)
                gz = 165.0 * math.sin(phase) + rng.gauss(0, 10.0)
            elif act == "adl_clapping":
                spike = 2.1 if (step % 22) in (0, 1) else 0.0
                ax = spike * 0.7 + rng.gauss(0, 0.05)
                ay = spike * 0.9 + rng.gauss(0, 0.05)
                az = 0.92 + spike * 0.4 + rng.gauss(0, 0.05)
                gx = rng.gauss(0, 14.0)
                gy = rng.gauss(0, 18.0)
                gz = rng.gauss(0, 12.0)
            elif act == "adl_writing":
                phase = 2.0 * math.pi * 0.65 * t_sec
                ax = 0.08 + rng.gauss(0, 0.02)
                ay = 0.22 * math.sin(phase) + rng.gauss(0, 0.03)
                az = 0.95 + rng.gauss(0, 0.02)
                gx = hand_sign * 95.0 * math.sin(phase) + rng.gauss(0, 6.0)
                gy = 18.0 * math.cos(phase) + rng.gauss(0, 4.0)
                gz = 12.0 * math.sin(phase) + rng.gauss(0, 4.0)
            else:
                ax = 0.04 + rng.gauss(0, 0.012)
                ay = 0.05 + rng.gauss(0, 0.012)
                az = 0.995 + rng.gauss(0, 0.012)
                gx = rng.gauss(0, 1.5)
                gy = rng.gauss(0, 1.5)
                gz = rng.gauss(0, 1.2)

            acc_mag = math.sqrt(ax * ax + ay * ay + az * az)
            roll = math.degrees(math.atan2(ay, az))
            pitch = math.degrees(math.atan2(-ax, math.sqrt(ay * ay + az * az)))
            mx = 42.0 + 4.0 * math.cos(t_sec * 0.3) + rng.gauss(0, 0.3)
            my = 18.0 + 4.0 * math.sin(t_sec * 0.3) + rng.gauss(0, 0.3)
            mz = -28.0 + rng.gauss(0, 0.3)
            heading = math.degrees(math.atan2(my, mx))
            if heading < 0.0:
                heading += 360.0

            raw_line = (
                f"{t_ms},{ax:.3f},{ay:.3f},{az:.3f},{acc_mag:.3f},"
                f"{gx:.2f},{gy:.2f},{gz:.2f},{roll:.2f},{pitch:.2f},"
                f"{mx:.2f},{my:.2f},{mz:.2f},{heading:.2f}"
            )
            vals = [ax, ay, az, acc_mag, gx, gy, gz, roll, pitch, mx, my, mz, heading]
            self._ingest_sample(raw_line, t_ms, vals)
            step += 1

    def get_stream_delta(self, since_seq: int) -> dict[str, Any]:
        # Hindari memanggil subprocess netsh saat streaming aktif agar nol jitter
        if self.status in ("disconnected", "error"):
            ssid = detect_wifi_ssid()
        else:
            ssid = str(_wifi_cache["ssid"])
        on_esp = ssid.lower() == EXPECTED_ESP32_SSID.lower() if ssid else False
        now = time.monotonic()
        with self._lock:
            new_samples = [vec for seq, vec in self._samples if seq > since_seq]
            latest_seq = self._seq
            fresh_hz = self.measured_hz
            if self.status == "streaming" and self._last_sample_wall > 0 and (now - self._last_sample_wall) > 1.5:
                fresh_hz = 0.0
            return {
                "seq": latest_seq,
                "samples": new_samples,
                "status": self.status,
                "status_message": self.status_message,
                "cal_phase": self.cal_phase,
                "mode": self.mode,
                "serial_port": self.serial_port,
                "wifi_ssid": ssid,
                "on_esp32_wifi": on_esp,
                "measured_hz": fresh_hz,
                "last_dt_ms": self.last_dt_ms,
                "stream_rows_total": self.stream_rows_total,
                "stream_gaps_total": self.stream_gaps_total,
                "orientation": self.latest_orientation,
                "capture": self._capture.to_dict() if self._capture else {"active": False},
                "save_seq": self.save_seq,
                "last_saved": self.last_saved,
                "error_detail": self.error_detail,
            }

    def get_state(self) -> dict[str, Any]:
        ssid = detect_wifi_ssid()
        on_esp = ssid.lower() == EXPECTED_ESP32_SSID.lower() if ssid else False
        with self._lock:
            return {
                "mode": self.mode,
                "host": self.host,
                "port": self.port,
                "serial_port": self.serial_port,
                "serial_ports": list_serial_ports(),
                "wifi_ssid": ssid,
                "on_esp32_wifi": on_esp,
                "status": self.status,
                "status_message": self.status_message,
                "cal_phase": self.cal_phase,
                "device_info": dict(self.device_info),
                "error_detail": self.error_detail,
                "measured_hz": self.measured_hz,
                "last_dt_ms": self.last_dt_ms,
                "stream_rows_total": self.stream_rows_total,
                "stream_gaps_total": self.stream_gaps_total,
                "orientation": dict(self.latest_orientation),
                "capture": self._capture.to_dict() if self._capture else {"active": False},
                "save_seq": self.save_seq,
                "last_saved": self.last_saved,
                "event_log": list(self.event_log)[:15],
                "activities": ACTIVITY_CATALOG,
                "lan_ips": get_lan_ips(),
            }


def make_handler(engine: WiFiCollectorEngine, http_port: int):
    content_types = {
        ".html": "text/html; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".woff2": "font/woff2",
        ".json": "application/json; charset=utf-8",
    }

    class StudioHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            return  # Jaga terminal tetap bersih agar tidak membebani stdout

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(min(length, 65536))
            try:
                data = json.loads(raw.decode("utf-8"))
                return data if isinstance(data, dict) else {}
            except json.JSONDecodeError:
                return {}

        def _serve_file(self, rel_path: str) -> None:
            target = (WEB_DIR / rel_path).resolve()
            if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "File tidak ditemukan")
                return
            data = target.read_bytes()
            ctype = content_types.get(target.suffix.lower(), "application/octet-stream")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/" or path == "/index.html":
                self._serve_file("index.html")
                return
            if path in ("/styles.css", "/app.js") or path.startswith("/fonts/"):
                self._serve_file(path.lstrip("/"))
                return
            if path in ("/logo.png", "/favicon.ico"):
                logo = ROOT_DIR / "assets" / "logo.png"
                if logo.is_file():
                    data = logo.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Cache-Control", "public, max-age=3600")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                self.send_error(HTTPStatus.NOT_FOUND)
                return

            if path == "/api/ports":
                self._send_json({"ports": list_serial_ports()})
                return

            if path == "/api/state":
                state = engine.get_state()
                state["http_port"] = http_port
                self._send_json(state)
                return

            if path == "/api/recordings":
                qs = parse_qs(parsed.query)
                subj = qs.get("subject_id", ["S01"])[0]
                hand = qs.get("hand", ["left"])[0]
                mode = qs.get("mode", [engine.mode])[0]
                try:
                    subj = sanitize_subject(subj)
                    hand = sanitize_hand(hand)
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                    return
                target_dir = SIM_REKAMAN_DIR if mode == "sim" else DATA_RAW_DIR
                self._send_json(scan_recordings(target_dir, subj, hand))
                return

            if path == "/api/events":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                last_seq = max(0, engine._seq - 150)
                try:
                    while True:
                        delta = engine.get_stream_delta(last_seq)
                        last_seq = delta["seq"]
                        msg = f"data: {json.dumps(delta, separators=(',', ':'))}\n\n".encode("utf-8")
                        self.wfile.write(msg)
                        self.wfile.flush()
                        time.sleep(0.085)  # ~12 Hz batched SSE -> 100% sampel 50 Hz tetap masuk, CPU sangat ringan
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    return

            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            body = self._read_json_body()
            try:
                if path == "/api/connect":
                    mode = str(body.get("mode", "wifi"))
                    host = str(body.get("host", engine.host))
                    port = int(body.get("port", engine.port))
                    auto_start = bool(body.get("auto_start", True))
                    serial_port = str(body.get("serial_port", engine.serial_port))
                    baud = int(body.get("baud", engine.baud))
                    self._send_json(
                        engine.connect(
                            mode,
                            host=host,
                            port=port,
                            auto_start=auto_start,
                            serial_port=serial_port,
                            baud=baud,
                        )
                    )
                    return
                if path == "/api/start_stream":
                    self._send_json(engine.send_start())
                    return
                if path == "/api/recalibrate":
                    self._send_json(engine.recalibrate())
                    return
                if path == "/api/disconnect":
                    self._send_json(engine.disconnect())
                    return
                if path == "/api/record/start":
                    dur = body.get("duration_s", None)
                    res = engine.start_recording(
                        subject_id=str(body.get("subject_id", "S01")),
                        hand=str(body.get("hand", "left")),
                        activity=str(body.get("activity", "")),
                        duration_s=None if dur is None else float(dur),
                        countdown_s=float(body.get("countdown_s", 0.0)),
                        manual_stop=bool(body.get("manual_stop", False)),
                    )
                    self._send_json(res)
                    return
                if path == "/api/record/stop":
                    save = bool(body.get("save", True))
                    self._send_json(engine.stop_recording(save=save))
                    return
            except (ValueError, RuntimeError) as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return

            self.send_error(HTTPStatus.NOT_FOUND)

        def do_DELETE(self) -> None:
            path = urlparse(self.path).path
            if path != "/api/recordings":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            body = self._read_json_body()
            fname = str(body.get("filename", "")).strip()
            mode = str(body.get("mode", engine.mode))
            if not fname or "/" in fname or "\\" in fname or not fname.endswith(".csv"):
                self._send_json({"error": "Nama file tidak valid."}, HTTPStatus.BAD_REQUEST)
                return
            if fname.startswith("synth_"):
                self._send_json({"error": "File sintetis tidak dihapus dari panel ini."}, HTTPStatus.FORBIDDEN)
                return
            target_dir = (SIM_REKAMAN_DIR if mode == "sim" else DATA_RAW_DIR).resolve()
            target_file = (target_dir / fname).resolve()
            if not str(target_file).startswith(str(target_dir)) or not target_file.is_file():
                self._send_json({"error": "File tidak ditemukan."}, HTTPStatus.NOT_FOUND)
                return
            target_file.unlink()
            with engine._lock:
                engine._log("warn", f"File dihapus: {fname}")
            self._send_json({"deleted": fname})

    return StudioHandler


def main() -> int:
    parser = argparse.ArgumentParser(description="Smart SOS Wi-Fi Data Collection Studio")
    parser.add_argument("--bind", default="0.0.0.0", help="Alamat bind HTTP server (default: 0.0.0.0)")
    parser.add_argument("--http-port", type=int, default=8765, help="Port Web UI lokal (default: 8765)")
    parser.add_argument("--host", default="192.168.4.1", help="IP TCP gelang ESP32-S3")
    parser.add_argument("--port", type=int, default=5000, help="Port TCP gelang ESP32-S3")
    parser.add_argument("--no-browser", action="store_true", help="Jangan buka browser otomatis")
    args = parser.parse_args()

    DATA_RAW_DIR.mkdir(parents=True, exist_ok=True)
    SIM_REKAMAN_DIR.mkdir(parents=True, exist_ok=True)

    engine = WiFiCollectorEngine(default_host=args.host, default_port=args.port)
    handler = make_handler(engine, args.http_port)
    server = ThreadingHTTPServer((args.bind, args.http_port), handler)
    server.daemon_threads = True

    local_url = f"http://127.0.0.1:{args.http_port}"
    lan_ips = get_lan_ips()
    print("=" * 68)
    print("  Smart SOS Wi-Fi Data Collection Studio (50 Hz Anti-Lag)")
    print("=" * 68)
    print(f"  Buka di laptop : {local_url}")
    for ip in lan_ips:
        print(f"  Buka di HP/LAN : http://{ip}:{args.http_port}")
    print(f"  Target Gelang  : {args.host}:{args.port} (SSID: SOS-Collector / soscollect)")
    print(f"  Folder Output  : {DATA_RAW_DIR}")
    print("  Tekan Ctrl+C untuk menutup studio.")
    print("=" * 68)

    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(local_url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nMenutup Studio dan memutus koneksi gelang dengan aman...")
    finally:
        engine.disconnect(silent=True)
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
