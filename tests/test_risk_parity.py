import numpy as np
import pandas as pd
import pytest

from src.strategies.risk_parity import RiskParityStrategy


def _sample_returns(periods: int = 80) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    dates = pd.bdate_range("2021-01-01", periods=periods)
    data = rng.normal(
        loc=[0.0003, 0.0002, 0.0001, 0.0004],
        scale=[0.010, 0.014, 0.006, 0.020],
        size=(periods, 4),
    )
    return pd.DataFrame(data, index=dates, columns=["A", "B", "C", "D"])


def test_risk_parity_weights_sum_long_only_and_respect_bounds() -> None:
    returns = _sample_returns()
    strategy = RiskParityStrategy(lookback_window=20, min_weight=0.10, max_weight=0.40)

    weights = strategy.generate_weights(returns.index[-1], returns)

    assert list(weights.index) == list(returns.columns)
    assert np.isclose(weights.sum(), 1.0)
    assert np.isfinite(weights).all()
    assert (weights >= 0.10 - 1e-8).all()
    assert (weights <= 0.40 + 1e-8).all()


def test_risk_parity_fallback_for_insufficient_data() -> None:
    returns = _sample_returns(periods=1)
    strategy = RiskParityStrategy(lookback_window=20)

    weights = strategy.generate_weights(returns.index[-1], returns)

    assert np.isclose(weights.sum(), 1.0)
    assert (weights >= 0.0).all()
    assert np.allclose(weights.to_numpy(), np.full(4, 0.25))


def test_risk_parity_infeasible_bounds_raise_clear_error() -> None:
    returns = _sample_returns()
    strategy = RiskParityStrategy(lookback_window=20, min_weight=0.30, max_weight=0.50)

    with pytest.raises(ValueError, match="Infeasible bounds"):
        strategy.generate_weights(returns.index[-1], returns)


def test_inverse_volatility_fallback_respects_bounds() -> None:
    returns = _sample_returns()
    strategy = RiskParityStrategy(lookback_window=20, min_weight=0.05, max_weight=0.35)

    weights = strategy._inverse_volatility_weights(returns)

    assert np.isclose(weights.sum(), 1.0)
    assert (weights >= 0.05 - 1e-8).all()
    assert (weights <= 0.35 + 1e-8).all()
