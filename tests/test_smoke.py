
from pathlib import Path


def test_streamlit_entrypoint_exists():
    project_root = Path(__file__).resolve().parents[1]
    app_file = project_root / "app" / "Home.py"

    assert app_file.is_file(), "Streamlit entry point is missing"
