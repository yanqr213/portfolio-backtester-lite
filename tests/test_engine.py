from datetime import date

from portfolio_backtester_lite.engine import calculate_metrics, run_backtest
from portfolio_backtester_lite.model import BacktestConfig, CashflowRow, DailyResult, PriceRow, WeightRow


def test_run_backtest_generates_rows_and_metrics():
    config = BacktestConfig(
        prices_path="prices.csv",
        weights_path="weights.csv",
        initial_cash=1000,
        frequency="monthly",
        transaction_cost_bps=10,
    )
    prices = [
        PriceRow(date(2024, 1, 2), {"AAA": 100, "BBB": 50}),
        PriceRow(date(2024, 1, 3), {"AAA": 110, "BBB": 50}),
        PriceRow(date(2024, 2, 1), {"AAA": 120, "BBB": 55}),
    ]
    weights = [
        WeightRow(date(2024, 1, 2), {"AAA": 0.5, "BBB": 0.4}),
        WeightRow(date(2024, 2, 1), {"AAA": 0.4, "BBB": 0.5}),
    ]
    result = run_backtest(config, ["AAA", "BBB"], prices, weights, [CashflowRow(date(2024, 2, 1), 100)])

    assert len(result.rows) == 3
    assert result.rows[0].transaction_cost > 0
    assert result.metrics["observations"] == 3
    assert result.metrics["ending_value"] > 1000
    assert "sharpe_ratio" in result.metrics


def test_calculate_metrics_handles_single_row():
    rows = [
        DailyResult(
            day=date(2024, 1, 2),
            portfolio_value=1000,
            cash=100,
            holdings_value=900,
            contribution=0,
            turnover=0,
            transaction_cost=0,
            period_return=0,
            drawdown=0,
        )
    ]

    metrics = calculate_metrics(rows)

    assert metrics["observations"] == 1
    assert metrics["annualized_volatility"] == 0.0
    assert metrics["win_rate"] == 0.0
