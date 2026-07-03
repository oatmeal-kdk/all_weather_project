from __future__ import annotations

import pandas as pd
import yfinance as yf


def download_price_data(
    tickers: list[str],
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """Download adjusted close-equivalent ETF price data from Yahoo Finance."""
    if not tickers:
        raise ValueError("At least one ticker is required.")

    data = yf.download(
        tickers=tickers,
        start=start_date,
        end=end_date,
        auto_adjust=True,
        progress=False,
    )

    if data.empty:
        raise ValueError("No price data was downloaded.")

    if isinstance(data.columns, pd.MultiIndex):
        if "Close" not in data.columns.get_level_values(0):
            raise ValueError("Downloaded data does not contain Close prices.")
        prices = data["Close"]
    else:
        if "Close" not in data.columns:
            raise ValueError("Downloaded data does not contain Close prices.")
        prices = data[["Close"]].rename(columns={"Close": tickers[0]})

    prices = prices.reindex(columns=tickers).dropna()
    if prices.empty:
        raise ValueError("Price data is empty after dropping missing values.")

    return prices


def calculate_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Calculate daily percentage returns from price data."""
    if prices.empty:
        raise ValueError("Price data is empty.")

    returns = prices.pct_change().dropna()
    if returns.empty:
        raise ValueError("Return data is empty after pct_change.")

    return returns
