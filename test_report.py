"""Cross-check the two views against final EIA totals using decimal arithmetic."""

import csv
import json
import unittest
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POWER = ROOT / "powerbi"


def effects(row):
    a, b, c, d = map(D, row[3:])
    # Average the two orderings of a change-one-input-at-a-time bridge.
    price_first = c / d * b - a
    price_last = c - a / b * d
    price = (price_first + price_last) / 2
    volume = (d - b) * (c / d + a / b) / 2
    return c - a, price, volume


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "data/commercial.csv").open(encoding="utf8") as f:
            cls.rows = list(csv.reader(f))[1:]
        path = POWER / "Revenue.SemanticModel/model.bim"
        cls.model = json.loads(path.read_bytes())["model"]

    def test_coverage_and_controls(self):
        rows = self.rows
        states = {r[0] for r in rows}
        self.assertEqual(len(states), 51)
        self.assertEqual(len(rows), 612)
        self.assertEqual(
            {(r[0], int(r[2])) for r in rows},
            {(s, m) for s in states for m in range(1, 13)},
        )
        self.assertEqual(sum(int(r[3]) for r in rows), 185043225768)
        self.assertEqual(sum(int(r[5]) for r in rows), 200946541385)
        self.assertEqual(sum(effects(r)[0] for r in rows if int(r[2]) <= 3), 3487891936)
        for row in rows:
            self.assertGreater(min(map(D, row[3:])), 0)
            delta, price, volume = effects(row)
            self.assertLess(abs(delta - price - volume), D("0.00001"))

    def test_results_in_millions(self):
        for state, expected in [
            (None, (15903.3, 10570.4, 5332.9)),
            ("TX", (915.1, 19.9, 895.2)),
            ("PA", (754.6, 551.4, 203.3)),
            ("NY", (1799.1, 1586.1, 213.0)),
        ]:
            sample = [effects(r) for r in self.rows if not state or r[0] == state]
            actual = tuple(round(float(sum(x) / 1000000), 1) for x in zip(*sample))
            self.assertEqual(actual, expected, state)

    def test_embedded_snapshots(self):
        html = (ROOT / "dashboard.html").read_text(encoding="utf8")
        dataset = json.loads(html.split("const raw=")[1].split(";")[0])
        records = [
            [s, region, int(m), *map(float, nums)] for s, region, m, *nums in self.rows
        ]
        self.assertEqual(dataset, records)
        tables = {t["name"]: t for t in self.model["tables"]}
        self.assertEqual(len(tables["Sales"]["measures"]), 10)
        self.assertEqual(len(self.model["relationships"]), 2)
        lines = tables["Sales"]["partitions"][0]["source"]["expression"]
        fact = [
            json.loads(line.strip().rstrip(",").replace("{", "[").replace("}", "]"))
            for line in lines[2:-3]
        ]
        self.assertEqual(fact, [[r[0], *r[2:]] for r in records])

    def test_visual_fields(self):
        fields = {
            (t["name"], f["name"])
            for t in self.model["tables"]
            for k in ("columns", "measures")
            for f in t.get(k, [])
        }
        pages = POWER / "Revenue.Report/definition/pages"
        self.assertEqual(len(list(pages.glob("*/page.json"))), 2)
        files = list(pages.rglob("visual.json"))
        self.assertEqual(len(files), 21)
        for path in files:
            visual = json.loads(path.read_bytes())["visual"]
            for role in visual.get("query", {}).get("queryState", {}).values():
                for p in role["projections"]:
                    field = next(iter(p["field"].values()))
                    entity = field["Expression"]["SourceRef"]["Entity"]
                    self.assertIn((entity, field["Property"]), fields)
                    if visual["visualType"] == "tableEx":
                        # Mixed active flags can silently suppress the numeric columns.
                        self.assertNotIn("active", p)


if __name__ == "__main__":
    unittest.main()
