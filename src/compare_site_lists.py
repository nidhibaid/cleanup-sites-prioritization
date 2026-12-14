"""Compare the ranking of the original 428-site list with the ranking of the current site list.

Only for the San Mateo project (needs data/inputs/baseline/Site_data_428.csv).
The original list is scored with exactly the same factors, score tables and scenarios as the current
list, so any difference comes from which sites are in the list, not from the method.

Run from src/, after the main pipeline:  python compare_site_lists.py

Writes to data/outputs/comparison/:
  site_scores_original_list.csv   the original list, scored (same columns as site_scores.csv)
  rank_comparison.csv             every site in either list: mean rank and top-group membership in each
  rank_comparison.png             mean rank in the original list vs the current list, for sites in both
"""
import os

import matplotlib.pyplot as plt
import pandas as pd

import config as cg
import sites as st
from factors import add_factors
from report import TOP_FRACTION, add_stability
from scoring import score_sites

ORIGINAL_COLUMNS = {"GLOBAL ID": "GLOBAL_ID", "Source": "SOURCE", "Potential Contaminant": "POTENTIAL_CONTAMINANT",
                    "Potentiral media": "POTENTIAL_MEDIA"}
OUT = cg.OUTPUTS / "comparison"
BLUE, INK, MUTED = "#257de0", "#191919", "#666666"


def score_original_list():
    site_list = st.load_site_list(cg.original_sites_csv, ORIGINAL_COLUMNS)
    factors = add_factors(st.select_sites(site_list=site_list)).drop(columns="geometry")
    scores, top_n = add_stability(score_sites(factors))
    return scores, top_n


def compare(old, new, old_top, new_top):
    """One row per site in either list."""
    keep = ["GLOBAL_ID", "SITE NAME", "STATUS", "community", "mean_rank", "scenarios_in_top"]
    table = old[keep].merge(new[keep], on="GLOBAL_ID", how="outer", suffixes=("_original", "_current"))
    table["SITE NAME"] = table["SITE NAME_original"].fillna(table["SITE NAME_current"])
    table["in_original"] = table["mean_rank_original"].notna()
    table["in_current"] = table["mean_rank_current"].notna()
    # Top group = top 10% by mean rank within each list (the lists have different lengths)
    table["top_original"] = table["mean_rank_original"].rank(method="min") <= old_top
    table["top_current"] = table["mean_rank_current"].rank(method="min") <= new_top
    columns = ["GLOBAL_ID", "SITE NAME", "in_original", "in_current", "mean_rank_original", "mean_rank_current",
               "top_original", "top_current", "scenarios_in_top_original", "scenarios_in_top_current",
               "STATUS_original", "STATUS_current", "community_original", "community_current"]
    return table[columns].sort_values(["mean_rank_current", "mean_rank_original"])


def draw(table, old_top, new_top, path):
    both = table[table["in_original"] & table["in_current"]]
    fig, ax = plt.subplots(figsize=(7.5, 7.5))
    limit = max(both["mean_rank_original"].max(), both["mean_rank_current"].max()) * 1.03
    ax.plot([0, limit], [0, limit], color=MUTED, linewidth=1, linestyle="--")
    ax.axvline(old_top, color=MUTED, linewidth=0.8, linestyle=":")
    ax.axhline(new_top, color=MUTED, linewidth=0.8, linestyle=":")
    ax.scatter(both["mean_rank_original"], both["mean_rank_current"], color=BLUE, s=22, alpha=0.7,
               edgecolor="white", linewidth=0.4)
    ax.annotate("same rank in both", (limit * 0.80, limit * 0.80), xytext=(-6, 6), textcoords="offset points",
                ha="right", rotation=45, fontsize=9, color=MUTED)
    ax.annotate(f"top {TOP_FRACTION:.0%}", (old_top, limit), xytext=(4, -12), textcoords="offset points", fontsize=9, color=MUTED)
    ax.set_xlim(0, limit)
    ax.set_ylim(0, limit)
    ax.set_aspect("equal")
    ax.set_xlabel("Mean rank in the original 428-site list (1 = highest priority)")
    ax.set_ylabel("Mean rank in the current list")
    ax.set_title(f"Mean rank of the {len(both)} sites that are in both lists", loc="left", color=INK)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    new, new_top = add_stability(pd.read_csv(cg.OUTPUTS / "site_scores.csv", dtype={"GLOBAL_ID": str}))
    old, old_top = score_original_list()
    old.sort_values("mean_rank").to_csv(OUT / "site_scores_original_list.csv", index=False)

    table = compare(old, new, old_top, new_top)
    table.to_csv(OUT / "rank_comparison.csv", index=False)
    draw(table, old_top, new_top, OUT / "rank_comparison.png")

    both = table[table["in_original"] & table["in_current"]]
    print(f"\noriginal list: {len(old)} sites scored (top {TOP_FRACTION:.0%} = {old_top})   "
          f"current list: {len(new)} sites (top {TOP_FRACTION:.0%} = {new_top})   in both: {len(both)}")

    # Did the factor scores of the shared sites change? (They should not, apart from neighbours.)
    old_i, new_i = old.set_index("GLOBAL_ID").loc[both["GLOBAL_ID"]], new.set_index("GLOBAL_ID").loc[both["GLOBAL_ID"]]
    changed = {f: int(((old_i[f"{f}_score"] != new_i[f"{f}_score"])
                       & ~(old_i[f"{f}_score"].isna() & new_i[f"{f}_score"].isna())).sum()) for f in cg.factor_category}
    print("shared sites whose factor score differs between the lists:", {f: n for f, n in changed.items() if n} or "none")

    print(f"rank agreement for shared sites (Spearman correlation of mean rank): "
          f"{both['mean_rank_original'].rank().corr(both['mean_rank_current'].rank()):.3f}")
    print(f"\nTop group by mean rank: {int((table.top_original & table.top_current).sum())} sites are in the top group of both lists")
    for title, mask in [("In the original top group but not the current one", table.top_original & ~table.top_current),
                        ("In the current top group but not the original one", table.top_current & ~table.top_original)]:
        print(f"\n{title}: {int(mask.sum())}")
        if mask.any():
            print(table.loc[mask, ["GLOBAL_ID", "SITE NAME", "in_original", "in_current", "mean_rank_original",
                                   "mean_rank_current"]].to_string(index=False))

    print("\nTop-group overlap in each scenario (sites in the top group of both lists):")
    for i, (label, no_data, _) in enumerate(cg.scenarios, start=1):
        top_old = set(old.loc[old[f"rank_{i}"] <= old_top, "GLOBAL_ID"])
        top_new = set(new.loc[new[f"rank_{i}"] <= new_top, "GLOBAL_ID"])
        print(f"  {i}. {label}, no data = {no_data}: {len(top_old & top_new)} shared "
              f"(original {len(top_old)}, current {len(top_new)})")
    print(f"\nwrote 3 files to {OUT}")


if __name__ == "__main__":
    main()
