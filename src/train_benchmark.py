"""Training, Hyperparameter Tuning (GroupKFold per Subjek), Threshold Optimization,
Analisis False Alarm per ADL, dan Visualisasi Evaluasi Lengkap untuk TinyML ESP32-S3.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier

from src.config import (
    DATA_PROCESSED_DIR,
    FEATURE_NAMES,
    MODELS_DIR,
    REPORTS_DIR,
    SOS_PROB_THRESHOLD,
)


def build_candidate_models(random_state: int = 42) -> dict[str, object]:
    """Kandidat model ML klasik ramah TinyML ESP32-S3."""
    return {
        "RandomForest_Tiny": RandomForestClassifier(
            n_estimators=20,
            max_depth=7,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=random_state,
        ),
        "DecisionTree_Tiny": DecisionTreeClassifier(
            max_depth=7,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=random_state,
        ),
        "ExtraTrees_Tiny": ExtraTreesClassifier(
            n_estimators=20,
            max_depth=7,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=random_state,
        ),
        "LinearSVM": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LinearSVC(class_weight="balanced", random_state=random_state, max_iter=5000)),
        ]),
        "LogisticRegression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(class_weight="balanced", random_state=random_state, max_iter=1000)),
        ]),
    }


def evaluate_group_cv(
    df: pd.DataFrame,
    models: dict[str, object],
    prob_threshold: float = SOS_PROB_THRESHOLD,
) -> tuple[list[dict[str, object]], dict[str, np.ndarray], dict[str, np.ndarray]]:
    """Evaluasi seluruh model kandidat dengan GroupKFold per subject_id."""
    X = df[FEATURE_NAMES].to_numpy(dtype=np.float32)
    y = df["label"].to_numpy(dtype=int)
    groups = df["subject_id"].to_numpy()
    n_splits = min(5, len(np.unique(groups)))
    gkf = GroupKFold(n_splits=n_splits)

    summary_rows: list[dict[str, object]] = []
    oof_preds: dict[str, np.ndarray] = {}
    oof_scores: dict[str, np.ndarray] = {}

    for name, model in models.items():
        preds = np.zeros(len(y), dtype=int)
        scores = np.zeros(len(y), dtype=np.float32)

        for train_idx, test_idx in gkf.split(X, y, groups):
            model.fit(X[train_idx], y[train_idx])
            if hasattr(model, "predict_proba"):
                p = model.predict_proba(X[test_idx])[:, 1]
                scores[test_idx] = p
                preds[test_idx] = (p >= prob_threshold).astype(int)
            else:
                dec = model.decision_function(X[test_idx])
                # Sigmoid monotonic untuk skor ROC/PR
                scores[test_idx] = 1.0 / (1.0 + np.exp(-np.clip(dec, -20, 20)))
                preds[test_idx] = model.predict(X[test_idx])

        cm = confusion_matrix(y, preds, labels=[0, 1])
        tn, fp, fn, tp = cm.ravel()
        far = fp / max(fp + tn, 1)

        summary_rows.append({
            "model": name,
            "accuracy": round(float(accuracy_score(y, preds)), 4),
            "precision_sos": round(float(precision_score(y, preds, zero_division=0)), 4),
            "recall_sos": round(float(recall_score(y, preds, zero_division=0)), 4),
            "f1_sos": round(float(f1_score(y, preds, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(y, scores)), 4),
            "pr_auc": round(float(average_precision_score(y, scores)), 4),
            "false_alarm_rate": round(float(far), 4),
            "tp": int(tp),
            "fp": int(fp),
            "tn": int(tn),
            "fn": int(fn),
        })
        oof_preds[name] = preds
        oof_scores[name] = scores

    summary_rows.sort(key=lambda r: (r["f1_sos"], r["roc_auc"], -r["false_alarm_rate"]), reverse=True)
    return summary_rows, oof_preds, oof_scores


def tune_random_forest_tinyml(
    df: pd.DataFrame,
    random_state: int = 42,
) -> tuple[pd.DataFrame, dict[str, int], np.ndarray]:
    """Grid search RandomForest ramah ESP32-S3 (trade-off F1-Score vs Ukuran Flash KB)."""
    X = df[FEATURE_NAMES].to_numpy(dtype=np.float32)
    y = df["label"].to_numpy(dtype=int)
    groups = df["subject_id"].to_numpy()
    n_splits = min(5, len(np.unique(groups)))
    gkf = GroupKFold(n_splits=n_splits)

    grid_trees = [5, 10, 15, 20, 30]
    grid_depths = [4, 6, 8]

    rows: list[dict[str, object]] = []
    best_score = -1.0
    best_params = {"n_estimators": 20, "max_depth": 6}
    best_oof_probs = np.zeros(len(y), dtype=np.float32)

    for n_est in grid_trees:
        for depth in grid_depths:
            oof_p = np.zeros(len(y), dtype=np.float32)
            node_counts = []
            for train_idx, test_idx in gkf.split(X, y, groups):
                rf = RandomForestClassifier(
                    n_estimators=n_est,
                    max_depth=depth,
                    min_samples_leaf=2,
                    class_weight="balanced",
                    random_state=random_state,
                )
                rf.fit(X[train_idx], y[train_idx])
                oof_p[test_idx] = rf.predict_proba(X[test_idx])[:, 1]
                node_counts.append(sum(e.tree_.node_count for e in rf.estimators_))

            preds = (oof_p >= SOS_PROB_THRESHOLD).astype(int)
            f1 = float(f1_score(y, preds, zero_division=0))
            rec = float(recall_score(y, preds, zero_division=0))
            prec = float(precision_score(y, preds, zero_division=0))
            cm = confusion_matrix(y, preds, labels=[0, 1])
            tn, fp, _, _ = cm.ravel()
            far = fp / max(fp + tn, 1)
            avg_nodes = float(np.mean(node_counts))
            # Estimasi kasar ukuran file C++ header (~68 byte/node + overhead)
            est_kb = round((avg_nodes * 68.0 + 700.0) / 1024.0, 2)

            rows.append({
                "n_estimators": n_est,
                "max_depth": depth,
                "f1_sos": round(f1, 4),
                "recall_sos": round(rec, 4),
                "precision_sos": round(prec, 4),
                "false_alarm_rate": round(far, 4),
                "avg_nodes": round(avg_nodes, 1),
                "est_flash_kb": est_kb,
            })

            # Pilih skor F1 tertinggi dengan penalti ringan untuk ukuran terlalu besar
            composite = f1 - 0.0005 * est_kb
            if composite > best_score:
                best_score = composite
                best_params = {"n_estimators": n_est, "max_depth": depth}
                best_oof_probs = oof_p.copy()

    tuning_df = pd.DataFrame(rows).sort_values(["f1_sos", "est_flash_kb"], ascending=[False, True])
    return tuning_df, best_params, best_oof_probs


def optimize_probability_threshold(y_true: np.ndarray, oof_probs: np.ndarray) -> tuple[float, float]:
    """Cari threshold probabilitas terbaik berdasarkan F1-Score di kurva Precision-Recall."""
    precisions, recalls, thresholds = precision_recall_curve(y_true, oof_probs)
    best_thr = SOS_PROB_THRESHOLD
    best_f1 = 0.0
    for p, r, thr in zip(precisions[:-1], recalls[:-1], thresholds):
        f1 = (2.0 * p * r / (p + r)) if (p + r) > 0 else 0.0
        if f1 > best_f1 and 0.35 <= thr <= 0.85:
            best_f1 = float(f1)
            best_thr = float(thr)
    return round(best_thr, 3), round(best_f1, 4)


def compute_false_alarm_by_adl(df: pd.DataFrame, y_pred: np.ndarray, reports_dir: Path) -> pd.DataFrame:
    eval_df = df[["activity", "label"]].copy()
    eval_df["pred"] = y_pred
    rows = []
    for act, grp in eval_df.groupby("activity"):
        total = len(grp)
        pred_sos = int((grp["pred"] == 1).sum())
        is_sos_class = int(grp["label"].iloc[0]) == 1
        rows.append({
            "activity": act,
            "true_class": "SOS" if is_sos_class else "Normal",
            "total_windows": total,
            "predicted_sos": pred_sos,
            "rate_pct": round(100.0 * pred_sos / max(total, 1), 2),
        })
    res = pd.DataFrame(rows).sort_values(["true_class", "rate_pct"], ascending=[True, False])
    reports_dir.mkdir(parents=True, exist_ok=True)
    res.to_csv(reports_dir / "false_alarm_by_adl.csv", index=False)
    return res


def save_all_evaluation_plots(
    y_true: np.ndarray,
    y_pred_best: np.ndarray,
    summary_df: pd.DataFrame,
    oof_scores: dict[str, np.ndarray],
    tuning_df: pd.DataFrame,
    adl_df: pd.DataFrame,
    rf_model: RandomForestClassifier,
    reports_dir: Path,
) -> None:
    """Simpan 6 grafik evaluasi ML lengkap ke `outputs/reports/`."""
    reports_dir.mkdir(parents=True, exist_ok=True)

    # 1. Perbandingan 5 Model ML Klasik
    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = np.arange(len(summary_df))
    w = 0.22
    ax.bar(x - w, summary_df["f1_sos"], width=w, label="F1-Score (SOS)", color="#2563eb")
    ax.bar(x, summary_df["recall_sos"], width=w, label="Recall (SOS)", color="#16a34a")
    ax.bar(x + w, summary_df["precision_sos"], width=w, label="Precision (SOS)", color="#f59e0b")
    ax.set_xticks(x, summary_df["model"], rotation=15, ha="right")
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("Skor")
    ax.set_title("Benchmark 5 Model ML Klasik (GroupKFold per Subjek)")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(loc="lower right")
    for idx_m, row in enumerate(summary_df.itertuples()):
        ax.text(idx_m - w, row.f1_sos + 0.015, f"{row.f1_sos:.3f}", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(reports_dir / "model_comparison.png", dpi=150)
    plt.close(fig)

    # 2. Kurva ROC & Precision-Recall
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))
    for name, scores in oof_scores.items():
        fpr, tpr, _ = roc_curve(y_true, scores)
        auc = roc_auc_score(y_true, scores)
        ax1.plot(fpr, tpr, label=f"{name} (AUC={auc:.3f})")

        prec, rec, _ = precision_recall_curve(y_true, scores)
        ap = average_precision_score(y_true, scores)
        ax2.plot(rec, prec, label=f"{name} (AP={ap:.3f})")

    ax1.plot([0, 1], [0, 1], "k--", alpha=0.4)
    ax1.set_xlabel("False Positive Rate (FAR)")
    ax1.set_ylabel("True Positive Rate (Recall SOS)")
    ax1.set_title("ROC Curve (GroupKFold)")
    ax1.grid(alpha=0.3)
    ax1.legend(fontsize=8)

    ax2.set_xlabel("Recall (SOS)")
    ax2.set_ylabel("Precision (SOS)")
    ax2.set_title("Precision-Recall Curve (GroupKFold)")
    ax2.grid(alpha=0.3)
    ax2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(reports_dir / "roc_pr_curves.png", dpi=150)
    plt.close(fig)

    # 3. TinyML Trade-off (F1-Score vs Estimasi Ukuran Flash KB)
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    for depth, grp in tuning_df.groupby("max_depth"):
        grp_s = grp.sort_values("est_flash_kb")
        ax.plot(grp_s["est_flash_kb"], grp_s["f1_sos"], marker="o", label=f"max_depth={depth}")
    ax.set_xlabel("Estimasi Ukuran Header C++ sos_model.h (KB)")
    ax.set_ylabel("F1-Score SOS (GroupKFold)")
    ax.set_title("Trade-off TinyML ESP32-S3: F1-Score vs Ukuran Model")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(reports_dir / "tinyml_tradeoff.png", dpi=150)
    plt.close(fig)

    # 4. Confusion Matrix (Count & Normalized %)
    cm = confusion_matrix(y_true, y_pred_best, labels=[0, 1])
    cm_pct = cm.astype(float) / np.maximum(cm.sum(axis=1, keepdims=True), 1) * 100.0
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, mat, fmt, title in [
        (ax1, cm, "d", "Confusion Matrix (Jumlah Window)"),
        (ax2, cm_pct, ".2f", "Confusion Matrix (Persentase %)"),
    ]:
        im = ax.imshow(mat, cmap="Blues")
        ax.set_xticks([0, 1], labels=["Normal (0)", "SOS (1)"])
        ax.set_yticks([0, 1], labels=["Normal (0)", "SOS (1)"])
        ax.set_xlabel("Prediksi")
        ax.set_ylabel("Aktual")
        ax.set_title(title)
        thresh = mat.max() * 0.55
        for i in range(2):
            for j in range(2):
                txt = f"{mat[i, j]:{fmt}}" + ("%" if fmt != "d" else "")
                color = "white" if mat[i, j] > thresh else "black"
                ax.text(j, i, txt, ha="center", va="center", color=color, fontsize=12, fontweight="bold")
        fig.colorbar(im, ax=ax)
    fig.tight_layout()
    fig.savefig(reports_dir / "confusion_matrix.png", dpi=150)
    plt.close(fig)

    # 5. Deteksi & False Alarm Rate per Aktivitas ADL
    fig, ax = plt.subplots(figsize=(8, 4.5))
    colors = ["#dc2626" if c == "SOS" else "#2563eb" for c in adl_df["true_class"]]
    ax.barh(adl_df["activity"], adl_df["rate_pct"], color=colors)
    ax.set_xlabel("Persentase Diprediksi sebagai SOS (%)")
    ax.set_title("Recall Kelas SOS (Merah) vs False Alarm Rate per ADL (Biru)")
    ax.set_xlim(0, 108)
    ax.grid(axis="x", alpha=0.3)
    for idx_a, val in enumerate(adl_df["rate_pct"]):
        ax.text(val + 1.2, idx_a, f"{val:.1f}%", va="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(reports_dir / "false_alarm_by_adl.png", dpi=150)
    plt.close(fig)

    # 6. Top-15 Feature Importance
    importances = rf_model.feature_importances_
    order = np.argsort(importances)[-15:]
    fig, ax = plt.subplots(figsize=(7.5, 5))
    ax.barh([FEATURE_NAMES[i] for i in order], importances[order], color="#2563eb")
    ax.set_xlabel("Gini Importance")
    ax.set_title("Top-15 Fitur Paling Berpengaruh (Tuned RandomForest_Tiny)")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(reports_dir / "feature_importance.png", dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark, Tuning, & Visualisasi Model TinyML SOS")
    parser.add_argument("--features-csv", type=Path, default=DATA_PROCESSED_DIR / "features.csv")
    parser.add_argument("--models-dir", type=Path, default=MODELS_DIR)
    parser.add_argument("--reports-dir", type=Path, default=REPORTS_DIR)
    args = parser.parse_args()

    df = pd.read_csv(args.features_csv)
    models = build_candidate_models()
    summary, _, oof_scores = evaluate_group_cv(df, models)

    print("\n=== 1. HASIL BENCHMARK 5 MODEL (GroupKFold per Subjek) ===")
    summary_df = pd.DataFrame(summary)
    print(summary_df.to_string(index=False))

    print("\n=== 2. HYPERPARAMETER TUNING RANDOM FOREST TINYML ===")
    tuning_df, best_params, best_oof_probs = tune_random_forest_tinyml(df)
    print(tuning_df.head(8).to_string(index=False))

    y_all = df["label"].to_numpy(dtype=int)
    opt_thr, opt_f1 = optimize_probability_threshold(y_all, best_oof_probs)
    y_pred_best = (best_oof_probs >= opt_thr).astype(int)
    print(f"\n[TUNING] Best Params: {best_params} | Optimal Threshold={opt_thr} (CV F1={opt_f1})")

    args.reports_dir.mkdir(parents=True, exist_ok=True)
    args.models_dir.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(args.reports_dir / "benchmark_summary.csv", index=False)
    tuning_df.to_csv(args.reports_dir / "tinyml_tuning_results.csv", index=False)
    (args.reports_dir / "benchmark_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Latih final tuned RandomForest pada seluruh data
    X_all = df[FEATURE_NAMES].to_numpy(dtype=np.float32)
    rf_final = RandomForestClassifier(
        n_estimators=best_params["n_estimators"],
        max_depth=best_params["max_depth"],
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=42,
    )
    rf_final.fit(X_all, y_all)

    model_path = args.models_dir / "random_forest_tiny.joblib"
    joblib.dump(rf_final, model_path)
    meta = {
        "best_params": best_params,
        "optimal_threshold": opt_thr,
        "cv_f1_tuned": opt_f1,
    }
    (args.models_dir / "training_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    adl_df = compute_false_alarm_by_adl(df, y_pred_best, args.reports_dir)
    save_all_evaluation_plots(y_all, y_pred_best, summary_df, oof_scores, tuning_df, adl_df, rf_final, args.reports_dir)

    print("\n=== 3. ANALISIS RECALL & FALSE ALARM PER AKTIVITAS (Tuned RandomForest_Tiny) ===")
    print(adl_df.to_string(index=False))
    print(f"\n[DONE] Model tersimpan di: {model_path}")
    print(f"[DONE] 6 grafik & laporan tersimpan di: {args.reports_dir}")


if __name__ == "__main__":
    matplotlib.use("Agg")
    main()
