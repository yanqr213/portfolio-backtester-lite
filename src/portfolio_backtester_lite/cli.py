from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .engine import FREQUENCIES, calculate_metrics, run_backtest
from .io import InputError, read_cashflows, read_prices, read_weights, write_result
from .model import BacktestConfig


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except InputError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="portfolio-backtester-lite",
        description="Lightweight portfolio backtesting from CSV inputs. Not investment advice.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run a backtest and write CSV/JSON/Markdown outputs.")
    _add_backtest_args(run_parser)
    run_parser.set_defaults(func=cmd_run)

    report_parser = subparsers.add_parser("report", help="Run a backtest and print the report path.")
    _add_backtest_args(report_parser)
    report_parser.set_defaults(func=cmd_report)

    metrics_parser = subparsers.add_parser("metrics", help="Run a backtest and print metrics JSON to stdout.")
    _add_backtest_args(metrics_parser)
    metrics_parser.set_defaults(func=cmd_metrics)

    validate_parser = subparsers.add_parser("validate", help="Validate CSV input files without writing outputs.")
    validate_parser.add_argument("--prices", required=True, help="Price CSV path.")
    validate_parser.add_argument("--weights", required=True, help="Target weight CSV path.")
    validate_parser.add_argument("--cashflows", help="Optional cashflow CSV path.")
    validate_parser.set_defaults(func=cmd_validate)
    return parser


def cmd_run(args: argparse.Namespace) -> int:
    result = _load_and_run(args)
    paths = write_result(result, args.output)
    print(json.dumps({key: str(value) for key, value in paths.items()}, indent=2))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    result = _load_and_run(args)
    paths = write_result(result, args.output)
    print(paths["report"])
    return 0


def cmd_metrics(args: argparse.Namespace) -> int:
    result = _load_and_run(args)
    print(json.dumps(result.metrics, indent=2, ensure_ascii=False))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    symbols, prices = read_prices(args.prices)
    weights = read_weights(args.weights, symbols)
    cashflows = read_cashflows(args.cashflows)
    _validate_date_coverage(prices, weights)
    print(
        json.dumps(
            {
                "status": "ok",
                "assets": symbols,
                "price_rows": len(prices),
                "weight_rows": len(weights),
                "cashflow_rows": len(cashflows),
            },
            indent=2,
        )
    )
    return 0


def _add_backtest_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--prices", required=True, help="Price CSV path. First column date, then one column per asset.")
    parser.add_argument("--weights", required=True, help="Target weight CSV path. Columns must match prices.")
    parser.add_argument("--cashflows", help="Optional cashflow CSV path with date,amount columns.")
    parser.add_argument("--initial-cash", type=float, default=10000.0, help="Starting cash before first rebalance.")
    parser.add_argument("--frequency", choices=sorted(FREQUENCIES), default="monthly", help="Rebalance frequency.")
    parser.add_argument("--transaction-cost-bps", type=float, default=0.0, help="Cost per traded notional in basis points.")
    parser.add_argument("--risk-free-rate", type=float, default=0.0, help="Annual risk-free rate used for Sharpe/Sortino.")
    parser.add_argument("--output", default="reports", help="Output directory for run/report.")


def _load_and_run(args: argparse.Namespace):
    symbols, prices = read_prices(args.prices)
    weights = read_weights(args.weights, symbols)
    cashflows = read_cashflows(args.cashflows)
    _validate_date_coverage(prices, weights)
    config = BacktestConfig(
        prices_path=str(Path(args.prices)),
        weights_path=str(Path(args.weights)),
        cashflows_path=str(Path(args.cashflows)) if args.cashflows else None,
        initial_cash=args.initial_cash,
        frequency=args.frequency,
        transaction_cost_bps=args.transaction_cost_bps,
        output_dir=args.output,
        risk_free_rate=args.risk_free_rate,
    )
    return run_backtest(config, symbols, prices, weights, cashflows)


def _validate_date_coverage(prices, weights) -> None:
    first_price = prices[0].day
    first_weight = weights[0].day
    if first_weight > first_price:
        raise InputError(f"First weight date {first_weight} is after first price date {first_price}.")
