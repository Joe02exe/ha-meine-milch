"""Small read-only client for the GraphQL API behind the "Meine Milch" app."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

import aiohttp

API_URL = "https://app.milch.cloud/api/graphql"
PLATFORM = "android"
TIMEOUT = aiohttp.ClientTimeout(total=30)

GET_CODE = """
mutation GetCode($phoneNumber: String!, $silent: Boolean) {
  getCode(phoneNumber: $phoneNumber, silent: $silent) { name }
}
"""

LOG_IN = """
mutation LogIn($phoneNumber: String!, $code: String!, $platform: String!) {
  logIn(phoneNumber: $phoneNumber, code: $code, platform: $platform) { authToken }
}
"""

GET_MEMBER = """
query { getMember { id farmName dairy { name } } }
"""

GET_DATA = """
query($offset: Int) {
  getMember {
    referenceQuantities { year kilos deliveredKilos }
  }
  deliveries(limit: 62, offset: $offset) {
    date
    quantity
    temperature { value }
    sample {
      date
      fats
      proteins
      urea
      cellCount { value }
      germCount { value }
    }
  }
  monthlyDeliveries(limit: 1, offset: 0) { date quantity }
}
"""


class MilkError(Exception):
    """Base error."""


class MilkConnectionError(MilkError):
    """The API could not be reached or sent an unusable response."""


class MilkApiError(MilkError):
    """The API answered with a GraphQL error."""


class MilkAuthError(MilkApiError):
    """The token is missing, expired or revoked."""


@dataclass(frozen=True)
class Member:
    """The farm the account belongs to."""

    id: str
    farm_name: str | None
    dairy_name: str | None


@dataclass(frozen=True)
class Delivery:
    """One milk collection."""

    date: date
    quantity: float | None
    temperature: float | None = None
    # Lab results by name; only contains values that are present.
    sample: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class ReferenceQuantity:
    """Reference quantity and progress of one year."""

    year: int
    kilos: float | None
    delivered_kilos: float | None


@dataclass(frozen=True)
class MilkData:
    """Everything fetched in one update."""

    deliveries: list[Delivery]  # newest first
    month: Delivery | None
    reference: ReferenceQuantity | None

    @property
    def latest(self) -> Delivery | None:
        """Return the newest delivery that has a quantity."""
        return next((d for d in self.deliveries if d.quantity is not None), None)

    def latest_sample(self, key: str) -> float | None:
        """Return the newest available lab value; results lag behind deliveries."""
        return next((d.sample[key] for d in self.deliveries if key in d.sample), None)


def _number(value: Any) -> float | None:
    """Convert a number, numeric string or {value: ...} object."""
    if isinstance(value, dict):
        value = value.get("value")
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _date(value: Any) -> date | None:
    """Parse an ISO date, datetime or year-month."""
    text = str(value or "")[:10]
    if len(text) == 7:
        text += "-01"
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _deliveries(items: list[dict[str, Any]] | None) -> list[Delivery]:
    """Parse deliveries and sort them newest first."""
    result = []
    for item in items or []:
        if (day := _date(item.get("date"))) is None:
            continue
        raw = item.get("sample") or {}
        values = {
            "fat": _number(raw.get("fats")),
            "protein": _number(raw.get("proteins")),
            "urea": _number(raw.get("urea")),
            "cell_count": _number(raw.get("cellCount")),
            "germ_count": _number(raw.get("germCount")),
        }
        result.append(
            Delivery(
                date=day,
                quantity=_number(item.get("quantity")),
                temperature=_number(item.get("temperature")),
                sample={k: v for k, v in values.items() if v is not None},
            )
        )
    return sorted(result, key=lambda d: d.date, reverse=True)


def parse_data(data: dict[str, Any]) -> MilkData:
    """Turn the raw GraphQL data into typed objects."""
    references = [
        ReferenceQuantity(
            int(year), _number(r.get("kilos")), _number(r.get("deliveredKilos"))
        )
        for r in (data.get("getMember") or {}).get("referenceQuantities") or []
        if (year := _number(r.get("year"))) is not None
    ]
    months = _deliveries(data.get("monthlyDeliveries"))
    return MilkData(
        deliveries=_deliveries(data.get("deliveries")),
        month=months[0] if months else None,
        reference=max(references, key=lambda r: r.year, default=None),
    )


class MilkClient:
    """Client for app.milch.cloud."""

    def __init__(
        self, session: aiohttp.ClientSession, token: str | None = None
    ) -> None:
        """Initialize the client."""
        self._session = session
        self._token = token

    async def _execute(
        self, query: str, variables: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
        try:
            async with self._session.post(
                API_URL,
                json={"query": query, "variables": variables or {}},
                headers=headers,
                timeout=TIMEOUT,
            ) as response:
                if response.status in (401, 403):
                    raise MilkAuthError("unauthorized")
                response.raise_for_status()
                body = await response.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise MilkConnectionError(str(err) or type(err).__name__) from err

        if not isinstance(body, dict):
            raise MilkConnectionError("unexpected response")
        if errors := body.get("errors"):
            message = "; ".join(str(e.get("message")) for e in errors)
            if "unauthorized" in message.lower():
                raise MilkAuthError(message)
            raise MilkApiError(message)
        return body.get("data") or {}

    async def request_code(self, phone_number: str) -> None:
        """Ask the API to send a login code by SMS."""
        data = await self._execute(
            GET_CODE, {"phoneNumber": phone_number, "silent": False}
        )
        if not data.get("getCode"):
            raise MilkApiError("phone number not accepted")

    async def log_in(self, phone_number: str, code: str) -> str:
        """Exchange the SMS code for a token."""
        data = await self._execute(
            LOG_IN, {"phoneNumber": phone_number, "code": code, "platform": PLATFORM}
        )
        if not (token := (data.get("logIn") or {}).get("authToken")):
            raise MilkApiError("login failed")
        self._token = token
        return token

    async def get_member(self) -> Member:
        """Return the member the token belongs to."""
        member = (await self._execute(GET_MEMBER)).get("getMember")
        if not member or not member.get("id"):
            raise MilkApiError("no member returned")
        return Member(
            id=str(member["id"]),
            farm_name=member.get("farmName"),
            dairy_name=(member.get("dairy") or {}).get("name"),
        )

    async def get_data(self) -> MilkData:
        """Fetch recent deliveries, the current month and the reference quantity."""
        return parse_data(await self._execute(GET_DATA, {"offset": 0}))
