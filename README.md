# Tolerance Stack CLI · 公差链计算器

[![Tests](https://github.com/yipingzhang169-sudo/tolerance-stack-cli/actions/workflows/test.yml/badge.svg)](https://github.com/yipingzhang169-sudo/tolerance-stack-cli/actions/workflows/test.yml)

An offline, dependency-free Python command-line tool for **one-dimensional, worst-case** tolerance stack calculations. It computes an assembly's nominal value, minimum/maximum, signed deviations and optional target margins using exact decimal arithmetic.

适合机械制图、机电课程练习、简单装配间隙分析：在 CSV 中录入尺寸及上、下偏差，计算装配尺寸的最坏情况范围，检查是否在目标区间之内。

## Install / 安装

Python 3.9+; Windows and Linux. Inside the downloaded or cloned repository:

```bash
python -m pip install .
```

Runtime: Python standard library only. The commands also work as `python -m tolerance_stack`.

## Example / 示例

Prepare `chain.csv` (or use the included `examples/clearance.csv`):

```csv
name,sign,nominal,lower,upper
housing,+,50,-0.10,0.10
spacer,+,20,-0.05,0.05
shaft,-,40,-0.10,0.10
```

Each row is a distinct physical dimension. A positive `sign` adds it, and a negative sign subtracts it.
`lower` and `upper` are **deviations**, not absolute limit dimensions. Both may be positive or negative (asymmetric/unilateral tolerances). All numeric values must use the same unit; `--unit` labels output and does not convert.

每个尺寸单独一行；`+` 为增环，`-` 为减环；lower/upper 分别为下偏差和上偏差，不是极限尺寸，支持非对称和单向公差。下偏差不得大于上偏差，名义物理尺寸和最小物理尺寸不能为负。不同尺寸使用相同单位。

```bash
tolerance-stack examples/clearance.csv
```

```text
Nominal: 30 mm
Worst-case range: [29.75, 30.25] mm
Deviation: [-0.25, 0.25] mm
Span: 0.5 mm
```

Check target limits (inclusive), or request JSON:

```bash
tolerance-stack examples/clearance.csv --target-min 29.7 --target-max 30.3 --json
```

Both targets must be provided together. A nonnegative margin means the respective bound meets the target; a negative margin indicates the amount outside it. JSON decimal strings preserve exact digits for further processing. Source CSV files are never modified.

目标区间包含边界。两个 margin 分别为对下限和上限的余量，负数表示超出。JSON 数值使用字符串保留精度；不修改源 CSV。

## Calculation / 计算方法

For each dimension with nominal value N, deviations L and U (L ≤ U):

- Positive term: nominal N, minimum N + L, maximum N + U.
- Negative term: nominal −N, minimum −(N + U), maximum −(N + L).
- The stack sums the nominal, minimum and maximum contributions separately. Negative signs reverse interval endpoints.

This is the interval bound for the listed signed linear expression; independent extremes are allowed. It is not a statistical yield estimate. When the same physical dimension appears more than once or constraints couple inputs, simplify the expression or use a model that captures those dependencies before applying this tool.

## Input and exit codes / 输入和退出状态

- CSV requires exactly these five headings (any order), unique nonempty row names, and decimal numbers (no exponents, thousands separators, NaN or infinity). Blank lines are ignored. Maximum 48 decimal digits per value and 10,000 dimensions.
- UTF-8 including BOM is the default. For a GB18030 file, use `--encoding gb18030`. Names may contain Chinese characters or quoted commas.
- Exit code 0: success or entire range inside target. 1: successful calculation with some range outside target. 2: invalid input or I/O error.
- No unit conversion, statistical RSS analysis, GD&T, geometric rotation, deformation, thermal expansion, or fit-standard lookup. Do not use this utility alone to certify a safety-critical or regulated design. Check the real drawing and assumptions.

本工具只做一维带符号线性尺寸链的数学区间计算，不代替完整工程公差分析或安全认证。

## Develop / 开发

```bash
python -m pip install .
python -m unittest discover -s tests -v
```

MIT License.
