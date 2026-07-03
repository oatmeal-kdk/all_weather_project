import pandas as pd

from src.strategies.base import BaseStrategy


class HRPStrategy(BaseStrategy):
    """Placeholder Hierarchical Risk Parity strategy returning equal weights."""

    def __init__(self, lookback_window: int = 252, name: str = "HRP") -> None:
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
        """Return equal weights until the HRP allocator is implemented."""
        if historical_returns.empty:
            raise ValueError("historical_returns must not be empty.")

        # TODO:
        # - Calculate correlation matrix
        # - Convert to distance matrix
        # - Run hierarchical clustering
        # - Apply quasi-diagonalization
        # - Apply recursive bisection
        tickers = historical_returns.columns
        return pd.Series(1.0 / len(tickers), index=tickers)
