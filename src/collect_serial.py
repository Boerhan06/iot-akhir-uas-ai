"""Serial CSV Collector untuk mengambil dataset primer GY-87 (MPU6050 + HMC5883L) dari ESP32-S3.

Mendukung 2 format baris Serial dari ESP32-S3:
  - 7 kolom (IMU saja)  : timestamp_ms,ax,ay,az,gx,gy,gz
  - 11 kolom (GY-87 full): timestamp_ms,ax,ay,az,gx,gy,gz,mx,my,mz,heading

Contoh penggunaan:
  # Mode kontinu (untuk aktivitas normal / ADL selama 30 detik)
  npm run data:collect -- --port COM5 --subject S01 --activity adl_walking --mode continuous --duration 30

  # Mode klip (untuk merekam 10 repetisi gestur SOS, masing-masing 2.5 detik)
  npm run data:collect -- --port COM5 --subject S01 --activity sos_wrist_twist --mode clip --clips 10 --duration 2.5
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

import serial

from src.config import ACTIVITIES, DATA_RAW_DIR, SAMPLING_RATE_HZ


def parse_imu_line(line: str) -> tuple[int, float, float, float, float, float, float, float, float, float, float] | None:
    """Parse baris CSV 7 kolom (IMU), 11 kolom (IMU+Mag), atau 14 kolom (GY-87 full)."""
    parts = line.strip().split(",")
    if len(parts) not in (7, 11, 14):
        return None
    try:
        ts = int(float(parts[0]))
        vals = [float(p) for p in parts[1:]]
        if len(vals) == 6:
            return ts, vals[0], vals[1], vals[2], vals[3], vals[4], vals[5], 0.0, 0.0, 0.0, 0.0
        if len(vals) == 10:
            return ts, vals[0], vals[1], vals[2], vals[3], vals[4], vals[5], vals[6], vals[7], vals[8], vals[9]
        # 14 kolom: ts,ax,ay,az,acc_mag,gx,gy,gz,roll,pitch,mx,my,mz,heading
        return ts, vals[0], vals[1], vals[2], vals[4], vals[5], vals[6], vals[9], vals[10], vals[11], vals[12]
    except ValueError:
        return None


def record_segment(
    ser: serial.Serial,
    duration_sec: float,
    label: int,
    activity: str,
    subject_id: str,
    session_id: str,
) -> list[list[object]]:
    """Rekam data Serial selama `duration_sec` detik."""
    rows: list[list[object]] = []
    ser.reset_input_buffer()
    t_start = time.perf_counter()
    while (time.perf_counter() - t_start) < duration_sec:
        raw = ser.readline().decode("utf-8", errors="ignore")
        parsed = parse_imu_line(raw)
        if parsed is None:
            continue
        ts, ax, ay, az, gx, gy, gz, mx, my, mz, heading = parsed
        rows.append([ts, ax, ay, az, gx, gy, gz, mx, my, mz, heading, label, activity, subject_id, session_id])
    return rows


def save_rows(out_path: Path, rows: list[list[object]]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "timestamp_ms", "ax", "ay", "az", "gx", "gy", "gz",
        "mx", "my", "mz", "heading",
        "label", "activity", "subject_id", "session_id",
    ]
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serial CSV Data Collector ESP32-S3 + GY-87 (MPU6050 + HMC5883L)")
    parser.add_argument("--port", required=True, help="Port Serial (contoh: COM5 atau /dev/ttyACM0)")
    parser.add_argument("--baud", type=int, default=115200, help="Baud rate (default: 115200)")
    parser.add_argument("--subject", required=True, help="ID Partisipan (contoh: S01)")
    parser.add_argument(
        "--activity",
        required=True,
        choices=sorted(ACTIVITIES.keys()),
        help="Nama aktivitas sesuai SOP collecting",
    )
    parser.add_argument(
        "--mode",
        choices=["continuous", "clip"],
        default="continuous",
        help="continuous = rekam langsung; clip = rekam per repetisi tekan Enter",
    )
    parser.add_argument("--duration", type=float, default=30.0, help="Durasi per rekaman/klip (detik)")
    parser.add_argument("--clips", type=int, default=10, help="Jumlah klip (khusus mode clip)")
    parser.add_argument("--out-dir", type=Path, default=DATA_RAW_DIR, help="Direktori output CSV")
    args = parser.parse_args()

    label = ACTIVITIES[args.activity]
    session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    print(f"[INFO] Membuka {args.port} @ {args.baud} bps...")
    ser_obj = serial.Serial()
    ser_obj.port = args.port
    ser_obj.baudrate = args.baud
    ser_obj.timeout = 1.0
    ser_obj.dtr = False
    ser_obj.rts = False
    ser_obj.open()
    with ser_obj as ser:
        time.sleep(1.5)  # Tunggu ESP32-S3 stabil
        print(f"[INFO] Subjek={args.subject} | Aktivitas={args.activity} (label={label}) | Mode={args.mode}")

        if args.mode == "continuous":
            input(f"Tekan ENTER untuk mulai merekam {args.duration:.1f} detik...")
            print("[REC] Merekam...")
            rows = record_segment(ser, args.duration, label, args.activity, args.subject, session_id)
            out_file = args.out_dir / f"{args.subject}_{args.activity}_{session_id}.csv"
            save_rows(out_file, rows)
            eff_hz = len(rows) / max(args.duration, 1e-6)
            print(f"[DONE] Tersimpan {len(rows)} sampel (~{eff_hz:.1f} Hz, target {SAMPLING_RATE_HZ} Hz) -> {out_file}")
        else:
            for idx in range(1, args.clips + 1):
                input(f"[{idx}/{args.clips}] Siap lakukan '{args.activity}', tekan ENTER lalu langsung bergerak...")
                print(f"[REC] Klip {idx}/{args.clips} ({args.duration:.1f}s)...")
                clip_session = f"{session_id}_c{idx:02d}"
                rows = record_segment(ser, args.duration, label, args.activity, args.subject, clip_session)
                out_file = args.out_dir / f"{args.subject}_{args.activity}_{clip_session}.csv"
                save_rows(out_file, rows)
                eff_hz = len(rows) / max(args.duration, 1e-6)
                print(f"       -> {len(rows)} sampel (~{eff_hz:.1f} Hz) disimpan ke {out_file.name}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[INFO] Dihentikan oleh pengguna.")
        sys.exit(0)
