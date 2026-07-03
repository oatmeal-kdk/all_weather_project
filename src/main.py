from pathlib import Path

from src.data.price_data import calculate_returns, download_price_data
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

    prices = download_price_data(
        tickers=config["tickers"],
        start_date=config["start_date"],
        end_date=config["end_date"],
    )
    returns = calculate_returns(prices)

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
    plot_equity_curves(results, save_path=figures_dir / "cumulative_return.png")
    plot_underwater(results, save_path=figures_dir / "underwater_plot.png")

    for strategy_name, result in results.items():
        plot_weights(
            weights=result["weights"],
            title=f"{strategy_name} Weights",
            save_path=figures_dir / f"{safe_filename(strategy_name)}_weights.png",
        )


if __name__ == "__main__":
    main()
