"""One place for outbound HTTP: timeouts, user agent and error translation."""

import logging
from typing import Any

import requests

from planner.clients.errors import UpstreamError

USER_AGENT = "weather-truck-routing/1.0"
TIMEOUT_SECONDS = 30
logger = logging.getLogger(__name__)


def request_json(session: Any, service: str, method: str, url: str, **kwargs: Any) -> tuple[int, Any]:
    """Return (status, body) for 2xx and 4xx responses; raise UpstreamError otherwise."""
    headers = {"User-Agent": USER_AGENT}
    try:
        response = session.request(method, url, headers=headers, timeout=TIMEOUT_SECONDS, **kwargs)
        body = response.json()
    except (requests.RequestException, ValueError) as error:
        logger.warning("%s request failed: %s", service, error)
        raise UpstreamError(f"The {service} service is unavailable. Please try again.") from error
    if response.status_code == 429:
        raise UpstreamError(f"The {service} service rate limit was reached. Wait a minute and retry.")
    if response.status_code >= 500:
        logger.warning("%s returned %s", service, response.status_code)
        raise UpstreamError(f"The {service} service is unavailable. Please try again.")
    return response.status_code, body
