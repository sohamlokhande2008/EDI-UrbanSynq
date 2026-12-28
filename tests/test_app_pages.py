"""Runs each dashboard page headlessly, so CI catches a page that crashes."""

from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
PAGES = [
    "Home.py",
    "pages/1_Baseline.py",
    "pages/2_Circuit_View.py",
    "pages/3_What_If.py",
    "pages/4_Train_Test_Benchmark.py",
]


def _app_test():
    return pytest.importorskip("streamlit.testing.v1").AppTest


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_without_error(page):
    at = _app_test().from_file(str(APP / page), default_timeout=60).run()
    assert not at.exception


def test_unavailable_source_shows_a_warning_not_a_crash():
    at = _app_test().from_file(str(APP / "pages/1_Baseline.py"), default_timeout=60).run()
    at.sidebar.selectbox[0].select("college").run()
    assert not at.exception
    assert len(at.warning) > 0


def test_bdg2_source_runs_baseline_and_calibration():
    at = _app_test().from_file(str(APP / "pages/1_Baseline.py"), default_timeout=60).run()
    at.sidebar.selectbox[0].select("bdg2").run()
    assert not at.exception
