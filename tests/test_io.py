from pathlib import Path

import pytest

from portfolio_backtester_lite.io import InputError, read_cashflows, read_prices, read_weights, write_result
from portfolio_backtester_lite.engine import run_backtest
from portfolio_backtester_lite.model import BacktestConfig


def test_read_prices_and_weights(tmp_path: Path):
    prices_path = tmp_path / "prices.csv"
    weights_path = tmp_path / "weights.csv"
    prices_path.write_text("date,AAA,BBB\n2024-01-02,100,50\n", encoding="utf-8")
    weights_path.write_text("date,AAA,BBB\n2024-01-02,0.6,0.3\n", encoding="utf-8")

    symbols, prices = read_prices(prices_path)
    weights = read_weights(weights_path, symbols)

    assert symbols == ["AAA", "BBB"]
    assert prices[0].prices["AAA"] == 100
    assert weights[0].weights["BBB"] == 0.3


def test_weight_columns_must_match_prices(tmp_path: Path):
    prices_path = tmp_path / "prices.csv"
    weights_path = tmp_path / "weights.csv"
    prices_path.write_text("date,AAA,BBB\n2024-01-02,100,50\n", encoding="utf-8")
    weights_path.write_text("date,BBB,AAA\n2024-01-02,0.3,0.6\n", encoding="utf-8")

    symbols, _ = read_prices(prices_path)

    with pytest.raises(InputError):
        read_weights(weights_path, symbols)


def test_write_result_creates_expected_files(tmp_path: Path):
    prices_path = tmp_path / "prices.csv"
    weights_path = tmp_path / "weights.csv"
    cashflows_path = tmp_path / "cashflows.csv"
    prices_path.write_text("date,AAA\n2024-01-02,100\n2024-01-03,101\n", encoding="utf-8")
    weights_path.write_text("date,AAA\n2024-01-02,0.9\n", encoding="utf-8")
    cashflows_path.write_text("date,amount\n2024-01-03,10\n", encoding="utf-8")

    symbols, prices = read_prices(prices_path)
    weights = read_weights(weights_path, symbols)
    cashflows = read_cashflows(cashflows_path)
    result = run_backtest(
        BacktestConfig(str(prices_path), str(weights_path), str(cashflows_path), initial_cash=100),
        symbols,
        prices,
        weights,
        cashflows,
    )
    paths = write_result(result, tmp_path / "reports")

    assert paths["equity"].exists()
    assert paths["metrics"].exists()
    assert paths["report"].exists()
    assert "Portfolio Backtest Report" in paths["report"].read_text(encoding="utf-8")
