class UpstreamError(Exception):
    """A third-party service failed. The message is safe to show to users."""


class NoRouteError(Exception):
    """No drivable route exists between the requested points."""


class UpstreamRateLimited(UpstreamError):
    """A third-party service refused the request because of its usage limits."""
