import pandas as pd


REBALANCE_FREQUENCY_ALIASES = {
    "D": "D",
    "DAILY": "D",
    "W": "W",
    "WEEKLY": "W",
    "M": "M",
    "ME": "M",
    "MONTHLY": "M",
    "Q": "Q",
    "QE": "Q",
    "QUARTERLY": "Q",
    "2Q": "2Q",
    "2QE": "2Q",
    "SEMIANNUAL": "2Q",
    "SEMI_ANNUALLY": "2Q",
    "SEMI-ANNUAL": "2Q",
    "Y": "A",
    "A": "A",
    "YE": "A",
    "ANNUAL": "A",
    "ANNUALLY": "A",
    "YEARLY": "A",
}

PANDAS_REBALANCE_FREQUENCIES = {
    "D": "D",
    "W": "W",
    "M": "ME",
    "Q": "QE",
    "2Q": "2QE",
    "A": "YE",
}


def normalize_rebalance_frequency(frequency: str) -> str:
    """Normalize rebalance frequency labels to canonical aliases."""
    normalized = REBALANCE_FREQUENCY_ALIASES.get(str(frequency).strip().upper())
    if normalized is None:
        supported = ", ".join(sorted(REBALANCE_FREQUENCY_ALIASES))
        raise ValueError(f"Unsupported rebalance frequency '{frequency}'. Supported values: {supported}.")
    return normalized


def _resample_last_existing_dates(index: pd.DatetimeIndex, frequency: str) -> pd.DatetimeIndex:
    grouped = pd.Series(index=index, data=index)
    return pd.DatetimeIndex(grouped.resample(frequency).last().dropna().values)


def get_rebalance_dates(returns: pd.DataFrame, frequency: str = "ME") -> pd.DatetimeIndex:
    """Return actual return-index dates selected by month/quarter/year-end resampling."""
    if returns.empty:
        raise ValueError("returns must not be empty.")
    if not isinstance(returns.index, pd.DatetimeIndex):
        raise TypeError("returns.index must be a DatetimeIndex.")

    normalized_frequency = normalize_rebalance_frequency(frequency)
    pandas_frequency = PANDAS_REBALANCE_FREQUENCIES[normalized_frequency]

    try:
        dates = _resample_last_existing_dates(returns.index, pandas_frequency)
    except ValueError:
        fallback_map = {"ME": "M", "QE": "Q", "2QE": "2Q", "YE": "Y"}
        fallback_frequency = fallback_map.get(pandas_frequency, pandas_frequency)
        dates = _resample_last_existing_dates(returns.index, fallback_frequency)

    return dates.intersection(returns.index)
