# risk_service.py - 위험도 계산 전담

from collections import deque
import config

# =====================================================
# 위험도 레벨
# =====================================================

RISK_LEVELS = {
    0: "안전",
    1: "주의",
    2: "경고",
    3: "위험",
    4: "매우 위험",
}

RISK_COLORS = {
    0: (0, 200, 0),
    1: (0, 255, 150),
    2: (0, 200, 255),
    3: (0, 100, 255),
    4: (0, 0, 255),
}

# =====================================================
# 점수 스무딩 히스토리
# =====================================================

_score_history = deque(maxlen=config.SCORE_HISTORY_LEN)


def reset():
    """스무딩 히스토리 초기화 (새 영상 시작 시 / 테스트 격리용)"""
    _score_history.clear()

# =====================================================
# 점수 구간 → 레벨
# =====================================================

def score_to_level(score):
    if score <= 10:
        return 0
    elif score <= 25:
        return 1
    elif score <= 40:
        return 2
    elif score <= 55:
        return 3
    else:
        return 4

# =====================================================
# 위험도 계산
# =====================================================

def calculate_risk(
    pedestrian_count,   # 횡단보도 위 사람 수
    waiting_count,      # 대기 중 사람 수
    vehicles_in_roi,    # 차량 목록
    signal=None,        # 신호 상태: None / config.SIGNAL_PED_GREEN / config.SIGNAL_CAR_GREEN
):
    if signal not in config.SIGNAL_STATES:
        raise ValueError(f"알 수 없는 신호 상태: {signal!r}")

    score     = 0
    breakdown = {}

    # =================================================
    # ① 횡단보도 위 사람
    # =================================================

    if pedestrian_count > 0:
        s = config.SCORE_PEDESTRIAN_ON
        score += s
        breakdown["횡단보도 사람"] = s

    # =================================================
    # ② 대기 인원 (1명당 가중)
    # =================================================

    if waiting_count > 0:
        s = waiting_count * config.SCORE_PEDESTRIAN_WAITING
        score += s
        breakdown["대기 인원"] = s

    # =================================================
    # ③ 차량 순회
    # =================================================

    moving_count        = 0
    approach_count      = 0
    vehicle_in_cw_count = 0
    violation_count     = 0   # 보행자 신호 중 위반 의심 차량 수

    for v in vehicles_in_roi:
        si   = v["speed_info"]
        dist = v["dist_to_crosswalk"]

        # 움직임
        if si["is_moving"]:
            moving_count += 1

        # 횡단보도 ROI 진입
        in_crosswalk = dist is not None and dist == 0
        if in_crosswalk:
            vehicle_in_cw_count += 1
            s = config.SCORE_VEHICLE_IN_CW
            score += s
            breakdown[f"ID:{v['track_id']} 횡단보도 진입"] = s

        # 접근 중 (거리 기준 or 방향 기준)
        approaching = False
        if si["is_approaching"] is True:
            approaching = True
        elif si["is_approaching"] is None and dist is not None and dist < config.APPROACH_DIST_THRESHOLD:
            # 데이터 부족할 때는 거리 기준으로 fallback
            approaching = True

        if approaching:
            approach_count += 1

            # 감속 없이 접근
            if not si["is_decelerating"]:
                s = config.SCORE_NO_DECEL
                score += s
                breakdown[f"ID:{v['track_id']} 감속없이 접근"] = s

        # 신호 위반 의심: 보행자 신호인데 (감속 없이 접근) 또는 (횡단보도 안에서 움직임)
        if signal == config.SIGNAL_PED_GREEN:
            rushing = approaching and not si["is_decelerating"]
            moving_in_cw = in_crosswalk and si["is_moving"]
            if rushing or moving_in_cw:
                violation_count += 1
                s = config.SCORE_SIGNAL_VIOLATION
                score += s
                breakdown[f"ID:{v['track_id']} 신호위반 의심"] = s

    if moving_count > 0:
        s = moving_count * config.SCORE_VEHICLE_MOVING
        score += s
        breakdown["차량 움직임"] = s

    if approach_count > 0:
        s = approach_count * config.SCORE_VEHICLE_APPROACH
        score += s
        breakdown["횡단보도 접근"] = s

    if approach_count >= 2:
        s = config.SCORE_MULTI_APPROACH
        score += s
        breakdown["다중 차량 접근"] = s

    # =================================================
    # ④ 신호 체계 — 차량 신호인데 횡단보도에 사람 (무단횡단 의심)
    # =================================================

    if signal == config.SIGNAL_CAR_GREEN and pedestrian_count > 0:
        s = config.SCORE_JAYWALK
        score += s
        breakdown["무단횡단 의심"] = s

    # =================================================
    # ⑤ 감소 조건
    # =================================================

    if pedestrian_count == 0:
        s = config.SCORE_NO_PEDESTRIAN
        score -= s
        breakdown["횡단보도 사람 없음"] = -s

    decel_count = sum(1 for v in vehicles_in_roi if v["speed_info"]["is_decelerating"])
    if decel_count > 0:
        s = decel_count * config.SCORE_DECEL_PER_VEHICLE
        score -= s
        breakdown["차량 감속"] = -s

    stop_count = sum(1 for v in vehicles_in_roi if not v["speed_info"]["is_moving"])
    if stop_count > 0:
        s = stop_count * config.SCORE_STOP_PER_VEHICLE
        score -= s
        breakdown["차량 정지"] = -s

    score = max(score, 0)

    # =================================================
    # 스무딩
    # =================================================

    _score_history.append(score)
    smoothed_score = int(sum(_score_history) / len(_score_history))

    level = score_to_level(smoothed_score)

    return {
        "level":     level,
        "label":     RISK_LEVELS[level],
        "color":     RISK_COLORS[level],
        "score":     smoothed_score,
        "raw_score": score,
        "breakdown": breakdown,
        "signal":    signal,
        "violation_count": violation_count,
    }
