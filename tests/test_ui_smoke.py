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
