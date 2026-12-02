import pytest

import config
import speed_tracker as st

CROSSWALK = (0, 0, 100, 100)
FPS = 30.0


@pytest.mark.parametrize("point, expected", [
    ((50, 50), 0.0),     # 안
    ((150, 50), 50.0),   # 오른쪽
    ((103, 104), 5.0),   # 대각선 (3-4-5)
])
def test_dist_to_roi(point, expected):
    assert st.dist_to_roi(*point, CROSSWALK) == pytest.approx(expected)


def drive(track_id, points, crosswalk=None):
    info = None
    for i, (x, y) in enumerate(points):
        info = st.update(track_id, x, y, FPS, i, crosswalk_roi=crosswalk)
    return info


def test_first_frame_has_no_speed():
    info = st.update(1, 0, 0, FPS, 0)
    assert info["cur_speed_kmh"] == 0
    assert info["is_moving"] is False


def test_constant_speed_conversion_to_kmh():
    info = drive(1, [(0, 500 - 10 * i) for i in range(12)])
    # 10px/frame × 30fps = 300px/s → × 0.025 m/px × 3.6 = 27 km/h
    assert info["cur_speed_kmh"] == pytest.approx(300 * config.PIXEL_TO_METER * 3.6)
    assert info["is_moving"] is True
    assert info["is_decelerating"] is False


def test_decelerating_vehicle_detected():
    y, points = 1000, []
    for step in range(30, 6, -2):   # 이동량이 매 프레임 2px 씩 줄어듦
        y -= step
        points.append((0, y))
    assert drive(1, points)["is_decelerating"] is True


def test_approach_unknown_until_enough_history():
    info = drive(1, [(50, 600 - 20 * i) for i in range(config.APPROACH_HISTORY_LEN - 1)], CROSSWALK)
    assert info["is_approaching"] is None


def test_approaching_vehicle():
    info = drive(1, [(50, 600 - 20 * i) for i in range(8)], CROSSWALK)
    assert info["is_approaching"] is True


def test_leaving_vehicle():
    info = drive(1, [(50, 200 + 20 * i) for i in range(8)], CROSSWALK)
    assert info["is_approaching"] is False


def test_clear_resets_history():
    drive(1, [(0, i * 10) for i in range(5)])
    st.clear(1)
    assert st._vehicle_history[1]["centers"] == []
    assert 1 not in st._last_seen


def test_cleanup_removes_stale_tracks_only():
    st.update(1, 0, 0, FPS, current_frame=0)
    st.update(2, 0, 0, FPS, current_frame=100)
    st.cleanup(current_frame=config.HISTORY_MAX_AGE + 10)
    assert 1 not in st._last_seen
    assert 2 in st._last_seen
