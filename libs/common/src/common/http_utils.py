"""Shared HTTP utilities for Vulpix microservices.

Provides a robust request_with_retry function with exponential backoff and jitter,
replacing the copy-pasted fixed-delay retry logic in each service.
"""
import time
import random
import logging
import requests
from requests.exceptions import RequestException
from typing import Optional

logger = logging.getLogger(__name__)


def request_with_retry(
    method: str,
    url: str,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 10.0,
    timeout: int = 120,
    **kwargs,
) -> requests.Response:
    """Execute an HTTP request with exponential backoff and jitter.

    Args:
        method: HTTP method (GET, POST, etc.)
        url: Request URL
        max_retries: Maximum number of attempts (default 3)
        base_delay: Base delay in seconds for backoff calculation (default 1.0)
        max_delay: Maximum delay cap in seconds (default 10.0)
        timeout: Request timeout in seconds (default 120)
        **kwargs: Additional arguments passed to requests.request()

    Returns:
        requests.Response

    Raises:
        RequestException: If all retries are exhausted.
    """
    kwargs.setdefault("timeout", timeout)

    for attempt in range(max_retries):
        try:
            response = requests.request(method, url, **kwargs)
            response.raise_for_status()
            return response
        except RequestException as e:
            if attempt == max_retries - 1:
                logger.error(f"Request to {url} failed after {max_retries} attempts: {e}")
                raise
            delay = min(base_delay * (2 ** attempt) + random.uniform(0, 0.5), max_delay)
            logger.warning(
                f"Request to {url} failed (attempt {attempt + 1}/{max_retries}): {e}. "
                f"Retrying in {delay:.1f}s..."
            )
            time.sleep(delay)
