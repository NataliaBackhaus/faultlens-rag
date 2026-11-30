"""OpenTelemetry tracer for FaultLens RAG.

Exports spans to Arize Phoenix via OTLP HTTP.
If Phoenix is unreachable the BatchSpanProcessor silently drops spans,
so the API stays up regardless.
"""

import os

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

PHOENIX_ENDPOINT = os.getenv("PHOENIX_ENDPOINT", "http://localhost:6006/v1/traces")

tracer = trace.get_tracer("faultlens")


def configure_tracing() -> None:
    """Call once at app startup to wire spans to Phoenix."""
    resource = Resource({"service.name": "faultlens-api"})
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=PHOENIX_ENDPOINT)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
