import http.client
import threading
from http.server import ThreadingHTTPServer

import pytest

from scheduler.web import DemoHandler, form_page, handle_form

VALID = {
    "goal": ["5k"],
    "race_date": ["2027-03-07"],
    "start_date": ["2026-12-14"],
    "days": ["1", "3", "6"],
    "long_run_day": ["6"],
    "race_time": ["30:00"],
    "race_distance": ["5"],
    "time_zone": ["Europe/London"],
}


def test_form_page_has_every_field():
    html = form_page()
    for name in ("goal", "race_date", "start_date", "days", "long_run_day", "time_zone"):
        assert f'name="{name}"' in html


def test_valid_form_returns_the_plan_page():
    status, html = handle_form(VALID)
    assert status == 200
    assert "Week 1" in html
    assert 'href="/"' in html  # link back to the form


def test_race_too_soon_shows_the_error_on_the_form():
    status, html = handle_form({**VALID, "start_date": ["2027-02-14"]})
    assert status == 400
    assert "too soon" in html
    assert 'value="2027-03-07"' in html  # what the runner typed is kept


def test_too_few_training_days_shows_the_error():
    status, html = handle_form({**VALID, "days": ["1", "6"]})
    assert status == 400
    assert "at least 3" in html


def test_missing_race_date_is_explained():
    status, html = handle_form({**VALID, "race_date": [""]})
    assert status == 400
    assert "Please choose a race date." in html


def test_invalid_race_distance_is_explained():
    status, html = handle_form({**VALID, "race_distance": ["far"]})
    assert status == 400
    assert "isn&#x27;t a number of km" in html


def test_invalid_time_zone_shows_the_error():
    status, html = handle_form({**VALID, "time_zone": ["Mars/Base"]})
    assert status == 400
    assert "Unknown time zone" in html


def test_invalid_day_value_is_explained():
    status, html = handle_form({**VALID, "days": ["1", "3", "funday"]})
    assert status == 400
    assert "isn&#x27;t a valid day" in html


@pytest.mark.parametrize("length", ["abc", "-1"])
def test_bad_content_length_returns_the_form_with_an_error(length):
    server = ThreadingHTTPServer(("127.0.0.1", 0), DemoHandler)  # port 0 = any free port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.putrequest("POST", "/plan")
        connection.putheader("Content-Length", length)
        connection.endheaders()
        response = connection.getresponse()
        assert response.status == 400
        assert "Something went wrong" in response.read().decode("utf-8")
    finally:
        server.shutdown()
