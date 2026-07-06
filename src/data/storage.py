from pathlib import Path

import pandas as pd


def save_prices(prices: pd.DataFrame, path: str | Path) -> None:
    """Save price data to CSV."""
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prices.to_csv(output_path)


def load_prices(path: str | Path) -> pd.DataFrame:
    """Load price data from CSV with a datetime index."""
    return pd.read_csv(Path(path), index_col=0, parse_dates=True)


def save_returns(returns: pd.DataFrame, path: str | Path) -> None:
    """Save return data to CSV."""
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    returns.to_csv(output_path)


def load_returns(path: str | Path) -> pd.DataFrame:
    """Load return data from CSV with a datetime index."""
    return pd.read_csv(Path(path), index_col=0, parse_dates=True)
