import config
import wait_tracker as wt

FPS = 10.0
FRAMES_NEEDED = int(FPS * config.WAITING_SECONDS)


def test_not_waiting_on_first_frame():
    assert wt.is_waiting(1, 100, 100, FPS, 0) is False


def test_exactly_still_is_waiting_immediately():
    wt.is_waiting(1, 100, 100, FPS, 0)
    assert wt.is_waiting(1, 100, 100, FPS, 1) is True


def test_small_jitter_becomes_waiting_after_n_seconds():
    results = [wt.is_waiting(1, 100 + (i % 2) * 5, 100, FPS, i) for i in range(FRAMES_NEEDED)]
    assert results[FRAMES_NEEDED - 2] is False   # 아직 3초 안 됨
    assert results[-1] is True                   # 3초 동안 5px 안에서만 흔들림


def test_walking_person_is_not_waiting():
    results = [wt.is_waiting(1, 100 + i * 5, 100, FPS, i) for i in range(FRAMES_NEEDED + 5)]
    assert results[-1] is False


def test_cleanup_removes_stale_tracks():
    wt.is_waiting(1, 0, 0, FPS, 0)
    wt.cleanup(config.HISTORY_MAX_AGE + 1)
    assert 1 not in wt._last_seen
