# Phase 7 Ready-to-Replace Files

Copy all folders/files into your current AegisEdge project and choose **Replace** when Windows asks.

## Replace

- `requirements.txt`
- `.gitignore`
- `app/api.py`
- `app/dashboard.py`

## Add

- `configs/governance.yaml`
- `configs/deployments.yaml`
- `src/aegisedge/streaming/`
- `src/aegisedge/forecasting/`
- `src/aegisedge/kubernetes/`
- `src/aegisedge/adaptive/`
- `src/aegisedge/governance/`
- `src/aegisedge/resilience/`
- `tests/test_phase7.py`
- `docs/PHASE_7_NOTES.md`
- `data/stream/README.md`
- `data/adaptive/README.md`

## Run

```bash
pip install -r requirements.txt
pytest
streamlit run app/dashboard.py
```

API:

```bash
uvicorn app.api:app --reload
```
