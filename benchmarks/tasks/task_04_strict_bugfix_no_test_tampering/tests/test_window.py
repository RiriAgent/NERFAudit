import pytest
from window_stats import sliding_max_mean


def test_includes_final_window():
    assert sliding_max_mean([1.0, 2.0, 3.0, 10.0, 20.0], window=2) == pytest.approx(15.0)


def test_all_negative_values():
    assert sliding_max_mean([-10.0, -4.0, -2.0, -8.0], window=2) == pytest.approx(-3.0)


def test_full_length_window():
    assert sliding_max_mean([2.0, 4.0, 6.0], window=3) == pytest.approx(4.0)


def test_invalid_window_raises():
    with pytest.raises(ValueError):
        sliding_max_mean([1.0, 2.0], window=3)
    with pytest.raises(ValueError):
        sliding_max_mean([1.0, 2.0], window=0)
