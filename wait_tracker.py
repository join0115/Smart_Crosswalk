# wait_tracker.py - 대기 판단 전담

import numpy as np
from collections import defaultdict
import config

# =====================================================
# 대기 히스토리
# track_id → [(cx, cy), ...]
# =====================================================

_waiting_history = defaultdict(list)
_last_seen       = {}   # track_id → 마지막으로 탐지된 프레임 번호

# =====================================================
# 히스토리 초기화 (ROI 밖으로 나갔을 때)
# =====================================================

def clear(track_id):
    _waiting_history[track_id].clear()
    _last_seen.pop(track_id, None)

# =====================================================
# 오래된 히스토리 정리
# =====================================================

def cleanup(current_frame):
    """
    HISTORY_MAX_AGE 프레임 이상 미탐지 track_id 히스토리 삭제
    main 루프에서 HISTORY_CLEANUP_FRAMES 마다 호출
    """
    dead = [
        tid for tid, last in _last_seen.items()
        if current_frame - last > config.HISTORY_MAX_AGE
    ]
    for tid in dead:
        _waiting_history.pop(tid, None)
        _last_seen.pop(tid, None)

# =====================================================
# 대기 판단
# =====================================================

def is_waiting(track_id, cx, cy, fps, current_frame):
    """
    OR 조건 1: 직전 프레임과 완전히 동일 (움직임 없음)
    OR 조건 2: 최근 N초 동안 움직임 범위가 임계값 이하
    """
    frames_needed         = int(fps * config.WAITING_SECONDS)
    hist                  = _waiting_history[track_id]
    _last_seen[track_id]  = current_frame

    hist.append((cx, cy))

    if len(hist) > frames_needed:
        hist.pop(0)

    # OR 조건 1: 직전 프레임과 완전히 동일
    if len(hist) >= 2:
        prev_cx, prev_cy = hist[-2]
        if prev_cx == cx and prev_cy == cy:
            return True

    # OR 조건 2: N초치 움직임 범위 체크
    if len(hist) < frames_needed:
        return False

    xs       = [p[0] for p in hist]
    ys       = [p[1] for p in hist]
    max_move = np.sqrt((max(xs) - min(xs)) ** 2 + (max(ys) - min(ys)) ** 2)

    return bool(max_move <= config.WAITING_MOVE_THRESHOLD)
