"""Step 3: combine the factor scores into a total score for each of the 8 robustness scenarios.

total score = sum over factors of (weight x normalized score). Missing scores are replaced by the
scenario's no-data value (0 or 1). Run `uv run scoring.py` to write data/outputs/site_scores.csv.
"""
import os
import pandas as pd
import config as cg


def score_sites(factors):
    """Add score_1..score_8 and rank_1..rank_8 (rank 1 = highest priority), plus mean_rank."""
    result = factors.copy()
    for i, (label, no_data_value, weights) in enumerate(cg.scenarios, start=1):
        total = 0
        for factor, weight in weights.items():
            total = total + weight * factors[f"{factor}_score"].fillna(no_data_value)
        result[f"score_{i}"] = total.round(2)
        result[f"rank_{i}"] = result[f"score_{i}"].rank(ascending=False, method="min").astype(int)
    rank_columns = [f"rank_{i}" for i in range(1, len(cg.scenarios) + 1)]
    result["mean_rank"] = result[rank_columns].mean(axis=1).round(1)
    return result


def main():
    factors = pd.read_csv(os.path.join(cg.INTERIM, "site_factors.csv"))
    missing = [f for f in cg.factor_category if f"{f}_score" not in factors]
    if missing:
        raise KeyError(f"No score column for {missing}. Add the layer to LAYERS in config.py, "
                       f"or remove the factor from factor_category.")
    scores = score_sites(factors)
    os.makedirs(cg.OUTPUTS, exist_ok=True)
    out = os.path.join(cg.OUTPUTS, "site_scores.csv")
    scores.sort_values("mean_rank").to_csv(out, index=False)
    print(f"wrote {len(scores)} sites to {out}")
    print(scores.sort_values("mean_rank")[["SITE NAME", "STATUS", "score_1", "mean_rank"]].head(10).to_string())


if __name__ == "__main__":
    main()
