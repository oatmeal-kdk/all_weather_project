from pathlib import Path

import pandas as pd


def is_returns_cache_valid(
    returns_path: str | Path,
    tickers: list[str],
    start_date: str,
    end_date: str,
    tolerance_days: int = 7,
) -> tuple[bool, str]:
    """Validate that cached returns match the configured assets and date range."""
    path = Path(returns_path)
    if not path.exists():
        return False, f"return cache does not exist: {path}"
    if path.stat().st_size == 0:
        return False, f"return cache is empty: {path}"

    try:
        returns = pd.read_csv(path, index_col=0)
    except Exception as exc:
        return False, f"failed to read return cache: {exc}"

    if returns.empty:
        return False, "return cache contains no rows"

    try:
        parsed_index = pd.to_datetime(returns.index, errors="raise")
    except Exception as exc:
        return False, f"return cache index is not datetime-parsable: {exc}"

    if parsed_index.isna().any():
        return False, "return cache index contains invalid datetimes"

    returns.index = pd.DatetimeIndex(parsed_index)
    if returns.empty:
        return False, "return cache contains no rows after datetime parsing"

    if list(returns.columns) != list(tickers):
        return False, f"return cache columns {list(returns.columns)} do not match config tickers {tickers}"

    cache_start = returns.index.min()
    cache_end = returns.index.max()
    requested_start = pd.Timestamp(start_date)
    requested_end = pd.Timestamp(end_date)
    tolerance = pd.Timedelta(days=tolerance_days)

    if cache_start > requested_start + tolerance:
        return False, f"return cache starts at {cache_start.date()}, after requested start {requested_start.date()}"
    if cache_end < requested_end - tolerance:
        return False, f"return cache ends at {cache_end.date()}, before requested end {requested_end.date()}"

    return True, "return cache is valid"
