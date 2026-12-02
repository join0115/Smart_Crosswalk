import pytest

import config
from roi_manager import build_waiting_roi, is_inside_roi

ROI = (100, 100, 300, 300)


@pytest.mark.parametrize("box, inside", [
    ((150, 150, 250, 250), True),    # 완전히 안
    ((150, 50, 250, 200), True),     # 머리는 밖, 발(하단 중심)은 안
    ((150, 200, 250, 350), False),   # 머리는 안, 발은 밖 → 탑뷰 기준 밖
    ((250, 150, 350, 300), True),    # 하단 중심 (300, 300) 이 경계 위 → 포함
    ((0, 0, 50, 50), False),
])
def test_is_inside_roi_uses_bottom_center(box, inside):
    assert is_inside_roi(*box, ROI) is inside


def test_waiting_roi_is_above_crosswalk():
    assert build_waiting_roi((10, 100, 200, 300)) == (10, 100 - config.WAITING_ROI_HEIGHT, 200, 100)


def test_waiting_roi_clamped_to_frame_top():
    assert build_waiting_roi((10, 30, 200, 300)) == (10, 0, 200, 30)
