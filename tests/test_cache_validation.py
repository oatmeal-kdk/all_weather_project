import pandas as pd

from src.data.cache_validation import is_returns_cache_valid


def _write_returns(path, columns=None, dates=None) -> None:
    columns = ["SPY", "TLT"] if columns is None else columns
    dates = pd.bdate_range("2021-01-04", periods=10) if dates is None else dates
    returns = pd.DataFrame(0.001, index=dates, columns=columns)
    returns.to_csv(path)


def test_valid_returns_cache(tmp_path) -> None:
    path = tmp_path / "returns.csv"
    _write_returns(path)

    valid, reason = is_returns_cache_valid(path, ["SPY", "TLT"], "2021-01-01", "2021-01-15")

    assert valid, reason


def test_invalid_when_tickers_differ(tmp_path) -> None:
    path = tmp_path / "returns.csv"
    _write_returns(path, columns=["SPY", "IEF"])

    valid, reason = is_returns_cache_valid(path, ["SPY", "TLT"], "2021-01-01", "2021-01-15")

    assert not valid
    assert "columns" in reason


def test_invalid_when_date_range_is_short(tmp_path) -> None:
    path = tmp_path / "returns.csv"
    _write_returns(path, dates=pd.bdate_range("2021-02-01", periods=5))

    valid, reason = is_returns_cache_valid(path, ["SPY", "TLT"], "2021-01-01", "2021-02-15")

    assert not valid
    assert "starts" in reason


def test_invalid_empty_file(tmp_path) -> None:
    path = tmp_path / "returns.csv"
    path.write_text("")

    valid, reason = is_returns_cache_valid(path, ["SPY", "TLT"], "2021-01-01", "2021-01-15")

    assert not valid
    assert "empty" in reason or "failed to read" in reason


def test_invalid_bad_datetime_index(tmp_path) -> None:
    path = tmp_path / "returns.csv"
    pd.DataFrame({"SPY": [0.1], "TLT": [0.2]}, index=["bad-date"]).to_csv(path)

    valid, reason = is_returns_cache_valid(path, ["SPY", "TLT"], "2021-01-01", "2021-01-15")

    assert not valid
    assert "datetime" in reason
