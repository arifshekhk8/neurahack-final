# Data note

All data is synthetic. It comes from the organisers' pack in `data/Data_Pack/`, which we never edit, plus 42 days of history we generated ourselves.

## What we use

| Source | File(s) | Used by |
|---|---|---|
| DMA master + boundaries | `dma_master.csv`, `dma_boundaries.geojson` | every role, map |
| Daily DMA metrics | `dma_metrics.csv` + generated history | temporal role |
| Pressure events + sensor feed status | `pressure_events.csv`, scenario C `pressure_feed_status.json` | hydraulic role |
| Work orders | `work_orders.csv`, scenario E update | hydraulic role, cases |
| Citizen reports (BN/EN/Banglish) | `citizen_reports.csv`, scenario B burst | reports role |
| Landmarks | `landmark_gazetteer.csv` | report → DMA mapping |
| Critical sites, crews | `critical_sites.csv`, `crews.csv` | impact role, crew plan |

That is 8 source types, all checked against the organisers' JSON schemas in `data/Data_Pack/schemas/`.

## Generated history (required by the brief)

The starter metrics cover only a few days, which is too short for a 28-day baseline. `nrw/datagen.py` (seed **42**) writes `data/generated/dma_metrics_history.csv` (336 rows, committed so you can inspect it):

- **Window:** 42 days ending the day before each DMA's first original row (GUL/DHN/MDP: 2025-10-17 → 2025-11-27; the other five: 2025-10-20 → 2025-11-30).
- **Anchor:** the DMA's first original row: consumption C0, inflow I0, night flow N0, loss L0 = I0 − C0.
- **Daily values:**
  - consumption = C0 × weekday factor (Fri 0.96, Sat 0.98, else 1.00) × (1 + N(0, 0.015))
  - inflow = consumption + L0 × (1 + N(0, 0.08))
  - night flow = N0 × (1 + N(0, 0.02)), always below inflow / 24
- **Labels:** every generated row has `source="generated"`, `data_quality_flags=ok` and `ground_truth_tag="generated_normal"`. Original rows keep `source="original"` and are never changed.

**Assumptions:** a normal month looks like the first real day with small noise; Friday and Saturday are the Bangladesh weekend, so consumption dips a little; the network has no seasonal trend inside 6 weeks.

## Quirks we handle at ingest

- `data_quality_flags` is a `|`-separated string in CSV but an array in the schema → split into a list.
- The literal string `null` and empty cells become missing values (e.g. `assignee_role` in `work_orders.csv`).
- Timestamps are parsed as UTC (`Z`). Bangladesh local time is UTC+6.
- `duplicate_of` is set on only some duplicate reports → the reports role also clusters by text and time.
- The language label on reports is sometimes wrong (Banglish labelled `en`) → we re-detect it.
- Some reports have no `dma_id_hint` → we map the landmark or text, or the nearest DMA within 1.5 km. A place that matches more than one DMA is marked ambiguous and never guessed.
- Scenario C overlays carry flags but no values → we keep the last real values and add `stale`/`estimated`.
- Bad rows (`invalid_ingest.csv`) are rejected with one reason code each: `missing_dma_id`, `unknown_dma`, `bad_timestamp`, `not_a_number`, `negative_value`, `unknown_flag`, `schema_violation`. They go to the `ingest_rejections` table, the event log and `nrw_ingest_rows_total{result="rejected"}`. Re-ingesting the same rows changes nothing.

## Ground truth and holdout

`ground_truth_tag` and `samples/holdout_injection.csv` are used **only in tests and validation**. `load_state` drops `ground_truth_tag` before any role runs, and no threshold was tuned on them. The validation set (`nrw/validation.py`, seed 7) is a separate synthetic set that is never loaded into the live store; results are in `docs/VALIDATION.md`.

## Replay clock

The data is from 2025, so freshness is measured against the replay clock `as_of` (baseline `2025-12-01T16:30:00Z`), never the wall clock. Scenario replays move it forward only.

## Limitations

- Synthetic data and a short starter window: the baseline is mostly generated rows, so real seasonal effects are not modelled.
- Only 2 DMAs have real polygons; the rest use centroids.
- No hydraulic network model: pressure is read from events, not simulated.
- Report NLP uses lexicons and character n-grams, not a trained language model, so unusual spellings can be missed.
- Population and critical-site distances are rough and only used for ordering, not for decisions.
