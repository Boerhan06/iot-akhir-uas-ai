"""Preprocessing, validasi kualitas data, sliding window (2s, 50% overlap),
dan ekstraksi 34 fitur IMU dari seluruh CSV di `data/raw/`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import (
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
    FEATURE_NAMES,
    IMU_COLUMNS,
    REQUIRED_RAW_COLUMNS,
    STEP_SIZE,
    WINDOW_SIZE,
)
from src.features import extract_features_from_window


def process_raw_directory(raw_dir: Path, out_csv: Path) -> pd.DataFrame:
    csv_files = sorted(raw_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(
            f"Tidak ada file CSV di {raw_dir}. Jalankan `python -m src.generate_synthetic_data` "
            f"atau `python -m src.collect_serial` terlebih dahulu."
        )

    records: list[dict[str, object]] = []
    skipped_files = 0

    for path in csv_files:
        df = pd.read_csv(path)
        missing = [c for c in REQUIRED_RAW_COLUMNS if c not in df.columns]
        if missing:
            print(f"[WARN] Skip {path.name}: kolom hilang {missing}")
            skipped_files += 1
            continue

        # Bersihkan baris NaN/Inf pada kolom IMU
        df = df.replace([np.inf, -np.inf], np.nan).dropna(subset=IMU_COLUMNS)
        if len(df) < WINDOW_SIZE:
            print(f"[WARN] Skip {path.name}: sampel ({len(df)}) < WINDOW_SIZE ({WINDOW_SIZE})")
            skipped_files += 1
            continue

        imu_values = df[IMU_COLUMNS].to_numpy(dtype=np.float32)
        label = int(df["label"].iloc[0])
        activity = str(df["activity"].iloc[0])
        subject_id = str(df["subject_id"].iloc[0])

        for start in range(0, len(imu_values) - WINDOW_SIZE + 1, STEP_SIZE):
            win = imu_values[start : start + WINDOW_SIZE]
            feats = extract_features_from_window(win)
            row: dict[str, object] = {
                "subject_id": subject_id,
                "activity": activity,
                "label": label,
                "source_file": path.name,
                "window_start_idx": start,
            }
            for fname, fval in zip(FEATURE_NAMES, feats):
                row[fname] = float(fval)
            records.append(row)

    feat_df = pd.DataFrame(records)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    feat_df.to_csv(out_csv, index=False)

    n_sos = int((feat_df["label"] == 1).sum())
    n_norm = int((feat_df["label"] == 0).sum())
    print(f"[DONE] Memproses {len(csv_files) - skipped_files} file -> {len(feat_df)} windows")
    print(f"       Distribusi kelas: SOS={n_sos} | Normal={n_norm} | Subjek={feat_df['subject_id'].nunique()}")
    print(f"       Output tersimpan di: {out_csv}")
    return feat_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Preprocessing & ekstraksi fitur dataset IMU")
    parser.add_argument("--raw-dir", type=Path, default=DATA_RAW_DIR)
    parser.add_argument("--out-csv", type=Path, default=DATA_PROCESSED_DIR / "features.csv")
    args = parser.parse_args()
    process_raw_directory(args.raw_dir, args.out_csv)


if __name__ == "__main__":
    main()
