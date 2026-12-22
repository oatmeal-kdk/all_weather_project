from datetime import date
from pathlib import Path
from typing import Any

import yaml


def _require_mapping(config: dict[str, Any], key: str) -> dict[str, Any]:
    value = config.get(key)
    if not isinstance(value, dict):
        raise ValueError(f"Config key '{key}' must be a mapping.")
    return value


def _require_number(config: dict[str, Any], key: str, *, minimum: float | None = None) -> float:
    value = config.get(key)
    if not isinstance(value, (int, float)):
        raise ValueError(f"Config key '{key}' must be a number.")
    numeric = float(value)
    if minimum is not None and numeric < minimum:
        raise ValueError(f"Config key '{key}' must be >= {minimum}.")
    return numeric


def _parse_config_date(config: dict[str, Any], key: str) -> date:
    value = config.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Config key '{key}' must be a non-empty ISO date string.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Config key '{key}' must be an ISO date string, got {value!r}.") from exc


def _validate_weight_mapping(
    weights: Any,
    *,
    key_path: str,
    tickers: list[str],
    require_sum_one: bool = True,
) -> None:
    if not isinstance(weights, dict) or not weights:
        raise ValueError(f"Config key '{key_path}' must be a non-empty mapping.")

    unknown_tickers = [ticker for ticker in weights if ticker not in tickers]
    if unknown_tickers:
        raise ValueError(
            f"Config key '{key_path}' contains tickers not in config tickers: {unknown_tickers}"
        )

    total = 0.0
    for ticker, weight in weights.items():
        if not isinstance(weight, (int, float)):
            raise ValueError(f"Config key '{key_path}.{ticker}' must be a number.")
        if float(weight) < 0:
            raise ValueError(f"Config key '{key_path}.{ticker}' must be non-negative.")
        total += float(weight)

    if total <= 0:
        raise ValueError(f"Config key '{key_path}' weights must sum to a positive value.")
    if require_sum_one and abs(total - 1.0) > 1e-9:
        raise ValueError(f"Config key '{key_path}' weights must sum to 1.0, got {total:.12g}.")


def _get_primary_strategy_weights(config: dict[str, Any]) -> Any:
    strategy_config = _require_mapping(config, "strategy")
    if "target_weights" in strategy_config:
        return strategy_config["target_weights"]
    if "fixed_weights" in strategy_config:
        return strategy_config["fixed_weights"]
    if "fixed_weights" in config:
        return config["fixed_weights"]
    raise ValueError("Config key 'strategy.target_weights' or 'strategy.fixed_weights' is required.")


def validate_config(config: dict[str, Any]) -> None:
    """Validate the config fields required by the backtest entrypoint."""
    tickers = config.get("tickers")
    if not isinstance(tickers, list) or not tickers or not all(isinstance(t, str) for t in tickers):
        raise ValueError("Config key 'tickers' must be a non-empty list of ticker strings.")
    if len(tickers) != len(set(tickers)):
        raise ValueError("Config key 'tickers' must not contain duplicates.")

    start_date = _parse_config_date(config, "start_date")
    end_date = _parse_config_date(config, "end_date")
    if end_date <= start_date:
        raise ValueError("Config key 'end_date' must be after 'start_date'.")
    if "evaluation_start_date" in config:
        evaluation_start_date = _parse_config_date(config, "evaluation_start_date")
        if evaluation_start_date <= start_date:
            raise ValueError("Config key 'evaluation_start_date' must be after 'start_date'.")
        if evaluation_start_date >= end_date:
            raise ValueError("Config key 'evaluation_start_date' must be before 'end_date'.")

    has_single_frequency = "rebalance_frequency" in config
    has_frequency_sweep = "rebalance_frequencies" in config
    if not has_single_frequency and not has_frequency_sweep:
        raise ValueError("Config key 'rebalance_frequency' or 'rebalance_frequencies' is required.")
    if has_single_frequency and (
        not isinstance(config.get("rebalance_frequency"), str) or not config["rebalance_frequency"]
    ):
        raise ValueError("Config key 'rebalance_frequency' must be a non-empty string.")
    if has_frequency_sweep:
        frequencies = config.get("rebalance_frequencies")
        if (
            not isinstance(frequencies, list)
            or not frequencies
            or not all(isinstance(frequency, str) and frequency for frequency in frequencies)
        ):
            raise ValueError("Config key 'rebalance_frequencies' must be a non-empty list of strings.")
        if len(frequencies) != len(set(frequencies)):
            raise ValueError("Config key 'rebalance_frequencies' must not contain duplicates.")

    initial_capital = _require_number(config, "initial_capital", minimum=0.0)
    if initial_capital <= 0:
        raise ValueError("Config key 'initial_capital' must be positive.")
    _require_number(config, "transaction_cost", minimum=0.0)
    _require_number(config, "risk_free_rate")

    if "lookback_window" in config and (
        not isinstance(config["lookback_window"], int) or config["lookback_window"] <= 0
    ):
        raise ValueError("Config key 'lookback_window' must be a positive integer.")

    data_config = _require_mapping(config, "data")
    for key in ("raw_prices_path", "processed_returns_path"):
        if not isinstance(data_config.get(key), str) or not data_config[key]:
            raise ValueError(f"Config key 'data.{key}' must be a non-empty string.")

    strategy_config = _require_mapping(config, "strategy")
    if not isinstance(strategy_config.get("name"), str) or not strategy_config["name"]:
        raise ValueError("Config key 'strategy.name' must be a non-empty string.")

    _validate_weight_mapping(
        _get_primary_strategy_weights(config),
        key_path="strategy.target_weights",
        tickers=tickers,
    )

    for index, benchmark in enumerate(config.get("benchmarks", [])):
        if not isinstance(benchmark, dict):
            raise ValueError(f"Config key 'benchmarks[{index}]' must be a mapping.")
        if not isinstance(benchmark.get("name"), str) or not benchmark["name"]:
            raise ValueError(f"Config key 'benchmarks[{index}].name' must be a non-empty string.")
        _validate_weight_mapping(
            benchmark.get("target_weights"),
            key_path=f"benchmarks[{index}].target_weights",
            tickers=tickers,
        )

    for section in ("risk_parity", "hrp"):
        section_config = config.get(section, {})
        if not isinstance(section_config, dict):
            raise ValueError(f"Config key '{section}' must be a mapping.")
        if section_config.get("enabled", False):
            lookback = section_config.get("lookback_window", config.get("lookback_window", 252))
            if not isinstance(lookback, int) or lookback <= 0:
                raise ValueError(f"Config key '{section}.lookback_window' must be a positive integer.")

    for key in ("run_name", "output_dir"):
        if key in config and (not isinstance(config[key], str) or not config[key]):
            raise ValueError(f"Config key '{key}' must be a non-empty string.")


def load_config(config_path: str | Path) -> dict[str, Any]:
    """Load a YAML configuration file."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError(f"Config must be a YAML mapping: {path}")

    return config
