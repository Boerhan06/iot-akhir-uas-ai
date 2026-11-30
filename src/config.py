"""Single source of truth konfigurasi Divisi AI — Smart SOS Gesture Wristband.

Target Hardware: ESP32-S3 SuperMini + GY-87 (MPU6050 6-axis IMU + HMC5883L Magnetometer)
                 + Sensor Heartbeat (BPM) + LED & Buzzer + MQTT / Firebase RTDB.
"""

from pathlib import Path

# Direktori proyek
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = ROOT_DIR / "data" / "raw"
DATA_PROCESSED_DIR = ROOT_DIR / "data" / "processed"
MODELS_DIR = ROOT_DIR / "outputs" / "models"
REPORTS_DIR = ROOT_DIR / "outputs" / "reports"
FIRMWARE_AI_DIR = ROOT_DIR / "firmware_ai"

# Parameter Sensor GY-87 (MPU6050 + HMC5883L) & Sliding Window
SAMPLING_RATE_HZ = 50
WINDOW_SECONDS = 2.0
WINDOW_SIZE = int(SAMPLING_RATE_HZ * WINDOW_SECONDS)  # 100 sampel
STEP_SIZE = WINDOW_SIZE // 2  # 50 sampel (overlap 50%, stride 1.0 detik)

# Rentang Sensor GY-87 (MPU6050)
ACCEL_RANGE_G = 8.0
GYRO_RANGE_DPS = 500.0

# Kolom sinyal IMU 6-axis (MPU6050 pada GY-87) & kolom opsional Magnetometer (HMC5883L)
IMU_COLUMNS = ["ax", "ay", "az", "gx", "gy", "gz"]
MAG_COLUMNS = ["mx", "my", "mz", "heading"]
REQUIRED_RAW_COLUMNS = ["timestamp_ms", *IMU_COLUMNS, "label", "activity", "subject_id"]

# Skema Kelas & Daftar Aktivitas
CLASS_NAMES = {0: "Normal", 1: "SOS"}
SOS_GESTURE_NAME = "triple_wrist_twist"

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

# Parameter Post-Processing & Verifikasi Sekunder Heartbeat (BPM)
SOS_PROB_THRESHOLD = 0.65
SOS_COOLDOWN_MS = 10_000
BPM_HIGH_THRESHOLD = 110
BPM_LOW_THRESHOLD = 50

# Nama 38 Fitur (urutan WAJIB identik dengan firmware_ai/sos_features.h)
FEATURE_NAMES = [
    # Accel per-axis (9)
    "ax_mean", "ax_std", "ax_ptp",
    "ay_mean", "ay_std", "ay_ptp",
    "az_mean", "az_std", "az_ptp",
    # Gyro per-axis (15)
    "gx_mean", "gx_std", "gx_ptp", "gx_rms", "gx_zcr",
    "gy_mean", "gy_std", "gy_ptp", "gy_rms", "gy_zcr",
    "gz_mean", "gz_std", "gz_ptp", "gz_rms", "gz_zcr",
    # Accel Magnitude / SVM (5)
    "acc_svm_mean", "acc_svm_std", "acc_svm_max", "acc_svm_min", "acc_svm_rms",
    # Gyro SVM (4)
    "gyro_svm_mean", "gyro_svm_std", "gyro_svm_max", "gyro_svm_rms",
    # Energy ratio (1)
    "gyro_to_acc_energy_ratio",
    # Orientation Roll & Pitch dari GY-87 Accel (4)
    "roll_std", "roll_ptp", "pitch_std", "pitch_ptp",
]

NUM_FEATURES = len(FEATURE_NAMES)
MODEL_VERSION = "rf_v1.0"
