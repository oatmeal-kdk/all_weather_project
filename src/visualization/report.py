from pathlib import Path

import pandas as pd

from src.utils.naming import safe_filename


def save_backtest_results(
    summary_table: pd.DataFrame,
    results: dict[str, dict[str, object]],
    output_dir: str | Path = "results",
) -> None:
    """Save performance, daily returns, equity, turnover, and weights to CSV files."""
    output_path = Path(output_dir)
    reports_dir = output_path / "reports"
    daily_dir = output_path / "daily"
    weights_dir = output_path / "weights"

    for directory in (reports_dir, daily_dir, weights_dir):
        directory.mkdir(parents=True, exist_ok=True)

    summary_table.to_csv(output_path / "metrics.csv")
    summary_table.to_csv(reports_dir / "performance_summary.csv")

    equity_curves: dict[str, pd.Series] = {}
    turnovers: dict[str, pd.Series] = {}
    weights_by_strategy: dict[str, pd.DataFrame] = {}

    for strategy_name, result in results.items():
        safe_name = safe_filename(strategy_name)
        returns = result["returns"]
        equity_curve = result["equity_curve"]
        turnover = result["turnover"]
        weights = result["weights"]

        if not all(isinstance(item, pd.Series) for item in (returns, equity_curve, turnover)):
            raise TypeError("returns, equity_curve, and turnover must be pandas Series.")
        if not isinstance(weights, pd.DataFrame):
            raise TypeError("weights must be a pandas DataFrame.")

        equity_curves[strategy_name] = equity_curve.rename(strategy_name)
        turnovers[strategy_name] = turnover.rename(strategy_name)
        weights_by_strategy[strategy_name] = weights

        daily = pd.DataFrame(
            {
                "return": returns,
                "equity_curve": equity_curve,
                "turnover": turnover,
            }
        )
        daily.to_csv(daily_dir / f"{safe_name}_daily.csv")
        weights.to_csv(weights_dir / f"{safe_name}_weights.csv")

    pd.concat(equity_curves, axis=1).to_csv(output_path / "equity_curves.csv")
    pd.concat(turnovers, axis=1).to_csv(output_path / "turnover.csv")
    pd.concat(weights_by_strategy, axis=1).to_csv(output_path / "weights.csv")
