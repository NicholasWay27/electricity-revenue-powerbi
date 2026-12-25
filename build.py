"""Build an offline Power BI project from the paired commercial electricity snapshot."""

import calendar
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FOLDER = ROOT / "powerbi"
REPORT = FOLDER / "Revenue.Report"
MODEL = FOLDER / "Revenue.SemanticModel"
BASE = "https://developer.microsoft.com/json-schemas/fabric/"
DEFS = "item/report/definition/"
SCHEMAS = {
    "pbip": "pbip/pbipProperties/1.0.0",
    "pbir": "item/report/definitionProperties/2.0.0",
    "pbism": "item/semanticModel/definitionProperties/1.0.0",
    "report": DEFS + "report/2.0.0",
    "page": DEFS + "page/2.0.0",
    "pages": DEFS + "pagesMetadata/1.0.0",
    "visual": DEFS + "visualContainer/2.1.0",
    "version": DEFS + "versionMetadata/1.0.0",
}


def write(path, kind, **obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    if kind:
        obj = {"$schema": BASE + SCHEMAS[kind] + "/schema.json", **obj}
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


def ident(text):
    return hashlib.sha256(text.encode()).hexdigest()[:20]


CASH = '"$"#,0.0;("$"#,0.0);"$"0.0'
PCT = "0.0%;(0.0%);0.0%"
PRICE = '"$"#,0.00'
MEASURES = [
    ("2024 revenue", "SUM(Sales[Revenue24]) / 1000000", CASH),
    ("2025 revenue", "SUM(Sales[Revenue25]) / 1000000", CASH),
    ("Change", "[2025 revenue] - [2024 revenue]", CASH),
    ("Growth", "DIVIDE([Change], [2024 revenue])", PCT),
    ("2024 price", "DIVIDE(SUM(Sales[Revenue24]), SUM(Sales[MWh24]))", PRICE),
    ("2025 price", "DIVIDE(SUM(Sales[Revenue25]), SUM(Sales[MWh25]))", PRICE),
    (
        "Volume growth",
        "DIVIDE(SUM(Sales[MWh25]) - SUM(Sales[MWh24]), SUM(Sales[MWh24]))",
        PCT,
    ),
    (
        "Price effect",
        "SUMX(Sales, (DIVIDE(Sales[Revenue25], Sales[MWh25]) - DIVIDE(Sales[Revenue24], Sales[MWh24])) * (Sales[MWh25] + Sales[MWh24]) / 2) / 1000000",
        CASH,
    ),
    (
        "Volume effect",
        "SUMX(Sales, (Sales[MWh25] - Sales[MWh24]) * (DIVIDE(Sales[Revenue25], Sales[MWh25]) + DIVIDE(Sales[Revenue24], Sales[MWh24])) / 2) / 1000000",
        CASH,
    ),
    (
        "Check USD",
        "ROUND(([Change] - [Price effect] - [Volume effect]) * 1000000, 2)",
        PRICE,
    ),
]


def table(name, spec, rows):
    # Inline Power Query values allow a first refresh without paths, gateways or credentials.
    fields = ", ".join(
        k + "=" + ("text" if t == "string" else "number") for k, t in spec
    )
    expr = ["let", "    Source = #table(type table [" + fields + "], {"]
    expr += [
        "        {"
        + ", ".join(json.dumps(v) for v in row)
        + "}"
        + ("," if i + 1 < len(rows) else "")
        for i, row in enumerate(rows)
    ]
    expr += ["    })", "in", "    Source"]
    cols = []
    for k, t in spec:
        col = {"name": k, "dataType": t, "sourceColumn": k, "summarizeBy": "none"}
        if name == "Sales" or k == "Period":
            col["isHidden"] = True
        if k == "Month":
            col["sortByColumn"] = "Period"
        cols.append(col)
    result = {
        "name": name,
        "columns": cols,
        "partitions": [
            {
                "name": name,
                "mode": "import",
                "source": {"type": "m", "expression": expr},
            }
        ],
    }
    if name == "Sales":
        result["measures"] = [
            {"name": n, "expression": e, "formatString": f} for n, e, f in MEASURES
        ]
    return result


def model(rows):
    markets = sorted({(r["State"], r["Region"]) for r in rows})
    periods = [
        [m, calendar.month_abbr[m], "Q" + str((m - 1) // 3 + 1)] for m in range(1, 13)
    ]
    metrics = ["Revenue24", "MWh24", "Revenue25", "MWh25"]
    facts = [
        [r["State"], int(r["Month"])] + [float(r[k]) for k in metrics] for r in rows
    ]
    assert (
        len(facts) == len({(r[0], r[1]) for r in facts}) == 612 and len(markets) == 51
    )
    assert all(min(r[2:]) > 0 for r in facts)
    tables = [
        table("Market", [("State", "string"), ("Region", "string")], markets),
        table(
            "CalendarMonth",
            [("Period", "int64"), ("Month", "string"), ("Quarter", "string")],
            periods,
        ),
        table(
            "Sales",
            [("State", "string"), ("Period", "int64")]
            + [(k, "double") for k in metrics],
            facts,
        ),
    ]
    rels = [
        {
            "name": "SalesTo" + t,
            "fromTable": "Sales",
            "fromColumn": k,
            "toTable": t,
            "toColumn": k,
            "crossFilteringBehavior": "oneDirection",
        }
        for t, k in [("Market", "State"), ("CalendarMonth", "Period")]
    ]
    write(
        MODEL / "model.bim",
        None,
        name="Revenue",
        compatibilityLevel=1601,
        model={
            "culture": "en-US",
            "sourceQueryCulture": "en-US",
            "tables": tables,
            "relationships": rels,
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
        },
    )
    write(MODEL / "definition.pbism", "pbism", version="1.0", settings={})
    write(
        FOLDER / "Revenue.pbip",
        "pbip",
        version="1.0",
        artifacts=[{"report": {"path": "Revenue.Report"}}],
        settings={"enableAutoRecovery": True},
    )
    write(
        REPORT / "definition.pbir",
        "pbir",
        version="4.0",
        datasetReference={"byPath": {"path": "../Revenue.SemanticModel"}},
    )


def lit(x):
    if isinstance(x, str):
        v = "'" + x.replace("'", "''") + "'"
    elif isinstance(x, bool):
        v = str(x).lower()
    else:
        v = str(x) + "D"
    return {"expr": {"Literal": {"Value": v}}}


def color(c):
    return {"solid": {"color": lit(c)}}


def props(**kw):
    return [{"properties": kw}]


def field(k):
    t = {
        "State": "Market",
        "Region": "Market",
        "Month": "CalendarMonth",
        "Quarter": "CalendarMonth",
    }.get(k, "Sales")
    typ = "Measure" if t == "Sales" else "Column"
    return {typ: {"Expression": {"SourceRef": {"Entity": t}}, "Property": k}}


def proj(k):
    f = field(k)
    t = next(iter(f.values()))["Expression"]["SourceRef"]["Entity"]
    p = {"field": f, "queryRef": t + "." + k, "nativeQueryRef": k}
    if t != "Sales":
        p["active"] = True
    return p


INK = "#133452"
MUTED = "#49657A"
GREEN = "#087D72"
BLUE = "#3966B0"
BG = "#EDF3F6"


class Page:
    def __init__(self, title):
        self.name = ident(title)
        self.folder = REPORT / "definition/pages" / self.name
        self.z = 0
        write(
            self.folder / "page.json",
            "page",
            name=self.name,
            displayName=title,
            displayOption="FitToPage",
            width=1280,
            height=800,
            objects={"background": props(color=color(BG), transparency=lit(0))},
        )

    def visual(self, v, x, y, w, h, title="", bg="#FFFFFF"):
        self.z += 1
        n = ident(self.name + str(self.z))
        container = {
            "background": props(show=lit(True), color=color(bg), transparency=lit(0)),
            "border": props(show=lit(False)),
            "visualHeader": props(show=lit(False)),
        }
        if title:
            container["title"] = props(
                show=lit(True),
                text=lit(title),
                fontColor=color(INK),
                fontSize=lit(12),
                bold=lit(True),
                alignment=lit("left"),
            )
        v["visualContainerObjects"] = container
        v["drillFilterOtherVisuals"] = True
        write(
            self.folder / "visuals" / n / "visual.json",
            "visual",
            name=n,
            position={
                "x": x,
                "y": y,
                "width": w,
                "height": h,
                "z": self.z * 1000,
                "tabOrder": self.z * 1000,
            },
            visual=v,
        )

    def box(self, x, y, w, h, lines, bg=INK):
        paragraphs = [
            {
                "textRuns": [
                    {
                        "value": text,
                        "textStyle": {
                            "fontSize": str(size) + "pt",
                            "fontFamily": "Segoe UI",
                            "fontWeight": weight,
                            "color": c,
                        },
                    }
                ]
            }
            for text, size, c, weight in lines
        ]
        self.visual(
            {
                "visualType": "textbox",
                "objects": {"general": props(paragraphs=paragraphs)},
            },
            x,
            y,
            w,
            h,
            bg=bg,
        )

    def data(self, typ, x, y, w, h, title, roles, objects=None, sort=None):
        query = {
            "queryState": {
                k: {"projections": [proj(f) for f in values]}
                for k, values in roles.items()
            }
        }
        if typ == "tableEx":
            for item in query["queryState"]["Values"]["projections"]:
                item.pop("active", None)
        if sort:
            query["sortDefinition"] = {
                "sort": [{"field": field(sort[0]), "direction": sort[1]}]
            }
        self.visual(
            {"visualType": typ, "query": query, "objects": objects or {}},
            x,
            y,
            w,
            h,
            title,
        )

    def header(self, headline):
        self.box(
            0,
            0,
            1280,
            94,
            [
                (
                    "  GRID  /  2025     •     COMMERCIAL ELECTRICITY     /     U.S. EIA",
                    10,
                    "#88E4D0",
                    "bold",
                ),
                ("  " + headline, 23, "#FFFFFF", "bold"),
            ],
        )
        for i, k in enumerate(["Region", "State", "Quarter"]):
            self.data(
                "slicer",
                22 + 418 * i,
                108,
                399,
                75,
                "",
                {"Values": [k]},
                {
                    "data": props(mode=lit("Dropdown")),
                    "selection": props(
                        singleSelect=lit(False), selectAllCheckboxEnabled=lit(True)
                    ),
                    "header": props(show=lit(True), text=lit(k)),
                },
            )

    def cards(self, fields):
        for i, (k, label, c) in enumerate(fields):
            self.data(
                "card",
                22 + 314 * i,
                197,
                294,
                116,
                label,
                {"Values": [k]},
                {
                    "labels": props(
                        color=color(c), fontSize=lit(26), labelDisplayUnits=lit(1)
                    ),
                    "categoryLabels": props(show=lit(False)),
                },
            )

    def foot(self, s):
        self.box(22, 746, 1236, 42, [(s, 11, MUTED, "normal")], BG)


def report():
    path = REPORT / "definition"
    write(path / "version.json", "version", version="2.0.0")
    write(
        path / "report.json",
        "report",
        themeCollection={
            "baseTheme": {
                "name": "CY24SU10",
                "reportVersionAtImport": "5.59",
                "type": "SharedResources",
            }
        },
    )
    p = Page("01   Revenue drivers")
    p.header("What drove the change in revenue?")
    p.cards(
        [
            ("2025 revenue", "2025 REVENUE  /  $M", INK),
            ("Growth", "YEAR-OVER-YEAR CHANGE", INK),
            ("Price effect", "PRICE EFFECT  /  $M", GREEN),
            ("Volume effect", "VOLUME EFFECT  /  $M", BLUE),
        ]
    )
    series = ["Price effect", "Volume effect"]

    def bars():
        return {
            "legend": props(show=lit(True), position=lit("Top"), showTitle=lit(False)),
            "dataPoint": [
                {
                    "properties": {"fill": color(c)},
                    "selector": {"metadata": "Sales." + k},
                }
                for c, k in zip([GREEN, BLUE], series)
            ],
            "categoryAxis": props(showAxisTitle=lit(False)),
            "valueAxis": props(showAxisTitle=lit(False), labelDisplayUnits=lit(1)),
        }

    p.data(
        "clusteredColumnChart",
        22,
        329,
        760,
        400,
        "Monthly contributions  /  $M",
        {"Category": ["Month"], "Y": series},
        bars(),
        ("Month", "Ascending"),
    )
    p.data(
        "clusteredBarChart",
        798,
        329,
        460,
        400,
        "Regional contributions  /  $M",
        {"Category": ["Region"], "Y": series},
        bars(),
        ("Region", "Ascending"),
    )
    p.foot(
        "2025 vs 2024    /    Use the filters to narrow both charts. The next tab compares states.    •    Source: EIA-861M, final state totals."
    )
    q = Page("02   State comparison")
    q.header("Which states contributed the most?")
    q.cards(
        [
            ("Change", "REVENUE CHANGE  /  $M", INK),
            ("2025 price", "2025 PRICE  /  $ PER MWh", GREEN),
            ("Volume growth", "SALES VOLUME GROWTH", BLUE),
            ("Check USD", "UNEXPLAINED  /  USD", INK),
        ]
    )
    q.data(
        "tableEx",
        22,
        329,
        1236,
        400,
        "Commercial sales by state   /   Revenue and contributions in $M   •   Average price in $/MWh",
        {
            "Values": [
                "State",
                "Region",
                "2024 revenue",
                "2025 revenue",
                "Change",
                "Growth",
                "Price effect",
                "Volume effect",
                "2024 price",
                "2025 price",
            ]
        },
        {
            "grid": props(
                gridVertical=lit(False), gridHorizontal=lit(True), rowPadding=lit(5)
            ),
            "columnHeaders": props(
                fontColor=color(INK), bold=lit(True), fontSize=lit(11)
            ),
            "values": props(fontSize=lit(11)),
        },
        ("Change", "Descending"),
    )
    q.foot(
        "Click a column to sort. Filters apply to this tab only. Price is revenue per MWh. The two contributions should sum to revenue change."
    )
    write(
        path / "pages/pages.json",
        "pages",
        pageOrder=[p.name, q.name],
        activePageName=p.name,
    )


if __name__ == "__main__":
    with (ROOT / "data/commercial.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    model(rows)
    report()
    data = [
        [
            r["State"],
            r["Region"],
            int(r["Month"]),
            *[float(r[f]) for f in ("Revenue24", "MWh24", "Revenue25", "MWh25")],
        ]
        for r in rows
    ]
    template = (ROOT / "preview.html.in").read_text(encoding="utf8")
    html = template.replace("__DATA__", json.dumps(data, separators=(",", ":")))
    (ROOT / "dashboard.html").write_text(html, encoding="utf8", newline="\n")
