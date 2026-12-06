"""Shared pytest fixtures for UrbanSynq.

Also puts the repo root on sys.path so `import urbansynq` works in CI and
locally even if the package has not been installed with `pip install -e .`.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def hand_example() -> dict:
    """A small example worked out by hand (see tests/test_metrics.py).

    n = 5 points, p = 1, so n - p = 4.
    measured  M = [80, 90, 100, 110, 120]   mean(M) = 100
    simulated S = [72, 84, 100, 110, 120]
    M - S       = [ 8,  6,   0,   0,   0]
    sum(M - S)  = 14        sum((M - S)^2) = 64 + 36 = 100
    NMBE    = 14 / (4 * 100) * 100        = 3.5 %
    CV(RMSE) = sqrt(100 / 4) / 100 * 100  = 5.0 %
    """
    return {
        "measured": [80, 90, 100, 110, 120],
        "simulated": [72, 84, 100, 110, 120],
        "p": 1,
        "nmbe": 3.5,
        "cv_rmse": 5.0,
    }
