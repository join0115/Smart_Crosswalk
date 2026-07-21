# detector.py - 횡단보도 탐지 + 객체 탐지/추적 전담

import os
import sys
from ultralytics import YOLO
import config


def _load_model(path, label):
    if not os.path.exists(path):
        print(f"[ERROR] {label} 모델 파일을 찾을 수 없습니다: {path}")
        print("        경로에 모델 파일(.pt)이 있는지 확인해주세요. (README 참고)")
        sys.exit(1)
    try:
        return YOLO(path)
    except Exception as e:
        print(f"[ERROR] {label} 모델 로딩 중 오류가 발생했습니다: {path}")
        print(f"        {e}")
        sys.exit(1)


crosswalk_model = _load_model(config.MODEL_CROSSWALK, "횡단보도 탐지")
object_model    = _load_model(config.MODEL_OBJECT, "객체 탐지")

# =====================================================
# 횡단보도 탐지 (최초 1회)
# =====================================================

def detect_crosswalk(frame):
    frame_h, frame_w = frame.shape[:2]

    results = crosswalk_model(frame, conf=config.CONF_CROSSWALK, verbose=False)[0]

    best_box, best_conf = None, 0
    for box in results.boxes:
        conf = float(box.conf[0])
        if conf > best_conf:
            best_conf = conf
            best_box  = box

    if best_box is None:
        return None

    x1, y1, x2, y2 = map(int, best_box.xyxy[0].tolist())

    padding = int(frame_w * 0.02)
    x1 = max(0,       x1 - padding)
    y1 = max(0,       y1 - padding)
    x2 = min(frame_w, x2 + padding)
    y2 = min(frame_h, y2 + padding)

    return (x1, y1, x2, y2)

# =====================================================
# 객체 탐지 + ByteTrack (매 프레임)
# =====================================================

def detect_objects(frame):
    results = object_model.track(
        frame,
        persist=True,
        tracker="bytetrack.yaml",
        classes=list(config.TARGET_CLASSES.keys()),
        conf=config.CONF_OBJECT,
        iou=config.IOU_OBJECT,
        imgsz=config.IMGSZ,
        verbose=False,
    )[0]

    return results
