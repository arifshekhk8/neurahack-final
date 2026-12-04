# Shortcuts for the demo. Docker is the main path; `make dev` runs without Docker.
API ?= http://localhost:8000
PY ?= .venv/bin/python
S ?= B

.PHONY: up down logs dev test replay reset loadtest

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

dev:
	$(PY) -m uvicorn nrw.api:app --port 8000 & \
	API_URL=$(API) $(PY) -m streamlit run ui/app.py --server.port 8501; \
	kill %1

test:
	$(PY) -m pytest -q

replay:
	curl -s -X POST $(API)/api/scenarios/$(S)/replay; echo

reset:
	curl -s -X POST $(API)/api/reset; echo

loadtest:
	mkdir -p loadtest/results
	for u in 10 25 50; do \
	  $(PY) -m locust -f loadtest/locustfile.py --headless -H $(API) -u $$u -r $$u -t 60s --csv loadtest/results/u$$u --only-summary || exit 1; \
	done
