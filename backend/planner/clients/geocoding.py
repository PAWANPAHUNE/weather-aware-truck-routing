"""Place search using Photon (OpenStreetMap data)."""

from dataclasses import dataclass
from typing import Any

from planner.clients.errors import UpstreamError
from planner.clients.http import request_json

PHOTON_URL = "https://photon.komoot.io/api/"
RESULT_LIMIT = 6


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float


def _label(properties: dict) -> str:
    parts = [properties.get(key) for key in ("name", "city", "state", "country")]
    return ", ".join(dict.fromkeys(part for part in parts if part))


class Geocoder:
    def __init__(self, session: Any) -> None:
        self._session = session

    def search(self, query: str) -> list[Place]:
        params = {"q": query, "limit": RESULT_LIMIT, "lang": "en"}
        status, body = request_json(self._session, "place search", "GET", PHOTON_URL, params=params)
        if status >= 400:
            raise UpstreamError("Place search failed. Try a different query.")
        places: dict[str, Place] = {}
        for feature in body.get("features", []):
            lon, lat = feature["geometry"]["coordinates"]
            label = _label(feature["properties"])
            places.setdefault(label, Place(label, lat, lon))
        return list(places.values())
