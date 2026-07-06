import warnings

import numpy as np
import pandas as pd

try:
    from scipy.cluster.hierarchy import leaves_list, linkage
    from scipy.spatial.distance import squareform
except ImportError:  # pragma: no cover - scipy is declared in requirements.
    leaves_list = None
    linkage = None
    squareform = None

from src.strategies.base import BaseStrategy


class HRPStrategy(BaseStrategy):
    """Hierarchical Risk Parity allocation strategy."""

    SUPPORTED_LINKAGE_METHODS = {
        "single",
        "complete",
        "average",
        "weighted",
        "centroid",
        "median",
        "ward",
    }

    def __init__(
        self,
        lookback_window: int = 252,
        linkage_method: str = "single",
        name: str = "HRP",
    ) -> None:
        if lookback_window <= 1:
            raise ValueError("lookback_window must be greater than 1.")
        if linkage_method not in self.SUPPORTED_LINKAGE_METHODS:
            supported = ", ".join(sorted(self.SUPPORTED_LINKAGE_METHODS))
            raise ValueError(f"Unsupported linkage_method '{linkage_method}'. Supported methods: {supported}.")

        super().__init__(
            name=name,
            requires_history=True,
            min_history_window=lookback_window,
        )
        self.lookback_window = lookback_window
        self.linkage_method = linkage_method

    def generate_weights(
        self,
        date: pd.Timestamp,
        historical_returns: pd.DataFrame,
        current_weights: pd.Series | None = None,
    ) -> pd.Series:
        """Return HRP weights for the latest lookback window."""
        tickers = historical_returns.columns
        if historical_returns.empty:
            return self._fallback_weights(tickers, "historical_returns is empty")

        if len(tickers) <= 1:
            return self._fallback_weights(tickers, "HRP requires at least two assets")

        returns = self._clean_returns(historical_returns.tail(self.lookback_window))
        if len(returns) < 2:
            return self._fallback_weights(tickers, "not enough valid return observations")

        cov = self._covariance_matrix(returns).reindex(index=tickers, columns=tickers)
        corr = self._correlation_matrix(returns).reindex(index=tickers, columns=tickers)
        if cov.empty or corr.empty:
            return self._fallback_weights(tickers, "covariance or correlation matrix is empty")

        distance = self._correlation_to_distance(corr)
        order = self._get_quasi_diag_order(distance)
        sorted_items = list(distance.index[order])
        weights = self._recursive_bisection(cov, sorted_items)

        return self._normalize_weights(weights, tickers)

    def _fallback_weights(self, tickers: pd.Index, reason: str) -> pd.Series:
        """Return equal weights for expected HRP fallback conditions."""
        warnings.warn(f"HRP fallback to equal weights: {reason}.", RuntimeWarning, stacklevel=2)
        return self._equal_weights(tickers)

    def _equal_weights(self, tickers: pd.Index) -> pd.Series:
        """Return equal weights for the supplied tickers."""
        if len(tickers) == 0:
            return pd.Series(dtype=float)
        return pd.Series(1.0 / len(tickers), index=tickers, dtype=float)

    def _clean_returns(self, returns: pd.DataFrame) -> pd.DataFrame:
        """Remove rows with invalid return observations."""
        return returns.replace([np.inf, -np.inf], np.nan).dropna(how="any")

    def _covariance_matrix(self, returns: pd.DataFrame) -> pd.DataFrame:
        """Return a finite covariance matrix with a small diagonal jitter."""
        cov = returns.cov()
        cov = cov.replace([np.inf, -np.inf], np.nan)
        if cov.isna().any().any():
            raise ValueError("Covariance matrix contains invalid values.")

        values = cov.to_numpy(dtype=float)
        values = values + np.eye(values.shape[0]) * 1e-10
        return pd.DataFrame(values, index=cov.index, columns=cov.columns)

    def _correlation_matrix(self, returns: pd.DataFrame) -> pd.DataFrame:
        """Return a clipped finite correlation matrix."""
        corr = returns.corr()
        corr = corr.replace([np.inf, -np.inf], np.nan).fillna(0.0)
        values = np.clip(corr.to_numpy(dtype=float), -1.0, 1.0)
        np.fill_diagonal(values, 1.0)
        return pd.DataFrame(values, index=corr.index, columns=corr.columns)

    def _correlation_to_distance(self, corr: pd.DataFrame) -> pd.DataFrame:
        """Convert correlations into HRP distances."""
        values = np.sqrt(np.clip((1.0 - corr.to_numpy(dtype=float)) / 2.0, 0.0, 1.0))
        values = (values + values.T) / 2.0
        np.fill_diagonal(values, 0.0)
        return pd.DataFrame(values, index=corr.index, columns=corr.columns)

    def _get_quasi_diag_order(self, distance: pd.DataFrame) -> np.ndarray:
        """Return quasi-diagonalized asset order from hierarchical clustering."""
        if linkage is None or leaves_list is None or squareform is None:
            raise ImportError("scipy is required for HRP clustering.")

        values = distance.to_numpy(dtype=float)
        values = (values + values.T) / 2.0
        np.fill_diagonal(values, 0.0)
        if not np.all(np.isfinite(values)):
            raise ValueError("Distance matrix contains invalid values.")
        if not np.allclose(values, values.T, atol=1e-12):
            raise ValueError("Distance matrix must be symmetric.")

        condensed_distance = squareform(values, checks=True)
        link = linkage(condensed_distance, method=self.linkage_method)
        return leaves_list(link)

    def _get_cluster_variance(self, cov: pd.DataFrame, cluster_items: list[str]) -> float:
        """Return inverse-variance portfolio variance for one cluster."""
        cluster_cov = cov.loc[cluster_items, cluster_items]
        diagonal = pd.Series(np.diag(cluster_cov), index=cluster_items, dtype=float)
        diagonal = diagonal.replace([np.inf, -np.inf], np.nan)

        if diagonal.isna().any() or (diagonal <= 0.0).any():
            ivp = pd.Series(1.0 / len(cluster_items), index=cluster_items, dtype=float)
        else:
            ivp = 1.0 / diagonal
            ivp = ivp / ivp.sum()

        cluster_var = float(ivp.to_numpy().T @ cluster_cov.to_numpy(dtype=float) @ ivp.to_numpy())
        if not np.isfinite(cluster_var) or cluster_var < 0.0:
            raise ValueError("Invalid cluster variance.")
        return cluster_var

    def _recursive_bisection(self, cov: pd.DataFrame, sorted_items: list[str]) -> pd.Series:
        """Allocate weights by recursively splitting quasi-diagonalized clusters."""
        weights = pd.Series(1.0, index=sorted_items, dtype=float)
        clusters = [sorted_items]

        while clusters:
            next_clusters = []
            for cluster in clusters:
                if len(cluster) <= 1:
                    continue

                split = len(cluster) // 2
                left_cluster = cluster[:split]
                right_cluster = cluster[split:]
                left_var = self._get_cluster_variance(cov, left_cluster)
                right_var = self._get_cluster_variance(cov, right_cluster)
                denominator = left_var + right_var

                if denominator <= 1e-12 or not np.isfinite(denominator):
                    alpha = 0.5
                else:
                    alpha = 1.0 - left_var / denominator
                    if not np.isfinite(alpha):
                        alpha = 0.5

                alpha = float(np.clip(alpha, 0.0, 1.0))
                weights.loc[left_cluster] *= alpha
                weights.loc[right_cluster] *= 1.0 - alpha
                next_clusters.extend([left_cluster, right_cluster])

            clusters = next_clusters

        return weights

    def _normalize_weights(self, weights: pd.Series, tickers: pd.Index) -> pd.Series:
        """Return finite, long-only weights aligned to tickers and summing to one."""
        if len(tickers) == 0:
            return pd.Series(dtype=float)

        values = weights.reindex(tickers).astype(float)
        values = values.replace([np.inf, -np.inf], np.nan).fillna(0.0)
        values = values.clip(lower=0.0)

        total = values.sum()
        if total <= 1e-12:
            return self._equal_weights(tickers)
        return values / total
