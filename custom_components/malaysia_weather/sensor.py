"""Sensor platform for Malaysia Weather integration."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, CONF_FLOOD_STATIONS, FLOOD_ATTRIBUTION
from .coordinator import (
    FloodCoordinator,
    MalaysiaWeatherConfigEntry,
    MalaysiaWeatherCoordinator,
    WarningsRuntimeData,
)
from .entity import warnings_device_info

PARALLEL_UPDATES = 0


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MalaysiaWeatherConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up warning sensors for the Warnings & Imagery entry."""
    runtime = entry.runtime_data
    if not isinstance(runtime, WarningsRuntimeData):
        return
    entities: list[SensorEntity] = [
        WeatherWarningSensor(runtime.warnings, entry),
        EarthquakeWarningSensor(runtime.earthquake, entry),
    ]
    if runtime.flood is not None:
        for station_id in entry.options.get(CONF_FLOOD_STATIONS) or []:
            entities.append(FloodWaterLevelSensor(runtime.flood, entry, station_id))
    async_add_entities(entities)


class _WarningsSensor(CoordinatorEntity[MalaysiaWeatherCoordinator], SensorEntity):
    """Base for the nationwide warning sensors."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: MalaysiaWeatherCoordinator, entry: MalaysiaWeatherConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_device_info = warnings_device_info(entry)

    @property
    def _latest(self) -> dict[str, Any] | None:
        data = self.coordinator.data
        return data[0] if data else None


class WeatherWarningSensor(_WarningsSensor):
    """Latest MET weather warning."""

    _attr_translation_key = "weather_warning"
    _attr_unique_id = "malaysia_weather_warning"  # unchanged from v1.0.x
    _unrecorded_attributes = frozenset({"text", "instruction", "heading_bm", "text_bm"})

    @property
    def native_value(self) -> str | None:
        latest = self._latest
        heading = latest.get("heading_en") if latest else None
        return heading[:255] if heading else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        latest = self._latest
        if not latest:
            return {}
        return {
            "valid_from": latest.get("valid_from"),
            "valid_to": latest.get("valid_to"),
            "text": latest.get("text_en"),
            "instruction": latest.get("instruction_en"),
            "heading_bm": latest.get("heading_bm"),
            "text_bm": latest.get("text_bm"),
        }


class EarthquakeWarningSensor(_WarningsSensor):
    """Latest MET earthquake report."""

    _attr_translation_key = "earthquake_warning"
    _attr_unique_id = "malaysia_earthquake_warning"  # unchanged from v1.0.x

    @property
    def native_value(self) -> str | None:
        latest = self._latest
        return latest.get("status") if latest else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        latest = self._latest
        if not latest:
            return {}
        return {
            "magnitude": _to_float(latest.get("magdefault")),
            "depth": _to_float(latest.get("depth")),
            "location": latest.get("location_original"),
            "distance_from_malaysia": latest.get("n_distancemas"),
            "datetime": latest.get("localdatetime"),
        }


class FloodWaterLevelSensor(CoordinatorEntity[FloodCoordinator], SensorEntity):
    """Live river water level sensor from JPS PublicInfoBanjir."""

    _attr_has_entity_name = True
    _attr_attribution = FLOOD_ATTRIBUTION
    _attr_icon = "mdi:waves-arrow-up"
    _attr_native_unit_of_measurement = UnitOfLength.METERS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    def __init__(
        self,
        coordinator: FloodCoordinator,
        entry: MalaysiaWeatherConfigEntry,
        station_id: str,
    ) -> None:
        """Initialize the flood water level sensor."""
        super().__init__(coordinator)
        self._station_id = station_id
        self._attr_unique_id = f"malaysia_weather_flood_{station_id}"
        self._attr_device_info = warnings_device_info(entry)
        station = (coordinator.data or {}).get(station_id)
        label = station.name if station else station_id
        self._attr_name = f"{label} water level"

    @property
    def _station(self):
        return (self.coordinator.data or {}).get(self._station_id)

    @property
    def available(self) -> bool:
        """Available when coordinator succeeded and station is present."""
        return super().available and self._station is not None

    @property
    def native_value(self) -> float | None:
        station = self._station
        return station.water_level if station else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        station = self._station
        if not station:
            return {}
        return {
            "station_id": station.station_id,
            "status": station.status,
            "district": station.district,
            "main_basin": station.main_basin,
            "sub_basin": station.sub_basin,
            "normal_level": station.normal_level,
            "alert_level": station.alert_level,
            "warning_level": station.warning_level,
            "danger_level": station.danger_level,
            "last_updated": station.last_updated.isoformat() if station.last_updated else None,
        }
