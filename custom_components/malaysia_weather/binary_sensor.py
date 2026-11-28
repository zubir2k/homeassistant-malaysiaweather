"""Binary sensor platform for Malaysia Weather flood alerts."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_FLOOD_STATIONS, FLOOD_ATTRIBUTION
from .coordinator import (
    FloodCoordinator,
    MalaysiaWeatherConfigEntry,
    WarningsRuntimeData,
)
from .entity import warnings_device_info

PARALLEL_UPDATES = 0

_ALERT_STATUSES = ("alert", "warning", "danger")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MalaysiaWeatherConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up flood alert binary sensors for the Warnings & Imagery entry."""
    runtime = entry.runtime_data
    if not isinstance(runtime, WarningsRuntimeData) or runtime.flood is None:
        return
    async_add_entities(
        FloodAlertBinarySensor(runtime.flood, entry, station_id)
        for station_id in entry.options.get(CONF_FLOOD_STATIONS) or []
    )


class FloodAlertBinarySensor(CoordinatorEntity[FloodCoordinator], BinarySensorEntity):
    """Binary sensor that turns on when a river reaches Alert, Warning, or Danger."""

    _attr_has_entity_name = True
    _attr_attribution = FLOOD_ATTRIBUTION
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(
        self,
        coordinator: FloodCoordinator,
        entry: MalaysiaWeatherConfigEntry,
        station_id: str,
    ) -> None:
        """Initialize the flood alert binary sensor."""
        super().__init__(coordinator)
        self._station_id = station_id
        self._attr_unique_id = f"malaysia_weather_flood_alert_{station_id}"
        self._attr_device_info = warnings_device_info(entry)
        station = (coordinator.data or {}).get(station_id)
        label = station.name if station else station_id
        self._attr_name = f"{label} flood alert"

    @property
    def _station(self):
        return (self.coordinator.data or {}).get(self._station_id)

    @property
    def available(self) -> bool:
        """Available when coordinator succeeded and station is present."""
        return super().available and self._station is not None

    @property
    def is_on(self) -> bool | None:
        station = self._station
        if station is None:
            return None
        return station.status in _ALERT_STATUSES

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        station = self._station
        if not station:
            return {}
        return {
            "station_id": station.station_id,
            "status": station.status,
            "water_level": station.water_level,
            "alert_level": station.alert_level,
            "warning_level": station.warning_level,
            "danger_level": station.danger_level,
            "last_updated": station.last_updated.isoformat() if station.last_updated else None,
        }
