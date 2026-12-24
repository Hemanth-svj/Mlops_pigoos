"""Visual, spatial, and temporal optical-flow feature extraction for mobile & pen RGB media."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

BEHAVIOR_CLASSES_7 = [
    "walking",
    "running",
    "eating",
    "drinking",
    "lying awake",
    "sleeping",
    "exploring",
]

STANDARD_WIDTH = 640
STANDARD_HEIGHT = 480


def normalize_frame(frame_bgr: np.ndarray, target_max_side: int = 640) -> tuple[np.ndarray, float]:
    """Resize preserving aspect ratio so longest edge <= target_max_side without shape distortion."""
    h, w = frame_bgr.shape[:2]
    max_dim = max(h, w)
    if max_dim <= target_max_side:
        return frame_bgr.copy(), 1.0
    scale = target_max_side / float(max_dim)
    new_w = max(64, int(round(w * scale)))
    new_h = max(64, int(round(h * scale)))
    resized = cv2.resize(frame_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return resized, scale


def assess_lighting_quality(frame_bgr: np.ndarray) -> dict[str, Any]:
    """Measure frame brightness and blurriness to warn users on dark or blurry mobile uploads."""
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    mean_luma = float(gray.mean())
    lap_var = float(cv2.Laplacian(gray, cv2.CV_32F).var())
    warnings: list[str] = []
    quality = "good"
    if mean_luma < 50.0:
        quality = "low_light"
        warnings.append(
            f"Low ambient lighting detected (mean brightness {mean_luma:.1f}/255); pig detection recall may drop."
        )
    elif mean_luma > 225.0:
        quality = "overexposed"
        warnings.append(
            f"High glare / overexposure detected (mean brightness {mean_luma:.1f}/255)."
        )
    if lap_var < 35.0:
        quality = "blurry" if quality == "good" else f"{quality}_blurry"
        warnings.append(
            f"Motion blur or soft focus detected (sharpness score {lap_var:.1f}); hold mobile camera steady."
        )
    return {
        "mean_brightness": round(mean_luma, 1),
        "sharpness_score": round(lap_var, 1),
        "lighting_quality": quality,
        "warnings": warnings,
    }


def compute_fast_hog(gray_64: np.ndarray, bins: int = 8) -> np.ndarray:
    """Compute 4x4 cell Sobel gradient orientation histogram (128 dims) over a 64x64 grayscale ROI."""
    gx = cv2.Sobel(gray_64, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray_64, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)
    ang = (np.arctan2(gy, gx) + np.pi) * (bins / (2.0 * np.pi))
    bin_idx = np.clip(ang.astype(np.int32), 0, bins - 1)
    feats = np.zeros((4, 4, bins), dtype=np.float32)
    for r in range(4):
        for c in range(4):
            m_cell = mag[r * 16 : (r + 1) * 16, c * 16 : (c + 1) * 16].ravel()
            b_cell = bin_idx[r * 16 : (r + 1) * 16, c * 16 : (c + 1) * 16].ravel()
            feats[r, c] = np.bincount(b_cell, weights=m_cell, minlength=bins)
    flat = feats.ravel()
    norm = float(np.linalg.norm(flat)) + 1e-6
    return flat / norm


def extract_detector_features(
    img_bgr: np.ndarray,
    img_lab: np.ndarray,
    img_hsv: np.ndarray,
    box: tuple[int, int, int, int],
    img_w: int,
    img_h: int,
) -> np.ndarray:
    """Extract 196-dim scale/lighting-robust features for pig vs background classification."""
    x1, y1, x2, y2 = box
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(img_w, x2), min(img_h, y2)
    bw = max(1, x2 - x1)
    bh = max(1, y2 - y1)

    crop_bgr = cv2.resize(img_bgr[y1:y2, x1:x2], (64, 64), interpolation=cv2.INTER_AREA)
    crop_lab = cv2.resize(img_lab[y1:y2, x1:x2], (64, 64), interpolation=cv2.INTER_AREA)
    crop_hsv = cv2.resize(img_hsv[y1:y2, x1:x2], (64, 64), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)

    hog_feat = compute_fast_hog(gray)  # 128

    lab_f = crop_lab.astype(np.float32) / 255.0
    hsv_f = crop_hsv.astype(np.float32) / 255.0

    grid_lab = lab_f.reshape(4, 16, 4, 16, 3).mean(axis=(1, 3)).ravel()  # 48
    center_lab = lab_f[16:48, 16:48].mean(axis=(0, 1))  # 3
    center_std = lab_f[16:48, 16:48].std(axis=(0, 1))   # 3
    all_lab = lab_f.mean(axis=(0, 1))
    border_diff = center_lab - all_lab                  # 3

    hsv_mean = hsv_f.mean(axis=(0, 1))                  # 3
    hsv_std = hsv_f.std(axis=(0, 1))                    # 3

    # Center-vs-perimeter brightness ratio + edge stats + normalized box geometry
    border_ring_l = (all_lab[0] * 4.0 - center_lab[0]) / 3.0
    luma_ratio = float(center_lab[0] / (border_ring_l + 0.05))
    edges = cv2.Laplacian(gray, cv2.CV_32F)
    geom_stats = np.array(
        [
            float(edges.std()) / 255.0,
            luma_ratio,
            float(bw) / max(1, img_w),
            float(bh) / max(1, img_h),
            float(bw) / float(bh),
        ],
        dtype=np.float32,
    )  # 5

    return np.concatenate(
        [hog_feat, grid_lab, center_lab, center_std, border_diff, hsv_mean, hsv_std, geom_stats]
    ).astype(np.float32)


def extract_behavior_features(
    img_bgr: np.ndarray,
    img_lab: np.ndarray,
    box: tuple[int, int, int, int],
    img_w: int,
    img_h: int,
    *,
    motion_mag: float = 0.0,
    centroid_speed_norm: float = 0.0,
    border_motion_ratio: float = 0.0,
) -> np.ndarray:
    """Extract 190-dim spatial posture + normalized pen context + temporal motion vector."""
    x1, y1, x2, y2 = box
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(img_w, x2), min(img_h, y2)
    bw = max(1, x2 - x1)
    bh = max(1, y2 - y1)

    crop_bgr = cv2.resize(img_bgr[y1:y2, x1:x2], (64, 64), interpolation=cv2.INTER_AREA)
    crop_lab = cv2.resize(img_lab[y1:y2, x1:x2], (64, 64), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)

    hog_feat = compute_fast_hog(gray)  # 128
    lab_f = crop_lab.astype(np.float32) / 255.0
    grid_lab = lab_f.reshape(4, 16, 4, 16, 3).mean(axis=(1, 3)).ravel()  # 48

    # Normalized pen position & box shape (eating troughs / drinkers often sit near pen edges)
    cx_norm = ((x1 + x2) / 2.0) / max(1, img_w)
    cy_norm = ((y1 + y2) / 2.0) / max(1, img_h)
    edge_dist_y = min(cy_norm, 1.0 - cy_norm)
    edge_dist_x = min(cx_norm, 1.0 - cx_norm)
    area_norm = (bw * bh) / float(max(1, img_w * img_h))
    aspect = bw / float(bh)

    # Quadrant brightness symmetry (curled sleeping vs elongated posture)
    top_l = float(lab_f[:32, :, 0].mean())
    bot_l = float(lab_f[32:, :, 0].mean())
    left_l = float(lab_f[:, :32, 0].mean())
    right_l = float(lab_f[:, 32:, 0].mean())

    spatial_temporal = np.array(
        [
            cx_norm,
            cy_norm,
            edge_dist_x,
            edge_dist_y,
            bw / float(max(1, img_w)),
            bh / float(max(1, img_h)),
            area_norm,
            aspect,
            top_l - bot_l,
            left_l - right_l,
            float(lab_f[16:48, 16:48, 0].std()),
            float(motion_mag),
            float(centroid_speed_norm),
            float(border_motion_ratio),
        ],
        dtype=np.float32,
    )  # 14

    return np.concatenate([hog_feat, grid_lab, spatial_temporal]).astype(np.float32)


def generate_pig_proposals(img_bgr: np.ndarray, img_lab: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Generate multi-scale region proposals combining adaptive blob segmentation and sliding windows."""
    h, w = img_bgr.shape[:2]
    proposals: set[tuple[int, int, int, int]] = set()

    L = img_lab[:, :, 0]
    blur = cv2.GaussianBlur(L, (5, 5), 0)
    _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    p65 = float(np.percentile(blur, 65))
    _, top = cv2.threshold(blur, p65, 255, cv2.THRESH_BINARY)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    for mask in (otsu, top):
        clean = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        num, _labels, stats, _ = cv2.connectedComponentsWithStats(clean)
        for i in range(1, num):
            x, y, bw, bh, area = stats[i]
            if 24 <= bw <= w * 0.85 and 24 <= bh <= h * 0.85 and area >= 650:
                proposals.add((int(x), int(y), int(x + bw), int(y + bh)))
                if bw > int(w * 0.22):
                    mid = x + bw // 2
                    proposals.add((int(x), int(y), int(mid + 12), int(y + bh)))
                    proposals.add((int(max(0, mid - 12)), int(y), int(x + bw), int(y + bh)))
                if bh > int(h * 0.28):
                    mid = y + bh // 2
                    proposals.add((int(x), int(y), int(x + bw), int(mid + 12)))
                    proposals.add((int(x), int(max(0, mid - 12)), int(x + bw), int(y + bh)))

    # Scale relative to image size so both 640x480 pen frames and close-up mobile shots get proposals
    min_dim = min(w, h)
    base_scales = [
        (int(min_dim * 0.14), int(min_dim * 0.20)),
        (int(min_dim * 0.20), int(min_dim * 0.14)),
        (int(min_dim * 0.20), int(min_dim * 0.27)),
        (int(min_dim * 0.27), int(min_dim * 0.20)),
        (int(min_dim * 0.15), int(min_dim * 0.15)),
        (int(min_dim * 0.30), int(min_dim * 0.30)),
        (int(min_dim * 0.45), int(min_dim * 0.34)),
        (int(min_dim * 0.34), int(min_dim * 0.45)),
    ]
    for win_w, win_h in base_scales:
        if win_w >= w or win_h >= h or win_w < 24 or win_h < 24:
            continue
        sx = max(24, int(win_w * 0.45))
        sy = max(24, int(win_h * 0.45))
        for y in range(0, max(1, h - win_h + 1), sy):
            for x in range(0, max(1, w - win_w + 1), sx):
                proposals.add((x, y, min(w, x + win_w), min(h, y + win_h)))

    return list(proposals)


def compute_iou_array(box: tuple[int, int, int, int], gt_boxes: np.ndarray) -> np.ndarray:
    if len(gt_boxes) == 0:
        return np.zeros(0, dtype=np.float32)
    x1 = np.maximum(box[0], gt_boxes[:, 0])
    y1 = np.maximum(box[1], gt_boxes[:, 1])
    x2 = np.minimum(box[2], gt_boxes[:, 2])
    y2 = np.minimum(box[3], gt_boxes[:, 3])
    inter = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
    area_a = max(1, (box[2] - box[0]) * (box[3] - box[1]))
    area_b = np.maximum(1.0, (gt_boxes[:, 2] - gt_boxes[:, 0]) * (gt_boxes[:, 3] - gt_boxes[:, 1]))
    return inter / (area_a + area_b - inter)


@dataclass
class TrackState:
    track_id: int
    last_box: tuple[int, int, int, int]
    centroid: tuple[float, float]
    missed: int = 0
