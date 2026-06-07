from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path
from typing import Iterable

from .model import BacktestConfig, BacktestResult, CashflowRow, DailyResult, PriceRow, WeightRow


DATE_COLUMN = "date"


class InputError(ValueError):
    """Raised when an input file is malformed."""


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise InputError(f"Invalid date '{value}'. Expected YYYY-MM-DD.") from exc


def parse_float(value: str, field: str, day: date) -> float:
    if value is None or value == "":
        raise InputError(f"Missing value for '{field}' on {day}.")
    try:
        return float(value)
    except ValueError as exc:
        raise InputError(f"Invalid number for '{field}' on {day}: {value}") from exc


def read_prices(path: str | Path) -> tuple[list[str], list[PriceRow]]:
    rows = _read_table(path)
    symbols = _non_date_fields(rows.fieldnames, "prices")
    seen: set[date] = set()
    prices: list[PriceRow] = []
    for raw in rows.records:
        day = parse_date(raw[DATE_COLUMN])
        if day in seen:
            raise InputError(f"Duplicate price date: {day}.")
        seen.add(day)
        values = {symbol: parse_float(raw[symbol], symbol, day) for symbol in symbols}
        bad = [symbol for symbol, value in values.items() if value <= 0]
        if bad:
            raise InputError(f"Prices must be positive on {day}: {', '.join(bad)}.")
        prices.append(PriceRow(day, values))
    prices.sort(key=lambda row: row.day)
    return symbols, prices


def read_weights(path: str | Path, symbols: Iterable[str]) -> list[WeightRow]:
    rows = _read_table(path)
    expected = list(symbols)
    actual = _non_date_fields(rows.fieldnames, "weights")
    if actual != expected:
        raise InputError(
            "Weight columns must match price columns in the same order. "
            f"Expected {expected}, got {actual}."
        )
    seen: set[date] = set()
    weights: list[WeightRow] = []
    for raw in rows.records:
        day = parse_date(raw[DATE_COLUMN])
        if day in seen:
            raise InputError(f"Duplicate weight date: {day}.")
        seen.add(day)
        values = {symbol: parse_float(raw[symbol], symbol, day) for symbol in expected}
        for symbol, value in values.items():
            if value < 0:
                raise InputError(f"Negative target weight for '{symbol}' on {day}.")
        total = sum(values.values())
        if total > 1.000001:
            raise InputError(f"Target weights exceed 1.0 on {day}: {total:.6f}.")
        weights.append(WeightRow(day, values))
    weights.sort(key=lambda row: row.day)
    return weights


def read_cashflows(path: str | Path | None) -> list[CashflowRow]:
    if path is None:
        return []
    rows = _read_table(path)
    expected = [DATE_COLUMN, "amount"]
    if rows.fieldnames != expected:
        raise InputError(f"Cashflow columns must be {expected}.")
    cashflows: list[CashflowRow] = []
    for raw in rows.records:
        day = parse_date(raw[DATE_COLUMN])
        cashflows.append(CashflowRow(day, parse_float(raw["amount"], "amount", day)))
    cashflows.sort(key=lambda row: row.day)
    return cashflows


def write_result(result: BacktestResult, output_dir: str | Path) -> dict[str, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    equity_path = out / "equity_curve.csv"
    metrics_path = out / "metrics.json"
    report_path = out / "report.md"

    with equity_path.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = [
            "date",
            "portfolio_value",
            "cash",
            "holdings_value",
            "contribution",
            "turnover",
            "transaction_cost",
            "period_return",
            "drawdown",
        ] + [f"weight_{symbol}" for symbol in result.symbols]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in result.rows:
            payload = _daily_row_payload(row)
            for symbol in result.symbols:
                payload[f"weight_{symbol}"] = _round(row.weights.get(symbol, 0.0))
            writer.writerow(payload)

    metrics_path.write_text(json.dumps(result.metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report_path.write_text(render_report(result), encoding="utf-8")
    return {"equity": equity_path, "metrics": metrics_path, "report": report_path}


def render_report(result: BacktestResult) -> str:
    lines = [
        "# Portfolio Backtest Report",
        "",
        "This report is generated for research and engineering use only. It is not investment advice.",
        "",
        "## Summary",
        "",
    ]
    for key, value in result.metrics.items():
        lines.append(f"- **{key}**: {value}")
    lines.extend(["", "## Configuration", ""])
    config = result.config
    lines.extend(
        [
            f"- Prices: `{config.prices_path}`",
            f"- Weights: `{config.weights_path}`",
            f"- Cashflows: `{config.cashflows_path or ''}`",
            f"- Initial cash: {config.initial_cash}",
            f"- Rebalance frequency: {config.frequency}",
            f"- Transaction cost bps: {config.transaction_cost_bps}",
        ]
    )
    lines.append("")
    return "\n".join(lines)


def _daily_row_payload(row: DailyResult) -> dict[str, str]:
    return {
        "date": row.day.isoformat(),
        "portfolio_value": _round(row.portfolio_value),
        "cash": _round(row.cash),
        "holdings_value": _round(row.holdings_value),
        "contribution": _round(row.contribution),
        "turnover": _round(row.turnover),
        "transaction_cost": _round(row.transaction_cost),
        "period_return": _round(row.period_return),
        "drawdown": _round(row.drawdown),
    }


def _round(value: float) -> str:
    return f"{value:.10f}".rstrip("0").rstrip(".")


class _Table:
    def __init__(self, fieldnames: list[str], records: list[dict[str, str]]) -> None:
        self.fieldnames = fieldnames
        self.records = records


def _read_table(path: str | Path) -> _Table:
    csv_path = Path(path)
    if not csv_path.exists():
        raise InputError(f"File does not exist: {csv_path}")
    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise InputError(f"CSV has no header: {csv_path}")
        fieldnames = [field.strip() for field in reader.fieldnames]
        if fieldnames[0] != DATE_COLUMN:
            raise InputError(f"First column must be '{DATE_COLUMN}' in {csv_path}.")
        records: list[dict[str, str]] = []
        for index, raw in enumerate(reader, start=2):
            if raw is None:
                continue
            clean = {key.strip(): (value.strip() if value else "") for key, value in raw.items() if key is not None}
            missing = [field for field in fieldnames if field not in clean]
            if missing:
                raise InputError(f"Missing columns on line {index} in {csv_path}: {missing}.")
            records.append(clean)
    if not records:
        raise InputError(f"CSV has no data rows: {csv_path}")
    return _Table(fieldnames, records)


def _non_date_fields(fieldnames: list[str], label: str) -> list[str]:
    fields = fieldnames[1:]
    if not fields:
        raise InputError(f"{label} CSV needs at least one asset column.")
    if len(fields) != len(set(fields)):
        raise InputError(f"{label} CSV has duplicate columns.")
    return fields
