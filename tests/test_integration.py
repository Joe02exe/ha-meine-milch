"""End-to-end tests against a fake API."""

import aiohttp
import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.meine_milch.api import API_URL, parse_data
from custom_components.meine_milch.const import DOMAIN

ERROR = {"data": None, "errors": [{"message": "invalid"}]}
UNAUTHORIZED = {
    "data": {"deliveries": None},
    "errors": [{"message": "unauthorized", "path": ["deliveries"]}],
}


@pytest.fixture
def entry(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Testhof",
        unique_id="42",
        data={"phone_number": "123", "token": "old"},
    )
    entry.add_to_hass(hass)
    return entry


async def _start(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )


async def _submit(hass, result, data):
    return await hass.config_entries.flow.async_configure(result["flow_id"], data)


async def test_setup_flow_and_sensors(hass, api, aioclient_mock):
    result = await _submit(hass, await _start(hass), {"phone_number": " 123 "})
    assert result["step_id"] == "code"
    result = await _submit(hass, result, {"code": "9999"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Testhof"
    assert result["data"] == {"phone_number": "123", "token": "secret"}
    await hass.async_block_till_done()

    expected = {
        "last_delivery": "512.5",
        "last_delivery_date": "2026-12-24",
        "milk_temperature": "3.6",
        "milk_this_month": "6100.0",
        "reference_quantity": "100000.0",
        "delivered_against_reference_quantity": "95000.0",
        "fat": "4.1",
        "protein": "3.45",
        "urea": "22.0",
        "cell_count": "120.0",
        "germ_count": "8.0",
    }
    actual = {k: hass.states.get(f"sensor.testhof_{k}").state for k in expected}
    assert actual == expected
    assert aioclient_mock.mock_calls[-1][3]["Authorization"] == "Bearer secret"


async def test_errors_can_be_corrected(hass, api):
    good_code, good_login = api["getCode"], api["logIn"]
    api["getCode"] = ERROR
    result = await _submit(hass, await _start(hass), {"phone_number": "123"})
    assert result["errors"] == {"base": "phone_not_accepted"}
    api["getCode"], api["logIn"] = good_code, ERROR
    result = await _submit(hass, result, {"phone_number": "123"})
    result = await _submit(hass, result, {"code": "1"})
    assert result["errors"] == {"base": "invalid_code"}
    api["logIn"] = good_login
    result = await _submit(hass, result, {"code": "2"})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_connection_error(hass, aioclient_mock):
    aioclient_mock.post(API_URL, exc=aiohttp.ClientError)
    result = await _submit(hass, await _start(hass), {"phone_number": "123"})
    assert result["errors"] == {"base": "cannot_connect"}


async def test_duplicate_farm(hass, api, entry):
    result = await _submit(hass, await _start(hass), {"phone_number": "123"})
    result = await _submit(hass, result, {"code": "1"})
    assert result["reason"] == "already_configured"


async def test_expired_token_starts_reauth(hass, api, entry):
    good = api["deliveries("]
    api["deliveries("] = UNAUTHORIZED
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["step_id"] == "reauth_confirm"

    api["deliveries("] = good
    result = await _submit(hass, flow, {})
    result = await _submit(hass, result, {"code": "1"})
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.data["token"] == "secret"
    assert entry.state is ConfigEntryState.LOADED


async def test_unload(hass, api, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "data",
    [{}, {"getMember": None, "deliveries": None, "monthlyDeliveries": []}],
)
def test_empty_data(data):
    parsed = parse_data(data)
    assert parsed.latest is None
    assert parsed.month is None
    assert parsed.reference is None
    assert parsed.latest_sample("fat") is None
