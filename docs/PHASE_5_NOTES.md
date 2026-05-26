# Phase 5 Notes

Phase 5 adds benchmark-aware inference routing and Prometheus-style metrics.

## Additions

- Synthetic CPU benchmark runner
- Optional ONNX Runtime benchmark runner
- Benchmark-aware routing fields
- `/benchmark` API endpoint
- `/metrics` API endpoint
- Prometheus text exposition format
- Benchmark result persistence

## Dashboard changes

Use the code block in `PHASE_5_DASHBOARD_PATCH.md` if you want to manually add the Benchmark Lab and Metrics tabs into your existing dashboard.

The safest path is to first test these backend additions with:

```bash
pytest
uvicorn app.api:app --reload
```
