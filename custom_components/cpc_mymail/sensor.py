"""Sensors for Canada Post MyMail."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import MyMailConfigEntry
from .const import DOMAIN
from .coordinator import MyMailCoordinator
from .mail import MailCategory, MyMailData

ATTR_MAILPIECES = "mailpieces"


@dataclass(frozen=True, kw_only=True)
class MyMailSensorEntityDescription(SensorEntityDescription):
    """Describes a MyMail sensor."""

    value_fn: Callable[[MyMailData], int | date | None]
    category: MailCategory | None = None


def _count(category: MailCategory) -> Callable[[MyMailData], int]:
    return lambda data: len(data.in_category(category))


SENSORS: tuple[MyMailSensorEntityDescription, ...] = (
    *(
        MyMailSensorEntityDescription(
            key=category.value,
            translation_key=category.value,
            value_fn=_count(category),
            category=category,
        )
        for category in MailCategory
    ),
    MyMailSensorEntityDescription(
        key="next_delivery",
        translation_key="next_delivery",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda data: data.next_delivery,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MyMailConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up MyMail sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        MyMailSensor(coordinator, description) for description in SENSORS
    )


class MyMailSensor(CoordinatorEntity[MyMailCoordinator], SensorEntity):
    """A MyMail sensor."""

    entity_description: MyMailSensorEntityDescription
    _attr_has_entity_name = True
    # The mailpiece list changes daily and is not useful in history.
    _unrecorded_attributes = frozenset({ATTR_MAILPIECES})

    def __init__(
        self,
        coordinator: MyMailCoordinator,
        description: MyMailSensorEntityDescription,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self.entity_description = description
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.title,
            manufacturer="Canada Post",
            model="MyMail",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> int | date | None:
        """Return the sensor value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """List the mailpieces counted by this sensor."""
        if (category := self.entity_description.category) is None:
            return None
        language = self.hass.config.language
        return {
            ATTR_MAILPIECES: [
                {
                    "date": item.date.isoformat(),
                    "mailer": item.mailer(language),
                    "has_ad": item.has_ad,
                }
                for item in self.coordinator.data.in_category(category)
            ]
        }
