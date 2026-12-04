import subprocess
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "ui" / "app.py"


def test_queue_reports_api_outage(monkeypatch):
    monkeypatch.delenv("MOCK", raising=False)
    monkeypatch.setenv("API_URL", "http://127.0.0.1:1")

    app = AppTest.from_file(str(APP), default_timeout=10).run()

    assert not app.exception
    assert any("API" in error.value for error in app.error)


def test_mock_queue_shows_replay_clock_and_ranked_evidence(monkeypatch):
    monkeypatch.setenv("MOCK", "1")

    app = AppTest.from_file(str(APP)).run()

    assert not app.exception
    assert not app.error
    assert any("16:30 UTC" in banner.value and "22:30 local" in banner.value for banner in app.info)
    assert any("Crew plan tonight" in heading.value for heading in app.subheader)
    assert app.selectbox(key="queue_dma").options[0].startswith("#1 DMA-MDP-007")


def test_entry_point_runs_without_repository_on_python_path(monkeypatch, tmp_path):
    monkeypatch.setenv("MOCK", "1")
    script = (
        "import sys; from streamlit.testing.v1 import AppTest; "
        "app = AppTest.from_file(sys.argv[1], default_timeout=10).run(); "
        "assert not app.exception and not app.error; "
        "assert app.title[0].value == 'Investigation queue'"
    )

    result = subprocess.run([sys.executable, "-I", "-c", script, str(APP)], cwd=tmp_path,
                            capture_output=True, text=True, timeout=20)

    assert result.returncode == 0, result.stderr
