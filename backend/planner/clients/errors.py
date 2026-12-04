class UpstreamError(Exception):
    """A third-party service failed. The message is safe to show to users."""


class NoRouteError(Exception):
    """No drivable route exists between the requested points."""


class UpstreamRateLimited(UpstreamError):
    """A third-party service refused the request because of its usage limits."""


class InvalidForecast(UpstreamError):
    """A forecast sent by the browser is not in the expected form."""


class WeatherNeeded(Exception):
    """The server was refused by the weather service; these forecasts must be fetched elsewhere."""

    def __init__(self, urls: list[str]) -> None:
        super().__init__("The weather forecast has to be fetched by the browser.")
        self.urls = urls
