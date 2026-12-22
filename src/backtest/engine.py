from __future__ import annotations

from dataclasses import dataclass

import numpy as np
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
    evaluation_start_date: str | pd.Timestamp | None = None
    lookback_window: int | None = None

    def __post_init__(self) -> None:
        if self.returns.empty:
            raise ValueError("returns must not be empty.")
        if self.initial_capital <= 0:
            raise ValueError("initial_capital must be positive.")
        if self.transaction_cost < 0:
            raise ValueError("transaction_cost must be non-negative.")
        if not isinstance(self.returns.index, pd.DatetimeIndex):
            raise TypeError("returns.index must be a DatetimeIndex.")
        if self.lookback_window is not None and self.lookback_window < 0:
            raise ValueError("lookback_window must be non-negative.")

        self.returns = self.returns.sort_index()
        if self.evaluation_start_date is not None:
            evaluation_start = pd.Timestamp(self.evaluation_start_date)
            if evaluation_start not in self.returns.index:
                raise ValueError("evaluation_start_date must be present in returns.index.")
            self.evaluation_start_date = evaluation_start

    def _normalize_weights(self, weights: pd.Series) -> pd.Series:
        """Align weights to return columns and normalize to sum to one."""
        aligned = pd.Series(self._normalize_weight_array(weights), index=self.returns.columns)
        return aligned

    def _normalize_weight_array(self, weights: pd.Series | np.ndarray) -> np.ndarray:
        """Align weights to return columns and normalize to a finite NumPy array."""
        if isinstance(weights, pd.Series):
            aligned = weights.reindex(self.returns.columns).fillna(0.0).to_numpy(dtype=float)
        else:
            aligned = np.asarray(weights, dtype=float)
            if aligned.shape != (len(self.returns.columns),):
                raise ValueError("weights must match the number of return columns.")

        if not np.all(np.isfinite(aligned)):
            raise ValueError("weights must be finite.")

        weight_sum = float(aligned.sum())
        if abs(weight_sum) < 1e-12:
            raise ValueError("Weight sum is zero after alignment.")
        return aligned / weight_sum

    def _get_strategy_weight_array(
        self,
        date: pd.Timestamp,
        historical_returns: pd.DataFrame,
        current_weights: np.ndarray | None,
    ) -> np.ndarray:
        """Return strategy weights using only history before the target date."""
        requires_history = getattr(self.strategy, "requires_history", False)
        min_history_window = getattr(self.strategy, "min_history_window", 0)

        if requires_history and len(historical_returns) < min_history_window:
            raise ValueError(
                f"{self.strategy.name} requires at least {min_history_window} historical return rows "
                f"before {date.date()}, got {len(historical_returns)}."
            )

        current_weights_series = None
        if current_weights is not None:
            current_weights_series = pd.Series(current_weights, index=self.returns.columns, dtype=float)

        target_weights = self.strategy.generate_weights(
            date=date,
            historical_returns=historical_returns,
            current_weights=current_weights_series,
        )
        return self._normalize_weight_array(target_weights)

    def _get_strategy_weights(
        self,
        date: pd.Timestamp,
        historical_returns: pd.DataFrame,
        current_weights: pd.Series | None,
    ) -> pd.Series:
        """Return strategy weights as a Series for callers that use the public helper."""
        current_array = None if current_weights is None else current_weights.to_numpy(dtype=float)
        values = self._get_strategy_weight_array(date, historical_returns, current_array)
        return pd.Series(values, index=self.returns.columns, dtype=float)

    def _get_initial_weights(self) -> pd.Series:
        """Return initial weights for the first backtest date."""
        first_date = self._evaluation_returns().index[0]
        historical_returns = self._historical_window(first_date)
        return self._get_strategy_weights(
            date=first_date,
            historical_returns=historical_returns,
            current_weights=None,
        )

    def _get_static_target_weight_array(self) -> np.ndarray | None:
        """Return a reusable target for fixed-weight strategies."""
        if getattr(self.strategy, "requires_history", False):
            return None
        target_weights = getattr(self.strategy, "target_weights", None)
        if target_weights is None:
            return None
        return self._normalize_weight_array(target_weights)

    def _initial_equity_timestamp(self, first_date: pd.Timestamp) -> pd.Timestamp:
        """Return a timestamp just before the first return observation."""
        initial_date = first_date - pd.Timedelta(days=1)
        while initial_date in self.returns.index:
            initial_date -= pd.Timedelta(days=1)
        return initial_date

    def _evaluation_returns(self) -> pd.DataFrame:
        """Return the investment period after the warm-up window."""
        if self.evaluation_start_date is None:
            return self.returns
        evaluation_returns = self.returns.loc[pd.Timestamp(self.evaluation_start_date) :]
        if evaluation_returns.empty:
            raise ValueError("No returns available on or after evaluation_start_date.")
        return evaluation_returns

    def _history_window_length(self) -> int | None:
        """Return the configured history length for rebalance calculations."""
        if self.lookback_window is not None:
            return self.lookback_window
        strategy_window = getattr(self.strategy, "lookback_window", None)
        if strategy_window is None:
            return None
        return int(strategy_window)

    def _historical_window(self, date: pd.Timestamp) -> pd.DataFrame:
        """Return prior rows only, excluding the rebalance date return."""
        prior_returns = self.returns.loc[:date].iloc[:-1]
        window_length = self._history_window_length()
        if window_length is None or window_length <= 0:
            return prior_returns
        return prior_returns.tail(window_length)

    def run(self) -> dict[str, object]:
        """Run the strategy backtest and return daily results."""
        evaluation_returns = self._evaluation_returns()
        rebalance_dates = get_rebalance_dates(evaluation_returns, self.rebalance_frequency)
        rebalance_positions = evaluation_returns.index.get_indexer(rebalance_dates)
        rebalance_mask = np.zeros(len(evaluation_returns), dtype=bool)
        rebalance_mask[rebalance_positions[rebalance_positions >= 0]] = True
        if len(rebalance_mask) > 0:
            rebalance_mask[0] = False

        returns_values = evaluation_returns.to_numpy(dtype=float)
        if not np.all(np.isfinite(returns_values)):
            raise ValueError("returns must contain only finite values.")

        n_days, n_assets = returns_values.shape
        portfolio_returns = np.empty(n_days, dtype=float)
        equity_values = np.empty(n_days + 1, dtype=float)
        weights_history = np.empty((n_days, n_assets), dtype=float)
        turnover_history = np.zeros(n_days, dtype=float)
        equity_values[0] = float(self.initial_capital)

        static_target_weights = self._get_static_target_weight_array()
        first_date = evaluation_returns.index[0]
        if static_target_weights is None:
            current_weights = self._get_strategy_weight_array(
                date=first_date,
                historical_returns=self._historical_window(first_date),
                current_weights=None,
            )
        else:
            current_weights = static_target_weights.copy()

        for i, date in enumerate(evaluation_returns.index):
            turnover = 0.0
            if rebalance_mask[i]:
                if static_target_weights is None:
                    new_weights = self._get_strategy_weight_array(
                        date=date,
                        historical_returns=self._historical_window(date),
                        current_weights=current_weights,
                    )
                else:
                    new_weights = static_target_weights
                turnover = float(np.abs(new_weights - current_weights).sum())
                current_weights = new_weights

            beginning_weights = current_weights.copy()
            daily_returns = returns_values[i]
            gross_return = float(np.dot(current_weights, daily_returns))
            transaction_cost_amount = turnover * self.transaction_cost
            net_return = gross_return - transaction_cost_amount
            equity_values[i + 1] = equity_values[i] * (1.0 + net_return)

            post_return_weights = current_weights * (1.0 + daily_returns)
            post_return_sum = float(post_return_weights.sum())
            if abs(post_return_sum) < 1e-12:
                raise ValueError(f"Weight sum became zero on {date}.")
            current_weights = post_return_weights / post_return_sum

            portfolio_returns[i] = net_return
            weights_history[i] = beginning_weights
            turnover_history[i] = turnover

        index = evaluation_returns.index
        equity_index = pd.DatetimeIndex([self._initial_equity_timestamp(index[0])]).append(index)
        warmup_days = int((self.returns.index < index[0]).sum())
        return {
            "strategy_name": self.strategy.name,
            "returns": pd.Series(portfolio_returns, index=index, name="return"),
            # The first equity point is the pre-return starting capital, so the
            # first trading day is included in cumulative return and CAGR.
            "equity_curve": pd.Series(equity_values, index=equity_index, name="equity_curve"),
            "weights": pd.DataFrame(weights_history, index=index, columns=self.returns.columns),
            "turnover": pd.Series(turnover_history, index=index, name="turnover"),
            "metadata": {
                "data_start_date": self.returns.index[0].date().isoformat(),
                "evaluation_start_date": index[0].date().isoformat(),
                "end_date": index[-1].date().isoformat(),
                "lookback_window": self._history_window_length(),
                "warmup_days": warmup_days,
                "first_rebalance_date": index[0].date().isoformat(),
            },
        }
