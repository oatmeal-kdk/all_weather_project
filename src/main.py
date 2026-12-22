import argparse
import shutil
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from src.data.cache_validation import is_returns_cache_valid
from src.data.price_data import calculate_returns, download_price_data
from src.data.storage import load_returns, save_prices, save_returns
from src.backtest.rebalancing import normalize_rebalance_frequency
from src.evaluation.benchmark import run_strategy_comparison
from src.strategies.base import BaseStrategy
from src.strategies.fixed_weight import FixedWeightStrategy
from src.strategies.hrp import HRPStrategy
from src.strategies.risk_parity import RiskParityStrategy
from src.utils.config_loader import load_config, validate_config
from src.utils.naming import safe_filename
from src.visualization.plots import plot_equity_curves, plot_underwater, plot_weights
from src.visualization.report import save_backtest_results


DEFAULT_CONFIG_PATH = Path("config") / "fixed_all_weather.yaml"
DEFAULT_LOOKBACK_WINDOW = 252


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Run the All Weather portfolio backtest.")
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG_PATH),
        help="Path to a YAML config file. Defaults to config/fixed_all_weather.yaml.",
    )
    return parser.parse_args()


def resolve_project_path(project_root: Path, path: str | Path) -> Path:
    """Resolve relative config paths from the project root."""
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return project_root / candidate


def get_output_dir(project_root: Path, config: dict) -> Path:
    """Return the configured output directory."""
    output_dir = config.get("output_dir", "results")
    return resolve_project_path(project_root, output_dir)


def get_required_lookback_window(config: dict[str, Any]) -> int:
    """Return the common warm-up window required before evaluation starts."""
    lookback_windows: list[int] = []
    for section in ("risk_parity", "hrp"):
        section_config = config.get(section, {})
        if isinstance(section_config, dict) and section_config.get("enabled", False):
            lookback_windows.append(get_strategy_lookback_window(config, section))
    if not lookback_windows and "lookback_window" in config:
        return int(config["lookback_window"])
    return max(lookback_windows, default=0)


def get_strategy_lookback_window(config: dict[str, Any], strategy_key: str) -> int:
    """Resolve one strategy's lookback window from strategy, top-level, then default."""
    strategy_config = config.get(strategy_key, {})
    if isinstance(strategy_config, dict) and "lookback_window" in strategy_config:
        return int(strategy_config["lookback_window"])
    if "lookback_window" in config:
        return int(config["lookback_window"])
    return DEFAULT_LOOKBACK_WINDOW


def resolve_evaluation_start_date(
    returns: pd.DataFrame,
    config: dict[str, Any],
    lookback_window: int,
) -> tuple[pd.Timestamp, int]:
    """Resolve the first evaluated trading day after the warm-up window."""
    if returns.empty:
        raise ValueError("returns must not be empty.")
    if not isinstance(returns.index, pd.DatetimeIndex):
        raise TypeError("returns.index must be a DatetimeIndex.")
    if lookback_window < 0:
        raise ValueError("lookback_window must be non-negative.")

    returns = returns.sort_index()
    if "evaluation_start_date" in config:
        requested_date = pd.Timestamp(config["evaluation_start_date"])
        matching_dates = returns.index[returns.index >= requested_date]
        if matching_dates.empty:
            raise ValueError(
                f"Config key 'evaluation_start_date'={requested_date.date()} is after available return data."
            )
        evaluation_start_date = pd.Timestamp(matching_dates[0])
        warmup_days = int((returns.index < evaluation_start_date).sum())
        if warmup_days < lookback_window:
            raise ValueError(
                "Config key 'evaluation_start_date' does not have enough prior return rows: "
                f"requires {lookback_window}, got {warmup_days}."
            )
        return evaluation_start_date, warmup_days

    if len(returns) <= lookback_window:
        raise ValueError(
            f"Not enough return rows for lookback_window={lookback_window}: "
            f"requires at least {lookback_window + 1}, got {len(returns)}."
        )
    return pd.Timestamp(returns.index[lookback_window]), lookback_window


def build_run_metadata(
    returns: pd.DataFrame,
    config: dict[str, Any],
    evaluation_start_date: pd.Timestamp,
    lookback_window: int,
    warmup_days: int,
) -> dict[str, Any]:
    """Create reproducibility metadata for config_used and sweep summaries."""
    return {
        "data_start_date": returns.index[0].date().isoformat(),
        "evaluation_start_date": evaluation_start_date.date().isoformat(),
        "end_date": config["end_date"],
        "lookback_window": lookback_window,
        "warmup_days": warmup_days,
        "first_rebalance_date": evaluation_start_date.date().isoformat(),
    }


def get_fixed_strategy_weights(config: dict) -> dict[str, float]:
    """Read fixed strategy weights from either the existing or new config key."""
    strategy_config = config["strategy"]
    weights = (
        strategy_config.get("target_weights")
        or strategy_config.get("fixed_weights")
        or config.get("fixed_weights")
    )
    if not isinstance(weights, dict):
        raise ValueError("Config key 'strategy.target_weights' or 'strategy.fixed_weights' is required.")
    return weights


def save_config_used(config_path: Path, output_dir: Path, config: dict[str, Any] | None = None) -> None:
    """Copy the executed config into the result directory for reproducibility."""
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / "config_used.yaml"
    if config is None:
        shutil.copy2(config_path, destination)
        return
    with destination.open("w", encoding="utf-8") as file:
        yaml.safe_dump(config, file, sort_keys=False)


def load_or_download_returns(project_root: Path, config: dict[str, Any]) -> pd.DataFrame:
    """Load returns from a valid cache, or refresh the configured cache."""
    data_config = config["data"]
    prices_path = project_root / data_config["raw_prices_path"]
    returns_path = project_root / data_config["processed_returns_path"]

    cache_valid, cache_reason = is_returns_cache_valid(
        returns_path=returns_path,
        tickers=config["tickers"],
        start_date=config["start_date"],
        end_date=config["end_date"],
    )
    if cache_valid:
        returns = load_returns(returns_path)
        print(f"Loaded returns from {returns_path} shape={returns.shape}")
    else:
        print(f"Return cache invalid: {cache_reason}")
        print("Downloading price data and calculating returns.")
        prices = download_price_data(
            tickers=config["tickers"],
            start_date=config["start_date"],
            end_date=config["end_date"],
        )
        returns = calculate_returns(prices)
        save_prices(prices, prices_path)
        save_returns(returns, returns_path)
        print(f"Saved prices: {prices_path} shape={prices.shape}")
        print(f"Saved returns: {returns_path} shape={returns.shape}")
    return returns


def build_strategies(config: dict[str, Any]) -> list[BaseStrategy]:
    """Build configured strategies for a comparison run."""
    strategy_config = config["strategy"]
    fixed_all_weather = FixedWeightStrategy(
        target_weights=get_fixed_strategy_weights(config),
        name=strategy_config["name"],
    )
    benchmark_strategies = [
        FixedWeightStrategy(
            target_weights=benchmark["target_weights"],
            name=benchmark["name"],
        )
        for benchmark in config.get("benchmarks", [])
    ]
    strategies = [fixed_all_weather, *benchmark_strategies]

    risk_parity_config = config.get("risk_parity", {})
    if risk_parity_config.get("enabled", False):
        strategies.append(
            RiskParityStrategy(
                lookback_window=get_strategy_lookback_window(config, "risk_parity"),
                min_weight=float(risk_parity_config.get("min_weight", 0.0)),
                max_weight=float(risk_parity_config.get("max_weight", 1.0)),
                name=risk_parity_config.get("name", "Risk Parity"),
            )
        )

    hrp_config = config.get("hrp", {})
    if hrp_config.get("enabled", False):
        strategies.append(
            HRPStrategy(
                lookback_window=get_strategy_lookback_window(config, "hrp"),
                linkage_method=hrp_config.get("linkage_method", "single"),
                name=hrp_config.get("name", "HRP"),
            )
        )

    return strategies


def run_backtest_config(
    config: dict[str, Any],
    returns: pd.DataFrame,
    *,
    rebalance_frequency: str,
    output_dir: Path,
    config_path: Path,
    evaluation_start_date: pd.Timestamp,
    lookback_window: int,
    run_metadata: dict[str, Any],
    config_used: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Run one backtest comparison and save the full result bundle."""
    strategies = build_strategies(config)
    summary_table, results = run_strategy_comparison(
        returns=returns,
        strategies=strategies,
        rebalance_frequency=normalize_rebalance_frequency(rebalance_frequency),
        transaction_cost=float(config["transaction_cost"]),
        risk_free_rate=float(config["risk_free_rate"]),
        initial_capital=float(config["initial_capital"]),
        evaluation_start_date=evaluation_start_date,
        lookback_window=lookback_window,
    )

    print(summary_table)
    print("\n=== First Weight Check ===")
    for strategy_name, result in results.items():
        first_weights = result["weights"].iloc[0]
        print(f"\n{strategy_name} first weights:")
        print(first_weights)

    used_config = dict(config if config_used is None else config_used)
    used_config.update(run_metadata)
    used_config["rebalance_frequency"] = rebalance_frequency
    save_backtest_results(summary_table, results, output_dir=output_dir)
    save_config_used(config_path, output_dir, config=used_config)
    print(f"\nSaved results to {output_dir}")

    plots_config = config.get("plots", {})
    figures_dir = output_dir / plots_config.get("output_subdir", "figures")
    if plots_config.get("save_equity_curve", True):
        plot_equity_curves(results, save_path=figures_dir / "cumulative_return.png")
    if plots_config.get("save_underwater", True):
        plot_underwater(results, save_path=figures_dir / "underwater_plot.png")

    plot_weight_strategies = set(plots_config.get("plot_weight_strategies", []))
    for strategy_name, result in results.items():
        if strategy_name not in plot_weight_strategies:
            continue
        plot_weights(
            weights=result["weights"],
            title=f"{strategy_name} Weights",
            save_path=figures_dir / f"{safe_filename(strategy_name)}_weights.png",
        )
    return summary_table


def format_sweep_summary(
    summary_table: pd.DataFrame,
    rebalance_frequency: str,
    evaluation_start_date: pd.Timestamp,
) -> pd.DataFrame:
    """Add sweep dimensions to one run's performance summary."""
    summary = summary_table.copy()
    summary.insert(0, "strategy", summary.index)
    summary.insert(0, "evaluation_start_date", evaluation_start_date.date().isoformat())
    summary.insert(0, "rebalance_frequency", rebalance_frequency)
    return summary.reset_index(drop=True)


def run_rebalance_sweep(
    project_root: Path,
    config_path: Path,
    config: dict[str, Any],
    returns: pd.DataFrame,
    evaluation_start_date: pd.Timestamp,
    lookback_window: int,
    run_metadata: dict[str, Any],
) -> None:
    """Run the configured rebalance frequency sweep."""
    output_dir = get_output_dir(project_root, config)
    summaries: list[pd.DataFrame] = []

    for frequency in config["rebalance_frequencies"]:
        run_output_dir = output_dir / safe_filename(frequency)
        print(f"\n=== Rebalance frequency: {frequency} ===")
        config_used = dict(config)
        config_used["rebalance_frequency"] = frequency
        summary_table = run_backtest_config(
            config=config,
            returns=returns,
            rebalance_frequency=frequency,
            output_dir=run_output_dir,
            config_path=config_path,
            evaluation_start_date=evaluation_start_date,
            lookback_window=lookback_window,
            run_metadata=run_metadata,
            config_used=config_used,
        )
        summaries.append(format_sweep_summary(summary_table, frequency, evaluation_start_date))

    sweep_summary = pd.concat(summaries, axis=0, ignore_index=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    sweep_summary.to_csv(output_dir / "rebalance_sweep_summary.csv", index=False)
    print(f"\nSaved sweep summary to {output_dir / 'rebalance_sweep_summary.csv'}")


def main() -> None:
    """Run the All Weather portfolio and benchmark strategy comparison."""
    args = parse_args()
    project_root = Path(__file__).resolve().parents[1]
    config_path = resolve_project_path(project_root, args.config)
    config = load_config(config_path)
    validate_config(config)

    returns = load_or_download_returns(project_root, config)
    lookback_window = get_required_lookback_window(config)
    evaluation_start_date, warmup_days = resolve_evaluation_start_date(returns, config, lookback_window)
    run_metadata = build_run_metadata(
        returns=returns,
        config=config,
        evaluation_start_date=evaluation_start_date,
        lookback_window=lookback_window,
        warmup_days=warmup_days,
    )
    print(
        "\nEvaluation window: "
        f"data_start_date={run_metadata['data_start_date']}, "
        f"evaluation_start_date={run_metadata['evaluation_start_date']}, "
        f"warmup_days={run_metadata['warmup_days']}, "
        f"end_date={run_metadata['end_date']}"
    )
    if "rebalance_frequencies" in config:
        run_rebalance_sweep(
            project_root,
            config_path,
            config,
            returns,
            evaluation_start_date,
            lookback_window,
            run_metadata,
        )
        return

    run_backtest_config(
        config=config,
        returns=returns,
        rebalance_frequency=config["rebalance_frequency"],
        output_dir=get_output_dir(project_root, config),
        config_path=config_path,
        evaluation_start_date=evaluation_start_date,
        lookback_window=lookback_window,
        run_metadata=run_metadata,
    )


if __name__ == "__main__":
    main()
