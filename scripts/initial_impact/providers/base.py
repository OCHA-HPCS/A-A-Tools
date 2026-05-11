"""Base protocols for event data providers.

Defines the interfaces that GDACS, ReliefWeb, and future providers implement.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from ..schemas import (
    EventCandidate,
    HazardGeometry,
    SelectedEvent,
    SourceRecord,
)


class EventFinder(ABC):
    """Protocol for discovering event candidates from a data source."""

    provider_name: str

    @abstractmethod
    def find_new_events(
        self,
        hazard: str,
        since: datetime | None = None,
    ) -> list[EventCandidate]:
        """Search for recent events of the given hazard type.

        Args:
            hazard: Hazard type code (e.g. "TC", "EQ").
            since: Only return events after this datetime.

        Returns:
            List of event candidates from this provider.
        """
        ...

    @abstractmethod
    def find_event_by_id(
        self,
        event_id: str,
        metadata: dict | None = None,
    ) -> EventCandidate | None:
        """Look up a specific event by provider-specific ID.

        Args:
            event_id: Provider-specific event identifier.
            metadata: Optional extra lookup parameters.

        Returns:
            EventCandidate if found, None otherwise.
        """
        ...


class HazardDataProvider(ABC):
    """Protocol for fetching hazard geometry data."""

    provider_name: str

    @abstractmethod
    def fetch_hazard_details(self, selected_event: SelectedEvent) -> HazardGeometry | None:
        """Fetch hazard geometry for a selected event.

        Args:
            selected_event: The event to fetch geometry for.

        Returns:
            HazardGeometry if available, None otherwise.
        """
        ...


class ProductDiscovery(ABC):
    """Protocol for discovering source documents/products for an event."""

    provider_name: str

    @abstractmethod
    def discover_products(self, selected_event: SelectedEvent) -> list[SourceRecord]:
        """Discover available products/documents for an event.

        Args:
            selected_event: The event to search products for.

        Returns:
            List of source records describing available products.
        """
        ...
