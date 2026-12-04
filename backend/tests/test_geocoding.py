from planner.clients.geocoding import Geocoder
from tests.fakes import FakeResponse, FakeSession, fixture


def test_returns_labelled_coordinates():
    places = Geocoder(FakeSession(lambda *_: FakeResponse(fixture("photon.json")))).search("Dallas")
    assert places[0].label.startswith("Dallas")
    assert -90 <= places[0].lat <= 90


def test_duplicate_labels_are_removed():
    body = fixture("photon.json")
    body["features"] = [body["features"][0]] * 3
    assert len(Geocoder(FakeSession(lambda *_: FakeResponse(body))).search("Dallas")) == 1
