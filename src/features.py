"""Ekstraksi 38 fitur ringan dari sensor GY-87 (MPU6050 6-axis IMU + Roll/Pitch).

Rumus di file ini dirancang 1:1 identik dengan implementasi C++ di
`firmware_ai/sos_features.h` (menggunakan presisi float32 & populasi std)
agar prediksi Python dan ESP32-S3 konsisten.

Catatan Magnetometer (HMC5883L: MX, MY, MZ, Heading):
  Tidak dimasukkan ke fitur klasifikasi agar model bersifat *heading-invariant*
  (tidak berubah saat pengguna menghadap Utara/Selatan/Timur/Barat atau dekat
  interferensi logam), namun Heading & Arah kompas tetap disertakan di payload
  JSON MQTT/Firebase sebagai konteks orientasi.
"""

from __future__ import annotations

import numpy as np

from src.config import FEATURE_NAMES, NUM_FEATURES


def _axis_basic_stats(x: np.ndarray) -> tuple[float, float, float]:
    """Kembalikan (mean, std_pop, ptp) menggunakan aritmatika float32."""
    x32 = np.asarray(x, dtype=np.float32)
    mean = float(np.mean(x32, dtype=np.float32))
    diff = x32 - np.float32(mean)
    var = float(np.mean(diff * diff, dtype=np.float32))
    std = float(np.sqrt(np.float32(var)))
    ptp = float(np.max(x32) - np.min(x32))
    return mean, std, ptp


def _axis_gyro_stats(x: np.ndarray) -> tuple[float, float, float, float, float]:
    """Kembalikan (mean, std_pop, ptp, rms, zcr) menggunakan float32."""
    x32 = np.asarray(x, dtype=np.float32)
    mean, std, ptp = _axis_basic_stats(x32)
    rms = float(np.sqrt(np.mean(x32 * x32, dtype=np.float32)))
    if len(x32) > 1:
        crossings = int(np.sum((x32[:-1] * x32[1:]) < 0.0))
        zcr = float(np.float32(crossings) / np.float32(len(x32) - 1))
    else:
        zcr = 0.0
    return mean, std, ptp, rms, zcr


def extract_features_from_window(window: np.ndarray) -> np.ndarray:
    """Ekstrak 34 fitur dari satu window IMU berbentuk (N, 6): [ax, ay, az, gx, gy, gz]."""
    w = np.asarray(window, dtype=np.float32)
    if w.ndim != 2 or w.shape[1] != 6:
        raise ValueError(f"Window harus berbentuk (N, 6), diterima {w.shape}")

    ax, ay, az = w[:, 0], w[:, 1], w[:, 2]
    gx, gy, gz = w[:, 3], w[:, 4], w[:, 5]

    feats: list[float] = []

    # 1. Accel per-axis (9 fitur)
    for axis in (ax, ay, az):
        feats.extend(_axis_basic_stats(axis))

    # 2. Gyro per-axis (15 fitur)
    for axis in (gx, gy, gz):
        feats.extend(_axis_gyro_stats(axis))

    # 3. Accel SVM (5 fitur)
    acc_svm = np.sqrt(ax * ax + ay * ay + az * az, dtype=np.float32)
    acc_svm_mean, acc_svm_std, _ = _axis_basic_stats(acc_svm)
    acc_svm_max = float(np.max(acc_svm))
    acc_svm_min = float(np.min(acc_svm))
    acc_svm_rms = float(np.sqrt(np.mean(acc_svm * acc_svm, dtype=np.float32)))
    feats.extend([acc_svm_mean, acc_svm_std, acc_svm_max, acc_svm_min, acc_svm_rms])

    # 4. Gyro SVM (4 fitur)
    gyro_svm = np.sqrt(gx * gx + gy * gy + gz * gz, dtype=np.float32)
    gyro_svm_mean, gyro_svm_std, _ = _axis_basic_stats(gyro_svm)
    gyro_svm_max = float(np.max(gyro_svm))
    gyro_svm_rms = float(np.sqrt(np.mean(gyro_svm * gyro_svm, dtype=np.float32)))
    feats.extend([gyro_svm_mean, gyro_svm_std, gyro_svm_max, gyro_svm_rms])

    # 5. Rasio energi rotasi terhadap variansi akselerasi (1 fitur)
    ratio = float(np.float32(gyro_svm_rms) / (np.float32(acc_svm_std) + np.float32(0.05)))
    feats.append(ratio)

    # 6. Orientation Roll & Pitch dalam derajat (4 fitur — sesuai output GY-87)
    rad2deg = np.float32(57.2957795)
    roll = np.arctan2(ay, az, dtype=np.float32) * rad2deg
    pitch = np.arctan2(-ax, np.sqrt(ay * ay + az * az, dtype=np.float32), dtype=np.float32) * rad2deg
    _, roll_std, roll_ptp = _axis_basic_stats(roll)
    _, pitch_std, pitch_ptp = _axis_basic_stats(pitch)
    feats.extend([roll_std, roll_ptp, pitch_std, pitch_ptp])

    out = np.asarray(feats, dtype=np.float32)
    assert out.shape == (NUM_FEATURES,), f"Expected {NUM_FEATURES}, got {out.shape}"
    return out


def heading_to_compass_id(heading_deg: float) -> str:
    """Konversi sudut heading (0-360 deg) dari GY-87 HMC5883L ke arah mata angin Indonesia."""
    dirs = ["Utara", "Timur Laut", "Timur", "Tenggara", "Selatan", "Barat Daya", "Barat", "Barat Laut"]
    idx = int(((heading_deg % 360.0) + 22.5) // 45.0) % 8
    return dirs[idx]


def compute_urgency(sos_detected: bool, bpm: float | None, bpm_valid: bool) -> str:
    """Rule-based secondary verification berbasis Heartbeat (BPM)."""
    from src.config import BPM_HIGH_THRESHOLD, BPM_LOW_THRESHOLD

    if not sos_detected:
        return "NORMAL"
    if bpm_valid and bpm is not None and (bpm > BPM_HIGH_THRESHOLD or bpm < BPM_LOW_THRESHOLD):
        return "CRITICAL"
    return "HIGH"


if __name__ == "__main__":
    dummy = np.zeros((100, 6), dtype=np.float32)
    dummy[:, 2] = 1.0
    vec = extract_features_from_window(dummy)
    print(f"Extracted {len(vec)} features:")
    for name, val in zip(FEATURE_NAMES, vec):
        print(f"  {name:28s} = {val:.4f}")
