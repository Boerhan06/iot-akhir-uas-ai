"""Cleaning & audit kualitas dataset mentah IMU (GY-87 @ 50 Hz) menggunakan Polars.

Menyimpan CSV bersih ke `data/cleaned/` (tanpa mengubah `data/raw/`)
dan laporan audit per file ke `outputs/reports/cleaning_report.csv`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import polars as pl

from src.config import (
    ACTIVITIES,
    DATA_RAW_DIR,
    IMU_COLUMNS,
    REPORTS_DIR,
    REQUIRED_RAW_COLUMNS,
    ROOT_DIR,
    WINDOW_SIZE,
)

# Batas validasi kualitas sinyal GY-87 (MPU6050 ±8g, ±500 dps @ 50 Hz)
MAX_ACC_G = 8.5
MAX_GYRO_DPS = 550.0
GAP_THRESHOLD_MS = 60
MIN_STD_FLATLINE = 1e-4
MIN_SOS_PEAK_OMEGA_DPS = 150.0


def clean_single_file(path: Path, out_dir: Path, drop_weak_sos: bool = True) -> dict[str, object]:
    """Validasi dan bersihkan 1 file CSV mentah menggunakan Polars."""
    report: dict[str, object] = {
        "file": path.name,
        "subject_id": "",
        "activity": "",
        "label": -1,
        "rows_raw": 0,
        "rows_clean": 0,
        "rows_dropped": 0,
        "time_gaps_gt60ms": 0,
        "est_hz": 0.0,
        "max_omega_dps": 0.0,
        "status": "ok",
        "reason": "",
    }

    # 1. Baca CSV mentah
    try:
        df = pl.read_csv(path, ignore_errors=False)
    except Exception as exc:
        report["status"] = "rejected"
        report["reason"] = f"read_error: {exc}"
        return report

    report["rows_raw"] = df.height
    if df.height == 0:
        report["status"] = "rejected"
        report["reason"] = "empty_file"
        return report

    # 2. Validasi skema kolom wajib
    missing = [c for c in REQUIRED_RAW_COLUMNS if c not in df.columns]
    if missing:
        report["status"] = "rejected"
        report["reason"] = f"missing_columns: {','.join(missing)}"
        return report

    # 3. Cast tipe kolom & bersihkan whitespace string
    df = df.with_columns(
        [
            pl.col("timestamp_ms").cast(pl.Int64, strict=False),
            *[pl.col(c).cast(pl.Float64, strict=False) for c in IMU_COLUMNS],
            pl.col("label").cast(pl.Int64, strict=False),
            pl.col("activity").cast(pl.Utf8).str.strip_chars(),
            pl.col("subject_id").cast(pl.Utf8).str.strip_chars(),
        ]
    )

    # 4. Hapus baris null, NaN, dan Inf pada timestamp & 6 kolom IMU
    finite_expr = pl.col("timestamp_ms").is_not_null() & pl.col("label").is_not_null()
    for col in IMU_COLUMNS:
        finite_expr = finite_expr & pl.col(col).is_not_null() & pl.col(col).is_finite()
    df = df.filter(finite_expr)

    # 5. Urutkan timestamp & hapus duplikat timestamp (dt <= 0)
    df = df.sort("timestamp_ms").unique(subset=["timestamp_ms"], keep="first", maintain_order=True)

    # 6. Hitung gap waktu (> 60 ms) dan estimasi frekuensi sampling (Hz)
    if df.height >= 2:
        dt_series = df.select(pl.col("timestamp_ms").diff().alias("dt")).get_column("dt").drop_nulls()
        gaps = int((dt_series > GAP_THRESHOLD_MS).sum())
        median_dt = float(dt_series.median() or 20.0)
        est_hz = round(1000.0 / median_dt, 2) if median_dt > 0 else 0.0
        report["time_gaps_gt60ms"] = gaps
        report["est_hz"] = est_hz

    # 7. Filter outlier fisik di luar rentang sensor MPU6050
    df = df.filter(
        (pl.col("ax").abs() <= MAX_ACC_G)
        & (pl.col("ay").abs() <= MAX_ACC_G)
        & (pl.col("az").abs() <= MAX_ACC_G)
        & (pl.col("gx").abs() <= MAX_GYRO_DPS)
        & (pl.col("gy").abs() <= MAX_GYRO_DPS)
        & (pl.col("gz").abs() <= MAX_GYRO_DPS)
    )

    rows_clean = df.height
    report["rows_clean"] = rows_clean
    report["rows_dropped"] = int(report["rows_raw"]) - rows_clean

    if rows_clean < WINDOW_SIZE:
        report["status"] = "rejected"
        report["reason"] = f"too_short ({rows_clean} < {WINDOW_SIZE})"
        return report

    # Ambil metadata subjek, aktivitas, dan label
    subject_id = str(df.get_column("subject_id")[0])
    activity = str(df.get_column("activity")[0])
    label = int(df.get_column("label")[0])
    report["subject_id"] = subject_id
    report["activity"] = activity
    report["label"] = label

    if activity not in ACTIVITIES:
        report["status"] = "rejected"
        report["reason"] = f"unknown_activity: {activity}"
        return report

    # Sinkronkan label agar pasti konsisten dengan mapping ACTIVITIES
    expected_label = ACTIVITIES[activity]
    if label != expected_label:
        df = df.with_columns(pl.lit(expected_label).cast(pl.Int64).alias("label"))
        report["label"] = expected_label

    # 8. Cek sensor flatline / macet (standar deviasi ~ 0)
    stats = df.select(
        [
            pl.col("ax").std().alias("ax_std"),
            pl.col("ay").std().alias("ay_std"),
            pl.col("az").std().alias("az_std"),
            pl.col("gx").std().alias("gx_std"),
            pl.col("gy").std().alias("gy_std"),
            pl.col("gz").std().alias("gz_std"),
            (pl.col("gx") ** 2 + pl.col("gy") ** 2 + pl.col("gz") ** 2).sqrt().max().alias("max_omega"),
        ]
    ).row(0, named=True)

    total_std = sum(float(stats[k] or 0.0) for k in ("ax_std", "ay_std", "az_std", "gx_std", "gy_std", "gz_std"))
    max_omega = round(float(stats["max_omega"] or 0.0), 2)
    report["max_omega_dps"] = max_omega

    if total_std < MIN_STD_FLATLINE:
        report["status"] = "rejected"
        report["reason"] = "sensor_flatline"
        return report

    # 9. Validasi klip SOS agar tidak kosong / telat gerak
    if expected_label == 1 and max_omega < MIN_SOS_PEAK_OMEGA_DPS:
        if drop_weak_sos:
            report["status"] = "rejected"
            report["reason"] = f"sos_too_weak (max_omega={max_omega} < {MIN_SOS_PEAK_OMEGA_DPS})"
            return report
        report["status"] = "warning"
        report["reason"] = f"sos_weak (max_omega={max_omega})"

    # 10. Simpan file CSV bersih ke folder tujuan
    out_dir.mkdir(parents=True, exist_ok=True)
    df.write_csv(out_dir / path.name)
    return report


def run_cleaning(
    raw_dir: Path,
    out_dir: Path,
    report_csv: Path,
    include_synth: bool = False,
    drop_weak_sos: bool = True,
) -> pl.DataFrame:
    csv_files = sorted(raw_dir.glob("*.csv"))
    if not include_synth:
        csv_files = [p for p in csv_files if not p.name.startswith("synth_")]

    if not csv_files:
        raise FileNotFoundError(f"Tidak ada file CSV yang cocok di {raw_dir}")

    # Bersihkan file lama di out_dir agar tidak ada sisa file yang sudah ditolak
    out_dir.mkdir(parents=True, exist_ok=True)
    for old_csv in out_dir.glob("*.csv"):
        old_csv.unlink()

    reports = [clean_single_file(p, out_dir, drop_weak_sos=drop_weak_sos) for p in csv_files]
    report_df = pl.DataFrame(reports)

    report_csv.parent.mkdir(parents=True, exist_ok=True)
    report_df.write_csv(report_csv)

    # Ringkasan di terminal
    ok_df = report_df.filter(pl.col("status") != "rejected")
    rej_df = report_df.filter(pl.col("status") == "rejected")

    print(f"[CLEANING SELESAI] Total dicek: {report_df.height} | Lolos: {ok_df.height} | Ditolak: {rej_df.height}")
    print(f"  Output bersih : {out_dir}")
    print(f"  Laporan audit : {report_csv}")

    if ok_df.height > 0:
        print("\nRingkasan per Aktivitas (Lolos):")
        summary_act = (
            ok_df.group_by(["label", "activity"])
            .agg(
                [
                    pl.len().alias("files"),
                    pl.col("rows_clean").sum().alias("total_rows"),
                    pl.col("time_gaps_gt60ms").sum().alias("total_gaps"),
                ]
            )
            .sort(["label", "activity"], descending=[True, False])
        )
        print(summary_act)

        print("\nRingkasan per Subjek (Lolos):")
        summary_subj = (
            ok_df.group_by("subject_id")
            .agg(
                [
                    pl.len().alias("files"),
                    (pl.col("label") == 1).sum().alias("sos_files"),
                    (pl.col("label") == 0).sum().alias("adl_files"),
                ]
            )
            .sort("subject_id")
        )
        print(summary_subj)

    if rej_df.height > 0:
        print("\nDaftar File Ditolak:")
        print(rej_df.select(["file", "rows_raw", "rows_clean", "max_omega_dps", "reason"]))

    return report_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Cleaning & audit dataset IMU menggunakan Polars")
    parser.add_argument("--raw-dir", type=Path, default=DATA_RAW_DIR)
    parser.add_argument("--out-dir", type=Path, default=ROOT_DIR / "data" / "cleaned")
    parser.add_argument("--report-csv", type=Path, default=REPORTS_DIR / "cleaning_report.csv")
    parser.add_argument("--include-synth", action="store_true", help="Sertakan file synth_*.csv")
    parser.add_argument(
        "--keep-weak-sos",
        action="store_true",
        help="Tetap simpan klip SOS dengan max |omega| < 150 dps (hanya beri status warning)",
    )
    args = parser.parse_args()

    run_cleaning(
        raw_dir=args.raw_dir,
        out_dir=args.out_dir,
        report_csv=args.report_csv,
        include_synth=args.include_synth,
        drop_weak_sos=not args.keep_weak_sos,
    )


if __name__ == "__main__":
    main()
