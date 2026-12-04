"""Load test for the operator API (ARCHITECTURE §15). Run with `make loadtest` against the compose stack."""
from __future__ import annotations

import random

from locust import HttpUser, between, task

FALLBACK_DMAS = ["DMA-GUL-014", "DMA-MDP-007", "DMA-DHN-003", "DMA-UTT-011", "DMA-BRD-005", "DMA-JTR-002"]


class Operator(HttpUser):
    wait_time = between(0.5, 1.5)
    dmas: list[str] = []

    def on_start(self):
        if not Operator.dmas:
            r = self.client.get("/api/queue", name="/api/queue")
            try:
                Operator.dmas = [i["dma_id"] for i in r.json()["items"]] or FALLBACK_DMAS
            except Exception:
                Operator.dmas = FALLBACK_DMAS

    @task(8)
    def queue(self):
        self.client.get("/api/queue", name="/api/queue")

    @task(2)
    def dma(self):
        self.client.get(f"/api/dma/{random.choice(Operator.dmas or FALLBACK_DMAS)}", name="/api/dma/{dma_id}")
