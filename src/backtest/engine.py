from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.backtest.rebalancing import get_rebalance_dates
from src.strategies.base import BaseStrategy


@dataclass
class BacktestEngine:
    """Daily portfolio backtest engine with periodic rebalancing and transaction costs."""

    returns: pd.DataFrame
    strategy: BaseStrategy
    rebalance_frequency: str = "ME"
    initial_capital: float = 1_000_000.0
    transaction_cost: float = 0.0005

    def __post_init__(self) -> None:
        if self.returns.empty:
            raise ValueError("returns must not be empty.")
        if self.initial_capital <= 0:
            raise ValueError("initial_capital must be positive.")
        if self.transaction_cost < 0:
            raise ValueError("transaction_cost must be non-negative.")
        if not isinstance(self.returns.index, pd.DatetimeIndex):
            raise TypeError("returns.index must be a DatetimeIndex.")

        self.returns = self.returns.sort_index()

    def _normalize_weights(self, weights: pd.Series) -> pd.Series:
        """Align weights to return columns and normalize to sum to one."""
        aligned = weights.reindex(self.returns.columns).fillna(0.0).astype(float)
        weight_sum = aligned.sum()
        if abs(weight_sum) < 1e-12:
            raise ValueError("Weight sum is zero after alignment.")
        return aligned / weight_sum

    def _get_fallback_weights(self) -> pd.Series:
        """Return equal weights when a strategy cannot produce weights yet."""
        return pd.Series(
            1.0 / len(self.returns.columns),
            index=self.returns.columns,
            dtype=float,
        )

    def _get_strategy_weights(
        self,
        date: pd.Timestamp,
        historical_returns: pd.DataFrame,
        current_weights: pd.Series | None,
    ) -> pd.Series:
        """Return strategy weights, falling back if required history is unavailable."""
        requires_history = getattr(self.strategy, "requires_history", False)
        min_history_window = getattr(self.strategy, "min_history_window", 0)

        if requires_history and len(historical_returns) < min_history_window:
            return self._get_fallback_weights()

        target_weights = self.strategy.generate_weights(
            date=date,
            historical_returns=historical_returns,
            current_weights=current_weights.copy() if current_weights is not None else None,
        )
        return self._normalize_weights(target_weights)

    def _get_initial_weights(self) -> pd.Series:
        """Return initial weights for the first backtest date."""
        first_date = self.returns.index[0]
        empty_history = self.returns.iloc[:0]
        return self._get_strategy_weights(
            date=first_date,
            historical_returns=empty_history,
            current_weights=None,
        )

    def run(self) -> dict[str, object]:
        """Run the strategy backtest and return daily results."""
        rebalance_dates = set(get_rebalance_dates(self.returns, self.rebalance_frequency))
        current_weights: pd.Series | None = None

        portfolio_returns: list[float] = []
        equity_values: list[float] = []
        weights_history: list[pd.Series] = []
        turnover_history: list[float] = []
        dates: list[pd.Timestamp] = []
        equity = float(self.initial_capital)

        for i, (date, daily_returns) in enumerate(self.returns.iterrows()):
            turnover = 0.0
            if current_weights is None:
                current_weights = self._get_initial_weights()
            elif date in rebalance_dates:
                historical_returns = self.returns.loc[:date].iloc[:-1]
                new_weights = self._get_strategy_weights(
                    date=date,
                    historical_returns=historical_returns,
                    current_weights=current_weights,
                )
                turnover = float((new_weights - current_weights).abs().sum())
                current_weights = new_weights

            beginning_weights = current_weights.copy()
            gross_return = float((current_weights * daily_returns).sum())
            transaction_cost_amount = turnover * self.transaction_cost
            net_return = gross_return - transaction_cost_amount
            equity *= 1.0 + net_return

            post_return_weights = current_weights * (1.0 + daily_returns)
            post_return_sum = post_return_weights.sum()
            if abs(post_return_sum) < 1e-12:
                raise ValueError(f"Weight sum became zero on {date}.")
            current_weights = post_return_weights / post_return_sum

            dates.append(date)
            portfolio_returns.append(net_return)
            equity_values.append(equity)
            weights_history.append(beginning_weights)
            turnover_history.append(turnover)

        index = pd.DatetimeIndex(dates)
        return {
            "strategy_name": self.strategy.name,
            "returns": pd.Series(portfolio_returns, index=index, name="return"),
            "equity_curve": pd.Series(equity_values, index=index, name="equity_curve"),
            "weights": pd.DataFrame(weights_history, index=index, columns=self.returns.columns),
            "turnover": pd.Series(turnover_history, index=index, name="turnover"),
        }
