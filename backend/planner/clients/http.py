"""One place for outbound HTTP: timeouts, user agent and error translation."""

import logging
from typing import Any

import requests

from planner.clients.errors import UpstreamError, UpstreamRateLimited

USER_AGENT = "weather-truck-routing/1.0"
TIMEOUT_SECONDS = 30
MAX_REASON_CHARS = 120
logger = logging.getLogger(__name__)


def _rate_limited(service: str, response: Any) -> UpstreamRateLimited:
    try:
        reason = str(response.json().get("reason", ""))[:MAX_REASON_CHARS]
    except (ValueError, AttributeError):
        reason = ""
    logger.warning("%s rate limited: %s", service, reason or "no reason given")
    detail = f" ({reason.rstrip('.')})" if reason else ""
    return UpstreamRateLimited(f"The {service} service rate limit was reached{detail}. Wait and retry.")


def request_json(session: Any, service: str, method: str, url: str, **kwargs: Any) -> tuple[int, Any]:
    """Return (status, body) for 2xx and 4xx responses; raise UpstreamError otherwise."""
    headers = {"User-Agent": USER_AGENT}
    try:
        response = session.request(method, url, headers=headers, timeout=TIMEOUT_SECONDS, **kwargs)
        if response.status_code == 429:
            raise _rate_limited(service, response)
        body = response.json()
    except (requests.RequestException, ValueError) as error:
        logger.warning("%s request failed: %s", service, error)
        raise UpstreamError(f"The {service} service is unavailable. Please try again.") from error
    if response.status_code >= 500:
        logger.warning("%s returned %s", service, response.status_code)
        raise UpstreamError(f"The {service} service is unavailable. Please try again.")
    return response.status_code, body
