from datetime import time

from app.optimizer.timeutils import minutes_to_str, to_minutes


def test_to_minutes():
    assert to_minutes(time(10, 30)) == 630
    assert to_minutes(time(0, 0)) == 0


from datetime import time

from app.optimizer.timeutils import minutes_to_str, to_minutes


def test_to_minutes():
    assert to_minutes(time(10, 30)) == 630
    assert to_minutes(time(0, 0)) == 0


def test_minutes_to_str():
    assert minutes_to_str(630) == "10:30"
    assert minutes_to_str(65) == "01:05"

