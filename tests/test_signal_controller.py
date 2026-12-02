import pytest

import config
from signal_controller import SIGNAL_LABELS, SignalController


def test_manual_mode_starts_without_signal():
    assert SignalController().current() is None


def test_toggle_cycles_through_states():
    sc = SignalController()
    seen = [sc.toggle() for _ in range(3)]
    assert seen == [config.SIGNAL_PED_GREEN, config.SIGNAL_CAR_GREEN, None]


@pytest.mark.parametrize("frame_idx, expected", [
    (0, config.SIGNAL_PED_GREEN),     # 0초
    (299, config.SIGNAL_PED_GREEN),   # 9.97초
    (300, config.SIGNAL_CAR_GREEN),   # 10초
    (600, config.SIGNAL_PED_GREEN),   # 20초
])
def test_cycle_mode_alternates_by_time(frame_idx, expected):
    sc = SignalController(cycle_sec=10)
    assert sc.current(frame_idx, fps=30.0) == expected


def test_toggle_switches_cycle_mode_to_manual():
    sc = SignalController(cycle_sec=10)
    sc.toggle()
    assert sc.cycle_sec is None
    assert sc.current(300, fps=30.0) == config.SIGNAL_PED_GREEN


def test_invalid_cycle_raises():
    with pytest.raises(ValueError):
        SignalController(cycle_sec=0)


def test_every_state_has_label():
    assert all(state in SIGNAL_LABELS for state in config.SIGNAL_STATES)
