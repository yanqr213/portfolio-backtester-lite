import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "portfolio_backtester_lite", *args],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_validate_command_accepts_examples():
    result = run_cli(
        "validate",
        "--prices",
        "examples/prices.csv",
        "--weights",
        "examples/weights.csv",
        "--cashflows",
        "examples/cashflows.csv",
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "ok"
    assert payload["price_rows"] == 10


def test_metrics_command_outputs_json():
    result = run_cli("metrics", "--prices", "examples/prices.csv", "--weights", "examples/weights.csv")

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["observations"] == 10
    assert "max_drawdown" in payload


def test_run_command_writes_outputs(tmp_path: Path):
    output = tmp_path / "report"
    result = run_cli(
        "run",
        "--prices",
        "examples/prices.csv",
        "--weights",
        "examples/weights.csv",
        "--cashflows",
        "examples/cashflows.csv",
        "--transaction-cost-bps",
        "5",
        "--output",
        str(output),
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert Path(payload["equity"]).exists()
    assert Path(payload["metrics"]).exists()
    assert Path(payload["report"]).exists()


def test_invalid_input_returns_exit_code_2(tmp_path: Path):
    bad_prices = tmp_path / "bad.csv"
    bad_prices.write_text("date,AAA\n2024-01-02,-1\n", encoding="utf-8")

    result = run_cli("validate", "--prices", str(bad_prices), "--weights", "examples/weights.csv")

    assert result.returncode == 2
    assert "Input error" in result.stderr
