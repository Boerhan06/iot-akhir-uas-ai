"""Generator Dataset Sintetis Realistis BMI160 (6-axis IMU @ 50 Hz).

Digunakan pada Minggu 1-2 untuk memverifikasi seluruh pipeline (preprocessing,
ekstraksi 34 fitur, benchmark ML, ekspor TinyML C++, dan uji parity g++)
sebelum data primer dari gelang ESP32-S3 selesai dikumpulkan.

Saat data real sudah siap, hapus file `synth_*.csv` di `data/raw/` dan
gantikan dengan hasil `src/collect_serial.py`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import ACTIVITIES, DATA_RAW_DIR, SAMPLING_RATE_HZ


def _base_time(n_samples: int) -> tuple[np.ndarray, np.ndarray]:
    t = np.arange(n_samples, dtype=np.float32) / float(SAMPLING_RATE_HZ)
    ts_ms = (t * 1000.0).astype(int)
    return t, ts_ms


def simulate_activity(activity: str, duration_sec: float, rng: np.random.Generator) -> pd.DataFrame:
    """Simulasikan sinyal 6-axis BMI160 (ax, ay, az dalam g; gx, gy, gz dalam dps)."""
    n = int(duration_sec * SAMPLING_RATE_HZ)
    t, ts_ms = _base_time(n)

    # Variasi antar-subjek (orientasi pemasangan miring/berbeda, kekuatan gerak, & sensor drift)
    pitch_bias = rng.uniform(-0.38, 0.38)
    roll_bias = rng.uniform(-0.38, 0.38)
    amp_scale = rng.uniform(0.68, 1.32)
    gyro_drift = rng.normal(0.0, 4.0, 3)

    # Baseline noise BMI160
    ax = rng.normal(pitch_bias, 0.025, n)
    ay = rng.normal(roll_bias, 0.025, n)
    az = rng.normal(np.sqrt(max(0.1, 1.0 - pitch_bias**2 - roll_bias**2)), 0.025, n)
    gx = rng.normal(gyro_drift[0], 2.0, n)
    gy = rng.normal(gyro_drift[1], 2.0, n)
    gz = rng.normal(gyro_drift[2], 2.0, n)

    if activity == "sos_wrist_twist":
        # Triple Wrist Twist: pronasi-supinasi 3 siklus cepat (ada variasi pengguna lemah s.d. kuat)
        freq = rng.uniform(1.25, 2.35)
        phase = rng.uniform(0, 2 * np.pi)
        # Kadang gestur baru mulai agak telat atau selesai lebih cepat di dalam window 2.5s
        t_shift = rng.uniform(-0.25, 0.35)
        env = np.clip(np.sin(np.pi * np.clip((t - t_shift) / 2.1, 0, 1)) * 1.35, 0.05, 1.0)
        omega = 2.0 * np.pi * freq
        twist_angle = 1.25 * amp_scale * env * np.sin(omega * t + phase)
        # Pembalikan gravitasi pada ay & az saat lengan berputar + sedikit bocor ke ax
        ay = np.sin(twist_angle) + rng.normal(0, 0.14, n)
        az = np.cos(twist_angle) + rng.normal(0, 0.14, n)
        ax = pitch_bias + 0.25 * amp_scale * np.cos(omega * t + phase) + rng.normal(0, 0.12, n)
        # Gyro dominan pada sumbu lengan (gx): ±160 - 400 dps, kadang miring sebagian ke gy
        cross_axis = rng.uniform(0.15, 0.45)
        gx = (235.0 * amp_scale * env * np.cos(omega * t + phase)) + rng.normal(0, 26.0, n)
        gy = (235.0 * cross_axis * amp_scale * env * np.sin(omega * t + phase)) + rng.normal(0, 20.0, n)
        gz = (55.0 * amp_scale * env * np.cos(omega * t)) + rng.normal(0, 16.0, n)

    elif activity == "adl_idle":
        # Diam / gerak mikro sesekali
        ax += 0.02 * np.sin(0.5 * t)
        gx += rng.normal(0, 2.0, n)

    elif activity == "adl_walking":
        # Ayunan lengan berjalan ~1.0 Hz (dominan translasi ax/az, gyro moderat di gy/gz)
        f_walk = rng.uniform(0.85, 1.25)
        w = 2 * np.pi * f_walk
        ax += 0.45 * amp_scale * np.sin(w * t) + rng.normal(0, 0.08, n)
        ay += 0.18 * amp_scale * np.cos(w * t) + rng.normal(0, 0.06, n)
        az += 0.32 * amp_scale * np.sin(2 * w * t) + rng.normal(0, 0.08, n)
        gx += 28.0 * amp_scale * np.sin(w * t) + rng.normal(0, 8.0, n)
        gy += 65.0 * amp_scale * np.cos(w * t) + rng.normal(0, 12.0, n)
        gz += 45.0 * amp_scale * np.sin(w * t) + rng.normal(0, 10.0, n)

    elif activity == "adl_typing":
        # Getaran frekuensi agak tinggi (3-6 Hz) amplitudo kecil
        ax += rng.normal(0, 0.06, n) + 0.05 * np.sin(2 * np.pi * 4.5 * t)
        ay += rng.normal(0, 0.05, n)
        az += rng.normal(0, 0.09, n) + 0.07 * np.cos(2 * np.pi * 5.0 * t)
        gx += rng.normal(0, 10.0, n)
        gy += rng.normal(0, 12.0, n)
        gz += rng.normal(0, 8.0, n)

    elif activity == "adl_eating":
        # Gerakan lambat angkat sendok/gelas (0.25-0.45 Hz)
        f_eat = rng.uniform(0.25, 0.45)
        w = 2 * np.pi * f_eat
        ax += 0.35 * np.sin(w * t) + rng.normal(0, 0.04, n)
        ay += 0.28 * np.cos(w * t) + rng.normal(0, 0.04, n)
        az += -0.25 * np.sin(w * t) + rng.normal(0, 0.04, n)
        gx += 45.0 * np.cos(w * t) + rng.normal(0, 7.0, n)
        gy += 35.0 * np.sin(w * t) + rng.normal(0, 6.0, n)
        gz += 20.0 * np.cos(w * t) + rng.normal(0, 5.0, n)

    elif activity == "adl_reaching":
        # Menjangkau & memindahkan barang (pulsed movement lambat-sedang)
        f_reach = rng.uniform(0.35, 0.7)
        w = 2 * np.pi * f_reach
        ax += 0.55 * amp_scale * np.sin(w * t) + rng.normal(0, 0.07, n)
        ay += 0.30 * amp_scale * np.sin(0.5 * w * t) + rng.normal(0, 0.06, n)
        az += 0.25 * amp_scale * np.cos(w * t) + rng.normal(0, 0.06, n)
        gx += 50.0 * np.sin(w * t) + rng.normal(0, 12.0, n)
        gy += 75.0 * np.cos(w * t) + rng.normal(0, 15.0, n)
        gz += 60.0 * np.sin(w * t) + rng.normal(0, 12.0, n)

    elif activity == "adl_waving":
        # Hard negative: melambai tangan cepat (sering ada komponen rotasi gx ikut bergerak)
        f_wave = rng.uniform(1.5, 2.6)
        w = 2 * np.pi * f_wave
        ax += 0.95 * amp_scale * np.sin(w * t) + rng.normal(0, 0.16, n)
        ay += 0.90 * amp_scale * np.cos(w * t) + rng.normal(0, 0.16, n)
        az += 0.50 * amp_scale * np.sin(2 * w * t) + rng.normal(0, 0.14, n)
        gx += 125.0 * amp_scale * np.sin(w * t) + rng.normal(0, 28.0, n)
        gy += 140.0 * amp_scale * np.cos(w * t) + rng.normal(0, 26.0, n)
        gz += 215.0 * amp_scale * np.sin(w * t) + rng.normal(0, 30.0, n)

    elif activity == "adl_clapping":
        # Hard negative: tepuk tangan (impuls akselerasi tinggi berulang + sedikit rotasi)
        f_clap = rng.uniform(1.9, 3.2)
        impulses = np.maximum(0.0, np.sin(2 * np.pi * f_clap * t)) ** 5
        ax += 1.65 * amp_scale * impulses + rng.normal(0, 0.18, n)
        ay += 1.45 * amp_scale * impulses + rng.normal(0, 0.18, n)
        az += 0.95 * amp_scale * impulses + rng.normal(0, 0.15, n)
        gx += 85.0 * impulses + rng.normal(0, 22.0, n)
        gy += 105.0 * impulses + rng.normal(0, 24.0, n)
        gz += 110.0 * impulses + rng.normal(0, 24.0, n)

    elif activity == "adl_writing":
        # Hard negative paling mirip SOS: memutar obeng / kunci / gagang pintu berulang
        f_wr = rng.uniform(0.9, 1.75)
        w = 2 * np.pi * f_wr
        burst = np.clip(0.55 + 0.65 * np.sin(0.6 * t + rng.uniform(0, 3)), 0.1, 1.0)
        ax += 0.22 * np.sin(w * t) + rng.normal(0, 0.08, n)
        ay += 0.35 * burst * np.cos(w * t) + rng.normal(0, 0.09, n)
        az += 0.25 * burst * np.sin(w * t) + rng.normal(0, 0.09, n)
        gx += 155.0 * amp_scale * burst * np.sin(w * t) + rng.normal(0, 24.0, n)
        gy += 60.0 * burst * np.cos(w * t) + rng.normal(0, 15.0, n)
        gz += 48.0 * burst * np.sin(w * t) + rng.normal(0, 14.0, n)

    else:
        raise ValueError(f"Aktivitas tidak dikenal: {activity}")

    ax32 = np.clip(ax, -8.0, 8.0).astype(np.float32)
    ay32 = np.clip(ay, -8.0, 8.0).astype(np.float32)
    az32 = np.clip(az, -8.0, 8.0).astype(np.float32)
    gx32 = np.clip(gx, -500.0, 500.0).astype(np.float32)
    gy32 = np.clip(gy, -500.0, 500.0).astype(np.float32)
    gz32 = np.clip(gz, -500.0, 500.0).astype(np.float32)

    # Parameter tambahan khas modul GY-87 (Magnitude, Roll, Pitch, Magnetometer MX/MY/MZ & Heading)
    acc_mag = np.sqrt(ax32**2 + ay32**2 + az32**2).astype(np.float32)
    roll = (np.arctan2(ay32, az32) * np.float32(57.2957795)).astype(np.float32)
    pitch = (np.arctan2(-ax32, np.sqrt(ay32**2 + az32**2)) * np.float32(57.2957795)).astype(np.float32)

    base_heading = rng.uniform(0.0, 360.0)
    heading = (base_heading + rng.normal(0.0, 3.0, n)) % 360.0
    rad_h = np.deg2rad(heading)
    mx = (75.0 * np.cos(rad_h) + rng.normal(0.0, 2.0, n)).astype(np.float32)
    my = (75.0 * np.sin(rad_h) + rng.normal(0.0, 2.0, n)).astype(np.float32)
    mz = rng.normal(-10.0, 2.5, n).astype(np.float32)

    return pd.DataFrame({
        "timestamp_ms": ts_ms,
        "ax": ax32,
        "ay": ay32,
        "az": az32,
        "acc_mag": acc_mag,
        "gx": gx32,
        "gy": gy32,
        "gz": gz32,
        "roll": roll,
        "pitch": pitch,
        "mx": mx,
        "my": my,
        "mz": mz,
        "heading": heading.astype(np.float32),
    })


def generate_dataset(out_dir: Path, n_subjects: int = 6, seed: int = 42) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    # Durasi / repetisi per subjek mengikuti SOP Minggu 1
    adl_durations = {
        "adl_idle": 20.0,
        "adl_walking": 25.0,
        "adl_typing": 20.0,
        "adl_eating": 20.0,
        "adl_reaching": 20.0,
        "adl_waving": 16.0,
        "adl_clapping": 16.0,
        "adl_writing": 20.0,
    }
    sos_clips_per_subject = 16

    total_files = 0
    for s_idx in range(1, n_subjects + 1):
        subject_id = f"S{s_idx:02d}"

        # 1. Klip SOS (masing-masing 2.5 detik -> menghasilkan 2 window per klip)
        for c_idx in range(1, sos_clips_per_subject + 1):
            df = simulate_activity("sos_wrist_twist", duration_sec=2.5, rng=rng)
            df["label"] = ACTIVITIES["sos_wrist_twist"]
            df["activity"] = "sos_wrist_twist"
            df["subject_id"] = subject_id
            df["session_id"] = f"synth_c{c_idx:02d}"
            fname = out_dir / f"synth_{subject_id}_sos_wrist_twist_c{c_idx:02d}.csv"
            df.to_csv(fname, index=False)
            total_files += 1

        # 2. Sesi ADL kontinu
        for act, dur in adl_durations.items():
            df = simulate_activity(act, duration_sec=dur, rng=rng)
            df["label"] = ACTIVITIES[act]
            df["activity"] = act
            df["subject_id"] = subject_id
            df["session_id"] = "synth_cont"
            fname = out_dir / f"synth_{subject_id}_{act}.csv"
            df.to_csv(fname, index=False)
            total_files += 1

    print(f"[DONE] Berhasil membuat {total_files} file CSV sintetis ({n_subjects} subjek) di {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generator dataset sintetis BMI160 @ 50 Hz")
    parser.add_argument("--out-dir", type=Path, default=DATA_RAW_DIR)
    parser.add_argument("--subjects", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    generate_dataset(args.out_dir, n_subjects=args.subjects, seed=args.seed)


if __name__ == "__main__":
    main()
