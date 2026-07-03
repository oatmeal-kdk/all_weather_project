import pandas as pd

from src.strategies.base import BaseStrategy


class MVOStrategy(BaseStrategy):
    """Placeholder Mean-Variance Optimization strategy returning equal weights."""

    def __init__(self, lookback_window: int = 252, name: str = "MVO") -> None:
        super().__init__(
            name=name,
            requires_history=True,
            min_history_window=lookback_window,
        )

    def generate_weights(
        self,
        date: pd.Timestamp,
        historical_returns: pd.DataFrame,
        current_weights: pd.Series | None = None,
    ) -> pd.Series:
        """Return equal weights until the MVO optimizer is implemented."""
        if historical_returns.empty:
            raise ValueError("historical_returns must not be empty.")

        # TODO:
        # - Estimate expected returns
        # - Estimate covariance matrix
        # - Implement min volatility optimization
        # - Implement max Sharpe optimization
        # - Implement tangency portfolio
        # - Define constraints
        tickers = historical_returns.columns
        return pd.Series(1.0 / len(tickers), index=tickers)
