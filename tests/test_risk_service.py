import pytest

import config
from risk_service import calculate_risk, score_to_level


def vehicle(track_id=1, moving=True, approaching=False, decel=False, dist=300.0):
    return {
        "track_id": track_id,
        "dist_to_crosswalk": dist,
        "speed_info": {
            "is_moving": moving,
            "is_approaching": approaching,
            "is_decelerating": decel,
        },
    }


# ── 점수 → 단계 ──────────────────────────────────────

@pytest.mark.parametrize("score, level", [
    (0, 0), (10, 0), (11, 1), (25, 1), (26, 2), (40, 2), (41, 3), (55, 3), (56, 4), (200, 4),
])
def test_score_to_level_boundaries(score, level):
    assert score_to_level(score) == level


# ── 기본 가산/감산 ────────────────────────────────────

def test_empty_scene_is_safe_and_never_negative():
    r = calculate_risk(0, 0, [])
    assert r["raw_score"] == 0          # -10 이 되지 않고 0 으로 하한 처리
    assert r["level"] == 0
    assert r["label"] == "안전"


def test_pedestrian_on_crosswalk_adds_score():
    r = calculate_risk(1, 0, [])
    assert r["raw_score"] == config.SCORE_PEDESTRIAN_ON
    assert "횡단보도 사람" in r["breakdown"]


def test_waiting_people_scale_per_person():
    r = calculate_risk(1, 3, [])
    assert r["breakdown"]["대기 인원"] == 3 * config.SCORE_PEDESTRIAN_WAITING


def test_approaching_without_decel_is_high_risk():
    r = calculate_risk(1, 0, [vehicle(approaching=True, dist=100)])
    # 사람 10 + 감속없이 접근 15 + 움직임 10 + 접근 10 = 45
    assert r["raw_score"] == 45
    assert r["level"] == 3


def test_decelerating_vehicle_lowers_score():
    r = calculate_risk(1, 0, [vehicle(approaching=True, decel=True, dist=100)])
    # 10 + 10(움직임) + 10(접근) - 5(감속) = 25, 감속없이 접근 가산 없음
    assert r["raw_score"] == 25
    assert "ID:1 감속없이 접근" not in r["breakdown"]


def test_stopped_vehicle_cancels_out():
    r = calculate_risk(1, 0, [vehicle(moving=False)])
    assert r["raw_score"] == config.SCORE_PEDESTRIAN_ON - config.SCORE_STOP_PER_VEHICLE


def test_vehicle_inside_crosswalk():
    r = calculate_risk(1, 0, [vehicle(dist=0)])
    assert r["breakdown"]["ID:1 횡단보도 진입"] == config.SCORE_VEHICLE_IN_CW


def test_multiple_approaching_vehicles_bonus():
    vs = [vehicle(1, approaching=True, dist=100), vehicle(2, approaching=True, dist=120)]
    r = calculate_risk(1, 0, vs)
    assert r["breakdown"]["다중 차량 접근"] == config.SCORE_MULTI_APPROACH
    assert r["level"] == 4


@pytest.mark.parametrize("dist, expected", [(150, True), (250, False)])
def test_distance_fallback_when_direction_unknown(dist, expected):
    """방향 데이터가 부족(None)하면 거리 기준으로 접근 여부를 판단"""
    r = calculate_risk(1, 0, [vehicle(approaching=None, dist=dist)])
    assert ("횡단보도 접근" in r["breakdown"]) is expected


def test_score_is_smoothed_over_recent_frames():
    first = calculate_risk(1, 0, [vehicle(approaching=True, dist=100)])  # 45
    second = calculate_risk(0, 0, [])                                     # 0
    assert first["score"] == 45
    assert second["raw_score"] == 0
    assert second["score"] == (45 + 0) // 2   # 급격한 깜빡임 방지


# ── 신호등 연동 ──────────────────────────────────────

def test_no_signal_keeps_previous_behavior():
    v = [vehicle(approaching=True, dist=100)]
    r = calculate_risk(1, 0, v, signal=None)
    assert r["violation_count"] == 0
    assert not any("신호위반" in k for k in r["breakdown"])


def test_ped_green_rushing_vehicle_is_violation():
    r = calculate_risk(1, 0, [vehicle(approaching=True, dist=100)], signal=config.SIGNAL_PED_GREEN)
    assert r["violation_count"] == 1
    assert r["breakdown"]["ID:1 신호위반 의심"] == config.SCORE_SIGNAL_VIOLATION
    assert r["level"] == 4


def test_ped_green_decelerating_vehicle_is_not_violation():
    v = [vehicle(approaching=True, decel=True, dist=100)]
    r = calculate_risk(1, 0, v, signal=config.SIGNAL_PED_GREEN)
    assert r["violation_count"] == 0


def test_ped_green_vehicle_moving_inside_crosswalk_is_violation():
    v = [vehicle(decel=True, dist=0)]
    r = calculate_risk(1, 0, v, signal=config.SIGNAL_PED_GREEN)
    assert r["violation_count"] == 1


def test_car_green_with_pedestrian_is_jaywalk():
    r = calculate_risk(1, 0, [], signal=config.SIGNAL_CAR_GREEN)
    assert r["breakdown"]["무단횡단 의심"] == config.SCORE_JAYWALK


def test_car_green_waiting_only_is_normal():
    r = calculate_risk(0, 2, [], signal=config.SIGNAL_CAR_GREEN)
    assert "무단횡단 의심" not in r["breakdown"]


def test_signal_is_returned_for_display():
    r = calculate_risk(0, 0, [], signal=config.SIGNAL_CAR_GREEN)
    assert r["signal"] == config.SIGNAL_CAR_GREEN


def test_unknown_signal_raises():
    with pytest.raises(ValueError):
        calculate_risk(0, 0, [], signal="YELLOW")


# ── 회귀 테스트: tracker 실제 출력 → 위험도 ──────────────

def test_real_tracker_output_counts_as_approaching():
    """speed_tracker 가 numpy bool(np.True_)을 돌려주면 `is True` 비교가 항상 실패해
    방향 기반 '접근 중' 점수가 반영되지 않던 버그 재발 방지"""
    import speed_tracker

    crosswalk = (0, 0, 100, 100)
    info = None
    for i in range(8):
        info = speed_tracker.update(7, 50, 900 - 20 * i, 30.0, i, crosswalk_roi=crosswalk)

    v = {"track_id": 7, "speed_info": info, "dist_to_crosswalk": 300.0}  # 거리 fallback(200px) 밖
    r = calculate_risk(1, 0, [v])
    assert "횡단보도 접근" in r["breakdown"]
