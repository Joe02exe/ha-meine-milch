"""Sensors for milk deliveries and lab results."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UnitOfMass,
    UnitOfTemperature,
    UnitOfVolume,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import MilkData
from .const import DOMAIN
from .coordinator import MilkConfigEntry, MilkCoordinator

# Entities only read from the coordinator.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class MilkSensorDescription(SensorEntityDescription):
    """Describes a sensor and how to read its value."""

    value_fn: Callable[[MilkData], float | date | None]
    last_reset_fn: Callable[[MilkData], date | None] | None = None


SENSORS: tuple[MilkSensorDescription, ...] = (
    MilkSensorDescription(
        key="last_delivery",
        # No device class: "volume" does not allow measurements.
        native_unit_of_measurement=UnitOfVolume.LITERS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda d: d.latest.quantity if d.latest else None,
    ),
    MilkSensorDescription(
        key="last_delivery_date",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda d: d.latest.date if d.latest else None,
    ),
    MilkSensorDescription(
        key="milk_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda d: d.latest.temperature if d.latest else None,
    ),
    MilkSensorDescription(
        key="month_quantity",
        device_class=SensorDeviceClass.VOLUME,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=0,
        value_fn=lambda d: d.month.quantity if d.month else None,
        last_reset_fn=lambda d: d.month.date.replace(day=1) if d.month else None,
    ),
    MilkSensorDescription(
        key="reference_quantity",
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.KILOGRAMS,
        suggested_display_precision=0,
        value_fn=lambda d: d.reference.kilos if d.reference else None,
    ),
    MilkSensorDescription(
        key="reference_delivered",
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.KILOGRAMS,
        suggested_display_precision=0,
        value_fn=lambda d: d.reference.delivered_kilos if d.reference else None,
    ),
    MilkSensorDescription(
        key="fat",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda d: d.latest_sample("fat"),
    ),
    MilkSensorDescription(
        key="protein",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda d: d.latest_sample("protein"),
    ),
    # The API does not state units for the following values.
    MilkSensorDescription(
        key="urea",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.latest_sample("urea"),
    ),
    MilkSensorDescription(
        key="cell_count",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.latest_sample("cell_count"),
    ),
    MilkSensorDescription(
        key="germ_count",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.latest_sample("germ_count"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MilkConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add all sensors."""
    async_add_entities(MilkSensor(entry.runtime_data, d) for d in SENSORS)


class MilkSensor(CoordinatorEntity[MilkCoordinator], SensorEntity):
    """A single value of a farm."""

    _attr_has_entity_name = True
    entity_description: MilkSensorDescription

    def __init__(
        self, coordinator: MilkCoordinator, description: MilkSensorDescription
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self._attr_translation_key = description.key
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(entry.unique_id))},
            entry_type=DeviceEntryType.SERVICE,
            name=entry.title,
        )

    @property
    def native_value(self) -> float | date | None:
        """Return the current value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def last_reset(self) -> datetime | None:
        """Return the start of the month for monthly totals."""
        if (fn := self.entity_description.last_reset_fn) is None:
            return None
        day = fn(self.coordinator.data)
        return dt_util.start_of_local_day(day) if day else None
