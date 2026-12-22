import numpy as np
import pandas as pd

from src.backtest.engine import BacktestEngine
from src.evaluation.metrics import cumulative_return, max_drawdown, performance_summary
from src.strategies.base import BaseStrategy
from src.strategies.fixed_weight import FixedWeightStrategy


def test_equity_curve_starts_at_initial_capital_and_includes_first_return() -> None:
    returns = pd.DataFrame(
        {"SPY": [0.10, -0.05]},
        index=pd.to_datetime(["2021-01-04", "2021-01-05"]),
    )
    strategy = FixedWeightStrategy({"SPY": 1.0}, name="SPY")

    result = BacktestEngine(returns=returns, strategy=strategy, initial_capital=100.0).run()
    equity_curve = result["equity_curve"]

    assert equity_curve.iloc[0] == 100.0
    assert np.isclose(equity_curve.iloc[-1], 104.5)
    assert np.isclose(cumulative_return(equity_curve), 0.045)


def test_performance_summary_uses_initial_equity_baseline() -> None:
    returns = pd.DataFrame(
        {"SPY": [0.10, -0.05]},
        index=pd.to_datetime(["2021-01-04", "2021-01-05"]),
    )
    strategy = FixedWeightStrategy({"SPY": 1.0}, name="SPY")

    result = BacktestEngine(returns=returns, strategy=strategy, initial_capital=100.0).run()
    summary = performance_summary(result)

    assert np.isclose(summary["Cumulative Return"], 0.045)
    assert np.isclose(summary["MDD"], -0.05)
    assert np.isclose(max_drawdown(result["equity_curve"]), -0.05)


def test_evaluation_start_date_excludes_warmup_returns_from_metrics() -> None:
    dates = pd.bdate_range("2021-01-01", periods=5)
    returns = pd.DataFrame({"SPY": [0.50, 0.50, 0.50, 0.10, -0.05]}, index=dates)
    strategy = FixedWeightStrategy({"SPY": 1.0}, name="SPY")

    result = BacktestEngine(
        returns=returns,
        strategy=strategy,
        initial_capital=100.0,
        evaluation_start_date=dates[3],
        lookback_window=3,
    ).run()
    summary = performance_summary(result)

    assert list(result["returns"].index) == list(dates[3:])
    assert np.isclose(summary["Cumulative Return"], 0.045)
    assert result["metadata"]["warmup_days"] == 3
    assert result["metadata"]["evaluation_start_date"] == dates[3].date().isoformat()


class RecordingHistoryStrategy(BaseStrategy):
    def __init__(self) -> None:
        super().__init__(name="Recording", requires_history=True, min_history_window=3)
        self.lookback_window = 3
        self.calls: list[tuple[pd.Timestamp, pd.DatetimeIndex]] = []

    def generate_weights(
        self,
        date: pd.Timestamp,
        historical_returns: pd.DataFrame,
        current_weights: pd.Series | None = None,
    ) -> pd.Series:
        self.calls.append((date, historical_returns.index.copy()))
        return pd.Series({"A": 1.0})


def test_history_window_excludes_rebalance_date_return() -> None:
    dates = pd.bdate_range("2021-01-01", periods=6)
    returns = pd.DataFrame({"A": [0.01, 0.02, 0.03, 0.04, 0.05, 0.06]}, index=dates)
    strategy = RecordingHistoryStrategy()

    BacktestEngine(
        returns=returns,
        strategy=strategy,
        rebalance_frequency="D",
        evaluation_start_date=dates[3],
        lookback_window=3,
    ).run()

    assert strategy.calls[0][0] == dates[3]
    assert list(strategy.calls[0][1]) == list(dates[:3])
    for date, history_index in strategy.calls:
        assert date not in history_index
        assert len(history_index) == 3
