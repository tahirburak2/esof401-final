"""Per-application Prometheus metrics with a private registry."""

from prometheus_client import CollectorRegistry, Counter, Histogram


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
