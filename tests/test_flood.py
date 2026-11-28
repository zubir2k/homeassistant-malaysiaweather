"""Tests for JPS PublicInfoBanjir flood monitoring in Malaysia Weather."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.malaysia_weather.const import (
    CONF_FLOOD_STATE,
    CONF_FLOOD_STATIONS,
    DOMAIN,
    EARTHQUAKE_URL,
    SATELLITE_URLS,
    WARNING_URL,
)
from custom_components.malaysia_weather.met import PUBLIC_INFO_BANJIR_URL

FLOOD_HTML = """
<table id="normaltable1">
  <tr class="item">
    <td data-th="No">1</td>
    <td data-th="Station ID">0240621WL</td>
    <td data-th="Station Name">Sg. Langat di Batu 12, Hulu Langat (F2)</td>
    <td data-th="District">Hulu Langat</td>
    <td data-th="Main Basin (mm)">Sungai Langat</td>
    <td data-th="Sub River Basin (mm)">Sg. Langat</td>
    <td data-th="Last Update">29/11/2026 01:45</td>
    <td data-th="wl"><a href="/index.php/wl-graph/?stationid=27571" id="wl">41.50</a></td>
    <td data-th="Normal">39.69</td>
    <td data-th="Alert">41.40</td>
    <td data-th="Warning">42.10</td>
    <td data-th="Danger">42.40</td>
  </tr>
</table>
"""


def _mock_warnings_and_flood(aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(WARNING_URL, json=[])
    aioclient_mock.get(EARTHQUAKE_URL, json=[])
    for url in SATELLITE_URLS.values():
        aioclient_mock.get(url, content=b"img")
    aioclient_mock.get(
        f"{PUBLIC_INFO_BANJIR_URL}?state=SEL&district=ALL&station=ALL",
        text=FLOOD_HTML,
    )


async def test_flood_entities_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Warnings & Imagery with flood options creates water level and alert entities."""
    _mock_warnings_and_flood(aioclient_mock)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Warnings & Imagery",
        unique_id="warnings",
        data={},
        options={
            CONF_FLOOD_STATE: "SEL",
            CONF_FLOOD_STATIONS: ["0240621WL"],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.met_malaysia_sg_langat_di_batu_12_hulu_langat_f2_water_level")
    assert level is not None
    assert float(level.state) == 41.50
    assert level.attributes["status"] == "alert"
    assert level.attributes["district"] == "Hulu Langat"

    alert = hass.states.get(
        "binary_sensor.met_malaysia_sg_langat_di_batu_12_hulu_langat_f2_flood_alert"
    )
    assert alert is not None
    assert alert.state == "on"


async def test_warnings_options_flow_flood(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Warnings & Imagery options flow lets the user pick state and river stations."""
    _mock_warnings_and_flood(aioclient_mock)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Warnings & Imagery",
        unique_id="warnings",
        data={},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "flood_state"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_FLOOD_STATE: "SEL"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "flood_stations"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_FLOOD_STATIONS: ["0240621WL"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_FLOOD_STATE] == "SEL"
    assert entry.options[CONF_FLOOD_STATIONS] == ["0240621WL"]
