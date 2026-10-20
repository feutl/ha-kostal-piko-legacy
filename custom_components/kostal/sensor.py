"""Sensors for the legacy Kostal Piko web interface."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    CONF_MONITORED_CONDITIONS,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import KostalConfigEntry, KostalDataUpdateCoordinator
from .client import Reading
from .const import DOMAIN, SENSOR_TYPES


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KostalConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create sensors directly for this entry, without global dispatcher listeners."""
    conditions = entry.options.get(CONF_MONITORED_CONDITIONS, entry.data[CONF_MONITORED_CONDITIONS])
    async_add_entities(
        PikoSensor(entry.runtime_data, sensor_type, entry.title) for sensor_type in conditions
    )


class PikoSensor(CoordinatorEntity[KostalDataUpdateCoordinator], SensorEntity):
    """One reading with the same name and unique ID as the previous integration."""

    def __init__(
        self,
        coordinator: KostalDataUpdateCoordinator,
        sensor_type: str,
        name: str,
    ) -> None:
        """Keep registry identity stable while using native sensor values."""
        super().__init__(coordinator)
        label, unit, icon = SENSOR_TYPES[sensor_type]
        self._sensor_type = sensor_type
        self._attr_name = f"{name} {label}"
        self._attr_unique_id = f"{coordinator.data.info.serial} {label}"
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.data.info.serial)},
            name=name,
            manufacturer="Kostal",
            model=coordinator.data.info.model,
        )
        if unit == UnitOfEnergy.KILO_WATT_HOUR:
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        elif unit is not None:
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_device_class = {
                UnitOfElectricCurrent.AMPERE: SensorDeviceClass.CURRENT,
                UnitOfElectricPotential.VOLT: SensorDeviceClass.VOLTAGE,
                UnitOfPower.WATT: SensorDeviceClass.POWER,
            }[unit]

    @property
    def available(self) -> bool:
        """Mark missing optional hardware/readings unavailable, without text in watts."""
        return super().available and self.native_value is not None

    @property
    def native_value(self) -> Reading | None:
        """Return a fresh typed value, including legitimate zero BA measurements."""
        snapshot = self.coordinator.data
        if self._sensor_type in snapshot.values:
            return snapshot.values[self._sensor_type]
        return snapshot.ba_values.get(self._sensor_type)
