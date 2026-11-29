"""Verifikasi Parity 1:1 antara Python (features.py + scikit-learn RF)
dan C++ TinyML (`firmware_ai/sos_features.h` + `firmware_ai/sos_model.h`).

Script ini mengompilasi program uji C++ dengan `g++`, menyuplai window IMU mentah
dari `data/raw/`, lalu membandingkan hasil fitur & probabilitas prediksi C++ vs Python.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.config import (
    DATA_RAW_DIR,
    FIRMWARE_AI_DIR,
    IMU_COLUMNS,
    MODELS_DIR,
    SOS_PROB_THRESHOLD,
    WINDOW_SIZE,
)
from src.features import extract_features_from_window

CPP_HARNESS = r"""
#include <cstdio>
#include "sos_features.h"
#include "sos_model.h"

int main() {
    float ax[SOS_WINDOW_SIZE], ay[SOS_WINDOW_SIZE], az[SOS_WINDOW_SIZE];
    float gx[SOS_WINDOW_SIZE], gy[SOS_WINDOW_SIZE], gz[SOS_WINDOW_SIZE];
    float feats[SOS_NUM_FEATURES];

    int n_windows = 0;
    if (scanf("%d", &n_windows) != 1) return 1;

    for (int w = 0; w < n_windows; ++w) {
        for (int i = 0; i < SOS_WINDOW_SIZE; ++i) {
            if (scanf("%f %f %f %f %f %f", &ax[i], &ay[i], &az[i], &gx[i], &gy[i], &gz[i]) != 6) {
                return 2;
            }
        }
        sos_extract_features(ax, ay, az, gx, gy, gz, SOS_WINDOW_SIZE, feats);
        float prob = sos_predict_proba(feats);
        int pred = sos_predict(feats);
        printf("%.7f %d\n", prob, pred);
    }
    return 0;
}
"""


def collect_sample_windows(raw_dir: Path, max_windows: int = 80) -> list[tuple[str, int, np.ndarray]]:
    windows: list[tuple[str, int, np.ndarray]] = []
    for path in sorted(raw_dir.glob("*.csv")):
        df = pd.read_csv(path)
        if len(df) < WINDOW_SIZE:
            continue
        win = df[IMU_COLUMNS].iloc[:WINDOW_SIZE].to_numpy(dtype=np.float32)
        windows.append((path.name, int(df["label"].iloc[0]), win))
        if len(windows) >= max_windows:
            break
    return windows


def main() -> None:
    import json

    rf = joblib.load(MODELS_DIR / "random_forest_tiny.joblib")
    meta_path = MODELS_DIR / "training_metadata.json"
    prob_thr = SOS_PROB_THRESHOLD
    if meta_path.exists():
        prob_thr = float(json.loads(meta_path.read_text(encoding="utf-8")).get("optimal_threshold", SOS_PROB_THRESHOLD))
    samples = collect_sample_windows(DATA_RAW_DIR, max_windows=80)
    if not samples:
        raise RuntimeError("Tidak ada data mentah untuk diuji.")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        cpp_file = tmp_dir / "parity_test.cpp"
        exe_file = tmp_dir / "parity_test.exe"
        cpp_file.write_text(CPP_HARNESS, encoding="utf-8")

        compile_cmd = [
            "g++", "-O2", "-std=c++17",
            f"-I{FIRMWARE_AI_DIR}",
            str(cpp_file),
            "-o", str(exe_file),
        ]
        subprocess.run(compile_cmd, check=True)

        # Siapkan input stdin untuk harness C++
        input_lines = [str(len(samples))]
        py_probs = []
        py_preds = []
        for _, _, win in samples:
            for row in win:
                input_lines.append(" ".join(f"{float(v):.7g}" for v in row))
            feats = extract_features_from_window(win).reshape(1, -1)
            prob = float(rf.predict_proba(feats)[0, 1])
            py_probs.append(prob)
            py_preds.append(int(prob >= prob_thr))

        proc = subprocess.run(
            [str(exe_file)],
            input="\n".join(input_lines) + "\n",
            text=True,
            capture_output=True,
            check=True,
        )

        cpp_lines = [ln.strip() for ln in proc.stdout.strip().splitlines() if ln.strip()]
        assert len(cpp_lines) == len(samples), f"Mismatch output count: {len(cpp_lines)} vs {len(samples)}"

        max_prob_diff = 0.0
        pred_matches = 0
        for (fname, _, _), py_p, py_c, cpp_ln in zip(samples, py_probs, py_preds, cpp_lines):
            cpp_p_str, cpp_c_str = cpp_ln.split()
            cpp_p = float(cpp_p_str)
            cpp_c = int(cpp_c_str)
            diff = abs(py_p - cpp_p)
            if diff > max_prob_diff:
                max_prob_diff = diff
            if py_c == cpp_c:
                pred_matches += 1
            else:
                print(f"[DIFF] {fname}: py=({py_p:.5f},{py_c}) vs cpp=({cpp_p:.5f},{cpp_c})")

        match_pct = 100.0 * pred_matches / len(samples)
        print(f"[PARITY] Diuji {len(samples)} windows mentah (6-axis IMU -> 34 fitur -> Random Forest)")
        print(f"[PARITY] Kecocokan prediksi Python vs C++ : {pred_matches}/{len(samples)} ({match_pct:.2f}%)")
        print(f"[PARITY] Selisih probabilitas maksimum    : {max_prob_diff:.7f}")
        if pred_matches != len(samples):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
