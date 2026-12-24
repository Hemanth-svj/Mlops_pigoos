"""Stage 14 Computer Vision tests: image/video uploads, multi-pig counts, poor lighting, invalid uploads, and model evaluation."""

from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEST_IMAGES_DIR = PROJECT_ROOT / "datasets" / "splits" / "test" / "pig_behavior_detection" / "images"
TEST_CLIP_PATH = PROJECT_ROOT / "datasets" / "raw" / "pig_behavior" / "ufmg_pig_behavior" / "clips" / "v15_clip_0020.mkv"


def test_vision_status_image_video_poor_lighting_and_invalid_uploads(client_and_db, tmp_path) -> None:
    client: TestClient
    client, _ = client_and_db
    tokens = _bootstrap_users(client)

    mgr_hdr = _auth_header(tokens["farm_manager"])
    staff_hdr = _auth_header(tokens["staff"])

    # 1. Unauthenticated access rejected
    assert client.get("/api/v1/vision/status").status_code == 401
    assert client.get("/api/v1/vision/analyses").status_code == 401

    # 2. Verify saved CV weights & metrics load cleanly without startup retraining
    st_resp = client.get("/api/v1/vision/status", headers=staff_hdr)
    assert st_resp.status_code == 200
    st = st_resp.json()
    assert st["detector_loaded"] is True
    assert st["behavior_loaded"] is True
    assert len(st["supported_behavior_classes"]) == 7
    assert any("cannot measure core body temperature" in w.lower() for w in st["safety_warnings"])
    assert st["behavior_evaluation"]["test_metrics"]["xgboost"]["accuracy"] > 0.45

    # 3. Unsupported file type & empty/corrupt upload validation
    bad_ext = client.post(
        "/api/v1/vision/analyze-image",
        headers=staff_hdr,
        files={"file": ("notes.txt", b"not an image", "text/plain")},
    )
    assert bad_ext.status_code == 422

    empty_img = client.post(
        "/api/v1/vision/analyze-image",
        headers=staff_hdr,
        files={"file": ("empty.jpg", b"", "image/jpeg")},
    )
    assert empty_img.status_code == 422

    corrupt_img = client.post(
        "/api/v1/vision/analyze-image",
        headers=staff_hdr,
        files={"file": ("corrupt.jpg", b"not-valid-jpeg-bytes", "image/jpeg")},
    )
    assert corrupt_img.status_code == 422

    bad_vid = client.post(
        "/api/v1/vision/analyze-video",
        headers=staff_hdr,
        files={"file": ("script.exe", b"MZ", "application/octet-stream")},
    )
    assert bad_vid.status_code == 422

    bad_conf = client.post(
        "/api/v1/vision/analyze-image",
        headers=staff_hdr,
        data={"confidence_threshold": "1.5"},
        files={"file": ("test.jpg", b"1234", "image/jpeg")},
    )
    assert bad_conf.status_code == 422

    # 4. Analyze unseen multi-pig test image from UFMG session v15
    test_imgs = sorted(TEST_IMAGES_DIR.glob("*.jpg"))
    assert len(test_imgs) > 0, "Expected UFMG unseen test keyframes from Stage 10."
    sample_img = test_imgs[0]

    img_resp = client.post(
        "/api/v1/vision/analyze-image",
        headers=staff_hdr,
        files={"file": (sample_img.name, sample_img.read_bytes(), "image/jpeg")},
    )
    assert img_resp.status_code == 201
    img_data = img_resp.json()
    img_id = img_data["id"]
    assert img_data["status"] == "completed"
    assert img_data["detected_pig_count"] >= 1
    assert img_data["approx_weight_estimate_kg"] is None
    assert len(img_data["behaviour_summary"]["detections"]) == img_data["detected_pig_count"]
    assert img_data["has_annotated_output"] is True
    assert any("cannot measure core body temperature" in w.lower() for w in img_data["warnings"])

    # Verify original & annotated media bytes are downloadable with auth
    assert client.get(f"/api/v1/vision/media/{img_id}/original", headers=staff_hdr).status_code == 200
    assert client.get(f"/api/v1/vision/media/{img_id}/annotated", headers=staff_hdr).status_code == 200

    # 5. Simulate poor lighting & slightly blurry rotated camera angle -> triggers lighting warning cleanly
    bgr = cv2.imread(str(sample_img))
    dark_rot = cv2.rotate((bgr.astype(np.float32) * 0.18).astype(np.uint8), cv2.ROTATE_90_CLOCKWISE)
    dark_rot = cv2.GaussianBlur(dark_rot, (9, 9), 2.5)
    ok, dark_buf = cv2.imencode(".jpg", dark_rot)
    assert ok
    dark_resp = client.post(
        "/api/v1/vision/analyze-image",
        headers=staff_hdr,
        files={"file": ("dark_angled_phone.jpg", dark_buf.tobytes(), "image/jpeg")},
    )
    assert dark_resp.status_code == 201
    dark_data = dark_resp.json()
    assert "low_light" in dark_data["behaviour_summary"]["lighting"]["lighting_quality"]
    assert len(dark_data["behaviour_summary"]["lighting"]["warnings"]) >= 1

    # 6. Video upload -> non-blocking 202 queued + background completion + annotated MP4 & preview
    assert TEST_CLIP_PATH.exists()
    vid_resp = client.post(
        "/api/v1/vision/analyze-video",
        headers=mgr_hdr,
        files={"file": (TEST_CLIP_PATH.name, TEST_CLIP_PATH.read_bytes(), "video/x-matroska")},
    )
    assert vid_resp.status_code == 202
    vid_id = vid_resp.json()["id"]

    final_vid = None
    for _ in range(30):
        poll = client.get(f"/api/v1/vision/analyses/{vid_id}", headers=mgr_hdr)
        assert poll.status_code == 200
        if poll.json()["status"] != "processing":
            final_vid = poll.json()
            break
        time.sleep(0.5)

    assert final_vid is not None and final_vid["status"] == "completed"
    assert final_vid["behaviour_summary"]["temporal_context"] is True
    assert final_vid["behaviour_summary"]["unique_tracks_assigned"] >= 1
    assert final_vid["has_annotated_output"] is True
    assert final_vid["has_preview_image"] is True
    assert client.get(f"/api/v1/vision/media/{vid_id}/preview", headers=mgr_hdr).status_code == 200

    # 7. Cleanup & delete RBAC check (staff cannot delete manager's analysis -> 403)
    assert client.delete(f"/api/v1/vision/analyses/{vid_id}", headers=staff_hdr).status_code == 403
    assert client.delete(f"/api/v1/vision/analyses/{img_id}", headers=staff_hdr).status_code == 200
    assert client.delete(f"/api/v1/vision/analyses/{dark_data['id']}", headers=staff_hdr).status_code == 200
    assert client.delete(f"/api/v1/vision/analyses/{vid_id}", headers=mgr_hdr).status_code == 200
