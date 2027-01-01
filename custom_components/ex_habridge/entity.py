"""EX-CommandStation entity base class."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.helpers import device_registry
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    LOGGER,
    SIGNAL_CONNECTED,
    SIGNAL_DISCONNECTED,
)
from .coordinator import LocoUpdateCoordinator

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from .excs_client import EXCSClient
    from .roster import EXCSRosterEntry


def _via_device_info(hass: HomeAssistant, client: EXCSClient) -> dict[str, Any]:
    """Return the DeviceInfo field linking a device to the EX-CommandStation."""
    identifier = (DOMAIN, client.host)

    # Home Assistant 2026.8 and newer
    if hasattr(device_registry, "async_get_device_id_by_identifier"):
        return {
            "via_device_id": device_registry.async_get_device_id_by_identifier(
                hass, identifier, config_entry_id=client.entry_id
            )
        }

    # Older versions only support via_device
    return {"via_device": identifier}


class EXCSEntity(Entity):
    """Base class for EX-CommandStation entities."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, client: EXCSClient) -> None:
        """Initialize the entity."""
        self._client = client
        self._attr_available = client.connected  # Available if client is connected
        self._attr_device_info = device_registry.DeviceInfo(
            identifiers={(DOMAIN, client.host)},
            name="EX-CommandStation",
            manufacturer="DCC-EX",
            model="EX-CommandStation",
            sw_version=client.system_info.version,
        )

        # List to store signal unsubscribe callbacks
        self._unsub_callbacks = []

    @callback
    def _on_connect(self) -> None:
        """Handle connection to the EX-CommandStation."""
        self._attr_available = True
        self.async_write_ha_state()

    @callback
    def _on_disconnect(self, exc: Exception) -> None:
        """Handle disconnection from the EX-CommandStation."""
        LOGGER.debug("Entity became unavailable due to: %s", exc)
        self._attr_available = False
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Register callbacks."""
        self._unsub_callbacks = [
            self._client.register_signal_handler(SIGNAL_CONNECTED, self._on_connect),
            self._client.register_signal_handler(
                SIGNAL_DISCONNECTED, self._on_disconnect
            ),
        ]

    async def async_will_remove_from_hass(self) -> None:
        """Unregister callbacks."""
        for unsub in self._unsub_callbacks:
            unsub()
        self._unsub_callbacks.clear()


class EXCSRosterEntity(CoordinatorEntity[LocoUpdateCoordinator]):
    """Base class for EX-CommandStation roster entities."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        client: EXCSClient,
        coordinator: LocoUpdateCoordinator,
        roster_entry: EXCSRosterEntry,
    ) -> None:
        """Initialize the roster entity."""
        super().__init__(coordinator)
        self._loco = roster_entry
        self._client = client
        self._attr_available = client.connected  # Available if client is connected
        self._attr_device_info = device_registry.DeviceInfo(
            identifiers={(DOMAIN, f"{client.host}_loco_{roster_entry.id}")},
            name=f"Loco {roster_entry.description or roster_entry.id}",
            manufacturer="DCC-EX",
            model=roster_entry.description or f"Locomotive {roster_entry.id}",
            model_id=str(roster_entry.id),
            **_via_device_info(coordinator.hass, client),
        )
