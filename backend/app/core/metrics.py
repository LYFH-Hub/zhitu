from prometheus_client import Counter, Histogram

HTTP_REQUESTS = Counter(
    "career_http_requests_total",
    "HTTP requests handled by the API",
    ("method", "route", "status"),
)
HTTP_DURATION = Histogram(
    "career_http_request_duration_seconds",
    "HTTP request latency",
    ("method", "route"),
)
MODEL_CALLS = Counter(
    "career_model_calls_total",
    "LLM and embedding calls",
    ("operation", "model", "status"),
)
MODEL_DURATION = Histogram(
    "career_model_call_duration_seconds",
    "LLM and embedding latency",
    ("operation", "model"),
)
MODEL_TOKENS = Counter(
    "career_model_tokens_total",
    "Model token usage reported by the provider",
    ("operation", "model", "type"),
)
