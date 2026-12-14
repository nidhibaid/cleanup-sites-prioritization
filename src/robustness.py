"""Robustness test: how much does each method choice change the ranking, before any survey weights?

Scores the sites with every combination of the options in config.py, then compares pairs of runs that differ
in one variable only. The design is in docs/ROBUSTNESS_SPEC.md. Needs data/interim/site_factors.csv (from factors.py).
Run `uv run src/robustness.py` from the repo root to write to data/outputs/robustness/:
  runs.csv          the settings of each run and the size of its priority group
  ranks.csv         each site's rank in every run
  comparisons.csv   one row per pair of runs that differ in one variable
  summary.csv       the comparisons averaged for each variable
"""
from itertools import combinations, product

import pandas as pd

import config as cg
from factors import distance_score
from scoring import scenario_scores

OUT = cg.OUTPUTS / "robustness"
VARIABLES = ["multiple_sites_ft", "distance_method", "no_data_score", "flood_weight"]


def apply_settings(factors, multiple_sites_ft, distance_method):
    """Recalculate the factor scores that depend on the settings being tested."""
    factors = factors.copy()
    factors["multiple_sites_score"] = (factors["nearest_site_ft"] <= multiple_sites_ft).astype(float)
    for name in cg.distance_factors:
        distance = factors[f"{name}_dist_ft"]
        if distance_method == "fixed":
            factors[f"{name}_score"] = (distance <= cg.FIXED_DISTANCE_FT).astype(float)
        else:
            factors[f"{name}_score"] = distance.map(distance_score)
    # Sites outside the groundwater layer have no depth: count them as missing data, not as 0
    factors.loc[factors["groundwater_depth"].isna(), "groundwater_score"] = float("nan")
    return factors


def rank_sites(factors, multiple_sites_ft, distance_method, no_data_score, weights):
    """Total score and rank (1 = highest priority) for one combination of settings."""
    adjusted = apply_settings(factors, multiple_sites_ft, distance_method)
    score = scenario_scores(adjusted, [("run", no_data_score, weights)])["total"]
    return score, score.rank(ascending=False, method="min").astype(int)


def compare(ranks_a, ranks_b, top_n):
    top_a, top_b = ranks_a <= top_n, ranks_b <= top_n
    change = (ranks_a - ranks_b).abs()
    return {"in_both": (top_a & top_b).sum(), "leave": (top_a & ~top_b).sum(), "enter": (top_b & ~top_a).sum(),
            "rank_correlation": round(ranks_a.corr(ranks_b), 3),
            "median_rank_change": change.median(), "max_rank_change": change.max()}


def main():
    factors = pd.read_csv(cg.INTERIM / "site_factors.csv")
    top_n = round(len(factors) * cg.TOP_FRACTION)
    weight_sets = {1: cg.weights_equal}
    if cg.TEST_FLOOD_WEIGHT:
        weight_sets[2] = cg.weights_flood_2

    runs, ranks = [], factors[["GLOBAL_ID", "SITE NAME", "STATUS", "community"]].copy()
    for settings in product(cg.TEST_MULTIPLE_SITES_FT, cg.TEST_DISTANCE_METHODS, cg.TEST_NO_DATA_SCORES, weight_sets):
        run = f"run_{len(runs) + 1}"
        _, ranks[run] = rank_sites(factors, *settings[:3], weight_sets[settings[3]])
        runs.append({"run": run, **dict(zip(VARIABLES, settings)), "priority_sites": (ranks[run] <= top_n).sum()})

    rows = []
    for a, b in combinations(runs, 2):
        changed = [v for v in VARIABLES if a[v] != b[v]]
        # compare runs that differ in one variable; the first three variables are compared at equal weights
        if len(changed) == 1 and (changed[0] == "flood_weight" or a["flood_weight"] == 1):
            v = changed[0]
            rows.append({"variable": v, "from": a[v], "to": b[v], "run_a": a["run"], "run_b": b["run"],
                         **compare(ranks[a["run"]], ranks[b["run"]], top_n)})
    comparisons = pd.DataFrame(rows)
    summary = comparisons.groupby(["variable", "from", "to"], sort=False).agg(
        pairs=("leave", "size"), mean_leave=("leave", "mean"), min_leave=("leave", "min"), max_leave=("leave", "max"),
        mean_enter=("enter", "mean"), mean_rank_correlation=("rank_correlation", "mean"),
        median_rank_change=("median_rank_change", "median"), max_rank_change=("max_rank_change", "max"),
    ).round(2).reset_index()

    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(runs).to_csv(OUT / "runs.csv", index=False)
    ranks.to_csv(OUT / "ranks.csv", index=False)
    comparisons.to_csv(OUT / "comparisons.csv", index=False)
    summary.to_csv(OUT / "summary.csv", index=False)
    print(f"{len(runs)} runs, {len(factors)} sites, priority group = rank {top_n} or better. Wrote {OUT}\n")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
