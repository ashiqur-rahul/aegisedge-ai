from __future__ import annotations

import json
import statistics
import time
from dataclasses import dataclass, asdict
from pathlib import Path

import numpy as np
import psutil


@dataclass
class BenchmarkResult:
    model_name: str
    runtime: str
    iterations: int
    warmup: int
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    throughput_rps: float
    cpu_percent_avg: float
    memory_mb_delta: float
    estimated_energy_mj_per_inference: float
    timestamp: float


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    arr = sorted(values)
    idx = min(len(arr) - 1, max(0, int(round((percentile / 100.0) * (len(arr) - 1)))))
    return arr[idx]


def _synthetic_inference(input_shape: tuple[int, ...]) -> None:
    x = np.random.rand(*input_shape).astype(np.float32)
    w1 = np.random.rand(128, 128).astype(np.float32)
    w2 = np.random.rand(128, 128).astype(np.float32)
    scale = float(x.mean())
    y = (w1 @ w2) * scale
    _ = np.tanh(y).sum()


def run_synthetic_benchmark(
    model_name: str = "MobileNetV2",
    input_shape: tuple[int, ...] = (1, 3, 224, 224),
    iterations: int = 50,
    warmup: int = 5,
) -> BenchmarkResult:
    process = psutil.Process()
    memory_before = process.memory_info().rss / (1024 * 1024)
    cpu_values: list[float] = []
    latencies: list[float] = []

    for _ in range(warmup):
        _synthetic_inference(input_shape)

    process.cpu_percent(interval=None)

    for _ in range(iterations):
        start = time.perf_counter()
        _synthetic_inference(input_shape)
        elapsed_ms = (time.perf_counter() - start) * 1000
        latencies.append(elapsed_ms)
        cpu_values.append(process.cpu_percent(interval=None))

    memory_after = process.memory_info().rss / (1024 * 1024)
    avg = statistics.mean(latencies)
    throughput = 1000.0 / avg if avg > 0 else 0.0

    cpu_factor = max(0.05, min(1.0, statistics.mean(cpu_values) / 100.0 if cpu_values else 0.2))
    estimated_power_watts = 15.0 + 45.0 * cpu_factor
    energy_j = estimated_power_watts * (avg / 1000.0)
    energy_mj = energy_j * 1000.0

    return BenchmarkResult(
        model_name=model_name,
        runtime="synthetic_cpu",
        iterations=iterations,
        warmup=warmup,
        avg_latency_ms=round(avg, 4),
        p50_latency_ms=round(_percentile(latencies, 50), 4),
        p95_latency_ms=round(_percentile(latencies, 95), 4),
        p99_latency_ms=round(_percentile(latencies, 99), 4),
        throughput_rps=round(throughput, 4),
        cpu_percent_avg=round(statistics.mean(cpu_values), 4) if cpu_values else 0.0,
        memory_mb_delta=round(memory_after - memory_before, 4),
        estimated_energy_mj_per_inference=round(energy_mj, 4),
        timestamp=time.time(),
    )


def run_onnx_benchmark(
    model_path: str,
    input_name: str | None = None,
    input_shape: tuple[int, ...] = (1, 3, 224, 224),
    iterations: int = 50,
    warmup: int = 5,
) -> BenchmarkResult:
    try:
        import onnxruntime as ort
    except Exception as exc:
        raise RuntimeError("onnxruntime is not installed. Install requirements.txt first.") from exc

    path = Path(model_path)
    if not path.exists():
        raise FileNotFoundError(f"ONNX model not found: {model_path}")

    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    input_meta = session.get_inputs()[0]
    real_input_name = input_name or input_meta.name

    shape = []
    for i, dim in enumerate(input_meta.shape):
        if isinstance(dim, int) and dim > 0:
            shape.append(dim)
        else:
            shape.append(input_shape[i] if i < len(input_shape) else 1)

    input_array = np.random.rand(*shape).astype(np.float32)

    process = psutil.Process()
    memory_before = process.memory_info().rss / (1024 * 1024)
    cpu_values: list[float] = []
    latencies: list[float] = []

    for _ in range(warmup):
        session.run(None, {real_input_name: input_array})

    process.cpu_percent(interval=None)

    for _ in range(iterations):
        start = time.perf_counter()
        session.run(None, {real_input_name: input_array})
        elapsed_ms = (time.perf_counter() - start) * 1000
        latencies.append(elapsed_ms)
        cpu_values.append(process.cpu_percent(interval=None))

    memory_after = process.memory_info().rss / (1024 * 1024)
    avg = statistics.mean(latencies)
    throughput = 1000.0 / avg if avg > 0 else 0.0

    cpu_factor = max(0.05, min(1.0, statistics.mean(cpu_values) / 100.0 if cpu_values else 0.2))
    estimated_power_watts = 15.0 + 45.0 * cpu_factor
    energy_j = estimated_power_watts * (avg / 1000.0)
    energy_mj = energy_j * 1000.0

    return BenchmarkResult(
        model_name=path.stem,
        runtime="onnxruntime_cpu",
        iterations=iterations,
        warmup=warmup,
        avg_latency_ms=round(avg, 4),
        p50_latency_ms=round(_percentile(latencies, 50), 4),
        p95_latency_ms=round(_percentile(latencies, 95), 4),
        p99_latency_ms=round(_percentile(latencies, 99), 4),
        throughput_rps=round(throughput, 4),
        cpu_percent_avg=round(statistics.mean(cpu_values), 4) if cpu_values else 0.0,
        memory_mb_delta=round(memory_after - memory_before, 4),
        estimated_energy_mj_per_inference=round(energy_mj, 4),
        timestamp=time.time(),
    )


def save_result(result: BenchmarkResult, output_dir: str | Path = "data/benchmark_results") -> Path:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"benchmark_{int(result.timestamp)}.json"
    path.write_text(json.dumps(asdict(result), indent=2), encoding="utf-8")
    return path


def load_latest_result(output_dir: str | Path = "data/benchmark_results") -> BenchmarkResult | None:
    output = Path(output_dir)
    if not output.exists():
        return None
    files = sorted(output.glob("benchmark_*.json"))
    if not files:
        return None
    data = json.loads(files[-1].read_text(encoding="utf-8"))
    return BenchmarkResult(**data)
