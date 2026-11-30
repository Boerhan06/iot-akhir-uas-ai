r"""Bridge & Tester Pengiriman Hasil Inferensi TinyML ke Firebase Realtime Database.

Project Firebase : smart-sos-wistband
Default RTDB URL : https://smart-sos-wistband-default-rtdb.asia-southeast1.firebasedatabase.app

Contoh penggunaan:
  # Simulasi inferensi model TinyML dari 1 sampel SOS lalu kirim ke Firebase RTDB
  .venv\Scripts\python.exe -m src.firebase_bridge --device wristband-01 --bpm 124 --bpm-valid

  # Baca balik status perangkat & 3 event SOS terakhir dari Firebase RTDB
  .venv\Scripts\python.exe -m src.firebase_bridge --device wristband-01 --read-only
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import joblib
import numpy as np
import pandas as pd

from src.config import (
    DATA_RAW_DIR,
    IMU_COLUMNS,
    MODEL_VERSION,
    MODELS_DIR,
    SOS_GESTURE_NAME,
    SOS_PROB_THRESHOLD,
    WINDOW_SIZE,
)
from src.features import compute_urgency, extract_features_from_window, heading_to_compass_id, heading_to_compass_id

DEFAULT_RTDB_URL = "https://smart-sos-wistband-default-rtdb.asia-southeast1.firebasedatabase.app"


def _http_json(url: str, method: str = "GET", payload: dict | None = None, timeout: float = 10.0) -> object:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else None
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"HTTP {e.code} saat {method} {url}: {err_body}") from e


def _build_url(base_url: str, path: str, auth_token: str | None = None) -> str:
    clean_base = base_url.rstrip("/")
    clean_path = path.lstrip("/")
    url = f"{clean_base}/{clean_path}.json"
    if auth_token:
        url += f"?auth={auth_token}"
    return url


def run_sample_inference(activity_filter: str = "sos_wrist_twist") -> tuple[bool, float, float]:
    """Jalankan inferensi nyata dari model Random Forest pada 1 window di data/raw/."""
    rf = joblib.load(MODELS_DIR / "random_forest_tiny.joblib")
    meta_path = MODELS_DIR / "training_metadata.json"
    thr = SOS_PROB_THRESHOLD
    if meta_path.exists():
        thr = float(json.loads(meta_path.read_text(encoding="utf-8")).get("optimal_threshold", SOS_PROB_THRESHOLD))

    matches = sorted(DATA_RAW_DIR.glob(f"*{activity_filter}*.csv"))
    if not matches:
        raise FileNotFoundError(f"Tidak ada file CSV untuk '{activity_filter}' di {DATA_RAW_DIR}")

    df = pd.read_csv(matches[0])
    win = df[IMU_COLUMNS].iloc[:WINDOW_SIZE].to_numpy(dtype=np.float32)

    t0 = time.perf_counter()
    feats = extract_features_from_window(win).reshape(1, -1)
    prob = float(rf.predict_proba(feats)[0, 1])
    inf_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return (prob >= thr), round(prob, 4), inf_ms


def send_to_firebase(
    base_url: str,
    device_id: str,
    sos_detected: bool,
    confidence: float,
    inference_ms: float,
    bpm: int,
    bpm_valid: bool,
    battery_pct: int = 88,
    heading_deg: float = 23.33,
    auth_token: str | None = None,
) -> dict[str, object]:
    now_ms = int(time.time() * 1000)
    urgency = compute_urgency(sos_detected, bpm, bpm_valid)
    gesture = SOS_GESTURE_NAME if sos_detected else "none"
    compass = heading_to_compass_id(heading_deg)

    device_status = {
        "status": "ONLINE",
        "owner_name": "Pengguna Prototipe 1",
        "last_seen_ms": now_ms,
        "battery_pct": battery_pct,
        "bpm": bpm,
        "bpm_valid": bpm_valid,
        "heading_deg": round(heading_deg, 2),
        "compass_dir": compass,
        "sos_active": sos_detected,
        "urgency": urgency,
        "model_version": MODEL_VERSION,
    }
    _http_json(_build_url(base_url, f"devices/{device_id}", auth_token), method="PATCH", payload=device_status)

    event_key = None
    if sos_detected:
        sos_event = {
            "timestamp_ms": now_ms,
            "sos_detected": True,
            "gesture": gesture,
            "confidence": confidence,
            "urgency": urgency,
            "bpm": bpm,
            "bpm_valid": bpm_valid,
            "heading_deg": round(heading_deg, 2),
            "compass_dir": compass,
            "inference_ms": inference_ms,
            "model_version": MODEL_VERSION,
            "acknowledged": False,
        }
        res = _http_json(_build_url(base_url, f"sos_events/{device_id}", auth_token), method="POST", payload=sos_event)
        if isinstance(res, dict):
            event_key = res.get("name")

    return {"device_status": device_status, "event_key": event_key}


def read_from_firebase(base_url: str, device_id: str, auth_token: str | None = None) -> None:
    dev = _http_json(_build_url(base_url, f"devices/{device_id}", auth_token), method="GET")
    events = _http_json(_build_url(base_url, f"sos_events/{device_id}", auth_token), method="GET")
    print("\n=== STATUS PERANGKAT TERKINI (Firebase RTDB) ===")
    print(json.dumps(dev, indent=2))
    print("\n=== RIWAYAT EVENT SOS (Firebase RTDB) ===")
    if isinstance(events, dict):
        items = list(events.items())[-3:]
        print(json.dumps(dict(items), indent=2))
    else:
        print(events)


def run_realtime_stream(
    base_url: str,
    device_id: str,
    interval_sec: float = 2.0,
    auth_token: str | None = None,
) -> None:
    """Kirim stream inferensi TinyML + BPM secara berkala (simulasi gelang aktif realtime)."""
    import random

    rf = joblib.load(MODELS_DIR / "random_forest_tiny.joblib")
    meta_path = MODELS_DIR / "training_metadata.json"
    thr = SOS_PROB_THRESHOLD
    if meta_path.exists():
        thr = float(json.loads(meta_path.read_text(encoding="utf-8")).get("optimal_threshold", SOS_PROB_THRESHOLD))

    all_csvs = sorted(DATA_RAW_DIR.glob("*.csv"))
    sos_csvs = [p for p in all_csvs if "sos_wrist_twist" in p.name]
    adl_csvs = [p for p in all_csvs if "sos_wrist_twist" not in p.name]
    if not sos_csvs or not adl_csvs:
        raise FileNotFoundError(f"Dataset raw tidak lengkap di {DATA_RAW_DIR}")

    print(f"[STREAM] Mulai simulasi realtime ke {base_url} (interval={interval_sec}s)")
    print("[STREAM] Buka Firebase Console -> Realtime Database -> Data untuk melihat update live.")
    print("[STREAM] Tekan Ctrl+C untuk berhenti.\n")

    battery = 92
    step = 0
    try:
        while True:
            step += 1
            # Setiap langkah ke-5 kirim sampel SOS agar mudah diamati di dashboard/console
            is_sos_turn = (step % 5 == 0)
            chosen = random.choice(sos_csvs if is_sos_turn else adl_csvs)
            df = pd.read_csv(chosen)
            win = df[IMU_COLUMNS].iloc[:WINDOW_SIZE].to_numpy(dtype=np.float32)

            t0 = time.perf_counter()
            feats = extract_features_from_window(win).reshape(1, -1)
            prob = float(rf.predict_proba(feats)[0, 1])
            inf_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            is_sos = prob >= thr

            bpm = random.randint(114, 134) if is_sos else random.randint(68, 92)
            if step % 15 == 0 and battery > 20:
                battery -= 1

            out = send_to_firebase(
                base_url=base_url,
                device_id=device_id,
                sos_detected=is_sos,
                confidence=round(prob, 4),
                inference_ms=inf_ms,
                bpm=bpm,
                bpm_valid=True,
                battery_pct=battery,
                auth_token=auth_token,
            )
            urgency = out["device_status"]["urgency"]
            ev = f" | event={out['event_key']}" if out["event_key"] else ""
            print(f"[{step:03d}] {chosen.stem:32s} -> SOS={str(is_sos):5s} | conf={prob:.3f} | BPM={bpm:3d} | {urgency:8s}{ev}")
            time.sleep(interval_sec)
    except KeyboardInterrupt:
        print("\n[STREAM] Dihentikan oleh pengguna.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Kirim / baca data TinyML SOS ke Firebase Realtime Database")
    parser.add_argument("--db-url", default=os.environ.get("FIREBASE_RTDB_URL", DEFAULT_RTDB_URL))
    parser.add_argument("--device", default="wristband-01")
    parser.add_argument("--activity", default="sos_wrist_twist", help="Sampel CSV untuk simulasi inferensi")
    parser.add_argument("--bpm", type=int, default=124)
    parser.add_argument("--bpm-valid", action="store_true", default=True)
    parser.add_argument("--auth", default=os.environ.get("FIREBASE_AUTH_TOKEN"))
    parser.add_argument("--read-only", action="store_true")
    parser.add_argument("--stream", action="store_true", help="Kirim data inferensi realtime terus-menerus")
    parser.add_argument("--interval", type=float, default=2.0, help="Interval kirim dalam detik (mode --stream)")
    args = parser.parse_args()

    if args.read_only:
        read_from_firebase(args.db_url, args.device, args.auth)
        return

    if args.stream:
        run_realtime_stream(args.db_url, args.device, interval_sec=args.interval, auth_token=args.auth)
        return

    is_sos, conf, inf_ms = run_sample_inference(args.activity)
    print(f"[TINYML] Aktivitas='{args.activity}' -> SOS={is_sos} | confidence={conf} | latency={inf_ms} ms")

    out = send_to_firebase(
        base_url=args.db_url,
        device_id=args.device,
        sos_detected=is_sos,
        confidence=conf,
        inference_ms=inf_ms,
        bpm=args.bpm,
        bpm_valid=args.bpm_valid,
        auth_token=args.auth,
    )
    print(f"[FIREBASE] Berhasil kirim ke {args.db_url}")
    print(f"           devices/{args.device} diperbarui | event_key={out['event_key']}")
    read_from_firebase(args.db_url, args.device, args.auth)


if __name__ == "__main__":
    main()
