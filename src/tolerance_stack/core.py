"""Worst-case interval arithmetic for signed, one-dimensional tolerance chains."""
import csv
from dataclasses import dataclass
from decimal import Decimal, Inexact, localcontext
import re

_FIELDS = {"name", "sign", "nominal", "lower", "upper"}
_MAX_ROWS = 10_000
_MAX_DIGITS = 48
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)\Z")


def parse_number(text):
    """Parse a bounded ordinary decimal number (no NaN, infinity, or exponents)."""
    token = text.strip()
    if (not _NUMBER.fullmatch(token)
            or sum(ch.isdigit() for ch in token) > _MAX_DIGITS):
        raise ValueError(f"Expected ordinary decimal with at most {_MAX_DIGITS} digits: {text!r}")
    return Decimal(token)


def decimal_text(value):
    """Stable, exact, locale-independent decimal string for output."""
    if not value:
        return "0"
    out = format(value, "f")
    return out.rstrip("0").rstrip(".") if "." in out else out


@dataclass(frozen=True)
class Dimension:
    name: str
    sign: int
    nominal: Decimal
    lower: Decimal
    upper: Decimal

    @classmethod
    def from_fields(cls, fields):
        name = fields["name"].strip()
        if not name:
            raise ValueError("name cannot be empty")
        sign = fields["sign"].strip()
        if sign not in ("+", "-"):
            raise ValueError("sign must be + or -")
        nominal, lower, upper = (parse_number(fields[k]) for k in ("nominal", "lower", "upper"))
        with localcontext() as ctx:
            ctx.prec = 128
            ctx.traps[Inexact] = True
            if nominal < 0 or nominal + lower < 0:
                raise ValueError("nominal and minimum physical dimension must be nonnegative")
            if lower > upper:
                raise ValueError("lower deviation must be <= upper deviation")
        return cls(name, 1 if sign == "+" else -1, nominal, lower, upper)


def read_csv(stream):
    """Read a CSV stream, giving line numbers for invalid records."""
    reader = csv.reader(stream, strict=True)
    header = next(reader, None)
    if header is None:
        raise ValueError("Empty CSV")
    header = [field.strip() for field in header]
    if len(header) != len(_FIELDS) or set(header) != _FIELDS:
        raise ValueError("CSV must contain exactly these columns: name,sign,nominal,lower,upper")
    dimensions = []
    names = set()
    for row in reader:
        if not row or all(not cell.strip() for cell in row):
            continue
        try:
            if len(row) != len(header):
                raise ValueError("wrong number of fields")
            dimension = Dimension.from_fields(dict(zip(header, row)))
            if dimension.name in names:
                raise ValueError(f"duplicate dimension name: {dimension.name!r}")
            if len(dimensions) >= _MAX_ROWS:
                raise ValueError(f"maximum {_MAX_ROWS} dimensions")
            names.add(dimension.name)
            dimensions.append(dimension)
        except ValueError as exc:
            raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc
    if not dimensions:
        raise ValueError("CSV contains no dimensions")
    return dimensions


def calculate(dimensions, *, unit="mm", target=None):
    """Compute exact interval endpoints for a signed sum of input dimensions.

    This is a deterministic bounds calculation, not a statistical or geometric
    tolerance analysis. Each listed dimension must represent a distinct input.
    """
    if not dimensions:
        raise ValueError("At least one dimension is required")
    if len(dimensions) > _MAX_ROWS:
        raise ValueError(f"maximum {_MAX_ROWS} dimensions")
    if target is not None and target[0] > target[1]:
        raise ValueError("target minimum must be <= target maximum")
    with localcontext() as ctx:
        # Input is at most 48 digits and 10,000 entries, so 128 digits is
        # enough for exact fixed-point addition even at opposite decimal scales.
        ctx.prec = 128
        ctx.traps[Inexact] = True
        nominal_total = minimum = maximum = Decimal(0)
        contributions = []
        for dim in dimensions:
            nominal = dim.sign * dim.nominal
            low = dim.nominal + dim.lower
            high = dim.nominal + dim.upper
            contribution_min, contribution_max = (low, high) if dim.sign == 1 else (-high, -low)
            nominal_total += nominal
            minimum += contribution_min
            maximum += contribution_max
            contributions.append({
                "name": dim.name, "sign": "+" if dim.sign == 1 else "-",
                "nominal": decimal_text(nominal),
                "min": decimal_text(contribution_min),
                "max": decimal_text(contribution_max),
            })
        report = {
            "unit": unit,
            "nominal": decimal_text(nominal_total),
            "min": decimal_text(minimum),
            "max": decimal_text(maximum),
            "lower_deviation": decimal_text(minimum - nominal_total),
            "upper_deviation": decimal_text(maximum - nominal_total),
            "span": decimal_text(maximum - minimum),
            "contributions": contributions,
        }
        if target is not None:
            target_min, target_max = target
            report["target"] = {
                "min": decimal_text(target_min),
                "max": decimal_text(target_max),
                "within": minimum >= target_min and maximum <= target_max,
                "lower_margin": decimal_text(minimum - target_min),
                "upper_margin": decimal_text(target_max - maximum),
            }
        return report
