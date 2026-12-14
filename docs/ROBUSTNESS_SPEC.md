# Robustness spec

Date updated: 2026-12-14

**Purpose:** decide which method choices to keep, before any survey weights are applied. The old 8 weight
scenarios are not part of this test, because the community sets the weights.

**Order:** robustness test -> choose the settings -> pre-community ranking -> post-community ranking (survey Method 1).

## Variables

| Variable | Options tested | Sites it can affect |
|---|---|---|
| A. Multiple sites nearby: distance | 250 ft, 1,000 ft | Sites with a neighbor within that distance: 195 at 250 ft, 375 at 1,000 ft (of 408) |
| B. Distance factors: school, residential, green space, Opportunity Zone | Fixed: 1 if within 1,000 ft, else 0. Graded: 0 ft = 1.0, 250 = 0.8, 500 = 0.6, 1,000 = 0.4, 2,000 = 0.2, beyond = 0 | All |
| C. Score for missing data | 0, 0.5, 1 | 23 sites with no contaminant text |
| D. Flood weight (optional) | All factors 1, or the 3 flood factors 2 and the rest 1 | All |

Everything else stays as it is in `src/config.py`. D can be switched off with `TEST_FLOOD_WEIGHT = False`.

## Reasoning for each option

These are our own arguments. None has a citation yet.

- **250 ft:** roughly the next property or the same block, where sites could plausibly share soil or groundwater
  contamination. It splits the sites about in half, so it helps tell them apart.
- **1,000 ft:** a few blocks, closer to the total burden on a neighborhood. But 92% of sites have a neighbor that
  close, so nearly every site gets the point.
- **Fixed 1,000 ft:** simple to explain. But 10 ft and 990 ft score the same, and 1,001 ft scores 0.
- **Graded distance:** closer counts more, with no single cliff. It needs five cutoffs to be justified instead of one.
- **Missing = 0:** assumes no risk, so poorly documented sites can be overlooked.
- **Missing = 1:** assumes the highest risk, so a site can rank high only because its data are missing.
- **Missing = 0.5:** a middle value that avoids both extremes, but it isn't a measurement either.
- **Flood weight 2:** checks that weights can change the ranking at all, which is the reason to ask the community for them.

## Runs and comparisons

- Run every combination: 2 x 2 x 3 = 12 runs, or 24 with D.
- For each variable, compare pairs of runs that differ **only** in that variable. A, B and C are compared with all
  weights at 1. D is compared across all 12 settings.
- Score = sum of weight x factor score. Rank 1 is the highest priority, and ties share a rank.
- Priority group = rank 41 or better (top 10% of 408). Ties at the cutoff can make the group larger than 41.

For each pair, report the sites that enter and leave the priority group, the rank correlation, and the typical
(median) and largest rank change.

## How to read the result

- **4 or fewer sites leave on average (about 10% of 41):** the choice matters little. Keep the option that is easiest to defend.
- **More than 4 leave:** the choice matters. Pick by the reasoning above, and report the effect in the paper.

The test shows how much a choice matters, not which option is correct. The final choice is ours.
The 4-site line is a proposed rule of thumb.

## Missing Santa Clara data - fixed 2026-12-14

The 31 sites in Palo Alto fell outside the San Mateo groundwater layer and were counted as missing data. The layer now
includes Santa Clara County, so every site has a groundwater depth.

## Outputs

`src/robustness.py` writes to `data/outputs/robustness/`, with a dated copy in `data/runs/`.

## Settings chosen after the runs (2026-12-13)

250 ft for multiple sites, graded distance, missing data = 0.5, all weights 1 before community input. Used by
`src/final_rankings.py`. The robustness test still covers every option above.
