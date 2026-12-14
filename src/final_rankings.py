"""Final rankings: before community input (every factor weighted 1) and after it (survey weights, Method 1).

Both use the FINAL_ settings in config.py. Needs data/interim/site_factors.csv (from factors.py).
Run `uv run src/final_rankings.py` from the repo root to write to data/outputs/final/:
  pre_community.csv    factor scores, total score, rank and priority flag, with equal weights
  post_community.csv   the same with survey Method 1, plus the ranks with Methods 2 and 3 for comparison
"""
import pandas as pd

import config as cg
from robustness import apply_settings, rank_sites
from scoring import survey_scenarios

OUT = cg.OUTPUTS / "final"


def final_table(factors, weights):
    """Factor scores as used (missing data filled in), total score, rank and priority flag for each site."""
    score, rank = rank_sites(factors, cg.FINAL_MULTIPLE_SITES_FT, cg.FINAL_DISTANCE_METHOD,
                             cg.FINAL_NO_DATA_SCORE, weights)
    columns = [f"{f}_score" for f in cg.factor_category]
    used = apply_settings(factors, cg.FINAL_MULTIPLE_SITES_FT, cg.FINAL_DISTANCE_METHOD)[columns]
    table = factors[["GLOBAL_ID", "SITE NAME", "STATUS", "community", "LATITUDE", "LONGITUDE"]].copy()
    table["factors_missing"] = used.isna().sum(axis=1)
    table[columns] = used.fillna(cg.FINAL_NO_DATA_SCORE)
    table["score"], table["rank"] = score, rank
    table["priority"] = rank <= round(len(factors) * cg.TOP_FRACTION)
    return table


def main():
    factors = pd.read_csv(cg.INTERIM / "site_factors.csv")
    method_1, method_2, method_3 = [weights for _, _, weights in survey_scenarios()]
    pre = final_table(factors, cg.weights_equal)
    post = final_table(factors, method_1)
    post["rank_method_2"] = final_table(factors, method_2)["rank"]
    post["rank_method_3"] = final_table(factors, method_3)["rank"]

    OUT.mkdir(parents=True, exist_ok=True)
    pre.sort_values("rank").to_csv(OUT / "pre_community.csv", index=False)
    post.sort_values("rank").to_csv(OUT / "post_community.csv", index=False)
    print(f"Priority sites: {pre['priority'].sum()} before community input, {post['priority'].sum()} after, "
          f"{(pre['priority'] & post['priority']).sum()} in both. Wrote {OUT}")


if __name__ == "__main__":
    main()
