"""Run the whole pipeline: prepare layers -> select sites -> factors -> scores -> report.

Run from the repo root:  uv run main.py
Settings are in src/config.py. Results are written to data/outputs/.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import factors
import layers
import report
import scoring
import sites


def main():
    layers.prepare()
    sites.main()
    factors.main()
    scoring.main()
    report.main()


if __name__ == "__main__":
    main()
