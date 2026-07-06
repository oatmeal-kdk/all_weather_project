from pathlib import Path

from src.data.price_data import calculate_returns, download_price_data
from src.data.storage import load_returns, save_prices, save_returns
from src.evaluation.benchmark import run_strategy_comparison
from src.strategies.fixed_weight import FixedWeightStrategy
from src.utils.config_loader import load_config
from src.utils.naming import safe_filename
from src.visualization.plots import plot_equity_curves, plot_underwater, plot_weights
from src.visualization.report import save_backtest_results


def main() -> None:
    """Run the All Weather portfolio and benchmark strategy comparison."""
    project_root = Path(__file__).resolve().parents[1]
    config = load_config(project_root / "config" / "fixed_all_weather.yaml")

    data_config = config["data"]
    prices_path = project_root / data_config["raw_prices_path"]
    returns_path = project_root / data_config["processed_returns_path"]

    if returns_path.exists():
        returns = load_returns(returns_path)
        print(f"Loaded returns from {returns_path} shape={returns.shape}")
    else:
        print(f"Return data file not found: {returns_path}")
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

    strategy_config = config["strategy"]
    fixed_all_weather = FixedWeightStrategy(
        target_weights=strategy_config["target_weights"],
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

    summary_table, results = run_strategy_comparison(
        returns=returns,
        strategies=strategies,
        rebalance_frequency=config["rebalance_frequency"],
        transaction_cost=float(config["transaction_cost"]),
        risk_free_rate=float(config["risk_free_rate"]),
        initial_capital=float(config["initial_capital"]),
    )

    print(summary_table)
    print("\n=== First Weight Check ===")
    for strategy_name, result in results.items():
        first_weights = result["weights"].iloc[0]
        print(f"\n{strategy_name} first weights:")
        print(first_weights)

    save_backtest_results(summary_table, results, output_dir=project_root / "results")

    figures_dir = project_root / "results" / "figures"
    plots_config = config.get("plots", {})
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


if __name__ == "__main__":
    main()
