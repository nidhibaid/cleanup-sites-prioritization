"""Step 3: combine the factor scores into a total score for each survey method and each of the 8 robustness scenarios.

total score = sum over factors of (weight x normalized score). Missing scores are replaced by the
scenario's no-data value (0 or 1). Run `uv run scoring.py` to write:
  data/interim/scenario_factor_scores.csv   each factor's weighted score in each scenario, before summing
  data/interim/survey_factor_scores.csv     the same, for each set of community survey weights
  data/outputs/site_scores.csv              total score and rank per scenario, the mean rank,
                                            and the score and rank with each set of community survey weights
"""
import os
import pandas as pd
import config as cg


def scenario_scores(factors, scenarios=cg.scenarios):
    """Each factor's weighted score in each scenario: one row per site per scenario.

    weighted score = weight x normalized score, with missing scores replaced by the scenario's no-data value.
    `total` is the sum across the factor columns.
    """
    tables = []
    for i, (label, no_data_value, weights) in enumerate(scenarios, start=1):
        table = factors[["GLOBAL_ID", "SITE NAME"]].copy()
        table["scenario"] = i
        table["weighting"] = label
        table["no_data_value"] = no_data_value
        for factor, weight in weights.items():
            table[factor] = weight * factors[f"{factor}_score"].fillna(no_data_value)
        table["total"] = table[list(weights)].sum(axis=1).round(3)
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


def score_sites(factors, by_scenario=None):
    """Add score_1..score_N and rank_1..rank_N (rank 1 = highest priority), plus mean_rank."""
    by_scenario = scenario_scores(factors) if by_scenario is None else by_scenario
    result = factors.copy()
    for i in range(1, len(cg.scenarios) + 1):
        result[f"score_{i}"] = by_scenario.loc[by_scenario["scenario"] == i, "total"].to_numpy()
        result[f"rank_{i}"] = result[f"score_{i}"].rank(ascending=False, method="min").astype(int)
    rank_columns = [f"rank_{i}" for i in range(1, len(cg.scenarios) + 1)]
    result["mean_rank"] = result[rank_columns].mean(axis=1).round(1)
    return add_survey_ranks(result)


def survey_scenarios():
    """The three survey methods, in the same form as config.scenarios. Missing scores count as 0."""
    return [(f"Survey method {i + 1}", 0, {f: cg.survey_weights[f][i] for f in cg.factor_category}) for i in range(3)]


def add_survey_ranks(scores):
    """Add survey_score_1..3 and survey_rank_1..3, one per survey weighting method."""
    by_method = scenario_scores(scores, survey_scenarios())
    for i in (1, 2, 3):
        scores[f"survey_score_{i}"] = by_method.loc[by_method["scenario"] == i, "total"].to_numpy()
        scores[f"survey_rank_{i}"] = scores[f"survey_score_{i}"].rank(ascending=False, method="min").astype(int)
    return scores


def main():
    factors = pd.read_csv(os.path.join(cg.INTERIM, "site_factors.csv"))
    missing = [f for f in cg.factor_category if f"{f}_score" not in factors]
    if missing:
        raise KeyError(f"No score column for {missing}. Add the layer to LAYERS in config.py, "
                       f"or remove the factor from factor_category.")
    by_scenario = scenario_scores(factors)
    by_scenario.to_csv(os.path.join(cg.INTERIM, "scenario_factor_scores.csv"), index=False)
    scenario_scores(factors, survey_scenarios()).to_csv(os.path.join(cg.INTERIM, "survey_factor_scores.csv"), index=False)
    scores = score_sites(factors, by_scenario)
    os.makedirs(cg.OUTPUTS, exist_ok=True)
    out = os.path.join(cg.OUTPUTS, "site_scores.csv")
    scores.sort_values("mean_rank").to_csv(out, index=False)
    print(f"wrote {len(scores)} sites to {out}")
    print(scores.sort_values("mean_rank")[["SITE NAME", "STATUS", "score_1", "mean_rank"]].head(10).to_string())


if __name__ == "__main__":
    main()
