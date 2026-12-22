from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.evaluation.benchmark import run_strategy_comparison
from src.backtest.rebalancing import normalize_rebalance_frequency
from src.main import (
    build_run_metadata,
    get_fixed_strategy_weights,
    get_output_dir,
    get_required_lookback_window,
    resolve_evaluation_start_date,
    run_rebalance_sweep,
    save_config_used,
)
from src.strategies.fixed_weight import FixedWeightStrategy
from src.strategies.hrp import HRPStrategy
from src.strategies.risk_parity import RiskParityStrategy
from src.utils.config_loader import load_config, validate_config
from src.visualization.report import save_backtest_results


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "all_weather_9asset.yaml"
SWEEP_CONFIG_PATH = PROJECT_ROOT / "configs" / "all_weather_9asset_rebalance_sweep.yaml"


def test_required_lookback_window_uses_default_for_risk_parity_when_missing() -> None:
    config = {
        "risk_parity": {
            "enabled": True,
        },
    }

    assert get_required_lookback_window(config) == 252


def test_required_lookback_window_uses_default_for_hrp_when_missing() -> None:
    config = {
        "hrp": {
            "enabled": True,
        },
    }

    assert get_required_lookback_window(config) == 252


def test_required_lookback_window_uses_top_level_value() -> None:
    config = {
        "lookback_window": 126,
        "risk_parity": {
            "enabled": True,
        },
    }

    assert get_required_lookback_window(config) == 126


def test_required_lookback_window_prefers_strategy_specific_value() -> None:
    config = {
        "lookback_window": 126,
        "risk_parity": {
            "enabled": True,
            "lookback_window": 504,
        },
    }

    assert get_required_lookback_window(config) == 504


def test_required_lookback_window_uses_largest_enabled_strategy_value() -> None:
    config = {
        "lookback_window": 126,
        "risk_parity": {
            "enabled": True,
            "lookback_window": 504,
        },
        "hrp": {
            "enabled": True,
            "lookback_window": 252,
        },
    }

    assert get_required_lookback_window(config) == 504


def test_normalize_rebalance_frequency_maps_supported_labels() -> None:
    assert normalize_rebalance_frequency("daily") == "D"
    assert normalize_rebalance_frequency("weekly") == "W"
    assert normalize_rebalance_frequency("monthly") == "M"
    assert normalize_rebalance_frequency("quarterly") == "Q"
    assert normalize_rebalance_frequency("annual") == "A"
    assert normalize_rebalance_frequency("annually") == "A"
    assert normalize_rebalance_frequency("yearly") == "A"


def test_normalize_rebalance_frequency_rejects_unsupported_label() -> None:
    with pytest.raises(ValueError, match="Unsupported rebalance frequency"):
        normalize_rebalance_frequency("fortnightly")


def test_all_weather_9asset_config_loads_and_validates() -> None:
    config = load_config(CONFIG_PATH)

    validate_config(config)

    assert config["tickers"] == ["SPY", "EFA", "VWO", "IEF", "TIP", "LQD", "GLD", "DBC", "VNQ"]
    assert sum(config["fixed_weights"].values()) == pytest.approx(1.0)
    assert config["transaction_cost"] == pytest.approx(0.001)
    assert get_output_dir(PROJECT_ROOT, config) == PROJECT_ROOT / "results" / "all_weather_9asset"


def test_all_weather_9asset_required_strategies_run_on_synthetic_returns(tmp_path) -> None:
    config = load_config(CONFIG_PATH)
    validate_config(config)

    dates = pd.bdate_range("2020-01-01", periods=280)
    random_returns = np.random.default_rng(7).normal(0.0002, 0.01, size=(len(dates), len(config["tickers"])))
    returns = pd.DataFrame(random_returns, index=dates, columns=config["tickers"])

    strategies = [
        FixedWeightStrategy(config["benchmarks"][0]["target_weights"], name="SPY 100%"),
        FixedWeightStrategy(config["benchmarks"][1]["target_weights"], name="Equal Weight"),
        FixedWeightStrategy(get_fixed_strategy_weights(config), name=config["strategy"]["name"]),
        RiskParityStrategy(name="Risk Parity", lookback_window=252),
        HRPStrategy(name="HRP", lookback_window=252),
    ]
    lookback_window = get_required_lookback_window(config)
    evaluation_start_date, _ = resolve_evaluation_start_date(returns, config, lookback_window)

    summary_table, results = run_strategy_comparison(
        returns=returns,
        strategies=strategies,
        rebalance_frequency=config["rebalance_frequency"],
        transaction_cost=config["transaction_cost"],
        risk_free_rate=config["risk_free_rate"],
        initial_capital=config["initial_capital"],
        evaluation_start_date=evaluation_start_date,
        lookback_window=lookback_window,
    )
    save_backtest_results(summary_table, results, output_dir=tmp_path)
    save_config_used(CONFIG_PATH, tmp_path)

    assert list(results) == [
        "SPY 100%",
        "Equal Weight",
        "Fixed All Weather 9 Asset",
        "Risk Parity",
        "HRP",
    ]
    for filename in ("metrics.csv", "weights.csv", "equity_curves.csv", "turnover.csv", "config_used.yaml"):
        assert (tmp_path / filename).exists()


def test_all_weather_9asset_rebalance_sweep_config_loads_and_validates() -> None:
    config = load_config(SWEEP_CONFIG_PATH)

    validate_config(config)

    assert config["tickers"] == ["SPY", "EFA", "VWO", "IEF", "TIP", "LQD", "GLD", "DBC", "VNQ"]
    assert config["rebalance_frequencies"] == ["monthly", "quarterly", "semiannual", "annual"]
    assert sum(config["fixed_weights"].values()) == pytest.approx(1.0)
    assert config["lookback_window"] == 252
    assert config["transaction_cost"] == pytest.approx(0.001)
    assert get_output_dir(PROJECT_ROOT, config) == PROJECT_ROOT / "results" / "all_weather_9asset_rebalance_sweep"


def test_rebalance_sweep_writes_frequency_dirs_and_summary(tmp_path) -> None:
    config = load_config(SWEEP_CONFIG_PATH)
    config["output_dir"] = str(tmp_path)
    config["plots"] = {
        **config["plots"],
        "save_equity_curve": False,
        "save_underwater": False,
        "plot_weight_strategies": [],
    }
    validate_config(config)

    dates = pd.bdate_range("2020-01-01", periods=280)
    random_returns = np.random.default_rng(11).normal(0.0002, 0.01, size=(len(dates), len(config["tickers"])))
    returns = pd.DataFrame(random_returns, index=dates, columns=config["tickers"])

    lookback_window = get_required_lookback_window(config)
    evaluation_start_date, warmup_days = resolve_evaluation_start_date(returns, config, lookback_window)
    run_metadata = build_run_metadata(returns, config, evaluation_start_date, lookback_window, warmup_days)

    run_rebalance_sweep(
        PROJECT_ROOT,
        SWEEP_CONFIG_PATH,
        config,
        returns,
        evaluation_start_date,
        lookback_window,
        run_metadata,
    )

    expected_frequencies = ["monthly", "quarterly", "semiannual", "annual"]
    expected_strategies = {
        "Fixed All Weather 9 Asset",
        "SPY 100%",
        "Equal Weight",
        "Risk Parity",
        "HRP",
    }
    for frequency in expected_frequencies:
        run_dir = tmp_path / frequency
        for filename in ("metrics.csv", "weights.csv", "equity_curves.csv", "turnover.csv", "config_used.yaml"):
            assert (run_dir / filename).exists()

    summary = pd.read_csv(tmp_path / "rebalance_sweep_summary.csv")
    assert "rebalance_frequency" in summary.columns
    assert "evaluation_start_date" in summary.columns
    assert set(summary["evaluation_start_date"]) == {evaluation_start_date.date().isoformat()}
    assert set(summary["rebalance_frequency"]) == set(expected_frequencies)
    assert set(summary["strategy"]) == expected_strategies
