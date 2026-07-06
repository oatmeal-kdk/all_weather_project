import numpy as np
import pandas as pd

from src.backtest.engine import BacktestEngine
from src.evaluation.metrics import cumulative_return, max_drawdown, performance_summary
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
