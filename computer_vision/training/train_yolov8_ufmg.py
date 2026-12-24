"""Standard Ultralytics YOLOv8 Fine-Tuning & ONNX Export Pipeline for DS-UFMG-BEH.

Intended for GPU environments (e.g. Google Colab or Linux workstation without Windows WDAC
restrictions on unsigned torch DLLs). Exports computer_vision/weights/pig_detector_yolov8.onnx
which is loaded automatically by computer_vision/inference/analyzer.py via onnxruntime.
"""

from __future__ import annotations

import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_YAML = PROJECT_ROOT / "datasets" / "processed" / "pig_behavior" / "ufmg_data.yaml"
WEIGHTS_OUT = PROJECT_ROOT / "computer_vision" / "weights"


def train_and_export_yolo(epochs: int = 50, imgsz: int = 640, batch: int = 16, base_model: str = "yolov8n.pt") -> Path:
    from ultralytics import YOLO  # Imported lazily so CPU-only WDAC environments remain import-safe

    WEIGHTS_OUT.mkdir(parents=True, exist_ok=True)
    model = YOLO(base_model)
    results = model.train(
        data=str(DATA_YAML),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        project=str(WEIGHTS_OUT / "yolo_runs"),
        name="ufmg_pig_det_beh",
        exist_ok=True,
    )
    best_pt = Path(results.save_dir) / "weights" / "best.pt"
    best_model = YOLO(str(best_pt))
    val_metrics = best_model.val(data=str(DATA_YAML), split="test")
    print("YOLOv8 Unseen Test Metrics:", getattr(val_metrics, "results_dict", {}))

    exported = Path(best_model.export(format="onnx", imgsz=imgsz, simplify=True))
    target_onnx = WEIGHTS_OUT / "pig_detector_yolov8.onnx"
    exported.replace(target_onnx)
    print(f"Exported ONNX detector to: {target_onnx}")
    return target_onnx


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fine-tune YOLOv8 on UFMG dataset and export ONNX.")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--model", type=str, default="yolov8n.pt")
    args = parser.parse_args()
    train_and_export_yolo(epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, base_model=args.model)
