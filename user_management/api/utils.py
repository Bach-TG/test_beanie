import logging
from typing import override

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from starlette.types import ASGIApp


class EndpointFilter(logging.Filter):
    # Uvicorn endpoint access log filter
    @override
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        return message.find("GET /metrics") == -1 and message.find("GET /health") == -1


def setup_observability(
    app: ASGIApp,
    service_name: str,
    trace_endpoint: str,
):
    """Setup OpenTelemetry tracing, metrics, and integrate with existing logging"""

    # Resource identifies your service
    resource = Resource.create(
        {
            "service.name": service_name,
        }
    )

    # Setup Tracing
    tracer_provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(tracer_provider)

    otlp_trace_exporter = OTLPSpanExporter(endpoint=trace_endpoint, insecure=True)

    span_processor = BatchSpanProcessor(otlp_trace_exporter)
    tracer_provider.add_span_processor(span_processor)

    # Setup the instrumentator for stdlib, to synchronize the logging config
    LoggingInstrumentor().instrument(set_logging_format=True)

    # Integrate the tracer to the application
    FastAPIInstrumentor.instrument_app(app, tracer_provider=tracer_provider)
