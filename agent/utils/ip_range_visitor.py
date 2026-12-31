"""Module Responsible for sending ip range geolocation"""

import ipaddress
from collections.abc import Callable
from typing import Any

from agent import ip2geo
from agent.ip2geo import logger


class Error(Exception):
    """Base Error"""


class IPGeoError(Error):
    """Error getting the IP geolocation"""


class IpRangeVisitor:
    """Ip range visitor implementation."""

    def dichotomy_ip_network_visit(
        self,
        ip_network: ipaddress.IPv4Network | ipaddress.IPv6Network,
        accept: Callable[
            [ipaddress.IPv4Network | ipaddress.IPv6Network], tuple[bool, Any]
        ],
    ) -> Any:
        """get ip ranges based on geolocation"""

        should_continue, result = accept(ip_network)
        yield result
        if should_continue is False:
            return

        subnets: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = list(
            ip_network.subnets()
        )

        if len(subnets) == 1:
            # reached the last block.
            return

        for subnet in subnets:
            yield from self.dichotomy_ip_network_visit(subnet, accept)

    @staticmethod
    def is_first_last_ip_same_geolocation(
        ip_network: ipaddress.IPv4Network | ipaddress.IPv6Network,
    ) -> tuple[bool, Any]:
        """Compare geolocation of network extremes"""

        first, last = ip_network[0], ip_network[-1]
        locator = ip2geo.Ip2GeoLocator()
        first_location = locator.get_geolocation_details(str(first))
        last_location = (
            first_location
            if first == last
            else locator.get_geolocation_details(str(last))
        )

        if first_location is None or last_location is None:
            return True, (None, None, ip_network)

        if "errors" in first_location or "errors" in last_location:
            logger.warning(
                "Could not get geolocation details: %s", first_location.get("errors")
            )
            return True, (None, None, ip_network)

        should_continue = (
            IpRangeVisitor.has_same_coordinates(first_location, last_location) is False
        )
        return should_continue, (first_location, last_location, ip_network)

    @staticmethod
    def has_same_coordinates(
        first_location: dict[str, Any], last_location: dict[str, Any]
    ) -> bool:
        """Tell whether both locations have coordinates and they are the same."""
        first_coordinates = (
            first_location.get("latitude"),
            first_location.get("longitude"),
        )
        last_coordinates = (
            last_location.get("latitude"),
            last_location.get("longitude"),
        )
        return None not in first_coordinates and first_coordinates == last_coordinates
