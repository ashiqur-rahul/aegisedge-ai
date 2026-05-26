# Phase 6 Ready-to-Replace Files

Copy these files/folders into your current AegisEdge project and choose **Replace** when Windows asks.

## Replace

- `requirements.txt`
- `.gitignore`
- `app/api.py`
- `app/dashboard.py`

## Add

- `configs/policies.yaml`
- `src/aegisedge/orchestrator/`
- `src/aegisedge/policy/`
- `src/aegisedge/storage/audit_log.py`
- `src/aegisedge/metrics/trace_exporter.py`
- `tests/test_phase6.py`
- `docs/PHASE_6_NOTES.md`
- `data/audit_logs/README.md`

## Then run

```bash
pip install -r requirements.txt
pytest
streamlit run app/dashboard.py
```

API:

```bash
uvicorn app.api:app --reload
```
