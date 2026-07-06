from pathlib import Path

from src.data.price_data import calculate_returns, download_price_data
from src.data.storage import save_prices, save_returns
from src.utils.config_loader import load_config


def main() -> None:
    """Download configured market data and save prices and returns to CSV."""
    project_root = Path(__file__).resolve().parents[2]
    config = load_config(project_root / "config" / "fixed_all_weather.yaml")

    data_config = config["data"]
    prices_path = project_root / data_config["raw_prices_path"]
    returns_path = project_root / data_config["processed_returns_path"]

    prices = download_price_data(
        tickers=config["tickers"],
        start_date=config["start_date"],
        end_date=config["end_date"],
    )
    returns = calculate_returns(prices)

    save_prices(prices, prices_path)
    save_returns(returns, returns_path)

    print(f"Saved prices: {prices_path} shape={prices.shape}")
    print(f"Saved returns: {returns_path} shape={returns.shape}")


if __name__ == "__main__":
    main()
