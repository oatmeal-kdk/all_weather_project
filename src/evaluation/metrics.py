import numpy as np
import pandas as pd


def cumulative_return(equity_curve: pd.Series) -> float:
    """Calculate cumulative return from an equity curve."""
    if equity_curve.empty:
        raise ValueError("equity_curve must not be empty.")
    return float(equity_curve.iloc[-1] / equity_curve.iloc[0] - 1.0)


def cagr(equity_curve: pd.Series, periods_per_year: int = 252, elapsed_periods: int | None = None) -> float:
    """Calculate annualized compound growth rate."""
    if equity_curve.empty:
        raise ValueError("equity_curve must not be empty.")
    period_count = elapsed_periods if elapsed_periods is not None else max(len(equity_curve) - 1, 0)
    years = period_count / periods_per_year
    if years <= 0:
        return np.nan
    return float((equity_curve.iloc[-1] / equity_curve.iloc[0]) ** (1.0 / years) - 1.0)


def volatility(returns: pd.Series, periods_per_year: int = 252) -> float:
    """Calculate annualized return volatility."""
    return float(returns.std(ddof=1) * np.sqrt(periods_per_year))


def sharpe_ratio(
    returns: pd.Series,
    risk_free_rate: float = 0.0,
    periods_per_year: int = 252,
) -> float:
    """Calculate annualized Sharpe ratio."""
    daily_rf = risk_free_rate / periods_per_year
    excess_returns = returns - daily_rf
    vol = excess_returns.std(ddof=1)
    if vol == 0 or np.isnan(vol):
        return np.nan
    return float(excess_returns.mean() / vol * np.sqrt(periods_per_year))


def drawdown(equity_curve: pd.Series) -> pd.Series:
    """Calculate drawdown series from an equity curve."""
    running_max = equity_curve.cummax()
    return equity_curve / running_max - 1.0


def max_drawdown(equity_curve: pd.Series) -> float:
    """Calculate maximum drawdown."""
    return float(drawdown(equity_curve).min())


def calmar_ratio(equity_curve: pd.Series, elapsed_periods: int | None = None) -> float:
    """Calculate Calmar ratio."""
    mdd = abs(max_drawdown(equity_curve))
    if mdd == 0 or np.isnan(mdd):
        return np.nan
    return float(cagr(equity_curve, elapsed_periods=elapsed_periods) / mdd)


def average_daily_turnover(turnover: pd.Series) -> float:
    """Calculate average turnover across all trading days."""
    if turnover.empty:
        return 0.0
    return float(turnover.mean())


def average_rebalance_turnover(turnover: pd.Series) -> float:
    """Calculate average turnover on days with positive turnover."""
    active_turnover = turnover[turnover > 0]
    if active_turnover.empty:
        return 0.0
    return float(active_turnover.mean())


def annualized_turnover(turnover: pd.Series, periods_per_year: int = 252) -> float:
    """Calculate annualized turnover from total turnover divided by elapsed years."""
    if turnover.empty:
        return 0.0
    n_years = len(turnover) / periods_per_year
    if n_years == 0:
        return 0.0
    return float(turnover.sum() / n_years)


def performance_summary(result: dict[str, object], risk_free_rate: float = 0.0) -> pd.Series:
    """Create a performance summary for one backtest result."""
    returns = result["returns"]
    equity_curve = result["equity_curve"]
    turnover = result["turnover"]
    if not isinstance(returns, pd.Series) or not isinstance(equity_curve, pd.Series):
        raise TypeError("result must contain pandas Series for returns and equity_curve.")
    if not isinstance(turnover, pd.Series):
        raise TypeError("result must contain a pandas Series for turnover.")

    return pd.Series(
        {
            "Cumulative Return": cumulative_return(equity_curve),
            "CAGR": cagr(equity_curve, elapsed_periods=len(returns)),
            "Volatility": volatility(returns),
            "Sharpe Ratio": sharpe_ratio(returns, risk_free_rate=risk_free_rate),
            "MDD": max_drawdown(equity_curve),
            "Calmar Ratio": calmar_ratio(equity_curve, elapsed_periods=len(returns)),
            "Average Daily Turnover": average_daily_turnover(turnover),
            "Average Rebalance Turnover": average_rebalance_turnover(turnover),
            "Annualized Turnover": annualized_turnover(turnover),
        },
        name=str(result["strategy_name"]),
    )
