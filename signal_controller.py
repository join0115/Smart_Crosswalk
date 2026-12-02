# signal_controller.py - 가상 신호등 (하드웨어 없이 신호 상태 공급)
#
# 실제 신호등(GPIO/통신) 대신 두 가지 방식으로 신호를 만든다.
#   1) 수동 모드 : 실행 중 s 키를 누를 때마다 None → 보행자 → 차량 → None ... 순환
#   2) 주기 모드 : --signal-cycle N  → N초마다 보행자/차량 신호가 번갈아 바뀜
# 실제 신호등을 붙일 때는 current() 가 하드웨어 값을 돌려주도록 바꾸면 된다.

import config


class SignalController:
    def __init__(self, cycle_sec=None):
        if cycle_sec is not None and cycle_sec <= 0:
            raise ValueError("cycle_sec 는 0보다 커야 합니다")
        self.cycle_sec = cycle_sec
        self._manual_index = 0   # SIGNAL_STATES 인덱스 (0 = None)

    def toggle(self):
        """수동 전환 (s 키). 주기 모드에서는 수동 모드로 바뀐다."""
        self.cycle_sec = None
        self._manual_index = (self._manual_index + 1) % len(config.SIGNAL_STATES)
        return self.current()

    def current(self, frame_idx=0, fps=30.0):
        """현재 프레임의 신호 상태"""
        if self.cycle_sec is None:
            return config.SIGNAL_STATES[self._manual_index]

        elapsed = frame_idx / fps if fps > 0 else 0.0
        phase   = int(elapsed // self.cycle_sec) % 2
        return config.SIGNAL_PED_GREEN if phase == 0 else config.SIGNAL_CAR_GREEN


SIGNAL_LABELS = {
    None:                    "신호 없음",
    config.SIGNAL_PED_GREEN: "보행자 신호",
    config.SIGNAL_CAR_GREEN: "차량 신호",
}
