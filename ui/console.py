"""API client and shared replay-clock and status displays."""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
LOCAL_ZONE = timezone(timedelta(hours=6))
BAND_COLORS = {"high": "#147865", "medium": "#936000", "low": "#556481"}
STYLES = """
<style>
  .block-container { padding-top: 2.75rem; max-width: 100rem; }
  .queue-table { overflow-x: auto; margin: .25rem 0 1.25rem; }
  .queue-table table { border-collapse: collapse; width: 100%; font-size: .9rem; }
  .queue-table th, .queue-table td {
    padding: .65rem .7rem; border-bottom: 1px solid #8797ab40; vertical-align: top;
  }
  .queue-table th { text-align: left; font-size: .8rem; white-space: nowrap; }
  .queue-table td:first-child { font-weight: 700; font-variant-numeric: tabular-nums; }
  .queue-dma { display: block; font-weight: 650; white-space: nowrap; }
  .queue-chip { color: white; border-radius: .35rem; padding: .13rem .45rem;
    white-space: nowrap; font-size: .78rem; font-weight: 650; }
  .queue-review { background: #aa262b; }
  .queue-factor { display: grid; grid-template-columns: 4rem minmax(2rem, 5rem) 2.3rem;
    gap: .35rem; align-items: center; font-size: .75rem; white-space: nowrap; }
  .queue-factor progress { width: 100%; height: .45rem; accent-color: #198784; }
  .queue-factor span:last-child { text-align: right; font-variant-numeric: tabular-nums; }
</style>
"""


class ApiError(Exception):
    pass


class Api:
    def __init__(self):
        self.url = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
        default_public_url = "http://localhost:8000" if urlsplit(self.url).hostname == "api" else self.url
        self.public_url = os.getenv("API_PUBLIC_URL", default_public_url).rstrip("/")
        self.mock = os.getenv("MOCK") == "1"

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def request(self, method, path, **kwargs):
        try:
            response = requests.request(method, f"{self.url}{path}", timeout=(2, 20), **kwargs)
        except requests.RequestException as error:
            raise ApiError(f"The API at {self.url} is unavailable. Refresh to try again.") from error

        if not response.ok:
            try:
                detail = response.json().get("detail")
            except (ValueError, AttributeError):
                detail = None
            message = detail if isinstance(detail, str) else response.reason
            raise ApiError(f"API request failed ({response.status_code}). {message}")

        try:
            return response.json()
        except ValueError as error:
            raise ApiError("The API returned an unreadable response.") from error


def load_queue(api):
    if not api.mock:
        return api.get("/api/queue")

    fixture = ROOT / "tests" / "fixtures" / "queue_sample.json"
    try:
        queue = json.loads(fixture.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ApiError("The mock queue fixture could not be loaded.") from error
    st.warning("Mock mode. The queue shows sample data.")
    return queue


def clock(value):
    if not value:
        return "Unavailable"
    utc = datetime.fromisoformat(value).astimezone(timezone.utc)
    local = utc.astimezone(LOCAL_ZONE)
    local_format = "%H:%M" if local.date() == utc.date() else "%Y-%m-%d %H:%M"
    return f"{utc:%Y-%m-%d %H:%M} UTC ({local:{local_format}} local)"


def show_status(queue):
    status = queue["global_ingest_status"]
    st.info(f"**Replay clock**  {clock(queue['as_of'])}  ·  **Ingest**  {status}")
    if status != "ok":
        st.warning(f"**Data ingest: {status}.** Check case caveats before taking action.")
    if queue.get("fallback"):
        st.error("**Fallback ranking active.** Review is required for every DMA.")
    if queue.get("read_only"):
        snapshot = clock(queue.get("snapshot_at") or queue["as_of"])
        st.warning(f"**Read-only snapshot from {snapshot}.** Database writes are unavailable.")
