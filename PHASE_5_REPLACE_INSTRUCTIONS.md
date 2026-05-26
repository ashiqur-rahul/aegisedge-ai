# Phase 5 Ready-to-Replace Files

Copy these files/folders into your existing project and choose **Replace** when Windows asks.

## Replace these files

- `requirements.txt`
- `app/api.py`
- `app/dashboard.py`
- `src/aegisedge/core/models.py`
- `src/aegisedge/core/routing.py`

## Add these new folders/files

- `src/aegisedge/benchmark/`
- `src/aegisedge/metrics/`
- `tests/test_phase5.py`
- `docs/PHASE_5_NOTES.md`
- `data/benchmark_results/README.md`
- `models/README.md`

## After replacing

Run:

```bash
pip install -r requirements.txt
pytest
streamlit run app/dashboard.py
```

API:

```bash
uvicorn app.api:app --reload
```
