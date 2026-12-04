"""When the server is refused, the visitor's browser fetches the same forecast and sends it back."""

import copy
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest

from planner.clients.errors import InvalidForecast, WeatherNeeded
from planner.clients.weather import BrowserForecast, WeatherClient, cell_of
from tests.fakes import FakeResponse, FakeSession, fixture

START = datetime(2026, 12, 5, 6, tzinfo=UTC)
END = datetime(2026, 12, 5, 12, tzinfo=UTC)
POINT = (32.8, -96.8)
MANY = [(30 + i * 0.2, -97.0) for i in range(150)]


def refused(*_):
    return FakeResponse({"error": True, "reason": "Daily API request limit exceeded."}, 429)


def urls_for(points, cache=None):
    with pytest.raises(WeatherNeeded) as needed:
        WeatherClient(FakeSession(refused), cache={} if cache is None else cache).hourly(points, START, END)
    return needed.value.urls


def location():
    return copy.deepcopy(fixture("openmeteo.json")[0])


def test_a_refused_server_asks_for_every_chunk():
    urls = urls_for(MANY)
    assert len(urls) == 2
    assert all(u.startswith("https://api.open-meteo.com/v1/forecast?") for u in urls)
    query = parse_qs(urlsplit(urls[0]).query)
    assert len(query["latitude"][0].split(",")) == 100
    assert query["timezone"] == ["UTC"]
    assert query["wind_speed_unit"] == ["mph"]


def test_asks_for_cached_cells_too_so_the_second_round_needs_nothing_from_the_server():
    cache = {}
    ok = FakeSession(lambda *_: FakeResponse(location()))
    WeatherClient(ok, cache=cache).hourly([POINT], START, END)
    urls = urls_for([POINT, (33.8, -96.8)], cache)
    assert len(parse_qs(urlsplit(urls[0]).query)["latitude"][0].split(",")) == 2


def test_browser_forecast_gives_the_same_series_as_the_server():
    server = WeatherClient(FakeSession(lambda *_: FakeResponse(location())), cache={}).hourly([POINT], START, END)
    browser = BrowserForecast({urls_for([POINT])[0]: location()}).hourly([POINT], START, END)
    assert browser == server
    assert cell_of(POINT, 0.1) in browser


def test_browser_forecast_asks_again_when_a_chunk_is_missing():
    with pytest.raises(WeatherNeeded) as needed:
        BrowserForecast({}).hourly([POINT], START, END)
    assert needed.value.urls == urls_for([POINT])


def broken(change):
    body = location()
    change(body)
    return body


@pytest.mark.parametrize(
    "body",
    [
        "nonsense",
        {},
        [],
        broken(lambda b: b["hourly"]["wind_gusts_10m"].pop()),
        broken(lambda b: b["hourly"]["wind_gusts_10m"].__setitem__(0, "calm")),
        broken(lambda b: b["hourly"]["rain"].__setitem__(0, float("nan"))),
        broken(lambda b: b["hourly"]["snowfall"].__setitem__(0, -1)),
        broken(lambda b: b["hourly"]["time"].__setitem__(0, "2020-01-01T00:00")),
        [location(), location()],
    ],
)
def test_malformed_browser_forecasts_are_rejected(body):
    with pytest.raises(InvalidForecast):
        BrowserForecast({urls_for([POINT])[0]: body}).hourly([POINT], START, END)
