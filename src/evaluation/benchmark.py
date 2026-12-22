import pandas as pd

from src.backtest.engine import BacktestEngine
from src.evaluation.metrics import performance_summary
from src.strategies.base import BaseStrategy


def run_strategy_comparison(
    returns: pd.DataFrame,
    strategies: list[BaseStrategy],
    rebalance_frequency: str = "ME",
    transaction_cost: float = 0.0005,
    risk_free_rate: float = 0.0,
    initial_capital: float = 1_000_000.0,
    evaluation_start_date: str | pd.Timestamp | None = None,
    lookback_window: int | None = None,
) -> tuple[pd.DataFrame, dict[str, dict[str, object]]]:
    """Backtest multiple strategies under the same assumptions."""
    if not strategies:
        raise ValueError("At least one strategy is required.")

    all_results: dict[str, dict[str, object]] = {}
    summaries: list[pd.Series] = []

    for strategy in strategies:
        engine = BacktestEngine(
            returns=returns,
            strategy=strategy,
            rebalance_frequency=rebalance_frequency,
            initial_capital=initial_capital,
            transaction_cost=transaction_cost,
            evaluation_start_date=evaluation_start_date,
            lookback_window=lookback_window,
        )
        result = engine.run()
        strategy_name = str(result["strategy_name"])
        all_results[strategy_name] = result
        summaries.append(performance_summary(result, risk_free_rate=risk_free_rate))

    summary_table = pd.DataFrame(summaries)
    return summary_table, all_results
