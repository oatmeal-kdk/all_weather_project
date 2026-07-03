import pandas as pd


def _resample_last_existing_dates(index: pd.DatetimeIndex, frequency: str) -> pd.DatetimeIndex:
    grouped = pd.Series(index=index, data=index)
    return pd.DatetimeIndex(grouped.resample(frequency).last().dropna().values)


def get_rebalance_dates(returns: pd.DataFrame, frequency: str = "ME") -> pd.DatetimeIndex:
    """Return actual return-index dates selected by month/quarter/year-end resampling."""
    if returns.empty:
        raise ValueError("returns must not be empty.")
    if not isinstance(returns.index, pd.DatetimeIndex):
        raise TypeError("returns.index must be a DatetimeIndex.")

    frequency_map = {
        "M": "ME",
        "ME": "ME",
        "Q": "QE",
        "QE": "QE",
        "Y": "YE",
        "A": "YE",
        "YE": "YE",
    }
    normalized_frequency = frequency_map.get(frequency.upper(), frequency)

    try:
        dates = _resample_last_existing_dates(returns.index, normalized_frequency)
    except ValueError:
        fallback_map = {"ME": "M", "QE": "Q", "YE": "Y"}
        fallback_frequency = fallback_map.get(normalized_frequency, normalized_frequency)
        dates = _resample_last_existing_dates(returns.index, fallback_frequency)

    return dates.intersection(returns.index)
