import pandas as pd

from src.strategies.base import BaseStrategy


class FixedWeightStrategy(BaseStrategy):
    """Fixed target-weight allocation strategy."""

    def __init__(self, target_weights: dict[str, float], name: str = "Fixed Weight") -> None:
        super().__init__(
            name=name,
            requires_history=False,
            min_history_window=0,
        )
        if not target_weights:
            raise ValueError("target_weights must not be empty.")

        weights = pd.Series(target_weights, dtype=float)
        weight_sum = weights.sum()
        if weight_sum <= 0:
            raise ValueError("Sum of target weights must be positive.")

        self.target_weights = weights / weight_sum

    def generate_weights(
        self,
        date: pd.Timestamp,
        historical_returns: pd.DataFrame,
        current_weights: pd.Series | None = None,
    ) -> pd.Series:
        """Return the normalized fixed target weights."""
        return self.target_weights.copy()
