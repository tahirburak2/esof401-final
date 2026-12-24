"""Per-application Prometheus metrics with a private registry."""

from prometheus_client import CollectorRegistry, Counter, Histogram

# Most local requests finish in under 5 ms, the smallest default bucket, so finer buckets are needed.
DURATION_BUCKETS = (0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10)


class HttpMetrics:
    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "http_requests_total",
            "Total HTTP requests.",
            ["method", "route", "status_code"],
            registry=self.registry,
        )
        self.duration = Histogram(
            "http_request_duration_seconds",
            "HTTP response duration in seconds.",
            ["method", "route", "status_code"],
            buckets=DURATION_BUCKETS,
            registry=self.registry,
        )
        self.errors = Counter(
            "http_errors_total",
            "Total HTTP responses with 4xx or 5xx status codes.",
            ["method", "route", "status_code"],
            registry=self.registry,
        )

    def observe(self, method: str, route: str, status_code: int, duration_seconds: float) -> None:
        labels = {"method": method, "route": route, "status_code": str(status_code)}
        self.requests.labels(**labels).inc()
        self.duration.labels(**labels).observe(duration_seconds)
        if status_code >= 400:
            self.errors.labels(**labels).inc()
