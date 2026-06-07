# 轻量组合回测工具 / Portfolio Backtester Lite

轻量组合回测命令行工具，从 CSV 读取价格、目标权重和现金流，输出权益曲线、风险指标和 Markdown 报告。它面向开发者、研究员和需要在本地快速验证组合逻辑的团队，重点是可读、可测试、可脚本化，而不是替代专业投研平台。

本项目不是投资建议。示例数据仅用于演示格式和计算流程，不代表任何资产推荐、收益承诺或交易建议。

## 定位

Portfolio Backtester Lite 适合这些场景：

- 在本地用小型 CSV 数据快速检查组合权重、再平衡规则和交易成本影响。
- 在 CI 或内部脚本中验证一个策略配置是否能稳定生成报告。
- 为研究笔记、技术博客或教育材料生成可复现的权益曲线与风险指标。
- 在不上传数据、不连接经纪商、不依赖外部服务的情况下做基础组合分析。

它刻意保持轻量：核心运行时依赖为零，CSV 解析、指标计算和 CLI 都优先使用 Python 标准库。

## 功能

- 从价格 CSV 读取一个或多个资产的每日价格。
- 从权重 CSV 读取目标配置，支持现金留存。
- 可选现金流 CSV，支持追加投入或赎回。
- 支持 `daily`、`monthly`、`quarterly`、`yearly`、`none` 再平衡频率。
- 支持按成交名义金额计算交易成本，单位为 bps。
- 输出权益曲线 CSV、指标 JSON、Markdown 报告。
- 提供 `run`、`report`、`metrics`、`validate` 四个稳定命令。

## 安装

本地开发安装：

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

只运行 CLI 时也可以：

```bash
python -m pip install .
```

安装后可使用两个命令名：

```bash
portfolio-backtester-lite --help
pblite --help
```

## 本地运行

验证输入：

```bash
pblite validate \
  --prices examples/prices.csv \
  --weights examples/weights.csv \
  --cashflows examples/cashflows.csv
```

运行完整回测并写入报告：

```bash
pblite run \
  --prices examples/prices.csv \
  --weights examples/weights.csv \
  --cashflows examples/cashflows.csv \
  --initial-cash 10000 \
  --frequency monthly \
  --transaction-cost-bps 5 \
  --output reports/sample
```

只在终端输出指标：

```bash
pblite metrics \
  --prices examples/prices.csv \
  --weights examples/weights.csv \
  --cashflows examples/cashflows.csv
```

只输出报告路径：

```bash
pblite report \
  --prices examples/prices.csv \
  --weights examples/weights.csv \
  --output reports/sample
```

## 输入格式

### 价格 CSV

第一列必须是 `date`，格式为 `YYYY-MM-DD`。后续列为资产代码，价格必须为正数。

```csv
date,AAA,BBB
2024-01-02,100,50
2024-01-03,101,49
```

### 权重 CSV

第一列必须是 `date`。资产列必须与价格 CSV 完全一致且顺序相同。每行权重总和必须小于或等于 `1.0`，不足部分视为现金。

```csv
date,AAA,BBB
2024-01-02,0.6,0.3
2024-02-01,0.5,0.4
```

权重日期用于更新目标配置。即使再平衡频率不是 daily，权重文件中出现的日期也会触发一次再平衡。

### 现金流 CSV

可选文件，列必须为 `date,amount`。正数表示追加投入，负数表示赎回。

```csv
date,amount
2024-02-01,500
2024-03-01,-200
```

## 输出格式

`run` 和 `report` 会在输出目录写入：

- `equity_curve.csv`：每日组合价值、现金、持仓市值、现金流、换手、交易成本、期间收益、回撤和实际权重。
- `metrics.json`：汇总指标，适合机器读取。
- `report.md`：Markdown 报告，适合放入研究记录或归档。

## 指标

当前指标包括：

- 起止日期和观测数量。
- 期末净值、总现金流、总收益率、年化收益率。
- 年化波动率。
- Sharpe Ratio 和 Sortino Ratio，可用 `--risk-free-rate` 指定年化无风险利率。
- 最大回撤、Calmar Ratio。
- 日胜率。
- 总换手率和总交易成本。

指标使用日频收益近似，年化系数为 252 个交易日。现金流会参与组合价值调整，但本工具不是完整的绩效归因或 GIPS 级计算器。

## 隐私与免责声明

- 工具默认只读取你通过命令行提供的本地 CSV 文件。
- 不需要 GitHub token、券商账号、API key 或网络连接。
- 不会上传价格、权重、现金流或报告。
- 本项目及示例不构成投资建议、法律建议、税务建议或财务规划建议。
- 历史回测不能预测未来收益，交易成本、滑点、税费、流动性、停牌和执行失败都可能显著改变真实结果。

## 项目结构

```text
portfolio-backtester-lite/
  src/portfolio_backtester_lite/
    cli.py        # argparse 命令入口
    engine.py     # 回测与指标计算
    io.py         # CSV 读取、校验、报告写出
    model.py      # 数据模型
  examples/       # 示例价格、权重、现金流
  tests/          # pytest 测试
  .github/workflows/ci.yml
```

## 限制

- 只支持长仓目标权重，不支持做空、杠杆、保证金或衍生品。
- 交易成本按成交名义金额的固定 bps 估算，不模拟滑点、盘口深度或税费。
- 价格必须已经对拆分、分红、复权等事项做好预处理。
- 当前没有图形界面，也不直接连接行情或交易 API。
- 指标以轻量可解释为主，不覆盖专业组合绩效系统的全部口径。

## English

Portfolio Backtester Lite is a lightweight Python CLI for portfolio backtesting from local CSV files. It reads prices, target weights, and optional cashflows, then exports an equity curve, risk metrics, and a Markdown report.

It is designed for developers and researchers who need a small, auditable, script-friendly tool. It is not investment advice, and the example data is only for format and workflow demonstration.

### Use Cases

- Validate portfolio weight files and rebalance rules locally.
- Generate reproducible backtest reports for engineering or research notes.
- Run basic portfolio checks in CI or internal scripts.
- Keep market data private without uploading files to external services.

### Installation

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

### Commands

```bash
pblite validate --prices examples/prices.csv --weights examples/weights.csv --cashflows examples/cashflows.csv
pblite run --prices examples/prices.csv --weights examples/weights.csv --cashflows examples/cashflows.csv --output reports/sample
pblite metrics --prices examples/prices.csv --weights examples/weights.csv
pblite report --prices examples/prices.csv --weights examples/weights.csv --output reports/sample
```

### Input Format

Prices: first column `date`, followed by asset columns. Dates use `YYYY-MM-DD`; prices must be positive.

Weights: first column `date`, followed by the same asset columns in the same order. Row sums must be less than or equal to `1.0`; unused allocation is held as cash.

Cashflows: optional `date,amount` file. Positive values are contributions; negative values are withdrawals.

### Outputs

- `equity_curve.csv`: portfolio value, cash, holdings value, contribution, turnover, transaction cost, period return, drawdown, and realized weights.
- `metrics.json`: machine-readable summary metrics.
- `report.md`: human-readable Markdown report.

### Metrics

Metrics include ending value, total contribution, total return, annualized return, annualized volatility, Sharpe ratio, Sortino ratio, maximum drawdown, Calmar ratio, win rate, total turnover, and total transaction cost.

### Privacy and Disclaimer

The tool reads local files only and does not require tokens, broker credentials, API keys, or network access. It does not upload your data. Historical backtests are not predictions, and this project does not provide investment, legal, tax, or financial planning advice.

### Limitations

The current version supports long-only target weights, fixed-bps transaction costs, and pre-adjusted prices. It does not model leverage, shorting, derivatives, taxes, slippage, market impact, halts, or execution failures.
