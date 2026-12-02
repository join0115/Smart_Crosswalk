# 테스트 공통 설정: 프로젝트 루트를 import 경로에 추가하고,
# 모듈 전역 상태(히스토리)를 테스트마다 초기화한다.
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import risk_service   # noqa: E402
import speed_tracker  # noqa: E402
import wait_tracker   # noqa: E402


@pytest.fixture(autouse=True)
def _reset_global_state():
    risk_service.reset()
    speed_tracker._vehicle_history.clear()
    speed_tracker._last_seen.clear()
    wait_tracker._waiting_history.clear()
    wait_tracker._last_seen.clear()
    yield
