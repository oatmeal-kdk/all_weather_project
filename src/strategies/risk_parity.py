import numpy as np
import pandas as pd

try:
    from scipy.optimize import minimize
except ImportError:  # pragma: no cover - scipy is declared in requirements.
    minimize = None

from src.strategies.base import BaseStrategy


class RiskParityStrategy(BaseStrategy):
    """Long-only Risk Parity allocation strategy."""

    def __init__(
        self,
        lookback_window: int = 252,
        min_weight: float = 0.0,
        max_weight: float = 1.0,
        name: str = "Risk Parity",
    ) -> None:
        if lookback_window <= 1:
            raise ValueError("lookback_window must be greater than 1.")
        if min_weight < 0:
            raise ValueError("min_weight must be non-negative.")
        if max_weight <= 0:
            raise ValueError("max_weight must be positive.")
        if min_weight > max_weight:
            raise ValueError("min_weight must be less than or equal to max_weight.")

        super().__init__(
            name=name,
            requires_history=True,
            min_history_window=lookback_window,
        )
        self.lookback_window = lookback_window
        self.min_weight = min_weight
        self.max_weight = max_weight

    def generate_weights(
        self,
        date: pd.Timestamp,
        historical_returns: pd.DataFrame,
        current_weights: pd.Series | None = None,
    ) -> pd.Series:
        """Return risk parity weights for the latest lookback window."""
        tickers = historical_returns.columns
        if historical_returns.empty:
            return self._equal_weights(tickers)

        if len(tickers) == 0:
            return pd.Series(dtype=float)

        self._validate_bounds_feasible(len(tickers))

        returns = (
            historical_returns.tail(self.lookback_window)
            .replace([np.inf, -np.inf], np.nan)
            .dropna(how="any")
        )
        if len(returns) < 2:
            return self._equal_weights(tickers)

        cov = returns.cov().reindex(index=tickers, columns=tickers).to_numpy(dtype=float)
        if not np.all(np.isfinite(cov)):
            return self._inverse_volatility_weights(returns)

        n_assets = len(tickers)
        cov = cov + np.eye(n_assets) * 1e-10
        target_risk_budget = np.full(n_assets, 1.0 / n_assets)
        initial_weights = self._inverse_volatility_weights(returns).reindex(tickers).to_numpy(dtype=float)

        if minimize is None:
            return self._inverse_volatility_weights(returns)

        try:
            result = minimize(
                fun=self._risk_parity_objective,
                x0=initial_weights,
                args=(cov, target_risk_budget),
                method="SLSQP",
                bounds=[(self.min_weight, self.max_weight)] * n_assets,
                constraints=({"type": "eq", "fun": lambda weights: np.sum(weights) - 1.0},),
                options={"maxiter": 1000, "ftol": 1e-12, "disp": False},
            )
        except Exception:
            return self._inverse_volatility_weights(returns)

        if not result.success or not np.all(np.isfinite(result.x)):
            return self._inverse_volatility_weights(returns)

        return self._normalize_weights(result.x, tickers)

    def _equal_weights(self, tickers: pd.Index) -> pd.Series:
        """Return equal weights for the supplied tickers."""
        if len(tickers) == 0:
            return pd.Series(dtype=float)
        self._validate_bounds_feasible(len(tickers))
        return pd.Series(self._bounded_allocation(np.ones(len(tickers)), len(tickers)), index=tickers, dtype=float)

    def _inverse_volatility_weights(self, returns: pd.DataFrame) -> pd.Series:
        """Return inverse-volatility fallback weights."""
        tickers = returns.columns
        if returns.empty or len(tickers) == 0:
            return self._equal_weights(tickers)

        volatility = returns.replace([np.inf, -np.inf], np.nan).std()
        volatility = volatility.reindex(tickers).replace(0.0, np.nan)
        inv_vol = 1.0 / volatility
        inv_vol = inv_vol.replace([np.inf, -np.inf], np.nan).fillna(0.0)

        if inv_vol.sum() <= 1e-12:
            return self._equal_weights(tickers)
        return self._normalize_weights(inv_vol, tickers)

    def _validate_bounds_feasible(self, n_assets: int) -> None:
        """Raise when the configured bounds cannot sum to one."""
        if n_assets <= 0:
            return
        if n_assets * self.min_weight > 1.0 + 1e-12:
            raise ValueError("Infeasible bounds: n_assets * min_weight must be <= 1.")
        if n_assets * self.max_weight < 1.0 - 1e-12:
            raise ValueError("Infeasible bounds: n_assets * max_weight must be >= 1.")

    def _bounded_allocation(self, raw_weights: np.ndarray, n_assets: int) -> np.ndarray:
        """Allocate one unit across assets while respecting min/max bounds."""
        self._validate_bounds_feasible(n_assets)
        raw = np.asarray(raw_weights, dtype=float)
        raw = np.where(np.isfinite(raw) & (raw > 0.0), raw, 0.0)
        if raw.shape != (n_assets,):
            raise ValueError("raw_weights must match n_assets.")
        if raw.sum() <= 1e-12:
            raw = np.ones(n_assets, dtype=float)

        weights = np.full(n_assets, self.min_weight, dtype=float)
        capacities = np.full(n_assets, self.max_weight - self.min_weight, dtype=float)
        residual = 1.0 - float(weights.sum())
        if residual <= 1e-12:
            return weights / weights.sum()

        active = capacities > 1e-12
        scores = raw.copy()
        while residual > 1e-12 and active.any():
            active_scores = scores[active]
            if active_scores.sum() <= 1e-12:
                active_scores = np.ones(active_scores.shape[0], dtype=float)
            proposed = residual * active_scores / active_scores.sum()
            active_indices = np.flatnonzero(active)
            over_capacity = proposed > capacities[active_indices] + 1e-12

            if not over_capacity.any():
                weights[active_indices] += proposed
                residual = 0.0
                break

            capped_indices = active_indices[over_capacity]
            weights[capped_indices] += capacities[capped_indices]
            residual -= float(capacities[capped_indices].sum())
            capacities[capped_indices] = 0.0
            active[capped_indices] = False

        total = float(weights.sum())
        if abs(total - 1.0) > 1e-8:
            weights = weights / total
        if (
            np.any(weights < self.min_weight - 1e-8)
            or np.any(weights > self.max_weight + 1e-8)
            or abs(float(weights.sum()) - 1.0) > 1e-8
        ):
            raise ValueError("Failed to construct weights within configured bounds.")
        return weights

    def _portfolio_volatility(self, weights: np.ndarray, cov: np.ndarray) -> float:
        """Return portfolio volatility from weights and covariance matrix."""
        variance = float(weights.T @ cov @ weights)
        return float(np.sqrt(max(variance, 0.0)))

    def _risk_contributions(self, weights: np.ndarray, cov: np.ndarray) -> np.ndarray:
        """Return normalized asset risk contributions."""
        vol = self._portfolio_volatility(weights, cov)
        if vol <= 1e-12:
            return np.full(len(weights), 1.0 / len(weights))

        marginal_risk_contribution = cov @ weights / vol
        total_risk_contribution = weights * marginal_risk_contribution
        rc_sum = total_risk_contribution.sum()
        if abs(rc_sum) <= 1e-12:
            return np.full(len(weights), 1.0 / len(weights))
        return total_risk_contribution / rc_sum

    def _risk_parity_objective(
        self,
        weights: np.ndarray,
        cov: np.ndarray,
        target_risk_budget: np.ndarray,
    ) -> float:
        """Minimize squared distance from equal normalized risk contributions."""
        risk_contributions = self._risk_contributions(weights, cov)
        diff = risk_contributions - target_risk_budget
        return float(diff @ diff)

    def _normalize_weights(self, weights: pd.Series | np.ndarray, tickers: pd.Index) -> pd.Series:
        """Return finite, long-only weights aligned to tickers and summing to one."""
        if len(tickers) == 0:
            return pd.Series(dtype=float)

        self._validate_bounds_feasible(len(tickers))

        if isinstance(weights, pd.Series):
            values = weights.reindex(tickers).astype(float).to_numpy(dtype=float)
        else:
            values = np.asarray(weights, dtype=float)
        bounded = self._bounded_allocation(values, len(tickers))
        return pd.Series(bounded, index=tickers, dtype=float)
