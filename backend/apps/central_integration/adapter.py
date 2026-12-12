"""Isolated boundary for the Central Land Administration Server.

This module is the **only** place that should talk to the external authority.
No live HTTP client is implemented: the API, authentication, schema, exchange
protocol and file formats have not been confirmed. Callers must treat this as
an unconfigured integration and support manual / file-based exchange until
the authority accepts an electronic protocol.
"""

from __future__ import annotations

from typing import Any, Protocol


class CentralIntegrationError(Exception):
    """Raised when the central integration cannot be used."""


class CentralLandAdministrationClient(Protocol):
    """Contract for submitting a local application package to the authority."""

    def submit_application_package(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Submit a package and return the authority's acknowledgement.

        Implementations must not invent official Land IDs or certificate
        outcomes. Those values, when present, come from the authority.
        """


class UnconfiguredCentralClient:
    """Default client used until the real protocol is confirmed."""

    def submit_application_package(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise CentralIntegrationError(
            "The Central Land Administration Server API, authentication, schema, "
            "exchange protocol and file formats are not confirmed. Use the "
            "manual/file-based exchange recorded on CentralSubmission until then."
        )


def get_central_client() -> CentralLandAdministrationClient:
    """Return the configured client.

    Phase 1 always returns the unconfigured adapter. A later phase may select
    an implementation from settings once the authority's protocol is known.
    """
    return UnconfiguredCentralClient()
