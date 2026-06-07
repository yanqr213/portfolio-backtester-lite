# 贡献指南 / Contributing

感谢你愿意改进 Portfolio Backtester Lite。本项目优先保持轻量、可审计、可在本地运行。

## 开发流程

1. 创建虚拟环境并安装开发依赖：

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

2. 运行测试：

```bash
pytest
```

3. 提交前请确认：

- 新功能有测试。
- README 的输入/输出格式仍准确。
- 不提交本地报告、缓存、虚拟环境或私有数据。

## 设计原则

- 标准库优先，避免为简单 CSV/指标计算引入重量级依赖。
- CLI 输出稳定，便于脚本和 CI 调用。
- 错误信息应该说明具体文件、日期或列名。
- 任何示例都必须明确不是投资建议。

## English

Contributions are welcome. Keep the tool lightweight, auditable, and local-first.

Before opening a pull request, install the project with `python -m pip install -e ".[dev]"`, run `pytest`, and make sure generated reports or private market data are not committed.
