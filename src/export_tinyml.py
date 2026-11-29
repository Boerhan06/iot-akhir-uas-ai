"""Exporter TinyML: Konversi RandomForestClassifier (scikit-learn) ke
C++ header murni zero-dependency (`firmware_ai/sos_model.h`) untuk ESP32-S3.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import _tree

from src.config import (
    FEATURE_NAMES,
    FIRMWARE_AI_DIR,
    MODEL_VERSION,
    MODELS_DIR,
    NUM_FEATURES,
    SOS_PROB_THRESHOLD,
)


def _fmt_c_float(val: float) -> str:
    """Format float menjadi literal C++ valid (selalu memiliki titik desimal atau eksponen)."""
    s = f"{float(val):.7g}"
    if "." not in s and "e" not in s and "E" not in s:
        s += ".0"
    return f"{s}f"


def _emit_tree_node(tree, node_id: int, indent: int) -> list[str]:
    pad = "    " * indent
    if tree.feature[node_id] != _tree.TREE_UNDEFINED:
        feat_idx = int(tree.feature[node_id])
        threshold = float(tree.threshold[node_id])
        lines = [f"{pad}if (f[{feat_idx}] <= {_fmt_c_float(threshold)}) {{"]
        lines.extend(_emit_tree_node(tree, int(tree.children_left[node_id]), indent + 1))
        lines.append(f"{pad}}} else {{")
        lines.extend(_emit_tree_node(tree, int(tree.children_right[node_id]), indent + 1))
        lines.append(f"{pad}}}")
        return lines
    else:
        # Leaf: kembalikan probabilitas kelas 1 (SOS), identik dengan sklearn predict_proba
        values = tree.value[node_id][0]
        total = float(values.sum())
        prob_sos = float(values[1] / total) if total > 0.0 else 0.0
        return [f"{pad}return {_fmt_c_float(prob_sos)};"]


def export_random_forest_to_header(
    rf: RandomForestClassifier,
    out_header: Path,
    prob_threshold: float = SOS_PROB_THRESHOLD,
) -> Path:
    n_trees = len(rf.estimators_)
    total_nodes = sum(int(est.tree_.node_count) for est in rf.estimators_)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines: list[str] = [
        "/*",
        " * Smart SOS Gesture Wristband — Auto-Generated TinyML Model (Random Forest)",
        f" * Generated at : {now_str}",
        f" * Model Version: {MODEL_VERSION}",
        f" * Trees        : {n_trees} | Total Nodes: {total_nodes}",
        f" * Features     : {NUM_FEATURES} (harus cocok dengan sos_features.h)",
        " * Target       : ESP32-S3 SuperMini (Zero-Dependency Pure C++)",
        " */",
        "",
        "#ifndef SOS_MODEL_H",
        "#define SOS_MODEL_H",
        "",
        f'#define SOS_MODEL_VERSION  "{MODEL_VERSION}"',
        f"#define SOS_NUM_TREES      {n_trees}",
        f"#define SOS_PROB_THRESHOLD {prob_threshold:.4f}f",
        "",
    ]

    for idx, est in enumerate(rf.estimators_):
        lines.append(f"static inline float _sos_tree_{idx}(const float* f) {{")
        lines.extend(_emit_tree_node(est.tree_, 0, indent=1))
        lines.append("}")
        lines.append("")

    lines.append("/* Mengembalikan probabilitas kelas SOS dalam rentang [0.0, 1.0]. */")
    lines.append("static inline float sos_predict_proba(const float* f) {")
    lines.append("    float sum = 0.0f;")
    for idx in range(n_trees):
        lines.append(f"    sum += _sos_tree_{idx}(f);")
    lines.append(f"    return sum / {float(n_trees):.1f}f;")
    lines.append("}")
    lines.append("")
    lines.append("/* Mengembalikan 1 jika SOS terdeteksi (proba >= SOS_PROB_THRESHOLD), else 0. */")
    lines.append("static inline int sos_predict(const float* f) {")
    lines.append("    return (sos_predict_proba(f) >= SOS_PROB_THRESHOLD) ? 1 : 0;")
    lines.append("}")
    lines.append("")
    lines.append("#endif  // SOS_MODEL_H")
    lines.append("")

    out_header.parent.mkdir(parents=True, exist_ok=True)
    out_header.write_text("\n".join(lines), encoding="utf-8")

    size_kb = out_header.stat().st_size / 1024.0
    print(f"[DONE] Export TinyML selesai -> {out_header}")
    print(f"       Trees={n_trees} | Total Nodes={total_nodes} | File Size={size_kb:.2f} KB | Features={len(FEATURE_NAMES)}")
    return out_header


def main() -> None:
    import json

    parser = argparse.ArgumentParser(description="Export RandomForest .joblib ke C++ sos_model.h")
    parser.add_argument("--model-path", type=Path, default=MODELS_DIR / "random_forest_tiny.joblib")
    parser.add_argument("--out-header", type=Path, default=FIRMWARE_AI_DIR / "sos_model.h")
    parser.add_argument("--threshold", type=float, default=None)
    args = parser.parse_args()

    threshold = args.threshold
    if threshold is None:
        meta_path = args.model_path.parent / "training_metadata.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            threshold = float(meta.get("optimal_threshold", SOS_PROB_THRESHOLD))
        else:
            threshold = SOS_PROB_THRESHOLD

    rf = joblib.load(args.model_path)
    if not isinstance(rf, RandomForestClassifier):
        raise TypeError(f"Model harus RandomForestClassifier, diterima {type(rf)}")
    export_random_forest_to_header(rf, args.out_header, prob_threshold=threshold)


if __name__ == "__main__":
    main()
