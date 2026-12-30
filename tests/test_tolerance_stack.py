import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal, localcontext

from tolerance_stack.core import calculate, parse_number, read_csv


HEADER = "name,sign,nominal,lower,upper\n"


def calc(lines, **kwargs):
    return calculate(read_csv(io.StringIO(HEADER + lines)), **kwargs)


class StackTests(unittest.TestCase):
    def test_positive_and_negative_chain(self):
        report = calc("housing,+,50,-0.10,0.10\nspacer,+,20,-0.05,0.05\nshaft,-,40,-0.10,0.10\n")
        self.assertEqual((report["nominal"], report["min"], report["max"], report["span"]),
                         ("30", "29.75", "30.25", "0.5"))

    def test_negative_sign_reverses_asymmetric_limits(self):
        report = calc("shaft,-,10,-0.1,0.3\n")
        self.assertEqual((report["min"], report["max"]), ("-10.3", "-9.9"))
        self.assertEqual((report["lower_deviation"], report["upper_deviation"]), ("-0.3", "0.1"))

    def test_unilateral_tolerance(self):
        report = calc("hole,+,10,0.1,0.2\nshaft,-,9,0,0.15\n")
        self.assertEqual((report["nominal"], report["min"], report["max"]), ("1", "0.95", "1.2"))

    def test_both_negative_deviations(self):
        report = calc("part,+,10,-0.4,-0.2\n")
        self.assertEqual((report["min"], report["max"]), ("9.6", "9.8"))

    def test_zero_and_exact_decimal(self):
        report = calc("a,+,0.1,0,0\nb,+,0.2,0,0\nc,-,0.3,0,0\n")
        self.assertEqual((report["nominal"], report["min"], report["max"]), ("0", "0", "0"))

    def test_exact_large_and_small_numbers(self):
        with localcontext() as ctx:
            ctx.prec = 5  # Caller context cannot round our report.
            report = calc("a,+,1234567890123456789012345678901234567890,0,0\nb,+,0.00000000000000000000000000000000000001,0,0\n")
        self.assertEqual(report["nominal"], "1234567890123456789012345678901234567890.00000000000000000000000000000000000001")

    def test_boundary_is_inclusive(self):
        report = calc("a,+,10,-1,1\n",target=(Decimal("9"),Decimal("11")))
        self.assertTrue(report["target"]["within"])
        self.assertEqual(report["target"]["upper_margin"], "0")

    def test_target_outside_and_margin(self):
        report = calc("a,+,10,-1,2\n",target=(Decimal("10"),Decimal("11")))
        self.assertFalse(report["target"]["within"])
        self.assertEqual(report["target"]["lower_margin"], "-1")
        self.assertEqual(report["target"]["upper_margin"], "-1")

    def test_target_reversed(self):
        with self.assertRaises(ValueError):
            calc("a,+,10,0,0\n",target=(Decimal("11"),Decimal("10")))

    def test_reordered_columns_and_quoted_name(self):
        rows = read_csv(io.StringIO('nominal,upper,name,lower,sign\n12,.2,"A, part",-.1,+\n'))
        self.assertEqual(rows[0].name, "A, part")
        self.assertEqual(calculate(rows)["min"], "11.9")

    def test_invalid_input(self):
        bad = ["a,*,1,0,0\n", "a,+,1,0,-.1\n", "a,+,-1,0,0\n",
               "a,+,1,-2,0\n", "a,+,nan,0,0\n", "a,+,1,0\n",
               ",+,1,0,0\n", "a,+,1,0,0\na,-,1,0,0\n"]
        for row in bad:
            with self.subTest(row=row), self.assertRaises(ValueError):
                calc(row)

    def test_number_validation(self):
        for value in ["1e2", "NaN", "inf", "1,2", "1_2", "1" * 49, "", "+"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_number(value)
        self.assertEqual(parse_number(" +.125 "),Decimal("0.125"))

    def test_invalid_headers_and_empty(self):
        for value in ["", HEADER, "name,sign,nominal,lower,lower\n", "name,sign,nominal,lower,upper,extra\n"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                read_csv(io.StringIO(value))


class CLITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "公差链.csv"

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "tolerance_stack", str(self.path), *args],
                              capture_output=True, text=True, check=False)

    def test_utf8_bom_source_preserved_and_json(self):
        content = (HEADER + "孔,+,10,0,.1\n轴,-,9,-.1,0\n").encode("utf-8-sig")
        self.path.write_bytes(content)
        p = self.cli("--json","--target-min","1","--target-max","1.2")
        self.assertEqual(p.returncode,0,p.stderr)
        report = json.loads(p.stdout)
        self.assertEqual(report["contributions"][0]["name"],"孔")
        self.assertEqual(report["max"],"1.2")
        self.assertEqual(self.path.read_bytes(), content)

    def test_gb18030(self):
        self.path.write_bytes((HEADER+"零件,+,9,0,.2\n").encode("gb18030"))
        p = self.cli("--encoding","gb18030","--json")
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(json.loads(p.stdout)["max"],"9.2")

    def test_outside_target_returns_one(self):
        self.path.write_text(HEADER+"a,+,10,-1,1\n",encoding="utf-8")
        p = self.cli("--target-min","9.5","--target-max","11","--json")
        self.assertEqual(p.returncode,1,p.stderr)
        self.assertFalse(json.loads(p.stdout)["target"]["within"])

    def test_args_and_io_errors(self):
        self.assertEqual(self.cli().returncode,2)
        self.path.write_text(HEADER+"a,+,10,-1,1\n",encoding="utf-8")
        self.assertEqual(self.cli("--target-min","9").returncode,2)
        self.assertEqual(self.cli("--target-min","11","--target-max","9").returncode,2)

    def test_default_text(self):
        self.path.write_text(HEADER+"a,+,10,-1,1\n",encoding="utf-8")
        p = self.cli()
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertIn("Worst-case range: [9, 11] mm",p.stdout)


if __name__ == "__main__":
    unittest.main()
