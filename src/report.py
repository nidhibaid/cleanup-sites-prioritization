"""Step 4: summarise how stable the ranking is across the scenarios, and draw a map.

Reads data/outputs/site_scores.csv (from scoring.py). Writes ranking_summary.csv and priority_map.png there.
"""
import os
import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd

import config as cg
from sites import load_project_area

TOP_FRACTION = 0.10     # "high priority" = top 10% of sites in a scenario


def add_stability(scores):
    """How often each site is high priority, and its best and worst rank across scenarios."""
    n_scenarios = len(cg.scenarios)
    rank_columns = [f"rank_{i}" for i in range(1, n_scenarios + 1)]
    top_n = round(len(scores) * TOP_FRACTION)
    scores = scores.copy()
    scores["scenarios_in_top"] = (scores[rank_columns] <= top_n).sum(axis=1)
    scores["best_rank"] = scores[rank_columns].min(axis=1)
    scores["worst_rank"] = scores[rank_columns].max(axis=1)
    return scores, top_n


def draw_map(scores, path):
    sites = gpd.GeoDataFrame(scores, geometry=gpd.points_from_xy(scores["LONGITUDE"], scores["LATITUDE"]), crs=4326)
    sites = sites.to_crs(cg.CRS_PROJ)
    area = load_project_area()
    buffer = area.buffer(cg.BUFFER_FT).union_all()

    n = len(cg.scenarios)
    fig, axes = plt.subplots(1, 2, figsize=(16, 9))
    panels = [("mean_rank", f"Mean rank over {n} scenarios (1 = highest priority)", "viridis_r"),
              ("scenarios_in_top", f"Scenarios (of {n}) where site is in top {TOP_FRACTION:.0%}", "YlOrRd")]
    for ax, (column, title, cmap) in zip(axes, panels):
        gpd.GeoSeries([buffer], crs=cg.CRS_PROJ).boundary.plot(ax=ax, color="grey", linestyle="--", linewidth=1)
        area.plot(ax=ax, color="none", edgecolor="black", linewidth=1.5)
        sites.sort_values(column, ascending=(column != "mean_rank")).plot(
            ax=ax, column=column, cmap=cmap, markersize=35, edgecolor="black", linewidth=0.3, legend=True,
            legend_kwds={"shrink": 0.6})
        ax.set_title(title)
        ax.set_axis_off()
    fig.suptitle(f"Contaminated site priority (dashed line = {cg.BUFFER_FT:,} ft buffer, solid = project area)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    scores = pd.read_csv(os.path.join(cg.OUTPUTS, "site_scores.csv"))
    scores, top_n = add_stability(scores)
    columns = ["GLOBAL_ID", "SITE NAME", "STATUS", "community", "survey_rank_1", "survey_rank_2", "survey_rank_3",
               "mean_rank", "best_rank", "worst_rank", "scenarios_in_top"]
    summary = scores.sort_values(["mean_rank"])[columns]
    summary.to_csv(os.path.join(cg.OUTPUTS, "ranking_summary.csv"), index=False)

    print(f"Top {top_n} sites ({TOP_FRACTION:.0%}) per scenario. Number of scenarios each site is in the top group:")
    print(scores["scenarios_in_top"].value_counts().sort_index(ascending=False).to_string())
    print("\nTop 15 by mean rank:")
    print(summary.head(15).to_string(index=False))

    draw_map(scores, os.path.join(cg.OUTPUTS, "priority_map.png"))
    print(f"\nwrote ranking_summary.csv and priority_map.png to {cg.OUTPUTS}")


if __name__ == "__main__":
    main()
