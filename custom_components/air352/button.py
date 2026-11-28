"""One-shot commands, sent by writing a trigger property."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, DEVICE_TYPE_PURIFIER
from .coordinator import Air352Coordinator

READBACK_DELAY = 5  # seconds


@dataclass(frozen=True, kw_only=True)
class Air352ButtonDescription(ButtonEntityDescription):
    category_keys: tuple[str, ...] = ()
    press_value: int = 1


BUTTON_DESCRIPTIONS: list[Air352ButtonDescription] = [
    Air352ButtonDescription(
        key="ManualFlushing", name="Manual Flush",
        icon="mdi:water-sync",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
]


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: Air352Coordinator = hass.data[DOMAIN][entry.entry_id]
    entities = []
    for device in coordinator.devices:
        category = (device.get("categoryKey") or "").casefold()
        props = (coordinator.data or {}).get(device["iotId"], {})
        for desc in BUTTON_DESCRIPTIONS:
            if category in desc.category_keys and desc.key in props:
                entities.append(Air352Button(coordinator, device, desc))
    async_add_entities(entities)


class Air352Button(CoordinatorEntity[Air352Coordinator], ButtonEntity):
    _attr_has_entity_name = True
    entity_description: Air352ButtonDescription

    def __init__(self, coordinator: Air352Coordinator, device: dict, description: Air352ButtonDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._iot_id = device["iotId"]
        self._attr_unique_id = f"{self._iot_id}_{description.key}"
        self._attr_translation_key = description.key.lower()
        self._attr_device_info = {
            "identifiers": {(DOMAIN, self._iot_id)},
            "name": device.get("productName", "352 Device"),
            "manufacturer": MANUFACTURER,
        }

    async def async_press(self) -> None:
        await self.coordinator.api.set_device_properties(
            self._iot_id, {self.entity_description.key: self.entity_description.press_value}
        )
        # Refresh soon so state that the command changes (e.g. work state) shows up.
        async_call_later(self.hass, READBACK_DELAY, self._async_readback)

    async def _async_readback(self, _now) -> None:
        await self.coordinator.async_request_refresh()

    @property
    def available(self) -> bool:
        return super().available and self._iot_id in (self.coordinator.data or {})
