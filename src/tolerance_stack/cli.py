"""Command line interface for Tolerance Stack CLI."""
import argparse
import csv
from decimal import DecimalException
import json
import sys

from . import __version__
from .core import calculate, parse_number, read_csv


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tolerance-stack", description="Worst-case signed linear tolerance stack from CSV")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("csv_file", help="CSV with name,sign,nominal,lower,upper")
    parser.add_argument("--encoding", default="utf-8-sig", choices=["utf-8-sig", "gb18030"],
                        help="input encoding (default UTF-8, optional BOM)")
    parser.add_argument("--unit", default="mm", help="unit label only; all inputs must use this same unit")
    parser.add_argument("--target-min", help="optional lower acceptable assembled dimension")
    parser.add_argument("--target-max", help="optional upper acceptable assembled dimension")
    parser.add_argument("--json", action="store_true", help="machine-readable report (exact decimals are strings)")
    args = parser.parse_args(argv)
    try:
        if (args.target_min is None) != (args.target_max is None):
            raise ValueError("Specify both --target-min and --target-max")
        if not args.unit.strip() or not args.unit.isprintable():
            raise ValueError("Unit label must be nonempty and printable")
        target = None if args.target_min is None else (parse_number(args.target_min), parse_number(args.target_max))
        with open(args.csv_file, "r", encoding=args.encoding, newline="") as stream:
            dims = read_csv(stream)
        report = calculate(dims, unit=args.unit, target=target)
        if args.json:
            print(json.dumps(report, ensure_ascii=True, indent=2))
        else:
            unit = report["unit"]
            print(f"Nominal: {report['nominal']} {unit}")
            print(f"Worst-case range: [{report['min']}, {report['max']}] {unit}")
            print(f"Deviation: [{report['lower_deviation']}, {report['upper_deviation']}] {unit}")
            print(f"Span: {report['span']} {unit}")
            if target is not None:
                result = report["target"]
                print("Target: " + ("WITHIN" if result["within"] else "OUTSIDE"))
                print(f"Margins: lower {result['lower_margin']}, upper {result['upper_margin']} {unit}")
        return 1 if target is not None and not report["target"]["within"] else 0
    except (OSError, UnicodeError, csv.Error, DecimalException, ValueError) as exc:
        print(f"tolerance-stack: {exc}", file=sys.stderr)
        return 2
