# kernel_eval/profiler.py
# Latency profiling and resource monitoring for performance validation.
# Implements TDD-5-Eval.md Section 4 specifications.
"""Latency profiler with resource monitoring for The World Kernel."""

import functools
import threading
import time
from collections import defaultdict
from typing import Any, Callable, ParamSpec, TypeVar

import psutil  # type: ignore[import-untyped]

from kernel_eval.schemas import LatencyMetrics, ResourceMetrics

P = ParamSpec("P")
R = TypeVar("R")


class LatencyProfiler:
    """Latency profiling with resource monitoring capabilities."""

    def __init__(self) -> None:
        self._latencies: dict[str, list[float]] = defaultdict(list)
        self._active_timers: dict[str, float] = {}
        self._timer_counter: int = 0
        self._monitoring: bool = False
        self._monitor_thread: threading.Thread | None = None
        self._monitor_interval_ms: int = 100
        self._resource_samples: list[ResourceMetrics] = []

    def start_timer(self, operation: str) -> str:
        """Start timing an operation, return timer_id."""
        timer_id = f"{operation}_{self._timer_counter}"
        self._timer_counter += 1
        self._active_timers[timer_id] = time.perf_counter()
        return timer_id

    def stop_timer(self, timer_id: str) -> float:
        """Stop timing, return duration in ms."""
        if timer_id not in self._active_timers:
            raise KeyError(f"Timer {timer_id} not found")
        start_time = self._active_timers.pop(timer_id)
        duration_ms = (time.perf_counter() - start_time) * 1000
        return duration_ms

    def record_latency(self, operation: str, duration: float) -> None:
        """Record a latency measurement in ms."""
        self._latencies[operation].append(duration)

    def get_metrics(self, operation: str) -> LatencyMetrics:
        """Get p50, p95, p99, max for operation."""
        if operation not in self._latencies or not self._latencies[operation]:
            return LatencyMetrics(p50=0.0, p95=0.0, p99=0.0, max_latency=0.0)
        samples = sorted(self._latencies[operation])
        count = len(samples)
        p50_idx = int(count * 0.50)
        p95_idx = int(count * 0.95)
        p99_idx = int(count * 0.99)
        return LatencyMetrics(
            p50=samples[min(p50_idx, count - 1)],
            p95=samples[min(p95_idx, count - 1)],
            p99=samples[min(p99_idx, count - 1)],
            max_latency=samples[-1],
        )

    def get_all_metrics(self) -> dict[str, LatencyMetrics]:
        """Get metrics for all operations."""
        return {op: self.get_metrics(op) for op in self._latencies}

    def check_regression(self, operation: str, baseline: LatencyMetrics) -> bool:
        """Check for performance regression. Returns True if regression detected."""
        current = self.get_metrics(operation)
        if current.p95 == 0.0:
            return False
        threshold = baseline.p95 * 1.5
        return current.p95 > threshold

    def reset(self) -> None:
        """Clear all recorded latencies."""
        self._latencies.clear()
        self._active_timers.clear()
        self._timer_counter = 0
        self._resource_samples.clear()

    def get_resource_metrics(self) -> ResourceMetrics:
        """Get current CPU, RAM, GPU VRAM usage."""
        cpu_usage = psutil.cpu_percent(interval=0.1)
        ram = psutil.virtual_memory()
        ram_usage_gb = ram.used / (1024**3)
        gpu_vram_gb = 0.0
        disk_io = psutil.disk_io_counters()
        disk_io_read = disk_io.read_bytes / (1024**2) if disk_io else 0.0
        disk_io_write = disk_io.write_bytes / (1024**2) if disk_io else 0.0
        net_io = psutil.net_io_counters()
        network_io = (
            (net_io.bytes_sent + net_io.bytes_recv) / (1024**2) if net_io else 0.0
        )
        file_descriptors = len(psutil.pids())
        return ResourceMetrics(
            cpu_usage=cpu_usage,
            ram_usage_gb=ram_usage_gb,
            gpu_vram_gb=gpu_vram_gb,
            disk_io_read=disk_io_read,
            disk_io_write=disk_io_write,
            network_io=network_io,
            file_descriptors=file_descriptors,
        )

    def _monitor_loop(self) -> None:
        """Background monitoring loop."""
        while self._monitoring:
            metrics = self.get_resource_metrics()
            self._resource_samples.append(metrics)
            time.sleep(self._monitor_interval_ms / 1000.0)

    def start_monitoring(self, interval_ms: int = 100) -> None:
        """Start background monitoring."""
        if self._monitoring:
            return
        self._monitoring = True
        self._monitor_interval_ms = interval_ms
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()

    def stop_monitoring(self) -> None:
        """Stop background monitoring."""
        self._monitoring = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=1.0)
            self._monitor_thread = None


def profile_sync(profiler: LatencyProfiler, operation: str) -> Callable:
    """Decorator for sync function profiling."""

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            timer_id = profiler.start_timer(operation)
            try:
                return func(*args, **kwargs)
            finally:
                duration = profiler.stop_timer(timer_id)
                profiler.record_latency(operation, duration)

        return wrapper

    return decorator


def profile_async(profiler: LatencyProfiler, operation: str) -> Callable:
    """Decorator for async function profiling."""

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            timer_id = profiler.start_timer(operation)
            try:
                return await func(*args, **kwargs)
            finally:
                duration = profiler.stop_timer(timer_id)
                profiler.record_latency(operation, duration)

        return wrapper

    return decorator
