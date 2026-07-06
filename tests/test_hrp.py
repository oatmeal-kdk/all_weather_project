import numpy as np
import pandas as pd
import pytest

from src.strategies.hrp import HRPStrategy


def _sample_returns(periods: int = 100) -> pd.DataFrame:
    dates = pd.bdate_range("2021-01-01", periods=periods)
    x = np.linspace(0.0, 8.0, periods)
    data = np.column_stack(
        [
            0.001 + 0.010 * np.sin(x),
            0.001 + 0.020 * np.cos(x * 0.7),
            0.0005 + 0.006 * np.sin(x * 1.3 + 0.4),
            0.0002 + 0.015 * np.cos(x * 1.7),
        ]
    )
    return pd.DataFrame(data, index=dates, columns=["A", "B", "C", "D"])


def test_hrp_weights_sum_and_are_long_only() -> None:
    returns = _sample_returns()
    strategy = HRPStrategy(lookback_window=40)

    weights = strategy.generate_weights(returns.index[-1], returns)

    assert list(weights.index) == list(returns.columns)
    assert np.isclose(weights.sum(), 1.0)
    assert np.isfinite(weights).all()
    assert (weights >= 0.0).all()


def test_hrp_normal_data_can_produce_non_equal_weights() -> None:
    returns = _sample_returns()
    strategy = HRPStrategy(lookback_window=40)

    weights = strategy.generate_weights(returns.index[-1], returns)

    assert not np.allclose(weights.to_numpy(), np.full(4, 0.25))


def test_hrp_fallback_for_insufficient_data_warns() -> None:
    returns = _sample_returns(periods=1)
    strategy = HRPStrategy(lookback_window=40)

    with pytest.warns(RuntimeWarning, match="not enough valid return observations"):
        weights = strategy.generate_weights(returns.index[-1], returns)

    assert np.isclose(weights.sum(), 1.0)
    assert np.allclose(weights.to_numpy(), np.full(4, 0.25))


def test_hrp_invalid_linkage_method_does_not_fallback() -> None:
    with pytest.raises(ValueError, match="Unsupported linkage_method"):
        HRPStrategy(linkage_method="not_a_method")
