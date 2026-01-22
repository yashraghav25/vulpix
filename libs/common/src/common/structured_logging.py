"""
Structured Logging Module for Vulpix Microservices

Provides:
- JSON-formatted logs with correlation IDs
- FastAPI middleware for request tracking
- Thread-safe context variables for tracing
"""
import json
import logging
import sys
import uuid
from contextvars import ContextVar
from typing import Optional, List
from datetime import datetime

# Context variables for request tracking (thread-safe)
request_id_var: ContextVar[str] = ContextVar('request_id', default='no-request-id')
trace_context_var: ContextVar[List[str]] = ContextVar('trace_context', default=[])


class StructuredFormatter(logging.Formatter):
    """
    JSON formatter that includes correlation ID and structured metadata.
    """
    
    def __init__(self, service_name: str):
        super().__init__()
        self.service_name = service_name
    
    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "service": self.service_name,
            "request_id": request_id_var.get(),
            "message": record.getMessage(),
            "logger": record.name,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        
        # Add trace context if available
        trace = trace_context_var.get()
        if trace:
            log_entry["trace_count"] = len(trace)
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add any extra fields passed via `extra={}` 
        if hasattr(record, 'extra_fields'):
            log_entry.update(record.extra_fields)
        
        return json.dumps(log_entry)


def setup_structured_logging(service_name: str, level: int = logging.INFO) -> None:
    """
    Configure the root logger with structured JSON output.
    Call this ONCE at service startup, before any logging.
    
    Args:
        service_name: Name of the service (e.g., 'generator', 'orchestrator')
        level: Logging level (default: INFO)
    """
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Remove existing handlers to avoid duplicates
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Create new handler with structured formatter
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredFormatter(service_name))
    root_logger.addHandler(handler)
    
    # Reduce noise from third-party libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_request_id() -> str:
    """Get the current request's correlation ID."""
    return request_id_var.get()


def set_request_id(request_id: str) -> None:
    """Set the correlation ID for the current request context."""
    request_id_var.set(request_id)


def get_trace() -> List[str]:
    """Get the current trace context."""
    return trace_context_var.get().copy()


def add_trace(message: str) -> None:
    """Add a step to the trace context."""
    current = trace_context_var.get()
    trace_context_var.set(current + [message])


def clear_trace() -> None:
    """Clear the trace context."""
    trace_context_var.set([])


# ============================================================================
# FastAPI Middleware for Correlation ID
# ============================================================================

try:
    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.requests import Request
    
    class CorrelationMiddleware(BaseHTTPMiddleware):
        """
        FastAPI/Starlette middleware that:
        1. Extracts or generates X-Request-ID
        2. Sets it in context for logging
        3. Adds it to response headers
        4. Extracts X-Trace-Context if present
        """
        
        async def dispatch(self, request: Request, call_next):
            # Get or generate correlation ID
            request_id = request.headers.get("X-Request-ID")
            if not request_id:
                request_id = str(uuid.uuid4())
            
            # Set in context
            request_id_var.set(request_id)
            
            # Extract trace context if passed from orchestrator
            trace_header = request.headers.get("X-Trace-Context")
            if trace_header:
                try:
                    trace_list = json.loads(trace_header)
                    if isinstance(trace_list, list):
                        trace_context_var.set(trace_list)
                except json.JSONDecodeError:
                    pass
            else:
                trace_context_var.set([])
            
            # Process request
            response = await call_next(request)
            
            # Add correlation ID to response
            response.headers["X-Request-ID"] = request_id
            
            return response

except ImportError:
    # Starlette not installed - provide a no-op middleware
    class CorrelationMiddleware:
        def __init__(self, app):
            self.app = app
        
        async def __call__(self, scope, receive, send):
            await self.app(scope, receive, send)
