# speed_tracker.py - 차량 속도/감속/거리/접근방향 전담

import numpy as np
from collections import defaultdict
import config

# =====================================================
# 차량 히스토리
# track_id → {centers, speeds, distances}
# =====================================================

_vehicle_history = defaultdict(lambda: {
    "centers":   [],
    "speeds":    [],
    "distances": [],   # 횡단보도까지 거리 히스토리 (접근/이탈 판단용)
})
_last_seen = {}   # track_id → 마지막으로 탐지된 프레임 번호

# =====================================================
# 히스토리 초기화 (ROI 밖으로 나갔을 때)
# =====================================================

def clear(track_id):
    _vehicle_history[track_id]["centers"].clear()
    _vehicle_history[track_id]["speeds"].clear()
    _vehicle_history[track_id]["distances"].clear()
    _last_seen.pop(track_id, None)

# =====================================================
# 오래된 히스토리 정리
# =====================================================

def cleanup(current_frame):
    """
    HISTORY_MAX_AGE 프레임 이상 미탐지 track_id 히스토리 삭제
    """
    dead = [
        tid for tid, last in _last_seen.items()
        if current_frame - last > config.HISTORY_MAX_AGE
    ]
    for tid in dead:
        _vehicle_history.pop(tid, None)
        _last_seen.pop(tid, None)

# =====================================================
# ROI 까지 최단 거리 계산
# =====================================================

def dist_to_roi(cx, cy, roi):
    """
    점(cx, cy) 에서 roi 까지의 최단 픽셀 거리
    roi 안에 있으면 0 반환
    """
    rx1, ry1, rx2, ry2 = roi
    nearest_x = max(rx1, min(cx, rx2))
    nearest_y = max(ry1, min(cy, ry2))

    return float(np.sqrt((cx - nearest_x) ** 2 + (cy - nearest_y) ** 2))

# =====================================================
# 속도 계산 및 히스토리 업데이트
# =====================================================

def update(track_id, cx, cy, fps, current_frame, crosswalk_roi=None):
    """
    Returns dict:
        cur_speed_kmh   : 현재 속도 (km/h)
        avg_speed_kmh   : 평균 속도 (km/h)
        avg_speed_px_s  : 평균 속도 (px/s)
        is_moving       : 움직임 여부
        is_decelerating : 감속 여부
        is_approaching  : 횡단보도 접근 중 여부 (True/False/None)
        speed_history   : 속도 히스토리
    """
    hist                  = _vehicle_history[track_id]
    _last_seen[track_id]  = current_frame

    # ── 속도 계산 ──
    if len(hist["centers"]) > 0:
        prev_cx, prev_cy = hist["centers"][-1]
        dist_px    = np.sqrt((cx - prev_cx) ** 2 + (cy - prev_cy) ** 2)
        speed_px_s = dist_px * fps
    else:
        speed_px_s = 0.0

    # ── 히스토리 업데이트 ──
    hist["centers"].append((cx, cy))
    hist["speeds"].append(speed_px_s)

    if len(hist["centers"]) > config.SPEED_HISTORY_LEN:
        hist["centers"].pop(0)
    if len(hist["speeds"]) > config.SPEED_HISTORY_LEN:
        hist["speeds"].pop(0)

    speeds         = hist["speeds"]
    avg_speed_px_s = float(np.mean(speeds)) if speeds else 0.0
    cur_speed_kmh  = speed_px_s     * config.PIXEL_TO_METER * 3.6
    avg_speed_kmh  = avg_speed_px_s * config.PIXEL_TO_METER * 3.6

    # ── 움직임 여부 ──
    is_moving = bool(avg_speed_px_s > config.MOVING_THRESHOLD)

    # ── 감속 여부: 속도 히스토리 선형 기울기 ──
    is_decelerating = False
    if len(speeds) >= config.DECEL_MIN_FRAMES:
        x     = np.arange(len(speeds), dtype=float)
        slope = np.polyfit(x, speeds, 1)[0]
        is_decelerating = bool(slope < config.DECEL_SLOPE_THRESHOLD)

    # ── 접근/이탈 판단: 거리 히스토리 기울기 ──
    is_approaching = None   # None = 데이터 부족

    if crosswalk_roi is not None:
        current_dist = dist_to_roi(cx, cy, crosswalk_roi)
        hist["distances"].append(current_dist)

        if len(hist["distances"]) > config.APPROACH_HISTORY_LEN:
            hist["distances"].pop(0)

        if len(hist["distances"]) >= config.APPROACH_HISTORY_LEN:
            x     = np.arange(len(hist["distances"]), dtype=float)
            slope = np.polyfit(x, hist["distances"], 1)[0]
            # 기울기 음수 = 거리 줄어듦 = 접근 중
            is_approaching = bool(slope < -config.APPROACH_SLOPE_THRESHOLD)

    return {
        "cur_speed_kmh":  cur_speed_kmh,
        "avg_speed_kmh":  avg_speed_kmh,
        "avg_speed_px_s": avg_speed_px_s,
        "is_moving":      is_moving,
        "is_decelerating": is_decelerating,
        "is_approaching": is_approaching,
        "speed_history":  list(speeds),
    }
