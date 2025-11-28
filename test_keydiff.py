import csv, json, random, tempfile, unittest
from pathlib import Path
from keydiff.patch import apply, make_patch
from keydiff.report import report, tolerance


class Reconciliation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.before, self.after = [
            Path("examples") / (x + ".csv") for x in ("first", "revised")
        ]
        self.patch, self.result, self.other = [Path(tmp.name) / x for x in "pab"]
        self.keys = ["station", "day"]
        self.n = make_patch(self.before, self.after, self.keys, self.patch)

    def compare(self, a, b):
        self.assertEqual(len(list(report(a, b, self.keys, {}))), 1)

    def test_tolerances(self):
        r = list(report(self.before, self.after, self.keys, tolerance(["rain=0.01"])))
        self.assertEqual((r[-1]["changed"], r[-1]["suppressed_cells"]), (1, 1))
        self.assertEqual(r[0]["cells"]["note"][1], "new\ngauge")
        self.assertEqual(self.n, 4)

    def test_roundtrip(self):
        apply(self.before, self.patch, self.result)
        self.compare(self.result, self.after)
        apply(self.result, self.patch, self.other, reverse=True)
        self.compare(self.before, self.other)

    def test_invalid_key(self):
        for key in [["day"], ["station", "station"], [], ["missing"]]:
            with self.assertRaises(ValueError):
                make_patch(self.before, self.after, key, self.result)

    def test_partial_patch_preserves_destination(self):
        self.result.write_text("unchanged")
        self.patch.write_text("\n".join(self.patch.read_text().splitlines()[:-1]))
        with self.assertRaises(ValueError):
            apply(self.before, self.patch, self.result)
        self.assertEqual(self.result.read_text(), "unchanged")

    def test_wrong_input(self):
        with self.assertRaises(ValueError):
            apply(self.after, self.patch, self.result)
        self.assertFalse(self.result.exists())

    def test_protect_inputs(self):
        with self.assertRaises(ValueError):
            apply(self.before, self.patch, self.patch)

    def test_wrong_old_value(self):
        lines = self.patch.read_text().splitlines()
        change = json.loads(lines[1])
        change["old"]["rain"] = "10"
        lines[1] = json.dumps(change)
        self.patch.write_text("\n".join(lines))
        with self.assertRaisesRegex(ValueError, "old value"):
            apply(self.before, self.patch, self.result)

    def test_reject_bad_tolerance(self):
        for arg in ["rain=-1", "rain=NaN", "x=oops", "bad"]:
            with self.assertRaises(ValueError):
                tolerance([arg])
        with self.assertRaises(ValueError):
            list(report(self.before, self.after, self.keys, tolerance(["day=0"])))

    def test_malformed_csv(self):
        for text in [
            "station,day\n,1",
            "station,day\n1",
            "station,day,day\n1,2,2",
            'station,day\n1,"a',
        ]:
            self.other.write_text(text)
            with self.assertRaises((csv.Error, ValueError)):
                make_patch(self.before, self.other, self.keys, self.patch)

    def test_random_snapshots(self):
        rng = random.Random(44)
        a, b = self.other, self.result
        for _ in range(25):
            for f in (a, b):
                with f.open("w", newline="") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(["station", "day", "note"])
                    for i in rng.sample(range(80), rng.randrange(80)):
                        writer.writerow(
                            [
                                i % 4,
                                i // 4,
                                rng.choice(["", ",", "Ж", "a\rb", '""', "\n"]),
                            ]
                        )
            make_patch(a, b, self.keys, self.patch)
            export = self.patch.parent / "export"
            apply(a, self.patch, export)
            self.compare(export, b)


class Precision(unittest.TestCase):
    def test_scientific_boundary(self):
        from decimal import Decimal
        from keydiff.report import near

        for power in (40, 500, 70000):
            self.assertFalse(near("1", f"-1e-{power}", Decimal(1)))
            self.assertTrue(near("1", f"1e-{power}", Decimal(1)))
            self.assertFalse(near(f"-1e-{power}", "1", Decimal(1)))
            self.assertFalse(near("0", f"1e-{power}", Decimal(0)))

    def test_fraction_reference(self):
        from fractions import Fraction
        from decimal import Decimal
        from keydiff.report import near

        rng = random.Random(18)
        for _ in range(500):
            a, b, e = [
                f"{rng.randint(-1000, 1000)}e{rng.randint(-100, 100)}" for _ in range(3)
            ]
            eps = Decimal(e).copy_abs()
            self.assertEqual(
                near(a, b, eps), abs(Fraction(a) - Fraction(b)) <= Fraction(eps)
            )
