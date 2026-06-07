from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class BacktestConfig:
    prices_path: str
    weights_path: str
    cashflows_path: str | None = None
    initial_cash: float = 10000.0
    frequency: str = "monthly"
    transaction_cost_bps: float = 0.0
    output_dir: str = "reports"
    risk_free_rate: float = 0.0


@dataclass(frozen=True)
class PriceRow:
    day: date
    prices: dict[str, float]


@dataclass(frozen=True)
class WeightRow:
    day: date
    weights: dict[str, float]


@dataclass(frozen=True)
class CashflowRow:
    day: date
    amount: float


@dataclass
class DailyResult:
    day: date
    portfolio_value: float
    cash: float
    holdings_value: float
    contribution: float
    turnover: float
    transaction_cost: float
    period_return: float
    drawdown: float
    weights: dict[str, float] = field(default_factory=dict)


@dataclass
class BacktestResult:
    config: BacktestConfig
    symbols: list[str]
    rows: list[DailyResult]
    metrics: dict[str, float | int | str]
