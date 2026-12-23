"""Lightweight thread-safe Prometheus exposition metrics for EnquiryOS API & workers."""

from __future__ import annotations

import threading

_LATENCY_BUCKETS_MS: tuple[float, ...] = (
    5.0,
    10.0,
    25.0,
    50.0,
    100.0,
    250.0,
    500.0,
    1000.0,
    2500.0,
)


class PrometheusMetricsCollector:
    """In-process thread-safe metrics rendered in Prometheus text format 0.0.4."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._http_requests: dict[tuple[str, str, int], int] = {}
        self._latency_sum_ms: float = 0.0
        self._latency_count: int = 0
        self._latency_buckets: dict[float, int] = dict.fromkeys(_LATENCY_BUCKETS_MS, 0)
        self._quota_rejections: int = 0
        self._job_retries: int = 0
        self._job_quarantined: int = 0

    def observe_http_request(
        self, method: str, path: str, status_code: int, latency_ms: float
    ) -> None:
        normalized_path = path if len(path) <= 64 else path[:64]
        with self._lock:
            key = (method.upper(), normalized_path, status_code)
            self._http_requests[key] = self._http_requests.get(key, 0) + 1
            self._latency_sum_ms += max(0.0, latency_ms)
            self._latency_count += 1
            for le in _LATENCY_BUCKETS_MS:
                if latency_ms <= le:
                    self._latency_buckets[le] += 1

    def inc_quota_rejection(self) -> None:
        with self._lock:
            self._quota_rejections += 1

    def inc_job_retry(self, count: int = 1) -> None:
        with self._lock:
            self._job_retries += count

    def inc_job_quarantined(self, count: int = 1) -> None:
        with self._lock:
            self._job_quarantined += count

    def render_prometheus_text(
        self,
        *,
        db_pool_status: dict[str, int | str],
        job_status_counts: dict[str, int],
        outbox_status_counts: dict[str, int],
        cache_backend: str,
    ) -> str:
        lines: list[str] = [
            (
                "# HELP enquiryos_http_requests_total "
                "Total HTTP requests processed by path and status."
            ),
            "# TYPE enquiryos_http_requests_total counter",
        ]
        with self._lock:
            for (method, path, code), val in sorted(self._http_requests.items()):
                lines.append(
                    f'enquiryos_http_requests_total{{method="{method}",'
                    f'path="{path}",status="{code}"}} {val}'
                )
            lines.append("# HELP enquiryos_http_request_duration_ms HTTP latency histogram in ms.")
            lines.append("# TYPE enquiryos_http_request_duration_ms histogram")
            for le in _LATENCY_BUCKETS_MS:
                cnt = self._latency_buckets[le]
                lines.append(f'enquiryos_http_request_duration_ms_bucket{{le="{le}"}} {cnt}')
            lines.append(
                f'enquiryos_http_request_duration_ms_bucket{{le="+Inf"}} {self._latency_count}'
            )
            lines.append(f"enquiryos_http_request_duration_ms_sum {self._latency_sum_ms:.3f}")
            lines.append(f"enquiryos_http_request_duration_ms_count {self._latency_count}")
            lines.append(
                "# HELP enquiryos_org_quota_rejections_total "
                "Per-org rate/backpressure 429 rejections."
            )
            lines.append("# TYPE enquiryos_org_quota_rejections_total counter")
            lines.append(f"enquiryos_org_quota_rejections_total {self._quota_rejections}")
            lines.append("# HELP enquiryos_worker_retries_total Transient retry attempts executed.")
            lines.append("# TYPE enquiryos_worker_retries_total counter")
            lines.append(f"enquiryos_worker_retries_total {self._job_retries}")
            lines.append(
                "# HELP enquiryos_worker_quarantined_total Exhausted jobs quarantined to DLQ."
            )
            lines.append("# TYPE enquiryos_worker_quarantined_total counter")
            lines.append(f"enquiryos_worker_quarantined_total {self._job_quarantined}")

        lines.append(
            "# HELP enquiryos_job_executions_by_status Persisted async job counts by status."
        )
        lines.append("# TYPE enquiryos_job_executions_by_status gauge")
        for st, cnt in sorted(job_status_counts.items()):
            lines.append(f'enquiryos_job_executions_by_status{{status="{st}"}} {cnt}')

        lines.append("# HELP enquiryos_outbox_messages_by_status Outbox delivery counts by status.")
        lines.append("# TYPE enquiryos_outbox_messages_by_status gauge")
        for st, cnt in sorted(outbox_status_counts.items()):
            lines.append(f'enquiryos_outbox_messages_by_status{{status="{st}"}} {cnt}')

        lines.append("# HELP enquiryos_db_pool_connections Database connection pool metrics.")
        lines.append("# TYPE enquiryos_db_pool_connections gauge")
        for metric_name in ("size", "checked_in", "checked_out", "overflow"):
            raw_val = db_pool_status.get(metric_name, 0)
            num_val = raw_val if isinstance(raw_val, int) else 0
            lines.append(
                f'enquiryos_db_pool_connections{{metric="{metric_name}",'
                f'cache="{cache_backend}"}} {num_val}'
            )

        return "\n".join(lines) + "\n"


_METRICS = PrometheusMetricsCollector()


def get_metrics_collector() -> PrometheusMetricsCollector:
    return _METRICS
