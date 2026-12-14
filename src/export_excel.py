"""Optional: rebuild the scoring in Excel, with formulas, to check the code by hand.

Run from the repo root after the main pipeline:  uv run src/export_excel.py
Writes data/outputs/excel/cleanup_prioritization_<YYYY-MM-DD>.xlsx. A second run on the same day adds _v2, _v3...

The GIS values and contaminant scores are pasted from the CSV files. Everything after that (factor scores,
weighted totals, ranks) is an Excel formula. The "Check vs Code" tab counts differences from the code's results.
"""
from datetime import date

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as col

import config as cg
from scoring import survey_scenarios

FACTORS = list(cg.factor_category)
RUNS = cg.scenarios + survey_scenarios()        # runs 1-8 = scenarios, 9-11 = survey methods
TOTALS = [f"score_{i}" for i in range(1, 9)] + [f"survey_score_{i}" for i in (1, 2, 3)]
RANKS = [f"rank_{i}" for i in range(1, 9)] + [f"survey_rank_{i}" for i in (1, 2, 3)]
GIS_COLUMNS = ["school_dist_ft", "residential_dist_ft", "green_space_dist_ft", "opportunity_zone_dist_ft",
               "nearest_site_ft", "svi_value", "in_project_area", "coastal_scenario", "stormwater_score", "groundwater_depth"]

TAB_GUIDE = [   # tab, what it holds, where the code saves the same thing, tab in the September 2024 workbook
    ("Scorecard", "Score tables. Blue numbers can be edited.", "src/config.py", "Scorecard, Lookup Tables"),
    ("Weights", "Weights and no-data value for each run. Blue numbers can be edited.", "src/config.py", "Scorecard (Table 3), Site Prioritization (yellow cells)"),
    ("Site Data", "Sites and their details (pasted)", "data/interim/sites_clean.csv", "Site Data"),
    ("Site GIS", "Distances, flooding, SVI (pasted)", "data/interim/site_factors.csv", "Site GIS, Nearest Site"),
    ("SPL Flag", "Contaminant names and score (pasted)", "data/interim/site_factors.csv", "SPL Flag"),
    ("Site Prioritization", "Each factor's 0-1 score, before weights (formulas)", "data/interim/site_factors.csv, *_score columns", "Site Prioritization"),
    ("Weighted Factors", "Each factor's score x weight for one run. Change the yellow cell to pick the run (formulas)", "data/interim/scenario_factor_scores.csv, survey_factor_scores.csv", "Site Prioritization"),
    ("RobustnessSummary", "Totals and ranks for every run (formulas)", "data/outputs/site_scores.csv, ranking_summary.csv", "RobustnessSummary - WeightAdj"),
    ("Code Results", "The code's totals and ranks (pasted)", "data/outputs/site_scores.csv", "none"),
    ("Code Factor Scores", "The code's 0-1 factor scores (pasted)", "data/interim/site_factors.csv", "none"),
    ("Check vs Code", "Number of sites where Excel and the code differ. All should be 0 (formulas)", "none", "none"),
    ("not included", "CRC notes, charts and contacts were added by hand", "none", "CRC REVIEW, Top Sites & Figures"),
]


def write(ws, table):
    """Write a table (header + rows) starting at A1. Missing values become empty cells."""
    ws.append(list(table.columns))
    for row in table.astype(object).where(table.notna(), None).itertuples(index=False):
        ws.append(list(row))


def lookup(tab, column, last):
    """Formula text: the value in `column` of `tab` for the GLOBAL_ID in column A of the same row."""
    return f"INDEX('{tab}'!${column}$2:${column}${last},MATCH($A{{r}},'{tab}'!$A$2:$A${last},0))"


def write_scorecard(ws):
    """Score tables side by side. Returns the address of each table's two columns."""
    tables = {
        "status": list(cg.cleanup_status_scores.items()),
        "distance": cg.distance_scores + [(10**9, 0)],
        "svi": cg.svi_scores,
        "coastal": [(name, score) for name, _, score in cg.coastal_scenarios],
        "groundwater": list(cg.groundwater_scores.items()),
        "nearby": [(cg.MULTIPLE_SITES_FT, 1)],
    }
    headers = {"status": "Cleanup status", "distance": "Distance up to (ft)", "svi": "SVI up to",
               "coastal": "Coastal flooding", "groundwater": "Depth to groundwater", "nearby": "Another site within (ft)"}
    where = {}
    for n, (name, rows) in enumerate(tables.items()):
        a, b = col(3 * n + 1), col(3 * n + 2)
        ws[f"{a}1"], ws[f"{b}1"] = headers[name], "Score"
        for r, (key, score) in enumerate(rows, start=2):
            ws[f"{a}{r}"], ws[f"{b}{r}"] = key, score
            ws[f"{b}{r}"].font = Font(name="Arial", size=10, color="0000FF")
        where[name] = [f"Scorecard!${c}$2:${c}${len(rows) + 1}" for c in (a, b)]
    return where


def factor_formulas(where, last):
    """One Excel formula per factor. {r} is the row number."""
    gis = {name: lookup("Site GIS", col(i + 3), last) for i, name in enumerate(GIS_COLUMNS)}

    def up_to(value, table):        # first table row whose upper limit is >= value
        limits, scores = where[table]
        return f'INDEX({scores},COUNTIF({limits},"<"&{value})+1)'

    def match(value, table, otherwise):
        keys, scores = where[table]
        return f"IFERROR(INDEX({scores},MATCH({value},{keys},0)),{otherwise})"

    contaminant = lookup("SPL Flag", "F", last)
    formulas = {f: up_to(gis[f"{f}_dist_ft"], "distance") for f in cg.distance_factors}
    formulas.update({
        "cleanup_status": match("TRIM($C{r})", "status",
                                match('SUBSTITUTE(LOWER(TRIM($C{r}))," - land use restrictions","")', "status", '""')),
        "multiple_sites": f"IF({gis['nearest_site_ft']}<={where['nearby'][0].split(':')[0]},1,0)",
        "contaminant": f'IF({contaminant}="","",{contaminant})',
        "svi": f'IF({gis["svi_value"]}="","",{up_to(gis["svi_value"], "svi")})',
        "community": gis["in_project_area"],
        "coastal": match(gis["coastal_scenario"], "coastal", 0),
        "stormwater": gis["stormwater_score"],
        "groundwater": match(gis["groundwater_depth"], "groundwater", 0),
    })
    return formulas


def style(ws):
    for row in ws.iter_rows():
        for cell in row:
            color = cell.font.color.rgb if cell.font.color and cell.font.color.type == "rgb" else "000000"
            cell.font = Font(name="Arial", size=10, color=color)
    for cell in ws[1]:
        cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="2F5D50")
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[cell.column_letter].width = 16
    ws.freeze_panes = "A2"


def build(path):
    """Write the workbook to `path`, from the current results."""
    ids = {"GLOBAL_ID": str}
    sites = pd.read_csv(cg.INTERIM / "sites_clean.csv", dtype=ids)
    results = pd.read_csv(cg.OUTPUTS / "site_scores.csv", dtype=ids)     # sorted by mean rank
    sites = sites.set_index("GLOBAL_ID").loc[results["GLOBAL_ID"]].reset_index()
    last = len(results) + 1
    rows = range(2, last + 1)

    book = Workbook()
    guide = book.active
    guide.title = "Read Me"
    write(guide, pd.DataFrame(TAB_GUIDE, columns=["Tab", "What it holds", "Where the code saves it", "Tab in the September 2024 workbook"]))
    where = write_scorecard(book.create_sheet("Scorecard"))

    weights = book.create_sheet("Weights")
    weights.append(["Run", "Weighting", "No-data value"] + FACTORS)
    for i, (label, no_data, w) in enumerate(RUNS, start=1):
        weights.append([i, label, no_data] + [w[f] for f in FACTORS])
        for cell in weights[i + 1][2:]:
            cell.font = Font(name="Arial", size=10, color="0000FF")

    write(book.create_sheet("Site Data"), sites)
    write(book.create_sheet("Site GIS"), results[["GLOBAL_ID", "SITE NAME"] + GIS_COLUMNS])
    write(book.create_sheet("SPL Flag"), results[["GLOBAL_ID", "SITE NAME", "SITE_TYPE", "STATUS", "contaminants", "contaminant_score"]])

    # Factor scores (0-1): columns D to O
    names = results[["GLOBAL_ID", "SITE NAME", "STATUS"]]
    first, end = col(4), col(3 + len(FACTORS))
    scores = book.create_sheet("Site Prioritization")
    write(scores, names.reindex(columns=list(names.columns) + FACTORS))
    formulas = factor_formulas(where, last)
    for j, factor in enumerate(FACTORS, start=4):
        for r in rows:
            scores.cell(r, j, "=" + formulas[factor].replace("{r}", str(r)))

    # Score x weight for the run typed in the yellow cell
    weighted = book.create_sheet("Weighted Factors")
    write(weighted, names.reindex(columns=list(names.columns) + FACTORS + ["total", None, "Run (1-11)"]))
    run_cell = f"{col(len(FACTORS) + 6)}2"
    weighted[run_cell] = 9
    weighted[run_cell].fill = PatternFill("solid", fgColor="FFFF00")
    for r in rows:
        for j in range(4, 4 + len(FACTORS)):
            c = col(j)
            score = f"'Site Prioritization'!{c}{r}"
            weighted[f"{c}{r}"] = (f"=IF({score}=\"\",INDEX(Weights!$C$2:$C${len(RUNS) + 1},${run_cell[0]}$2),{score})"
                                   f"*INDEX(Weights!{c}$2:{c}${len(RUNS) + 1},${run_cell[0]}$2)")
        weighted.cell(r, 4 + len(FACTORS), f"=ROUND(SUM({first}{r}:{end}{r}),3)")

    # Totals and ranks for every run. Same column order in "Code Results", so the two can be compared.
    columns = TOTALS + RANKS + ["mean_rank"]
    summary = book.create_sheet("RobustnessSummary")
    write(summary, names.reindex(columns=list(names.columns) + columns + ["average_score", "percent_rank"]))
    write(book.create_sheet("Code Results"), results[list(names.columns) + columns])
    n = len(RUNS)
    for r in rows:
        line = f"'Site Prioritization'!${first}{r}:${end}{r}"
        for i in range(1, n + 1):
            w = f"Weights!${first}${i + 1}:${end}${i + 1}"
            summary.cell(r, 3 + i, f'=ROUND(SUMPRODUCT({line},{w})+Weights!$C${i + 1}*SUMPRODUCT(--({line}=""),{w}),3)')
            c = col(3 + i)
            summary.cell(r, 3 + n + i, f"=RANK({c}{r},{c}$2:{c}${last})")
        summary.cell(r, 4 + 2 * n, f"=AVERAGE({col(4 + n)}{r}:{col(11 + n)}{r})").number_format = "0.0"
        average = col(5 + 2 * n)
        summary[f"{average}{r}"] = f"=ROUND(AVERAGE(D{r}:K{r}),3)"
        summary.cell(r, 6 + 2 * n, f"=PERCENTRANK({average}$2:{average}${last},{average}{r})")

    check = book.create_sheet("Check vs Code")
    check.append(["Compared", "Sites that differ"])
    write(book.create_sheet("Code Factor Scores"), results[list(names.columns) + [f"{f}_score" for f in FACTORS]])
    for j, label in enumerate(FACTORS, start=4):
        span = f"${col(j)}$2:${col(j)}${last}"
        check.append([label, f"=SUMPRODUCT(--('Site Prioritization'!{span}<>'Code Factor Scores'!{span}))"])
    for j, label in enumerate(columns, start=4):
        span = f"${col(j)}$2:${col(j)}${last}"
        allowed = 0.051 if label == "mean_rank" else 0.0005     # the code rounds mean_rank to 1 decimal
        check.append([label, f"=SUMPRODUCT(--(ABS(RobustnessSummary!{span}-'Code Results'!{span})>{allowed}))"])

    for ws in book:
        style(ws)
        for c in ("A", "B"):
            ws.column_dimensions[c].width = 26
    for c, width in zip("ABCD", (22, 60, 48, 48)):
        guide.column_dimensions[c].width = width

    book.save(path)


def main():
    folder = cg.OUTPUTS / "excel"
    folder.mkdir(parents=True, exist_ok=True)
    name, version = f"cleanup_prioritization_{date.today()}", 1
    path = folder / f"{name}.xlsx"
    while path.exists():
        version += 1
        path = folder / f"{name}_v{version}.xlsx"
    build(path)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
