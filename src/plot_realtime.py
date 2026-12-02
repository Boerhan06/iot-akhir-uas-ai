#!/usr/bin/env python3
"""Grafik realtime GY-87 dari hotspot SOS-Collector.

Sambungkan Wi-Fi komputer ke SOS-Collector / soscollect, lalu:
  python plot_realtime.py

Gelang hanya menerima satu klien. Jalankan skrip ini sebagai pengganti
collect_wifi.py. CSV tetap disimpan di folder rekaman/.
Tutup jendela grafik untuk berhenti dan menyimpan sisa sampel.
"""

import argparse
import os
import socket
import threading
import time
from collections import deque

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

CSV_HEADER = "timestamp_ms,ax,ay,az,acc_mag,gx,gy,gz,roll,pitch,mx,my,mz,heading"
NAMES = CSV_HEADER.split(",")[1:]

# (judul, nama di sumbu kiri, rentang minimum, nama di sumbu kanan)
GROUPS = [
    ("Akselerometer (g)", ["ax", "ay", "az", "acc_mag"], 0.4, None),
    ("Giroskop (deg/s)", ["gx", "gy", "gz"], 30.0, None),
    ("Roll / pitch (deg)", ["roll", "pitch"], 20.0, "heading"),
    ("Magnetometer (uT)", ["mx", "my", "mz"], 15.0, None),
]
COLORS = {
    "ax": "#d62728",
    "ay": "#2ca02c",
    "az": "#1f77b4",
    "acc_mag": "#7f7f7f",
    "gx": "#ff7f0e",
    "gy": "#9467bd",
    "gz": "#8c564b",
    "roll": "#17becf",
    "pitch": "#bcbd22",
    "heading": "#e377c2",
    "mx": "#d62728",
    "my": "#2ca02c",
    "mz": "#1f77b4",
}
FORMAT = {
    "ax": "%.3f",
    "ay": "%.3f",
    "az": "%.3f",
    "acc_mag": "%.3f",
    "gx": "%.1f",
    "gy": "%.1f",
    "gz": "%.1f",
    "roll": "%.1f",
    "pitch": "%.1f",
    "heading": "%.1f",
    "mx": "%.1f",
    "my": "%.1f",
    "mz": "%.1f",
}


def connect(host, port):
    print("Mencari gelang di %s:%d ..." % (host, port))
    print("Wi-Fi komputer harus sudah join SOS-Collector / soscollect.")
    last_note = 0.0
    while True:
        try:
            sock = socket.create_connection((host, port), timeout=3)
            break
        except OSError as exc:
            now = time.time()
            if now - last_note > 5:
                print("Belum tersambung (%s)." % exc)
                last_note = now
            time.sleep(1)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 256 * 1024)
    sock.settimeout(None)
    return sock


def is_data_row(line):
    parts = line.split(",")
    if len(parts) != 14:
        return False
    try:
        int(parts[0])
        for item in parts[1:]:
            float(item)
    except ValueError:
        return False
    return True


def main():
    parser = argparse.ArgumentParser(description="Grafik realtime GY-87")
    parser.add_argument("--host", default="192.168.4.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--seconds", type=float, default=10.0, help="lebar jendela grafik, detik")
    parser.add_argument("--out", default="", help="path CSV. Kosong = data/wifi_rekaman/live_WAKTU.csv")
    args = parser.parse_args()

    window_s = max(2.0, args.seconds)
    maxlen = int(window_s * 50) + 10

    if args.out:
        csv_path = args.out if args.out.lower().endswith(".csv") else args.out + ".csv"
    else:
        wifi_dir = os.path.join("data", "wifi_rekaman")
        os.makedirs(wifi_dir, exist_ok=True)
        csv_path = os.path.join(wifi_dir, "live_%s.csv" % time.strftime("%Y%m%d_%H%M%S"))
    parent = os.path.dirname(os.path.abspath(csv_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    sock = connect(args.host, args.port)
    ready = threading.Event()
    done = threading.Event()
    stop_sent = threading.Event()
    lock = threading.Lock()
    stamps = deque(maxlen=maxlen)
    series = {name: deque(maxlen=maxlen) for name in NAMES}
    state = {"rows": 0, "status": "Menyambung...", "last": {}}

    csv_file = open(csv_path, "w", encoding="utf-8", newline="\n")
    csv_file.write(CSV_HEADER + "\n")

    def handle_line(line):
        if not line:
            return
        if line.startswith("#"):
            print(line)
            with lock:
                state["status"] = line[2:].strip()
            if line.startswith("# READY"):
                ready.set()
            return
        if line.startswith("timestamp_ms,") or not is_data_row(line):
            return
        parts = line.split(",")
        ts = int(parts[0])
        values = [float(item) for item in parts[1:]]
        csv_file.write(line + "\n")
        with lock:
            stamps.append(ts)
            for name, value in zip(NAMES, values):
                series[name].append(value)
                state["last"][name] = value
            state["rows"] += 1
            state["status"] = "rekam %d sampel" % state["rows"]
            if state["rows"] % 50 == 0:
                csv_file.flush()

    def reader():
        buf = b""
        try:
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    raw, buf = buf.split(b"\n", 1)
                    handle_line(raw.decode("utf-8", "replace").strip("\r"))
        except OSError:
            pass
        finally:
            if buf.strip():
                try:
                    handle_line(buf.decode("utf-8", "replace").strip("\r"))
                except Exception:
                    pass
            done.set()

    def send_stop():
        if stop_sent.is_set():
            return
        stop_sent.set()
        try:
            sock.sendall(b"STOP\n")
        except OSError:
            pass

    def start_session():
        if not ready.wait(15):
            print("Gelang tidak mengirim READY.")
            send_stop()
            return
        print("")
        print("Posisikan pergelangan. Kalibrasi mulai dalam 5 detik.")
        print("  3 getar pendek  = tahan DIAM")
        print("  1 getar panjang = putar pelan")
        print("  2 getar pendek  = grafik mulai berjalan")
        print("  Tutup jendela   = berhenti dan simpan")
        for sec in range(5, 0, -1):
            print(sec)
            time.sleep(1)
        try:
            sock.sendall(b"START\n")
        except OSError as exc:
            print("Gagal mengirim START (%s)." % exc)

    reader_thread = threading.Thread(target=reader, daemon=True)
    reader_thread.start()
    threading.Thread(target=start_session, daemon=True).start()

    fig, axes = plt.subplots(len(GROUPS), 1, figsize=(11, 8.5), sharex=True)
    fig.suptitle("GY-87 realtime", fontsize=13)
    lines = {}
    right_axes = {}
    for ax, (title, names, _span, right_name) in zip(axes, GROUPS):
        ax.set_ylabel(title, fontsize=9)
        ax.grid(True, alpha=0.35)
        ax.set_xlim(-window_s, 0)
        for name in names:
            (line,) = ax.plot([], [], color=COLORS[name], linewidth=1.2, label=name)
            lines[name] = line
        if right_name:
            twin = ax.twinx()
            twin.set_ylabel("heading (deg)", fontsize=9)
            (line,) = twin.plot([], [], color=COLORS[right_name], linewidth=1.2, label=right_name)
            lines[right_name] = line
            right_axes[id(ax)] = (twin, right_name)
            twin.legend(loc="upper right", fontsize=8, framealpha=0.85)
        ax.legend(loc="upper left", ncol=len(names), fontsize=8, framealpha=0.85)
    axes[-1].set_xlabel("detik (0 = sampel terbaru)")
    status_artist = fig.text(0.01, 0.01, "", fontsize=8, family="monospace")
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))

    def apply_series(ax, names, seconds, copied, min_span):
        low = None
        high = None
        for name in names:
            lines[name].set_data(seconds, copied[name])
            if copied[name]:
                lo = min(copied[name])
                hi = max(copied[name])
                low = lo if low is None else min(low, lo)
                high = hi if high is None else max(high, hi)
        if low is None:
            return
        mid = (low + high) * 0.5
        half = max((high - low) * 0.5 * 1.25, min_span * 0.5)
        ax.set_ylim(mid - half, mid + half)

    def refresh(_frame):
        with lock:
            ts = list(stamps)
            copied = {name: list(series[name]) for name in NAMES}
            status = state["status"]
            last = dict(state["last"])
        if len(ts) >= 2:
            t_end = ts[-1]
            seconds = [(item - t_end) / 1000.0 for item in ts]
            for ax, (_title, names, min_span, right_name) in zip(axes, GROUPS):
                apply_series(ax, names, seconds, copied, min_span)
                if right_name:
                    twin, _name = right_axes[id(ax)]
                    apply_series(twin, [right_name], seconds, copied, 40.0)
        def row(names):
            return "  ".join(
                "%s=%s" % (name, FORMAT[name] % last[name]) for name in names if name in last
            )
        top = row(["ax", "ay", "az", "acc_mag", "gx", "gy", "gz", "roll", "pitch"])
        bottom = row(["heading", "mx", "my", "mz"])
        status_artist.set_text("\n".join(part for part in (status, top, bottom) if part))
        return list(lines.values()) + [status_artist]

    def on_close(_event):
        send_stop()

    fig.canvas.mpl_connect("close_event", on_close)
    anim = FuncAnimation(fig, refresh, interval=50, blit=False, cache_frame_data=False)
    try:
        plt.show()
    finally:
        anim.event_source.stop()
        send_stop()
        done.wait(8)
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass
        reader_thread.join(2)
        csv_file.flush()
        csv_file.close()
        print("CSV: %s" % os.path.abspath(csv_path))
        print("Sampel tersimpan: %d" % state["rows"])


if __name__ == "__main__":
    main()
