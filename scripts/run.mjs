#!/usr/bin/env node
/**
 * Smart SOS Gesture Wristband — Node.js Command Runner
 * Mempermudah eksekusi pipeline Python AI, Jupyter Notebook, dan Firebase
 * melalui perintah singkat `npm run <script>`.
 */

import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import process from "node:process";

const ROOT = process.cwd();
const isWin = process.platform === "win32";
const venvPython = isWin
  ? path.join(ROOT, ".venv", "Scripts", "python.exe")
  : path.join(ROOT, ".venv", "bin", "python");

const pythonBin = existsSync(venvPython) ? venvPython : isWin ? "python" : "python3";

const env = {
  ...process.env,
  OPENBLAS_NUM_THREADS: "1",
  OMP_NUM_THREADS: "1",
};

function run(cmd, args, label) {
  if (label) {
    console.log(`\n▶ ${label}`);
  }
  const res = spawnSync(cmd, args, {
    stdio: "inherit",
    env,
    shell: isWin && (cmd === "npx" || cmd === "uv" || cmd === "powershell"),
  });
  if (res.status !== 0) {
    process.exit(res.status ?? 1);
  }
}

const [, , action, ...extraArgs] = process.argv;

switch (action) {
  case "setup":
    run("uv", ["venv", ".venv"], "Membuat virtual environment .venv");
    run("uv", ["pip", "install", "--python", venvPython, "-r", "requirements.txt"], "Memasang dependensi Python");
    break;

  case "data:synth":
    run(pythonBin, ["-m", "src.generate_synthetic_data", ...extraArgs], "Generate dataset sintetis GY-87 (MPU6050 + HMC5883L)");
    break;

  case "data:collect":
    run(pythonBin, ["-m", "src.collect_serial", ...extraArgs], "Rekam data primer ESP32-S3 via Serial USB");
    break;

  case "wifi:studio":
    run(pythonBin, ["-m", "src.wifi_studio", ...extraArgs], "Membuka Smart SOS Wi-Fi Data Collection Studio (50 Hz Anti-Lag)");
    break;

  case "wifi:collect":
    run(pythonBin, ["-m", "src.collect_wifi", ...extraArgs], "Rekam data primer GY-87 via Wi-Fi (SOS-Collector)");
    break;

  case "wifi:plot":
    run(pythonBin, ["-m", "src.plot_realtime", ...extraArgs], "Grafik realtime GY-87 via Wi-Fi (SOS-Collector)");
    break;

  case "data:clean":
    run(pythonBin, ["-m", "src.clean_dataset", ...extraArgs], "Cleaning & audit dataset IMU menggunakan Polars");
    break;

  case "data:preprocess":
    run(pythonBin, ["-m", "src.preprocess", ...extraArgs], "Preprocessing & ekstraksi 38 fitur IMU");
    break;

  case "ai:train":
    run(pythonBin, ["-m", "src.train_benchmark", ...extraArgs], "Benchmark, tuning, & grafik evaluasi ML");
    break;

  case "ai:export":
    run(pythonBin, ["-m", "src.export_tinyml", ...extraArgs], "Export Random Forest -> firmware_ai/sos_model.h");
    break;

  case "ai:verify":
    run(pythonBin, ["-m", "src.verify_cpp_parity", ...extraArgs], "Verifikasi parity 1:1 Python vs C++ (g++)");
    break;

  case "ai:all":
    run(pythonBin, ["-m", "src.preprocess"], "1/4 Preprocessing & ekstraksi fitur");
    run(pythonBin, ["-m", "src.train_benchmark"], "2/4 Benchmark, tuning, & evaluasi ML");
    run(pythonBin, ["-m", "src.export_tinyml"], "3/4 Export TinyML C++ header");
    run(pythonBin, ["-m", "src.verify_cpp_parity"], "4/4 Verifikasi parity Python vs C++");
    break;

  case "notebook:run": {
    const pyCode = [
      "import nbformat",
      "from nbclient import NotebookClient",
      "p = 'notebooks/01_sos_tinyml_experiment.ipynb'",
      "nb = nbformat.read(p, as_version=4)",
      "NotebookClient(nb, timeout=180, kernel_name='python3', resources={'metadata': {'path': 'notebooks'}}).execute()",
      "nbformat.write(nb, p)",
      "print('[DONE] Notebook selesai dieksekusi & seluruh grafik ter-render inline!')",
    ].join("; ");
    run(pythonBin, ["-c", pyCode], "Eksekusi notebook in-place & render seluruh grafik");
    break;
  }

  case "firebase:test":
    run(
      pythonBin,
      ["-m", "src.firebase_bridge", "--device", "wristband-01", "--activity", "sos_wrist_twist", "--bpm", "124", "--bpm-valid", ...extraArgs],
      "Simulasi inferensi SOS (CRITICAL) -> Firebase RTDB"
    );
    break;

  case "firebase:normal":
    run(
      pythonBin,
      ["-m", "src.firebase_bridge", "--device", "wristband-01", "--activity", "adl_walking", "--bpm", "78", "--bpm-valid", ...extraArgs],
      "Simulasi aktivitas Normal -> update status Firebase RTDB"
    );
    break;

  case "firebase:read":
    run(
      pythonBin,
      ["-m", "src.firebase_bridge", "--device", "wristband-01", "--read-only", ...extraArgs],
      "Membaca status perangkat & riwayat SOS dari Firebase RTDB"
    );
    break;

  case "firebase:stream":
    run(
      pythonBin,
      ["-m", "src.firebase_bridge", "--device", "wristband-01", "--stream", "--interval", "2.0", ...extraArgs],
      "Streaming simulasi realtime TinyML -> Firebase RTDB (Ctrl+C untuk berhenti)"
    );
    break;

  case "firebase:deploy":
    run(
      "npx",
      ["-y", "firebase-tools@latest", "deploy", "--only", "database", "--project", "smart-sos-wistband"],
      "Deploy database.rules.json ke Firebase"
    );
    break;

  case "git:push":
    run(
      "powershell",
      ["-ExecutionPolicy", "Bypass", "-File", "scripts/push_to_github.ps1", ...extraArgs],
      "Push perubahan ke GitHub"
    );
    break;

  default:
    console.error(`Perintah tidak dikenal: '${action ?? ""}'. Lihat daftar perintah di package.json atau README.md.`);
    process.exit(1);
}
