# Phase 5 Dashboard Patch

Add these imports near the top of `app/dashboard.py`:

```python
from aegisedge.benchmark.runner import run_synthetic_benchmark, run_onnx_benchmark, save_result, load_latest_result
from aegisedge.metrics.prometheus_exporter import decision_to_prometheus
```

Add this near the sidebar controls:

```python
latest_benchmark = load_latest_result(ROOT / "data" / "benchmark_results")
use_benchmark = st.sidebar.toggle("Use latest benchmark in routing", value=False, disabled=latest_benchmark is None)
benchmark_latency = latest_benchmark.avg_latency_ms if latest_benchmark and use_benchmark else None
benchmark_energy = latest_benchmark.estimated_energy_mj_per_inference if latest_benchmark and use_benchmark else None
```

Add these two fields to your `InferenceRequest(...)` construction:

```python
benchmark_latency_ms=benchmark_latency,
benchmark_energy_mj=benchmark_energy,
```

Add two new tabs:

```python
"Benchmark Lab", "Metrics & API"
```

Benchmark tab:

```python
with tab6:
    st.subheader("Benchmark Lab")
    runtime_choice = st.selectbox("Benchmark runtime", ["synthetic_cpu", "onnxruntime"])
    iterations = st.slider("Benchmark iterations", 5, 200, 30, 5)
    warmup = st.slider("Warmup iterations", 0, 30, 5, 1)
    model_path = st.text_input("ONNX model path", "models/model.onnx")

    if st.button("Run Benchmark"):
        try:
            if runtime_choice == "onnxruntime":
                result = run_onnx_benchmark(model_path, iterations=iterations, warmup=warmup)
            else:
                result = run_synthetic_benchmark(iterations=iterations, warmup=warmup)

            saved_path = save_result(result, ROOT / "data" / "benchmark_results")
            st.success(f"Benchmark complete. Saved to {saved_path}")
            st.json(result.__dict__)
        except Exception as exc:
            st.error(str(exc))

    latest = load_latest_result(ROOT / "data" / "benchmark_results")
    if latest:
        st.markdown("#### Latest Benchmark Result")
        st.dataframe(pd.DataFrame([latest.__dict__]), width="stretch")
```

Metrics tab:

```python
with tab7:
    st.subheader("Prometheus-style Metrics")
    st.code(decision_to_prometheus(decision), language="text")
    st.subheader("API")
    st.code("uvicorn app.api:app --reload", language="bash")
    st.markdown("Open `http://127.0.0.1:8000/docs`")
```
