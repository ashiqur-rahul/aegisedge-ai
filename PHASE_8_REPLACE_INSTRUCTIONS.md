# Phase 8 Ready-to-Replace Files

Copy all files/folders into your current AegisEdge project and choose **Replace** when Windows asks.

## Replace

- `app/api.py`
- `app/dashboard.py`
- `.gitignore`

## Add

- `configs/model_registry.yaml`
- `configs/workloads.yaml`
- `src/aegisedge/modelops/`
- `src/aegisedge/economics/`
- `src/aegisedge/reporting/`
- `src/aegisedge/replay/`
- `tests/test_phase8.py`
- `docs/PHASE_8_NOTES.md`
- `data/replay/README.md`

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
