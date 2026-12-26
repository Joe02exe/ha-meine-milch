"""Fixtures. All data is made up."""

import copy

import pytest

from custom_components.meine_milch.api import API_URL

DATA = {
    "getMember": {
        "referenceQuantities": [
            {"year": 2025, "kilos": 90000, "deliveredKilos": 88000},
            {"year": 2026, "kilos": 100000, "deliveredKilos": 95000},
        ]
    },
    # Deliberately unsorted; the newest delivery has no lab result yet.
    "deliveries": [
        {
            "date": "2026-12-22",
            "quantity": 480,
            "temperature": {"value": 3.9},
            "sample": {
                "date": "2026-12-22",
                "fats": 4.1,
                "proteins": "3.45",
                "urea": 22,
                "cellCount": {"value": 120},
                "germCount": {"value": 8},
            },
        },
        {
            "date": "2026-12-24",
            "quantity": 512.5,
            "temperature": {"value": 3.6},
            "sample": None,
        },
    ],
    "monthlyDeliveries": [{"date": "2026-12-01", "quantity": 6100}],
}
MEMBER = {"id": "42", "farmName": "Testhof", "dairy": {"name": "Testmilch"}}


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    """Load custom_components in every test."""


@pytest.fixture
def api(aioclient_mock):
    """Fake GraphQL server; change `responses` to alter its answers."""
    responses = {
        "getCode": {"data": {"getCode": {"name": "Testmilch"}}},
        "logIn": {"data": {"logIn": {"authToken": "secret"}}},
        "farmName": {"data": {"getMember": MEMBER}},
        "deliveries(": {"data": copy.deepcopy(DATA)},
    }

    async def respond(method, url, data):
        from pytest_homeassistant_custom_component.test_util.aiohttp import (
            AiohttpClientMockResponse,
        )

        body = next(v for k, v in responses.items() if k in data["query"])
        return AiohttpClientMockResponse(method, url, json=body)

    aioclient_mock.post(API_URL, side_effect=respond)
    return responses
