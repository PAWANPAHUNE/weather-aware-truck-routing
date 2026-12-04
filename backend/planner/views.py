import hashlib
import json
from datetime import UTC

import requests
from django.core.cache import cache
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from planner.clients.errors import InvalidForecast, NoRouteError, UpstreamError, WeatherNeeded
from planner.clients.geocoding import Geocoder
from planner.clients.routing import Router
from planner.clients.weather import BrowserForecast, WeatherClient
from planner.serializers import PlanSerializer
from planner.services.plan import TripRequest, TripTooLate, build_plan

PLAN_CACHE_SECONDS = 600
PLACE_CACHE_SECONDS = 3_600
MIN_QUERY, MAX_QUERY = 3, 100

_session = requests.Session()
_weather_cache: dict = {}


def _first_message(errors) -> str:
    if isinstance(errors, dict):
        field, detail = next(iter(errors.items()))
        message = _first_message(detail)
        return message if field == "non_field_errors" else f"{field}: {message}"
    return _first_message(errors[0]) if isinstance(errors, list) else str(errors)


@api_view(["GET"])
@throttle_classes([])
def health(request):
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode(request):
    query = request.query_params.get("q", "").strip()[:MAX_QUERY]
    if len(query) < MIN_QUERY:
        return Response({"places": []})
    key = "place:" + hashlib.sha256(query.lower().encode()).hexdigest()
    places = cache.get(key)
    if places is None:
        try:
            places = [vars(p) for p in Geocoder(_session).search(query)]
        except UpstreamError as error:
            return Response({"error": str(error)}, status=502)
        cache.set(key, places, PLACE_CACHE_SECONDS)
    return Response({"places": places})


@api_view(["POST"])
def plan(request):
    serializer = PlanSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({"error": _first_message(serializer.errors)}, status=400)
    data = dict(serializer.validated_data)
    relayed = data.pop("weather", None)
    key = "plan:" + hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()
    if relayed is None and (cached := cache.get(key)) is not None:
        return Response(cached)
    trip = TripRequest(
        (data["origin"]["lat"], data["origin"]["lon"]),
        (data["destination"]["lat"], data["destination"]["lon"]),
        data["departure"].astimezone(UTC),
        data["load_lb"],
        data["interval_miles"],
    )
    if relayed is None:
        weather = WeatherClient(_session, _weather_cache)
    else:
        weather = BrowserForecast({item["url"]: item["body"] for item in relayed})
    try:
        result = build_plan(trip, Router(_session), weather)
    except WeatherNeeded as needed:
        return Response({"error": str(needed), "weather_urls": needed.urls}, status=409)
    except (TripTooLate, InvalidForecast) as error:
        return Response({"error": str(error)}, status=400)
    except NoRouteError as error:
        return Response({"error": str(error)}, status=422)
    except UpstreamError as error:
        return Response({"error": str(error)}, status=502)
    if relayed is None:
        cache.set(key, result, PLAN_CACHE_SECONDS)
    return Response(result)
