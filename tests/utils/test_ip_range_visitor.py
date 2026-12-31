"""Unittests for the IP range visitor."""

import ipaddress
import re
from typing import Any

import pytest
import requests_mock as rq_mock

from agent import ip2geo
from agent.utils.ip_range_visitor import IpRangeVisitor

ip_range_visitor = IpRangeVisitor()


def testVisitor_withMatchingIPAndMaskReceived_returnsLocations(
    requests_mock: rq_mock.mocker.Mocker,
) -> None:
    requests_mock.get(
        re.compile("http://ip-api.com/json//8.8.8.0.*"),
        json={
            "status": "success",
            "continent": "North America",
            "continentCode": "NA",
            "country": "United States",
            "countryCode": "US",
            "region": "CA",
            "regionName": "California",
            "city": "Los Angeles",
            "zip": "90009",
            "lat": 34.0544,
            "lon": -118.2441,
            "timezone": "America/Los_Angeles",
            "isp": "Google LLC",
            "org": "Level 3",
            "asname": "GOOGLE",
            "mobile": False,
            "proxy": False,
            "hosting": True,
            "query": "8.8.8.0",
        },
        status_code=200,
    )

    requests_mock.get(
        re.compile("http://ip-api.com/json//8.8.8.1.*"),
        json={
            "status": "success",
            "continent": "North America",
            "continentCode": "NA",
            "country": "United States",
            "countryCode": "US",
            "region": "CA",
            "regionName": "California",
            "city": "Los Angeles",
            "zip": "90009",
            "lat": 34.0544,
            "lon": -118.2441,
            "timezone": "America/Los_Angeles",
            "isp": "Google LLC",
            "org": "Level 3",
            "asname": "GOOGLE",
            "mobile": False,
            "proxy": False,
            "hosting": True,
            "query": "8.8.8.1",
        },
        status_code=200,
    )

    results = []
    for result in ip_range_visitor.dichotomy_ip_network_visit(
        ipaddress.ip_network("8.8.8.0/31"),
        ip_range_visitor.is_first_last_ip_same_geolocation,
    ):
        results.append(result[0:2])

    assert results == [
        (
            {
                "host": "8.8.8.0",
                "version": 4,
                "continent": "North America",
                "continent_code": "NA",
                "country": "United States",
                "country_code": "US",
                "region": "CA",
                "region_name": "California",
                "city": "Los Angeles",
                "zip": "90009",
                "latitude": 34.0544,
                "longitude": -118.2441,
                "timezone": "America/Los_Angeles",
                "isp": "Google LLC",
                "org": "Level 3",
                "mobile": False,
                "proxy": False,
                "hosting": True,
            },
            {
                "host": "8.8.8.1",
                "version": 4,
                "continent": "North America",
                "continent_code": "NA",
                "country": "United States",
                "country_code": "US",
                "region": "CA",
                "region_name": "California",
                "city": "Los Angeles",
                "zip": "90009",
                "latitude": 34.0544,
                "longitude": -118.2441,
                "timezone": "America/Los_Angeles",
                "isp": "Google LLC",
                "org": "Level 3",
                "mobile": False,
                "proxy": False,
                "hosting": True,
            },
        )
    ]


def testVistor_withMaskNotRecieved_returnsIfFirstIPGeolocationEqualLastIPGeolocation() -> (
    None
):
    for result in ip_range_visitor.dichotomy_ip_network_visit(
        ipaddress.ip_network("8.8.8.0/32"),
        ip_range_visitor.is_first_last_ip_same_geolocation,
    ):
        assert result[0] == result[1]


def testIsFirstLastIPSameGeolocation_withNoneLatAndLon_returnsTupleTrueNone(
    requests_mock: rq_mock.mocker.Mocker,
) -> None:
    matcher = re.compile("http://ip-api.com/json/")
    requests_mock.get(
        matcher,
        json={
            "query": "8.8.8.8",
            "status": "success",
            "country": "Canada",
            "countryCode": "CA",
            "lat": None,
            "lon": None,
            "timezone": "America/Toronto",
        },
        status_code=200,
    )
    same_geo_location_mocker = ip_range_visitor.is_first_last_ip_same_geolocation(
        ipaddress.ip_network("8.8.8.0/32")
    )

    assert same_geo_location_mocker[0] is True
    assert same_geo_location_mocker[1][1]["latitude"] is None
    assert same_geo_location_mocker[1][1]["longitude"] is None


def testVistor_withLocatorReturnsNone_returnsIfFirstIPGeolocationEqualLastIPGeolocation(
    requests_mock: rq_mock.mocker.Mocker,
) -> None:
    fields_params = ",".join(ip2geo.GEO_LOCATION_FIELDS)
    requests_mock.get(
        f"http://ip-api.com/json//199.102.178.251?fields={fields_params}",
        status_code=200,
        json={"errors": "Too many calls"},
    )
    for result in ip_range_visitor.dichotomy_ip_network_visit(
        ipaddress.ip_network("199.102.178.251/32"),
        ip_range_visitor.is_first_last_ip_same_geolocation,
    ):
        assert result[0] is None


@pytest.mark.parametrize(
    ("first_location", "last_location", "should_continue"),
    [
        ({"lat": 45.5, "lon": -73.5}, {"lat": 45.5, "lon": -73.5}, False),
        ({"lat": 0, "lon": 0}, {"lat": 0, "lon": 0}, False),
        ({"lat": 45.5, "lon": -73.5}, {"lat": 37.4, "lon": -73.5}, True),
        ({"lat": 45.5, "lon": -73.5}, {"lat": 45.5, "lon": -122.0}, True),
        ({"lat": 45.5, "lon": -73.5}, {}, True),
        ({"lat": 45.5}, {"lat": 45.5}, True),
        ({}, {}, True),
    ],
)
def testIsFirstLastIPSameGeolocation_always_continuesUnlessBothCoordinatesAreKnownAndEqual(
    requests_mock: rq_mock.mocker.Mocker,
    first_location: dict[str, Any],
    last_location: dict[str, Any],
    should_continue: bool,
) -> None:
    """A network is split when the coordinates of its first and last IP differ or are missing."""
    requests_mock.get(
        re.compile("http://ip-api.com/json//8.8.8.0"),
        json={"query": "8.8.8.0", "status": "success", **first_location},
    )
    requests_mock.get(
        re.compile("http://ip-api.com/json//8.8.8.1"),
        json={"query": "8.8.8.1", "status": "success", **last_location},
    )

    result = ip_range_visitor.is_first_last_ip_same_geolocation(
        ipaddress.ip_network("8.8.8.0/31")
    )

    assert result[0] is should_continue


def testIsFirstLastIPSameGeolocation_whenSingleAddress_locatesItOnce(
    requests_mock: rq_mock.mocker.Mocker,
) -> None:
    """The first and last IP of a single address network are the same, one lookup is enough."""
    mocked_lookup = requests_mock.get(
        re.compile("http://ip-api.com/json/"),
        json={"query": "8.8.8.0", "status": "success", "lat": 45.5, "lon": -73.5},
    )

    should_continue, _ = ip_range_visitor.is_first_last_ip_same_geolocation(
        ipaddress.ip_network("8.8.8.0/32")
    )

    assert should_continue is False
    assert mocked_lookup.call_count == 1
