#!/usr/bin/env python3
"""Ambil rekaman GY-87 50 Hz dari hotspot lokal SOS-Collector (Wi-Fi TCP).

Sambungkan Wi-Fi komputer ke:
  SSID     : SOS-Collector
  Password : soscollect

Contoh penggunaan:
  1) Mode mentah (sama seperti skrip asli Engineer, simpan ke data/wifi_rekaman/):
     npm run wifi:collect

  2) Mode berlabel ML (otomatis simpan ke data/raw/ siap `npm run ai:all`):
     npm run wifi:collect -- --subject S01 --activity adl_walking --duration 45
     npm run wifi:collect -- --subject S01 --activity sos_wrist_twist --duration 5
"""

import argparse
import os
import socket
import threading
import time

try:
    from src.config import ACTIVITIES, DATA_RAW_DIR, ROOT_DIR
except ImportError:
    ACTIVITIES = {
        "sos_wrist_twist": 1,
        "adl_idle": 0,
        "adl_walking": 0,
        "adl_typing": 0,
        "adl_eating": 0,
        "adl_reaching": 0,
        "adl_waving": 0,
        "adl_clapping": 0,
        "adl_writing": 0,
    }
    ROOT_DIR = os.getcwd()
    DATA_RAW_DIR = os.path.join(ROOT_DIR, "data", "raw")

RAW_CSV_HEADER = "timestamp_ms,ax,ay,az,acc_mag,gx,gy,gz,roll,pitch,mx,my,mz,heading"
LABELED_CSV_HEADER = RAW_CSV_HEADER + ",label,activity,subject_id,session_id"


def parse_kv(line):
    info = {}
    for tok in line.replace("#", " ").split():
        if "=" in tok:
            key, value = tok.split("=", 1)
            info[key] = value
    return info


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


def main():
    parser = argparse.ArgumentParser(description="Rekam CSV 50 Hz dari gelang SOS via Wi-Fi")
    parser.add_argument("--host", default="192.168.4.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--out", default="", help="path CSV custom")
    parser.add_argument("--subject", default="", help="ID subjek (mis. S01) untuk mode berlabel ML")
    parser.add_argument(
        "--activity",
        default="",
        choices=["", *ACTIVITIES.keys()],
        help="Nama aktivitas untuk mode berlabel ML (simpan otomatis ke data/raw/)",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=0.0,
        help="Durasi otomatis (detik, 50 Hz). 0 = rekam sampai tekan Ctrl+C",
    )
    args = parser.parse_args()

    labeled_mode = bool(args.subject or args.activity)
    if labeled_mode and not (args.subject and args.activity):
        parser.error("Untuk mode berlabel ML, isi --subject DAN --activity bersamaan.")

    stamp = time.strftime("%Y%m%d_%H%M%S")
    wifi_folder = os.path.join(str(ROOT_DIR), "data", "wifi_rekaman")
    os.makedirs(wifi_folder, exist_ok=True)

    if args.out:
        csv_path = args.out
        root, ext = os.path.splitext(csv_path)
        if ext.lower() != ".csv":
            root = csv_path
            csv_path = csv_path + ".csv"
        meta_path = root + ".meta.txt"
    elif labeled_mode:
        os.makedirs(str(DATA_RAW_DIR), exist_ok=True)
        fname = "%s_%s_%s" % (args.subject, args.activity, stamp)
        csv_path = os.path.join(str(DATA_RAW_DIR), fname + ".csv")
        meta_path = os.path.join(wifi_folder, fname + ".meta.txt")
    else:
        csv_path = os.path.join(wifi_folder, "sos_%s.csv" % stamp)
        meta_path = os.path.join(wifi_folder, "sos_%s.meta.txt" % stamp)

    parent = os.path.dirname(os.path.abspath(csv_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    label_int = ACTIVITIES[args.activity] if labeled_mode else None
    csv_header = LABELED_CSV_HEADER if labeled_mode else RAW_CSV_HEADER
    target_rows = int(round(args.duration * 50.0)) if args.duration > 0 else 0

    if labeled_mode:
        print(
            "[MODE ML] Subject=%s | Activity=%s (label=%d) | Target=%s"
            % (
                args.subject,
                args.activity,
                label_int,
                ("%.1fs (%d baris)" % (args.duration, target_rows)) if target_rows else "manual Ctrl+C",
            )
        )

    sock = connect(args.host, args.port)
    ready = threading.Event()
    done = threading.Event()
    stop_sent = threading.Event()
    state = {
        "rows": 0,
        "missed": 0,
        "min_dt": None,
        "max_dt": None,
        "stat": None,
        "abort": False,
        "header_written": False,
        "prev_t": None,
    }

    csv_file = open(csv_path, "w", encoding="utf-8", newline="\n")
    meta_file = open(meta_path, "w", encoding="utf-8", newline="\n")
    meta_file.write("host=%s:%d\n" % (args.host, args.port))
    meta_file.write("mulai=%s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
    if labeled_mode:
        meta_file.write("subject=%s activity=%s label=%d\n" % (args.subject, args.activity, label_int))

    def send_stop_once():
        if not stop_sent.is_set():
            stop_sent.set()
            try:
                sock.sendall(b"STOP\n")
            except OSError:
                pass

    def finish_row_clock(timestamp_ms):
        prev = state["prev_t"]
        state["prev_t"] = timestamp_ms
        if prev is None:
            return
        dt = timestamp_ms - prev
        if state["min_dt"] is None or dt < state["min_dt"]:
            state["min_dt"] = dt
        if state["max_dt"] is None or dt > state["max_dt"]:
            state["max_dt"] = dt
        if dt >= 35:
            state["missed"] += max(1, int(round(dt / 20.0)) - 1)

    def handle_line(line):
        if not line:
            return
        if line.startswith("#"):
            print(line)
            meta_file.write(line + "\n")
            meta_file.flush()
            if line.startswith("# READY"):
                ready.set()
            if line.startswith("# STAT"):
                state["stat"] = parse_kv(line)
            if "CAL_FAIL" in line or "CAL_ABORT" in line:
                state["abort"] = True
            return
        if line.startswith("timestamp_ms,"):
            if not state["header_written"]:
                csv_file.write(csv_header + "\n")
                state["header_written"] = True
            return
        if not is_data_row(line):
            meta_file.write("# BARIS_ASING " + line + "\n")
            return
        if not state["header_written"]:
            csv_file.write(csv_header + "\n")
            state["header_written"] = True

        if labeled_mode:
            csv_file.write("%s,%d,%s,%s,%s\n" % (line, label_int, args.activity, args.subject, stamp))
        else:
            csv_file.write(line + "\n")

        state["rows"] += 1
        finish_row_clock(int(line.split(",", 1)[0]))
        if state["rows"] % 50 == 0:
            csv_file.flush()
        if state["rows"] % 100 == 0:
            max_dt = state["max_dt"] if state["max_dt"] is not None else 0
            print("rekam %d baris | celah=%d | interval_max=%d ms" % (state["rows"], state["missed"], max_dt))
        if target_rows > 0 and state["rows"] >= target_rows:
            print("Target %.1f detik (%d baris) tercapai. Menghentikan rekaman..." % (args.duration, target_rows))
            send_stop_once()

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
        except OSError as exc:
            meta_file.write("# SOCKET %s\n" % exc)
        finally:
            if buf.strip():
                handle_line(buf.decode("utf-8", "replace").strip("\r"))
            done.set()

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()

    exit_code = 1
    try:
        if not ready.wait(10):
            print("Gelang tidak mengirim READY. Cek firmware dan port.")
            return 1
        print("")
        print("Posisikan pergelangan. Kalibrasi mulai dalam 5 detik.")
        print("  3 getar pendek  = tahan DIAM")
        print("  1 getar panjang = putar pelan membentuk lingkaran")
        print("  2 getar pendek  = rekaman dimulai")
        print("  Ctrl+C          = berhenti dan simpan")
        for sec in range(5, 0, -1):
            print(sec)
            time.sleep(1)
        sock.sendall(b"START\n")
        while not done.wait(0.2):
            pass
    except KeyboardInterrupt:
        print("")
        print("Stop diminta. Menunggu sisa sampel di buffer...")
        send_stop_once()
        done.wait(8)
    finally:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass
        thread.join(2)
        csv_file.flush()
        os.fsync(csv_file.fileno())
        verdict = build_verdict(state)
        print("")
        print(verdict)
        print("CSV  : %s" % os.path.abspath(csv_path))
        print("Meta : %s" % os.path.abspath(meta_path))
        meta_file.write(verdict + "\n")
        meta_file.write("baris=%d missed=%d\n" % (state["rows"], state["missed"]))
        meta_file.flush()
        csv_file.close()
        meta_file.close()
        exit_code = 0 if verdict.startswith("UTUH") else 1
    return exit_code


def build_verdict(state):
    stat = state["stat"] or {}
    problems = []
    if state["abort"] and state["rows"] == 0:
        return "KALIBRASI TIDAK SELESAI. Tidak ada sampel yang disimpan."
    if stat:
        for key in ("dropped", "unsent", "i2c_fail", "late"):
            try:
                if int(stat.get(key, "0")) != 0:
                    problems.append("%s=%s" % (key, stat.get(key)))
            except ValueError:
                problems.append("%s tidak terbaca" % key)
        try:
            sent = int(stat.get("sent", "-1"))
        except ValueError:
            sent = -1
        if sent != state["rows"]:
            problems.append("baris CSV %d, sent perangkat %d" % (state["rows"], sent))
    elif state["rows"] > 0:
        problems.append("sesi putus sebelum baris STAT")
    if state["missed"]:
        problems.append("interval timestamp bolong %d sampel" % state["missed"])
    if state["rows"] == 0 and not problems:
        problems.append("tidak ada baris data")
    mag_note = ""
    if stat and stat.get("mag_fail", "0") not in ("0", ""):
        mag_note = " Peringatan kompas: mag_fail=%s (sampel IMU tetap ada, heading sempat mengulang nilai terakhir)." % stat.get("mag_fail")
    if problems:
        return "ADA YANG HILANG: " + "; ".join(problems) + "." + mag_note
    rate = ""
    if state["min_dt"] is not None:
        rate = " Interval antar sampel %d..%d ms." % (state["min_dt"], state["max_dt"])
    return "UTUH. %d sampel, tidak ada yang dibuang.%s%s" % (state["rows"], rate, mag_note)


if __name__ == "__main__":
    raise SystemExit(main())
