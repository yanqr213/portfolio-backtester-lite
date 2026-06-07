from __future__ import annotations

from datetime import date
from math import sqrt

from .model import BacktestConfig, BacktestResult, CashflowRow, DailyResult, PriceRow, WeightRow


FREQUENCIES = {"daily", "monthly", "quarterly", "yearly", "none"}


def run_backtest(
    config: BacktestConfig,
    symbols: list[str],
    prices: list[PriceRow],
    targets: list[WeightRow],
    cashflows: list[CashflowRow],
) -> BacktestResult:
    if config.frequency not in FREQUENCIES:
        raise ValueError(f"Unsupported rebalance frequency: {config.frequency}")
    if not prices:
        raise ValueError("At least one price row is required.")
    if not targets:
        raise ValueError("At least one weight row is required.")

    target_by_day = {row.day: row for row in targets}
    cashflow_by_day: dict[date, float] = {}
    for flow in cashflows:
        cashflow_by_day[flow.day] = cashflow_by_day.get(flow.day, 0.0) + flow.amount

    cash = config.initial_cash
    shares = {symbol: 0.0 for symbol in symbols}
    last_period_value = config.initial_cash
    high_water_mark = config.initial_cash
    active_target = _first_applicable_target(prices[0].day, targets)
    previous_day: date | None = None
    rows: list[DailyResult] = []

    for price_row in prices:
        contribution = cashflow_by_day.get(price_row.day, 0.0)
        cash += contribution
        portfolio_before = cash + _holdings_value(shares, price_row.prices)

        if price_row.day in target_by_day:
            active_target = target_by_day[price_row.day]

        do_rebalance = _should_rebalance(previous_day, price_row.day, config.frequency)
        if price_row.day in target_by_day:
            do_rebalance = True
        if previous_day is None:
            do_rebalance = True

        turnover = 0.0
        transaction_cost = 0.0
        if do_rebalance and active_target is not None:
            turnover, transaction_cost, cash, shares = _rebalance(
                symbols,
                price_row.prices,
                shares,
                cash,
                active_target.weights,
                config.transaction_cost_bps,
            )

        holdings_value = _holdings_value(shares, price_row.prices)
        portfolio_value = cash + holdings_value
        adjusted_previous = last_period_value + contribution
        period_return = 0.0 if adjusted_previous == 0 else (portfolio_value - adjusted_previous) / adjusted_previous
        high_water_mark = max(high_water_mark + max(contribution, 0.0), portfolio_value)
        drawdown = 0.0 if high_water_mark == 0 else portfolio_value / high_water_mark - 1.0
        rows.append(
            DailyResult(
                day=price_row.day,
                portfolio_value=portfolio_value,
                cash=cash,
                holdings_value=holdings_value,
                contribution=contribution,
                turnover=turnover,
                transaction_cost=transaction_cost,
                period_return=period_return,
                drawdown=drawdown,
                weights=_actual_weights(symbols, shares, price_row.prices, portfolio_value),
            )
        )
        last_period_value = portfolio_value
        previous_day = price_row.day

    return BacktestResult(config=config, symbols=symbols, rows=rows, metrics=calculate_metrics(rows, config.risk_free_rate))


def calculate_metrics(rows: list[DailyResult], risk_free_rate: float = 0.0) -> dict[str, float | int | str]:
    if not rows:
        return {}
    start = rows[0]
    end = rows[-1]
    total_contribution = sum(row.contribution for row in rows)
    net_invested = start.portfolio_value + total_contribution - start.contribution
    total_return = 0.0 if net_invested == 0 else (end.portfolio_value - net_invested) / net_invested
    days = max((end.day - start.day).days, 1)
    annualized_return = (1.0 + total_return) ** (365.0 / days) - 1.0 if total_return > -1.0 else -1.0
    returns = [row.period_return for row in rows[1:]]
    volatility = _sample_std(returns) * sqrt(252.0) if len(returns) > 1 else 0.0
    daily_rf = risk_free_rate / 252.0
    excess_returns = [value - daily_rf for value in returns]
    sharpe = (_mean(excess_returns) / _sample_std(excess_returns) * sqrt(252.0)) if len(excess_returns) > 1 and _sample_std(excess_returns) > 0 else 0.0
    downside = [min(0.0, value - daily_rf) for value in returns]
    downside_std = _sample_std(downside)
    sortino = (_mean(excess_returns) / downside_std * sqrt(252.0)) if len(downside) > 1 and downside_std > 0 else 0.0
    max_drawdown = min(row.drawdown for row in rows)
    calmar = annualized_return / abs(max_drawdown) if max_drawdown < 0 else 0.0
    winning_days = sum(1 for value in returns if value > 0)
    total_cost = sum(row.transaction_cost for row in rows)
    total_turnover = sum(row.turnover for row in rows)
    return {
        "start_date": start.day.isoformat(),
        "end_date": end.day.isoformat(),
        "observations": len(rows),
        "ending_value": round(end.portfolio_value, 6),
        "total_contribution": round(total_contribution, 6),
        "total_return": round(total_return, 8),
        "annualized_return": round(annualized_return, 8),
        "annualized_volatility": round(volatility, 8),
        "sharpe_ratio": round(sharpe, 8),
        "sortino_ratio": round(sortino, 8),
        "max_drawdown": round(max_drawdown, 8),
        "calmar_ratio": round(calmar, 8),
        "win_rate": round(winning_days / len(returns), 8) if returns else 0.0,
        "total_turnover": round(total_turnover, 8),
        "total_transaction_cost": round(total_cost, 6),
    }


def _rebalance(
    symbols: list[str],
    prices: dict[str, float],
    shares: dict[str, float],
    cash: float,
    target_weights: dict[str, float],
    transaction_cost_bps: float,
) -> tuple[float, float, float, dict[str, float]]:
    portfolio_value = cash + _holdings_value(shares, prices)
    rate = transaction_cost_bps / 10000.0
    if portfolio_value <= 0:
        return 0.0, 0.0, cash, shares.copy()
    current_values = {symbol: shares[symbol] * prices[symbol] for symbol in symbols}
    target_values = {symbol: portfolio_value * target_weights.get(symbol, 0.0) for symbol in symbols}
    traded_value = sum(abs(target_values[symbol] - current_values[symbol]) for symbol in symbols)
    transaction_cost = traded_value * rate
    investable = max(0.0, portfolio_value - transaction_cost)
    adjusted_targets = {symbol: investable * target_weights.get(symbol, 0.0) for symbol in symbols}
    new_shares = {symbol: adjusted_targets[symbol] / prices[symbol] for symbol in symbols}
    holdings_value = _holdings_value(new_shares, prices)
    new_cash = investable - holdings_value
    turnover = 0.0 if portfolio_value == 0 else traded_value / portfolio_value
    return turnover, transaction_cost, new_cash, new_shares


def _holdings_value(shares: dict[str, float], prices: dict[str, float]) -> float:
    return sum(shares[symbol] * prices[symbol] for symbol in shares)


def _actual_weights(symbols: list[str], shares: dict[str, float], prices: dict[str, float], portfolio_value: float) -> dict[str, float]:
    if portfolio_value == 0:
        return {symbol: 0.0 for symbol in symbols}
    return {symbol: shares[symbol] * prices[symbol] / portfolio_value for symbol in symbols}


def _first_applicable_target(day: date, targets: list[WeightRow]) -> WeightRow | None:
    applicable = [row for row in targets if row.day <= day]
    return applicable[-1] if applicable else targets[0]


def _should_rebalance(previous: date | None, current: date, frequency: str) -> bool:
    if frequency == "none":
        return False
    if previous is None or frequency == "daily":
        return True
    if frequency == "monthly":
        return (previous.year, previous.month) != (current.year, current.month)
    if frequency == "quarterly":
        return (previous.year, _quarter(previous.month)) != (current.year, _quarter(current.month))
    if frequency == "yearly":
        return previous.year != current.year
    return False


def _quarter(month: int) -> int:
    return (month - 1) // 3 + 1


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _sample_std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = _mean(values)
    variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    return sqrt(variance)
