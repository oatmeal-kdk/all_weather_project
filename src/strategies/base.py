from abc import ABC, abstractmethod

import pandas as pd


class BaseStrategy(ABC):
    """Abstract base class for portfolio allocation strategies."""

    name: str
    requires_history: bool
    min_history_window: int

    def __init__(
        self,
        name: str,
        requires_history: bool = False,
        min_history_window: int = 0,
    ) -> None:
        """Initialize common strategy metadata used by the backtest engine."""
        self.name = name
        self.requires_history = requires_history
        self.min_history_window = min_history_window

    @abstractmethod
    def generate_weights(
        self,
        date: pd.Timestamp,
        historical_returns: pd.DataFrame,
        current_weights: pd.Series | None = None,
    ) -> pd.Series:
        """Return target asset weights for a rebalance date."""
        raise NotImplementedError
