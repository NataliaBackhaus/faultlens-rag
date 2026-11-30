"""Tests for the OpenTelemetry tracing setup and /ask span instrumentation."""

from unittest.mock import patch

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter


def _make_in_memory_provider() -> tuple[TracerProvider, InMemorySpanExporter]:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider, exporter


def test_configure_tracing_sets_provider():
    from tracing.setup import configure_tracing

    with patch("tracing.setup.OTLPSpanExporter"):
        configure_tracing()

    provider = trace.get_tracer_provider()
    assert isinstance(provider, TracerProvider)


def test_ask_emits_root_span(api_client):
    client, _ = api_client
    provider, exporter = _make_in_memory_provider()

    with patch("tracing.setup.tracer", trace.get_tracer("test", tracer_provider=provider)):
        with patch("api.server.tracer", trace.get_tracer("test", tracer_provider=provider)):
            resp = client.post(
                "/ask", json={"question": "Event 34 on SB 2500HF?", "model": "SB 2500HF"}
            )

    assert resp.status_code == 200
    spans = exporter.get_finished_spans()
    span_names = [s.name for s in spans]
    assert "ask" in span_names


def test_ask_emits_retrieve_and_generate_spans(api_client):
    client, _ = api_client
    provider, exporter = _make_in_memory_provider()

    with patch("api.server.tracer", trace.get_tracer("test", tracer_provider=provider)):
        resp = client.post(
            "/ask", json={"question": "Event 34 on SB 2500HF?", "model": "SB 2500HF"}
        )

    assert resp.status_code == 200
    span_names = [s.name for s in exporter.get_finished_spans()]
    assert "retrieve" in span_names
    assert "generate" in span_names
    assert "check_citations" in span_names


def test_ask_root_span_records_question(api_client):
    client, _ = api_client
    provider, exporter = _make_in_memory_provider()

    with patch("api.server.tracer", trace.get_tracer("test", tracer_provider=provider)):
        client.post("/ask", json={"question": "Event 34 on SB 2500HF?", "model": "SB 2500HF"})

    root = next(s for s in exporter.get_finished_spans() if s.name == "ask")
    assert root.attributes["faultlens.question"] == "Event 34 on SB 2500HF?"
