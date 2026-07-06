import os
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "all_weather_project_matplotlib"))

import matplotlib
import pandas as pd

from src.evaluation.metrics import drawdown

matplotlib.use("Agg")

import matplotlib.pyplot as plt


def _ensure_parent_dir(save_path: str | Path | None) -> None:
    if save_path is not None:
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)


def _show_and_close(fig: plt.Figure) -> None:
    """Display a figure without blocking CLI backtest completion."""
    if matplotlib.get_backend().lower() != "agg":
        plt.show(block=False)
        plt.pause(0.001)
    plt.close(fig)


def plot_equity_curves(results: dict[str, dict[str, object]], save_path: str | Path | None = None) -> None:
    """Plot equity curves for one or more strategies."""
    fig, ax = plt.subplots(figsize=(12, 6))
    for strategy_name, result in results.items():
        equity_curve = result["equity_curve"]
        if not isinstance(equity_curve, pd.Series):
            raise TypeError("equity_curve must be a pandas Series.")
        cumulative = equity_curve / equity_curve.iloc[0] - 1.0
        cumulative.plot(ax=ax, label=strategy_name)

    ax.set_title("Cumulative Return")
    ax.set_xlabel("Date")
    ax.set_ylabel("Cumulative Return")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    _ensure_parent_dir(save_path)
    if save_path is not None:
        fig.savefig(save_path, dpi=150)
    _show_and_close(fig)


def plot_underwater(results: dict[str, dict[str, object]], save_path: str | Path | None = None) -> None:
    """Plot drawdowns as an underwater chart."""
    fig, ax = plt.subplots(figsize=(12, 6))
    for strategy_name, result in results.items():
        equity_curve = result["equity_curve"]
        if not isinstance(equity_curve, pd.Series):
            raise TypeError("equity_curve must be a pandas Series.")
        drawdown(equity_curve).plot(ax=ax, label=strategy_name)

    ax.set_title("Underwater Plot")
    ax.set_xlabel("Date")
    ax.set_ylabel("Drawdown")
    ax.axhline(0.0, color="black", linewidth=0.8)
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    _ensure_parent_dir(save_path)
    if save_path is not None:
        fig.savefig(save_path, dpi=150)
    _show_and_close(fig)


def plot_weights(weights: pd.DataFrame, title: str, save_path: str | Path | None = None) -> None:
    """Plot portfolio weights as a stacked area chart."""
    if weights.empty:
        raise ValueError("weights must not be empty.")

    fig, ax = plt.subplots(figsize=(12, 6))
    weights.plot.area(ax=ax)
    ax.set_title(title)
    ax.set_xlabel("Date")
    ax.set_ylabel("Weight")
    ax.set_ylim(0.0, 1.0)
    ax.legend(loc="center left", bbox_to_anchor=(1.0, 0.5))
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    _ensure_parent_dir(save_path)
    if save_path is not None:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
    _show_and_close(fig)
