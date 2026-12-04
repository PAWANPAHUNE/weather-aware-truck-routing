from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from planner.domain.geo import haversine_miles

MAX_LOAD_LB = 100_000
INTERVALS = (10, 25, 50)
MIN_TRIP_MILES = 1.0
MAX_FORECASTS = 12
MAX_URL_CHARS = 6_000


class PointSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)


class AwareDateTimeField(serializers.CharField):
    """An ISO 8601 time that states its offset, so it is never guessed."""

    def to_internal_value(self, data):
        try:
            moment = parse_datetime(super().to_internal_value(data))
        except ValueError:
            moment = None
        if moment is None or moment.tzinfo is None:
            raise serializers.ValidationError("Use an ISO 8601 time with a timezone, e.g. 2026-12-06T14:00:00Z.")
        return moment


class ForecastSerializer(serializers.Serializer):
    """One forecast the browser fetched because the server was refused."""

    url = serializers.CharField(max_length=MAX_URL_CHARS)
    body = serializers.JSONField()


class PlanSerializer(serializers.Serializer):
    origin = PointSerializer()
    destination = PointSerializer()
    departure = AwareDateTimeField()
    load_lb = serializers.FloatField(min_value=0, max_value=MAX_LOAD_LB)
    interval_miles = serializers.ChoiceField(choices=INTERVALS, default=25)
    weather = ForecastSerializer(many=True, required=False, max_length=MAX_FORECASTS)

    def validate(self, data):
        start, end = ((data[k]["lat"], data[k]["lon"]) for k in ("origin", "destination"))
        if haversine_miles(start, end) < MIN_TRIP_MILES:
            raise serializers.ValidationError("Origin and destination are the same place.")
        return data
