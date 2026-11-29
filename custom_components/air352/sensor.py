from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolume,
)

try:  # HA 2026.x+: CONCENTRATION_* constants are deprecated (removal in 2027.8)
    from homeassistant.const import UnitOfDensity, UnitOfRatio

    MICROGRAMS_PER_CUBIC_METER = UnitOfDensity.MICROGRAMS_PER_CUBIC_METER
    PARTS_PER_MILLION = UnitOfRatio.PARTS_PER_MILLION
except ImportError:  # older Home Assistant
    from homeassistant.const import (
        CONCENTRATION_MICROGRAMS_PER_CUBIC_METER as MICROGRAMS_PER_CUBIC_METER,
        CONCENTRATION_PARTS_PER_MILLION as PARTS_PER_MILLION,
    )
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, DEVICE_TYPE_AIR, DEVICE_TYPE_PURIFIER, DEVICE_TYPE_HUMIDIFIER
from .coordinator import Air352Coordinator


@dataclass(frozen=True, kw_only=True)
class Air352SensorDescription(SensorEntityDescription):
    category_keys: tuple[str, ...] = ()
    scale: float | None = None  # multiply the raw value, e.g. 0.001 for mL -> L
    # Computed sensor: the value is the sum of these properties instead of `key`.
    sum_keys: tuple[str, ...] = ()


# Water totals: the device reports mL; exposed in L with device_class water so
# they work in statistics graphs (daily/weekly/monthly) and the Energy dashboard.
def _water_total(key: str, name: str, icon: str, sum_keys: tuple[str, ...] = ()) -> "Air352SensorDescription":
    return Air352SensorDescription(
        key=key, name=name, icon=icon, sum_keys=sum_keys,
        native_unit_of_measurement=UnitOfVolume.LITERS, scale=0.001,
        device_class=SensorDeviceClass.WATER, state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        category_keys=(DEVICE_TYPE_PURIFIER,),
    )


SENSOR_DESCRIPTIONS: list[Air352SensorDescription] = [
    # ── Air purifier sensors ──
    Air352SensorDescription(
        key="PM25", name="PM2.5",
        native_unit_of_measurement=MICROGRAMS_PER_CUBIC_METER,
        device_class=SensorDeviceClass.PM25, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="TVOC", name="TVOC",
        native_unit_of_measurement=MICROGRAMS_PER_CUBIC_METER,
        device_class=SensorDeviceClass.VOLATILE_ORGANIC_COMPOUNDS,
        state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="HCHO", name="Formaldehyde",
        native_unit_of_measurement=MICROGRAMS_PER_CUBIC_METER,
        state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="CO2", name="CO2",
        native_unit_of_measurement=PARTS_PER_MILLION,
        device_class=SensorDeviceClass.CO2, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="CurrentTemperature", name="Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="RelativeHumidity", name="Humidity",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.HUMIDITY, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    # Humidifier tank levels, as reported by the device's cloud model.
    Air352SensorDescription(
        key="surplusWater", name="Main Tank Water Level",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-percent",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
    ),
    Air352SensorDescription(
        key="extendedWater", name="Extension Tank Water Level",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-percent",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
    ),
    # ── Filter life sensors (all device types) ──
    Air352SensorDescription(
        key="FilterLifeTimePercent_1", name="Filter 1 Life",
        native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_PURIFIER, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="FilterLifeTimePercent_2", name="Filter 2 Life",
        native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
        category_keys=(DEVICE_TYPE_HUMIDIFIER, DEVICE_TYPE_AIR, DEVICE_TYPE_PURIFIER),
    ),
    Air352SensorDescription(
        key="FilterLifeTimePercent_3", name="Filter 3 Life",
        native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
        category_keys=(DEVICE_TYPE_HUMIDIFIER, DEVICE_TYPE_AIR,),
    ),
    # ── Water purifier sensors ──
    Air352SensorDescription(
        key="FinishedWaterTDS", name="Output TDS",
        native_unit_of_measurement="ppm", state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-check",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="RawWaterTDS", name="Input TDS",
        native_unit_of_measurement="ppm", state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="WaterTemperature", name="Water Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    # RO output, including water the machine uses itself (hot tank, flushing). The
    # app's daily "纯水量" is the dispensed water instead, see DispensedWater.
    _water_total("TotalPureWater", "Total Production", "mdi:water-plus"),
    # ── WiFi signal ──
    Air352SensorDescription(
        key="WiFI_RSSI", name="WiFi Signal",
        native_unit_of_measurement="dBm",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH, state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_PURIFIER, DEVICE_TYPE_HUMIDIFIER),
    ),
    # ── Air purifier extras (from geminiwen/hass-air352#1) ──
    Air352SensorDescription(
        key="PM10", name="PM10",
        native_unit_of_measurement=MICROGRAMS_PER_CUBIC_METER,
        device_class=SensorDeviceClass.PM10, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="airQualityGrade", name="Air Quality Grade",
        icon="mdi:weather-windy",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="AAL", name="AAL Level",
        entity_registry_enabled_default=False,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="TotalPurAirV", name="Total Purified Air",
        native_unit_of_measurement="m³", state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:air-filter",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="TotalRunTime", name="Total Run Time",
        native_unit_of_measurement=UnitOfTime.HOURS, state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:timer-outline",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="WindValue", name="Wind Value",
        icon="mdi:fan",
        entity_registry_enabled_default=False,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="FilterLifeTimeDays_1", name="Filter 1 Days",
        native_unit_of_measurement=UnitOfTime.DAYS, state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:calendar-clock",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_PURIFIER),
    ),
    Air352SensorDescription(
        key="FilterLifeTimeDays_2", name="Filter 2 Days",
        native_unit_of_measurement=UnitOfTime.DAYS, state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:calendar-clock",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_PURIFIER),
    ),
    Air352SensorDescription(
        key="FilterLifeTimeDays_3", name="Filter 3 Days",
        native_unit_of_measurement=UnitOfTime.DAYS, state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:calendar-clock",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    # ── Water purifier extras (from geminiwen/hass-air352#1) ──
    _water_total("TotalWasteWater", "Total Waste Water", "mdi:water-minus"),
    # DepleteWater == TotalPureWater + TotalWasteWater on an A418H: raw water drawn.
    _water_total("DepleteWater", "Total Water Consumed", "mdi:water-pump"),
    _water_total("HydrothermalWater", "Total Hot Water", "mdi:kettle-steam"),
    _water_total("NormothermiaWater", "Total Room-Temperature Water", "mdi:cup-water"),
    # Water poured out at the tap = the app's daily "纯水量". Each app dispense record
    # (e.g. 16 s, 0.297 L, 45°C) matches OneWaterTime/OnePureWater, and the per-day
    # sums of those match the app's daily 纯水量 / 制水时长.
    _water_total("DispensedWater", "Total Dispensed Water", "mdi:cup-water",
                 sum_keys=("HydrothermalWater", "NormothermiaWater")),
    Air352SensorDescription(
        key="PureWasteRatio", name="Pure/Waste Ratio",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1,
        icon="mdi:scale-balance",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="OnePureWater", name="Last Dispense Volume",
        native_unit_of_measurement=UnitOfVolume.MILLILITERS, device_class=SensorDeviceClass.VOLUME,
        icon="mdi:cup",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="OneWaterTime", name="Last Dispense Duration",
        native_unit_of_measurement=UnitOfTime.SECONDS, device_class=SensorDeviceClass.DURATION,
        icon="mdi:timer-sand",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        # Cumulative dispensing time in seconds; the app calls its daily change
        # "制水时长" (1'00 on a day with 1.174 L dispensed). 51930 s against
        # 1634 L dispensed is ~31 mL/s, between the measured hot (~19 mL/s) and
        # room-temperature (~64 mL/s) flow rates.
        key="DeviceUsedTime", name="Total Production Time",
        native_unit_of_measurement=UnitOfTime.SECONDS, suggested_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION, state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:timer-outline",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="RawWaterTemperature", name="Raw Water Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="PureWaterTemperature", name="Pure Water Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    # Status/code values: no state_class, they are enumerations rather than measurements.
    Air352SensorDescription(
        key="WorkState", name="Work State",
        icon="mdi:state-machine",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="HeatingStatus", name="Heating Status",
        icon="mdi:fire",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="ErrorCode", name="Error Code",
        icon="mdi:alert-circle-outline",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="TDS_ALERT", name="TDS Alert",
        icon="mdi:alert-octagon-outline",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="WaterDepletionStatus", name="Water Depletion",
        icon="mdi:water-off",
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
        iot_id = device["iotId"]
        props = coordinator.data.get(iot_id, {}) if coordinator.data else {}
        for desc in SENSOR_DESCRIPTIONS:
            needed = desc.sum_keys or (desc.key,)
            if category in desc.category_keys and all(k in props for k in needed):
                entities.append(Air352Sensor(coordinator, device, desc))
    async_add_entities(entities)


class Air352Sensor(CoordinatorEntity[Air352Coordinator], SensorEntity):
    _attr_has_entity_name = True
    entity_description: Air352SensorDescription

    def __init__(self, coordinator: Air352Coordinator, device: dict, description: Air352SensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._iot_id = device["iotId"]
        self._attr_unique_id = f"{self._iot_id}_{description.key}"
        self._attr_translation_key = description.key.lower()
        info = coordinator.device_infos.get(self._iot_id, {})
        self._attr_device_info = {
            "identifiers": {(DOMAIN, self._iot_id)},
            "name": device.get("productName", "352 Device"),
            "manufacturer": MANUFACTURER,
            "model": info.get("firmwareVersion", device.get("productModel", "")),
            "sw_version": info.get("firmwareVersion"),
            "hw_version": info.get("mac"),
        }

    def _raw(self, key: str):
        prop = self.coordinator.data.get(self._iot_id, {}).get(key)
        if prop is None:
            return None
        val = prop.get("value") if isinstance(prop, dict) else prop
        return None if val == 65535 else val

    @property
    def native_value(self):
        desc = self.entity_description
        if desc.sum_keys:
            parts = [self._raw(k) for k in desc.sum_keys]
            if not all(isinstance(v, (int, float)) for v in parts):
                return None
            val = sum(parts)
        else:
            val = self._raw(desc.key)
        if val is None:
            return None
        scale = self.entity_description.scale
        if scale is not None and isinstance(val, (int, float)):
            return round(val * scale, 3)
        return val

    @property
    def available(self) -> bool:
        return super().available and self._iot_id in (self.coordinator.data or {})
